"""Contrat n°3 : messages envoyés par le décideur (Reda) à la station sol (Adam-Sabri).

Voir docs/repartition_travail.pdf. Un message est un objet JSON ; aucune image n'est envoyée.
"""
import base64
import math
import struct

GENRES = ("alerte", "decision", "etat")
ACTIONS = ("expert_type", "expert_ocr", "approche", "alerte_complete", "alerte_partielle")
MODES = ("patrouille", "approche")

NOMBRE = "nombre"
ENTIER = "entier"
BOOLEEN = "booleen"
TEXTE = "texte"
LISTE_TEXTES = "liste de textes"

# Champs obligatoires de chaque genre. Un type entre parenthèses accepte aussi null.
CHAMPS = {
    "alerte": {
        "t": NOMBRE,
        "id_piste": ENTIER,
        "complete": BOOLEEN,
        "types": LISTE_TEXTES,
        "immatriculation": (TEXTE,),
        "confiance_immatriculation": (NOMBRE,),
        "raison": TEXTE,
    },
    "decision": {
        "t": NOMBRE,
        "id_piste": ENTIER,
        "action": TEXTE,
        "raison": TEXTE,
    },
    "etat": {
        "t": NOMBRE,
        "mode": TEXTE,
        "batterie": NOMBRE,
        "navires_suivis": ENTIER,
        "temperature_pi": (NOMBRE,),  # null ailleurs que sur le Pi
    },
}


def lire_signature(champ):
    """Champ `signature` d'une alerte -> liste de floats de norme 1. Lève ValueError s'il est mal formé."""
    if not isinstance(champ, dict):
        raise ValueError("signature : objet attendu")
    dimension = champ.get("dimension")
    if not isinstance(dimension, int) or isinstance(dimension, bool) or not 0 < dimension <= 4096:
        raise ValueError("signature : dimension entière attendue")
    try:
        brut = base64.b64decode(champ.get("f16", ""), validate=True)
    except (ValueError, TypeError) as erreur:
        raise ValueError(f"signature : base64 illisible ({erreur})") from None
    if len(brut) != 2 * dimension:
        raise ValueError(f"signature : {len(brut) // 2} nombres pour une dimension de {dimension}")
    v = struct.unpack(f"<{dimension}e", brut)
    norme = math.sqrt(sum(x * x for x in v))
    if not math.isfinite(norme) or norme == 0:
        raise ValueError("signature : vecteur nul ou non fini")
    return [x / norme for x in v]


def _du_bon_type(valeur, attendu):
    if isinstance(attendu, tuple):
        return valeur is None or _du_bon_type(valeur, attendu[0])
    if attendu == BOOLEEN:
        return isinstance(valeur, bool)
    if isinstance(valeur, bool):
        return False
    if attendu == NOMBRE:
        return isinstance(valeur, (int, float))
    if attendu == ENTIER:
        return isinstance(valeur, int)
    if attendu == TEXTE:
        return isinstance(valeur, str)
    if attendu == LISTE_TEXTES:
        return isinstance(valeur, list) and all(isinstance(v, str) for v in valeur)
    return False


def verifier(message):
    """Renvoie la liste des erreurs du message ; une liste vide veut dire qu'il respecte le contrat."""
    if not isinstance(message, dict):
        return ["le message doit être un objet JSON"]
    genre = message.get("genre")
    if genre not in GENRES:
        return [f"genre inconnu : {genre!r} (attendu : {', '.join(GENRES)})"]

    erreurs = []
    for champ, attendu in CHAMPS[genre].items():
        if champ not in message:
            erreurs.append(f"champ manquant : {champ}")
        elif not _du_bon_type(message[champ], attendu):
            nom = attendu[0] + " ou null" if isinstance(attendu, tuple) else attendu
            erreurs.append(f"{champ} doit être de type {nom}")

    if genre == "alerte" and message.get("signature") is not None:
        # Champ facultatif : signature visuelle du navire pour le registre (voir registre.py).
        try:
            lire_signature(message["signature"])
        except ValueError as erreur:
            erreurs.append(str(erreur))
    if genre == "decision" and message.get("action") not in ACTIONS:
        erreurs.append(f"action inconnue : {message.get('action')!r} (attendu : {', '.join(ACTIONS)})")
    if genre == "etat" and message.get("mode") not in MODES:
        erreurs.append(f"mode inconnu : {message.get('mode')!r} (attendu : {', '.join(MODES)})")
    return erreurs
