// FishGuard - fenetre de l'icone : etat de la protection et du site actuel.

function send(message) {
  return new Promise((resolve) => chrome.runtime.sendMessage(message, (r) => resolve(r || {})));
}

async function render() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const s = await send({ type: "GET_STATUS", tab: tab ? { url: tab.url } : null });

  const state = document.getElementById("state");
  if (s.paused) { state.textContent = "Protection en pause"; state.className = "state off"; }
  else if (!s.connected) { state.textContent = "Non connecté à un compte"; state.className = "state off"; }
  else { state.textContent = "Protection active"; state.className = "state on"; }

  document.getElementById("connectBtn").hidden = !!s.connected;
  document.getElementById("pauseBtn").textContent = s.paused ? "Réactiver la protection" : "Mettre en pause";
  document.getElementById("threats").textContent = String(s.threatCount || 0);

  if (s.site) {
    document.getElementById("siteCard").hidden = false;
    document.getElementById("siteHost").textContent = s.site.hostname;
    const risk = document.getElementById("siteRisk");
    const pct = Math.round((s.site.score || 0) * 100);
    if (s.site.disconnected) { risk.textContent = `Bloqué (${pct}% de risque)`; risk.className = "risk-high"; }
    else if (pct >= 50) { risk.textContent = `Risque élevé : ${pct}%`; risk.className = "risk-high"; }
    else if (pct >= 30) { risk.textContent = `Suspect : ${pct}%`; risk.className = "risk-mid"; }
    else { risk.textContent = "Aucun signal de phishing détecté"; risk.className = "risk-low"; }
  }

  document.getElementById("pauseBtn").onclick = async () => {
    await send({ type: "SET_PAUSED", paused: !s.paused });
    render();
  };
}

document.getElementById("connectBtn").addEventListener("click", () => chrome.runtime.openOptionsPage());
document.getElementById("optionsBtn").addEventListener("click", () => chrome.runtime.openOptionsPage());
render();
