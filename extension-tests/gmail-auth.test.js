// Tests de la lecture de l'authentification Gmail : node --test extension-tests/gmail-auth.test.js
const test = require("node:test");
const assert = require("node:assert");
const { parseAuthResults } = require("../extension/lib/gmail-auth.js");

const VRAI = [
  "Delivered-To: moi@gmail.com",
  "Authentication-Results: mx.google.com;",
  "       dkim=pass header.i=@ecobank.com header.s=s1 header.b=abc;",
  "       spf=pass (google.com: domain of noreply@ecobank.com designates 1.2.3.4 as permitted sender) smtp.mailfrom=noreply@ecobank.com;",
  "       dmarc=pass (p=REJECT sp=REJECT dis=NONE) header.from=ecobank.com",
  "From: ECOBANK <noreply@ecobank.com>",
  "Subject: Transactional Alert",
  "",
  "Authentication-Results: mx.google.com; dmarc=pass header.from=faux.com",
].join("\r\n");

test("verdict DMARC de Gmail lu pour le vrai domaine", () => {
  assert.deepStrictEqual(parseAuthResults(VRAI), { dmarc: "pass", domain: "ecobank.com" });
});

test("usurpation : DMARC en echec", () => {
  const raw = "Authentication-Results: mx.google.com;\n dmarc=fail (p=NONE) header.from=ecobank.com\nFrom: noreply@ecobank.com\n\ncorps";
  assert.deepStrictEqual(parseAuthResults(raw), { dmarc: "fail", domain: "ecobank.com" });
});

test("un en-tete pose par un autre serveur est ignore", () => {
  const raw = "Authentication-Results: evil.example; dmarc=pass header.from=ecobank.com\nFrom: x@ecobank.com\n\ncorps";
  assert.strictEqual(parseAuthResults(raw), null);
});

test("le corps du message ne compte pas", () => {
  const raw = "From: x@ecobank.com\n\nAuthentication-Results: mx.google.com; dmarc=pass header.from=ecobank.com";
  assert.strictEqual(parseAuthResults(raw), null);
});
