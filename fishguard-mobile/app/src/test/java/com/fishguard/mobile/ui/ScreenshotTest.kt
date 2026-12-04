package com.fishguard.mobile.ui

import android.graphics.Bitmap
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.activity.ComponentActivity
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import com.fishguard.mobile.calls.SuspectCallInfo
import com.fishguard.mobile.data.CommunityEntryEntity
import com.fishguard.mobile.data.ScamNumberEntity
import com.fishguard.mobile.data.ThreatEntity
import com.fishguard.mobile.detection.DetectionResult
import com.fishguard.mobile.detection.RiskLevel
import com.fishguard.mobile.detection.ThreatSignal
import com.fishguard.mobile.net.MyReport
import com.fishguard.mobile.ui.account.AccountScreen
import com.fishguard.mobile.ui.account.AccountState
import com.fishguard.mobile.ui.account.LoginScreen
import com.fishguard.mobile.ui.account.LoginState
import com.fishguard.mobile.ui.account.ThemeScreen
import com.fishguard.mobile.ui.blacklist.BlacklistScreen
import com.fishguard.mobile.ui.blacklist.BlacklistState
import com.fishguard.mobile.ui.blacklist.ReportScreen
import com.fishguard.mobile.ui.blacklist.ReportState
import com.fishguard.mobile.ui.call.SuspectCallScreen
import com.fishguard.mobile.ui.check.CheckResult
import com.fishguard.mobile.ui.check.CheckScreen
import com.fishguard.mobile.ui.check.CheckState
import com.fishguard.mobile.ui.home.Guard
import com.fishguard.mobile.ui.home.HomeScreen
import com.fishguard.mobile.ui.home.HomeState
import com.fishguard.mobile.ui.onboarding.OnboardingScreen
import com.fishguard.mobile.ui.theme.FishGuardTheme
import com.fishguard.mobile.ui.verdict.VerdictScreen
import com.fishguard.mobile.ui.verdict.VerdictState
import com.fishguard.mobile.ui.navigation.PreviewBottomBar
import com.google.gson.Gson
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File
import java.util.Calendar

/**
 * Dessine chaque écran avec des données d'exemple et l'enregistre en PNG dans
 * app/build/captures/ (artefact « captures » de la CI GitHub). Pas d'émulateur :
 * Robolectric rend les écrans Compose sur la JVM.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w360dp-h780dp-xxhdpi")
class ScreenshotTest {

    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()

    private val now = Calendar.getInstance().apply { set(2026, 11, 1, 9, 41) }.timeInMillis
    private fun at(h: Int, m: Int, daysAgo: Int = 0) =
        Calendar.getInstance().apply { timeInMillis = now; add(Calendar.DAY_OF_MONTH, -daysAgo); set(Calendar.HOUR_OF_DAY, h); set(Calendar.MINUTE, m) }.timeInMillis

    private val flooz = "Cher client, votre compte Flooz sera bloqué sous 24h. Pour le réactiver, envoyez le code reçu par SMS au 90 12 34 56."
    private val floozSignals = listOf(
        ThreatSignal("Demande de code secret", "Aucun opérateur ne demande le code reçu par SMS : celui qui l'obtient peut vider votre compte.", 0, "high", listOf("envoyez le code reçu")),
        ThreatSignal("Numéro personnel déguisé en opérateur", "Flooz n'écrit que depuis ses numéros courts, jamais depuis un portable.", 0, "high", listOf("90 12 34 56", "Flooz")),
        ThreatSignal("Pression du temps", "« Bloqué sous 24h » : pour vous empêcher de vérifier.", 0, "medium", listOf("bloqué sous 24h"))
    )

    private fun threat(id: Long, sender: String, source: String, text: String, score: Int, t: Long, signals: List<ThreatSignal> = emptyList()) =
        ThreatEntity(id, t, source, sender, text.take(120), text, score, DetectionResult.scoreToLevel(score).name, "serveur", Gson().toJson(signals))

    private val alerts = listOf(
        threat(1, "+228 90 12 34 56", "SMS", flooz, 96, at(8, 12), floozSignals),
        threat(2, "Kossi", "WhatsApp", "Bonjour, j'ai envoyé 15 000 F par erreur sur votre numéro, renvoyez svp", 48, at(19, 3, 1)),
        threat(3, "+228 70 45 12 88", "Appel", "Appel d'un numéro signalé", 88, at(18, 40, 2))
    )

    /** Clair par défaut depuis 0.2.1, comme l'appli. */
    private fun shot(name: String, theme: String = "glacier", content: @Composable () -> Unit) {
        compose.setContent {
            FishGuardTheme(themeId = theme) {
                Surface(Modifier.fillMaxSize()) { Box(Modifier.fillMaxSize()) { content() } }
            }
        }
        compose.waitForIdle()
        // Rendu logiciel de la fenêtre (captureToImage n'est pas fiable sous Robolectric).
        val view = compose.activity.window.decorView
        val bitmap = Bitmap.createBitmap(view.width, view.height, Bitmap.Config.ARGB_8888)
        view.draw(android.graphics.Canvas(bitmap))
        val dir = File("build/captures").apply { mkdirs() }
        File(dir, "$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    private val home = HomeState(
        userName = "Emmanuel", loggedIn = true, sms = Guard.ON, notifications = Guard.ON, calls = Guard.ON,
        blacklistNumbers = 1248, blacklistSyncedAt = now - 2 * 3_600_000L, analyzed = 214, scams = 9, flaggedCalls = 3,
        lastScamAt = alerts[0].timestamp, recentAlerts = alerts, now = now
    )

    @Composable
    private fun HomeWithBar(state: HomeState) = Column(Modifier.fillMaxSize()) {
        Box(Modifier.weight(1f)) { HomeScreen(state, {}, {}, {}, {}, {}, {}, {}) }
        PreviewBottomBar(0)
    }

    @Test fun accueil() = shot("1-accueil") { HomeWithBar(home) }

    @Test fun accueilSombre() = shot("7-accueil-sombre", theme = "aubergine") { HomeWithBar(home) }

    @Test fun accueilAActiver() = shot("9-accueil-premier-lancement") {
        HomeWithBar(HomeState(sms = Guard.ON, notifications = Guard.TODO, calls = Guard.TODO, now = now))
    }

    @Test fun verdict() = shot("2-verdict-sms") {
        VerdictScreen(VerdictState(alerts[0], floozSignals, now = now), {}, {}, {}, {})
    }

    @Test fun verdictSombre() = shot("8-verdict-sombre", theme = "aubergine") {
        VerdictScreen(VerdictState(alerts[0], floozSignals, now = now), {}, {}, {}, {})
    }

    @Test fun verifier() = shot("3-verifier") {
        val text = "Bonjour, j'ai envoyé 15 000 F sur votre numéro par erreur, c'était pour ma maman qui est malade. Pouvez-vous me les renvoyer svp ? Que Dieu vous bénisse."
        val r = DetectionResult("Vérification", text, 48, RiskLevel.MEDIUM, listOf(ThreatSignal("Faux transfert", "", 0, "medium")), "serveur")
        Column(Modifier.fillMaxSize()) {
            Box(Modifier.weight(1f)) {
                CheckScreen(CheckState(input = text, result = CheckResult.Analysis(r), serverUsed = true), {}, {}, {}, {}, {}, {})
            }
            PreviewBottomBar(1)
        }
    }

    @Test fun appelSuspect() = shot("4-appel-suspect") {
        SuspectCallScreen(
            SuspectCallInfo("+228 70 45 12 88", 88, 23, "Mobile Money (Flooz, TMoney, MoMo…)", "2026-11-30 18:40:00", true, null),
            blocked = false, canEndCall = true, onDecline = {}, onAnswer = {}, onClose = {}
        )
    }

    @Test fun listeNoire() = shot("5-liste-noire") {
        Column(Modifier.fillMaxSize()) {
            Box(Modifier.weight(1f)) {
                BlacklistScreen(
                    BlacklistState(
                        loggedIn = true, numbers = 1248, links = 312, syncedAt = now - 2 * 3_600_000L, now = now,
                        myReports = listOf(
                            MyReport("numero", "+228 90 12 34 56", "confirme", "mobile_money", "Mobile Money (Flooz, TMoney, MoMo…)", 14, null),
                            MyReport("numero", "+228 93 07 61 20", "en_attente", "faux_transfert", "Faux transfert « envoyé par erreur »", 2, null),
                            MyReport("lien", "flooz-verif.xyz", "confirme", "faux_site", "Faux site de banque, d'opérateur ou de livraison", 9, null)
                        )
                    ),
                    {}, {}, {}, {}, {}, {}, {}
                )
            }
            PreviewBottomBar(2)
        }
    }

    @Test fun compte() = shot("6-compte") {
        Column(Modifier.fillMaxSize()) {
            Box(Modifier.weight(1f)) {
                AccountScreen(
                    AccountState(loggedIn = true, userName = "Emmanuel", callsRole = true, historyCount = 214, version = "0.2.0"),
                    {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}
                )
            }
            PreviewBottomBar(3)
        }
    }

    @Test fun connexion() = shot("10-connexion") {
        LoginScreen(LoginState(email = "emmanuel@exemple.tg", password = "secret", error = null), {}, {}, {}, {}, {})
    }

    @Test fun signaler() = shot("11-signaler") {
        ReportScreen(ReportState(type = "numero", value = "+228 93 07 61 20", category = "faux_transfert"), {}, {}, {}, {}, {}, {})
    }

    @Test fun theme() = shot("14-theme") { ThemeScreen("glacier", {}, {}) }

    @Test fun themeLagune() = shot("15-theme-lagune", theme = "lagune") { ThemeScreen("lagune", {}, {}) }

    /** L'accueil dans chacun des thèmes (t-<id>.png), pour les comparer. Un test par
     *  thème : setContent ne peut être appelé qu'une fois par test. */
    @Test fun accueilGlacier() = shot("t-glacier", theme = "glacier") { HomeWithBar(home) }
    @Test fun accueilClair() = shot("t-clair", theme = "clair") { HomeWithBar(home) }
    @Test fun accueilVertTogo() = shot("t-vert-togo", theme = "vert-togo") { HomeWithBar(home) }
    @Test fun accueilCobalt() = shot("t-cobalt", theme = "cobalt") { HomeWithBar(home) }
    @Test fun accueilAubergine() = shot("t-aubergine", theme = "aubergine") { HomeWithBar(home) }
    @Test fun accueilBleuNuit() = shot("t-bleu-nuit", theme = "bleu-nuit") { HomeWithBar(home) }
    @Test fun accueilCharbon() = shot("t-charbon", theme = "charbon") { HomeWithBar(home) }
    @Test fun accueilGraphite() = shot("t-graphite", theme = "graphite") { HomeWithBar(home) }
    @Test fun accueilLagune() = shot("t-lagune", theme = "lagune") { HomeWithBar(home) }
    @Test fun accueilPetrole() = shot("t-petrole", theme = "petrole") { HomeWithBar(home) }
    @Test fun accueilTerre() = shot("t-terre", theme = "terre") { HomeWithBar(home) }
    @Test fun accueilFramboise() = shot("t-framboise", theme = "framboise") { HomeWithBar(home) }
    @Test fun accueilRosePoudre() = shot("t-rose-poudre", theme = "rose-poudre") { HomeWithBar(home) }
    @Test fun accueilBoisDeRose() = shot("t-bois-de-rose", theme = "bois-de-rose") { HomeWithBar(home) }

    @Test fun bienvenue() = shot("12-bienvenue") { OnboardingScreen {} }

    @Test fun recherche() = shot("13-liste-noire-recherche") {
        BlacklistScreen(
            BlacklistState(
                loggedIn = true, numbers = 1248, links = 312, syncedAt = now - 600_000L, now = now, query = "90 12",
                searchResults = listOf(CommunityEntryEntity("numero", "+22890123456", "mobile_money", "Mobile Money (Flooz, TMoney, MoMo…)", 14, null)),
                myNumbers = listOf(ScamNumberEntity(1, "+228 96 55 44 33", "+22896554433", "M'a demandé mon code", now))
            ),
            {}, {}, {}, {}, {}, {}, {}
        )
    }
}
