package com.fishguard.mobile.detection

import com.fishguard.mobile.data.BlacklistMatch
import com.fishguard.mobile.data.Normalize
import com.fishguard.mobile.net.AnalyzeRequest
import com.fishguard.mobile.net.AnalyzeResponse
import com.fishguard.mobile.net.FishGuardClient
import kotlin.math.roundToInt

enum class DetectionMode { LOCAL_ONLY, BACKEND_PREFERRED }

/**
 * Point d'entrée unique (SMS, notifications, écran Vérifier). L'analyse locale
 * tourne toujours (rapide, hors ligne). Si un compte est connecté et que le
 * mode le permet, le serveur FishGuard est aussi interrogé, avec repli
 * silencieux sur le résultat local en cas d'échec réseau. La liste noire
 * communautaire (copie locale) l'emporte sur les deux.
 */
class DetectionEngine(
    private val localDetector: RuleBasedDetector = RuleBasedDetector()
) {

    suspend fun analyze(
        sourceApp: String,
        text: String,
        sender: String = "",
        sensitivity: Sensitivity = Sensitivity.NORMAL,
        mode: DetectionMode,
        serverUrl: String?,
        apiKey: String?,
        channel: String = channelFor(sourceApp),
        blacklist: List<BlacklistMatch> = emptyList()
    ): DetectionResult {
        val local = localDetector.analyze(sourceApp, text, sender, sensitivity)

        var result = local
        if (mode == DetectionMode.BACKEND_PREFERRED && !serverUrl.isNullOrBlank() && !apiKey.isNullOrBlank()) {
            val api = FishGuardClient.create(serverUrl, apiKey, timeoutSeconds = 5)
            val remote = FishGuardClient.call {
                api.analyze(AnalyzeRequest(text = text, channel = channel, sender = sender.ifBlank { "inconnu" }))
            }.getOrNull()
            if (remote != null) {
                val server = fromServer(sourceApp, text, remote)
                // Le serveur explique mieux (fiches du site) : on le garde dès qu'il
                // est au moins aussi inquiet. Sinon on garde l'alerte locale : mieux
                // vaut une fausse alerte de plus qu'une arnaque manquée.
                result = if (server.score >= local.score) server else local.copy(advice = server.advice)
            }
        }
        return withBlacklist(result, blacklist)
    }

    companion object {
        /** Canal transmis au serveur (voir api_analyze dans app.py). */
        fun channelFor(sourceApp: String): String = when (sourceApp.lowercase()) {
            "sms" -> "sms"
            "whatsapp" -> "whatsapp"
            "lien" -> "url-check"
            else -> "message-check"
        }

        /** Le serveur renvoie un score entre 0 et 1 et des fiches d'explication. */
        fun fromServer(sourceApp: String, text: String, r: AnalyzeResponse): DetectionResult {
            val raw = r.score ?: 0.0
            val score = (if (raw <= 1.0) raw * 100 else raw).roundToInt().coerceIn(0, 100)
            val signals = r.indicators.orEmpty().filter { !it.title.isNullOrBlank() }.map {
                ThreatSignal(
                    category = it.title.orEmpty(),
                    explanation = it.why.orEmpty(),
                    weight = 0,
                    level = it.level ?: "low",
                    excerpts = it.excerpts.orEmpty()
                )
            }.ifEmpty {
                r.reasons.orEmpty()
                    .filter { it.isNotBlank() && !it.startsWith("Aucun indicateur") && !it.startsWith("Score du modele") }
                    .map { ThreatSignal(category = it, explanation = "", weight = 0, level = if (score >= 55) "high" else "medium") }
            }
            return DetectionResult(
                sourceApp = sourceApp,
                originalText = text,
                score = score,
                riskLevel = DetectionResult.scoreToLevel(score),
                signals = signals,
                engine = "serveur",
                advice = r.advice.orEmpty()
            )
        }

        /** Un lien ou un numéro confirmé par la communauté suffit à conclure (comme sur le site). */
        fun withBlacklist(result: DetectionResult, matches: List<BlacklistMatch>): DetectionResult {
            if (matches.isEmpty()) return result
            val already = result.signals.any { it.category.startsWith("Signalé par la communauté") }
            val what = matches.joinToString(" ; ") { m ->
                val label = if (m.kind == "numero") "Numéro ${Normalize.formatNumber(m.value)}" else "Lien ${m.value}"
                val n = m.reports
                "$label ($n signalement${if (n > 1) "s" else ""})"
            }
            val signal = ThreatSignal(
                category = "Signalé par la communauté FishGuard",
                explanation = "Des utilisateurs de FishGuard ont déjà signalé cet expéditeur, ce lien ou ce numéro, et le signalement a été confirmé. $what.",
                weight = 40,
                level = "high",
                excerpts = matches.map { it.excerpt }.filter { it.isNotBlank() }
            )
            val score = maxOf(result.score, 90)
            return result.copy(
                score = score,
                riskLevel = DetectionResult.scoreToLevel(score),
                signals = if (already) result.signals else listOf(signal) + result.signals
            )
        }
    }
}
