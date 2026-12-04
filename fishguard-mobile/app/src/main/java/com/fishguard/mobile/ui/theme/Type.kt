package com.fishguard.mobile.ui.theme

import androidx.compose.material3.Typography
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import com.fishguard.mobile.R

/** Oxanium (SIL Open Font License 1.1), la police du site : une seule famille partout. */
val Oxanium = FontFamily(
    Font(R.font.oxanium_regular, FontWeight.Normal),
    Font(R.font.oxanium_medium, FontWeight.Medium),
    Font(R.font.oxanium_semibold, FontWeight.SemiBold),
    Font(R.font.oxanium_bold, FontWeight.Bold)
)

private fun style(size: Int, weight: FontWeight, line: Int, spacing: Double = 0.0) = TextStyle(
    fontFamily = Oxanium,
    fontWeight = weight,
    fontSize = size.sp,
    lineHeight = line.sp,
    letterSpacing = spacing.em
)

val FishGuardTypography = Typography(
    displayLarge = style(40, FontWeight.Bold, 44, -0.02),
    headlineLarge = style(30, FontWeight.Bold, 36, -0.01),
    headlineMedium = style(22, FontWeight.Bold, 28, -0.02),
    titleLarge = style(18, FontWeight.Bold, 24, -0.02),
    titleMedium = style(16, FontWeight.SemiBold, 22),
    titleSmall = style(14, FontWeight.SemiBold, 20),
    bodyLarge = style(15, FontWeight.Normal, 22),
    bodyMedium = style(14, FontWeight.Normal, 20),
    bodySmall = style(12, FontWeight.Normal, 17),
    labelLarge = style(14, FontWeight.SemiBold, 20),
    labelMedium = style(13, FontWeight.SemiBold, 18),
    labelSmall = style(11, FontWeight.Medium, 14)
)
