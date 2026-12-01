package com.fishguard.mobile.ui

import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Locale

/** Dates et nombres affichés à la française, comme sur le site. */
object Format {
    private val FR = Locale.FRANCE

    private fun dayDiff(t: Long, now: Long): Int {
        val a = Calendar.getInstance().apply { timeInMillis = t; set(Calendar.HOUR_OF_DAY, 12) }
        val b = Calendar.getInstance().apply { timeInMillis = now; set(Calendar.HOUR_OF_DAY, 12) }
        return ((b.timeInMillis - a.timeInMillis) / 86_400_000L).toInt()
    }

    /** Liste d'alertes : « 08:12 », « Hier », « 28 nov. ». */
    fun short(t: Long, now: Long = System.currentTimeMillis()): String = when (dayDiff(t, now)) {
        0 -> SimpleDateFormat("HH:mm", FR).format(t)
        1 -> "Hier"
        else -> SimpleDateFormat("d MMM", FR).format(t)
    }

    /** Détail : « aujourd'hui 08:12 », « hier 18:40 », « 28 nov. 18:40 ». */
    fun long(t: Long, now: Long = System.currentTimeMillis()): String {
        val hour = SimpleDateFormat("HH:mm", FR).format(t)
        return when (dayDiff(t, now)) {
            0 -> "aujourd'hui $hour"
            1 -> "hier $hour"
            else -> SimpleDateFormat("d MMM", FR).format(t) + " $hour"
        }
    }

    /** Date du serveur "2026-11-30 18:40:00" → « hier 18:40 ». */
    fun server(s: String?, now: Long = System.currentTimeMillis()): String? {
        if (s.isNullOrBlank()) return null
        val t = try { SimpleDateFormat("yyyy-MM-dd HH:mm:ss", FR).parse(s)?.time } catch (e: Exception) { null }
            ?: return s.take(10)
        return long(t, now).replaceFirstChar { it.uppercase() }
    }

    /** Fraîcheur de la liste noire : « il y a 2 h », « jamais ». */
    fun since(t: Long, now: Long = System.currentTimeMillis()): String {
        if (t <= 0) return "jamais"
        val min = (now - t) / 60_000
        return when {
            min < 1 -> "à l'instant"
            min < 60 -> "il y a $min min"
            min < 24 * 60 -> "il y a ${min / 60} h"
            else -> "il y a ${min / (24 * 60)} j"
        }
    }

    /** 1248 → « 1 248 ». */
    fun count(n: Int): String = String.format(FR, "%,d", n).replace(' ', ' ').replace(' ', ' ')
}
