package com.fishguard.mobile.ui.learn

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.ui.components.*
import com.fishguard.mobile.ui.theme.FishGuardTheme

@Composable
fun LearnScreen(onBack: () -> Unit) {
    val c = FishGuardTheme.colors
    var open by remember { mutableStateOf<Int?>(0) }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 18.dp)) {
        BackHeader("Apprendre", onBack)
        Text("Repérer une arnaque", style = MaterialTheme.typography.headlineMedium, color = c.text)
        Text("${LearnContent.articles.size} fiches courtes, disponibles sans connexion.",
            style = MaterialTheme.typography.bodyMedium, color = c.muted, modifier = Modifier.padding(bottom = 14.dp))
        FlatList {
            LearnContent.articles.forEachIndexed { i, a ->
                Column(Modifier.fillMaxWidth().clickable { open = if (open == i) null else i }.padding(vertical = 12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("${i + 1}".padStart(2, '0'), style = MaterialTheme.typography.labelMedium, color = c.accent,
                            modifier = Modifier.width(28.dp))
                        Text(a.title, style = MaterialTheme.typography.titleSmall, color = c.text, modifier = Modifier.weight(1f))
                        Icon(if (open == i) Icons.Filled.KeyboardArrowUp else Icons.Filled.KeyboardArrowDown, null, tint = c.mutedDim)
                    }
                    if (open == i) {
                        Column(Modifier.padding(start = 28.dp, top = 6.dp)) {
                            Text(a.summary, style = MaterialTheme.typography.bodyMedium, color = c.muted)
                            Bullets("À faire", a.doThis, c.safe)
                            Bullets("À éviter", a.avoidThis, c.danger)
                        }
                    }
                }
                Hairline()
            }
        }
        Spacer(Modifier.height(24.dp))
    }
}

@Composable
private fun Bullets(title: String, items: List<String>, color: androidx.compose.ui.graphics.Color) {
    val c = FishGuardTheme.colors
    Text(title, style = MaterialTheme.typography.labelMedium, color = color, modifier = Modifier.padding(top = 10.dp, bottom = 4.dp))
    items.forEach {
        Row(Modifier.padding(bottom = 4.dp)) {
            Text("–", color = c.mutedDim, modifier = Modifier.width(14.dp))
            Text(it, style = MaterialTheme.typography.bodyMedium, color = c.text)
        }
    }
}
