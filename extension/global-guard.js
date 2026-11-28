// FishGuard - garde de liens universelle (v1.1)
//
// Intercepte chaque clic sur un lien externe, fait verifier l'adresse par le
// serveur FishGuard (via le service worker) et bloque l'ouverture si le lien
// est juge PHISHING ou SUSPECT.
//
// Confidentialite : seule l'adresse du lien clique est envoyee, sans ses
// parametres (?...) ni son ancre (#...). Les liens internes au site et les
// grandes plateformes connues ne sont pas verifies du tout.

(function () {
  "use strict";
  const { send, showLinkWarning } = self.FishGuardUI;
  const { sanitizeUrl } = self.FishGuardRules;

  // Destinations jamais verifiees (evite d'envoyer inutilement la navigation
  // courante vers le serveur). Doit rester court et ne contenir que des
  // domaines dont on controle qu'ils ne peuvent pas heberger du phishing
  // arbitraire sous leur propre nom.
  const TRUSTED_DESTINATIONS = [
    "google.com", "youtube.com", "wikipedia.org", "microsoft.com", "apple.com",
    "github.com", "linkedin.com", "facebook.com", "instagram.com", "x.com",
    "twitter.com", "whatsapp.com", "tmoney.tg", "moov-africa.tg", "togocom.tg",
    "fishguard.me",
  ];

  function isTrusted(host) {
    host = host.replace(/^www\./, "");
    return TRUSTED_DESTINATIONS.some((d) => host === d || host.endsWith("." + d));
  }

  // Liens deja verifies LEGITIMES sur cette page (par adresse, pas par
  // element : si le site change l'adresse d'un lien, il est reverifie).
  const approved = new Set();

  function eligible(link) {
    if (!link || !link.href) return null;
    let u;
    try { u = new URL(link.href, location.href); } catch (e) { return null; }
    if (u.protocol !== "http:" && u.protocol !== "https:") return null;
    if (u.hostname === location.hostname) return null;
    if (isTrusted(u.hostname)) return null;
    return u.href;
  }

  function openLink(href, newTab) {
    window.open(href, newTab ? "_blank" : "_self", "noopener");
  }

  document.addEventListener("click", async (e) => {
    if (e.button !== 0 || e.defaultPrevented) return;
    const link = e.target.closest && e.target.closest("a[href]");
    const href = eligible(link);
    if (!href || approved.has(href)) return;

    const newTab = e.ctrlKey || e.metaKey || e.shiftKey || link.target === "_blank";
    e.preventDefault();
    e.stopPropagation();

    const res = await send({ type: "ANALYZE_LINK", url: sanitizeUrl(href) });

    // Serveur injoignable, pas de cle API, pause... : on ne bloque jamais la
    // navigation sur une erreur, on laisse passer.
    if (!res.ok || res.result.label === "LEGITIME") {
      approved.add(href);
      openLink(href, newTab);
      return;
    }

    // Lien dangereux : on avertit a CHAQUE clic, meme si l'utilisateur a deja
    // passe outre une premiere fois.
    showLinkWarning(href, res.result, () => openLink(href, newTab));
  }, true); // phase de capture : avant les gestionnaires du site
})();
