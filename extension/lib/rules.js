// FishGuard - moteur de signaux LOCAL (s'execute dans le navigateur).
//
// Principe de confidentialite : le texte des pages et des messages ne quitte
// jamais l'appareil. Ce fichier le lit sur place et n'en retire que des
// SIGNAUX (des codes courts comme "urgency" ou "credential_request"). Seuls
// ces codes, et l'adresse de la page sans ses parametres, sont envoyes au
// serveur FishGuard.
//
// Charge comme content script (expose self.FishGuardRules) et importable
// depuis Node pour les tests (module.exports).

(function (root) {
  "use strict";

  // Les textes sont normalises (minuscules, sans accents) avant comparaison.
  const SIGNAL_PATTERNS = {
    urgency: [
      /\burgent\b/, /immediatement/, /dans (les )?24 ?h(eures)?/, /\bexpire\b/,
      /derniere (notification|chance|relance)/, /sans delai/, /sera (bloque|suspendu|ferme|desactive)e?/,
      /compte (bloque|suspendu|desactive)/, /action requise/,
    ],
    credential_request: [
      /code (pin|secret|otp|flooz|tmoney|de confirmation)/, /\bcvv\b/, /numero de (la )?carte/,
      /coordonnees bancaires/, /informations bancaires/,
      /(entrez|confirmez|saisissez|communiquez|renseignez|envoyez)[^.]{0,25}(mot de passe|identifiant|code)/,
    ],
    reward_scam: [
      /felicitations/, /vous avez (ete selectionne|gagne)/, /\bgagnant\b/, /tirage au sort/,
      /reclamer? (votre|ton) (gain|prix|cadeau)/, /pret sans garantie/, /bonus (de )?\d+/,
    ],
    mobile_money: [
      /\bflooz\b/, /\btmoney\b/, /t-money/, /mobile money/, /\bmomo\b/, /moov money/, /orange money/,
      /\bwave\b/, /transfert (d'argent|recu)/, /\bfcfa\b/,
    ],
    wrong_transfer: [
      /(envoye|transfere|depose)[^.]{0,40}par erreur/, /erreur de transfert/,
      /renvo(i|y)e[rz]?[- ](moi|les?|l'argent)/, /rembourse[rz]?[- ](moi|l'argent)/,
    ],
    business_scam: [
      /virement urgent/, /\bconfidentiel\b/, /facture impayee/, /frais de (douane|dossier|livraison)/,
      /nouveau (numero de )?compte bancaire/, /ne pas en parler/,
    ],
    job_scam: [
      /offre d'emploi/, /recrutement/, /travail a domicile/, /gagnez \d+/, /frais d'inscription/,
    ],
  };

  const KNOWN_SIGNALS = Object.keys(SIGNAL_PATTERNS).concat([
    "password_field", "otp_field", "phone_field", "card_field",
  ]);

  function normalize(text) {
    return String(text || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .replace(/\s+/g, " ");
  }

  // Retourne la liste des signaux textuels presents (jamais le texte lui-meme).
  function textSignals(text) {
    const t = normalize(text);
    const found = [];
    for (const [signal, patterns] of Object.entries(SIGNAL_PATTERNS)) {
      if (patterns.some((p) => p.test(t))) found.push(signal);
    }
    return found;
  }

  // Score local indicatif, utilise uniquement pour les messages (WhatsApp,
  // Telegram...) qui ne sont jamais envoyes au serveur.
  const SIGNAL_WEIGHTS = {
    urgency: 0.15, credential_request: 0.35, reward_scam: 0.25, mobile_money: 0.05,
    wrong_transfer: 0.30, business_scam: 0.20, job_scam: 0.15,
  };
  const SIGNAL_LABELS = {
    urgency: "Langage d'urgence ou menace de blocage",
    credential_request: "Demande de code secret, PIN, OTP ou données bancaires",
    reward_scam: "Promesse de gain, de prix ou de prêt trop beau pour être vrai",
    mobile_money: "Mention d'un service Mobile Money",
    wrong_transfer: "Scénario classique du « transfert envoyé par erreur »",
    business_scam: "Formulation typique d'arnaque au virement ou à la facture",
    job_scam: "Offre d'emploi ou de gain facile suspecte",
  };

  function scoreMessage(text) {
    const signals = textSignals(text);
    let score = 0;
    for (const s of signals) score += SIGNAL_WEIGHTS[s] || 0;
    // Combinaisons tres typiques des arnaques Mobile Money au Togo
    if (signals.includes("mobile_money") && signals.includes("credential_request")) score += 0.25;
    if (signals.includes("mobile_money") && signals.includes("wrong_transfer")) score += 0.20;
    score = Math.min(score, 1);
    let label = "LEGITIME";
    if (score >= 0.55) label = "PHISHING";
    else if (score >= 0.30) label = "SUSPECT";
    return {
      score: Math.round(score * 100) / 100,
      label,
      signals,
      reasons: signals.filter((s) => s !== "mobile_money").map((s) => SIGNAL_LABELS[s]),
    };
  }

  // Supprime parametres et fragment : ils peuvent contenir des jetons de
  // session, des emails ou des identifiants de recherche.
  function sanitizeUrl(href) {
    try {
      const u = new URL(href);
      if (u.protocol !== "http:" && u.protocol !== "https:") return null;
      return `${u.protocol}//${u.host}${u.pathname}`;
    } catch (e) {
      return null;
    }
  }

  // Detection des champs sensibles, a partir des attributs du champ (jamais
  // de sa valeur).
  function formSignals(doc) {
    const found = [];
    if (doc.querySelector('input[type="password"]')) found.push("password_field");
    const inputs = doc.querySelectorAll('input:not([type]), input[type="text"], input[type="number"], input[type="tel"]');
    const hay = (i) => normalize(`${i.name || ""} ${i.id || ""} ${i.placeholder || ""} ${i.getAttribute("autocomplete") || ""} ${i.getAttribute("aria-label") || ""}`);
    let otp = false, phone = false, card = false;
    for (const i of inputs) {
      const h = hay(i);
      if (/\botp\b|\bpin\b|code ?secret|code ?flooz|one-time-code|code de verification/.test(h)) otp = true;
      if (i.type === "tel" || /phone|telephone|numero|mobile|whatsapp|\btel\b/.test(h)) phone = true;
      if (/cc-number|card ?number|numero de carte|\bcvv\b|\bcvc\b|cc-csc/.test(h)) card = true;
    }
    if (otp) found.push("otp_field");
    if (phone) found.push("phone_field");
    if (card) found.push("card_field");
    return found;
  }

  const api = { textSignals, scoreMessage, sanitizeUrl, formSignals, normalize, KNOWN_SIGNALS, SIGNAL_LABELS };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.FishGuardRules = api;
})(typeof self !== "undefined" ? self : this);
