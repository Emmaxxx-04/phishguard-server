package com.fishguard.mobile.detection

import com.fishguard.mobile.data.BlacklistMatch
import com.fishguard.mobile.net.AnalyzeResponse
import com.fishguard.mobile.net.Indicator
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class DetectionEngineTest {

    @Test
    fun `le score du serveur entre 0 et 1 devient un score sur 100`() {
        val r = DetectionEngine.fromServer(
            "SMS", "texte",
            AnalyzeResponse(
                score = 0.87, label = "PHISHING", reasons = listOf("x"),
                indicators = listOf(Indicator("credentials", "high", "Demande de code secret", "Pourquoi", listOf("le code reçu"))),
                advice = listOf("Ne répondez pas."), community = null
            )
        )
        assertEquals(87, r.score)
        assertEquals(RiskLevel.CRITICAL, r.riskLevel)
        assertEquals("Demande de code secret", r.signals.single().category)
        assertEquals("high", r.signals.single().level)
        assertEquals(listOf("le code reçu"), r.signals.single().excerpts)
        assertEquals("serveur", r.engine)
    }

    @Test
    fun `sans fiches, les raisons du serveur servent d'explication`() {
        val r = DetectionEngine.fromServer(
            "SMS", "t",
            AnalyzeResponse(0.4, "SUSPECT", listOf("Lien raccourci", "Score du modele ML (TF-IDF): 0.40"), null, null, null)
        )
        assertEquals(40, r.score)
        assertEquals(listOf("Lien raccourci"), r.signals.map { it.category })
    }

    @Test
    fun `un numero en liste noire suffit a conclure`() {
        val base = RuleBasedDetector().analyze("SMS", "Bonjour, rappelez-moi")
        val r = DetectionEngine.withBlacklist(base, listOf(BlacklistMatch("numero", "+22890123456", "90 12 34 56", 5, null)))
        assertTrue(r.score >= 90)
        assertEquals("Signalé par la communauté FishGuard", r.signals.first().category)
        assertEquals(listOf("90 12 34 56"), r.signals.first().excerpts)
    }

    @Test
    fun `les anciens indices sans niveau restent lisibles`() {
        assertEquals("high", ThreatSignal("a", "b", 30).levelOrDefault())
        assertEquals("low", ThreatSignal("a", "b", 5).levelOrDefault())
    }
}
