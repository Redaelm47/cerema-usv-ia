// Page opérateur : reçoit les messages du serveur en direct (/flux) et tient l'affichage à jour.

const LIBELLES_ACTIONS = {
  expert_type: "Identification du type",
  expert_ocr: "Lecture de l'immatriculation",
  approche: "Approche",
  alerte_complete: "Alerte complète",
  alerte_partielle: "Alerte partielle",
};
const LIBELLES_MODES = { patrouille: "Patrouille", approche: "Approche" };
const TAILLE_JOURNAL = 200;

// Adresse du serveur de la station sol. Vide quand c'est lui qui sert cette page. Quand la page est
// hébergée ailleurs (GitHub Pages), c'est le serveur lancé sur cet ordinateur, ou celui donné par
// ?serveur=http://hote:port dans l'adresse.
const SERVEUR = (new URLSearchParams(location.search).get("serveur")
  ?? (location.hostname.endsWith("github.io") ? "http://localhost:8000" : "")).replace(/\/$/, "");

let etat;
let alertesDejaVues = 0;
let renduPrevu = false;

function vider() {
  etat = { drone: null, navires: new Map(), alertes: [], journal: [], dernierT: null };
  alertesDejaVues = 0;
}

function navire(id) {
  if (!etat.navires.has(id)) {
    etat.navires.set(id, { id, action: null, raison: "", types: [], immatriculation: null, confiance: null, t: null });
  }
  return etat.navires.get(id);
}

function traiter(message) {
  etat.journal.push(message);
  if (etat.journal.length > TAILLE_JOURNAL) etat.journal.shift();
  etat.dernierT = message.t;

  if (message.genre === "etat") {
    etat.drone = message;
  } else {
    const n = navire(message.id_piste);
    n.t = message.t;
    if (message.genre === "decision") {
      n.action = message.action;
      n.raison = message.raison;
    } else if (message.genre === "alerte") {
      n.action = message.complete ? "alerte_complete" : "alerte_partielle";
      n.raison = message.raison;
      n.types = message.types;
      n.immatriculation = message.immatriculation;
      n.confiance = message.confiance_immatriculation;
      etat.alertes.push(message);
    }
  }
  prevoirRendu();
}

// Plusieurs messages peuvent arriver d'un coup (historique) : un seul rendu par image.
function prevoirRendu() {
  if (renduPrevu) return;
  renduPrevu = true;
  requestAnimationFrame(() => { renduPrevu = false; rendre(); });
}

// Petit utilitaire pour créer des éléments sans innerHTML (le texte vient du réseau).
function el(balise, classe, ...enfants) {
  const noeud = document.createElement(balise);
  if (classe) noeud.className = classe;
  for (const enfant of enfants) {
    if (enfant === null || enfant === undefined) continue;
    noeud.append(enfant instanceof Node ? enfant : String(enfant));
  }
  return noeud;
}

const $ = (id) => document.getElementById(id);
const pourcent = (x) => `${Math.round(x * 100)} %`;
const secondes = (t) => (t === null || t === undefined ? "—" : `${t.toFixed(1)} s`);
const types = (liste) => (liste.length ? liste.join(" ou ") : "inconnu");

function niveau(valeur, seuilAttention, seuilDanger, croissant) {
  if (croissant ? valeur >= seuilDanger : valeur <= seuilDanger) return "danger";
  if (croissant ? valeur >= seuilAttention : valeur <= seuilAttention) return "attention";
  return "";
}

function rendreDrone() {
  const d = etat.drone;
  $("mode").textContent = d ? LIBELLES_MODES[d.mode] ?? d.mode : "—";
  $("navires-suivis").textContent = d ? d.navires_suivis : "—";
  $("dernier-t").textContent = secondes(etat.dernierT);

  const batterie = $("batterie");
  const jauge = $("batterie-jauge");
  batterie.textContent = d ? pourcent(d.batterie) : "—";
  batterie.className = "valeur " + (d ? niveau(d.batterie, 0.3, 0.15, false) : "");
  jauge.style.width = d ? pourcent(d.batterie).replace(" ", "") : "0";
  jauge.className = d ? niveau(d.batterie, 0.3, 0.15, false) : "";

  const temperature = $("temperature");
  // temperature_pi vaut null quand la chaîne ne tourne pas sur le Pi.
  const mesuree = d && d.temperature_pi !== null;
  temperature.textContent = mesuree ? `${d.temperature_pi.toFixed(1)} °C` : "—";
  temperature.className = "valeur " + (mesuree ? niveau(d.temperature_pi, 70, 80, true) : "");
}

// Ré-identification (champ facultatif de l'alerte) : navire déjà signalé auquel celui-ci ressemble.
// L'apparence ne prouve pas l'identité : « probablement », jamais une immatriculation affirmée.
function dejaVu(d) {
  if (!d || typeof d !== "object") return null;
  const qui = d.immatriculation ? el("span", "immat", d.immatriculation) : "un navire sans immatriculation lue";
  const quand = typeof d.premiere_alerte_t === "number" ? `, signalé à ${secondes(d.premiere_alerte_t)}` : "";
  const sim = typeof d.similarite === "number" ? ` (ressemblance ${pourcent(d.similarite)})` : "";
  if (d.niveau === "immatriculation") {
    if (d.apparence_coherente === false) {
      return el("p", "deja-vu incoherent", "Attention : ", qui, " déjà signalé avec une autre apparence", sim, quand);
    }
    return el("p", "deja-vu", "Déjà signalé", quand, sim);
  }
  const certitude = d.niveau === "sur" ? "Très probablement " : "Peut-être ";
  return el("p", "deja-vu", "Déjà vu ? ", certitude, qui, sim, quand);
}

// Fiche du registre des navires où la station a rangé l'alerte (ajoutée par la station, pas par le drone).
function ficheRegistre(r) {
  if (!r || typeof r !== "object") return null;
  const statuts = { nouveau: "nouveau", connu: "connu", a_surveiller: "à surveiller", en_infraction: "en infraction" };
  const pourcentage = typeof r.ressemblance === "number" ? ` (${Math.round(r.ressemblance * 100)} %)` : "";
  const comment = {
    immatriculation: " · reconnue par l'immatriculation",
    ressemblance: ` · reconnue par la ressemblance${pourcentage}`,
  }[r.rattachement] ?? (r.ressemble_a ? ` · nouvelle fiche, ressemble à la fiche n° ${r.ressemble_a}${pourcentage} : à vérifier`
    : " · nouvelle fiche");
  return el("p", `fiche-alerte ${r.statut}`, "Registre : fiche n° ", r.numero, r.nom ? ` (${r.nom})` : "",
    " · ", statuts[r.statut] ?? r.statut, comment);
}

function rendreAlertes() {
  const liste = $("alertes");
  liste.replaceChildren(...etat.alertes.slice().reverse().map((a, i) => {
    const confiance = a.confiance_immatriculation === null ? "" : ` (confiance ${pourcent(a.confiance_immatriculation)})`;
    const nouvelle = i < etat.alertes.length - alertesDejaVues;
    return el("li", `alerte ${a.complete ? "complete" : ""} ${nouvelle ? "nouvelle" : ""}`,
      el("div", "alerte-tete",
        el("span", null, `Navire n° ${a.id_piste} · ${a.complete ? "alerte complète" : "alerte partielle"}`),
        el("span", "t", secondes(a.t))),
      el("p", null, "Type : ", types(a.types)),
      el("p", null, "Immatriculation : ",
        a.immatriculation ? el("span", "immat", a.immatriculation) : "non lue", confiance),
      a.textes_lus && a.textes_lus.length ? el("p", null, "Texte lu sur la coque : ", a.textes_lus.join(", ")) : null,
      dejaVu(a.deja_vu),
      ficheRegistre(a.registre),
      el("p", "raison", a.raison));
  }));
  alertesDejaVues = etat.alertes.length;
  $("nb-alertes").textContent = etat.alertes.length;
  $("alertes-vide").hidden = etat.alertes.length > 0;
}

function rendreNavires() {
  const navires = [...etat.navires.values()].sort((a, b) => b.t - a.t);
  // data-titre : sur un écran étroit, chaque ligne devient une fiche et la cellule affiche son intitulé.
  const cellule = (titre, classe, ...enfants) => {
    const td = el("td", classe, ...enfants);
    td.dataset.titre = titre;
    return td;
  };
  $("navires").replaceChildren(...navires.map((n) => el("tr", null,
    cellule("Piste", "num", `n° ${n.id}`),
    cellule("Situation", null,
      n.action ? el("span", `badge ${n.action}`, LIBELLES_ACTIONS[n.action] ?? n.action) : "—",
      el("span", "raison", n.raison)),
    cellule("Type", null, types(n.types)),
    cellule("Immatriculation", null, n.immatriculation ? el("span", "immat", n.immatriculation) : "—",
      n.confiance === null ? null : el("span", "raison", `confiance ${pourcent(n.confiance)}`)),
    cellule("Vu à", "num", secondes(n.t)))));
  $("nb-navires").textContent = navires.length;
  $("navires-vide").hidden = navires.length > 0;
}

function rendreJournal() {
  $("journal").replaceChildren(...etat.journal.slice().reverse().map((m) => {
    const { genre, t, ...reste } = m;
    if (reste.signature) reste.signature = `<${reste.signature.dimension} nombres>`;
    return el("li", null, `${secondes(t).padStart(8)}  `, el("span", `genre ${genre}`, genre.padEnd(9)),
      JSON.stringify(reste));
  }));
}

function rendre() {
  rendreDrone();
  rendreAlertes();
  rendreNavires();
  rendreJournal();
}

function connecter() {
  // ?direct=non dans l'adresse : pas de flux en direct, la page redemande les messages chaque seconde.
  if (new URLSearchParams(location.search).get("direct") === "non") return interroger();
  const flux = new EventSource(SERVEUR + "/flux");
  const connexion = $("connexion");
  let ouvert = false;
  flux.onopen = () => {
    ouvert = true;
    connexion.className = "connexion en-ligne";
    $("connexion-texte").textContent = "connecté au serveur";
  };
  flux.onerror = () => {
    connexion.className = "connexion hors-ligne";
    $("connexion-texte").textContent = "serveur injoignable, nouvelle tentative…";
  };
  flux.addEventListener("reinit", () => { vider(); prevoirRendu(); });
  flux.addEventListener("message", (e) => traiter(JSON.parse(e.data)));
  // Certains intermédiaires (tunnels) retiennent le flux en direct : sans ouverture au bout de 4 s,
  // la page redemande les nouveaux messages chaque seconde.
  setTimeout(() => { if (!ouvert) { flux.close(); interroger(); } }, 4000);
}

function interroger() {
  const connexion = $("connexion");
  let recus = 0;
  let remises = null;
  const tour = async () => {
    try {
      const reponse = await (await fetch(`${SERVEUR}/messages?depuis=${recus}`, { cache: "no-store" })).json();
      if (remises !== reponse.remises_a_zero || reponse.total < recus) {
        // Historique vidé côté serveur : on repart de zéro au tour suivant.
        remises = reponse.remises_a_zero;
        if (recus > 0) { recus = 0; vider(); prevoirRendu(); setTimeout(tour, 0); return; }
      }
      reponse.messages.forEach(traiter);
      recus += reponse.messages.length;
      connexion.className = "connexion en-ligne";
      $("connexion-texte").textContent = "connecté au serveur (toutes les secondes)";
    } catch (erreur) {
      connexion.className = "connexion hors-ligne";
      $("connexion-texte").textContent = "serveur injoignable, nouvelle tentative…";
    }
    setTimeout(tour, 1000);
  };
  tour();
}

// Boîte d'envoi du drone : la station lit le fichier SQLite (serveur.py --boite) et simule la coupure de liaison.
const LIBELLES_STATUTS = { en_attente: "en attente", envoye: "accusé", refuse: "refusé", remplace: "périmé" };
let liaisonCoupee = false;
const lignesOuvertes = new Set();  // messages dont on affiche le contenu complet
let filtreGenre = "";              // "" : tous les genres

// Une phrase lisible pour chaque message de la boîte.
function resumer(m) {
  if (!m || typeof m !== "object") return String(m ?? "");
  if (m.genre === "alerte") {
    const immat = m.immatriculation ? `immatriculation ${m.immatriculation}` : "immatriculation non lue";
    return `Navire n° ${m.id_piste} · ${types(m.types ?? [])} · ${immat}`;
  }
  if (m.genre === "decision") {
    return `Navire n° ${m.id_piste} → ${LIBELLES_ACTIONS[m.action] ?? m.action} (${m.raison})`;
  }
  if (m.genre === "etat") {
    const bat = typeof m.batterie === "number" ? `batterie ${pourcent(m.batterie)}` : "batterie ?";
    return `${LIBELLES_MODES[m.mode] ?? m.mode} · ${bat} · ${m.navires_suivis} navire(s) suivi(s)`;
  }
  return JSON.stringify(m);
}

function rendreBoite(b) {
  liaisonCoupee = b.liaison_coupee;
  const badge = $("boite-liaison");
  badge.textContent = liaisonCoupee ? "liaison coupée (simulation)" : "liaison active";
  badge.className = "badge-liaison " + (liaisonCoupee ? "coupee" : "ok");
  $("boite-bouton").textContent = liaisonCoupee ? "Rétablir la liaison" : "Couper la liaison";
  $("boite-bouton").classList.toggle("retablir", liaisonCoupee);
  $("boite").classList.toggle("coupee", liaisonCoupee);

  $("boite-contenu").hidden = !b.disponible;
  $("boite-indispo").hidden = b.disponible;
  if (!b.disponible) {
    $("boite-indispo").textContent = b.raison === "serveur lancé sans --boite"
      ? "Pour voir la boîte : python serveur.py --boite ../ia/runs/boite.db, et la chaîne avec --boite sur le même fichier."
      : `Boîte indisponible : ${b.raison}${b.fichier ? ` (${b.fichier})` : ""}.`;
    return;
  }
  const c = b.compteurs;
  const attente = $("boite-attente");
  attente.textContent = c.en_attente;
  attente.className = "valeur " + (c.en_attente > 0 ? "attention" : "");
  const g = b.en_attente_par_genre;
  const morceaux = [["alerte", "alerte"], ["decision", "décision"], ["etat", "état"]]
    .filter(([cle]) => g[cle]).map(([cle, nom]) => `${g[cle]} ${nom}${g[cle] > 1 ? "s" : ""}`);
  $("boite-attente-detail").textContent = morceaux.join(" · ");
  $("boite-envoyes").textContent = c.envoye;
  $("boite-remplaces").textContent = c.remplace;
  $("boite-refuses").textContent = c.refuse;
  const cellule = (titre, classe, ...enfants) => {
    const td = el("td", classe, ...enfants);
    td.dataset.titre = titre;
    return td;
  };
  $("boite-lignes").replaceChildren(...b.derniers.flatMap((l) => {
    const ouverte = lignesOuvertes.has(l.id);
    const ligne = el("tr", `ligne-boite ${ouverte ? "ouverte" : ""}`,
      cellule("N°", "num", l.id),
      cellule("Genre", null, el("span", `genre-boite g-${l.genre}`, l.genre)),
      cellule("Contenu", "contenu-boite", resumer(l.message)),
      cellule("Statut", null, el("span", `badge statut ${l.statut}`, LIBELLES_STATUTS[l.statut] ?? l.statut)),
      cellule("Écrit il y a", "num", l.age_s < 60 ? `${Math.round(l.age_s)} s` : `${Math.round(l.age_s / 60)} min`));
    ligne.title = "Cliquer pour voir le message complet";
    ligne.addEventListener("click", () => {
      if (ouverte) lignesOuvertes.delete(l.id); else lignesOuvertes.add(l.id);
      rendreBoite(b);
    });
    if (!ouverte) return [ligne];
    const detail = el("td", "detail-boite", el("pre", null, JSON.stringify(l.message, null, 2)));
    detail.colSpan = 5;
    return [ligne, el("tr", "ligne-detail", detail)];
  }));
  $("boite-fichier").textContent = `Lue directement dans ${b.fichier} (démonstration sur un seul ordinateur).`;
}

function surveillerBoite() {
  const actualiser = async () => {
    try {
      rendreBoite(await (await fetch(`${SERVEUR}/boite?genre=${filtreGenre}`, { cache: "no-store" })).json());
    } catch (erreur) { /* serveur injoignable : l'indicateur de connexion le dit déjà */ }
  };
  document.querySelectorAll(".filtre").forEach((bouton) => bouton.addEventListener("click", () => {
    filtreGenre = bouton.dataset.genre;
    document.querySelectorAll(".filtre").forEach((b) => b.classList.toggle("actif", b === bouton));
    actualiser();
  }));
  const tour = async () => { await actualiser(); setTimeout(tour, 1000); };
  $("boite-bouton").addEventListener("click", async () => {
    try {
      await fetch(`${SERVEUR}/liaison?coupee=${liaisonCoupee ? 0 : 1}`, { method: "POST" });
    } catch (erreur) { /* réessayer au prochain clic */ }
    actualiser();
  });
  tour();
}

vider();
rendre();
connecter();
surveillerBoite();
