package com.fishguard.mobile.ui.check

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.QrCodeScanner
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.data.CommunityEntryEntity
import com.fishguard.mobile.data.Normalize
import com.fishguard.mobile.detection.DetectionResult
import com.fishguard.mobile.ui.Format
import com.fishguard.mobile.ui.components.*
import com.fishguard.mobile.ui.theme.FishGuardTheme

const val MAX_CHECK_LENGTH = 5000

sealed class CheckResult {
    data class Analysis(val result: DetectionResult) : CheckResult()
    /** Recherche d'un numéro : fiche communautaire, et/ou numéro que vous avez bloqué. */
    data class Number(val number: String, val community: CommunityEntryEntity?, val blockedByMe: Boolean) : CheckResult()
}

data class CheckState(
    val mode: String = "message",
    val input: String = "",
    val busy: Boolean = false,
    val result: CheckResult? = null,
    val error: String? = null,
    val serverUsed: Boolean = false
)

@Composable
fun CheckScreen(
    state: CheckState,
    onMode: (String) -> Unit,
    onInput: (String) -> Unit,
    onAnalyze: () -> Unit,
    onScanQr: () -> Unit,
    onOpenDetail: () -> Unit,
    onReportNumber: (String) -> Unit
) {
    val c = FishGuardTheme.colors
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 18.dp)) {
        ScreenTitle("Vérifier", "Collez un message, un lien ou un numéro reçu ailleurs.")
        Segmented(
            listOf("message" to "Message", "lien" to "Lien", "numero" to "Numéro", "qr" to "QR code"),
            state.mode, onMode, Modifier.padding(top = 10.dp, bottom = 14.dp)
        )

        if (state.mode == "qr" && state.input.isBlank()) {
            Text("Scannez le QR code d'une affiche, d'un reçu ou d'un message : FishGuard vérifie le lien qu'il contient avant que vous l'ouvriez.",
                style = MaterialTheme.typography.bodyMedium, color = c.muted)
            Spacer(Modifier.height(14.dp))
            FgButton("Scanner un QR code", onScanQr, icon = Icons.Outlined.QrCodeScanner)
        } else {
            val (placeholder, minLines) = when (state.mode) {
                "lien" -> "https://…" to 2
                "numero" -> "+228 90 00 00 00" to 1
                else -> "Collez ici le message reçu" to 6
            }
            OutlinedTextField(
                value = state.input,
                onValueChange = { onInput(it.take(MAX_CHECK_LENGTH)) },
                placeholder = { Text(placeholder) },
                minLines = minLines,
                singleLine = state.mode == "numero",
                keyboardOptions = KeyboardOptions(
                    keyboardType = when (state.mode) { "numero" -> KeyboardType.Phone; "lien" -> KeyboardType.Uri; else -> KeyboardType.Text }
                ),
                textStyle = MaterialTheme.typography.bodyMedium.copy(lineHeight = MaterialTheme.typography.bodyMedium.fontSize * 1.6),
                shape = RoundedCornerShape(8.dp),
                colors = fgTextFieldColors(),
                modifier = Modifier.fillMaxWidth()
            )
            Row(Modifier.fillMaxWidth().padding(top = 8.dp)) {
                Text(
                    when (state.mode) {
                        "numero" -> "Recherche dans la liste noire, sur le téléphone"
                        else -> if (state.serverUsed) "Analyse sur le téléphone, puis sur le serveur" else "Analyse sur le téléphone"
                    },
                    style = MaterialTheme.typography.bodySmall, color = c.mutedDim, modifier = Modifier.weight(1f)
                )
                if (state.mode == "message") {
                    Text("${state.input.length} / $MAX_CHECK_LENGTH", style = MaterialTheme.typography.bodySmall, color = c.mutedDim)
                }
            }
            Spacer(Modifier.height(14.dp))
            if (state.busy) {
                Box(Modifier.fillMaxWidth().height(46.dp), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator(color = c.accent, strokeWidth = 2.dp, modifier = Modifier.size(22.dp))
                }
            } else {
                FgButton(if (state.mode == "numero") "Chercher" else "Analyser", onAnalyze, enabled = state.input.isNotBlank())
            }
            if (state.mode == "qr") {
                TextLink("Scanner un autre QR code", onScanQr, Modifier.padding(top = 8.dp).align(Alignment.CenterHorizontally))
            }
        }

        state.error?.let { Text(it, color = c.danger, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 10.dp)) }

        when (val r = state.result) {
            is CheckResult.Analysis -> {
                SectionLabel("Résultat")
                val v = Verdict.of(r.result.score)
                val n = r.result.signals.size
                VerdictPanel(
                    r.result.score, v.short.takeIf { v != Verdict.SCAM } ?: v.label,
                    when (v) {
                        Verdict.SCAM -> "$n signe${if (n > 1) "s" else ""} d'arnaque repéré${if (n > 1) "s" else ""}."
                        Verdict.DOUBTFUL -> "Vérifiez par un autre moyen avant d'agir."
                        Verdict.SAFE -> "Aucun signe d'arnaque connu. Restez prudent."
                    }
                )
                TextLink("Voir le détail", onOpenDetail, Modifier.padding(top = 10.dp).align(Alignment.CenterHorizontally))
            }
            is CheckResult.Number -> {
                SectionLabel("Résultat")
                val e = r.community
                when {
                    e != null -> {
                        VerdictPanel(
                            com.fishguard.mobile.calls.SuspectCallInfo.scoreFor(e.reports), "En liste noire",
                            "Signalé par ${e.reports} utilisateurs" + (e.categoryLabel?.let { " · $it" } ?: "")
                        )
                        Format.server(e.lastReportAt)?.let {
                            Text("Dernier signalement : $it", style = MaterialTheme.typography.bodySmall, color = c.mutedDim,
                                modifier = Modifier.padding(top = 8.dp))
                        }
                    }
                    r.blockedByMe -> VerdictPanel(70, "Vous l'avez bloqué", "Ce numéro est dans votre liste.")
                    else -> {
                        Text(
                            "${Normalize.formatNumber(r.number)} n'est pas dans la liste noire FishGuard. Ça ne prouve pas qu'il est sûr : une arnaque récente peut ne pas encore y être.",
                            style = MaterialTheme.typography.bodyMedium, color = c.text
                        )
                        Spacer(Modifier.height(12.dp))
                        FgButton("Signaler ce numéro", { onReportNumber(r.number) }, kind = ButtonKind.SECONDARY)
                    }
                }
            }
            null -> Unit
        }
        Spacer(Modifier.height(24.dp))
    }
}
