package com.fishguard.mobile.ui.account

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.fishguard.mobile.ui.components.*
import com.fishguard.mobile.ui.theme.FishGuardTheme

data class LoginState(
    val email: String = "",
    val password: String = "",
    val busy: Boolean = false,
    val error: String? = null,
    val serverHost: String = "fishguard.me"
)

/** Connexion avec le compte du site : plus d'adresse de serveur ni de clé à taper. */
@Composable
fun LoginScreen(
    state: LoginState,
    onBack: () -> Unit,
    onEmail: (String) -> Unit,
    onPassword: (String) -> Unit,
    onSubmit: () -> Unit,
    onCreateAccount: () -> Unit
) {
    val c = FishGuardTheme.colors
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 18.dp)) {
        BackHeader("Connexion", onBack)
        Text("Votre compte FishGuard", style = MaterialTheme.typography.headlineMedium, color = c.text)
        Text(
            "Le même que sur ${state.serverHost}. Vous recevez la liste noire de la communauté et l'analyse détaillée du serveur.",
            style = MaterialTheme.typography.bodyMedium, color = c.muted, modifier = Modifier.padding(top = 4.dp, bottom = 18.dp)
        )
        OutlinedTextField(
            value = state.email, onValueChange = onEmail, label = { Text("Email") }, singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
            shape = RoundedCornerShape(8.dp), colors = fgTextFieldColors(), modifier = Modifier.fillMaxWidth()
        )
        Spacer(Modifier.height(10.dp))
        OutlinedTextField(
            value = state.password, onValueChange = onPassword, label = { Text("Mot de passe") }, singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
            shape = RoundedCornerShape(8.dp), colors = fgTextFieldColors(), modifier = Modifier.fillMaxWidth()
        )
        state.error?.let { Text(it, color = c.danger, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 10.dp)) }
        Spacer(Modifier.height(16.dp))
        FgButton(if (state.busy) "Connexion…" else "Se connecter", onSubmit,
            enabled = !state.busy && state.email.isNotBlank() && state.password.isNotBlank())
        TextLink("Créer un compte sur ${state.serverHost}", onCreateAccount, Modifier.padding(top = 12.dp).align(Alignment.CenterHorizontally))
        Text(
            "Le téléphone reçoit une clé qui lui est propre. Vous pouvez la révoquer à tout moment sur le site, dans Réglages > Connexions.",
            style = MaterialTheme.typography.bodySmall, color = c.mutedDim, modifier = Modifier.padding(top = 18.dp)
        )
    }
}
