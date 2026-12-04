package com.fishguard.mobile.ui.onboarding

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.R
import com.fishguard.mobile.ui.components.*
import com.fishguard.mobile.ui.theme.FishGuardTheme

/** Premier lancement : ce que l'appli va lire, avant les demandes d'autorisation d'Android. */
@Composable
fun OnboardingScreen(onContinue: () -> Unit) {
    val c = FishGuardTheme.colors
    Column(Modifier.fillMaxSize().systemBarsPadding().padding(horizontal = 18.dp)) {
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
            Row(Modifier.padding(top = 24.dp, bottom = 22.dp), verticalAlignment = Alignment.CenterVertically) {
                Icon(painterResource(R.drawable.fg_mark), null, tint = c.accent, modifier = Modifier.size(26.dp))
                Text("FishGuard", style = MaterialTheme.typography.titleLarge, color = c.text, modifier = Modifier.padding(start = 8.dp))
            }
            Text("Avant de commencer", style = MaterialTheme.typography.headlineMedium, color = c.text)
            Text("Voici exactement ce que l'appli va faire sur ce téléphone.",
                style = MaterialTheme.typography.bodyMedium, color = c.muted, modifier = Modifier.padding(top = 4.dp, bottom = 16.dp))
            FlatList {
                Item("Lire les SMS reçus", "Chaque SMS est vérifié dès son arrivée, avant que vous l'ouvriez.")
                Item("Lire les notifications de messagerie",
                    "WhatsApp, Telegram, Messenger : seulement le texte affiché dans la notification. FishGuard ne se connecte jamais à vos comptes.")
                Item("Filtrer les appels",
                    "Le numéro qui appelle est comparé à la liste noire avant que le téléphone sonne. La conversation n'est jamais écoutée sans votre accord.")
                Item("Vous gardez la main",
                    "Chaque protection se coupe dans Compte. Sans compte, tout reste sur le téléphone.")
            }
        }
        Column(Modifier.padding(vertical = 18.dp)) {
            FgButton("Continuer", onContinue)
            Text("Android va vous demander chaque autorisation séparément.",
                style = MaterialTheme.typography.bodySmall, color = c.mutedDim,
                modifier = Modifier.padding(top = 10.dp).align(Alignment.CenterHorizontally))
        }
    }
}

@Composable
private fun Item(title: String, text: String) {
    val c = FishGuardTheme.colors
    Column(Modifier.fillMaxWidth().padding(vertical = 12.dp)) {
        Text(title, style = MaterialTheme.typography.titleSmall, color = c.text)
        Text(text, style = MaterialTheme.typography.bodyMedium, color = c.muted, modifier = Modifier.padding(top = 2.dp))
    }
    Hairline()
}
