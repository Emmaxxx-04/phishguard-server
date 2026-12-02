package com.fishguard.mobile.calls

import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import android.telecom.Call
import android.telecom.CallScreeningService
import android.telecom.CallScreeningService.CallResponse
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import com.google.gson.Gson
import com.fishguard.mobile.FishGuardApp
import com.fishguard.mobile.R
import com.fishguard.mobile.data.Normalize
import com.fishguard.mobile.data.ThreatEntity
import com.fishguard.mobile.detection.DetectionResult
import com.fishguard.mobile.detection.ThreatSignal
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Rôle système « Filtrage des appels » (le même que Truecaller ou Google
 * Téléphone) : FishGuard voit le numéro appelant AVANT que le téléphone sonne,
 * jamais le contenu de la conversation. L'utilisateur accorde ce rôle une fois
 * (Compte > Protections > Appels).
 *
 * Numéro confirmé par la communauté et blocage activé : l'appel est refusé et
 * une notification l'explique. Sinon, numéro signalé : le téléphone sonne et
 * l'écran « Appel suspect » s'affiche par-dessus pour laisser choisir.
 */
class ScamCallScreeningService : CallScreeningService() {

    override fun onScreenCall(callDetails: Call.Details) {
        val rawNumber = callDetails.handle?.schemeSpecificPart
        if (rawNumber.isNullOrBlank()) {
            respondToCall(callDetails, allow())
            return
        }
        val app = applicationContext as FishGuardApp

        CoroutineScope(Dispatchers.IO).launch {
            // Le système attend une réponse rapide : au-delà, on laisse sonner.
            val info = withTimeoutOrNull(2_000) { lookup(app, rawNumber) }
            val block = info != null && info.confirmed && app.settingsRepository.blockConfirmedCalls.first()
            respondToCall(callDetails, if (block) reject() else allow())
            if (info != null) {
                logCall(app, info, blocked = block)
                showSuspectCall(this@ScamCallScreeningService, info, blocked = block)
            }
        }
    }

    private suspend fun lookup(app: FishGuardApp, rawNumber: String): SuspectCallInfo? {
        app.communityRepository.findNumber(rawNumber)?.let { e ->
            return SuspectCallInfo(
                number = Normalize.formatNumber(e.value),
                score = SuspectCallInfo.scoreFor(e.reports),
                reports = e.reports,
                category = e.categoryLabel,
                lastReport = e.lastReportAt,
                confirmed = true,
                note = null
            )
        }
        val keys = Normalize.numberKeys(rawNumber)
        if (keys.isEmpty()) return null
        val mine = app.database.scamNumberDao().findByAnyKey(keys) ?: return null
        return SuspectCallInfo(
            number = Normalize.number(rawNumber)?.let(Normalize::formatNumber) ?: rawNumber,
            score = mine.linkedScore ?: 70,
            reports = 0,
            category = null,
            lastReport = null,
            confirmed = false,
            note = mine.note
        )
    }

    private fun allow() = CallResponse.Builder()
        .setDisallowCall(false)
        .setRejectCall(false)
        .setSkipCallLog(false)
        .setSkipNotification(false)
        .build()

    private fun reject() = CallResponse.Builder()
        .setDisallowCall(true)
        .setRejectCall(true)
        .setSkipCallLog(false)
        .setSkipNotification(true)
        .build()

    private suspend fun logCall(app: FishGuardApp, info: SuspectCallInfo, blocked: Boolean) {
        val why = if (info.confirmed) {
            "Numéro confirmé par ${info.reports} utilisateurs FishGuard" + (info.category?.let { " : $it" } ?: "") + "."
        } else {
            "Vous avez signalé ce numéro" + (info.note?.let { " : $it" } ?: "") + "."
        }
        val signals = listOf(ThreatSignal("Numéro en liste noire", why, 40, level = "high"))
        app.database.threatDao().insert(
            ThreatEntity(
                timestamp = System.currentTimeMillis(),
                sourceApp = "Appel",
                sender = info.number,
                messagePreview = if (blocked) "Appel refusé automatiquement" else "Appel d'un numéro signalé",
                fullMessage = (if (blocked) "Appel refusé automatiquement : " else "Appel entrant d'un numéro signalé : ") + info.number,
                score = info.score,
                riskLevel = DetectionResult.scoreToLevel(info.score).name,
                engine = "liste noire",
                signalsJson = Gson().toJson(signals)
            )
        )
    }

    companion object {
        private const val NOTIFICATION_ID = 515_151

        fun showSuspectCall(context: Context, info: SuspectCallInfo, blocked: Boolean) {
            val intent = SuspectCallActivity.intent(context, info, blocked)
            val pending = PendingIntent.getActivity(
                context, NOTIFICATION_ID, intent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            val title = if (blocked) "Appel refusé : ${info.number}" else "Appel suspect : ${info.number}"
            val text = if (info.confirmed) {
                "Signalé par ${info.reports} utilisateurs" + (info.category?.let { " · $it" } ?: "")
            } else "Vous avez signalé ce numéro"
            val builder = NotificationCompat.Builder(context, FishGuardApp.CHANNEL_ID)
                .setSmallIcon(R.drawable.ic_shield)
                .setColor(0xFFF0563A.toInt())
                .setContentTitle(title)
                .setContentText(text)
                .setPriority(if (blocked) NotificationCompat.PRIORITY_HIGH else NotificationCompat.PRIORITY_MAX)
                .setCategory(NotificationCompat.CATEGORY_CALL)
                .setContentIntent(pending)
                .setAutoCancel(true)
            // Appel qui sonne : l'écran s'affiche directement par-dessus.
            val canFullScreen = Build.VERSION.SDK_INT < Build.VERSION_CODES.UPSIDE_DOWN_CAKE ||
                context.getSystemService(NotificationManager::class.java)?.canUseFullScreenIntent() == true
            if (!blocked && canFullScreen) builder.setFullScreenIntent(pending, true)
            try {
                NotificationManagerCompat.from(context).notify(NOTIFICATION_ID, builder.build())
            } catch (e: SecurityException) {
                // Notifications refusées : l'appel reste visible dans l'historique.
            }
        }
    }
}
