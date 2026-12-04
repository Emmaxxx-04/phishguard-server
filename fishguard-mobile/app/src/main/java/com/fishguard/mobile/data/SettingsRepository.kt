package com.fishguard.mobile.data

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.fishguard.mobile.net.DEFAULT_SERVER_URL
import com.fishguard.mobile.ui.theme.normaliserTheme
import kotlinx.coroutines.flow.map

private val Context.dataStore by preferencesDataStore(name = "fishguard_settings")

class SettingsRepository(private val context: Context) {

    companion object {
        val KEY_BACKEND_URL = stringPreferencesKey("backend_url")
        val KEY_MODE = stringPreferencesKey("detection_mode") // "LOCAL_ONLY" | "BACKEND_PREFERRED"
        val KEY_MONITOR_WHATSAPP = booleanPreferencesKey("monitor_whatsapp")
        val KEY_MONITOR_SMS = booleanPreferencesKey("monitor_sms")
        val KEY_MONITOR_OTHER_NOTIFS = booleanPreferencesKey("monitor_other_notifs")
        val KEY_ONBOARDING_DONE = booleanPreferencesKey("onboarding_done")
        val KEY_THEME_MODE = stringPreferencesKey("theme_mode") // id de FG_THEMES ou "auto" (0.2.0 : SYSTEM / LIGHT / DARK)
        val KEY_SENSITIVITY = stringPreferencesKey("sensitivity") // "LOW" | "NORMAL" | "HIGH"
        val KEY_BACKEND_API_KEY = stringPreferencesKey("backend_api_key")
        val KEY_CALL_ASSISTANT_ENABLED = booleanPreferencesKey("call_assistant_enabled")
        val KEY_IGNORE_MEDIA_NOTIFS = booleanPreferencesKey("ignore_media_notifs")
        val KEY_IGNORE_GROUP_SUMMARIES = booleanPreferencesKey("ignore_group_summaries")
        // 0.2.0 : compte du site et liste noire communautaire
        val KEY_USER_NAME = stringPreferencesKey("user_name")
        val KEY_BLOCK_CONFIRMED_CALLS = booleanPreferencesKey("block_confirmed_calls")
        val KEY_ALERT_BLACKLISTED_SMS = booleanPreferencesKey("alert_blacklisted_sms")
        val KEY_BLACKLIST_SYNCED_AT = longPreferencesKey("blacklist_synced_at")
    }

    private val data = context.dataStore.data

    /** Adresse du serveur ; vide = service officiel. */
    val serverUrl = data.map { it[KEY_BACKEND_URL].orEmpty().ifBlank { DEFAULT_SERVER_URL } }
    suspend fun setServerUrl(url: String) = context.dataStore.edit { it[KEY_BACKEND_URL] = url.trim() }

    /** Clé personnelle obtenue à la connexion (POST /api/mobile/login). Vide = pas connecté. */
    val apiKey = data.map { it[KEY_BACKEND_API_KEY].orEmpty() }
    val userName = data.map { it[KEY_USER_NAME].orEmpty() }
    suspend fun setAccount(apiKey: String, userName: String) = context.dataStore.edit {
        it[KEY_BACKEND_API_KEY] = apiKey
        it[KEY_USER_NAME] = userName
    }
    suspend fun clearAccount() = context.dataStore.edit {
        it.remove(KEY_BACKEND_API_KEY)
        it.remove(KEY_USER_NAME)
    }

    /** Par défaut : téléphone puis serveur (le serveur n'est appelé que si un compte est connecté). */
    val detectionMode = data.map { it[KEY_MODE] ?: "BACKEND_PREFERRED" }
    suspend fun setDetectionMode(mode: String) = context.dataStore.edit { it[KEY_MODE] = mode }

    val monitorWhatsapp = data.map { it[KEY_MONITOR_WHATSAPP] ?: true }
    suspend fun setMonitorWhatsapp(enabled: Boolean) = context.dataStore.edit { it[KEY_MONITOR_WHATSAPP] = enabled }

    val monitorSms = data.map { it[KEY_MONITOR_SMS] ?: true }
    suspend fun setMonitorSms(enabled: Boolean) = context.dataStore.edit { it[KEY_MONITOR_SMS] = enabled }

    /** Telegram, Messenger, Signal... (activé par défaut depuis 0.2.0 pour les nouvelles installations). */
    val monitorOtherNotifs = data.map { it[KEY_MONITOR_OTHER_NOTIFS] ?: true }
    suspend fun setMonitorOtherNotifs(enabled: Boolean) = context.dataStore.edit { it[KEY_MONITOR_OTHER_NOTIFS] = enabled }

    val onboardingDone = data.map { it[KEY_ONBOARDING_DONE] ?: false }
    suspend fun setOnboardingDone(done: Boolean) = context.dataStore.edit { it[KEY_ONBOARDING_DONE] = done }

    /** Thème choisi (Compte > Thème). Clair par défaut ; anciennes valeurs converties. */
    val themeMode = data.map { normaliserTheme(it[KEY_THEME_MODE]) }
    suspend fun setThemeMode(mode: String) = context.dataStore.edit { it[KEY_THEME_MODE] = mode }

    val sensitivity = data.map { it[KEY_SENSITIVITY] ?: "NORMAL" }
    suspend fun setSensitivity(level: String) = context.dataStore.edit { it[KEY_SENSITIVITY] = level }

    val callAssistantEnabled = data.map { it[KEY_CALL_ASSISTANT_ENABLED] ?: true }
    suspend fun setCallAssistantEnabled(enabled: Boolean) = context.dataStore.edit { it[KEY_CALL_ASSISTANT_ENABLED] = enabled }

    val ignoreMediaNotifications = data.map { it[KEY_IGNORE_MEDIA_NOTIFS] ?: true }
    suspend fun setIgnoreMediaNotifications(enabled: Boolean) = context.dataStore.edit { it[KEY_IGNORE_MEDIA_NOTIFS] = enabled }

    val ignoreGroupSummaries = data.map { it[KEY_IGNORE_GROUP_SUMMARIES] ?: true }
    suspend fun setIgnoreGroupSummaries(enabled: Boolean) = context.dataStore.edit { it[KEY_IGNORE_GROUP_SUMMARIES] = enabled }

    /** Refuser automatiquement les appels des numéros confirmés par la communauté. */
    val blockConfirmedCalls = data.map { it[KEY_BLOCK_CONFIRMED_CALLS] ?: true }
    suspend fun setBlockConfirmedCalls(enabled: Boolean) = context.dataStore.edit { it[KEY_BLOCK_CONFIRMED_CALLS] = enabled }

    /** Alerter quand l'expéditeur d'un SMS ou un lien du message est en liste noire. */
    val alertBlacklistedSms = data.map { it[KEY_ALERT_BLACKLISTED_SMS] ?: true }
    suspend fun setAlertBlacklistedSms(enabled: Boolean) = context.dataStore.edit { it[KEY_ALERT_BLACKLISTED_SMS] = enabled }

    val blacklistSyncedAt = data.map { it[KEY_BLACKLIST_SYNCED_AT] ?: 0L }
    suspend fun setBlacklistSyncedAt(time: Long) = context.dataStore.edit { it[KEY_BLACKLIST_SYNCED_AT] = time }
}
