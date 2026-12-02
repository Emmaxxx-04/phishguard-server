package com.fishguard.mobile.ui.theme

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ThemesTest {

    @Test fun clairParDefaut() {
        assertEquals("clair", normaliserTheme(null))
        assertEquals("clair", normaliserTheme(""))
        assertFalse(couleursDuTheme(null, systemeSombre = true).isDark)
    }

    @Test fun anciennesValeursConverties() {
        assertEquals("clair", normaliserTheme("LIGHT"))
        assertEquals("aubergine", normaliserTheme("DARK"))
        assertEquals("auto", normaliserTheme("SYSTEM"))
        assertEquals("clair", normaliserTheme("rose-fluo"))
    }

    @Test fun automatiqueSuitLeTelephone() {
        assertTrue(couleursDuTheme("auto", systemeSombre = true).isDark)
        assertFalse(couleursDuTheme("auto", systemeSombre = false).isDark)
    }

    @Test fun memeListeQueLeSite() {
        // Le site propose en plus les styles Ardoise, Lisière, Panneau et Mélange (polices).
        val ids = FG_THEMES.map { it.id }.toSet()
        assertEquals(
            setOf("clair", "vert-togo", "cobalt", "aubergine", "bleu-nuit", "charbon", "graphite", "lagune",
                "petrole", "terre", "framboise", "rose-poudre", "bois-de-rose"),
            ids
        )
        assertEquals(DarkColors.danger, couleursDuTheme("lagune", false).danger)
    }
}
