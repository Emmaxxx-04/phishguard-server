// FishGuard - reglages : cle API (automatique ou manuelle) et adresse du
// serveur. La cle est stockee dans chrome.storage.local et n'est lue que
// par le service worker. Elle n'est jamais reaffichee en entier : seul son
// debut sert a la reconnaitre dans la liste des cles du site.

const DEFAULT_SERVER = "https://fishguard.me";
const input = document.getElementById("apiKey");
const status = document.getElementById("status");
const autoStatus = document.getElementById("autoStatus");
const autoFetchBtn = document.getElementById("autoFetchBtn");
const serverInput = document.getElementById("server");
const serverStatus = document.getElementById("serverStatus");

function flash(elem, ok, text) {
  elem.classList.remove("ok", "err");
  elem.classList.add(ok ? "ok" : "err");
  elem.textContent = text;
}

function showStoredKey(key) {
  input.value = "";
  input.placeholder = key ? `Clé enregistrée : ${key.slice(0, 8)}…` : "colle ta clé ici";
}

chrome.storage.local.get(["fishguard_api_key", "fishguard_server"], (data) => {
  showStoredKey(data.fishguard_api_key);
  serverInput.value = data.fishguard_server || DEFAULT_SERVER;
});

document.getElementById("saveBtn").addEventListener("click", () => {
  const key = input.value.trim();
  if (!/^[a-f0-9]{32,128}$/i.test(key)) {
    flash(status, false, "Cette clé ne ressemble pas à une clé FishGuard (copiez-la depuis la page Réglages du site).");
    return;
  }
  chrome.storage.local.set({ fishguard_api_key: key }, () => {
    showStoredKey(key);
    flash(status, true, "✓ Clé enregistrée");
  });
});

document.getElementById("saveServerBtn").addEventListener("click", () => {
  let url;
  try { url = new URL(serverInput.value.trim()); } catch (e) { url = null; }
  if (!url || url.protocol !== "https:") {
    flash(serverStatus, false, "L'adresse doit commencer par https://");
    return;
  }
  chrome.storage.local.set({ fishguard_server: url.origin }, () => flash(serverStatus, true, `✓ Serveur : ${url.origin}`));
});

autoFetchBtn.addEventListener("click", () => {
  autoFetchBtn.disabled = true;
  autoFetchBtn.textContent = "Recherche en cours...";
  autoStatus.classList.remove("ok", "err");
  autoStatus.textContent = "";

  chrome.runtime.sendMessage({ type: "FETCH_MY_KEY" }, (response) => {
    autoFetchBtn.disabled = false;
    autoFetchBtn.textContent = "⚡ Récupérer ma clé automatiquement";
    if (!response) return flash(autoStatus, false, "Aucune réponse de l'extension. Réessayez.");
    if (response.ok) {
      chrome.storage.local.get(["fishguard_api_key"], (d) => showStoredKey(d.fishguard_api_key));
      return flash(autoStatus, true, response.userName
        ? `✓ Connecté en tant que ${response.userName}, clé enregistrée.`
        : "✓ Clé récupérée et enregistrée.");
    }
    if (response.reason === "not_logged_in") {
      flash(autoStatus, false, "Vous n'êtes pas connecté sur fishguard.me dans ce navigateur. Connectez-vous d'abord sur le site, puis réessayez.");
    } else if (response.reason === "too_many_keys") {
      flash(autoStatus, false, "Votre compte a déjà trop de clés actives. Révoquez celles que vous n'utilisez plus dans Réglages > Connexions sur le site, puis réessayez.");
    } else if (response.reason === "rate_limited") {
      flash(autoStatus, false, "Trop de tentatives. Réessayez dans une heure.");
    } else if (response.reason === "network_error") {
      flash(autoStatus, false, "Impossible de contacter le serveur FishGuard. Vérifiez votre connexion internet.");
    } else {
      flash(autoStatus, false, "Une erreur est survenue. Utilisez le champ manuel ci-dessous en attendant.");
    }
  });
});
