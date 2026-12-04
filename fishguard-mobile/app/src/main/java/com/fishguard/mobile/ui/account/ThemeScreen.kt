package com.fishguard.mobile.ui.account

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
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
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.ui.components.BackHeader
import com.fishguard.mobile.ui.components.SectionLabel
import com.fishguard.mobile.ui.theme.*

/**
 * Compte > Thème : une vignette par thème (fond, carte, jauge, accent),
 * appliquée dès qu'on la touche. Même liste que Réglages > Thème sur le site.
 */
@Composable
fun ThemeScreen(selected: String, onBack: () -> Unit, onSelect: (String) -> Unit) {
    val c = FishGuardTheme.colors
    val courant = normaliserTheme(selected)
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 18.dp)) {
        BackHeader("Thème", onBack)
        Text(
            "Le thème change tout de suite. « Automatique » suit le réglage du téléphone : Glacier le jour, Aubergine en mode sombre.",
            style = MaterialTheme.typography.bodySmall, color = c.muted
        )
        Spacer(Modifier.height(14.dp))
        Vignette("Automatique", "Suit le téléphone", courant == THEME_AUTO, couleursDuTheme(THEME_DEFAUT, false), DarkColors) { onSelect(THEME_AUTO) }

        val (clairs, sombres) = FG_THEMES.partition { !it.colors.isDark }
        SectionLabel("Clairs")
        Grille(clairs, courant, onSelect)
        SectionLabel("Sombres")
        Grille(sombres, courant, onSelect)
        Spacer(Modifier.height(24.dp))
    }
}

@Composable
private fun Grille(themes: List<FgTheme>, courant: String, onSelect: (String) -> Unit) {
    themes.chunked(2).forEach { ligne ->
        Row(Modifier.fillMaxWidth().padding(bottom = 10.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            ligne.forEach { t ->
                Box(Modifier.weight(1f)) {
                    Vignette(t.nom, t.note, t.id == courant, t.colors) { onSelect(t.id) }
                }
            }
            if (ligne.size == 1) Spacer(Modifier.weight(1f))
        }
    }
}

@Composable
private fun Vignette(nom: String, note: String?, choisi: Boolean, a: FgColors, b: FgColors? = null, onClick: () -> Unit) {
    val c = FishGuardTheme.colors
    val forme = RoundedCornerShape(8.dp)
    Column(
        Modifier.fillMaxWidth().clip(forme).background(c.surface)
            .border(if (choisi) 2.dp else 1.dp, if (choisi) c.accent else c.line, forme)
            .clickable(role = Role.RadioButton, onClick = onClick)
    ) {
        Row(Modifier.fillMaxWidth().height(64.dp)) {
            Apercu(a, Modifier.weight(1f))
            if (b != null) Apercu(b, Modifier.weight(1f))
        }
        Row(Modifier.fillMaxWidth().padding(horizontal = 10.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(nom, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold, color = c.text,
                modifier = Modifier.weight(1f))
            if (note != null) Text(note, style = MaterialTheme.typography.labelSmall, color = if (choisi) c.text else c.mutedDim)
        }
    }
}

/** Mini écran : fond, carte avec la jauge 0-30-55-100 et une pastille d'accent. */
@Composable
private fun Apercu(p: FgColors, modifier: Modifier) {
    Box(modifier.fillMaxHeight().background(p.bg).padding(8.dp)) {
        Column {
            Box(Modifier.width(26.dp).height(5.dp).clip(RoundedCornerShape(2.dp)).background(p.accent))
            Spacer(Modifier.height(7.dp))
            Row(
                Modifier.fillMaxWidth().clip(RoundedCornerShape(4.dp)).background(p.surface)
                    .border(1.dp, p.line, RoundedCornerShape(4.dp)).padding(6.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    Modifier.weight(1f).height(5.dp).clip(RoundedCornerShape(2.dp)).background(
                        Brush.horizontalGradient(
                            0f to p.safe, 0.3f to p.safe, 0.3f to p.warn, 0.55f to p.warn, 0.55f to p.danger, 1f to p.danger
                        )
                    )
                )
                Spacer(Modifier.width(6.dp))
                Box(Modifier.width(18.dp).height(10.dp).clip(RoundedCornerShape(3.dp)).background(p.accent2))
            }
        }
    }
}
