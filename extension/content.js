// FishGuard - analyse des emails ouverts dans Gmail (v1.1)
//
// A l'ouverture d'un email, son sujet et son corps sont envoyes au serveur
// FishGuard (via le service worker) pour une analyse complete (regles,
// forensique des liens, modele ML), puis un bandeau de risque est affiche
// au-dessus du message. Si l'email est dangereux, ses liens sont proteges.

(function () {
  "use strict";
  const { send, makeBanner, showLinkWarning, linkOrigins } = self.FishGuardUI;
  const { readSenderAuth } = self.FishGuardGmailAuth;
  const PROCESSED_ATTR = "data-phishguard-processed";

  function extractOpenEmail() {
    const subjectEl = document.querySelector("h2.hP");
    const bodyEls = document.querySelectorAll("div.a3s");
    const senderEl = document.querySelector("span.gD");
    if (!subjectEl || bodyEls.length === 0) return null;
    const subject = subjectEl.innerText.trim();
    const body = Array.from(bodyEls).map((el) => el.innerText).join("\n").trim();
    const sender = senderEl ? (senderEl.getAttribute("email") || senderEl.innerText) : "inconnu";
    return { subject, body, sender, anchorEl: subjectEl };
  }

  function guardLinks(container, result) {
    container.querySelectorAll("a[href]").forEach((link) => {
      if (link.hasAttribute("data-phishguard-guarded")) return;
      link.setAttribute("data-phishguard-guarded", "1");
      link.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        showLinkWarning(link.href, result, () => window.open(link.href, "_blank", "noopener"));
      }, true);
    });
  }

  async function analyzeAndInject() {
    const data = extractOpenEmail();
    if (!data || data.anchorEl.hasAttribute(PROCESSED_ATTR)) return;
    const fullText = `${data.subject}\n${data.body}`.slice(0, 20000);
    if (!fullText.trim()) return;
    data.anchorEl.setAttribute(PROCESSED_ATTR, "1");

    // Verdict d'authentification de Gmail (DMARC), lu sur l'appareil.
    const msgEl = document.querySelector("div.adn.ads");
    const idEl = msgEl && (msgEl.closest("[data-message-id], [data-legacy-message-id]")
      || msgEl.querySelector("[data-message-id], [data-legacy-message-id]") || msgEl);
    const senderAuth = await readSenderAuth(document, location, idEl);

    const links = linkOrigins(document.querySelectorAll("div.a3s"));
    const res = await send({ type: "ANALYZE_EMAIL", text: fullText, sender: data.sender, senderAuth, links });
    if (!res.ok) {
      if (res.reason === "no_api_key" || res.reason === "bad_api_key") {
        console.info("[FishGuard] Connectez l'extension à votre compte (icône FishGuard > Réglages) pour analyser vos emails.");
      }
      // Serveur lent ou injoignable : on reessaiera au prochain changement de
      // la page. Cle absente ou invalide : inutile d'insister.
      if (res.reason === "timeout" || res.reason === "network_error") data.anchorEl.removeAttribute(PROCESSED_ATTR);
      return;
    }

    document.querySelectorAll(".phishguard-banner").forEach((b) => b.remove());
    const container = document.querySelector("div.adn.ads") || data.anchorEl.closest(".adn");
    if (!container || !container.parentElement) return;
    container.parentElement.insertBefore(makeBanner(res.result, null, container), container);
    if (res.result.label !== "LEGITIME") guardLinks(container, res.result);
  }

  // Gmail est une application monopage : on observe le DOM pour detecter
  // l'ouverture d'un nouvel email sans rechargement.
  let timer = null;
  new MutationObserver(() => {
    clearTimeout(timer);
    timer = setTimeout(analyzeAndInject, 600);
  }).observe(document.body, { childList: true, subtree: true });
  setTimeout(analyzeAndInject, 1500);
})();
