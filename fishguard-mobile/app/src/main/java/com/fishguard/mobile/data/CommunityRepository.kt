package com.fishguard.mobile.data

import com.fishguard.mobile.net.ApiError
import com.fishguard.mobile.net.FishGuardApi
import com.fishguard.mobile.net.FishGuardClient
import com.fishguard.mobile.net.LoginRequest
import com.fishguard.mobile.net.MeResponse
import com.fishguard.mobile.net.MyReportsResponse
import com.fishguard.mobile.net.ReportRequest
import com.fishguard.mobile.net.ReportResponse
import kotlinx.coroutines.flow.first

/** Une correspondance trouvée dans la liste noire, avec le passage à surligner. */
data class BlacklistMatch(
    val kind: String,
    val value: String,
    val excerpt: String,
    val reports: Int,
    val categoryLabel: String?
)

/**
 * Tout ce qui parle au site : compte, liste noire communautaire, signalements.
 * Les lectures de la liste noire se font sur la copie locale (Room), pour
 * fonctionner hors ligne et avant qu'un appel sonne.
 */
class CommunityRepository(
    private val db: AppDatabase,
    private val settings: SettingsRepository
) {
    private suspend fun api(): FishGuardApi =
        FishGuardClient.create(settings.serverUrl.first(), settings.apiKey.first())

    suspend fun isLoggedIn() = settings.apiKey.first().isNotBlank()

    // ---------------------------------------------------------------- compte
    suspend fun login(email: String, password: String, device: String): Result<String> {
        val old = settings.apiKey.first().ifBlank { null }
        val api = FishGuardClient.create(settings.serverUrl.first(), null)
        return FishGuardClient.call { api.login(LoginRequest(email.trim(), password, device, old)) }
            .mapCatching { r ->
                val key = r.apiKey ?: throw ApiError("Réponse inattendue du serveur")
                val name = r.userName?.ifBlank { null } ?: email.substringBefore('@')
                settings.setAccount(key, name)
                name
            }
    }

    suspend fun logout() {
        if (isLoggedIn()) {
            val api = api()
            FishGuardClient.call { api.logout() } // la clé est oubliée même hors ligne
        }
        settings.clearAccount()
    }

    suspend fun me(): Result<MeResponse> {
        val api = api()
        return FishGuardClient.call { api.me() }
    }

    // ---------------------------------------------------------- liste noire
    /** Télécharge la liste noire confirmée et remplace la copie locale. */
    suspend fun syncBlacklist(): Result<Int> {
        if (!isLoggedIn()) return Result.failure(ApiError("Connectez-vous pour recevoir la liste noire"))
        val api = api()
        return FishGuardClient.call { api.blacklist() }.mapCatching { r ->
            val entries = r.elements.orEmpty().mapNotNull { e ->
                val kind = e.type ?: return@mapNotNull null
                val value = e.valeur ?: return@mapNotNull null
                CommunityEntryEntity(kind, value, e.categorie, e.categorieLabel, e.signalements ?: 0, e.dernierSignalement)
            }
            db.communityDao().replaceAll(entries)
            settings.setBlacklistSyncedAt(System.currentTimeMillis())
            entries.size
        }
    }

    suspend fun findNumber(raw: String): CommunityEntryEntity? {
        val keys = Normalize.numberKeys(raw)
        if (keys.isEmpty()) return null
        return db.communityDao().find("numero", keys).firstOrNull()
    }

    /** Expéditeur, liens et numéros d'un message présents dans la liste noire. */
    suspend fun matchesIn(text: String, sender: String?): List<BlacklistMatch> {
        val dao = db.communityDao()
        val out = mutableListOf<BlacklistMatch>()
        if (!sender.isNullOrBlank()) {
            findNumber(sender)?.let { out += BlacklistMatch("numero", it.value, "", it.reports, it.categoryLabel) }
        }
        for (link in Normalize.linksIn(text)) {
            val keys = Normalize.linkKeys(link)
            if (keys.isEmpty()) continue
            dao.find("lien", keys).firstOrNull()?.let {
                out += BlacklistMatch("lien", it.value, link, it.reports, it.categoryLabel)
            }
        }
        for ((value, excerpt) in Normalize.numbersIn(text)) {
            dao.find("numero", listOf(value)).firstOrNull()?.let {
                out += BlacklistMatch("numero", it.value, excerpt, it.reports, it.categoryLabel)
            }
        }
        return out.distinctBy { it.kind to it.value }
    }

    suspend fun search(query: String): List<CommunityEntryEntity> {
        val q = query.trim()
        if (q.length < 3) return emptyList()
        val number = Normalize.number(q)
        return db.communityDao().search(number ?: q.lowercase().removePrefix("www."))
    }

    // ------------------------------------------------- numéros bloqués (local)
    /**
     * Ajoute un numéro à la liste du téléphone (filtrage immédiat des appels,
     * même hors ligne). Avec `alsoReport`, il est aussi signalé à la communauté
     * si un compte est connecté.
     */
    suspend fun addLocalNumber(
        number: String,
        note: String,
        source: String = "MANUAL",
        linkedScore: Int? = null,
        alsoReport: Boolean = false
    ) {
        val keys = Normalize.numberKeys(number)
        if (keys.isEmpty()) return
        val dao = db.scamNumberDao()
        if (dao.findByAnyKey(keys) == null) {
            dao.insert(
                ScamNumberEntity(
                    number = number.trim(),
                    normalizedNumber = keys.first(),
                    note = note.trim(),
                    reportedAt = System.currentTimeMillis(),
                    source = source,
                    linkedScore = linkedScore
                )
            )
        }
        if (alsoReport && isLoggedIn()) report("numero", number, null)
    }

    // --------------------------------------------------------- signalements
    suspend fun myReports(): Result<MyReportsResponse> {
        if (!isLoggedIn()) return Result.failure(ApiError("Connectez-vous pour suivre vos signalements"))
        val api = api()
        return FishGuardClient.call { api.myReports() }
    }

    /** type : "numero", "lien" ou "message". */
    suspend fun report(type: String, value: String, category: String?): Result<ReportResponse> {
        if (!isLoggedIn()) return Result.failure(ApiError("Connectez-vous à votre compte FishGuard pour signaler"))
        val api = api()
        return FishGuardClient.call { api.report(ReportRequest(type, value, category)) }
    }
}

/** Catégories du site (signalements.CATEGORIES), dans le même ordre. */
val REPORT_CATEGORIES = listOf(
    "mobile_money" to "Mobile Money (Flooz, TMoney, MoMo…)",
    "faux_transfert" to "Faux transfert « envoyé par erreur »",
    "fausse_admin" to "Fausse administration ou faux service client",
    "faux_gain" to "Faux gain, faux sondage, faux concours",
    "emploi" to "Fausse offre d'emploi",
    "faux_site" to "Faux site de banque, d'opérateur ou de livraison",
    "autre" to "Autre arnaque"
)
