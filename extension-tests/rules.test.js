// Tests du moteur local de l'extension : node --test extension-tests/rules.test.js
const test = require("node:test");
const assert = require("node:assert");
const R = require("../extension/lib/rules.js");

test("arnaque Mobile Money classique detectee localement", () => {
  const r = R.scoreMessage("URGENT : votre compte Flooz sera bloqué. Envoyez votre code PIN pour le réactiver.");
  assert.strictEqual(r.label, "PHISHING");
  assert.ok(r.signals.includes("credential_request"));
});

test("faux transfert par erreur detecte", () => {
  const r = R.scoreMessage("Bonjour, je vous ai envoyé 25000 FCFA par erreur sur TMoney, renvoyez-moi l'argent svp");
  assert.notStrictEqual(r.label, "LEGITIME");
});

test("message ordinaire non signale", () => {
  const r = R.scoreMessage("Salut, on se voit demain à 18h au marché ? J'apporte les documents.");
  assert.strictEqual(r.label, "LEGITIME");
  assert.deepStrictEqual(r.reasons, []);
});

test("simple mention de Mobile Money non signalee", () => {
  assert.strictEqual(R.scoreMessage("Je te fais le dépôt Flooz ce soir pour le loyer").label, "LEGITIME");
});

test("sanitizeUrl retire parametres et ancre", () => {
  assert.strictEqual(R.sanitizeUrl("https://ex.tg/a/b?token=abc&mail=x@y.z#frag"), "https://ex.tg/a/b");
  assert.strictEqual(R.sanitizeUrl("javascript:alert(1)"), null);
  assert.strictEqual(R.sanitizeUrl("pas une url"), null);
});
