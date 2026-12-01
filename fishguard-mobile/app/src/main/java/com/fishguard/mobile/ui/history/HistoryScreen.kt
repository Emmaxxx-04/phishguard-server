package com.fishguard.mobile.ui.history

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.data.ThreatEntity
import com.fishguard.mobile.ui.components.*
import com.fishguard.mobile.ui.home.AlertRow
import com.fishguard.mobile.ui.theme.FishGuardTheme

data class HistoryState(
    val filter: String = "alertes",
    val items: List<ThreatEntity> = emptyList(),
    val now: Long = System.currentTimeMillis()
)

@Composable
fun HistoryScreen(state: HistoryState, onBack: () -> Unit, onFilter: (String) -> Unit, onOpen: (Long) -> Unit) {
    val c = FishGuardTheme.colors
    val shown = when (state.filter) {
        "alertes" -> state.items.filter { it.score >= 30 }
        "surs" -> state.items.filter { it.score < 30 }
        else -> state.items
    }
    Column(Modifier.fillMaxSize().padding(horizontal = 18.dp)) {
        BackHeader("Historique", onBack)
        Segmented(listOf("alertes" to "Alertes", "surs" to "Sûrs", "tout" to "Tout"), state.filter, onFilter,
            Modifier.padding(bottom = 12.dp))
        if (shown.isEmpty()) {
            Text("Rien ici pour l'instant.", style = MaterialTheme.typography.bodyMedium, color = c.mutedDim)
        } else {
            Hairline()
            LazyColumn(Modifier.fillMaxSize()) {
                items(shown, key = { it.id }) { AlertRow(it, state.now) { onOpen(it.id) } }
            }
        }
    }
}
