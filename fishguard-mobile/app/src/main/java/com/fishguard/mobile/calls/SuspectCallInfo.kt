package com.fishguard.mobile.calls

import android.content.Intent

/** Ce que l'écran « Appel suspect » montre d'un numéro en liste noire. */
data class SuspectCallInfo(
    val number: String,
    val score: Int,
    /** Nombre de comptes qui l'ont signalé (0 = seulement vous). */
    val reports: Int,
    val category: String?,
    /** "2026-11-30 18:40:00", heure du serveur. */
    val lastReport: String?,
    /** true : confirmé par la communauté ; false : signalé par vous seul. */
    val confirmed: Boolean,
    val note: String?
) {
    fun toExtras(intent: Intent): Intent = intent
        .putExtra("number", number).putExtra("score", score).putExtra("reports", reports)
        .putExtra("category", category).putExtra("last_report", lastReport)
        .putExtra("confirmed", confirmed).putExtra("note", note)

    companion object {
        /** Plus un numéro est signalé, plus le repère avance sur la jauge (75 à 98). */
        fun scoreFor(reports: Int) = (72 + reports * 2).coerceIn(75, 98)

        fun fromExtras(intent: Intent) = SuspectCallInfo(
            number = intent.getStringExtra("number").orEmpty(),
            score = intent.getIntExtra("score", 80),
            reports = intent.getIntExtra("reports", 0),
            category = intent.getStringExtra("category"),
            lastReport = intent.getStringExtra("last_report"),
            confirmed = intent.getBooleanExtra("confirmed", false),
            note = intent.getStringExtra("note")
        )
    }
}
