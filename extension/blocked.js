// FishGuard - page d'avertissement affichee apres une deconnexion forcee.
// Les parametres viennent du service worker ; ils sont affiches via
// textContent uniquement (aucune interpretation HTML).

const params = new URLSearchParams(window.location.search);
document.getElementById("siteUrl").textContent = params.get("site") || "ce site";
document.getElementById("scoreValue").textContent = `${params.get("score") || "?"}%`;

const list = document.getElementById("reasonsList");
(params.get("reasons") || "").split("|||").forEach((r) => {
  if (!r.trim()) return;
  const li = document.createElement("li");
  li.textContent = r;
  list.appendChild(li);
});

// Le gestionnaire inline onclick de la v1.0 etait bloque par la politique de
// securite des extensions Manifest V3 : le bouton ne faisait rien.
document.getElementById("closeBtn").addEventListener("click", () => window.close());
