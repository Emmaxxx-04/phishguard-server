package com.fishguard.mobile.ui.theme

import androidx.compose.ui.graphics.Color

/**
 * Identité « Sobre » du site FishGuard (static/css/theme.css) : fond aubergine,
 * accent safran, surfaces plates séparées par de fines lignes. Pour changer une
 * couleur, modifier uniquement ces deux palettes, comme les deux blocs de
 * jetons du site.
 */
data class FgColors(
    val bg: Color,
    val surface: Color,
    val surface2: Color,
    val line: Color,
    val line2: Color,
    val text: Color,
    val muted: Color,
    val mutedDim: Color,
    val accent: Color,
    val onAccent: Color,
    val accent2: Color,
    val danger: Color,
    val warn: Color,
    val safe: Color,
    val dangerBg: Color,
    val warnBg: Color,
    val safeBg: Color,
    val isDark: Boolean
) {
    /** Noms des anciens écrans, gardés pour les écrans d'appel en direct. */
    val surfaceAlt: Color get() = surface2
    val textMuted: Color get() = muted
}

val DarkColors = FgColors(
    bg = Color(0xFF17101D),
    surface = Color(0xFF1F1727),
    surface2 = Color(0xFF271E31),
    line = Color(0xFF352A40),
    line2 = Color(0xFF463955),
    text = Color(0xFFF3EEF6),
    muted = Color(0xFFB9ADC4),
    mutedDim = Color(0xFF857892),
    accent = Color(0xFFF2B632),
    onAccent = Color(0xFF1A1220),
    accent2 = Color(0xFFD9C4EA),
    danger = Color(0xFFF0563A),
    warn = Color(0xFFE8A33A),
    safe = Color(0xFF3FBF8F),
    dangerBg = Color(0x1FF0563A),
    warnBg = Color(0x1FE8A33A),
    safeBg = Color(0x1F3FBF8F),
    isDark = true
)

val LightColors = FgColors(
    bg = Color(0xFFFAF8FB),
    surface = Color(0xFFFFFFFF),
    surface2 = Color(0xFFF3EFF5),
    line = Color(0xFFE4DDE9),
    line2 = Color(0xFFCFC4D8),
    text = Color(0xFF1E1426),
    muted = Color(0xFF56495F),
    mutedDim = Color(0xFF83778C),
    accent = Color(0xFF1E1426),
    onAccent = Color(0xFFFFFFFF),
    accent2 = Color(0xFF6B2E8C),
    danger = Color(0xFFC7381F),
    warn = Color(0xFFA86A00),
    safe = Color(0xFF12805A),
    dangerBg = Color(0xFFFCEDEA),
    warnBg = Color(0xFFFBF2E1),
    safeBg = Color(0xFFE6F5EF),
    isDark = false
)
