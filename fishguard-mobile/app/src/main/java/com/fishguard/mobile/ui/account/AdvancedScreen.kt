package com.fishguard.mobile.ui.account

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.ui.components.*
import com.fishguard.mobile.ui.theme.FishGuardTheme

data class AdvancedState(
    val serverUrl: String = "",
    val ignoreMedia: Boolean = true,
    val ignoreGroupSummaries: Boolean = true,
    val callAssistant: Boolean = true
)

@Composable
fun AdvancedScreen(
    state: AdvancedState,
    onBack: () -> Unit,
    onServerUrl: (String) -> Unit,
    onIgnoreMedia: (Boolean) -> Unit,
    onIgnoreGroups: (Boolean) -> Unit,
    onCallAssistant: (Boolean) -> Unit,
    onFullScreenSetting: () -> Unit,
    onTestNotification: () -> Unit
) {
    val c = FishGuardTheme.colors
    var url by remember(state.serverUrl) { mutableStateOf(state.serverUrl) }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 18.dp)) {
        BackHeader("Réglages avancés", onBack)

        SectionLabel("Notifications analysées")
        FlatList {
            ListRow("Ignorer photos, stickers et vocaux", "Sans texte, rien à vérifier") { FgSwitch(state.ignoreMedia, onIgnoreMedia) }
            ListRow("Ignorer les résumés de groupe", "Évite d'analyser deux fois") { FgSwitch(state.ignoreGroupSummaries, onIgnoreGroups) }
        }

        SectionLabel("Appels")
        FlatList {
            ListRow("Proposer l'écoute pendant l'appel", "Haut-parleur, transcription hors ligne") { FgSwitch(state.callAssistant, onCallAssistant) }
            ListRow("Affichage par-dessus l'écran", "Nécessaire sur Android 14 pour l'écran Appel suspect", onClick = onFullScreenSetting) { Chevron() }
        }

        SectionLabel("Alertes")
        FgButton("Envoyer une alerte de test", onTestNotification, kind = ButtonKind.SECONDARY)

        SectionLabel("Serveur")
        OutlinedTextField(
            value = url, onValueChange = { url = it }, singleLine = true, label = { Text("Adresse du serveur") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
            shape = RoundedCornerShape(8.dp), colors = fgTextFieldColors(), modifier = Modifier.fillMaxWidth()
        )
        Text("Pour les tests de l'équipe seulement. Laissez vide pour fishguard.me.",
            style = MaterialTheme.typography.bodySmall, color = c.mutedDim, modifier = Modifier.padding(top = 6.dp, bottom = 10.dp))
        FgButton("Enregistrer l'adresse", { onServerUrl(url) }, kind = ButtonKind.SECONDARY, enabled = url != state.serverUrl)
        Spacer(Modifier.height(24.dp))
    }
}
