"""Registre des navires de la station sol : une fiche par navire, avec ses signatures visuelles, que les contrôleurs complètent.

Le drone envoie dans chaque alerte la signature visuelle du navire (champ `signature`, 768 nombres, voir
ia/chaine/reidentification.py). Chaque alerte devient une OBSERVATION, rangée dans une fiche selon trois niveaux :

1. Immatriculation VALIDÉE (alerte complète) déjà connue : même fiche. C'est la preuve d'identité.
2. Ressemblance SÛRE (>= 0,90) avec une fiche, nettement meilleure que la suivante (marge 0,03), types et
   immatriculations compatibles : l'observation est RATTACHÉE AUTOMATIQUEMENT à cette fiche. Si elle apporte une
   immatriculation validée que la fiche n'avait pas, la fiche la reçoit (le registre se complète seul). Un
   rattachement automatique se défait d'un clic (« Détacher ») : l'observation repart dans une fiche à elle.
3. Ressemblance PROBABLE (0,85 à 0,90), ou sûre mais sans marge : nouvelle fiche marquée « à vérifier »
   (`ressemble_a`), le contrôleur fusionne ou non. En dessous de 0,85 : nouvelle fiche.

Pourquoi 0,90 : sur les photos de mesure (ia/chaine/REIDENTIFICATION.md), aucune confusion entre navires
différents au-dessus de 0,90, alors qu'à 0,85 1 % des paires de navires différents se ressemblent.

Toutes les signatures sont gardées (3 Ko chacune) : plus le registre a de vues d'un navire (angles, lumières),
mieux il le reconnaît. Les contrôleurs complètent chaque fiche (nom, propriétaire, port, statut, notes),
corrigent l'immatriculation, fusionnent, détachent ou suppriment ; chaque changement est noté dans l'historique.

Avant une mission, le registre est recopié sur le drone (`python -m chaine.outils.registre_vers_memoire`).

Bibliothèque standard uniquement, comme le reste de la station.
"""
import json
import math
import sqlite3
import struct
import threading
from datetime import datetime
from pathlib import Path

from contrat import lire_signature

STATUTS = ("nouveau", "connu", "a_surveiller", "en_infraction")
CHAMPS_LIBRES = ("nom", "proprietaire", "port_attache", "notes")
SEUIL_PROBABLE = 0.85   # au-dessus : signalé au contrôleur (« à vérifier »)
SEUIL_SUR = 0.90        # au-dessus, avec la marge : rattaché automatiquement
MARGE = 0.03            # écart minimal avec la 2e fiche la plus ressemblante pour rattacher seul

# Comment une observation a rejoint sa fiche
PAR_IMMATRICULATION, PAR_RESSEMBLANCE, CREATION, DETACHEE = "immatriculation", "ressemblance", "creation", "detachee"

SCHEMA = """
CREATE TABLE IF NOT EXISTS navires (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    immatriculation TEXT UNIQUE,
    types TEXT NOT NULL DEFAULT '[]',
    nom TEXT NOT NULL DEFAULT '',
    proprietaire TEXT NOT NULL DEFAULT '',
    port_attache TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    statut TEXT NOT NULL DEFAULT 'nouveau',
    premiere_vue TEXT NOT NULL,
    derniere_vue TEXT NOT NULL,
    alertes INTEGER NOT NULL DEFAULT 0,
    ressemble_a INTEGER,
    ressemblance REAL,
    modifie_le TEXT,
    modifie_par TEXT
);
CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    navire INTEGER NOT NULL REFERENCES navires(id) ON DELETE CASCADE,
    quand TEXT NOT NULL,
    id_piste INTEGER,
    complete INTEGER NOT NULL DEFAULT 0,
    immatriculation_lue TEXT,
    types TEXT NOT NULL DEFAULT '[]',
    rattachement TEXT NOT NULL,
    ressemblance REAL,
    immat_ajoutee INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS observations_navire ON observations (navire);
CREATE TABLE IF NOT EXISTS signatures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    navire INTEGER NOT NULL REFERENCES navires(id) ON DELETE CASCADE,
    dimension INTEGER NOT NULL,
    vecteur BLOB NOT NULL,
    recue_le TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS signatures_navire ON signatures (navire);
CREATE TABLE IF NOT EXISTS historique (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    navire INTEGER NOT NULL,
    quand TEXT NOT NULL,
    qui TEXT NOT NULL,
    action TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS historique_navire ON historique (navire);
"""


class RefusRegistre(ValueError):
    """Changement refusé (fiche inconnue, immatriculation déjà prise, statut inconnu...) : le message dit pourquoi."""


def maintenant():
    return datetime.now().isoformat(timespec="seconds")


def vers_blob(v):
    return struct.pack(f"<{len(v)}f", *v)


def depuis_blob(blob, dimension):
    return list(struct.unpack(f"<{dimension}f", blob))


def similarite(a, b):
    return sum(x * y for x, y in zip(a, b))


def types_compatibles(a, b):
    """Incompatibles seulement si les deux types sont certains (un seul chacun) et différents (comme le drone)."""
    return not (a and b and len(a) == 1 and len(b) == 1 and a[0] != b[0])


class Registre:
    def __init__(self, chemin):
        chemin = Path(chemin)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        self.chemin = chemin
        self._base = sqlite3.connect(chemin, check_same_thread=False)
        self._base.row_factory = sqlite3.Row
        self._base.execute("PRAGMA foreign_keys=ON")
        self._base.execute("PRAGMA journal_mode=WAL")
        self._base.executescript(SCHEMA)
        colonnes = {c["name"] for c in self._base.execute("PRAGMA table_info(signatures)")}
        if "observation" not in colonnes:   # registre créé avant les observations
            self._base.execute("ALTER TABLE signatures ADD COLUMN observation INTEGER")
        self._base.commit()
        self._verrou = threading.Lock()

    def fermer(self):
        with self._verrou:
            self._base.close()

    # Alertes reçues du drone

    def enregistrer_alerte(self, alerte):
        """Range l'alerte dans une fiche (voir les trois niveaux en tête du fichier) et rend ce que la page affiche."""
        quand = maintenant()
        signature = lire_signature(alerte["signature"]) if alerte.get("signature") is not None else None
        immat = alerte.get("immatriculation") if alerte.get("complete") else None   # validée seulement
        types = [t for t in alerte.get("types", []) if isinstance(t, str)]
        piste = alerte.get("id_piste")
        with self._verrou, self._base:
            fiche, rattachement, score, candidat, immat_ajoutee = None, CREATION, None, None, False
            if immat:
                fiche = self._base.execute("SELECT * FROM navires WHERE immatriculation = ?", (immat,)).fetchone()
                if fiche is not None:
                    rattachement = PAR_IMMATRICULATION
                    if signature:
                        score = self._score(fiche["id"], signature)
            if fiche is None and signature:
                classement = self._classer(signature, immat, types)
                if classement:
                    candidat, score = classement[0]
                    second = classement[1][1] if len(classement) > 1 else None
                    if score >= SEUIL_SUR and (second is None or score - second >= MARGE):
                        fiche = self._base.execute("SELECT * FROM navires WHERE id = ?", (candidat,)).fetchone()
                        rattachement = PAR_RESSEMBLANCE
                        immat_ajoutee = bool(immat and not fiche["immatriculation"])
                    elif score < SEUIL_PROBABLE:
                        candidat, score = None, None
            if fiche is not None:
                numero = fiche["id"]
                anciens = json.loads(fiche["types"])
                if len(types) == 1 or not anciens:
                    anciens = types or anciens
                self._base.execute(
                    "UPDATE navires SET derniere_vue = ?, alertes = alertes + 1, types = ?, "
                    "immatriculation = COALESCE(immatriculation, ?) WHERE id = ?",
                    (quand, json.dumps(anciens, ensure_ascii=False), immat if immat_ajoutee else None, numero))
                if rattachement == PAR_RESSEMBLANCE:
                    details = f"piste n° {piste}, ressemblance {score:.2f} : rattachée automatiquement"
                    if immat_ajoutee:
                        details += f", immatriculation {immat} lue et ajoutée à la fiche"
                    self._noter(numero, "registre", "rattachement automatique", details, quand)
                elif score is not None and score < SEUIL_PROBABLE:
                    self._noter(numero, "registre", "apparence différente",
                                f"{immat} lue, mais ressemblance {score:.2f} seulement avec les vues de la fiche : "
                                f"erreur de lecture ou deux navires au même numéro ?", quand)
            else:
                curseur = self._base.execute(
                    "INSERT INTO navires (immatriculation, types, premiere_vue, derniere_vue, alertes, ressemble_a, "
                    "ressemblance) VALUES (?, ?, ?, ?, 1, ?, ?)",
                    (immat, json.dumps(types, ensure_ascii=False), quand, quand, candidat, score))
                numero = curseur.lastrowid
                details = f"alerte du drone (piste n° {piste})"
                if candidat is not None:
                    raison = "ressemblance probable" if score < SEUIL_SUR else "ressemblance sûre mais trop proche d'une autre fiche"
                    details += f", {raison} avec la fiche n° {candidat} ({score:.2f}) : à vérifier"
                self._noter(numero, "drone", "création", details, quand)
            observation = self._base.execute(
                "INSERT INTO observations (navire, quand, id_piste, complete, immatriculation_lue, types, rattachement, "
                "ressemblance, immat_ajoutee) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (numero, quand, piste if isinstance(piste, int) else None, int(bool(alerte.get("complete"))),
                 alerte.get("immatriculation"), json.dumps(types, ensure_ascii=False), rattachement, score,
                 int(immat_ajoutee))).lastrowid
            if signature:
                self._base.execute(
                    "INSERT INTO signatures (navire, observation, dimension, vecteur, recue_le) VALUES (?, ?, ?, ?, ?)",
                    (numero, observation, len(signature), vers_blob(signature), quand))
            ligne = self._base.execute("SELECT * FROM navires WHERE id = ?", (numero,)).fetchone()
        return {"numero": numero, "nouveau": rattachement == CREATION, "rattachement": rattachement,
                "statut": ligne["statut"], "nom": ligne["nom"], "immatriculation": ligne["immatriculation"],
                "ressemblance": None if score is None else round(score, 3),
                "ressemble_a": ligne["ressemble_a"], "observation": observation}

    def _score(self, numero, signature):
        """Ressemblance de la signature avec une fiche : la meilleure de ses vues."""
        return max((similarite(signature, depuis_blob(l["vecteur"], l["dimension"])) for l in self._base.execute(
            "SELECT dimension, vecteur FROM signatures WHERE navire = ? AND dimension = ?", (numero, len(signature)))),
            default=None)

    def _classer(self, signature, immat, types):
        """Fiches candidates, de la plus ressemblante à la moins : [(numero, ressemblance)]. Sont écartées les fiches
        de type incompatible et celles qui portent une autre immatriculation que celle lue."""
        meilleures = {}
        for l in self._base.execute("SELECT navire, dimension, vecteur FROM signatures WHERE dimension = ?",
                                    (len(signature),)):
            s = similarite(signature, depuis_blob(l["vecteur"], l["dimension"]))
            if s > meilleures.get(l["navire"], -2.0):
                meilleures[l["navire"]] = s
        candidats = []
        for numero, s in meilleures.items():
            fiche = self._base.execute("SELECT types, immatriculation FROM navires WHERE id = ?", (numero,)).fetchone()
            if not types_compatibles(json.loads(fiche["types"]), types):
                continue
            if immat and fiche["immatriculation"] and fiche["immatriculation"] != immat:
                continue
            candidats.append((numero, s))
        return sorted(candidats, key=lambda c: -c[1])

    # Lecture

    def lister(self):
        with self._verrou:
            lignes = self._base.execute(
                "SELECT n.*, (SELECT COUNT(*) FROM signatures s WHERE s.navire = n.id) AS nb_signatures, "
                "(SELECT COUNT(*) FROM observations o WHERE o.navire = n.id AND o.rattachement = 'ressemblance') "
                "AS rattachements_auto FROM navires n ORDER BY n.derniere_vue DESC, n.id DESC").fetchall()
        return [self._fiche(l) for l in lignes]

    def detail(self, numero):
        with self._verrou:
            ligne = self._ligne(numero)
            if ligne is None:
                raise RefusRegistre(f"fiche n° {numero} inconnue")
            vecteurs = [depuis_blob(s["vecteur"], s["dimension"]) for s in self._base.execute(
                "SELECT dimension, vecteur FROM signatures WHERE navire = ? ORDER BY id", (numero,))]
            historique = [dict(h) for h in self._base.execute(
                "SELECT quand, qui, action, details FROM historique WHERE navire = ? ORDER BY id DESC", (numero,))]
            observations = [dict(o) for o in self._base.execute(
                "SELECT o.id, o.quand, o.id_piste, o.complete, o.immatriculation_lue, o.rattachement, o.ressemblance, "
                "(SELECT COUNT(*) FROM signatures s WHERE s.observation = o.id) AS signatures "
                "FROM observations o WHERE o.navire = ? ORDER BY o.id DESC", (numero,))]
        fiche = self._fiche(ligne)
        fiche["historique"] = historique
        fiche["observations"] = [{**o, "complete": bool(o["complete"]),
                                  "ressemblance": None if o["ressemblance"] is None else round(o["ressemblance"], 3)}
                                 for o in observations]
        fiche["signature_moyenne"] = None
        if vecteurs:
            moyenne = [sum(c) / len(vecteurs) for c in zip(*vecteurs)]
            norme = math.sqrt(sum(x * x for x in moyenne)) or 1.0
            fiche["signature_moyenne"] = [round(x / norme, 4) for x in moyenne]
        return fiche

    def _ligne(self, numero):
        return self._base.execute(
            "SELECT n.*, (SELECT COUNT(*) FROM signatures s WHERE s.navire = n.id) AS nb_signatures, "
            "(SELECT COUNT(*) FROM observations o WHERE o.navire = n.id AND o.rattachement = 'ressemblance') "
            "AS rattachements_auto FROM navires n WHERE n.id = ?", (numero,)).fetchone()

    @staticmethod
    def _fiche(ligne):
        return {"numero": ligne["id"], "immatriculation": ligne["immatriculation"], "types": json.loads(ligne["types"]),
                "nom": ligne["nom"], "proprietaire": ligne["proprietaire"], "port_attache": ligne["port_attache"],
                "notes": ligne["notes"], "statut": ligne["statut"], "premiere_vue": ligne["premiere_vue"],
                "derniere_vue": ligne["derniere_vue"], "alertes": ligne["alertes"], "ressemble_a": ligne["ressemble_a"],
                "ressemblance": None if ligne["ressemblance"] is None else round(ligne["ressemblance"], 3),
                "nb_signatures": ligne["nb_signatures"], "rattachements_auto": ligne["rattachements_auto"],
                "modifie_le": ligne["modifie_le"], "modifie_par": ligne["modifie_par"]}

    # Changements faits par les contrôleurs

    def modifier(self, numero, changements, qui):
        """Infos libres, statut et immatriculation. `changements` : {champ: valeur} ; les autres champs sont refusés."""
        qui = self._qui(qui)
        permis = set(CHAMPS_LIBRES) | {"statut", "immatriculation"}
        inconnus = set(changements) - permis
        if inconnus:
            raise RefusRegistre(f"champ non modifiable : {', '.join(sorted(inconnus))}")
        if "statut" in changements and changements["statut"] not in STATUTS:
            raise RefusRegistre(f"statut inconnu : {changements['statut']!r} (attendu : {', '.join(STATUTS)})")
        for champ, valeur in changements.items():
            if champ == "immatriculation" and valeur is None:
                continue
            if not isinstance(valeur, str):
                raise RefusRegistre(f"{champ} : texte attendu")
            if len(valeur) > 2000:
                raise RefusRegistre(f"{champ} : 2000 caractères au plus")
        if "immatriculation" in changements:
            immat = (changements["immatriculation"] or "").strip().upper() or None
            changements = {**changements, "immatriculation": immat}
        quand = maintenant()
        with self._verrou, self._base:
            ancienne = self._base.execute("SELECT * FROM navires WHERE id = ?", (numero,)).fetchone()
            if ancienne is None:
                raise RefusRegistre(f"fiche n° {numero} inconnue")
            immat = changements.get("immatriculation")
            if immat and immat != ancienne["immatriculation"]:
                autre = self._base.execute("SELECT id FROM navires WHERE immatriculation = ? AND id != ?",
                                           (immat, numero)).fetchone()
                if autre is not None:
                    raise RefusRegistre(f"{immat} est déjà la fiche n° {autre['id']} : fusionner les deux fiches "
                                        f"si c'est le même navire")
            faits = {c: v for c, v in changements.items() if ancienne[c] != v}
            if not faits:
                return self._fiche(self._ligne(numero))
            colonnes = ", ".join(f"{c} = ?" for c in faits)
            self._base.execute(f"UPDATE navires SET {colonnes}, modifie_le = ?, modifie_par = ? WHERE id = ?",
                               (*faits.values(), quand, qui, numero))
            for champ, valeur in faits.items():
                avant = ancienne[champ] if ancienne[champ] not in (None, "") else "vide"
                apres = valeur if valeur not in (None, "") else "vide"
                action = "correction de l'immatriculation" if champ == "immatriculation" else f"modification : {champ}"
                self._noter(numero, qui, action, f"{avant} → {apres}", quand)
        return self._fiche(self._ligne(numero))

    def fusionner(self, garder, absorber, qui):
        """Le contrôleur confirme que deux fiches sont le même navire : `absorber` disparaît dans `garder`."""
        qui = self._qui(qui)
        if garder == absorber:
            raise RefusRegistre("une fiche ne peut pas être fusionnée avec elle-même")
        quand = maintenant()
        with self._verrou, self._base:
            a = self._base.execute("SELECT * FROM navires WHERE id = ?", (garder,)).fetchone()
            b = self._base.execute("SELECT * FROM navires WHERE id = ?", (absorber,)).fetchone()
            if a is None or b is None:
                raise RefusRegistre(f"fiche n° {garder if a is None else absorber} inconnue")
            if a["immatriculation"] and b["immatriculation"] and a["immatriculation"] != b["immatriculation"]:
                raise RefusRegistre(f"immatriculations différentes ({a['immatriculation']} et {b['immatriculation']}) : "
                                    f"corriger d'abord celle qui est fausse")
            remplis = {}
            for champ in ("immatriculation", "nom", "proprietaire", "port_attache"):
                if not a[champ] and b[champ]:
                    remplis[champ] = b[champ]
            if b["notes"]:
                remplis["notes"] = (a["notes"] + "\n" if a["notes"] else "") + b["notes"]
            types = json.loads(a["types"]) or json.loads(b["types"])
            statut = max(a["statut"], b["statut"], key=STATUTS.index)   # on garde le plus sévère
            self._base.execute("UPDATE navires SET immatriculation = NULL WHERE id = ?", (absorber,))
            valeurs = {**remplis, "types": json.dumps(types, ensure_ascii=False), "statut": statut,
                       "premiere_vue": min(a["premiere_vue"], b["premiere_vue"]),
                       "derniere_vue": max(a["derniere_vue"], b["derniere_vue"]),
                       "alertes": a["alertes"] + b["alertes"], "modifie_le": quand, "modifie_par": qui}
            if a["ressemble_a"] == absorber:
                valeurs.update(ressemble_a=None, ressemblance=None)
            colonnes = ", ".join(f"{c} = ?" for c in valeurs)
            self._base.execute(f"UPDATE navires SET {colonnes} WHERE id = ?", (*valeurs.values(), garder))
            for table in ("signatures", "observations", "historique"):
                self._base.execute(f"UPDATE {table} SET navire = ? WHERE navire = ?", (garder, absorber))
            self._base.execute("UPDATE navires SET ressemble_a = ? WHERE ressemble_a = ?", (garder, absorber))
            self._base.execute("UPDATE navires SET ressemble_a = NULL, ressemblance = NULL WHERE id = ressemble_a")
            self._base.execute("DELETE FROM navires WHERE id = ?", (absorber,))
            self._noter(garder, qui, "fusion", f"fiche n° {absorber} reconnue comme le même navire", quand)
        return self._fiche(self._ligne(garder))

    def detacher(self, observation, qui):
        """Défait un rattachement automatique faux : l'observation (et sa signature) repart dans une nouvelle fiche."""
        qui = self._qui(qui)
        quand = maintenant()
        with self._verrou, self._base:
            o = self._base.execute("SELECT * FROM observations WHERE id = ?", (observation,)).fetchone()
            if o is None:
                raise RefusRegistre(f"observation n° {observation} inconnue")
            if o["rattachement"] != PAR_RESSEMBLANCE:
                raise RefusRegistre("seul un rattachement automatique (par ressemblance) peut être détaché")
            ancienne = self._base.execute("SELECT * FROM navires WHERE id = ?", (o["navire"],)).fetchone()
            immat = ancienne["immatriculation"] if o["immat_ajoutee"] else None
            if immat:   # l'immatriculation était venue avec cette observation : elle part avec elle
                self._base.execute("UPDATE navires SET immatriculation = NULL WHERE id = ?", (ancienne["id"],))
            numero = self._base.execute(
                "INSERT INTO navires (immatriculation, types, premiere_vue, derniere_vue, alertes, modifie_le, "
                "modifie_par) VALUES (?, ?, ?, ?, 1, ?, ?)",
                (immat, o["types"], o["quand"], o["quand"], quand, qui)).lastrowid
            self._base.execute("UPDATE observations SET navire = ?, rattachement = ?, immat_ajoutee = 0 WHERE id = ?",
                               (numero, DETACHEE, observation))
            self._base.execute("UPDATE signatures SET navire = ? WHERE observation = ?", (numero, observation))
            self._base.execute("UPDATE navires SET alertes = MAX(alertes - 1, 0) WHERE id = ?", (ancienne["id"],))
            self._noter(ancienne["id"], qui, "détachement",
                        f"observation de la piste n° {o['id_piste']} ({o['ressemblance']:.2f}) n'était pas ce navire : "
                        f"nouvelle fiche n° {numero}" + (f", avec l'immatriculation {immat}" if immat else ""), quand)
            self._noter(numero, qui, "création",
                        f"détachée de la fiche n° {ancienne['id']} (rattachement automatique faux)", quand)
        return self._fiche(self._ligne(numero))

    def supprimer(self, numero, qui):
        """Retire une fiche (fausse détection...). L'historique garde une trace de la suppression."""
        qui = self._qui(qui)
        quand = maintenant()
        with self._verrou, self._base:
            fiche = self._base.execute("SELECT * FROM navires WHERE id = ?", (numero,)).fetchone()
            if fiche is None:
                raise RefusRegistre(f"fiche n° {numero} inconnue")
            self._base.execute("UPDATE navires SET ressemble_a = NULL, ressemblance = NULL WHERE ressemble_a = ?",
                               (numero,))
            self._base.execute("DELETE FROM navires WHERE id = ?", (numero,))
            self._noter(numero, qui, "suppression",
                        f"{fiche['immatriculation'] or 'sans immatriculation'}, {fiche['alertes']} alerte(s)", quand)

    def _noter(self, numero, qui, action, details, quand):
        self._base.execute("INSERT INTO historique (navire, quand, qui, action, details) VALUES (?, ?, ?, ?, ?)",
                           (numero, quand, qui, action, details))

    @staticmethod
    def _qui(qui):
        qui = (qui or "").strip()
        if not qui:
            raise RefusRegistre("indiquer le nom du contrôleur qui fait le changement")
        return qui[:80]
