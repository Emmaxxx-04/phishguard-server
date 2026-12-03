// FishGuard - outils communs aux scripts de contenu : messages vers le
// service worker et elements d'interface (bandeau, avertissement de lien).
// Tout le contenu dynamique est insere via textContent (jamais innerHTML),
// pour qu'un texte malveillant ne puisse pas injecter de code dans la page.

(function (root) {
  "use strict";

  function send(message) {
    return new Promise((resolve) => {
      try {
        chrome.runtime.sendMessage(message, (response) => {
          if (chrome.runtime.lastError) resolve({ ok: false, reason: "extension_error" });
          else resolve(response || { ok: false, reason: "no_response" });
        });
      } catch (e) {
        // Extension rechargee pendant que la page etait ouverte
        resolve({ ok: false, reason: "extension_error" });
      }
    });
  }

  function el(tag, className, text) {
    const e = document.createElement(tag);
    if (className) e.className = className;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  const LABELS = { PHISHING: "PHISHING", SUSPECT: "SUSPECT", LEGITIME: "LÉGITIME" };

  function safeLabel(label) {
    return Object.prototype.hasOwnProperty.call(LABELS, label) ? label : "SUSPECT";
  }

  function pct(score) {
    return `${Math.round((Number(score) || 0) * 100)}%`;
  }

  // Bandeau discret au-dessus d'un email : une ligne (logo, verdict, une
  // phrase), le detail technique replie sous « Pourquoi ? ». Un email sans
  // risque n'a droit qu'a une petite pastille verte. Les couleurs suivent
  // celles de Gmail et s'adaptent a son theme clair ou sombre (refEl : un
  // element de la page dont on lit la couleur de fond).
  const VERDICTS = {
    PHISHING: {
      title: "Dangereux",
      text: "Ce message ressemble à une tentative d'arnaque. N'ouvrez pas ses liens et ne communiquez aucune information.",
    },
    SUSPECT: {
      title: "Prudence",
      text: "Certains éléments de ce message sont inhabituels. Vérifiez l'expéditeur avant de cliquer ou de répondre.",
    },
  };

  // Les raisons viennent du serveur ; on reformule les plus techniques.
  function readableReason(r) {
    const s = String(r || "");
    const ml = s.match(/^Mod[eè]le ML\s*[—-]\s*mots les plus suspects\s*:\s*(.+?)\s*\(score[^)]*\)\s*$/i);
    if (ml) {
      const words = ml[1].split(/\s*,\s*/).filter(Boolean).map((w) => `« ${w} »`).join(", ");
      return `Vocabulaire proche de messages d'arnaque connus (${words})`;
    }
    if (/^Score du mod[eè]le ML/i.test(s)) return "Vocabulaire proche de messages d'arnaque connus";
    if (/^Aucun indicateur/i.test(s)) return null;
    return s;
  }

  function logo() {
    const img = el("img", "phishguard-logo");
    img.alt = "";
    try { img.src = chrome.runtime.getURL("logo-bandeau.png"); } catch (e) { /* extension rechargee */ }
    return img;
  }

  function isDarkBackground(node) {
    for (let n = node; n && n.nodeType === 1; n = n.parentElement) {
      const m = getComputedStyle(n).backgroundColor.match(/rgba?\(([^)]+)\)/);
      if (!m) continue;
      const [r, g, b, a = 1] = m[1].split(/[ ,/]+/).filter(Boolean).map(Number);
      if (a < 0.5) continue;
      return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255 < 0.45;
    }
    return false;
  }

  function makeBanner(result, sourceNote, refEl) {
    const label = safeLabel(result.label);
    const dark = refEl ? isDarkBackground(refEl) : false;
    const brand = sourceNote || "FishGuard";

    if (label === "LEGITIME") {
      const pill = el("div", "phishguard-banner phishguard-ok" + (dark ? " phishguard-dark" : ""));
      pill.setAttribute("role", "status");
      pill.title = `${brand} : aucun signe d'arnaque détecté dans ce message`;
      pill.appendChild(logo());
      pill.appendChild(el("span", null, "Aucun risque détecté"));
      return pill;
    }

    const v = VERDICTS[label];
    const banner = el("div", `phishguard-banner phishguard-${label}` + (dark ? " phishguard-dark" : ""));
    banner.setAttribute("role", label === "PHISHING" ? "alert" : "status");

    const row = el("div", "phishguard-row");
    row.appendChild(logo());
    row.appendChild(el("span", "phishguard-badge", v.title));
    row.appendChild(el("span", "phishguard-text", v.text));
    const toggle = el("button", "phishguard-toggle", "Pourquoi ?");
    toggle.type = "button";
    toggle.setAttribute("aria-expanded", "false");
    row.appendChild(toggle);
    banner.appendChild(row);

    const details = el("div", "phishguard-details");
    details.hidden = true;
    const reasons = (result.reasons || []).map(readableReason).filter(Boolean).slice(0, 5);
    if (reasons.length) {
      const ul = el("ul", "phishguard-reasons");
      reasons.forEach((r) => ul.appendChild(el("li", null, r)));
      details.appendChild(ul);
    }
    details.appendChild(el("div", "phishguard-meta", `Risque estimé : ${pct(result.score)} · Analyse ${brand}`));
    banner.appendChild(details);

    toggle.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      const open = details.hidden;
      details.hidden = !open;
      toggle.setAttribute("aria-expanded", String(open));
      toggle.textContent = open ? "Masquer" : "Pourquoi ?";
    });
    return banner;
  }

  // Avertissement modal avant d'ouvrir un lien. onContinue est appele si
  // l'utilisateur decide de passer outre.
  function showLinkWarning(url, result, onContinue) {
    const label = safeLabel(result.label);
    const overlay = el("div", "phishguard-overlay");
    const modal = el("div", "phishguard-modal");
    modal.setAttribute("role", "alertdialog");
    modal.setAttribute("aria-modal", "true");
    modal.appendChild(el("div", "phishguard-modal-title", "⚠ Lien potentiellement dangereux"));
    modal.appendChild(el("div", "phishguard-modal-url", url));

    const text = el("div", "phishguard-modal-text");
    text.appendChild(document.createTextNode("FishGuard a classé ce lien "));
    text.appendChild(el("strong", null, LABELS[label]));
    text.appendChild(document.createTextNode(` (${pct(result.score)} de risque). Ouvrir ce lien pourrait exposer vos identifiants ou votre compte Mobile Money.`));
    const reasons = (result.reasons || []).slice(0, 4);
    if (reasons.length) {
      const ul = el("ul", "phishguard-reasons");
      reasons.forEach((r) => ul.appendChild(el("li", null, r)));
      text.appendChild(ul);
    }
    modal.appendChild(text);

    const actions = el("div", "phishguard-modal-actions");
    const cancel = el("button", "phishguard-btn phishguard-btn-cancel", "Ne pas ouvrir");
    const cont = el("button", "phishguard-btn phishguard-btn-danger", "Continuer quand même");
    actions.appendChild(cancel);
    actions.appendChild(cont);
    modal.appendChild(actions);
    overlay.appendChild(modal);

    const close = () => overlay.remove();
    cancel.addEventListener("click", close);
    cont.addEventListener("click", () => { close(); onContinue(); });
    overlay.addEventListener("click", (e) => { if (e.target === overlay) close(); });
    document.addEventListener("keydown", function onKey(e) {
      if (e.key === "Escape") { close(); document.removeEventListener("keydown", onKey); }
    });
    (document.body || document.documentElement).appendChild(overlay);
    cancel.focus();
  }

  // Petite pastille inseree a cote d'un message de messagerie suspect.
  function makeChip(result) {
    const label = safeLabel(result.label);
    const chip = el("span", `phishguard-chip phishguard-chip-${label}`, `🎣 FishGuard : ${LABELS[label]}`);
    chip.title = (result.reasons || []).join("\n") || "Message suspect";
    return chip;
  }

  // Origines (https://domaine/) des liens d'un email, sans chemin ni
  // parametres : un lien de reinitialisation contient souvent un jeton.
  function linkOrigins(nodes) {
    const out = new Set();
    for (const n of nodes) {
      for (const a of n.querySelectorAll("a[href]")) {
        try {
          const u = new URL(a.href);
          if ((u.protocol === "https:" || u.protocol === "http:") && u.hostname !== location.hostname) out.add(`${u.protocol}//${u.hostname}/`);
        } catch (e) { /* lien invalide */ }
        if (out.size >= 30) return Array.from(out);
      }
    }
    return Array.from(out);
  }

  root.FishGuardUI = { send, makeBanner, showLinkWarning, makeChip, el, linkOrigins };
})(self);
