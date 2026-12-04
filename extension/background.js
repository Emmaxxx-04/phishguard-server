// FishGuard - service worker (v1.1)
//
// Point de passage UNIQUE vers le serveur FishGuard : les scripts de contenu
// (Gmail, garde de liens, surveillance de page, messageries) ne contactent
// jamais le serveur eux-memes. Avantages :
//  - la cle API ne transite jamais dans le contexte des pages web ;
//  - un delai maximal par requete : un serveur lent (reveil de Render) ne
//    bloque jamais la navigation ;
//  - un cache des verdicts : un meme lien ou site n'est verifie qu'une fois ;
//  - l'adresse du serveur est reglable (offre entreprise / auto-hebergement).

const DEFAULT_SERVER = "https://fishguard.me";
const REQUEST_TIMEOUT_MS = 4000;
const VERDICT_CACHE_TTL_MS = 30 * 60 * 1000;
const NOTIFY_THRESHOLD = 0.5;
const DISCONNECT_THRESHOLD = 0.85;

// ---------------------------------------------------------------------------
// Reglages
// ---------------------------------------------------------------------------
async function getSettings() {
  const d = await chrome.storage.local.get(["fishguard_api_key", "fishguard_server", "fishguard_paused"]);
  return {
    apiKey: d.fishguard_api_key || "",
    server: (d.fishguard_server || DEFAULT_SERVER).replace(/\/+$/, ""),
    paused: !!d.fishguard_paused,
  };
}

async function apiPost(path, body) {
  const { apiKey, server, paused } = await getSettings();
  if (paused) return { ok: false, reason: "paused" };
  if (!apiKey) return { ok: false, reason: "no_api_key" };
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), REQUEST_TIMEOUT_MS);
  try {
    const res = await fetch(server + path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
      body: JSON.stringify(body),
      signal: ctrl.signal,
    });
    if (!res.ok) return { ok: false, reason: res.status === 401 ? "bad_api_key" : "server_error", status: res.status };
    return { ok: true, result: await res.json() };
  } catch (e) {
    return { ok: false, reason: e.name === "AbortError" ? "timeout" : "network_error" };
  } finally {
    clearTimeout(timer);
  }
}

// ---------------------------------------------------------------------------
// Cache des verdicts (memoire de session du navigateur)
// ---------------------------------------------------------------------------
async function cacheGet(key) {
  const d = await chrome.storage.session.get(["fg_cache"]);
  const entry = (d.fg_cache || {})[key];
  if (!entry || Date.now() - entry.t > VERDICT_CACHE_TTL_MS) return null;
  return entry.v;
}

async function cacheSet(key, value) {
  const d = await chrome.storage.session.get(["fg_cache"]);
  const cache = d.fg_cache || {};
  cache[key] = { t: Date.now(), v: value };
  const keys = Object.keys(cache);
  if (keys.length > 500) {
    keys.sort((a, b) => cache[a].t - cache[b].t).slice(0, keys.length - 500).forEach((k) => delete cache[k]);
  }
  await chrome.storage.session.set({ fg_cache: cache });
}

function slimResult(r) {
  return {
    label: r.label,
    score: r.score,
    reasons: (r.reasons || []).slice(0, 6),
  };
}

// ---------------------------------------------------------------------------
// Etat cumulatif par site (surveillance de page) - conserve ici et non dans
// les scripts de contenu, qui n'ont pas acces a chrome.storage.session.
// ---------------------------------------------------------------------------
async function getSiteState(hostname) {
  const d = await chrome.storage.session.get(["fg_sites"]);
  return (d.fg_sites || {})[hostname] || { score: 0, notified: false, disconnected: false, lastKey: "" };
}

async function setSiteState(hostname, state) {
  const d = await chrome.storage.session.get(["fg_sites"]);
  const all = d.fg_sites || {};
  all[hostname] = state;
  await chrome.storage.session.set({ fg_sites: all });
}

// ---------------------------------------------------------------------------
// Badge et compteur
// ---------------------------------------------------------------------------
async function recordThreat() {
  const d = await chrome.storage.local.get(["threatCount"]);
  const count = (d.threatCount || 0) + 1;
  await chrome.storage.local.set({ threatCount: count });
  chrome.action.setBadgeText({ text: String(count) });
  chrome.action.setBadgeBackgroundColor({ color: "#FF5470" });
  chrome.action.setTitle({ title: `FishGuard — ${count} menace(s) détectée(s)` });
}

async function refreshPausedBadge() {
  const { paused } = await getSettings();
  if (paused) {
    chrome.action.setBadgeText({ text: "OFF" });
    chrome.action.setBadgeBackgroundColor({ color: "#7C8AA8" });
  } else {
    const d = await chrome.storage.local.get(["threatCount"]);
    chrome.action.setBadgeText({ text: d.threatCount ? String(d.threatCount) : "" });
    chrome.action.setBadgeBackgroundColor({ color: "#FF5470" });
  }
}

// ---------------------------------------------------------------------------
// Actions
// ---------------------------------------------------------------------------
async function analyzeLink(url, sourceHost) {
  const cached = await cacheGet("link:" + url);
  if (cached) return { ok: true, result: cached, cached: true };
  const r = await apiPost("/api/analyze", { text: url, channel: "web-link", sender: sourceHost || "inconnu" });
  if (!r.ok) return r;
  const slim = slimResult(r.result);
  await cacheSet("link:" + url, slim);
  if (slim.label !== "LEGITIME") recordThreat();
  return { ok: true, result: slim };
}

function cleanSenderAuth(a) {
  if (!a || typeof a !== "object") return undefined;
  const dmarc = String(a.dmarc || "").toLowerCase();
  const domain = String(a.domain || "").toLowerCase();
  if (!/^[a-z]{2,12}$/.test(dmarc) || !/^[a-z0-9.-]{0,253}$/.test(domain)) return undefined;
  return { dmarc, domain };
}

function cleanLinks(links) {
  if (!Array.isArray(links)) return undefined;
  return links.filter((l) => typeof l === "string" && /^https?:\/\/[a-z0-9.-]{1,253}\/$/i.test(l)).slice(0, 30);
}

async function analyzeEmail(text, sender, senderAuth, links) {
  const r = await apiPost("/api/analyze", {
    text, channel: "email-extension", sender: sender || "inconnu", sender_auth: cleanSenderAuth(senderAuth),
    links: cleanLinks(links),
  });
  if (!r.ok) return r;
  const slim = slimResult(r.result);
  if (slim.label !== "LEGITIME") recordThreat();
  return { ok: true, result: slim };
}

async function analyzePage(page, tab) {
  const hostname = page.hostname;
  const state = await getSiteState(hostname);
  if (state.disconnected) return { ok: true, result: { score: state.score } };

  // On ne re-interroge le serveur que si les signaux de la page ont change.
  const key = page.url + "|" + page.signals.slice().sort().join(",");
  if (key === state.lastKey) return { ok: true, result: { score: state.score }, cached: true };

  const r = await apiPost("/api/analyze-page", { url: page.url, signals: page.signals });
  if (!r.ok) return r;

  const result = r.result;
  // Le score ne redescend jamais au cours d'une meme session sur ce site :
  // une attaque qui se revele progressivement ne doit pas rassurer.
  const newScore = Math.max(state.score, result.score || 0);
  const updated = { ...state, score: newScore, lastKey: key };

  if (newScore >= NOTIFY_THRESHOLD && !state.notified) {
    updated.notified = true;
    recordThreat();
    chrome.notifications.create(`fishguard-notify-${Date.now()}`, {
      type: "basic",
      iconUrl: "icon128.png",
      title: "⚠ FishGuard — site potentiellement dangereux",
      message: `${hostname} présente des signes de phishing (${Math.round(newScore * 100)}% de risque). Ne saisissez aucun code ni mot de passe.`,
      priority: 2,
    });
  }

  if (newScore >= DISCONNECT_THRESHOLD && !state.disconnected) {
    updated.disconnected = true;
    await forceDisconnect(hostname, newScore, result.reasons || [], tab);
  }

  await setSiteState(hostname, updated);
  return { ok: true, result: { score: newScore, label: result.label } };
}

async function forceDisconnect(hostname, score, reasons, tab) {
  const cookies = await chrome.cookies.getAll({ domain: hostname });
  await Promise.all(cookies.map((c) => {
    const url = `${c.secure ? "https://" : "http://"}${c.domain.replace(/^\./, "")}${c.path}`;
    return chrome.cookies.remove({ url, name: c.name, storeId: c.storeId });
  }));

  if (tab && tab.id !== undefined) {
    const warningUrl = chrome.runtime.getURL("blocked.html") +
      `?site=${encodeURIComponent(hostname)}` +
      `&score=${encodeURIComponent(Math.round(score * 100))}` +
      `&reasons=${encodeURIComponent(reasons.slice(0, 6).join("|||"))}`;
    chrome.tabs.update(tab.id, { url: warningUrl });
  }

  chrome.notifications.create(`fishguard-disconnect-${Date.now()}`, {
    type: "basic",
    iconUrl: "icon128.png",
    title: "🎣 FishGuard vous a protégé",
    message: `${hostname} a été identifié comme site de phishing (${Math.round(score * 100)}%). La page a été fermée et ses cookies effacés.`,
    priority: 2,
  });
}

// Connexion au compte : le serveur cree une cle dediee a ce navigateur et ne
// la renvoie qu'une fois (il n'en garde que l'empreinte). L'ancienne cle de
// ce navigateur, s'il y en a une, est envoyee pour etre revoquee : une
// reconnexion ne laisse pas de cle orpheline active sur le compte.
function browserLabel() {
  const ua = navigator.userAgent || "";
  if (/Edg\//.test(ua)) return "Extension Edge";
  if (/OPR\//.test(ua)) return "Extension Opera";
  if (/Brave/.test(ua)) return "Extension Brave";
  if (/Firefox\//.test(ua)) return "Extension Firefox";
  return "Extension Chrome";
}

async function fetchMyKey() {
  const { server, apiKey } = await getSettings();
  try {
    const res = await fetch(server + "/api/extension/connect", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: browserLabel(), replaces: apiKey || undefined }),
    });
    if (res.status === 401) return { ok: false, reason: "not_logged_in" };
    if (res.status === 409) return { ok: false, reason: "too_many_keys" };
    if (res.status === 429) return { ok: false, reason: "rate_limited" };
    if (!res.ok) return { ok: false, reason: "server_error", status: res.status };
    const data = await res.json();
    await chrome.storage.local.set({ fishguard_api_key: data.api_key });
    return { ok: true, userName: data.user_name };
  } catch (e) {
    return { ok: false, reason: "network_error" };
  }
}

async function getStatus(tab) {
  const s = await getSettings();
  const d = await chrome.storage.local.get(["threatCount"]);
  let site = null;
  if (tab && tab.url) {
    try {
      const host = new URL(tab.url).hostname;
      const st = await getSiteState(host);
      site = { hostname: host, score: st.score, disconnected: st.disconnected };
    } catch (e) { /* page interne du navigateur */ }
  }
  return { connected: !!s.apiKey, paused: s.paused, server: s.server, threatCount: d.threatCount || 0, site };
}

// ---------------------------------------------------------------------------
// Routage des messages
// ---------------------------------------------------------------------------
const HANDLERS = {
  ANALYZE_LINK: (m, sender) => analyzeLink(m.url, sender.tab ? safeHost(sender.tab.url) : null),
  ANALYZE_EMAIL: (m) => analyzeEmail(m.text, m.sender, m.senderAuth, m.links),
  ANALYZE_PAGE: (m, sender) => analyzePage(m.page, sender.tab),
  FETCH_MY_KEY: () => fetchMyKey(),
  GET_STATUS: (m) => getStatus(m.tab),
  SET_PAUSED: async (m) => {
    await chrome.storage.local.set({ fishguard_paused: !!m.paused });
    await refreshPausedBadge();
    return { ok: true };
  },
  RESET_COUNT: async () => {
    await chrome.storage.local.set({ threatCount: 0 });
    await refreshPausedBadge();
    return { ok: true };
  },
  THREAT_DETECTED: async () => { await recordThreat(); return { ok: true }; },
};

function safeHost(url) {
  try { return new URL(url).hostname; } catch (e) { return null; }
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  // N'accepte que les messages de cette extension (scripts de contenu,
  // popup, options) - jamais d'une page web ou d'une autre extension.
  if (sender.id !== chrome.runtime.id) return false;
  const handler = message && HANDLERS[message.type];
  if (!handler) return false;
  Promise.resolve(handler(message, sender))
    .then(sendResponse)
    .catch((e) => sendResponse({ ok: false, reason: "internal_error", message: String(e) }));
  return true; // reponse asynchrone
});

chrome.runtime.onStartup.addListener(async () => {
  await chrome.storage.local.set({ threatCount: 0 });
  refreshPausedBadge();
});

chrome.runtime.onInstalled.addListener((details) => {
  refreshPausedBadge();
  if (details.reason === "install") chrome.runtime.openOptionsPage();
});
