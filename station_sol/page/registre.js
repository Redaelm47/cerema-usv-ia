// Registre des navires : une fiche par navire, avec sa signature visuelle, que les contrôleurs complètent.
// Utilise SERVEUR, el et $ définis dans app.js (chargé avant).

const LIBELLES_STATUTS_NAVIRE = {
  nouveau: "Nouveau", connu: "Connu", a_surveiller: "À surveiller", en_infraction: "En infraction",
};
let ficheChoisie = null;   // numéro de la fiche ouverte dans le panneau
let fichesConnues = [];

function controleur() {
  return $("registre-qui").value.trim();
}

function dateCourte(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return isNaN(d) ? iso : d.toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}

function badgeStatut(statut) {
  return el("span", `badge statut-navire ${statut}`, LIBELLES_STATUTS_NAVIRE[statut] ?? statut);
}

function rendreRegistre(navires) {
  fichesConnues = navires;
  $("nb-registre").textContent = navires.length;
  $("registre-vide").hidden = navires.length > 0;
  $("registre-lignes").replaceChildren(...navires.map((n) => {
    const cellule = (titre, classe, ...enfants) => {
      const td = el("td", classe, ...enfants);
      td.dataset.titre = titre;
      return td;
    };
    const ligne = el("tr", `ligne-registre ${n.numero === ficheChoisie ? "ouverte" : ""}`,
      cellule("N°", "num", n.numero),
      cellule("Immatriculation", null, n.immatriculation ? el("span", "immat", n.immatriculation) : "—"),
      cellule("Nom", null, n.nom || "—"),
      cellule("Type", null, n.types.length ? n.types.join(" ou ") : "inconnu"),
      cellule("Statut", null, badgeStatut(n.statut)),
      cellule("Alertes", "num", n.alertes),
      cellule("Signature", "num", n.nb_signatures ? `${n.nb_signatures} vue(s)` : "aucune"),
      cellule("Dernière vue", "num", dateCourte(n.derniere_vue)),
      cellule("Rattachement", null,
        n.ressemble_a ? el("span", "a-verifier", `à vérifier : ressemble à n° ${n.ressemble_a} `
          + `(${Math.round(n.ressemblance * 100)} %)`) : null,
        n.rattachements_auto ? el("span", "auto", `${n.rattachements_auto} alerte(s) rattachée(s) par ressemblance`) : null));
    ligne.addEventListener("click", () => ouvrirFiche(n.numero));
    return ligne;
  }));
}

// L'empreinte : les 768 nombres de la signature moyenne, une barre par nombre (bleu positif, orange négatif).
function dessinerEmpreinte(vecteur) {
  const toile = $("fiche-empreinte");
  const ctx = toile.getContext("2d");
  const largeur = toile.clientWidth || 600;
  const hauteur = 56;
  toile.width = largeur * devicePixelRatio;
  toile.height = hauteur * devicePixelRatio;
  ctx.scale(devicePixelRatio, devicePixelRatio);
  ctx.clearRect(0, 0, largeur, hauteur);
  if (!vecteur) return;
  const max = Math.max(...vecteur.map(Math.abs)) || 1;
  const pas = largeur / vecteur.length;
  const styles = getComputedStyle(document.documentElement);
  vecteur.forEach((x, i) => {
    const h = (Math.abs(x) / max) * (hauteur / 2 - 1);
    ctx.fillStyle = x >= 0 ? styles.getPropertyValue("--accent") : styles.getPropertyValue("--attention");
    ctx.fillRect(i * pas, x >= 0 ? hauteur / 2 - h : hauteur / 2, Math.max(pas, 1), h);
  });
}

async function ouvrirFiche(numero) {
  ficheChoisie = numero;
  $("registre-message").textContent = "";
  try {
    const reponse = await fetch(`${SERVEUR}/registre/${numero}`, { cache: "no-store" });
    if (!reponse.ok) { fermerFiche(); return; }
    remplirFiche(await reponse.json());
  } catch (erreur) { /* serveur injoignable */ }
  rendreRegistre(fichesConnues);
}

function fermerFiche() {
  ficheChoisie = null;
  $("fiche").hidden = true;
  $("registre-aide").hidden = false;
  rendreRegistre(fichesConnues);
}

function remplirFiche(f) {
  $("fiche").hidden = false;
  $("registre-aide").hidden = true;
  $("fiche-titre").textContent = `Fiche n° ${f.numero}`;
  $("fiche-resume").textContent = `${f.types.length ? f.types.join(" ou ") : "type inconnu"} · ${f.alertes} alerte(s) · `
    + `vu la première fois le ${dateCourte(f.premiere_vue)}, la dernière le ${dateCourte(f.derniere_vue)}`;
  for (const champ of ["immatriculation", "nom", "proprietaire", "port_attache", "notes"]) {
    $(`fiche-${champ}`).value = f[champ] ?? "";
  }
  $("fiche-statut").value = f.statut;
  $("fiche-signature").textContent = f.signature_moyenne
    ? `${f.signature_moyenne.length} nombres, moyenne de ${f.nb_signatures} vue(s)` : "aucune signature reçue";
  dessinerEmpreinte(f.signature_moyenne);
  $("fiche-ressemble").hidden = !f.ressemble_a;
  if (f.ressemble_a) {
    $("fiche-ressemble").textContent = `Le drone trouve que ce navire ressemble à la fiche n° ${f.ressemble_a} `
      + `(${Math.round(f.ressemblance * 100)} %). La ressemblance ne prouve rien : fusionner seulement si c'est le même navire.`;
  }
  $("fiche-avec").value = f.ressemble_a ?? "";
  const LIBELLES_RATTACHEMENT = {
    immatriculation: "immatriculation lue", ressemblance: "ressemblance sûre, rattachée automatiquement",
    creation: "première alerte de la fiche", detachee: "détachée d'une autre fiche",
  };
  $("fiche-observations").replaceChildren(...(f.observations ?? []).map((o) => {
    const ligne = el("li", `observation ${o.rattachement}`,
      el("span", "quand", dateCourte(o.quand)), ` · piste n° ${o.id_piste ?? "?"} · `,
      el("strong", null, LIBELLES_RATTACHEMENT[o.rattachement] ?? o.rattachement),
      o.ressemblance !== null ? ` (${Math.round(o.ressemblance * 100)} %)` : "",
      o.immatriculation_lue ? el("span", "details", ` · lu : ${o.immatriculation_lue}${o.complete ? "" : " (non validé)"}`) : null,
      ` · ${o.signatures ? "signature" : "sans signature"}`);
    if (o.rattachement === "ressemblance") {
      const bouton = el("button", "bouton-discret petit", "Détacher");
      bouton.type = "button";
      bouton.title = "Ce n'était pas ce navire : l'alerte repart dans une nouvelle fiche";
      bouton.addEventListener("click", async () => {
        if (!confirm("Cette alerte n'était pas ce navire ? Elle repartira dans une nouvelle fiche.")) return;
        const r = await envoyer(`/registre/${f.numero}/detacher`, { observation: o.id });
        if (r) ouvrirFiche(f.numero);
      });
      ligne.append(" ", bouton);
    }
    return ligne;
  }));
  $("fiche-historique").replaceChildren(...f.historique.map((h) => el("li", null,
    el("span", "quand", dateCourte(h.quand)), " ", el("strong", null, h.qui), " · ", h.action,
    h.details ? el("span", "details", ` (${h.details})`) : null)));
}

async function envoyer(chemin, corps) {
  const message = $("registre-message");
  if (!controleur()) {
    message.textContent = "Indiquer d'abord le nom du contrôleur, en haut du registre.";
    message.className = "registre-message erreur";
    $("registre-qui").focus();
    return null;
  }
  try {
    const reponse = await fetch(`${SERVEUR}${chemin}`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...corps, qui: controleur() }),
    });
    const resultat = await reponse.json();
    if (!reponse.ok) {
      message.textContent = resultat.erreur ?? "changement refusé";
      message.className = "registre-message erreur";
      return null;
    }
    message.textContent = "Enregistré.";
    message.className = "registre-message ok";
    await actualiserRegistre();
    return resultat;
  } catch (erreur) {
    message.textContent = "Serveur injoignable.";
    message.className = "registre-message erreur";
    return null;
  }
}

async function actualiserRegistre() {
  try {
    const reponse = await fetch(`${SERVEUR}/registre`, { cache: "no-store" });
    if (!reponse.ok) { $("registre").hidden = true; return; }
    $("registre").hidden = false;
    rendreRegistre((await reponse.json()).navires);
  } catch (erreur) { /* serveur injoignable : l'indicateur de connexion le dit déjà */ }
}

function preparerRegistre() {
  try { $("registre-qui").value = localStorage.getItem("controleur") ?? ""; } catch (erreur) { /* stockage bloqué */ }
  $("registre-qui").addEventListener("input", () => {
    try { localStorage.setItem("controleur", controleur()); } catch (erreur) { /* stockage bloqué */ }
  });
  $("fiche-fermer").addEventListener("click", fermerFiche);
  $("fiche-formulaire").addEventListener("submit", async (e) => {
    e.preventDefault();
    const changements = {};
    for (const champ of ["immatriculation", "nom", "proprietaire", "port_attache", "notes", "statut"]) {
      changements[champ] = $(`fiche-${champ}`).value;
    }
    if (await envoyer(`/registre/${ficheChoisie}`, { changements })) ouvrirFiche(ficheChoisie);
  });
  $("fiche-fusionner").addEventListener("click", async () => {
    const avec = parseInt($("fiche-avec").value, 10);
    if (!Number.isInteger(avec)) {
      $("registre-message").textContent = "Indiquer le numéro de l'autre fiche.";
      $("registre-message").className = "registre-message erreur";
      return;
    }
    if (!confirm(`La fiche n° ${avec} est-elle bien le même navire que la fiche n° ${ficheChoisie} ? `
      + `Elle sera fondue dans la fiche n° ${ficheChoisie}.`)) return;
    if (await envoyer(`/registre/${ficheChoisie}/fusionner`, { avec })) ouvrirFiche(ficheChoisie);
  });
  $("fiche-supprimer").addEventListener("click", async () => {
    if (!confirm(`Supprimer la fiche n° ${ficheChoisie} du registre ? Cette action ne peut pas être annulée.`)) return;
    if (await envoyer(`/registre/${ficheChoisie}/supprimer`, {})) fermerFiche();
  });
  const tour = async () => { await actualiserRegistre(); setTimeout(tour, 2000); };
  tour();
}

preparerRegistre();
