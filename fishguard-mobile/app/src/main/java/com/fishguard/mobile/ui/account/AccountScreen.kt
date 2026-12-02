package com.fishguard.mobile.ui.account

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.ui.components.*
import com.fishguard.mobile.ui.theme.FishGuardTheme

data class AccountState(
    val loggedIn: Boolean = false,
    val userName: String = "",
    val serverHost: String = "fishguard.me",
    val sms: Boolean = true,
    val smsPermission: Boolean = true,
    val notifications: Boolean = true,
    val notificationAccess: Boolean = true,
    val callsRole: Boolean = false,
    val detectionMode: String = "BACKEND_PREFERRED",
    val themeMode: String = "SYSTEM",
    val sensitivity: String = "NORMAL",
    val historyCount: Int = 0,
    val version: String = ""
)

@Composable
fun AccountScreen(
    state: AccountState,
    onLogin: () -> Unit,
    onLogout: () -> Unit,
    onSms: (Boolean) -> Unit,
    onNotifications: (Boolean) -> Unit,
    onCalls: () -> Unit,
    onDetectionMode: (String) -> Unit,
    onTheme: (String) -> Unit,
    onSensitivity: (String) -> Unit,
    onLearn: () -> Unit,
    onAdvanced: () -> Unit,
    onClearHistory: () -> Unit
) {
    val c = FishGuardTheme.colors
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 18.dp)) {
        ScreenTitle("Compte")
        Spacer(Modifier.height(12.dp))
        Hairline()
        Row(Modifier.fillMaxWidth().padding(vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier.size(40.dp).clip(RoundedCornerShape(8.dp)).background(c.surface2)
                    .border(1.dp, c.line2, RoundedCornerShape(8.dp)),
                contentAlignment = Alignment.Center
            ) {
                Text(state.userName.firstOrNull()?.uppercase() ?: "?", style = MaterialTheme.typography.titleMedium, color = c.text)
            }
            Column(Modifier.weight(1f).padding(start = 12.dp)) {
                if (state.loggedIn) {
                    Text(state.userName, style = MaterialTheme.typography.titleSmall, color = c.text)
                    Text("Connecté à ${state.serverHost}", style = MaterialTheme.typography.bodySmall, color = c.muted)
                } else {
                    Text("Pas connecté", style = MaterialTheme.typography.titleSmall, color = c.text)
                    Text("Liste noire et analyse serveur avec un compte", style = MaterialTheme.typography.bodySmall, color = c.muted)
                }
            }
            if (state.loggedIn) TextLink("Déconnexion", onLogout) else TextLink("Se connecter", onLogin, color = c.text)
        }
        Hairline()

        SectionLabel("Protections")
        FlatList {
            ListRow("SMS", if (state.smsPermission) "Lecture des SMS reçus" else "Autorisation SMS à accorder") {
                FgSwitch(state.sms && state.smsPermission, onSms)
            }
            ListRow("Notifications", if (state.notificationAccess) "WhatsApp, Telegram, Messenger" else "Accès aux notifications à autoriser") {
                FgSwitch(state.notifications && state.notificationAccess, onNotifications)
            }
            ListRow("Appels", if (state.callsRole) "Filtrage des numéros signalés" else "Rôle « Filtrage des appels » à accorder",
                onClick = onCalls) {
                FgSwitch(state.callsRole) { onCalls() }
            }
        }

        SectionLabel("Analyse")
        Text("Où analyser", style = MaterialTheme.typography.bodyMedium, color = c.text)
        Segmented(
            listOf("LOCAL_ONLY" to "Téléphone", "BACKEND_PREFERRED" to "Téléphone + serveur"),
            state.detectionMode, onDetectionMode, Modifier.padding(top = 6.dp)
        )
        Text(
            if (state.detectionMode == "LOCAL_ONLY") "Rien ne quitte le téléphone. Les explications sont moins détaillées."
            else if (state.loggedIn) "Le texte d'un message est envoyé au serveur FishGuard, puis supprimé après 90 jours."
            else "Le serveur ne sera utilisé qu'une fois votre compte connecté.",
            style = MaterialTheme.typography.bodySmall, color = c.mutedDim, modifier = Modifier.padding(top = 6.dp, bottom = 14.dp)
        )
        Text("Sensibilité", style = MaterialTheme.typography.bodyMedium, color = c.text)
        Segmented(
            listOf("LOW" to "Basse", "NORMAL" to "Normale", "HIGH" to "Élevée"),
            state.sensitivity, onSensitivity, Modifier.padding(top = 6.dp, bottom = 14.dp)
        )
        Text("Thème", style = MaterialTheme.typography.bodyMedium, color = c.text)
        Segmented(
            listOf("SYSTEM" to "Téléphone", "DARK" to "Sombre", "LIGHT" to "Clair"),
            state.themeMode, onTheme, Modifier.padding(top = 6.dp)
        )

        SectionLabel("Plus")
        FlatList {
            ListRow("Apprendre à repérer une arnaque", "Fiches courtes, disponibles hors ligne", onClick = onLearn) { Chevron() }
            ListRow("Réglages avancés", "Serveur, notifications ignorées, test d'alerte", onClick = onAdvanced) { Chevron() }
        }

        SectionLabel("Données")
        FlatList {
            ListRow("Historique", "${state.historyCount} analyses · gardées 90 jours sur le téléphone") {
                TextLink("Effacer", onClearHistory, color = c.danger)
            }
        }
        Text("FishGuard ${state.version}", style = MaterialTheme.typography.bodySmall, color = c.mutedDim,
            modifier = Modifier.padding(top = 16.dp, bottom = 24.dp))
    }
}
