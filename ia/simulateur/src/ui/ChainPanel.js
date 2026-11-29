// Panneau « Chaîne IA » : les six étapes de la chaîne pour le navire suivi, de la détection à l'alerte.
// Piloté par les champs facultatifs des messages `detections` (une boîte par piste vue) et `alert` de la
// passerelle (voir README). Calque de démo : visible interface masquée, caché en mode campagne. Du DOM, donc jamais
// dans l'image envoyée à la chaîne ; mis à jour à l'arrivée des messages, rien dans la boucle de rendu.

// types de navire de la chaîne (ia/chaine) en clair
export const TYPE_FR = { peche: 'pêche', chalutier: 'chalutier', voilier: 'voilier', cargo: 'cargo', ferry: 'ferry', vedette: 'vedette', pneumatique: 'pneumatique' };

const STEPS = [['det', 'Détecté'], ['conf', 'Confirmé'], ['type', 'Type'], ['app', 'Approche'], ['ocr', 'Lecture'], ['sent', 'Alerte envoyée']];
const CHECK = '<svg viewBox="0 0 24 24"><path d="M6.5 12.5l3.6 3.6L17.5 8.5"/></svg>';
const LOST_MS = 6000;   // piste plus vue depuis ce délai (la chaîne la déclare perdue à 5 s)
const FAIL_MS = 3000;   // durée d'affichage d'un abandon
const DONE_MS = 4000;   // panneau tout coché après l'alerte complète
const EMPTY_MS = 5000;  // aucune piste : le panneau s'efface
const ACTIFS = new Set(['nouvelle', 'confirmee', 'en_approche']);

// raison d'une alerte partielle (ia/chaine) en quelques mots
function raisonCourte(r = '') {
  r = r.toLowerCase();
  if (r.includes('éloigne')) return 's’éloigne';
  if (r.includes('perdu')) return 'piste perdue';
  if (r.includes('illisible') || r.includes('sans pouvoir lire')) return 'illisible';
  if (r.includes('zone')) return 'hors zone';
  if (r.includes('batterie')) return 'batterie faible';
  if (r.includes('énergie')) return 'énergie épuisée';
  if (r.includes('durée')) return 'approche trop longue';
  if (r.includes('mission')) return 'fin de mission';
  return r.length > 22 ? `${r.slice(0, 21)}…` : r || 'abandon';
}

export class ChainPanel {
  constructor(app, parent) {
    this.app = app;
    const el = (this.el = document.createElement('div'));
    el.className = 'chain glass';
    el.innerHTML = `<div class="ch-head">Chaîne IA</div><ol class="ch-steps">${STEPS.map(([k, label]) => `<li class="step" data-k="${k}"><i class="mk">${CHECK}</i><span class="lb">${label}</span><span class="vl"></span>${k === 'app' ? '<i class="ch-bar"><i></i></i>' : ''}</li>`).join('')}</ol>`;
    parent.appendChild(el);
    this.rows = {};
    for (const [k] of STEPS) {
      const li = el.querySelector(`[data-k="${k}"]`);
      this.rows[k] = { li, vl: li.querySelector('.vl'), cls: '', txt: null };
    }
    this.bar = el.querySelector('.ch-bar i');
    this.gaugeN = 0;
    this.closed = new Set();   // pistes déjà alertées ou abandonnées : le panneau ne les reprend pas
    this.plates = new Set();   // plaques déjà alertées : un navire renuméroté qui les porte n'est pas repris
    this.lastAny = 0;
    this.clear();
  }

  clear() {
    clearTimeout(this.tHold);
    clearTimeout(this.tSent);
    this.id = null; this.box = null; this.alerted = false; this.sent = false; this.fail = null;
    this.start = null; this.dist = null; this.stop = null; // approche : distances de départ, actuelle et d'arrêt
    this.phase = 'idle'; this.seen = 0; this.since = performance.now();
  }

  hide() {
    if (this.id !== null) this.closed.add(this.id);
    this.clear();
    this.el.classList.remove('show');
  }

  /** Une image vue par la chaîne : boîtes avec `id_piste`, `etat`, `images_sures`, `types`… (anciens messages ignorés). */
  detections(boxes) {
    if (this.app.campagne) return;
    const now = performance.now();
    if (boxes.length) this.lastAny = now;
    if (this.phase === 'hold') return; // alerte finie ou abandon affiché : on laisse lire
    let cur = null, cible = null, best = null;
    for (const b of boxes) {
      if (b.id_piste === undefined || b.id_piste === null) continue;
      if (b.id_piste === this.id) cur = b;
      if (this.closed.has(b.id_piste) || !ACTIFS.has(b.etat) || this.plates.has(b.immatriculation)) continue;
      if (b.etat === 'nouvelle' && !(b.images_sures > 0)) continue; // au moins une détection sûre : pas de piste fantôme sur les vagues
      if (b.cible) cible = b;
      // sinon la piste confirmée la plus grande, sinon la plus récente
      const conf = b.etat !== 'nouvelle', w = b.bbox ? b.bbox[2] - b.bbox[0] : 0;
      if (!best || conf > (best.etat !== 'nouvelle') || (conf === (best.etat !== 'nouvelle') && (conf ? w > best.bbox[2] - best.bbox[0] : b.id_piste > best.id_piste))) best = b;
    }
    // la cible de l'approche passe avant tout ; sinon on garde le navire suivi tant qu'il n'est ni alerté, ni perdu, ni écarté
    const pick = cible && !(cur && cur.cible) ? cible : this.id === null ? best : null;
    if (pick && pick.id_piste !== this.id) { this.follow(pick, now); cur = pick; }
    if (cur) {
      this.box = cur; this.seen = now;
      if (cur.etat === 'ecartee') { this.abandon('écarté'); return; }
      this.render();
    } else if (this.id !== null && now - this.seen > LOST_MS) {
      // une piste à peine née qui disparaît (vague, reflet) part sans bruit
      if (this.box && this.box.etat !== 'nouvelle') this.abandon('piste perdue'); else this.hide();
    } else if (this.id === null && now - this.lastAny > EMPTY_MS && this.el.classList.contains('show')) {
      this.hide();
    }
  }

  follow(b, now) {
    this.clear();
    this.id = b.id_piste; this.phase = 'track'; this.seen = now;
    this.el.classList.add('show');
  }

  /** Alerte de la chaîne : la complète mène à l'étape 6, la partielle du navire suivi l'arrête. */
  alert(m) {
    if (this.app.campagne || m.id_piste === undefined || m.id_piste === null) return;
    if (m.complete === true && m.immatriculation) {
      if (m.id_piste !== this.id) {
        // souvent le même navire, renuméroté par le suivi : on garde ce qu'on sait de son approche
        const prev = this.box, { start, dist, stop } = this;
        this.follow({ id_piste: m.id_piste }, performance.now());
        Object.assign(this, { start, dist, stop });
        this.box = { ...(prev || {}), id_piste: m.id_piste, score: undefined, etat: 'alertee', types: m.types?.length ? m.types : prev?.types || [], cible: false };
      }
      this.box = { ...this.box, immatriculation: m.immatriculation, etat: 'alertee' };
      this.plates.add(m.immatriculation);
      this.alerted = true; this.phase = 'hold';
      // la carte prévient quand elle arrive à la station (HUD.identified) ; filet de sécurité si elle ne part pas
      this.tSent = setTimeout(() => this.sentToStation(m.id_piste), 4500);
      this.render();
    } else if (m.complete === false && m.id_piste === this.id && this.phase === 'track') {
      this.abandon(raisonCourte(m.raison));
    }
  }

  /** La carte de l'alerte est arrivée à la station sol : tout est coché, puis le panneau s'efface. */
  sentToStation(id) {
    if (id !== this.id || this.sent) return;
    clearTimeout(this.tSent);
    this.sent = true;
    this.render();
    this.tHold = setTimeout(() => this.hide(), DONE_MS);
  }

  abandon(note) {
    this.fail = note; this.phase = 'hold';
    this.render();
    this.tHold = setTimeout(() => {
      // repart sur le navire suivant (choisi à la prochaine image), ou s'efface s'il n'y en a pas
      const id = this.id;
      this.clear();
      if (id !== null) this.closed.add(id);
      this.phase = 'idle';
      this.tHold = setTimeout(() => { if (this.id === null) this.el.classList.remove('show'); }, 700);
    }, FAIL_MS);
  }

  setRow(k, cls, txt) {
    const r = this.rows[k];
    if (r.cls !== cls) { r.li.className = `step ${cls}`; r.cls = cls; }
    if (txt !== null && r.txt !== txt) { r.vl.textContent = txt; r.txt = txt; }
  }

  render() {
    const b = this.box;
    if (!b) return;
    const seuil = b.images_confirmation || 5;
    const types = (b.types || []).map((k) => TYPE_FR[k] || k);
    const plaque = b.immatriculation;
    // distances de l'approche, gardées quand la cible est relâchée (fin d'approche)
    if (b.cible && Number.isFinite(b.distance_m)) {
      if (this.start === null || b.distance_m > this.start) this.start = b.distance_m;
      this.dist = b.distance_m;
      if (Number.isFinite(b.distance_arret_m)) this.stop = b.distance_arret_m;
    }
    const { start, dist } = this, stop = this.stop || 0, r = Math.round;
    // étapes faites (une étape faite valide celles d'avant) ; l'approche est finie à la distance d'arrêt ou plaque lue
    const arrive = start !== null && dist <= stop + 3;
    const done = { det: true, conf: b.etat !== 'nouvelle', type: types.length > 0, app: !!plaque || this.alerted || arrive, ocr: !!plaque, sent: this.sent };
    let after = false;
    for (let i = STEPS.length - 1; i >= 0; i--) { const k = STEPS[i][0]; if (done[k]) after = true; else if (after) done[k] = true; }
    const current = STEPS.find(([k]) => !done[k])?.[0];
    const pct = (v) => `${Math.round(v * 100)} %`;
    const vals = {
      det: `#${b.id_piste}${Number.isFinite(b.score) ? ` · ${pct(b.score)}` : ''}`,
      conf: null,
      type: types.length ? `${types.join(' ou ')}${b.confiance_type ? ` · ${pct(b.confiance_type)}` : ''}` : '',
      app: start === null ? '' : done.app ? `${r(start)} m → ${r(dist)} m` : `${r(dist)} m → arrêt à ${r(stop)} m`,
      ocr: plaque || (b.lecture ? `${b.lecture} ?` : b.essais_ocr ? `${b.essais_ocr} essai${b.essais_ocr > 1 ? 's' : ''}` : ''),
      sent: this.sent ? 'station sol' : this.alerted ? 'envoi…' : '',
    };
    for (const [k] of STEPS) {
      const isCur = k === current;
      const cls = done[k] ? 'done' : isCur ? (this.fail ? 'fail' : 'cur') : 'todo';
      this.setRow(k, cls, isCur && this.fail ? this.fail : vals[k]);
    }
    // jauge de confirmation : n détections sûres d'affilée sur le seuil (remplacée par le texte d'un abandon)
    const conf = this.rows.conf;
    if (!(current === 'conf' && this.fail)) {
      if (conf.txt !== null || this.gaugeN !== seuil) {
        conf.vl.innerHTML = `<span class="gauge">${'<i></i>'.repeat(seuil)}</span>`;
        conf.txt = null; this.gaugeN = seuil;
        this.gauge = [...conf.vl.querySelectorAll('i')];
      }
      const n = done.conf ? seuil : Math.min(seuil, b.images_sures || 0);
      this.gauge.forEach((g, i) => g.classList.toggle('on', i < n));
    }
    // barre de l'approche : de la distance de départ à la distance d'arrêt
    const showBar = start !== null && (current === 'app' || done.app);
    this.rows.app.li.classList.toggle('bar', showBar);
    if (showBar) {
      const p = start > stop ? (start - dist) / (start - stop) : 1;
      this.bar.style.transform = `scaleX(${Math.max(0.02, Math.min(1, p)).toFixed(3)})`;
    }
  }
}
