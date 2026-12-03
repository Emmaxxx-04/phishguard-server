// FishGuard - authentification de l'expediteur d'un email Gmail.
//
// Gmail verifie chaque email recu (SPF, DKIM, DMARC) et ecrit le resultat
// dans l'en-tete « Authentication-Results: mx.google.com; ... ». On lit cet
// en-tete dans la version brute du message (« Afficher l'original »), sur
// l'appareil : seul le verdict DMARC et le domaine verifie partent vers le
// serveur, jamais le message brut.
//
// Une vraie alerte Ecobank est verifiee pour ecobank.com ; un faux mail qui
// affiche noreply@ecobank.com sans en venir echoue au DMARC.

(function (root) {
  "use strict";

  // Deplie les en-tetes (lignes de continuation) et garde l'en-tete du
  // message, avant la premiere ligne vide.
  function headerBlock(raw) {
    const text = String(raw || "").replace(/\r\n/g, "\n");
    const end = text.search(/\n\s*\n/);
    return (end >= 0 ? text.slice(0, end) : text).replace(/\n[ \t]+/g, " ");
  }

  // Ne retient que le resultat pose par Gmail lui-meme (mx.google.com) : un
  // expediteur peut glisser son propre « Authentication-Results » plus bas.
  function parseAuthResults(raw) {
    const lines = headerBlock(raw).split("\n");
    for (const line of lines) {
      const m = line.match(/^Authentication-Results:\s*([^;\s]+)\s*;(.*)$/i);
      if (!m) continue;
      if (m[1].toLowerCase() !== "mx.google.com") continue;
      const body = m[2];
      const dmarc = (body.match(/\bdmarc=([a-z]+)/i) || [])[1];
      const domain = (body.match(/\bdmarc=[a-z]+[^;]*?\bheader\.from=([a-z0-9.-]+)/i) || [])[1];
      if (!dmarc) return null;
      return { dmarc: dmarc.toLowerCase(), domain: (domain || "").toLowerCase() };
    }
    return null;
  }

  // Cle interne du compte Gmail (« ik »), necessaire pour « Afficher l'original ».
  function findIk(doc) {
    // Pose par lib/gmail-ik.js, qui lit GLOBALS dans la page.
    const fromPage = doc.documentElement.getAttribute("data-fishguard-ik");
    if (fromPage && /^[0-9a-f]{6,16}$/.test(fromPage)) return fromPage;
    for (const s of doc.querySelectorAll("script:not([src])")) {
      const m = (s.textContent || "").match(/GLOBALS=\[(?:[^,\]]*,){9}"([0-9a-f]{6,16})"/);
      if (m) return m[1];
    }
    const m = doc.documentElement.innerHTML.match(/[?&]ik=([0-9a-f]{6,16})[&"']/);
    return m ? m[1] : null;
  }

  function originalUrl(doc, loc, messageEl) {
    const ik = findIk(doc);
    if (!ik || !messageEl) return null;
    const user = (loc.pathname.match(/\/mail\/u\/(\d+)/) || [])[1] || "0";
    const base = `${loc.origin}/mail/u/${user}/?ik=${ik}&view=om`;
    const permId = (messageEl.getAttribute("data-message-id") || "").replace(/^#/, "");
    if (/^msg-[af]:\d+$/.test(permId)) return `${base}&permmsgid=${permId}`;
    const legacy = messageEl.getAttribute("data-legacy-message-id");
    if (legacy && /^[0-9a-f]+$/i.test(legacy)) return `${base}&th=${legacy}`;
    return null;
  }

  // Meilleur effort : en cas d'echec (Gmail change, delai), on renvoie null
  // et le serveur juge sans cette information.
  async function readSenderAuth(doc, loc, messageEl) {
    const url = originalUrl(doc, loc, messageEl);
    if (!url) {
      console.info("[FishGuard] Vérification de l'expéditeur non lue (cle Gmail ou identifiant du message introuvable).");
      return null;
    }
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 3000);
      const res = await fetch(url, { credentials: "include", signal: ctrl.signal });
      clearTimeout(timer);
      if (!res.ok) return null;
      const html = await res.text();
      const pre = new DOMParser().parseFromString(html, "text/html").getElementById("raw_message_text");
      const auth = parseAuthResults(pre ? pre.textContent : html);
      console.info(auth
        ? `[FishGuard] Vérification de l'expéditeur par Gmail : DMARC ${auth.dmarc} (${auth.domain || "domaine inconnu"}).`
        : "[FishGuard] Vérification de l'expéditeur non lue (en-tête absent).");
      return auth;
    } catch (e) {
      console.info("[FishGuard] Vérification de l'expéditeur non lue (" + (e && e.name || "erreur") + ").");
      return null;
    }
  }

  const api = { parseAuthResults, readSenderAuth, originalUrl };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.FishGuardGmailAuth = api;
})(typeof self !== "undefined" ? self : this);
