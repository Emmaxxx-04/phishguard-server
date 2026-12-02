package com.fishguard.mobile.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf

/** Mode d'affichage choisi par l'utilisateur (persisté via DataStore). */
enum class AppThemeMode { SYSTEM, LIGHT, DARK }

val LocalFgColors = staticCompositionLocalOf { DarkColors }

/** `FishGuardTheme.colors.accent` depuis n'importe quel composable. */
object FishGuardTheme {
    val colors: FgColors
        @Composable get() = LocalFgColors.current
}

private fun scheme(c: FgColors) = if (c.isDark) {
    darkColorScheme(
        primary = c.accent, onPrimary = c.onAccent,
        secondary = c.accent2, onSecondary = c.onAccent,
        error = c.danger, onError = c.bg,
        background = c.bg, onBackground = c.text,
        surface = c.bg, onSurface = c.text,
        surfaceVariant = c.surface, onSurfaceVariant = c.muted,
        surfaceContainer = c.surface, surfaceContainerHigh = c.surface2,
        surfaceContainerHighest = c.surface2, surfaceContainerLow = c.surface,
        outline = c.line2, outlineVariant = c.line
    )
} else {
    lightColorScheme(
        primary = c.accent, onPrimary = c.onAccent,
        secondary = c.accent2, onSecondary = c.onAccent,
        error = c.danger, onError = c.bg,
        background = c.bg, onBackground = c.text,
        surface = c.bg, onSurface = c.text,
        surfaceVariant = c.surface, onSurfaceVariant = c.muted,
        surfaceContainer = c.surface, surfaceContainerHigh = c.surface2,
        surfaceContainerHighest = c.surface2, surfaceContainerLow = c.surface,
        outline = c.line2, outlineVariant = c.line
    )
}

@Composable
fun FishGuardTheme(darkTheme: Boolean, content: @Composable () -> Unit) {
    val colors = if (darkTheme) DarkColors else LightColors
    CompositionLocalProvider(LocalFgColors provides colors) {
        MaterialTheme(
            colorScheme = scheme(colors),
            typography = FishGuardTypography,
            content = content
        )
    }
}
