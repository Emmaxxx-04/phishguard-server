package com.fishguard.mobile.calls

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.telecom.TelecomManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Surface
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.fishguard.mobile.FishGuardApp
import com.fishguard.mobile.ui.call.SuspectCallScreen
import com.fishguard.mobile.ui.theme.FishGuardTheme

/** Écran plein « Appel suspect », lancé par ScamCallScreeningService. */
class SuspectCallActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val info = SuspectCallInfo.fromExtras(intent)
        val blocked = intent.getBooleanExtra(EXTRA_BLOCKED, false)
        val app = application as FishGuardApp
        NotificationManagerCompat.from(this).cancel(515_151)

        setContent {
            val mode by app.settingsRepository.themeMode.collectAsState(initial = "SYSTEM")
            val dark = when (mode) { "LIGHT" -> false; "DARK" -> true; else -> isSystemInDarkTheme() }
            FishGuardTheme(darkTheme = dark) {
                Surface(Modifier.fillMaxSize()) {
                    SuspectCallScreen(
                        info = info,
                        blocked = blocked,
                        canEndCall = canEndCall(),
                        onDecline = { endCall(); finish() },
                        onAnswer = { finish() },
                        onClose = { finish() }
                    )
                }
            }
        }
    }

    private fun canEndCall(): Boolean = Build.VERSION.SDK_INT >= Build.VERSION_CODES.P &&
        ContextCompat.checkSelfPermission(this, Manifest.permission.ANSWER_PHONE_CALLS) == PackageManager.PERMISSION_GRANTED

    @SuppressLint("MissingPermission")
    @Suppress("DEPRECATION")
    private fun endCall() {
        if (!canEndCall()) return
        try {
            getSystemService(TelecomManager::class.java)?.endCall()
        } catch (e: Exception) {
            // Refusé par le système : l'utilisateur raccroche lui-même.
        }
    }

    companion object {
        const val EXTRA_BLOCKED = "blocked"

        fun intent(context: Context, info: SuspectCallInfo, blocked: Boolean): Intent =
            info.toExtras(Intent(context, SuspectCallActivity::class.java))
                .putExtra(EXTRA_BLOCKED, blocked)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
    }
}
