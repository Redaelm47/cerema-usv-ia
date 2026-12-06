"""Recopie le registre des navires de la station sol dans la mémoire du drone, avant une mission.

    python -m chaine.outils.registre_vers_memoire ../station_sol/registre/registre.db runs/memoire
    python -m chaine --memoire-navires runs/memoire ...

Chaque fiche du registre devient un navire connu de la mémoire (ré-identification) : même numéro, même
immatriculation, mêmes signatures visuelles, nom lu sur la coque si le contrôleur l'a renseigné. Pendant la
mission, le drone reconnaît donc les navires du registre (champ `deja_vu` de l'alerte). Les fiches sans signature
ni immatriculation ne servent à rien à bord et ne sont pas recopiées.

Les informations des contrôleurs (statut, propriétaire, notes) restent à terre : la station les ajoute elle-même
aux alertes qu'elle reçoit.
"""
import argparse
import json
import sqlite3
import struct
from pathlib import Path

import numpy as np

from ..reidentification import MemoireNavires, NavireConnu, ReglagesReid, normaliser

SIGNATURES_A_BORD = ReglagesReid().signatures_par_navire


def lire_registre(chemin: Path) -> list[dict]:
    """Fiches du registre avec leurs signatures, lues en lecture seule."""
    base = sqlite3.connect(Path(chemin).resolve().as_uri() + "?mode=ro", uri=True)
    base.row_factory = sqlite3.Row
    try:
        fiches = [dict(l) for l in base.execute("SELECT * FROM navires ORDER BY id")]
        for f in fiches:
            # Le registre garde toutes les vues ; la mémoire du drone en garde 12 par navire : les plus récentes.
            f["signatures"] = [np.array(struct.unpack(f"<{s['dimension']}f", s["vecteur"]), np.float32)
                               for s in base.execute("SELECT dimension, vecteur FROM signatures WHERE navire = ? "
                                                     "ORDER BY id DESC LIMIT ?", (f["id"], SIGNATURES_A_BORD))][::-1]
    finally:
        base.close()
    return fiches


def memoire_depuis_registre(fiches: list[dict]) -> MemoireNavires:
    memoire = MemoireNavires()
    # Dimension d'abord, sur tout le registre : une fiche sans signature doit avoir une matrice vide n x 768.
    memoire.dimension = next((int(s.size) for f in fiches for s in f["signatures"]), None)
    for f in fiches:
        vecteurs = [v for v in (normaliser(s) for s in f["signatures"]) if v is not None]
        vecteurs = [v for v in vecteurs if v.size == memoire.dimension]
        if not vecteurs and not f["immatriculation"]:
            continue
        signatures = np.stack(vecteurs) if vecteurs else np.zeros((0, memoire.dimension or 0), np.float32)
        nom = (f["nom"] or "").strip().upper()
        # Les heures d'alerte de la mémoire sont des secondes de mission : 0 pour un navire venu du registre.
        memoire.navires[f["id"]] = NavireConnu(
            f["id"], f["immatriculation"], json.loads(f["types"]), signatures, 0.0, 0.0,
            noms={nom: 1} if nom else {})
    memoire._prochain = max(memoire.navires, default=0) + 1
    return memoire


def main() -> None:
    parser = argparse.ArgumentParser(description="Recopie le registre de la station sol dans la mémoire du drone.")
    parser.add_argument("registre", type=Path, help="fichier SQLite du registre (station_sol/registre/registre.db)")
    parser.add_argument("memoire", type=Path, help="mémoire à écrire, sans extension (écrit .json et .npz)")
    args = parser.parse_args()
    fiches = lire_registre(args.registre)
    memoire = memoire_depuis_registre(fiches)
    memoire.sauver(args.memoire)
    print(f"{len(memoire.navires)} navire(s) recopié(s) sur {len(fiches)} fiche(s) du registre "
          f"-> {args.memoire.with_suffix('.json')} et {args.memoire.with_suffix('.npz')}")


if __name__ == "__main__":
    main()
