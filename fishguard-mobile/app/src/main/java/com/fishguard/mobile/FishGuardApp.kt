package com.fishguard.mobile

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.os.Build
import com.fishguard.mobile.data.AppDatabase
import com.fishguard.mobile.data.CommunityRepository
import com.fishguard.mobile.data.SettingsRepository
import com.fishguard.mobile.detection.DetectionEngine
import com.fishguard.mobile.work.BlacklistSyncWorker
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

class FishGuardApp : Application() {

    val database by lazy { AppDatabase.getInstance(this) }
    val settingsRepository by lazy { SettingsRepository(this) }
    val detectionEngine by lazy { DetectionEngine() }
    val communityRepository by lazy { CommunityRepository(database, settingsRepository) }

    /** Travaux courts qui doivent survivre à l'écran qui les lance (purge, synchro). */
    val appScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        try {
            BlacklistSyncWorker.schedule(this)
        } catch (e: Exception) {
            // WorkManager non initialisé (tests) : pas de synchro automatique.
        }
        // L'historique n'est gardé que 90 jours sur le téléphone, comme sur le site.
        appScope.launch {
            try {
                database.threatDao().deleteOlderThan(System.currentTimeMillis() - HISTORY_DAYS * 24L * 3600 * 1000)
            } catch (_: Exception) { }
        }
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "Alertes FishGuard",
                NotificationManager.IMPORTANCE_HIGH
            ).apply {
                description = "Alerte immédiate lorsqu'un message ou un appel suspect est détecté"
            }
            val manager = getSystemService(NotificationManager::class.java)
            manager.createNotificationChannel(channel)
        }
    }

    companion object {
        const val CHANNEL_ID = "fishguard_alerts"
        const val HISTORY_DAYS = 90
    }
}
