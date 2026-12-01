package com.fishguard.mobile.ui.blacklist

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.RadioButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.data.REPORT_CATEGORIES
import com.fishguard.mobile.net.ReportedEntry
import com.fishguard.mobile.ui.components.*
import com.fishguard.mobile.ui.theme.FishGuardTheme

data class ReportState(
    val type: String = "numero",
    val value: String = "",
    val category: String? = null,
    val sending: Boolean = false,
    val error: String? = null,
    val done: List<ReportedEntry>? = null,
    val loggedIn: Boolean = true
)

/** Signaler un numéro, un lien ou un message : même formulaire que /signaler sur le site. */
@Composable
fun ReportScreen(
    state: ReportState,
    onBack: () -> Unit,
    onType: (String) -> Unit,
    onValue: (String) -> Unit,
    onCategory: (String) -> Unit,
    onSend: () -> Unit,
    onLogin: () -> Unit
) {
    val c = FishGuardTheme.colors
    Column(Modifier.fillMaxSize()) {
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 18.dp)) {
            BackHeader("Signaler une arnaque", onBack)
            val done = state.done
            if (done != null) {
                Text("Merci, c'est enregistré.", style = MaterialTheme.typography.titleLarge, color = c.text, modifier = Modifier.padding(top = 8.dp))
                Text(
                    "Une fiche est confirmée quand ${done.firstOrNull()?.seuil ?: 3} comptes différents l'ont signalée. Elle rejoint alors la liste noire de tous les utilisateurs.",
                    style = MaterialTheme.typography.bodyMedium, color = c.muted, modifier = Modifier.padding(top = 4.dp)
                )
                SectionLabel("Fiches")
                FlatList {
                    done.forEach { f ->
                        val confirmed = f.statut == "confirme"
                        ListRow(f.affichage.orEmpty(), "${f.signalements ?: 1} signalement(s) sur ${f.seuil ?: 3}") {
                            Tag(if (confirmed) "Confirmé" else "En attente", if (confirmed) TagKind.SAFE else TagKind.WARN)
                        }
                    }
                }
                return@Column
            }
            Segmented(
                listOf("numero" to "Numéro", "lien" to "Lien", "message" to "Message"),
                state.type, onType, Modifier.padding(top = 4.dp, bottom = 14.dp)
            )
            OutlinedTextField(
                value = state.value,
                onValueChange = onValue,
                placeholder = {
                    Text(when (state.type) { "numero" -> "+228 90 00 00 00"; "lien" -> "https://…"; else -> "Collez le message complet" })
                },
                minLines = if (state.type == "message") 5 else 1,
                singleLine = state.type != "message",
                keyboardOptions = KeyboardOptions(keyboardType = when (state.type) {
                    "numero" -> KeyboardType.Phone; "lien" -> KeyboardType.Uri; else -> KeyboardType.Text
                }),
                shape = RoundedCornerShape(8.dp),
                colors = fgTextFieldColors(),
                modifier = Modifier.fillMaxWidth()
            )
            SectionLabel("Type d'arnaque")
            FlatList {
                REPORT_CATEGORIES.forEach { (key, label) ->
                    Row(
                        Modifier.fillMaxWidth().clickable { onCategory(key) }.padding(vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        RadioButton(
                            selected = state.category == key, onClick = { onCategory(key) },
                            colors = RadioButtonDefaults.colors(selectedColor = c.accent, unselectedColor = c.line2)
                        )
                        Text(label, style = MaterialTheme.typography.bodyMedium, color = c.text)
                    }
                    Hairline()
                }
            }
            Text(
                "Votre signalement est anonyme pour les autres utilisateurs. Un numéro n'est bloqué chez tout le monde qu'après confirmation.",
                style = MaterialTheme.typography.bodySmall, color = c.mutedDim, modifier = Modifier.padding(top = 12.dp)
            )
            state.error?.let { Text(it, color = c.danger, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 8.dp)) }
        }
        Box(Modifier.padding(horizontal = 18.dp, vertical = 10.dp)) {
            when {
                state.done != null -> FgButton("Terminé", onBack)
                !state.loggedIn -> FgButton("Se connecter pour signaler", onLogin)
                else -> FgButton(if (state.sending) "Envoi…" else "Envoyer le signalement", onSend,
                    enabled = !state.sending && state.value.isNotBlank())
            }
        }
    }
}
