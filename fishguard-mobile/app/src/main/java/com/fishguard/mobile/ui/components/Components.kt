package com.fishguard.mobile.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.fishguard.mobile.ui.theme.FgColors
import com.fishguard.mobile.ui.theme.FishGuardTheme

// ---------------------------------------------------------------------------
// Verdict : mêmes seuils que le site (jauge 0-30-55-100).
// ---------------------------------------------------------------------------
enum class Verdict(val label: String, val short: String) {
    SAFE("Ça a l'air sûr", "Sûr"),
    DOUBTFUL("Douteux", "Douteux"),
    SCAM("C'est une arnaque", "Arnaque");

    companion object {
        fun of(score: Int) = when {
            score >= 55 -> SCAM
            score >= 30 -> DOUBTFUL
            else -> SAFE
        }
    }
}

fun FgColors.forScore(score: Int): Color = when (Verdict.of(score)) {
    Verdict.SCAM -> danger
    Verdict.DOUBTFUL -> warn
    Verdict.SAFE -> safe
}

fun FgColors.bgForScore(score: Int): Color = when (Verdict.of(score)) {
    Verdict.SCAM -> dangerBg
    Verdict.DOUBTFUL -> warnBg
    Verdict.SAFE -> safeBg
}

/** Niveau d'un indice (« high » / « medium » / « low », comme l'API). */
fun FgColors.forLevel(level: String?): Color = when (level) {
    "high" -> danger
    "medium" -> warn
    else -> accent2
}

fun FgColors.bgForLevel(level: String?): Color = when (level) {
    "high" -> dangerBg
    "medium" -> warnBg
    else -> accent2.copy(alpha = 0.14f)
}

/** La signature du produit : barre vert / orange / rouge et repère du score. */
@Composable
fun RiskGauge(score: Int, modifier: Modifier = Modifier) {
    val c = FishGuardTheme.colors
    Column(modifier.fillMaxWidth()) {
        Canvas(Modifier.fillMaxWidth().height(16.dp)) {
            val barTop = 5.dp.toPx()
            val barH = 6.dp.toPx()
            val w = size.width
            drawRect(c.safe, Offset(0f, barTop), Size(w * 0.30f, barH))
            drawRect(c.warn, Offset(w * 0.30f, barTop), Size(w * 0.25f, barH))
            drawRect(c.danger, Offset(w * 0.55f, barTop), Size(w * 0.45f, barH))
            val markW = 3.dp.toPx()
            val x = (w * score.coerceIn(0, 100) / 100f - markW / 2).coerceIn(0f, w - markW)
            drawRect(c.text, Offset(x, 0f), Size(markW, size.height))
        }
        Box(Modifier.fillMaxWidth().padding(top = 4.dp)) {
            GaugeLabel("0", 0f, Alignment.TopStart)
            GaugeLabel("30", 0.30f, null)
            GaugeLabel("55", 0.55f, null)
            GaugeLabel("100", 1f, Alignment.TopEnd)
        }
    }
}

@Composable
private fun BoxScope.GaugeLabel(text: String, fraction: Float, align: Alignment?) {
    val c = FishGuardTheme.colors
    val style = MaterialTheme.typography.labelSmall.copy(color = c.mutedDim, fontWeight = FontWeight.Normal)
    if (align != null) {
        Text(text, style = style, modifier = Modifier.align(align))
    } else {
        // Centré sous la graduation.
        BoxWithConstraints(Modifier.fillMaxWidth()) {
            val x = maxWidth * fraction
            Text(text, style = style, modifier = Modifier.offset(x = x - 7.dp))
        }
    }
}

/** Bloc de verdict : bord gauche coloré, fond teinté, score, titre et jauge. */
@Composable
fun VerdictPanel(score: Int, title: String, subtitle: String, modifier: Modifier = Modifier) {
    val c = FishGuardTheme.colors
    val color = c.forScore(score)
    Column(
        modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(8.dp))
            .background(c.bgForScore(score))
            .border(1.dp, c.line, RoundedCornerShape(8.dp))
            .drawBehind { drawRect(color, size = Size(3.dp.toPx(), size.height)) }
            .padding(start = 17.dp, end = 14.dp, top = 14.dp, bottom = 10.dp)
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Row(verticalAlignment = Alignment.Bottom) {
                Text("$score", color = color, style = MaterialTheme.typography.displayLarge)
                Text("/100", color = c.mutedDim, style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.Medium, modifier = Modifier.padding(bottom = 5.dp, start = 2.dp))
            }
            Column(Modifier.padding(start = 14.dp)) {
                Text(title, style = MaterialTheme.typography.titleLarge, color = c.text)
                if (subtitle.isNotBlank()) Text(subtitle, style = MaterialTheme.typography.bodySmall, color = c.muted,
                    modifier = Modifier.padding(top = 2.dp))
            }
        }
        RiskGauge(score, Modifier.padding(top = 12.dp))
    }
}

// ---------------------------------------------------------------------------
// Mise en page
// ---------------------------------------------------------------------------
@Composable
fun SectionLabel(text: String, modifier: Modifier = Modifier) {
    Text(
        text,
        style = MaterialTheme.typography.labelMedium,
        color = FishGuardTheme.colors.muted,
        modifier = modifier.padding(top = 22.dp, bottom = 8.dp)
    )
}

@Composable
fun ScreenTitle(title: String, subtitle: String? = null) {
    val c = FishGuardTheme.colors
    Column(Modifier.padding(top = 14.dp, bottom = 4.dp)) {
        Text(title, style = MaterialTheme.typography.headlineMedium, color = c.text)
        if (subtitle != null) {
            Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = c.muted, modifier = Modifier.padding(top = 2.dp))
        }
    }
}

@Composable
fun BackHeader(title: String, onBack: () -> Unit) {
    val c = FishGuardTheme.colors
    Row(
        Modifier.fillMaxWidth().padding(top = 6.dp, bottom = 6.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        IconButton(onClick = onBack, modifier = Modifier.offset(x = (-12).dp)) {
            Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Retour", tint = c.text)
        }
        Text(title, style = MaterialTheme.typography.titleMedium, color = c.text,
            maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.offset(x = (-8).dp))
    }
}

@Composable
fun Hairline(modifier: Modifier = Modifier) {
    Box(modifier.fillMaxWidth().height(1.dp).background(FishGuardTheme.colors.line))
}

/** Liste plate : une ligne fine au-dessus, puis sous chaque rangée. */
@Composable
fun FlatList(modifier: Modifier = Modifier, content: @Composable ColumnScope.() -> Unit) {
    Column(modifier.fillMaxWidth()) {
        Hairline()
        content()
    }
}

@Composable
fun ListRow(
    title: String,
    subtitle: String? = null,
    modifier: Modifier = Modifier,
    leading: (@Composable () -> Unit)? = null,
    titleColor: Color? = null,
    onClick: (() -> Unit)? = null,
    trailing: (@Composable () -> Unit)? = null
) {
    val c = FishGuardTheme.colors
    Column(modifier.fillMaxWidth()) {
        Row(
            Modifier
                .fillMaxWidth()
                .then(if (onClick != null) Modifier.clickable(onClick = onClick) else Modifier)
                .padding(vertical = 11.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            if (leading != null) {
                leading()
                Spacer(Modifier.width(12.dp))
            }
            Column(Modifier.weight(1f)) {
                Text(title, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium,
                    color = titleColor ?: c.text, maxLines = 2, overflow = TextOverflow.Ellipsis)
                if (!subtitle.isNullOrBlank()) {
                    Text(subtitle, style = MaterialTheme.typography.bodySmall.copy(fontSize = 12.5.sp),
                        color = c.mutedDim, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 2.dp))
                }
            }
            if (trailing != null) {
                Spacer(Modifier.width(10.dp))
                trailing()
            }
        }
        Hairline()
    }
}

@Composable
fun Chevron() {
    Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null,
        tint = FishGuardTheme.colors.mutedDim, modifier = Modifier.size(18.dp))
}

data class Stat(val label: String, val value: String, val color: Color? = null, val small: Boolean = false)

/** Bandeau de chiffres séparés par des filets verticaux. */
@Composable
fun StatsRow(stats: List<Stat>, modifier: Modifier = Modifier) {
    val c = FishGuardTheme.colors
    Column(modifier.fillMaxWidth()) {
        Hairline()
        Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min)) {
            stats.forEachIndexed { i, s ->
                if (i > 0) Box(Modifier.width(1.dp).fillMaxHeight().background(c.line))
                Column(Modifier.weight(1f).padding(start = if (i == 0) 0.dp else 12.dp, top = 12.dp, bottom = 12.dp)) {
                    Text(s.label, style = MaterialTheme.typography.bodySmall, color = c.muted, maxLines = 1)
                    Text(
                        s.value,
                        style = if (s.small) MaterialTheme.typography.titleMedium else MaterialTheme.typography.headlineMedium,
                        fontWeight = FontWeight.Bold,
                        color = s.color ?: c.text,
                        maxLines = 1
                    )
                }
            }
        }
        Hairline()
    }
}

@Composable
fun StatusText(text: String, color: Color) {
    Text(text, style = MaterialTheme.typography.bodySmall.copy(fontSize = 12.5.sp), color = color, fontWeight = FontWeight.Medium)
}

enum class TagKind { NEUTRAL, SAFE, WARN, DANGER }

@Composable
fun Tag(text: String, kind: TagKind = TagKind.NEUTRAL) {
    val c = FishGuardTheme.colors
    val (fg, bg) = when (kind) {
        TagKind.SAFE -> c.safe to c.safeBg
        TagKind.WARN -> c.warn to c.warnBg
        TagKind.DANGER -> c.danger to c.dangerBg
        TagKind.NEUTRAL -> c.muted to Color.Transparent
    }
    Text(
        text,
        color = fg,
        style = MaterialTheme.typography.labelSmall.copy(fontSize = 11.5.sp),
        maxLines = 1,
        modifier = Modifier
            .clip(RoundedCornerShape(4.dp))
            .background(bg)
            .border(1.dp, if (kind == TagKind.NEUTRAL) c.line2 else fg.copy(alpha = 0.4f), RoundedCornerShape(4.dp))
            .padding(horizontal = 7.dp, vertical = 2.dp)
    )
}

// ---------------------------------------------------------------------------
// Boutons et commandes
// ---------------------------------------------------------------------------
enum class ButtonKind { PRIMARY, SECONDARY, DANGER }

@Composable
fun FgButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    kind: ButtonKind = ButtonKind.PRIMARY,
    icon: ImageVector? = null,
    enabled: Boolean = true,
    height: Dp = 46.dp
) {
    val c = FishGuardTheme.colors
    val shape = RoundedCornerShape(8.dp)
    val (container, content) = when (kind) {
        ButtonKind.PRIMARY -> c.accent to c.onAccent
        ButtonKind.DANGER -> c.danger to Color.White
        ButtonKind.SECONDARY -> Color.Transparent to c.text
    }
    Button(
        onClick = onClick,
        enabled = enabled,
        shape = shape,
        colors = ButtonDefaults.buttonColors(
            containerColor = container, contentColor = content,
            disabledContainerColor = if (kind == ButtonKind.SECONDARY) Color.Transparent else c.line2,
            disabledContentColor = c.mutedDim
        ),
        border = if (kind == ButtonKind.SECONDARY) BorderStroke(1.dp, c.line2) else null,
        elevation = null,
        contentPadding = PaddingValues(horizontal = 16.dp),
        modifier = modifier.fillMaxWidth().height(height)
    ) {
        if (icon != null) {
            Icon(icon, contentDescription = null, modifier = Modifier.size(18.dp))
            Spacer(Modifier.width(8.dp))
        }
        Text(text, style = MaterialTheme.typography.labelLarge)
    }
}

@Composable
fun TextLink(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, color: Color? = null) {
    val c = FishGuardTheme.colors
    Text(
        text,
        style = MaterialTheme.typography.bodyMedium.copy(textDecoration = androidx.compose.ui.text.style.TextDecoration.Underline),
        color = color ?: c.muted,
        modifier = modifier.clip(RoundedCornerShape(4.dp)).clickable(onClick = onClick).padding(4.dp)
    )
}

@Composable
fun FgSwitch(checked: Boolean, onCheckedChange: ((Boolean) -> Unit)?) {
    val c = FishGuardTheme.colors
    Switch(
        checked = checked,
        onCheckedChange = onCheckedChange,
        colors = SwitchDefaults.colors(
            checkedThumbColor = c.onAccent,
            checkedTrackColor = c.accent,
            checkedBorderColor = c.accent,
            uncheckedThumbColor = c.text,
            uncheckedTrackColor = c.line2,
            uncheckedBorderColor = c.line2
        )
    )
}

/** Choix exclusif à onglets, souligné en safran comme sur le site. */
@Composable
fun Segmented(options: List<Pair<String, String>>, selected: String, onSelect: (String) -> Unit, modifier: Modifier = Modifier) {
    val c = FishGuardTheme.colors
    val shape = RoundedCornerShape(8.dp)
    Row(
        modifier
            .fillMaxWidth()
            .height(IntrinsicSize.Min)
            .clip(shape)
            .border(1.dp, c.line, shape)
    ) {
        options.forEachIndexed { i, (value, label) ->
            if (i > 0) Box(Modifier.width(1.dp).fillMaxHeight().background(c.line))
            val on = value == selected
            Box(
                Modifier
                    .weight(1f)
                    .background(if (on) c.surface2 else Color.Transparent)
                    .drawBehind {
                        if (on) drawRect(c.accent, Offset(0f, size.height - 2.dp.toPx()), Size(size.width, 2.dp.toPx()))
                    }
                    .clickable { onSelect(value) }
                    .padding(vertical = 10.dp),
                contentAlignment = Alignment.Center
            ) {
                Text(label, style = MaterialTheme.typography.bodyMedium,
                    fontWeight = if (on) FontWeight.SemiBold else FontWeight.Normal,
                    color = if (on) c.text else c.muted, maxLines = 1)
            }
        }
    }
}

/** Petit carré numéroté des raisons (rouge = grave, orange = alerte). */
@Composable
fun NumberBadge(n: Int, level: String?) {
    val c = FishGuardTheme.colors
    val bg = c.forLevel(level)
    val fg = if (level == "high") Color.White else c.onAccent.takeIf { c.isDark } ?: Color.White
    Box(
        Modifier.size(20.dp).clip(RoundedCornerShape(4.dp)).background(bg),
        contentAlignment = Alignment.Center
    ) {
        Text("$n", color = fg, style = MaterialTheme.typography.labelSmall.copy(fontSize = 11.5.sp), fontWeight = FontWeight.Bold)
    }
}

@Composable
fun fgTextFieldColors() = FishGuardTheme.colors.let { c ->
    OutlinedTextFieldDefaults.colors(
        focusedBorderColor = c.accent,
        unfocusedBorderColor = c.line2,
        focusedContainerColor = c.surface,
        unfocusedContainerColor = c.surface,
        cursorColor = c.accent,
        focusedLabelColor = c.muted,
        unfocusedLabelColor = c.mutedDim,
        focusedTextColor = c.text,
        unfocusedTextColor = c.text,
        unfocusedPlaceholderColor = c.mutedDim,
        focusedPlaceholderColor = c.mutedDim
    )
}
