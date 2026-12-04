package com.fishguard.mobile.ui.blacklist

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.data.CommunityEntryEntity
import com.fishguard.mobile.data.Normalize
import com.fishguard.mobile.data.ScamNumberEntity
import com.fishguard.mobile.net.MyReport
import com.fishguard.mobile.ui.Format
import com.fishguard.mobile.ui.components.*
import com.fishguard.mobile.ui.theme.FishGuardTheme

data class BlacklistState(
    val loggedIn: Boolean = false,
    val numbers: Int = 0,
    val links: Int = 0,
    val syncedAt: Long = 0,
    val syncing: Boolean = false,
    val blockCalls: Boolean = true,
    val alertSms: Boolean = true,
    val query: String = "",
    val searchResults: List<CommunityEntryEntity>? = null,
    val myReports: List<MyReport> = emptyList(),
    val myNumbers: List<ScamNumberEntity> = emptyList(),
    val error: String? = null,
    val now: Long = System.currentTimeMillis()
)

@Composable
fun BlacklistScreen(
    state: BlacklistState,
    onBlockCalls: (Boolean) -> Unit,
    onAlertSms: (Boolean) -> Unit,
    onQuery: (String) -> Unit,
    onRefresh: () -> Unit,
    onReport: () -> Unit,
    onLogin: () -> Unit,
    onUnblock: (Long) -> Unit
) {
    val c = FishGuardTheme.colors
    Column(Modifier.fillMaxSize()) {
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 18.dp)) {
            ScreenTitle("Liste noire", "Numéros et liens confirmés par la communauté FishGuard.")

            if (!state.loggedIn) {
                Text(
                    "Connectez votre compte FishGuard pour recevoir la liste noire de la communauté et signaler vous aussi.",
                    style = MaterialTheme.typography.bodyMedium, color = c.text, modifier = Modifier.padding(top = 14.dp)
                )
                Spacer(Modifier.height(12.dp))
                FgButton("Se connecter", onLogin)
            } else {
                StatsRow(
                    listOf(
                        Stat("Numéros", Format.count(state.numbers)),
                        Stat("Liens", Format.count(state.links)),
                        Stat("Mise à jour", if (state.syncing) "en cours" else Format.since(state.syncedAt, state.now), small = true)
                    ),
                    Modifier.padding(top = 16.dp)
                )
                Row(Modifier.fillMaxWidth().padding(top = 4.dp), horizontalArrangement = Arrangement.End) {
                    TextLink(if (state.syncing) "Mise à jour…" else "Mettre à jour", onRefresh)
                }
            }
            state.error?.let { Text(it, color = c.danger, style = MaterialTheme.typography.bodySmall) }

            SectionLabel("Blocage")
            FlatList {
                ListRow("Bloquer les appels confirmés", "Refus automatique, vous êtes prévenu") {
                    FgSwitch(state.blockCalls, onBlockCalls)
                }
                ListRow("Alerter sur les SMS", "Si l'expéditeur ou un lien est listé") {
                    FgSwitch(state.alertSms, onAlertSms)
                }
            }

            if (state.loggedIn) {
                OutlinedTextField(
                    value = state.query,
                    onValueChange = onQuery,
                    placeholder = { Text("Chercher un numéro ou un lien") },
                    leadingIcon = { Icon(Icons.Outlined.Search, null, tint = c.mutedDim) },
                    singleLine = true,
                    shape = RoundedCornerShape(8.dp),
                    colors = fgTextFieldColors(),
                    modifier = Modifier.fillMaxWidth().padding(top = 16.dp)
                )
                state.searchResults?.let { results ->
                    if (results.isEmpty()) {
                        Text("Rien dans la liste noire pour « ${state.query.trim()} ».", style = MaterialTheme.typography.bodySmall,
                            color = c.mutedDim, modifier = Modifier.padding(top = 8.dp))
                    } else {
                        FlatList(Modifier.padding(top = 8.dp)) {
                            results.forEach { e ->
                                ListRow(
                                    if (e.kind == "numero") Normalize.formatNumber(e.value) else e.value,
                                    listOfNotNull(e.categoryLabel, "${e.reports} signalements").joinToString(" · ")
                                ) { Tag("Confirmé", TagKind.DANGER) }
                            }
                        }
                    }
                }
            }

            if (state.myReports.isNotEmpty()) {
                SectionLabel("Mes signalements")
                FlatList {
                    state.myReports.forEach { r ->
                        val confirmed = r.statut == "confirme"
                        val n = r.signalements ?: 0
                        ListRow(
                            r.affichage.orEmpty(),
                            listOfNotNull(r.categorieLabel?.substringBefore(" ("), "$n signalement${if (n > 1) "s" else ""}").joinToString(" · ")
                        ) { Tag(if (confirmed) "Confirmé" else "En attente", if (confirmed) TagKind.SAFE else TagKind.WARN) }
                    }
                }
            }

            if (state.myNumbers.isNotEmpty()) {
                SectionLabel("Bloqués sur ce téléphone")
                FlatList {
                    state.myNumbers.forEach { n ->
                        ListRow(Normalize.number(n.number)?.let(Normalize::formatNumber) ?: n.number, n.note) {
                            TextLink("Débloquer", { onUnblock(n.id) })
                        }
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
        }
        Box(Modifier.padding(horizontal = 18.dp, vertical = 10.dp)) {
            FgButton("Signaler un numéro ou un lien", onReport)
        }
    }
}
