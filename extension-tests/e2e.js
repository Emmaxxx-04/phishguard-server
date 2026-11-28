// Test de bout en bout de l'extension dans un vrai Chromium (Playwright).
// Lance un faux serveur FishGuard local, charge l'extension, puis verifie :
//  - un lien malveillant affiche l'avertissement, un lien sain s'ouvre ;
//  - une page ordinaire n'envoie RIEN au serveur ;
//  - une page de phishing n'envoie que son adresse (sans parametres) et des
//    codes de signaux, jamais son texte, puis est bloquee.
// Usage : npm i playwright && npx playwright install chromium && node extension-tests/e2e.js
const http = require("node:http");
const path = require("node:path");
const assert = require("node:assert");
const { chromium } = require("playwright");

const EXT = path.resolve(__dirname, "..", "extension");
const PORT = 8765;
const log = [];

const PAGES = {
  "/links": `<a id="bad" href="http://127.0.0.1:${PORT}/evil?tok=1">gagner</a> <a id="good" href="http://127.0.0.1:${PORT}/good">ok</a>`,
  "/phish": `<title>Flooz</title><h1>Flooz Togo</h1><p>Votre compte sera bloque. Entrez votre code PIN.</p><input type="password"><input name="otp">`,
  "/plain": `<p>Recette du jour : riz et sauce arachide.</p>`,
};

const server = http.createServer((req, res) => {
  const route = req.url.split("?")[0];
  if (req.method === "GET") {
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    return res.end(`<html><body>${PAGES[route] || "page " + route}</body></html>`);
  }
  let raw = "";
  req.on("data", (c) => (raw += c));
  req.on("end", () => {
    const body = JSON.parse(raw || "{}");
    log.push({ path: route, body });
    let out = { label: "LEGITIME", score: 0.05, reasons: [] };
    if (route === "/api/analyze" && body.text.includes("evil")) out = { label: "PHISHING", score: 0.9, reasons: ["Domaine de test malveillant"] };
    if (route === "/api/analyze-page") out = { label: "PHISHING", score: 0.92, reasons: ["Test : page de phishing"] };
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify(out));
  });
});

(async () => {
  await new Promise((r) => server.listen(PORT, r));
  const ctx = await chromium.launchPersistentContext("", {
    headless: true,
    channel: "chromium",
    args: [`--disable-extensions-except=${EXT}`, `--load-extension=${EXT}`],
  });
  const errors = [];
  try {
    let [sw] = ctx.serviceWorkers();
    if (!sw) sw = await ctx.waitForEvent("serviceworker");
    await sw.evaluate((port) => chrome.storage.local.set({
      fishguard_api_key: "a".repeat(48), fishguard_server: `http://127.0.0.1:${port}`,
    }), PORT);
    const base = `http://localhost:${PORT}`;

    const page = await ctx.newPage();
    page.on("pageerror", (e) => errors.push(String(e)));
    await page.goto(`${base}/links`);
    await page.waitForTimeout(1500);
    await page.click("#bad", { noWaitAfter: true });
    await page.waitForSelector(".phishguard-overlay", { timeout: 8000 });
    await page.click(".phishguard-btn-cancel");
    await page.click("#good", { noWaitAfter: true });
    await page.waitForURL(/\/good/, { timeout: 8000 });
    console.log("✓ lien malveillant bloqué, lien sain ouvert");

    const plain = await ctx.newPage();
    await plain.goto(`${base}/plain`);
    await plain.waitForTimeout(3000);
    assert.ok(!log.some((l) => l.path === "/api/analyze-page"), "une page ordinaire ne doit rien envoyer");
    console.log("✓ page ordinaire : aucune donnée envoyée");

    const phish = await ctx.newPage();
    phish.on("pageerror", (e) => errors.push(String(e)));
    await phish.goto(`${base}/phish?session=XYZ`);
    await phish.waitForURL(/blocked\.html/, { timeout: 10000 });
    await phish.waitForTimeout(300);
    assert.match(await phish.textContent("#scoreValue"), /92%/);
    console.log("✓ page de phishing bloquée");

    const sent = JSON.stringify(log);
    for (const secret of ["Recette", "bloque", "code PIN", "tok=", "session=XYZ"]) {
      assert.ok(!sent.includes(secret), `fuite vers le serveur : ${secret}`);
    }
    const pageCall = log.find((l) => l.path === "/api/analyze-page");
    assert.deepStrictEqual(Object.keys(pageCall.body).sort(), ["signals", "url"]);
    assert.strictEqual(pageCall.body.url, `${base}/phish`);
    console.log("✓ aucun texte ni paramètre transmis :", JSON.stringify(pageCall.body));

    const extId = sw.url().split("/")[2];
    for (const p of ["popup.html", "options.html", "blocked.html"]) {
      const pg = await ctx.newPage();
      pg.on("pageerror", (e) => errors.push(`${p}: ${e}`));
      await pg.goto(`chrome-extension://${extId}/${p}`);
      await pg.waitForTimeout(400);
    }
    assert.deepStrictEqual(errors, []);
    console.log("✓ popup, réglages et page de blocage sans erreur JavaScript");
  } finally {
    await ctx.close();
    server.close();
  }
})().catch((e) => { console.error("ÉCHEC :", e.message || e); process.exit(1); });
