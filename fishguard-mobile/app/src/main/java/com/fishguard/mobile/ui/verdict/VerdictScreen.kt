package com.fishguard.mobile.ui.verdict

import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Block
import androidx.compose.material.icons.outlined.Flag
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.data.Normalize
import com.fishguard.mobile.data.ThreatEntity
import com.fishguard.mobile.detection.ThreatSignal
import com.fishguard.mobile.ui.Advice
import com.fishguard.mobile.ui.Format
import com.fishguard.mobile.ui.components.*
import com.fishguard.mobile.ui.headline
import com.fishguard.mobile.ui.theme.FgColors
import com.fishguard.mobile.ui.theme.FishGuardTheme

data class VerdictState(
    val threat: ThreatEntity,
    val signals: List<ThreatSignal>,
    val senderBlocked: Boolean = false,
    val now: Long = System.currentTimeMillis()
)

/** Verdict d'un message : jauge, message surligné, raisons, conseils et actions. */
@Composable
fun VerdictScreen(
    state: VerdictState,
    onBack: () -> Unit,
    onBlockSender: () -> Unit,
    onReport: () -> Unit,
    onNotScam: () -> Unit
) {
    val c = FishGuardTheme.colors
    val t = state.threat
    val signals = state.signals.sortedBy { order(it.levelOrDefault()) }
    val verdict = Verdict.of(t.score)
    val isCall = t.sourceApp == "Appel"
    val senderIsNumber = Normalize.number(t.sender) != null

    Column(Modifier.fillMaxSize()) {
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 18.dp)) {
            BackHeader(t.headline(), onBack)
            val n = signals.size
            VerdictPanel(
                score = t.score,
                title = verdict.label,
                subtitle = (if (n == 0) "Aucun signe repéré" else "$n signe${if (n > 1) "s" else ""} repéré${if (n > 1) "s" else ""}") +
                    " · " + Format.long(t.timestamp, state.now)
            )

            if (!isCall) {
                SectionLabel("Le message")
                Text(
                    annotate(t.fullMessage, signals, c),
                    style = MaterialTheme.typography.bodyMedium.copy(lineHeight = MaterialTheme.typography.bodyMedium.fontSize * 1.7),
                    color = c.text,
                    modifier = Modifier
                        .fillMaxWidth()
                        .border(1.dp, c.line, RoundedCornerShape(8.dp))
                        .padding(12.dp)
                )
            }

            if (signals.isNotEmpty()) {
                SectionLabel("Pourquoi")
                FlatList {
                    signals.forEachIndexed { i, s ->
                        Row(Modifier.padding(vertical = 10.dp)) {
                            NumberBadge(i + 1, s.levelOrDefault())
                            Column(Modifier.padding(start = 10.dp)) {
                                Text(s.category, style = MaterialTheme.typography.titleSmall, color = c.text)
                                if (s.explanation.isNotBlank()) {
                                    Text(s.explanation, style = MaterialTheme.typography.bodySmall.copy(lineHeight = MaterialTheme.typography.bodyMedium.lineHeight),
                                        color = c.muted)
                                }
                            }
                        }
                        Hairline()
                    }
                }
            }

            val advice = when (verdict) {
                Verdict.SCAM -> Advice.scam
                Verdict.DOUBTFUL -> Advice.doubtful
                Verdict.SAFE -> emptyList()
            }
            if (advice.isNotEmpty() && !isCall) {
                SectionLabel("Que faire")
                advice.forEach {
                    Row(Modifier.padding(bottom = 6.dp)) {
                        Text("–", color = c.mutedDim, modifier = Modifier.width(16.dp))
                        Text(it, style = MaterialTheme.typography.bodyMedium, color = c.text)
                    }
                }
            }
            Text(
                if (t.engine == "serveur") "Analysé par le serveur FishGuard." else "Analysé sur le téléphone (${t.engine}).",
                style = MaterialTheme.typography.bodySmall, color = c.mutedDim,
                modifier = Modifier.padding(top = 16.dp, bottom = 12.dp)
            )
        }

        Column(
            Modifier.fillMaxWidth().padding(horizontal = 18.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Hairline()
            Spacer(Modifier.height(4.dp))
            if (senderIsNumber && verdict != Verdict.SAFE) {
                FgButton(
                    if (state.senderBlocked) "Numéro bloqué" else "Bloquer ce numéro",
                    onBlockSender, icon = Icons.Outlined.Block, enabled = !state.senderBlocked
                )
            }
            if (!isCall) {
                FgButton(
                    "Signaler à la communauté", onReport, icon = Icons.Outlined.Flag,
                    kind = if (senderIsNumber && verdict != Verdict.SAFE) ButtonKind.SECONDARY else ButtonKind.PRIMARY
                )
            }
            if (verdict != Verdict.SAFE) {
                TextLink("Ce n'est pas une arnaque", onNotScam, Modifier.align(Alignment.CenterHorizontally))
            }
            Spacer(Modifier.height(8.dp))
        }
    }
}

private fun order(level: String) = when (level) { "high" -> 0; "medium" -> 1; else -> 2 }

/** Surligne dans le texte chaque passage cité par un indice, à la couleur de son niveau. */
fun annotate(text: String, signals: List<ThreatSignal>, c: FgColors): AnnotatedString = buildAnnotatedString {
    append(text)
    val taken = BooleanArray(text.length)
    for (s in signals.sortedBy { order(it.levelOrDefault()) }) {
        val color: Color = c.forLevel(s.levelOrDefault())
        for (piece in s.excerpts.orEmpty()) {
            if (piece.isBlank()) continue
            var from = 0
            while (true) {
                val i = text.indexOf(piece, from, ignoreCase = true)
                if (i < 0) break
                val end = i + piece.length
                if ((i until end).none { taken[it] }) {
                    for (k in i until end) taken[k] = true
                    addStyle(
                        SpanStyle(background = color.copy(alpha = if (c.isDark) 0.22f else 0.16f),
                            textDecoration = TextDecoration.Underline, fontWeight = FontWeight.Medium),
                        i, end
                    )
                }
                from = end
            }
        }
    }
}
