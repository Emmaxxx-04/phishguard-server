// FishGuard - cle interne du compte Gmail (« ik »).
//
// Execute dans la page elle-meme (world MAIN) : c'est le seul endroit ou la
// variable GLOBALS de Gmail est lisible. On n'en recopie que la cle « ik »
// (un court identifiant hexadecimal) dans un attribut du document, pour que
// gmail-auth.js puisse ouvrir « Afficher l'original ». Rien d'autre n'est lu.
(function () {
  "use strict";
  function publish() {
    try {
      const g = window.GLOBALS;
      const ik = Array.isArray(g) ? g[9] : null;
      if (typeof ik === "string" && /^[0-9a-f]{6,16}$/.test(ik)) {
        document.documentElement.setAttribute("data-fishguard-ik", ik);
        return true;
      }
    } catch (e) { /* Gmail a change : gmail-auth.js garde ses autres pistes */ }
    return false;
  }
  if (!publish()) {
    let tries = 0;
    const t = setInterval(() => { if (publish() || ++tries > 20) clearInterval(t); }, 500);
  }
})();
