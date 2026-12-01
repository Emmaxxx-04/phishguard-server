package com.fishguard.mobile.ui.call

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.R
import com.fishguard.mobile.calls.SuspectCallInfo
import com.fishguard.mobile.ui.Format
import com.fishguard.mobile.ui.components.*
import com.fishguard.mobile.ui.theme.FishGuardTheme

/**
 * Appel d'un numéro de la liste noire. On montre pourquoi il est signalé, puis
 * on laisse choisir : FishGuard ne décide jamais seul, sauf si l'utilisateur a
 * activé le blocage automatique (alors `blocked` = true).
 */
@Composable
fun SuspectCallScreen(
    info: SuspectCallInfo,
    blocked: Boolean,
    canEndCall: Boolean,
    onDecline: () -> Unit,
    onAnswer: () -> Unit,
    onClose: () -> Unit
) {
    val c = FishGuardTheme.colors
    Column(Modifier.fillMaxSize().systemBarsPadding().padding(horizontal = 22.dp)) {
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
            Column(Modifier.padding(top = 22.dp, bottom = 18.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(painterResource(R.drawable.fg_mark), null, tint = c.danger, modifier = Modifier.size(16.dp))
                    Text(
                        if (blocked) "Appel refusé · FishGuard" else "Appel suspect · FishGuard",
                        color = c.danger, style = MaterialTheme.typography.labelMedium,
                        modifier = Modifier.padding(start = 7.dp)
                    )
                }
                Text(info.number, style = MaterialTheme.typography.headlineLarge, color = c.text,
                    modifier = Modifier.padding(top = 10.dp, bottom = 2.dp))
                Text(
                    if (blocked) "FishGuard a refusé cet appel pour vous." else "Pas dans vos contacts",
                    style = MaterialTheme.typography.bodyMedium, color = c.muted
                )
                RiskGauge(info.score, Modifier.padding(top = 16.dp))
            }
            Hairline()
            if (info.confirmed) {
                KeyValue("Signalé par", "${info.reports} utilisateurs")
                info.category?.let { KeyValue("Type d'arnaque", it) }
                Format.server(info.lastReport)?.let { KeyValue("Dernier signalement", it) }
                KeyValue("Statut") { Tag("Confirmé", TagKind.DANGER) }
            } else {
                KeyValue("Signalé par", "Vous")
                info.note?.takeIf { it.isNotBlank() }?.let { KeyValue("Votre note", it) }
                KeyValue("Statut") { Tag("Votre liste", TagKind.WARN) }
            }
            Text(
                "Si vous répondez : ne donnez jamais un code reçu par SMS, ni votre code secret.",
                style = MaterialTheme.typography.bodyMedium, color = c.muted,
                modifier = Modifier.padding(top = 14.dp)
            )
        }
        Column(Modifier.padding(top = 12.dp, bottom = 22.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (blocked) {
                FgButton("Fermer", onClose)
            } else {
                if (canEndCall) FgButton("Refuser l'appel", onDecline, kind = ButtonKind.DANGER)
                FgButton(if (canEndCall) "Répondre quand même" else "Compris", onAnswer, kind = ButtonKind.SECONDARY)
            }
            Text(
                "Rien n'est enregistré ni envoyé pendant l'appel.",
                style = MaterialTheme.typography.bodySmall, color = c.mutedDim,
                modifier = Modifier.fillMaxWidth().wrapContentWidth(Alignment.CenterHorizontally)
            )
        }
    }
}

@Composable
private fun KeyValue(key: String, value: String) = KeyValue(key) {
    Text(value, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Bold, color = FishGuardTheme.colors.text,
        textAlign = TextAlign.End)
}

@Composable
private fun KeyValue(key: String, value: @Composable () -> Unit) {
    val c = FishGuardTheme.colors
    Row(Modifier.fillMaxWidth().padding(vertical = 11.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(key, style = MaterialTheme.typography.bodyMedium, color = c.muted, maxLines = 1, modifier = Modifier.padding(end = 16.dp))
        Box(Modifier.weight(1f), contentAlignment = Alignment.CenterEnd) { value() }
    }
    Hairline()
}
