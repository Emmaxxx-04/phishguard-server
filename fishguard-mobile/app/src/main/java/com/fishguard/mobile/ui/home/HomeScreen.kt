package com.fishguard.mobile.ui.home

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.foundation.background
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.R
import com.fishguard.mobile.data.ThreatEntity
import com.fishguard.mobile.ui.Format
import com.fishguard.mobile.ui.components.*
import com.fishguard.mobile.ui.listTitle
import com.fishguard.mobile.ui.theme.FishGuardTheme

/** État d'une protection : actif, à activer (avec l'action qui l'active), ou coupé par l'utilisateur. */
enum class Guard { ON, TODO, OFF }

data class HomeState(
    val userName: String = "",
    val sms: Guard = Guard.ON,
    val notifications: Guard = Guard.ON,
    val calls: Guard = Guard.TODO,
    val loggedIn: Boolean = false,
    val blacklistNumbers: Int = 0,
    val blacklistSyncedAt: Long = 0,
    val analyzed: Int = 0,
    val scams: Int = 0,
    val flaggedCalls: Int = 0,
    val lastScamAt: Long? = null,
    val recentAlerts: List<ThreatEntity> = emptyList(),
    val now: Long = System.currentTimeMillis()
)

@Composable
fun HomeScreen(
    state: HomeState,
    onOpenThreat: (Long) -> Unit,
    onOpenHistory: () -> Unit,
    onEnableSms: () -> Unit,
    onEnableNotifications: () -> Unit,
    onEnableCalls: () -> Unit,
    onOpenBlacklist: () -> Unit,
    onLogin: () -> Unit
) {
    val c = FishGuardTheme.colors
    val allOn = state.sms == Guard.ON && state.notifications == Guard.ON && state.calls == Guard.ON
    val anyTodo = listOf(state.sms, state.notifications, state.calls).any { it == Guard.TODO }

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 18.dp)) {
        Row(Modifier.fillMaxWidth().padding(top = 12.dp, bottom = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(painterResource(R.drawable.fg_mark), null, tint = c.accent, modifier = Modifier.size(22.dp))
            Text("FishGuard", style = MaterialTheme.typography.titleLarge, color = c.text, modifier = Modifier.padding(start = 8.dp).weight(1f))
            val (label, color) = when {
                allOn -> "Protection active" to c.safe
                anyTodo -> "À compléter" to c.warn
                else -> "Protection partielle" to c.warn
            }
            Box(Modifier.size(7.dp).clip(CircleShape).background(color))
            Text(label, style = MaterialTheme.typography.bodySmall, color = color, modifier = Modifier.padding(start = 6.dp))
        }

        Text(if (state.userName.isNotBlank()) "Bonjour ${state.userName}" else "Bonjour",
            style = MaterialTheme.typography.headlineMedium, color = c.text)
        Text(summary(state), style = MaterialTheme.typography.bodyMedium, color = c.muted)

        StatsRow(
            listOf(
                Stat("Analysés", Format.count(state.analyzed)),
                Stat("Arnaques", Format.count(state.scams), c.danger.takeIf { state.scams > 0 }),
                Stat("Appels signalés", Format.count(state.flaggedCalls))
            ),
            Modifier.padding(top = 16.dp)
        )

        SectionLabel("Ce qui est surveillé")
        FlatList {
            ListRow("SMS", "Chaque SMS reçu est vérifié", onClick = onEnableSms.takeIf { state.sms == Guard.TODO }) {
                GuardStatus(state.sms)
            }
            ListRow("WhatsApp, Telegram, Messenger", "Via les notifications",
                onClick = onEnableNotifications.takeIf { state.notifications == Guard.TODO }) {
                GuardStatus(state.notifications)
            }
            ListRow("Appels", "Numéros de la liste noire filtrés", onClick = onEnableCalls.takeIf { state.calls == Guard.TODO }) {
                GuardStatus(state.calls)
            }
            if (state.loggedIn) {
                ListRow("Liste noire",
                    "${Format.count(state.blacklistNumbers)} numéros · à jour ${Format.since(state.blacklistSyncedAt, state.now)}",
                    onClick = onOpenBlacklist) {
                    val fresh = state.blacklistSyncedAt > 0 && state.now - state.blacklistSyncedAt < 2 * 86_400_000L
                    StatusText(if (fresh) "À jour" else "À mettre à jour", if (fresh) c.safe else c.warn)
                }
            } else {
                ListRow("Liste noire communautaire", "Connectez votre compte FishGuard pour la recevoir", onClick = onLogin) {
                    StatusText("Se connecter", c.warn)
                }
            }
        }

        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Bottom) {
            SectionLabel("Dernières alertes", Modifier.weight(1f))
            TextLink("Historique", onOpenHistory, Modifier.padding(bottom = 4.dp))
        }
        if (state.recentAlerts.isEmpty()) {
            Text(
                "Aucune alerte pour l'instant. Les messages douteux et les arnaques apparaîtront ici.",
                style = MaterialTheme.typography.bodyMedium, color = c.mutedDim,
                modifier = Modifier.padding(top = 4.dp)
            )
        } else {
            FlatList {
                state.recentAlerts.forEach { AlertRow(it, state.now) { onOpenThreat(it.id) } }
            }
        }
        Spacer(Modifier.height(24.dp))
    }
}

private fun summary(s: HomeState): String {
    val dayStart = java.util.Calendar.getInstance().apply {
        timeInMillis = s.now
        set(java.util.Calendar.HOUR_OF_DAY, 0); set(java.util.Calendar.MINUTE, 0)
    }.timeInMillis
    val last = s.lastScamAt
    return when {
        last != null && last >= dayStart -> "Une arnaque a été repérée aujourd'hui, à ${Format.short(last, s.now)}."
        s.analyzed == 0 -> "FishGuard vérifiera vos messages dès leur arrivée."
        else -> "Rien d'anormal aujourd'hui."
    }
}

@Composable
private fun GuardStatus(g: Guard) {
    val c = FishGuardTheme.colors
    when (g) {
        Guard.ON -> StatusText("Actif", c.safe)
        Guard.TODO -> StatusText("Activer", c.warn)
        Guard.OFF -> StatusText("Coupé", c.mutedDim)
    }
}

@Composable
fun AlertRow(t: ThreatEntity, now: Long, onClick: () -> Unit) {
    val c = FishGuardTheme.colors
    ListRow(
        title = t.listTitle(),
        subtitle = t.messagePreview.replace('\n', ' '),
        onClick = onClick,
        leading = {
            Text("${t.score}", color = c.forScore(t.score), style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold, modifier = Modifier.width(30.dp))
        },
        trailing = { Text(Format.short(t.timestamp, now), style = MaterialTheme.typography.bodySmall, color = c.mutedDim) }
    )
}
