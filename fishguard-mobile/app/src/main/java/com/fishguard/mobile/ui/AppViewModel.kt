package com.fishguard.mobile.ui

import android.os.Build
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.fishguard.mobile.FishGuardApp
import com.fishguard.mobile.data.Normalize
import com.fishguard.mobile.data.ThreatEntity
import com.fishguard.mobile.notification.ThreatAlerter
import com.fishguard.mobile.ui.account.AccountState
import com.fishguard.mobile.ui.account.AdvancedState
import com.fishguard.mobile.ui.account.LoginState
import com.fishguard.mobile.ui.blacklist.BlacklistState
import com.fishguard.mobile.ui.blacklist.ReportState
import com.fishguard.mobile.ui.check.CheckResult
import com.fishguard.mobile.ui.check.CheckState
import com.fishguard.mobile.ui.history.HistoryState
import com.fishguard.mobile.ui.home.Guard
import com.fishguard.mobile.ui.home.HomeState
import com.fishguard.mobile.work.BlacklistSyncWorker
import kotlinx.coroutines.Job
import com.fishguard.mobile.ui.theme.THEME_DEFAUT
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.*
import kotlinx.coroutines.launch

/** Autorisations Android, lues par l'activité à chaque retour au premier plan. */
data class SystemAccess(
    val notifications: Boolean = false,
    val sms: Boolean = false,
    val callsRole: Boolean = false
)

/**
 * Un seul ViewModel pour les écrans principaux : chaque écran reçoit un état
 * simple (data class) et des actions, ce qui permet de le dessiner sans
 * téléphone (captures Robolectric dans les tests).
 */
@Suppress("UNCHECKED_CAST")
class AppViewModel(private val app: FishGuardApp) : ViewModel() {

    private val settings = app.settingsRepository
    private val threats = app.database.threatDao()
    private val community = app.communityRepository

    val access = MutableStateFlow(SystemAccess())
    private val ticker = flow { while (true) { emit(System.currentTimeMillis()); delay(60_000) } }

    private fun <T> Flow<T>.state(initial: T) = stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), initial)

    val themeMode = settings.themeMode.state(THEME_DEFAUT)

    // ------------------------------------------------------------------ accueil
    val home: StateFlow<HomeState> = combine(
        listOf(
            settings.userName, settings.apiKey, settings.monitorSms, settings.monitorWhatsapp,
            access, app.database.communityDao().observeCount("numero"), settings.blacklistSyncedAt,
            threats.observeCount(), threats.observeScamCount(), threats.observeFlaggedCallCount(),
            threats.observeLastScamAt(), threats.observeRecentAlerts(4), ticker
        )
    ) { v ->
        val a = v[4] as SystemAccess
        HomeState(
            userName = v[0] as String,
            loggedIn = (v[1] as String).isNotBlank(),
            sms = when { !(v[2] as Boolean) -> Guard.OFF; !a.sms -> Guard.TODO; else -> Guard.ON },
            notifications = when { !(v[3] as Boolean) -> Guard.OFF; !a.notifications -> Guard.TODO; else -> Guard.ON },
            calls = if (a.callsRole) Guard.ON else Guard.TODO,
            blacklistNumbers = v[5] as Int,
            blacklistSyncedAt = v[6] as Long,
            analyzed = v[7] as Int,
            scams = v[8] as Int,
            flaggedCalls = v[9] as Int,
            lastScamAt = v[10] as Long?,
            recentAlerts = v[11] as List<ThreatEntity>,
            now = v[12] as Long
        )
    }.state(HomeState())

    // ---------------------------------------------------------------- historique
    private val historyFilter = MutableStateFlow("alertes")
    val history: StateFlow<HistoryState> = combine(historyFilter, threats.observeRecent(500)) { f, items ->
        HistoryState(f, items, System.currentTimeMillis())
    }.state(HistoryState())
    fun setHistoryFilter(f: String) { historyFilter.value = f }

    // ------------------------------------------------------------------ verdict
    suspend fun threat(id: Long): ThreatEntity? = threats.getById(id)

    suspend fun isBlocked(sender: String): Boolean {
        val keys = Normalize.numberKeys(sender)
        return keys.isNotEmpty() && app.database.scamNumberDao().findByAnyKey(keys) != null
    }

    fun blockSender(t: ThreatEntity, onDone: () -> Unit) = viewModelScope.launch {
        community.addLocalNumber(t.sender, "Bloqué depuis une alerte ${t.sourceApp} (${t.score}/100)", linkedScore = t.score)
        onDone()
    }

    /** « Ce n'est pas une arnaque » : retire l'alerte de l'historique. */
    fun dismissThreat(id: Long, onDone: () -> Unit) = viewModelScope.launch {
        app.database.threatDao().deleteById(id)
        onDone()
    }

    // ------------------------------------------------------------------ vérifier
    private val _check = MutableStateFlow(CheckState())
    val check: StateFlow<CheckState> = combine(_check, settings.apiKey, settings.detectionMode) { s, key, mode ->
        s.copy(serverUsed = key.isNotBlank() && mode == "BACKEND_PREFERRED")
    }.state(CheckState())
    private var lastCheck: Pair<String, com.fishguard.mobile.detection.DetectionResult>? = null

    fun setCheckMode(m: String) { _check.update { it.copy(mode = m, input = "", result = null, error = null) } }
    fun setCheckInput(s: String) { _check.update { it.copy(input = s, error = null) } }

    /** Texte lu dans un QR code : un lien est vérifié comme lien, sinon comme message. */
    fun onQrScanned(text: String) {
        val isLink = Normalize.linkKeys(text).isNotEmpty() && !text.trim().contains(' ')
        _check.update { it.copy(mode = "qr", input = text, result = null, error = null) }
        analyze(if (isLink) "Lien" else "Vérification")
    }

    fun analyzeCheck() {
        val s = _check.value
        when (s.mode) {
            "numero" -> lookupNumber(s.input)
            "lien" -> analyze("Lien")
            "qr" -> onQrScanned(s.input)
            else -> analyze("Vérification")
        }
    }

    private fun analyze(source: String) {
        val text = _check.value.input.trim()
        if (text.isEmpty()) return
        _check.update { it.copy(busy = true, result = null, error = null) }
        viewModelScope.launch {
            try {
                val r = ThreatAlerter.analyzeOnly(app, source, "", text)
                lastCheck = source to r
                _check.update { it.copy(busy = false, result = CheckResult.Analysis(r)) }
            } catch (e: Exception) {
                _check.update { it.copy(busy = false, error = "Analyse impossible : ${e.message}") }
            }
        }
    }

    private fun lookupNumber(raw: String) {
        val number = Normalize.number(raw)
        if (number == null) {
            _check.update { it.copy(error = "Numéro non reconnu : 8 chiffres au moins, avec ou sans +228.") }
            return
        }
        viewModelScope.launch {
            val entry = community.findNumber(number)
            val mine = isBlocked(number)
            _check.update { it.copy(result = CheckResult.Number(number, entry, mine)) }
        }
    }

    /** « Voir le détail » : enregistre l'analyse dans l'historique et renvoie son id. */
    fun saveCheck(onSaved: (Long) -> Unit) = viewModelScope.launch {
        val (source, r) = lastCheck ?: return@launch
        val id = ThreatAlerter.persistResult(app, source, "", r.originalText, r, alert = false)
        onSaved(id)
    }

    // --------------------------------------------------------------- liste noire
    private val blacklistUi = MutableStateFlow(BlacklistState())
    private var searchJob: Job? = null

    val blacklist: StateFlow<BlacklistState> = combine(
        listOf(
            blacklistUi, settings.apiKey, app.database.communityDao().observeCount("numero"),
            app.database.communityDao().observeCount("lien"), settings.blacklistSyncedAt,
            settings.blockConfirmedCalls, settings.alertBlacklistedSms,
            app.database.scamNumberDao().observeAll(), ticker
        )
    ) { v ->
        (v[0] as BlacklistState).copy(
            loggedIn = (v[1] as String).isNotBlank(),
            numbers = v[2] as Int,
            links = v[3] as Int,
            syncedAt = v[4] as Long,
            blockCalls = v[5] as Boolean,
            alertSms = v[6] as Boolean,
            myNumbers = v[7] as List<com.fishguard.mobile.data.ScamNumberEntity>,
            now = v[8] as Long
        )
    }.state(BlacklistState())

    fun refreshBlacklist() = viewModelScope.launch {
        if (!community.isLoggedIn()) return@launch
        blacklistUi.update { it.copy(syncing = true, error = null) }
        val sync = community.syncBlacklist()
        val mine = community.myReports()
        blacklistUi.update {
            it.copy(
                syncing = false,
                error = sync.exceptionOrNull()?.message,
                myReports = mine.getOrNull()?.elements.orEmpty().ifEmpty { it.myReports }
            )
        }
    }

    fun setBlockCalls(b: Boolean) = viewModelScope.launch { settings.setBlockConfirmedCalls(b) }
    fun setAlertSms(b: Boolean) = viewModelScope.launch { settings.setAlertBlacklistedSms(b) }
    fun unblock(id: Long) = viewModelScope.launch { app.database.scamNumberDao().delete(id) }

    fun setBlacklistQuery(q: String) {
        blacklistUi.update { it.copy(query = q, searchResults = if (q.trim().length < 3) null else it.searchResults) }
        searchJob?.cancel()
        if (q.trim().length < 3) return
        searchJob = viewModelScope.launch {
            delay(250)
            val r = community.search(q)
            blacklistUi.update { it.copy(searchResults = r) }
        }
    }

    // ----------------------------------------------------------------- signaler
    private val _report = MutableStateFlow(ReportState())
    val report: StateFlow<ReportState> = combine(_report, settings.apiKey) { r, key -> r.copy(loggedIn = key.isNotBlank()) }
        .state(ReportState())

    fun startReport(type: String = "numero", value: String = "") {
        _report.value = ReportState(type = type, value = value)
    }
    fun setReportType(t: String) { _report.update { it.copy(type = t, error = null) } }
    fun setReportValue(v: String) { _report.update { it.copy(value = v.take(5000), error = null) } }
    fun setReportCategory(c: String) { _report.update { it.copy(category = c) } }

    fun sendReport() = viewModelScope.launch {
        val r = _report.value
        _report.update { it.copy(sending = true, error = null) }
        val res = community.report(r.type, r.value.trim(), r.category)
        res.onSuccess { ok ->
            // Un numéro signalé est aussi bloqué tout de suite sur ce téléphone.
            if (r.type == "numero") community.addLocalNumber(r.value, "Signalé à la communauté")
            _report.update { it.copy(sending = false, done = ok.fiches.orEmpty()) }
            refreshBlacklist()
        }.onFailure { e ->
            _report.update { it.copy(sending = false, error = e.message) }
        }
    }

    // ---------------------------------------------------------------- connexion
    private val _login = MutableStateFlow(LoginState())
    val login: StateFlow<LoginState> = combine(_login, settings.serverUrl) { l, url -> l.copy(serverHost = host(url)) }
        .state(LoginState())

    fun setLoginEmail(s: String) { _login.update { it.copy(email = s.trim(), error = null) } }
    fun setLoginPassword(s: String) { _login.update { it.copy(password = s, error = null) } }

    fun submitLogin(onDone: () -> Unit) = viewModelScope.launch {
        val l = _login.value
        _login.update { it.copy(busy = true, error = null) }
        val device = listOf(Build.MANUFACTURER.replaceFirstChar { it.uppercase() }, Build.MODEL).joinToString(" ").take(60)
        community.login(l.email, l.password, "Appli Android · $device")
            .onSuccess {
                _login.value = LoginState()
                BlacklistSyncWorker.syncNow(app)
                refreshBlacklist()
                onDone()
            }
            .onFailure { e -> _login.update { it.copy(busy = false, password = "", error = e.message) } }
    }

    fun logout() = viewModelScope.launch {
        community.logout()
        app.database.communityDao().clear()
        blacklistUi.update { it.copy(myReports = emptyList()) }
    }

    // -------------------------------------------------------------------- compte
    val account: StateFlow<AccountState> = combine(
        listOf(
            settings.apiKey, settings.userName, settings.serverUrl, settings.monitorSms, settings.monitorWhatsapp,
            access, settings.detectionMode, settings.themeMode, settings.sensitivity, threats.observeCount()
        )
    ) { v ->
        val a = v[5] as SystemAccess
        AccountState(
            loggedIn = (v[0] as String).isNotBlank(),
            userName = v[1] as String,
            serverHost = host(v[2] as String),
            sms = v[3] as Boolean,
            smsPermission = a.sms,
            notifications = v[4] as Boolean,
            notificationAccess = a.notifications,
            callsRole = a.callsRole,
            detectionMode = v[6] as String,
            themeMode = v[7] as String,
            sensitivity = v[8] as String,
            historyCount = v[9] as Int,
            version = versionName()
        )
    }.state(AccountState())

    fun setMonitorSms(b: Boolean) = viewModelScope.launch { settings.setMonitorSms(b) }
    fun setMonitorNotifications(b: Boolean) = viewModelScope.launch {
        settings.setMonitorWhatsapp(b)
        settings.setMonitorOtherNotifs(b)
    }
    fun setDetectionMode(m: String) = viewModelScope.launch { settings.setDetectionMode(m) }
    fun setTheme(m: String) = viewModelScope.launch { settings.setThemeMode(m) }
    fun setSensitivity(s: String) = viewModelScope.launch { settings.setSensitivity(s) }
    fun clearHistory() = viewModelScope.launch { threats.clearAll() }

    val advanced: StateFlow<AdvancedState> = combine(
        settings.serverUrl, settings.ignoreMediaNotifications, settings.ignoreGroupSummaries, settings.callAssistantEnabled
    ) { url, media, groups, assistant ->
        AdvancedState(if (url == com.fishguard.mobile.net.DEFAULT_SERVER_URL) "" else url, media, groups, assistant)
    }.state(AdvancedState())

    fun setServerUrl(u: String) = viewModelScope.launch { settings.setServerUrl(u) }
    fun setIgnoreMedia(b: Boolean) = viewModelScope.launch { settings.setIgnoreMediaNotifications(b) }
    fun setIgnoreGroups(b: Boolean) = viewModelScope.launch { settings.setIgnoreGroupSummaries(b) }
    fun setCallAssistant(b: Boolean) = viewModelScope.launch { settings.setCallAssistantEnabled(b) }
    fun testNotification() = ThreatAlerter.pushTestNotification(app)

    private fun host(url: String) = url.substringAfter("://").substringBefore('/').ifBlank { "fishguard.me" }

    private fun versionName(): String = try {
        app.packageManager.getPackageInfo(app.packageName, 0).versionName ?: ""
    } catch (e: Exception) { "" }

    class Factory(private val app: FishGuardApp) : ViewModelProvider.Factory {
        override fun <T : ViewModel> create(modelClass: Class<T>): T = AppViewModel(app) as T
    }
}
