package com.fishguard.mobile.ui.theme

import androidx.compose.ui.graphics.Color

/**
 * Thèmes au choix (Compte > Thème), les mêmes que sur le site
 * (static/css/theme.css, blocs data-palette). Seuls le fond, les surfaces,
 * les lignes, le texte et l'accent secondaire changent : les couleurs
 * d'état (rouge, orange, vert) restent celles du mode clair ou sombre.
 *
 * Les quatre styles essayés pour l'identité (Ardoise, Lisière, Panneau,
 * Mélange) tiennent surtout à leurs polices : ils ne sont proposés que sur
 * le site.
 */
data class FgTheme(val id: String, val nom: String, val colors: FgColors, val note: String? = null)

const val THEME_DEFAUT = "glacier"
const val THEME_AUTO = "auto"

val FG_THEMES: List<FgTheme> = listOf(
    // Glacier : clair bleuté et accent cyan, inspiré de la capture d'Emmanuel (2026-12-02).
    FgTheme("glacier", "Glacier", note = "Par défaut", colors = LightColors.copy(
        bg = Color(0xFFE8F3F9), surface = Color(0xFFFFFFFF), surface2 = Color(0xFFEEF6FA),
        line = Color(0xFFD2E5EF), line2 = Color(0xFFB4D3E2),
        text = Color(0xFF0B2233), muted = Color(0xFF3E5A6C), mutedDim = Color(0xFF6A8798),
        accent = Color(0xFF1590B8), onAccent = Color(0xFFFFFFFF), accent2 = Color(0xFF0B7FA6)
    )),
    FgTheme("clair", "Clair", LightColors),
    FgTheme("vert-togo", "Vert Togo", LightColors.copy(
        bg = Color(0xFFF6F7F4), surface = Color(0xFFFFFFFF), surface2 = Color(0xFFEFF0EC),
        line = Color(0xFFDCE1D8), line2 = Color(0xFFC7CEC3),
        text = Color(0xFF1F2218), muted = Color(0xFF565A4E), mutedDim = Color(0xFF84887B),
        accent = Color(0xFF1F2218), onAccent = Color(0xFFFFFFFF), accent2 = Color(0xFF0E6B45)
    )),
    FgTheme("cobalt", "Cobalt", LightColors.copy(
        bg = Color(0xFFFBFBFC), surface = Color(0xFFFFFFFF), surface2 = Color(0xFFF3F3F5),
        line = Color(0xFFE1E4EA), line2 = Color(0xFFCCD0D8),
        text = Color(0xFF181822), muted = Color(0xFF4E4E5A), mutedDim = Color(0xFF7C7C87),
        accent = Color(0xFF181822), onAccent = Color(0xFFFFFFFF), accent2 = Color(0xFF2346B0)
    )),
    FgTheme("aubergine", "Aubergine", DarkColors),
    FgTheme("bleu-nuit", "Bleu nuit", note = "L'ancien", colors = DarkColors.copy(
        bg = Color(0xFF10102C), surface = Color(0xFF161737), surface2 = Color(0xFF1D1D42),
        line = Color(0xFF282951), line2 = Color(0xFF353668),
        text = Color(0xFFEBECF9), muted = Color(0xFFA6A7CB), mutedDim = Color(0xFF70719A),
        accent = DarkColors.accent, onAccent = Color(0xFF10102C), accent2 = Color(0xFFC4C5EA)
    )),
    FgTheme("charbon", "Charbon", DarkColors.copy(
        bg = Color(0xFF121314), surface = Color(0xFF1B1C1D), surface2 = Color(0xFF232426),
        line = Color(0xFF303134), line2 = Color(0xFF424346),
        text = Color(0xFFF1F2F3), muted = Color(0xFFB6B8BB), mutedDim = Color(0xFF838487),
        accent = DarkColors.accent, onAccent = Color(0xFF121314), accent2 = Color(0xFFC4D1EA)
    )),
    FgTheme("graphite", "Graphite", DarkColors.copy(
        bg = Color(0xFF121315), surface = Color(0xFF1A1B1E), surface2 = Color(0xFF222427),
        line = Color(0xFF2F3135), line2 = Color(0xFF404348),
        text = Color(0xFFF1F2F3), muted = Color(0xFFB5B7BC), mutedDim = Color(0xFF828488),
        accent = DarkColors.accent, onAccent = Color(0xFF121315), accent2 = Color(0xFFC4D1EA)
    )),
    FgTheme("lagune", "Lagune", DarkColors.copy(
        bg = Color(0xFF0A1A18), surface = Color(0xFF102523), surface2 = Color(0xFF16302E),
        line = Color(0xFF21403D), line2 = Color(0xFF2E5653),
        text = Color(0xFFECF8F7), muted = Color(0xFFA7CAC7), mutedDim = Color(0xFF719996),
        accent = DarkColors.accent, onAccent = Color(0xFF0A1A18), accent2 = Color(0xFFC4EAE7)
    )),
    FgTheme("petrole", "Pétrole", DarkColors.copy(
        bg = Color(0xFF0C1A1C), surface = Color(0xFF122427), surface2 = Color(0xFF192E31),
        line = Color(0xFF243D41), line2 = Color(0xFF325357),
        text = Color(0xFFECF6F8), muted = Color(0xFFA9C4C8), mutedDim = Color(0xFF739297),
        accent = DarkColors.accent, onAccent = Color(0xFF0C1A1C), accent2 = Color(0xFFC4E5EA)
    )),
    FgTheme("terre", "Terre", DarkColors.copy(
        bg = Color(0xFF16110D), surface = Color(0xFF201A13), surface2 = Color(0xFF2A221B),
        line = Color(0xFF393026), line2 = Color(0xFF4E4236),
        text = Color(0xFFF6F2EE), muted = Color(0xFFC3B9AE), mutedDim = Color(0xFF918579),
        accent = DarkColors.accent, onAccent = Color(0xFF16110D), accent2 = Color(0xFFEAD7C4)
    )),
    FgTheme("framboise", "Framboise", DarkColors.copy(
        bg = Color(0xFF210E17), surface = Color(0xFF2C1420), surface2 = Color(0xFF361B28),
        line = Color(0xFF462635), line2 = Color(0xFF5C3447),
        text = Color(0xFFF8ECF2), muted = Color(0xFFC9A8B8), mutedDim = Color(0xFF977384),
        accent = DarkColors.accent, onAccent = Color(0xFF210E17), accent2 = Color(0xFFEAC4D6)
    )),
    FgTheme("rose-poudre", "Rose poudré", DarkColors.copy(
        bg = Color(0xFF24181C), surface = Color(0xFF2D1F25), surface2 = Color(0xFF36272D),
        line = Color(0xFF45343A), line2 = Color(0xFF59444C),
        text = Color(0xFFF5EFF1), muted = Color(0xFFC0B1B7), mutedDim = Color(0xFF8E7C83),
        accent = DarkColors.accent, onAccent = Color(0xFF24181C), accent2 = Color(0xFFEAC4D3)
    )),
    FgTheme("bois-de-rose", "Bois de rose", DarkColors.copy(
        bg = Color(0xFF2F1923), surface = Color(0xFF38202B), surface2 = Color(0xFF422834),
        line = Color(0xFF513441), line2 = Color(0xFF664353),
        text = Color(0xFFF6EEF2), muted = Color(0xFFC5ACB7), mutedDim = Color(0xFF937784),
        accent = DarkColors.accent, onAccent = Color(0xFF2F1923), accent2 = Color(0xFFEAC4D5)
    ))
)

private val PAR_ID = FG_THEMES.associateBy { it.id }

/** Anciennes valeurs enregistrées (0.2.0 : LIGHT / DARK / SYSTEM). */
fun normaliserTheme(id: String?): String = when (id) {
    null, "", "LIGHT" -> THEME_DEFAUT
    "DARK" -> "aubergine"
    "SYSTEM" -> THEME_AUTO
    else -> if (id == THEME_AUTO || PAR_ID.containsKey(id)) id else THEME_DEFAUT
}

/** Couleurs à afficher : « auto » suit le téléphone (Clair ou Aubergine). */
fun couleursDuTheme(id: String?, systemeSombre: Boolean): FgColors =
    when (val n = normaliserTheme(id)) {
        THEME_AUTO -> if (systemeSombre) DarkColors else PAR_ID.getValue(THEME_DEFAUT).colors
        else -> PAR_ID.getValue(n).colors
    }

fun nomDuTheme(id: String?): String = when (val n = normaliserTheme(id)) {
    THEME_AUTO -> "Automatique"
    else -> PAR_ID.getValue(n).nom
}
