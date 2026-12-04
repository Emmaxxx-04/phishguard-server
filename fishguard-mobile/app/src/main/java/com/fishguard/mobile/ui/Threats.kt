package com.fishguard.mobile.ui

import com.fishguard.mobile.data.ThreatEntity
import com.fishguard.mobile.detection.ThreatSignal
import com.google.gson.Gson
import com.google.gson.reflect.TypeToken

private val gson = Gson()

/** Indices enregistrés avec une alerte (JSON) ; liste vide si illisible. */
fun ThreatEntity.signals(): List<ThreatSignal> = try {
    gson.fromJson<List<ThreatSignal>>(signalsJson, object : TypeToken<List<ThreatSignal>>() {}.type)
        .orEmpty().filter { it.category != null }
} catch (e: Exception) {
    emptyList()
}

/** « SMS de +228 90 12 34 56 », « WhatsApp de Kossi », « Appel de … ». */
fun ThreatEntity.headline(): String = when {
    sender.isBlank() -> sourceApp
    sourceApp == "Appel" -> "Appel de $sender"
    sourceApp == "Vérification" -> "Message vérifié"
    else -> "$sourceApp de $sender"
}

/** Ligne de liste : « +228 90 12 34 56 · SMS ». */
fun ThreatEntity.listTitle(): String = when {
    sender.isBlank() -> sourceApp
    else -> "$sender · $sourceApp"
}

/** Conseils par verdict, repris du site (analyzer.ADVICE). */
object Advice {
    val scam = listOf(
        "Ne répondez pas et ne cliquez sur aucun lien.",
        "Ne donnez jamais votre code PIN ni un code reçu par SMS, même à quelqu'un qui dit être un agent.",
        "Vérifiez votre solde avec le code USSD officiel de votre opérateur.",
        "Bloquez l'expéditeur, puis supprimez le message."
    )
    val doubtful = listOf(
        "Ne faites rien dans l'urgence : un vrai service vous laisse le temps.",
        "Vérifiez auprès de la personne ou du service par un autre moyen (numéro officiel, agence).",
        "Ne renvoyez pas d'argent « reçu par erreur » avant d'avoir vérifié votre solde."
    )
}
