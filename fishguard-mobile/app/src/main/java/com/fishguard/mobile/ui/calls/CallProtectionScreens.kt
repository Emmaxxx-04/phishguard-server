package com.fishguard.mobile.ui.calls

import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.calls.CallProtectionState
import com.fishguard.mobile.ui.components.*
import com.fishguard.mobile.ui.theme.FishGuardTheme

/** Un signalement doit avoir un motif d'au moins cette longueur. */
const val MIN_REPORT_NOTE_LENGTH = 10

@Composable
fun CallConsentScreen(
    callerNumber: String,
    isUnknownNumber: Boolean = true,
    onConfirm: () -> Unit,
    onCancel: () -> Unit
) {
    val c = FishGuardTheme.colors
    Column(Modifier.fillMaxSize().systemBarsPadding().padding(horizontal = 22.dp)) {
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
            if (isUnknownNumber) {
                Text("Numéro inconnu, absent de vos contacts", color = c.warn,
                    style = MaterialTheme.typography.labelMedium, modifier = Modifier.padding(top = 22.dp))
            }
            ScreenTitle(if (isUnknownNumber) "Analyser cet appel ?" else "Protéger cet appel ?", callerNumber.ifBlank { null })
            SectionLabel("Avant de commencer")
            FlatList {
                ListRow("1. Mettez l'appel en haut-parleur", "FishGuard écoute par le micro, pas par la ligne.")
                ListRow("2. Tout reste sur le téléphone", "Transcription hors ligne, rien n'est envoyé.")
                ListRow("3. Prévenez votre interlocuteur", "Dites que l'appel est analysé pour votre sécurité.")
                ListRow("4. Restez vigilant", "La reconnaissance vocale peut se tromper avec du bruit.")
            }
        }
        Column(Modifier.padding(vertical = 18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            FgButton("Haut-parleur activé, démarrer", onConfirm)
            FgButton("Annuler", onCancel, kind = ButtonKind.SECONDARY)
        }
    }
}

@Composable
fun CallSummaryScreen(
    callerNumber: String,
    finalScore: Int,
    finalRiskLevel: String,
    signalCategories: List<String>,
    onReportConfirmed: (note: String) -> Unit,
    onDismiss: () -> Unit
) {
    val c = FishGuardTheme.colors
    var showReportForm by remember { mutableStateOf(false) }
    var note by remember { mutableStateOf("Analysé pendant l'appel, score $finalScore/100.") }
    var confirmed by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    Column(Modifier.fillMaxSize().systemBarsPadding().padding(horizontal = 22.dp)) {
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
            ScreenTitle("Appel terminé", callerNumber.ifBlank { null })
            Spacer(Modifier.height(14.dp))
            VerdictPanel(finalScore, Verdict.of(finalScore).label, "${signalCategories.size} signe(s) entendu(s)")
            if (signalCategories.isNotEmpty()) {
                SectionLabel("Ce qui a été entendu")
                FlatList { signalCategories.forEach { ListRow(it) } }
            }
            Text(
                "Ce score est une aide, pas un verdict. Cet appel était-il une tentative d'arnaque ?",
                style = MaterialTheme.typography.bodyMedium, color = c.muted, modifier = Modifier.padding(top = 16.dp)
            )
            if (showReportForm) {
                OutlinedTextField(
                    value = note, onValueChange = { note = it; error = null },
                    label = { Text("Ce qui s'est passé") }, minLines = 2, colors = fgTextFieldColors(),
                    shape = RoundedCornerShape(8.dp),
                    modifier = Modifier.fillMaxWidth().padding(top = 14.dp)
                )
                Row(verticalAlignment = Alignment.Top, modifier = Modifier.padding(top = 8.dp)) {
                    Checkbox(
                        checked = confirmed, onCheckedChange = { confirmed = it; error = null },
                        colors = CheckboxDefaults.colors(checkedColor = c.accent, checkmarkColor = c.onAccent, uncheckedColor = c.line2)
                    )
                    Text(
                        "Ce numéro m'a réellement demandé de l'argent ou un code, ou s'est fait passer pour quelqu'un d'autre.",
                        style = MaterialTheme.typography.bodySmall, color = c.muted, modifier = Modifier.padding(top = 12.dp)
                    )
                }
                error?.let { Text(it, color = c.danger, style = MaterialTheme.typography.bodySmall) }
            }
        }
        Column(Modifier.padding(vertical = 18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (!showReportForm) {
                FgButton("Oui, c'était une arnaque", { showReportForm = true }, kind = ButtonKind.DANGER)
                FgButton("Non, c'était normal", onDismiss, kind = ButtonKind.SECONDARY)
            } else {
                FgButton("Signaler ce numéro", {
                    error = when {
                        note.trim().length < MIN_REPORT_NOTE_LENGTH -> "Décrivez ce qui s'est passé ($MIN_REPORT_NOTE_LENGTH caractères au moins)."
                        !confirmed -> "Cochez la case pour confirmer."
                        else -> null
                    }
                    if (error == null) onReportConfirmed(note)
                })
            }
        }
    }
}

@Composable
fun CallProtectionLiveScreen(state: CallProtectionState, onStop: () -> Unit) {
    val c = FishGuardTheme.colors
    Column(Modifier.fillMaxSize().systemBarsPadding().padding(horizontal = 22.dp)) {
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
            Text("Analyse en cours", color = c.safe, style = MaterialTheme.typography.labelMedium, modifier = Modifier.padding(top = 22.dp))
            ScreenTitle("Protection de l'appel")
            Spacer(Modifier.height(14.dp))
            VerdictPanel(state.score, Verdict.of(state.score).label, "Mis à jour pendant l'appel")
            if (state.partialText.isNotBlank()) {
                SectionLabel("Dernière phrase entendue")
                Text(
                    "« ${state.partialText} »", style = MaterialTheme.typography.bodyMedium, color = c.text,
                    modifier = Modifier.fillMaxWidth().border(1.dp, c.line, RoundedCornerShape(8.dp)).padding(12.dp)
                )
            }
            if (state.signalCategories.isNotEmpty()) {
                SectionLabel("Signes repérés")
                FlatList { state.signalCategories.forEach { ListRow(it) } }
            }
            if (state.score >= 55) {
                Text("Ne donnez aucun code, mot de passe ni argent.", color = c.danger,
                    fontWeight = FontWeight.SemiBold, style = MaterialTheme.typography.bodyMedium,
                    modifier = Modifier.padding(top = 16.dp))
            }
        }
        Box(Modifier.padding(vertical = 18.dp)) { FgButton("Arrêter la protection", onStop, kind = ButtonKind.DANGER) }
    }
}
