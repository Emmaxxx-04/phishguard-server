// FishGuard - protection des messageries web et d'Outlook (v1.1)
//
// WhatsApp Web, Telegram Web et Messenger : chaque message affiche est
// analyse LOCALEMENT (lib/rules.js). Le texte des conversations ne quitte
// jamais l'appareil. Si un message est juge suspect, une pastille FishGuard
// apparait a cote et ses liens sont verifies par le serveur (adresse seule,
// sans parametres) puis proteges par un avertissement.
//
// Outlook Web : comme pour Gmail, l'email ouvert est envoye au serveur pour
// une analyse complete (regles + forensique des liens + modele ML).
//
// Les selecteurs dependent du code de ces sites, qui change regulierement :
// ils sont regroupes ici pour etre faciles a mettre a jour.

(function () {
  "use strict";
  const { send, makeBanner, makeChip, showLinkWarning, linkOrigins } = self.FishGuardUI;
  const { scoreMessage, sanitizeUrl } = self.FishGuardRules;

  const SITES = [
    {
      name: "WhatsApp",
      match: (h) => h === "web.whatsapp.com",
      mode: "chat",
      messages: "[data-pre-plain-text]",
    },
    {
      name: "Telegram",
      match: (h) => h === "web.telegram.org",
      mode: "chat",
      messages: ".text-content, .message .translatable-message, .bubble .message",
    },
    {
      name: "Messenger",
      match: (h) => h === "www.messenger.com" || h === "www.facebook.com",
      mode: "chat",
      messages: '[role="row"] div[dir="auto"]',
      onlyPath: (p) => location.hostname !== "www.facebook.com" || p.startsWith("/messages"),
    },
    {
      name: "Outlook",
      match: (h) => /^outlook\.(live|office|office365)\.com$/.test(h),
      mode: "email",
      messages: 'div[aria-label="Corps du message"], div[aria-label="Message body"]',
    },
  ];

  const site = SITES.find((s) => s.match(location.hostname));
  if (!site) return;

  const MIN_TEXT_LENGTH = 20;
  const seen = new WeakMap(); // element -> texte deja analyse

  function guardLinks(node, result) {
    node.querySelectorAll("a[href]").forEach(async (link) => {
      if (link.hasAttribute("data-phishguard-guarded")) return;
      link.setAttribute("data-phishguard-guarded", "1");
      let linkResult = result;
      const clean = sanitizeUrl(link.href);
      if (clean) {
        const res = await send({ type: "ANALYZE_LINK", url: clean });
        if (res.ok) linkResult = res.result.label === "LEGITIME" ? result : res.result;
      }
      link.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        showLinkWarning(link.href, linkResult, () => window.open(link.href, "_blank", "noopener"));
      }, true);
    });
  }

  function handleChatMessage(node, text) {
    const result = scoreMessage(text);
    if (result.label === "LEGITIME") return;
    if (node.parentElement && !node.parentElement.querySelector(":scope > .phishguard-chip")) {
      node.insertAdjacentElement("afterend", makeChip(result));
    }
    guardLinks(node, result);
    send({ type: "THREAT_DETECTED" });
  }

  async function handleEmail(node, text) {
    const res = await send({ type: "ANALYZE_EMAIL", text: text.slice(0, 20000), sender: "outlook-web", links: linkOrigins([node]) });
    if (!res.ok) return;
    node.parentElement && node.parentElement.querySelectorAll(":scope > .phishguard-banner").forEach((b) => b.remove());
    node.insertAdjacentElement("beforebegin", makeBanner(res.result, "FishGuard · Outlook", node));
    if (res.result.label !== "LEGITIME") guardLinks(node, res.result);
  }

  function scan() {
    if (site.onlyPath && !site.onlyPath(location.pathname)) return;
    document.querySelectorAll(site.messages).forEach((node) => {
      const text = (node.innerText || "").trim();
      if (text.length < MIN_TEXT_LENGTH || seen.get(node) === text) return;
      seen.set(node, text);
      if (site.mode === "chat") handleChatMessage(node, text);
      else handleEmail(node, text);
    });
  }

  let timer = null;
  new MutationObserver(() => {
    clearTimeout(timer);
    timer = setTimeout(scan, 700);
  }).observe(document.body || document.documentElement, { childList: true, subtree: true, characterData: true });
  setTimeout(scan, 2000);
})();
