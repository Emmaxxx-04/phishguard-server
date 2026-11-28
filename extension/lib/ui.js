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

  function makeBanner(result, sourceNote) {
    const label = safeLabel(result.label);
    const banner = el("div", `phishguard-banner phishguard-${label}`);
    const header = el("div", "phishguard-header");
    header.appendChild(el("span", "phishguard-badge", `${LABELS[label]} · ${pct(result.score)}`));
    header.appendChild(el("span", "phishguard-brand", sourceNote || "FishGuard"));
    banner.appendChild(header);
    const reasons = (result.reasons || []).slice(0, 5);
    if (reasons.length) {
      const ul = el("ul", "phishguard-reasons");
      reasons.forEach((r) => ul.appendChild(el("li", null, r)));
      banner.appendChild(ul);
    }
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

  root.FishGuardUI = { send, makeBanner, showLinkWarning, makeChip, el };
})(self);
