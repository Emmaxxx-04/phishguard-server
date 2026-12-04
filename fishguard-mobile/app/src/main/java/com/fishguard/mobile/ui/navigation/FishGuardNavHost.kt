package com.fishguard.mobile.ui.navigation

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Flag
import androidx.compose.material.icons.outlined.Person
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Shield
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.fishguard.mobile.ui.AppViewModel
import com.fishguard.mobile.ui.account.AccountScreen
import com.fishguard.mobile.ui.account.AdvancedScreen
import com.fishguard.mobile.ui.account.LoginScreen
import com.fishguard.mobile.ui.account.ThemeScreen
import com.fishguard.mobile.ui.blacklist.BlacklistScreen
import com.fishguard.mobile.ui.blacklist.ReportScreen
import com.fishguard.mobile.ui.check.CheckScreen
import com.fishguard.mobile.ui.components.Hairline
import com.fishguard.mobile.ui.history.HistoryScreen
import com.fishguard.mobile.ui.home.HomeScreen
import com.fishguard.mobile.ui.learn.LearnScreen
import com.fishguard.mobile.ui.signals
import com.fishguard.mobile.ui.theme.FishGuardTheme
import com.fishguard.mobile.ui.verdict.VerdictScreen
import com.fishguard.mobile.ui.verdict.VerdictState

private data class Tab(val route: String, val label: String, val icon: ImageVector)

private val TABS = listOf(
    Tab("accueil", "Accueil", Icons.Outlined.Shield),
    Tab("verifier", "Vérifier", Icons.Outlined.Search),
    Tab("liste-noire", "Liste noire", Icons.Outlined.Flag),
    Tab("compte", "Compte", Icons.Outlined.Person)
)

/** Actions qui demandent une autorisation Android (gérées par MainActivity). */
data class SystemActions(
    val enableSms: () -> Unit,
    val openNotificationAccess: () -> Unit,
    val requestCallScreening: () -> Unit,
    val openFullScreenSetting: () -> Unit,
    val scanQr: () -> Unit
)

@Composable
fun FishGuardNavHost(vm: AppViewModel, system: SystemActions, openThreatId: Long?, onThreatOpened: () -> Unit) {
    val nav = rememberNavController()
    val context = LocalContext.current
    val entry by nav.currentBackStackEntryAsState()
    val route = entry?.destination?.route
    val showBar = TABS.any { it.route == route }

    LaunchedEffect(openThreatId) {
        if (openThreatId != null) {
            nav.navigate("alerte/$openThreatId")
            onThreatOpened()
        }
    }

    fun openWeb(path: String) {
        val base = vm.advanced.value.serverUrl.ifBlank { com.fishguard.mobile.net.DEFAULT_SERVER_URL }.trimEnd('/')
        context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(base + path)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    Scaffold(
        containerColor = FishGuardTheme.colors.bg,
        bottomBar = { if (showBar) BottomBar(nav, route) }
    ) { padding ->
        NavHost(
            navController = nav,
            startDestination = "accueil",
            modifier = Modifier.padding(padding)
        ) {
            composable("accueil") {
                val s by vm.home.collectAsState()
                HomeScreen(
                    s,
                    onOpenThreat = { nav.navigate("alerte/$it") },
                    onOpenHistory = { nav.navigate("historique") },
                    onEnableSms = system.enableSms,
                    onEnableNotifications = system.openNotificationAccess,
                    onEnableCalls = system.requestCallScreening,
                    onOpenBlacklist = { nav.switchTab("liste-noire") },
                    onLogin = { nav.navigate("connexion") }
                )
            }
            composable("verifier") {
                val s by vm.check.collectAsState()
                CheckScreen(
                    s,
                    onMode = { if (it == "qr") { vm.setCheckMode(it); system.scanQr() } else vm.setCheckMode(it) },
                    onInput = vm::setCheckInput,
                    onAnalyze = vm::analyzeCheck,
                    onScanQr = system.scanQr,
                    onOpenDetail = { vm.saveCheck { id -> nav.navigate("alerte/$id") } },
                    onReportNumber = { vm.startReport("numero", it); nav.navigate("signaler") }
                )
            }
            composable("liste-noire") {
                val s by vm.blacklist.collectAsState()
                LaunchedEffect(Unit) { vm.refreshBlacklist() }
                BlacklistScreen(
                    s,
                    onBlockCalls = vm::setBlockCalls,
                    onAlertSms = vm::setAlertSms,
                    onQuery = vm::setBlacklistQuery,
                    onRefresh = { vm.refreshBlacklist() },
                    onReport = { vm.startReport(); nav.navigate("signaler") },
                    onLogin = { nav.navigate("connexion") },
                    onUnblock = { vm.unblock(it) }
                )
            }
            composable("compte") {
                val s by vm.account.collectAsState()
                var confirmClear by remember { mutableStateOf(false) }
                AccountScreen(
                    s,
                    onLogin = { nav.navigate("connexion") },
                    onLogout = { vm.logout() },
                    onSms = { on -> vm.setMonitorSms(on); if (on && !s.smsPermission) system.enableSms() },
                    onNotifications = { on ->
                        vm.setMonitorNotifications(on)
                        if (on && !s.notificationAccess) system.openNotificationAccess()
                    },
                    onCalls = system.requestCallScreening,
                    onDetectionMode = vm::setDetectionMode,
                    onTheme = { nav.navigate("theme") },
                    onSensitivity = vm::setSensitivity,
                    onLearn = { nav.navigate("apprendre") },
                    onAdvanced = { nav.navigate("avance") },
                    onClearHistory = { confirmClear = true }
                )
                if (confirmClear) {
                    ConfirmDialog(
                        "Effacer l'historique ?", "Les ${s.historyCount} analyses enregistrées sur ce téléphone seront supprimées.",
                        "Effacer", onConfirm = { vm.clearHistory(); confirmClear = false }, onDismiss = { confirmClear = false }
                    )
                }
            }
            composable("alerte/{id}") { e ->
                val id = e.arguments?.getString("id")?.toLongOrNull() ?: return@composable
                var state by remember { mutableStateOf<VerdictState?>(null) }
                var refresh by remember { mutableIntStateOf(0) }
                LaunchedEffect(id, refresh) {
                    val t = vm.threat(id)
                    state = t?.let { VerdictState(it, it.signals(), vm.isBlocked(it.sender)) }
                    if (t == null) nav.popBackStack()
                }
                state?.let { s ->
                    VerdictScreen(
                        s,
                        onBack = { nav.popBackStack() },
                        onBlockSender = { vm.blockSender(s.threat) { refresh++ } },
                        onReport = { vm.startReport("message", s.threat.fullMessage); nav.navigate("signaler") },
                        onNotScam = { vm.dismissThreat(id) { nav.popBackStack() } }
                    )
                }
            }
            composable("historique") {
                val s by vm.history.collectAsState()
                HistoryScreen(s, onBack = { nav.popBackStack() }, onFilter = vm::setHistoryFilter, onOpen = { nav.navigate("alerte/$it") })
            }
            composable("signaler") {
                val s by vm.report.collectAsState()
                ReportScreen(
                    s,
                    onBack = { nav.popBackStack() },
                    onType = vm::setReportType,
                    onValue = vm::setReportValue,
                    onCategory = vm::setReportCategory,
                    onSend = { vm.sendReport() },
                    onLogin = { nav.navigate("connexion") }
                )
            }
            composable("connexion") {
                val s by vm.login.collectAsState()
                LoginScreen(
                    s,
                    onBack = { nav.popBackStack() },
                    onEmail = vm::setLoginEmail,
                    onPassword = vm::setLoginPassword,
                    onSubmit = { vm.submitLogin { nav.popBackStack() } },
                    onCreateAccount = { openWeb("/register") }
                )
            }
            composable("apprendre") { LearnScreen(onBack = { nav.popBackStack() }) }
            composable("theme") {
                val theme by vm.themeMode.collectAsState()
                ThemeScreen(theme, onBack = { nav.popBackStack() }, onSelect = vm::setTheme)
            }
            composable("avance") {
                val s by vm.advanced.collectAsState()
                AdvancedScreen(
                    s,
                    onBack = { nav.popBackStack() },
                    onServerUrl = vm::setServerUrl,
                    onIgnoreMedia = vm::setIgnoreMedia,
                    onIgnoreGroups = vm::setIgnoreGroups,
                    onCallAssistant = vm::setCallAssistant,
                    onFullScreenSetting = system.openFullScreenSetting,
                    onTestNotification = vm::testNotification
                )
            }
        }
    }
}

private fun NavHostController.switchTab(route: String) = navigate(route) {
    popUpTo(graph.findStartDestination().id) { saveState = true }
    launchSingleTop = true
    restoreState = true
}

@Composable
private fun BottomBar(nav: NavHostController, current: String?) {
    val c = FishGuardTheme.colors
    Column(Modifier.background(c.bg).navigationBarsPadding()) {
        Hairline()
        Row(Modifier.fillMaxWidth().padding(top = 8.dp, bottom = 10.dp)) {
            TABS.forEach { tab ->
                val on = tab.route == current
                Column(
                    Modifier
                        .weight(1f)
                        .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null) { nav.switchTab(tab.route) }
                        .drawBehind {
                            if (on) {
                                val w = size.width * 0.4f
                                drawRect(c.accent, Offset((size.width - w) / 2, -9.dp.toPx()), Size(w, 2.dp.toPx()))
                            }
                        },
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    Icon(tab.icon, contentDescription = null, tint = if (on) c.text else c.mutedDim, modifier = Modifier.size(22.dp))
                    Text(tab.label, style = MaterialTheme.typography.labelSmall.copy(fontSize = MaterialTheme.typography.labelSmall.fontSize * 1.05f),
                        color = if (on) c.text else c.mutedDim, modifier = Modifier.padding(top = 3.dp))
                }
            }
        }
    }
}

@Composable
fun ConfirmDialog(title: String, text: String, confirm: String, onConfirm: () -> Unit, onDismiss: () -> Unit) {
    val c = FishGuardTheme.colors
    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = c.surface,
        titleContentColor = c.text,
        textContentColor = c.muted,
        title = { Text(title) },
        text = { Text(text) },
        confirmButton = { TextButton(onClick = onConfirm) { Text(confirm, color = c.danger) } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Annuler", color = c.text) } }
    )
}

/** Barre du bas sans navigation, pour les captures d'écran des tests. */
@Composable
fun PreviewBottomBar(selected: Int) {
    val c = FishGuardTheme.colors
    Column(Modifier.background(c.bg)) {
        Hairline()
        Row(Modifier.fillMaxWidth().padding(top = 8.dp, bottom = 10.dp)) {
            TABS.forEachIndexed { i, tab ->
                val on = i == selected
                Column(
                    Modifier.weight(1f).drawBehind {
                        if (on) {
                            val w = size.width * 0.4f
                            drawRect(c.accent, Offset((size.width - w) / 2, -9.dp.toPx()), Size(w, 2.dp.toPx()))
                        }
                    },
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    Icon(tab.icon, contentDescription = null, tint = if (on) c.text else c.mutedDim, modifier = Modifier.size(22.dp))
                    Text(tab.label, style = MaterialTheme.typography.labelSmall, color = if (on) c.text else c.mutedDim,
                        modifier = Modifier.padding(top = 3.dp))
                }
            }
        }
    }
}
