"""Station sol : reçoit les messages du drone et les pousse en direct vers la page opérateur.

    python serveur.py              # puis ouvrir http://localhost:8000

Routes :
    POST /message        un objet JSON, ou plusieurs (un par ligne)
    POST /reinitialiser  vide l'historique
    GET  /flux           flux en direct pour la page (Server-Sent Events)
    GET  /messages       messages reçus depuis ?depuis=N, quand le flux en direct ne passe pas
    POST /liaison        ?coupee=1 simule une coupure (les messages sont refusés en 503), ?coupee=0 la rétablit
    GET  /boite          état de la boîte d'envoi SQLite du drone (option --boite) et de la liaison simulée
    GET  /registre               registre des navires (une fiche par navire, voir registre.py)
    GET  /registre/N             fiche n° N : détail, signature moyenne, historique
    POST /registre/N             {"qui": ..., "changements": {...}} : infos, statut, immatriculation
    POST /registre/N/fusionner   {"qui": ..., "avec": M} : la fiche M est le même navire, elle disparaît dans N
    POST /registre/N/detacher    {"qui": ..., "observation": O} : rattachement automatique faux, O part dans une fiche
    POST /registre/N/supprimer   {"qui": ...}
    GET  /               page opérateur
"""

import argparse
import json
import queue
import socket
import sqlite3
import time
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from contrat import verifier
from registre import RefusRegistre, Registre

DOSSIER = Path(__file__).resolve().parent
PAGE = DOSSIER / "page"
TYPES_FICHIERS = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
}


class Station:
    """Historique des messages et liste des pages abonnées au flux."""

    def __init__(self, journal):
        self.messages = []
        self.remises_a_zero = 0  # change quand l'historique est vidé : la page sait qu'elle doit repartir de zéro
        self.abonnes = []
        self.verrou = threading.Lock()
        self.journal = journal
        self.liaison_coupee = False  # coupure simulée depuis la page, pour la démonstration de la boîte d'envoi

    def ajouter(self, message):
        with self.verrou:
            self.messages.append(message)
            for abonne in self.abonnes:
                abonne.put(("message", message))
            if self.journal:
                with open(self.journal, "a", encoding="utf-8") as f:
                    f.write(json.dumps(message, ensure_ascii=False) + "\n")

    def reinitialiser(self):
        with self.verrou:
            self.messages.clear()
            self.remises_a_zero += 1
            for abonne in self.abonnes:
                abonne.put(("reinit", None))

    def abonner(self):
        abonne = queue.Queue()
        with self.verrou:
            historique = list(self.messages)
            self.abonnes.append(abonne)
        return historique, abonne

    def desabonner(self, abonne):
        with self.verrou:
            self.abonnes.remove(abonne)


STATUTS_BOITE = {0: "en_attente", 1: "envoye", 2: "refuse", 3: "remplace"}  # comme ia/chaine/boite.py


def lire_boite(chemin, derniers=15, genre=None):
    """Compteurs et dernières lignes de la boîte d'envoi du drone, lue en lecture seule.

    Pour la démonstration sur un seul ordinateur : la station lit directement le fichier SQLite que la chaîne
    écrit (`python -m chaine --boite FICHIER`). En mer, ce fichier reste à bord et la station ne le voit pas."""
    if chemin is None:
        return {"disponible": False, "raison": "serveur lancé sans --boite"}
    if not chemin.is_file():
        return {"disponible": False, "fichier": str(chemin),
                "raison": "fichier pas encore créé : lancer la chaîne avec --boite sur ce fichier"}
    try:
        base = sqlite3.connect(chemin.as_uri() + "?mode=ro", uri=True, timeout=1)
        try:
            compteurs = {nom: 0 for nom in STATUTS_BOITE.values()}
            for statut, nombre in base.execute("SELECT statut, COUNT(*) FROM messages GROUP BY statut"):
                compteurs[STATUTS_BOITE.get(statut, str(statut))] = nombre
            attente_par_genre = dict(base.execute(
                "SELECT genre, COUNT(*) FROM messages WHERE statut = 0 GROUP BY genre"))
            filtre = "WHERE genre = ?" if genre else ""
            lignes = base.execute(f"SELECT id, cree_le, genre, statut, corps FROM messages {filtre} ORDER BY id DESC LIMIT ?",
                                  ((genre,) if genre else ()) + (derniers,)).fetchall()
        finally:
            base.close()
    except sqlite3.Error as erreur:
        return {"disponible": False, "fichier": str(chemin), "raison": f"lecture impossible : {erreur}"}
    maintenant = time.time()
    return {"disponible": True, "fichier": str(chemin), "compteurs": compteurs,
            "en_attente_par_genre": attente_par_genre,
            "derniers": [{"id": i, "age_s": round(maintenant - cree_le, 1), "genre": genre,
                          "statut": STATUTS_BOITE.get(statut, str(statut)), "message": lire_corps(corps)}
                         for i, cree_le, genre, statut, corps in lignes]}


def lire_corps(corps):
    """Le message tel qu'il est gardé dans la boîte (texte JSON), ou le texte brut s'il est illisible."""
    try:
        return json.loads(corps)
    except (TypeError, json.JSONDecodeError):
        return corps


def resume_journal(message):
    """Le message pour la console, sans les 2 Ko de signature."""
    if "signature" in message:
        message = {**message, "signature": f"<{message['signature'].get('dimension')} nombres>"}
    return json.dumps(message, ensure_ascii=False)


def lire_messages(corps):
    """Accepte un objet JSON seul ou plusieurs objets, un par ligne (JSON Lines)."""
    texte = corps.decode("utf-8").strip()
    try:
        return [json.loads(texte)]
    except json.JSONDecodeError:
        return [json.loads(ligne) for ligne in texte.splitlines() if ligne.strip()]


class Gestionnaire(BaseHTTPRequestHandler):
    station = None
    registre = None  # registre des navires (registre.py), None avec --sans-registre
    boite = None  # chemin du fichier SQLite de la boîte d'envoi du drone (option --boite)

    def log_message(self, format, *args):
        pass  # on n'affiche que les messages reçus et les erreurs

    def _repondre(self, code, contenu, type_contenu="application/json; charset=utf-8", cors=False):
        if isinstance(contenu, (dict, list)):
            contenu = json.dumps(contenu, ensure_ascii=False)
        if isinstance(contenu, str):
            contenu = contenu.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", type_contenu)
        self.send_header("Content-Length", str(len(contenu)))
        if cors:
            self.send_header("Cache-Control", "no-store")
            self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(contenu)

    def do_POST(self):
        if self.path == "/reinitialiser":
            self.station.reinitialiser()
            print("historique vidé")
            return self._repondre(200, {"ok": True})
        if urlsplit(self.path).path == "/liaison":
            coupee = parse_qs(urlsplit(self.path).query).get("coupee", ["1"])[0] not in ("0", "non", "false")
            self.station.liaison_coupee = coupee
            print("liaison simulée : COUPÉE (les messages du drone sont refusés)" if coupee
                  else "liaison simulée : rétablie")
            return self._repondre(200, {"liaison_coupee": coupee}, cors=True)
        if urlsplit(self.path).path.startswith("/registre/"):
            return self._modifier_registre(urlsplit(self.path).path)
        if self.path != "/message":
            return self._repondre(404, {"erreur": "route inconnue"})
        if self.station.liaison_coupee:
            # Comme un réseau en panne pour le drone : pas d'accusé, la boîte d'envoi garde le message.
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            return self._repondre(503, {"erreur": "liaison coupée (simulation)"})

        corps = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            messages = lire_messages(corps)
        except (json.JSONDecodeError, UnicodeDecodeError) as erreur:
            print(f"refusé : JSON illisible ({erreur})")
            return self._repondre(400, {"erreur": f"JSON illisible : {erreur}"})

        # On vérifie tout avant d'ajouter quoi que ce soit : un lot est accepté ou refusé en entier.
        for numero, message in enumerate(messages):
            erreurs = verifier(message)
            if erreurs:
                print(f"refusé : {message} -> {'; '.join(erreurs)}")
                return self._repondre(400, {"erreur": "message hors contrat", "message": numero,
                                            "details": erreurs})
        for message in messages:
            if message["genre"] == "alerte" and self.registre is not None:
                # La station ajoute la fiche du registre au message, pour que la page l'affiche avec l'alerte.
                message = {**message, "registre": self.registre.enregistrer_alerte(message)}
            self.station.ajouter(message)
            print(f"reçu   : {resume_journal(message)}")
        return self._repondre(200, {"recus": len(messages)})

    def do_OPTIONS(self):
        # Demande préalable du navigateur quand la page vient d'un autre site que ce serveur.
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        chemin = urlsplit(self.path).path
        if chemin == "/flux":
            return self._flux()
        if chemin == "/messages":
            return self._messages_depuis(urlsplit(self.path).query)
        if chemin == "/registre" or chemin.startswith("/registre/"):
            return self._lire_registre(chemin)
        if chemin == "/boite":
            genre = parse_qs(urlsplit(self.path).query).get("genre", [""])[0]
            genre = genre if genre in ("alerte", "decision", "etat") else None
            return self._repondre(200, {**lire_boite(self.boite, genre=genre),
                                        "liaison_coupee": self.station.liaison_coupee}, cors=True)
        nom = "index.html" if chemin == "/" else chemin.lstrip("/")
        fichier = (PAGE / nom).resolve()
        if fichier.parent != PAGE or not fichier.is_file() or fichier.suffix not in TYPES_FICHIERS:
            return self._repondre(404, {"erreur": "fichier introuvable"})
        self._repondre(200, fichier.read_bytes(), TYPES_FICHIERS[fichier.suffix])

    def _lire_registre(self, chemin):
        if self.registre is None:
            return self._repondre(404, {"erreur": "serveur lancé sans registre"}, cors=True)
        if chemin == "/registre":
            return self._repondre(200, {"navires": self.registre.lister()}, cors=True)
        try:
            return self._repondre(200, self.registre.detail(int(chemin.split("/")[2])), cors=True)
        except (ValueError, IndexError):
            return self._repondre(404, {"erreur": "fiche inconnue"}, cors=True)
        except RefusRegistre as refus:
            return self._repondre(404, {"erreur": str(refus)}, cors=True)

    def _modifier_registre(self, chemin):
        """Changements faits par un contrôleur depuis la page. Corps : un objet JSON avec au moins "qui"."""
        if self.registre is None:
            return self._repondre(404, {"erreur": "serveur lancé sans registre"})
        morceaux = chemin.strip("/").split("/")
        try:
            numero = int(morceaux[1])
            corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if not isinstance(corps, dict):
                raise ValueError("objet JSON attendu")
        except (ValueError, IndexError, UnicodeDecodeError) as erreur:
            return self._repondre(400, {"erreur": f"requête illisible : {erreur}"})
        action = morceaux[2] if len(morceaux) > 2 else ""
        try:
            if action == "":
                changements = corps.get("changements")
                if not isinstance(changements, dict):
                    raise RefusRegistre("« changements » : objet attendu")
                fiche = self.registre.modifier(numero, changements, corps.get("qui"))
            elif action == "fusionner":
                avec = corps.get("avec")
                if not isinstance(avec, int) or isinstance(avec, bool):
                    raise RefusRegistre("« avec » : numéro de fiche attendu")
                fiche = self.registre.fusionner(numero, avec, corps.get("qui"))
            elif action == "detacher":
                observation = corps.get("observation")
                if not isinstance(observation, int) or isinstance(observation, bool):
                    raise RefusRegistre("« observation » : numéro d'observation attendu")
                fiche = self.registre.detacher(observation, corps.get("qui"))
            elif action == "supprimer":
                self.registre.supprimer(numero, corps.get("qui"))
                fiche = None
            else:
                return self._repondre(404, {"erreur": "route inconnue"})
        except RefusRegistre as refus:
            return self._repondre(400, {"erreur": str(refus)})
        print(f"registre : fiche n° {numero}, {action or 'modification'} par {corps.get('qui')}")
        return self._repondre(200, {"ok": True, "fiche": fiche})

    def _messages_depuis(self, requete):
        """Messages reçus à partir du numéro ?depuis=N. Sert à la page quand le flux en direct ne passe pas
        (un tunnel qui retient les réponses, par exemple) : elle redemande alors chaque seconde."""
        try:
            depuis = max(int(parse_qs(requete).get("depuis", ["0"])[0]), 0)
        except ValueError:
            depuis = 0
        with self.station.verrou:
            contenu = {"remises_a_zero": self.station.remises_a_zero, "total": len(self.station.messages),
                       "messages": self.station.messages[depuis:]}
        contenu = json.dumps(contenu, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(contenu)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(contenu)

    def _flux(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")  # page hébergée ailleurs (GitHub Pages)
        self.end_headers()

        historique, abonne = self.station.abonner()
        try:
            # À chaque (re)connexion, la page repart de zéro puis reçoit tout l'historique.
            self._evenement("reinit", None)
            for message in historique:
                self._evenement("message", message)
            while True:
                try:
                    self._evenement(*abonne.get(timeout=15))
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")  # détecte une page fermée
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        finally:
            self.station.desabonner(abonne)

    def _evenement(self, nom, donnees):
        texte = f"event: {nom}\ndata: {json.dumps(donnees, ensure_ascii=False)}\n\n"
        self.wfile.write(texte.encode("utf-8"))
        self.wfile.flush()


def adresse_locale():
    """Adresse de cette machine sur le réseau local, ou None sans réseau. Aucun paquet n'est envoyé."""
    prise = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        prise.connect(("192.0.2.1", 9))
        return prise.getsockname()[0]
    except OSError:
        return None
    finally:
        prise.close()


class ServeurDoublePile(ThreadingHTTPServer):
    """Écoute en IPv6 et en IPv4 : sinon « localhost » (résolu d'abord en ::1) perd 2 s par requête sous Windows."""

    address_family = socket.AF_INET6
    daemon_threads = True

    def server_bind(self):
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        super().server_bind()


def main():
    parser = argparse.ArgumentParser(description="Station sol : serveur et page opérateur.")
    parser.add_argument("--hote", default="::",
                        help="adresse d'écoute (par défaut toutes : joignable depuis le Pi sur le même réseau)")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--sans-journal", action="store_true",
                        help="ne pas enregistrer les messages reçus dans journaux/")
    parser.add_argument("--boite", metavar="FICHIER",
                        help="boîte d'envoi SQLite du drone à afficher sur la page (démonstration sur un seul "
                             "ordinateur : le même fichier que `python -m chaine --boite FICHIER`)")
    parser.add_argument("--registre", metavar="FICHIER", default=str(DOSSIER / "registre" / "registre.db"),
                        help="registre des navires (SQLite), par défaut registre/registre.db")
    parser.add_argument("--sans-registre", action="store_true", help="ne pas tenir de registre des navires")
    args = parser.parse_args()

    journal = None
    if not args.sans_journal:
        (DOSSIER / "journaux").mkdir(exist_ok=True)
        journal = DOSSIER / "journaux" / f"messages_{datetime.now():%Y-%m-%d_%H-%M-%S}.jsonl"

    Gestionnaire.station = Station(journal)
    Gestionnaire.boite = Path(args.boite).resolve() if args.boite else None
    Gestionnaire.registre = None if args.sans_registre else Registre(args.registre)
    if ":" in args.hote:
        serveur = ServeurDoublePile((args.hote, args.port), Gestionnaire)
    else:
        serveur = ThreadingHTTPServer((args.hote, args.port), Gestionnaire)
        serveur.daemon_threads = True
    print(f"Station sol : http://localhost:{args.port}  (Ctrl+C pour arrêter)")
    nom = socket.gethostname()
    nom = nom if nom.endswith(".local") else nom + ".local"
    print(f"Depuis le Pi ou un téléphone, sur le même réseau : http://{nom}:{args.port}")
    adresse = adresse_locale()
    if adresse:
        print(f"                                  ou, par son numéro : http://{adresse}:{args.port}")
    if journal:
        print(f"Journal     : {journal}")
    if Gestionnaire.boite:
        print(f"Boîte       : {Gestionnaire.boite} (lue en lecture seule)")
    if Gestionnaire.registre:
        print(f"Registre    : {Gestionnaire.registre.chemin}")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\narrêt")


if __name__ == "__main__":
    main()
