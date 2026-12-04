package com.fishguard.mobile.data

/**
 * Mêmes règles que le serveur (signalements.py) pour qu'un numéro ou un lien
 * écrit de deux façons tombe sur la même fiche de liste noire.
 */
object Normalize {

    private val FORBIDDEN_IN_NUMBER = Regex("""[^\d\s.+()-]""")
    private val NUMBER_IN_TEXT = Regex("""(?<![\w+])(?:\+|00)?\d[\d .-]{6,16}\d(?!\w)""")
    private val LINK_IN_TEXT = Regex(
        """(?:https?://|www\.)[^\s<>"']+|\b[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.[a-z]{2,10}(?:/[^\s<>"']*)?""",
        RegexOption.IGNORE_CASE
    )

    /** "+228 90 12 34 56", "90123456", "0022890123456" → "+22890123456" ; null si ce n'est pas un numéro. */
    fun number(raw: String?, mobileOnly: Boolean = false): String? {
        val brut = raw?.trim().orEmpty()
        if (brut.isEmpty() || brut.length > 30 || FORBIDDEN_IN_NUMBER.containsMatchIn(brut)) return null
        var digits = brut.filter { it.isDigit() }
        val international = brut.startsWith("+") || digits.startsWith("00")
        if (digits.startsWith("00")) digits = digits.drop(2)
        if (!international) {
            val firsts = if (mobileOnly) "79" else "279"
            digits = when {
                digits.length == 8 && digits[0] in firsts -> "228$digits"
                digits.startsWith("228") && digits.length == 11 -> digits
                else -> return null
            }
        }
        if (digits.length !in 8..15) return null
        if (digits.startsWith("228") && digits.length != 11) return null
        return "+$digits"
    }

    /** "+22890123456" → "+228 90 12 34 56". */
    fun formatNumber(value: String): String {
        if (value.startsWith("+228") && value.length == 12) {
            val n = value.substring(4)
            return "+228 ${n.substring(0, 2)} ${n.substring(2, 4)} ${n.substring(4, 6)} ${n.substring(6, 8)}"
        }
        return value
    }

    /**
     * Clés possibles d'un lien dans la liste : le domaine sans www., et le
     * domaine + chemin (fiches de raccourcisseurs comme bit.ly/abc).
     */
    fun linkKeys(raw: String?): List<String> {
        var s = raw?.trim().orEmpty().trimEnd('.', ',', ';', ')', '!', '?')
        if (s.isEmpty() || s.length > 2000) return emptyList()
        if (!Regex("^[a-z][a-z0-9+.-]*://", RegexOption.IGNORE_CASE).containsMatchIn(s)) s = "http://$s"
        val uri = try { java.net.URI(s) } catch (e: Exception) { return emptyList() }
        if (uri.scheme?.lowercase() !in setOf("http", "https")) return emptyList()
        var host = uri.host?.trim('.')?.lowercase() ?: return emptyList()
        if (host.startsWith("www.")) host = host.removePrefix("www.")
        if ('.' !in host || !Regex("[a-z0-9.-]+").matches(host)) return emptyList()
        val path = (uri.rawPath ?: "").trimEnd('/')
        return if (path.isEmpty()) listOf(host) else listOf(host, host + path)
    }

    /** Liens écrits dans un message, avec le passage exact (pour le surligner). */
    fun linksIn(text: String): List<String> = LINK_IN_TEXT.findAll(text).map { it.value }.distinct().toList()

    /** Numéros de portable écrits dans un message : (valeur normalisée, passage exact). */
    fun numbersIn(text: String): List<Pair<String, String>> =
        NUMBER_IN_TEXT.findAll(text).mapNotNull { m -> number(m.value, mobileOnly = true)?.let { it to m.value } }
            .distinctBy { it.first }.toList()

    /** Clés à chercher pour un numéro, y compris l'ancien format de l'appli (chiffres seuls). */
    fun numberKeys(raw: String): List<String> =
        listOfNotNull(number(raw), normalizePhoneNumber(raw).ifBlank { null }).distinct()
}
