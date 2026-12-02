package com.fishguard.mobile

import android.Manifest
import android.app.role.RoleManager
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Surface
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import com.fishguard.mobile.ui.AppViewModel
import com.fishguard.mobile.ui.SystemAccess
import com.fishguard.mobile.ui.navigation.FishGuardNavHost
import com.fishguard.mobile.ui.navigation.SystemActions
import com.fishguard.mobile.ui.onboarding.OnboardingScreen
import com.fishguard.mobile.ui.theme.FishGuardTheme
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {

    private val app get() = application as FishGuardApp
    private val vm: AppViewModel by viewModels { AppViewModel.Factory(application as FishGuardApp) }

    /** Alerte à ouvrir (touchée depuis une notification). */
    private var pendingThreatId by mutableStateOf<Long?>(null)

    private val permissionsLauncher = registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        refreshAccess()
    }

    private val roleLauncher = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) {
        refreshAccess()
        // Le bouton « Refuser l'appel » de l'écran Appel suspect en a besoin.
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P && !granted(Manifest.permission.ANSWER_PHONE_CALLS)) {
            permissionsLauncher.launch(arrayOf(Manifest.permission.ANSWER_PHONE_CALLS))
        }
    }

    private val qrLauncher = registerForActivityResult(ScanContract()) { result ->
        result.contents?.let { vm.onQrScanned(it) }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        pendingThreatId = threatIdFrom(intent)

        setContent {
            val onboardingDone by app.settingsRepository.onboardingDone.collectAsState(initial = null)
            val themeMode by vm.themeMode.collectAsState()
            val dark = when (themeMode) { "LIGHT" -> false; "DARK" -> true; else -> isSystemInDarkTheme() }

            FishGuardTheme(darkTheme = dark) {
                Surface(Modifier.fillMaxSize()) {
                    when (onboardingDone) {
                        null -> Unit // DataStore pas encore lu : rien, pour éviter un flash
                        false -> OnboardingScreen(onContinue = {
                            lifecycleScope.launch { app.settingsRepository.setOnboardingDone(true) }
                            requestRuntimePermissions()
                        })
                        true -> FishGuardNavHost(
                            vm = vm,
                            system = SystemActions(
                                enableSms = ::requestRuntimePermissions,
                                openNotificationAccess = { startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)) },
                                requestCallScreening = ::requestCallScreeningRole,
                                openFullScreenSetting = ::openFullScreenIntentSettings,
                                scanQr = ::scanQr
                            ),
                            openThreatId = pendingThreatId,
                            onThreatOpened = { pendingThreatId = null }
                        )
                    }
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        threatIdFrom(intent)?.let { pendingThreatId = it }
    }

    override fun onResume() {
        super.onResume()
        refreshAccess()
    }

    private fun threatIdFrom(intent: Intent?): Long? =
        intent?.getLongExtra(EXTRA_THREAT_ID, -1L)?.takeIf { it > 0 }

    private fun granted(p: String) = ContextCompat.checkSelfPermission(this, p) == PackageManager.PERMISSION_GRANTED

    private fun refreshAccess() {
        val listeners = Settings.Secure.getString(contentResolver, "enabled_notification_listeners")
        val role = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            getSystemService(RoleManager::class.java)?.isRoleHeld(RoleManager.ROLE_CALL_SCREENING) == true
        } else false
        vm.access.value = SystemAccess(
            notifications = listeners?.contains(packageName) == true,
            sms = granted(Manifest.permission.RECEIVE_SMS),
            callsRole = role
        )
    }

    private fun requestRuntimePermissions() {
        val permissions = mutableListOf(
            Manifest.permission.RECEIVE_SMS,
            Manifest.permission.READ_SMS,
            Manifest.permission.READ_PHONE_STATE,
            Manifest.permission.READ_CONTACTS
        )
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) permissions += Manifest.permission.POST_NOTIFICATIONS
        val missing = permissions.filterNot(::granted)
        if (missing.isNotEmpty()) {
            permissionsLauncher.launch(missing.toTypedArray())
        } else if (!granted(Manifest.permission.RECEIVE_SMS)) {
            openAppSettings()
        }
    }

    private fun requestCallScreeningRole() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val roleManager = getSystemService(RoleManager::class.java)
            if (roleManager != null && roleManager.isRoleAvailable(RoleManager.ROLE_CALL_SCREENING)) {
                if (!roleManager.isRoleHeld(RoleManager.ROLE_CALL_SCREENING)) {
                    roleLauncher.launch(roleManager.createRequestRoleIntent(RoleManager.ROLE_CALL_SCREENING))
                } else {
                    // Déjà accordé : on ouvre l'écran système pour pouvoir le retirer.
                    startActivity(Intent(Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS))
                }
                return
            }
        }
        openAppSettings()
    }

    private fun scanQr() {
        qrLauncher.launch(
            ScanOptions()
                .setDesiredBarcodeFormats(ScanOptions.QR_CODE)
                .setPrompt("Visez le QR code")
                .setBeepEnabled(false)
                .setOrientationLocked(false)
        )
    }

    private fun openAppSettings() {
        startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null)))
    }

    /** Android 14+ : autorisation d'afficher l'écran Appel suspect par-dessus l'écran verrouillé. */
    private fun openFullScreenIntentSettings() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            startActivity(Intent(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT, Uri.fromParts("package", packageName, null)))
        } else {
            openAppSettings()
        }
    }

    companion object {
        const val EXTRA_THREAT_ID = "threat_id"
    }
}
