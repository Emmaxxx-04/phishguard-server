package com.fishguard.mobile.detection

/** Niveau de risque calculé pour un message analysé. */
enum class RiskLevel { SAFE, LOW, MEDIUM, HIGH, CRITICAL }

/**
 * Un indice détecté, avec les passages du texte qui l'ont déclenché (surlignés
 * dans l'écran de verdict). `level` suit l'API du site : "high" (signe grave),
 * "medium" (signe d'alerte), "low" (indice).
 *
 * `level` et `excerpts` sont nullables : l'historique enregistré avant la
 * version 0.2.0 ne les contient pas, et Gson laisse alors ces champs à null.
 */
data class ThreatSignal(
    val category: String,
    val explanation: String,
    val weight: Int,
    val level: String? = null,
    val excerpts: List<String>? = null
) {
    fun levelOrDefault(): String = level ?: when {
        weight >= 25 -> "high"
        weight >= 12 -> "medium"
        else -> "low"
    }
}

data class DetectionResult(
    val sourceApp: String,
    val originalText: String,
    val score: Int,
    val riskLevel: RiskLevel,
    val signals: List<ThreatSignal>,
    val engine: String,
    val advice: List<String> = emptyList()
) {
    companion object {
        fun scoreToLevel(score: Int): RiskLevel = when {
            score >= 80 -> RiskLevel.CRITICAL
            score >= 55 -> RiskLevel.HIGH
            score >= 30 -> RiskLevel.MEDIUM
            score >= 12 -> RiskLevel.LOW
            else -> RiskLevel.SAFE
        }
    }
}
