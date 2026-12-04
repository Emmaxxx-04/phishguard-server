package com.fishguard.mobile.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** Mêmes cas que tests/test_signalements.py côté serveur. */
class NormalizeTest {

    @Test
    fun numeros() {
        assertEquals("+22890123456", Normalize.number("90 12 34 56"))
        assertEquals("+22890123456", Normalize.number("+228 90-12-34-56"))
        assertEquals("+22890123456", Normalize.number("0022890123456"))
        assertEquals("+22822212345", Normalize.number("22 21 23 45"))
        assertEquals("+33612345678", Normalize.number("+33 6 12 34 56 78"))
        assertNull(Normalize.number("1010"))
        assertNull(Normalize.number("22 21 23 45", mobileOnly = true))
        assertNull(Normalize.number("+228 90 12 34"))
        assertEquals("+228 90 12 34 56", Normalize.formatNumber("+22890123456"))
    }

    @Test
    fun liens() {
        assertEquals(listOf("flooz-verif.xyz", "flooz-verif.xyz/login"), Normalize.linkKeys("http://www.flooz-verif.xyz/login/"))
        assertEquals(listOf("tmoney.tg"), Normalize.linkKeys("TMoney.tg"))
        assertEquals(emptyList<String>(), Normalize.linkKeys("ftp://x.com"))
    }

    @Test
    fun `liens et numeros dans un message`() {
        val sms = "Votre compte Flooz sera bloqué. Envoyez 10 000 F au 90 12 34 56 ou allez sur flooz-verif.xyz/login."
        assertEquals(listOf("+22890123456" to "90 12 34 56"), Normalize.numbersIn(sms))
        assertEquals(listOf("flooz-verif.xyz", "flooz-verif.xyz/login"), Normalize.linkKeys(Normalize.linksIn(sms).single()))
    }

    @Test
    fun `cles d'un numero, nouveau et ancien format`() {
        assertEquals(listOf("+22890123456", "90123456"), Normalize.numberKeys("90 12 34 56"))
    }
}
