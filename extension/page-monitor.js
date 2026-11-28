// FishGuard - surveillance de page respectueuse de la vie privee (v1.1)
//
// v1.0 envoyait le texte visible de CHAQUE page visitee au serveur. Desormais :
//  1. la page est analysee ICI, dans le navigateur : champs sensibles (mot de
//     passe, code OTP/PIN, carte bancaire, telephone) et formulations typiques
//     du phishing (urgence, demande de code, promesse de gain...) ;
//  2. le serveur n'est contacte QUE si la page presente au moins un de ces
//     signaux - une page ordinaire n'est jamais signalee a personne ;
//  3. il ne recoit alors que l'adresse de la page sans ses parametres, et la
//     liste des signaux (des codes, jamais le texte).
//
// Le serveur combine ces signaux avec l'analyse du domaine (typosquatting,
// TLD a risque, reputation communautaire...) et renvoie un score.

(function () {
  "use strict";
  if (window.top !== window) return; // pas dans les iframes (publicites, widgets)

  const { send } = self.FishGuardUI;
  const { textSignals, formSignals, sanitizeUrl } = self.FishGuardRules;

  const MAX_TEXT_LENGTH = 6000;
  const MIN_RESCAN_MS = 3000;

  // Sites que l'on ne surveille pas : leurs propres pages de connexion sont
  // legitimes par definition, et l'extension a deja un module dedie pour les
  // messageries et webmails.
  const SKIP_HOSTS = [
    "fishguard.me", "google.com", "youtube.com", "microsoft.com", "live.com",
    "office.com", "apple.com", "github.com", "facebook.com", "messenger.com",
    "whatsapp.com", "telegram.org", "linkedin.com", "x.com", "twitter.com",
    "instagram.com", "tmoney.tg", "moov-africa.tg", "togocom.tg", "wikipedia.org",
  ];

  const host = location.hostname.replace(/^www\./, "");
  if (!host || SKIP_HOSTS.some((d) => host === d || host.endsWith("." + d))) return;

  let lastScan = 0;
  let pending = null;
  let stopped = false;

  function collectSignals() {
    const signals = new Set(formSignals(document));
    const text = ((document.title || "") + "\n" + (document.body ? document.body.innerText : "")).slice(0, MAX_TEXT_LENGTH);
    textSignals(text).forEach((s) => {
      if (s !== "mobile_money") signals.add(s); // simple mention, pas un signal en soi
    });
    // Une mention Mobile Money ne compte que combinee a un champ sensible
    if (textSignals(text).includes("mobile_money") && (signals.has("otp_field") || signals.has("password_field"))) {
      signals.add("mobile_money");
    }
    return Array.from(signals);
  }

  async function scan() {
    if (stopped) return;
    lastScan = Date.now();
    const signals = collectSignals();
    if (signals.length === 0) return; // page ordinaire : rien n'est envoye

    const url = sanitizeUrl(location.href);
    if (!url) return;
    const res = await send({ type: "ANALYZE_PAGE", page: { url, hostname: location.hostname, signals } });
    if (res.ok && res.result && res.result.score >= 0.85) stopped = true;
  }

  function schedule() {
    clearTimeout(pending);
    const wait = Math.max(1200, MIN_RESCAN_MS - (Date.now() - lastScan));
    pending = setTimeout(scan, wait);
  }

  // Premier passage une fois la page stabilisee, puis a chaque changement
  // important du DOM (formulaire injecte plus tard, etape suivante d'un
  // faux parcours de connexion...).
  setTimeout(scan, 1500);
  const observer = new MutationObserver(schedule);
  observer.observe(document.body || document.documentElement, { childList: true, subtree: true });
  // Les applications monopages changent d'URL sans recharger
  window.addEventListener("popstate", schedule);
})();
