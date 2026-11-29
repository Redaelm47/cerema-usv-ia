// Point tuteur entreprise du 30/11/2026 : le problème de la donnée, le simulateur,
// la campagne de nuit du 27/11 (98,45 h simulées) et les améliorations.
// Chiffres : bilan.md et PROBLEMES.md de gdrive:Minos/cerema-usv-ia/campagnes/2026-11-27_nuit/,
// analyse des journaux (tâches 1, 2b, 3b), CHANGELOG du dépôt (PR #8, commit 857b7aa).
const fs = require('fs'), path = require('path');
const RED = '#CF5044', BLUE = '#1C758A', GREEN = '#699C52', GOLD = '#C78D46', NEUTRE = '#c9c9c9';
const DATE = '30 novembre 2026';
// Marqueurs de flèches propres à chaque schéma : un id partagé pointe vers le
// premier schéma du document, caché quand sa slide ne l'est pas, et la pointe disparaît.
const AR = k => `<defs><marker id="ar${k}" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="#000"/></marker>
  <marker id="arR${k}" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="${RED}"/></marker></defs>`;

const img = f => 'data:image/jpeg;base64,' + fs.readFileSync(path.join(__dirname, 'assets', f)).toString('base64');
const chiffre = (n, t, c = '#000', taille = 44) => `<div class="cell" style="min-height:0;padding:24px 26px"><h3 style="font-size:${taille}px;font-weight:400;color:${c};white-space:nowrap">${n}</h3><p style="font-style:normal;color:#333;font-size:${taille > 44 ? 23 : 21}px">${t}</p></div>`;
// cadre : [gauche, haut, largeur, hauteur] en % de l'image, pour entourer une boîte de la chaîne
const photo = (f, cap, w = 360, cadre) => `<figure style="margin:0;width:${w}px"><div style="position:relative"><img src="${img(f)}" style="width:${w}px;height:${Math.round(w * 0.75)}px;object-fit:cover;border-radius:10px;display:block;border:1px solid #ccc">${cadre ? `<div style="position:absolute;left:${cadre[0]}%;top:${cadre[1]}%;width:${cadre[2]}%;height:${cadre[3]}%;border:3px solid ${RED};border-radius:3px"></div>` : ''}</div><figcaption style="font-size:18px;font-style:italic;color:#555;margin-top:8px">${cap}</figcaption></figure>`;
const chapitre = (kick, titre) => (uline) => `
  <div class="scn">
    <div class="kick" style="font-size:16px">${kick}</div>
    <h2 style="font-size:54px">${titre}</h2>
    ${uline('x'.repeat(Math.round(titre.length * 1.25)))}
  </div>`;

// ---------- la chaîne embarquée ----------
function chaine() {
  const W = 184, G = 45, y = 30, H = 104;
  const box = [
    ['Caméra IA', 'YOLO11n', 'sur le capteur', GREEN],
    ['Suivi', 'un numéro', 'par navire', BLUE],
    ['Décideur', 'choisit', 'quoi faire', RED],
    ['Experts', 'qualité, type,', 'immatriculation', BLUE],
    ['Alerte', 'vers la', 'station sol', GREEN],
  ];
  let s = `<svg width="1100" height="380" viewBox="0 0 1100 380" fill="none">${AR(1)}`;
  box.forEach(([t, a, b, c], i) => {
    const x = i * (W + G);
    s += `<rect x="${x + 1}" y="${y}" width="${W - 2}" height="${H}" rx="12" fill="#fff" stroke="${c}" stroke-width="3"/>
    <text x="${x + W / 2}" y="${y + 38}" text-anchor="middle" class="d-lab" style="font-size:23px;font-weight:700">${t}</text>
    <text x="${x + W / 2}" y="${y + 66}" text-anchor="middle" class="d-lab s" style="font-size:17px">${a}</text>
    <text x="${x + W / 2}" y="${y + 87}" text-anchor="middle" class="d-lab s" style="font-size:17px">${b}</text>`;
    if (i < box.length - 1) s += `<line x1="${x + W + 2}" y1="${y + H / 2}" x2="${x + W + G - 5}" y2="${y + H / 2}" stroke="#000" stroke-width="2" marker-end="url(#ar1)"/>`;
  });
  // approche : la décision fait bouger le drone, qui voit autre chose
  const xa = 2 * (W + G);
  s += `<line x1="${xa + W / 2}" y1="${y + H + 2}" x2="${xa + W / 2}" y2="206" stroke="${RED}" stroke-width="2.5" marker-end="url(#arR1)"/>
  <rect x="${xa + 1}" y="212" width="${W - 2}" height="80" rx="12" fill="rgba(207,80,68,.08)" stroke="${RED}" stroke-width="2.5"/>
  <text x="${xa + W / 2}" y="246" text-anchor="middle" class="d-lab" style="font-size:22px;font-weight:700">Approche</text>
  <text x="${xa + W / 2}" y="272" text-anchor="middle" class="d-lab s" style="font-size:17px">le drone va voir</text>
  <path d="M${xa} 252 L92 252 L92 ${y + H + 8}" stroke="${RED}" stroke-width="2.5" marker-end="url(#arR1)"/>
  <text x="${(xa + 92) / 2 + 10}" y="240" text-anchor="middle" class="d-lab s" style="font-size:17px;fill:${RED}">nouvelle image, plus proche</text>`;
  const br = (x1, x2, lab) => `<path d="M${x1} 318 L${x1} 330 L${x2} 330 L${x2} 318" stroke="#999" stroke-width="1.5"/>
    <text x="${(x1 + x2) / 2}" y="358" text-anchor="middle" class="d-lab s" style="font-size:17px;fill:#777">${lab}</text>`;
  s += br(4, 4 * (W + G) - G - 4, 'à bord : Raspberry Pi 4 et caméra IMX500') + br(4 * (W + G) + 4, 1096, 'au sol');
  return s + '</svg>';
}

// ---------- boucle ouverte (vidéos) contre boucle fermée (simulateur) ----------
function boucle() {
  const bx = (x, y, w, h, t, a, c = '#000', fill = '#fff') => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="12" fill="${fill}" stroke="${c}" stroke-width="2.5"/>
    <text x="${x + w / 2}" y="${y + h / 2 - 5}" text-anchor="middle" class="d-lab" style="font-size:22px;font-weight:700">${t}</text>
    <text x="${x + w / 2}" y="${y + h / 2 + 20}" text-anchor="middle" class="d-lab s" style="font-size:17px">${a}</text>`;
  let s = `<svg width="1100" height="420" viewBox="0 0 1100 420" fill="none">${AR(2)}`;
  // avant
  s += `<text x="190" y="24" text-anchor="middle" class="d-cap" style="font-size:16px">Avant : des vidéos</text>`;
  s += bx(40, 50, 300, 76, 'Vidéo Blender', 'figée, montée à la main');
  s += bx(40, 170, 300, 76, 'Chaîne IA', 'détection, suivi, décision');
  s += bx(40, 290, 300, 76, 'Score', 'a-t-on vu le navire ?');
  s += `<line x1="190" y1="128" x2="190" y2="164" stroke="#000" stroke-width="2" marker-end="url(#ar2)"/>
  <line x1="190" y1="248" x2="190" y2="284" stroke="#000" stroke-width="2" marker-end="url(#ar2)"/>
  <text x="190" y="404" text-anchor="middle" class="d-lab" style="font-size:18px;font-style:italic;fill:${RED}">la décision ne change rien à l'image</text>`;
  s += `<line x1="425" y1="20" x2="425" y2="400" stroke="#ccc" stroke-width="1.5" stroke-dasharray="4 6"/>`;
  // maintenant
  s += `<text x="795" y="24" text-anchor="middle" class="d-cap" style="font-size:16px">Maintenant : le simulateur</text>`;
  s += bx(500, 70, 250, 86, 'Simulateur 3D', 'rend l\'image de la caméra');
  s += bx(840, 70, 250, 86, 'Chaîne IA', 'voit, suit, décide', BLUE, 'rgba(28,117,138,.10)');
  s += bx(840, 280, 250, 86, 'Commande', 'cap, vitesse, approche');
  s += bx(500, 280, 250, 86, 'Physique', 'vagues, moteurs, position');
  s += `<line x1="752" y1="113" x2="834" y2="113" stroke="#000" stroke-width="2" marker-end="url(#ar2)"/>
  <line x1="965" y1="158" x2="965" y2="274" stroke="#000" stroke-width="2" marker-end="url(#ar2)"/>
  <line x1="838" y1="323" x2="756" y2="323" stroke="#000" stroke-width="2" marker-end="url(#ar2)"/>
  <line x1="625" y1="278" x2="625" y2="162" stroke="#000" stroke-width="2" marker-end="url(#ar2)"/>
  <text x="795" y="226" text-anchor="middle" class="d-lab" style="font-size:24px;font-weight:700;fill:${RED}">boucle fermée</text>`;
  return s + '</svg>';
}

// ---------- détection selon la distance ----------
function distance() {
  const data = [['moins de 200 m', 64, 683], ['200 à 500 m', 33, 602], ['500 m à 1 km', 16, 395], ['1 à 3 km', 4, 127]];
  const X0 = 90, Y0 = 330, K = 3.75, SLOT = 150, BW = 96; // 3,75 px par point de %, échelle 0 à 80 %
  let s = `<svg width="1100" height="420" viewBox="0 0 1100 420" fill="none">`;
  for (let v = 0; v <= 80; v += 20) {
    const y = Y0 - v * K;
    s += `<line x1="${X0}" y1="${y}" x2="${X0 + 4 * SLOT}" y2="${y}" stroke="#ddd" stroke-dasharray="2 4"/>
    <text x="${X0 - 12}" y="${y + 6}" text-anchor="end" class="d-lab" style="font-size:20px">${v}</text>`;
  }
  s += `<line x1="${X0}" y1="${Y0}" x2="${X0 + 4 * SLOT}" y2="${Y0}" stroke="#000" stroke-width="1.5"/>
  <line x1="${X0}" y1="${Y0}" x2="${X0}" y2="${Y0 - 80 * K - 6}" stroke="#000" stroke-width="1.5"/>
  <text transform="translate(28 ${Y0 - 40 * K}) rotate(-90)" text-anchor="middle" class="d-lab s" style="font-size:20px">navires détectés (%)</text>`;
  data.forEach(([lab, v, n], i) => {
    const cx = X0 + SLOT * i + SLOT / 2, h = v * K, c = i >= 2 ? RED : NEUTRE;
    s += `<rect x="${cx - BW / 2}" y="${Y0 - h}" width="${BW}" height="${h}" fill="${c}"/>
    <text x="${cx}" y="${Y0 - h - 10}" text-anchor="middle" class="d-lab" style="font-size:26px;font-weight:700${i >= 2 ? ';fill:' + RED : ''}">${v} %</text>
    <text x="${cx}" y="${Y0 + 28}" text-anchor="middle" class="d-lab" style="font-size:21px">${lab}</text>
    <text x="${cx}" y="${Y0 + 51}" text-anchor="middle" class="d-lab s" style="font-size:17px">${n} navires</text>`;
  });
  s += `<text x="${X0 + 2 * SLOT}" y="412" text-anchor="middle" class="d-lab s" style="font-size:20px">distance minimale entre le navire et le drone</text>`;
  // pourquoi : la résolution
  s += `<rect x="760" y="70" width="330" height="236" rx="14" fill="rgba(28,117,138,.08)" stroke="${BLUE}" stroke-width="2"/>
  <text x="925" y="118" text-anchor="middle" class="d-lab" style="font-size:28px;font-weight:700">2028 px → 640 px</text>
  <text x="925" y="160" text-anchor="middle" class="d-lab" style="font-size:19px">l'image est réduite 3,2 fois</text>
  <text x="925" y="186" text-anchor="middle" class="d-lab" style="font-size:19px">avant d'entrer dans YOLO</text>
  <text x="925" y="236" text-anchor="middle" class="d-lab" style="font-size:19px">un navire de 60 px</text>
  <text x="925" y="264" text-anchor="middle" class="d-lab" style="font-size:21px;font-weight:700;fill:${RED}">n'en fait plus que 19</text>`;
  return s + '</svg>';
}

// ---------- détection selon la météo ----------
function meteo() {
  const data = [['Nuageux', 49], ['Brume', 47], ['Clair', 44], ['Couvert', 42], ['Coup de vent', 42], ['Couchant', 31], ['Pluie', 20], ['Grain', 10]];
  const X0 = 190, K = 12, ROW = 44, T = 20, BH = 26; // 12 px par point de %, échelle 0 à 60 %
  const bas = T + data.length * ROW + 6;
  let s = `<svg width="1000" height="450" viewBox="0 0 1000 450" fill="none">`;
  for (let v = 0; v <= 60; v += 20) {
    const x = X0 + v * K;
    s += `<line x1="${x}" y1="${T - 6}" x2="${x}" y2="${bas}" stroke="#ddd" stroke-dasharray="2 4"/>
    <text x="${x}" y="${bas + 24}" text-anchor="middle" class="d-lab" style="font-size:17px">${v}</text>`;
  }
  s += `<line x1="${X0}" y1="${bas}" x2="${X0 + 60 * K}" y2="${bas}" stroke="#000" stroke-width="1.5"/>
  <line x1="${X0}" y1="${T - 6}" x2="${X0}" y2="${bas}" stroke="#000" stroke-width="1.5"/>
  <text x="${X0 + 30 * K}" y="${bas + 56}" text-anchor="middle" class="d-lab s" style="font-size:17px">navires détectés (%)</text>`;
  data.forEach(([lab, v], i) => {
    const y = T + i * ROW, mauvais = v < 25, c = mauvais ? RED : NEUTRE;
    s += `<text x="${X0 - 14}" y="${y + 20}" text-anchor="end" class="d-lab" style="font-size:20px${mauvais ? ';font-weight:700;fill:' + RED : ''}">${lab}</text>
    <rect x="${X0}" y="${y}" width="${v * K}" height="${BH}" fill="${c}"/>
    <text x="${X0 + v * K + 10}" y="${y + 20}" text-anchor="start" class="d-lab" style="font-size:19px;font-weight:700${mauvais ? ';fill:' + RED : ''}">${v} %</text>`;
  });
  return s + '</svg>';
}

module.exports = [
  // 1 · couverture
  { raw: (uline) => `
  <div class="corner" style="left:34px;top:26px">Projet 20 · Cerema × IMT Atlantique</div>
  <div class="corner" style="right:34px;top:26px">${DATE}</div>
  <div class="cov">
    <div class="kick" style="margin-bottom:18px">Point tuteur entreprise · vision embarquée</div>
    <h1>Tester la chaîne IA sans bateau<br>100 heures de mer simulées</h1>
    ${uline('Tester la chaîne IA sans bateau')}
    <div class="meta">
      <span>Client</span><span>Antoine Douchin, Cerema (DTecREM)</span>
      <span>Lot vision</span><span>Reda El Mekkaoui · Guillaume Leroy · Adam-Sabri Hlaoua</span>
    </div>
  </div>` },

  // 2 · rappel
  { kick: 'Rappel', title: 'Ce que fait la chaîne de vision',
    fig: chaine(),
    note: `Exigence du Cerema : tout est décidé <b>à bord</b>. L'opérateur reçoit les alertes et peut reprendre la main.` },

  // 3 · chapitre 1
  { raw: chapitre('Partie 1', 'Le problème de la donnée') },

  // 4 · des tests construits pour réussir
  { kick: '1 · Le problème de la donnée', title: 'Des tests construits pour réussir',
    fig: `<div class="two" style="gap:48px">
      ${photo('blender.jpg', 'Scène Blender : un sjark, une mer, un ciel', 470)}
      <ul class="pts" style="font-size:24px;gap:22px">
        <li><b>Aucune donnée réelle</b> : pas de bateau pendant le projet, presque pas d'images de navires immatriculés.</li>
        <li><b>Des cas montés de toutes pièces</b> : des images, des vidéos Blender, une par situation.</li>
        <li class="hot"><b>Le biais</b> : on montait les cas qui marchent. On ne voyait jamais la chaîne échouer.</li>
      </ul>
    </div>`,
    note: `Et une vidéo ne dit pas si le drone fait la <b style="color:${RED}">bonne chose</b> : l'approche n'avait jamais été testée.` },

  // 5 · fermer la boucle
  { kick: '1 · Le problème de la donnée', title: 'L\'idée : fermer la boucle',
    fig: boucle(),
    note: `Le drone voit, décide, bouge, et voit <b style="color:${RED}">autre chose</b>. On teste enfin le système entier, pas seulement le détecteur.` },

  // 6 · chapitre 2
  { raw: chapitre('Partie 2', 'Le simulateur') },

  // 7 · ce que voit le drone
  { kick: '2 · Le simulateur', title: 'Le Goulet et la rade de Brest, vus par le drone',
    fig: `<div style="display:flex;gap:22px;justify-content:center">
      ${photo('sim-navire.jpg', 'Chalutier et houle, côte au loin')}
      ${photo('sim-pluie.jpg', 'Pluie et gouttes sur l\'objectif')}
      ${photo('sim-houle.jpg', 'Mer agitée, caméra qui roule')}
    </div>`,
    note: `Relief LiDAR, photos IGN, vrais modèles 3D de navires. Caméra à <b>45 cm</b> de l'eau, huit météos.` },

  // 10 · chapitre 3
  { raw: chapitre('Partie 3', 'Ce que 100 heures ont montré') },

  // 11 · résultats bruts
  { kick: '3 · La campagne', title: 'Des résultats peu concluants',
    fig: `<div class="grid" style="grid-template-columns:repeat(3,1fr);max-width:1120px;gap:22px">
      ${chiffre('39 %', 'des navires vus sont détectés (1807 navires)')}
      ${chiffre('32 %', 'donnent une alerte')}
      ${chiffre('6 %', 'des plaques lues (42 sur 760)', RED)}
      ${chiffre('2,1 / h', 'fausses alertes sur mer vide', RED)}
      ${chiffre('25 %', 'des approches partent vers rien (306 sur 1249)', RED)}
      ${chiffre('2,4 %', 'des alertes sont complètes (52 sur 2168)', RED)}
    </div>`,
    note: `Sur nos vidéos, tout marchait. À grande échelle, la chaîne rate la plupart des cas : c'est <b style="color:${RED}">ce qu'on voulait voir</b>.` },

  // 12 · distance
  { kick: '3 · La campagne', title: 'Les navires lointains ne sont pas vus',
    fig: distance(),
    note: `Même limite sur le Pi : l'IMX500 travaille aussi en <b>640 px</b>. Délai médian avant l'alerte : 25 s.` },

  // 13 · fausses alertes
  { kick: '3 · La campagne', title: 'Des alertes sur rien',
    fig: `<div class="two" style="gap:44px">
      ${photo('sim-hallu.jpg', 'Temps clair : la chaîne voit un navire dans le ciel', 470, [48, 12.9, 51.6, 28.3])}
      <ul class="pts" style="font-size:23px;gap:20px">
        <li><b>Sur mer vide</b> : 2,1 fausses alertes et 1 approche vers rien par heure.</li>
        <li><b>Temps clair</b> : 11 fausses pistes sur 12 dans le haut de l'image.</li>
        <li><b>Pluie, couchant</b> : une boîte sur toute l'image, dans 28 % et 24 % des épisodes.</li>
        <li class="hot"><b>Une faille</b> : une image floue faisait perdre un avis à l'expert type.</li>
      </ul>
    </div>`,
    note: `Les vagues comptent peu : <b>0,6</b> fausse alerte par heure sur mer vide par coup de vent.` },

  // 14 · météo
  { kick: '3 · La campagne', title: 'La pluie et le grain aveuglent la chaîne',
    fig: meteo(),
    note: `Sous la pluie, <b style="color:${RED}">0 plaque lue</b> sur 22 chalutiers proches. Rendu trop dur ou détecteur pas entraîné : à trancher.` },

  // 16 · chapitre 4
  { raw: chapitre('Partie 4', 'Les améliorations') },

  // 19 · proposé : chaque proposition répond à un problème vu dans la campagne
  { kick: '4 · Les améliorations', title: 'Ce qu\'on propose ensuite',
    fig: (() => {
      const ligne = (pb, sol, det) => `
        <div style="border:2px solid ${RED};background:rgba(207,80,68,.08);border-radius:12px;padding:16px 20px;font-size:23px;font-weight:700;display:flex;align-items:center;justify-content:center;text-align:center">${pb}</div>
        <div style="font-size:34px;color:#555;display:flex;align-items:center;justify-content:center">→</div>
        <div style="border:2px solid ${BLUE};background:rgba(28,117,138,.10);border-radius:12px;padding:16px 22px;font-size:22px;line-height:1.3;text-align:left;display:flex;flex-direction:column;justify-content:center"><b style="font-size:24px">${sol}</b><span style="color:#333;margin-top:4px">${det}</span></div>`;
      return `<div style="display:grid;grid-template-columns:290px 60px 1fr;row-gap:24px;width:100%;max-width:1080px">
        <div class="kick" style="margin:0">Problème</div><div></div><div class="kick" style="margin:0;text-align:left">Ce qu'on propose</div>
        ${ligne('Alertes dans le ciel', 'Ignorer le ciel', 'L\'horizon se calcule avec l\'assiette du drone : aucune boîte au-dessus.')}
        ${ligne('Les navires lointains', 'Pleine résolution sur l\'horizon', 'Découper la bande d\'horizon, chaque morceau passe au détecteur.')}
        ${ligne('6 % des plaques lues', 'Insister sur les plaques', 'Quand la lecture échoue, continuer l\'approche au lieu d\'alerter.')}
      </div>`;
    })(),
    note: `Sur le Pi, la pleine résolution coûte environ <b>3 passages</b> du détecteur par image : à étudier.` },

  // 23 · fin
  { raw: (uline) => `
  <div class="cov">
    <div class="kick" style="margin-bottom:18px">Merci</div>
    <h1>Place à la démo</h1>
    ${uline('Place à la démo')}
    <p class="note" style="font-size:22px;margin-top:22px">Le simulateur en direct : patrouille, approche d'un chalutier, plaque lue, alerte à la station sol.</p>
  </div>` },
];
