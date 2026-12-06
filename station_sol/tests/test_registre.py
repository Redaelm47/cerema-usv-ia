"""Registre des navires de la station sol. Lancer depuis station_sol : python -m unittest discover tests"""
import base64
import json
import math
import random
import struct
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from contrat import verifier  # noqa: E402
from registre import RefusRegistre, Registre, lire_signature  # noqa: E402

DIMENSION = 768


def normer(v):
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


def vecteur(graine):
    """Apparence d'un navire : en grande dimension, deux tirages sont presque orthogonaux (ressemblance ~0)."""
    tirage = random.Random(graine)
    return normer([tirage.gauss(0, 1) for _ in range(DIMENSION)])


def ressemblant(base, cible, graine):
    """Une vue dont la ressemblance avec `base` vaut `cible` (à l'arrondi float16 près)."""
    autre = vecteur(graine)
    produit = sum(a * b for a, b in zip(autre, base))
    autre = normer([a - produit * b for a, b in zip(autre, base)])
    return normer([cible * b + math.sqrt(1 - cible ** 2) * a for a, b in zip(autre, base)])


def champ_signature(v):
    return {"dimension": len(v), "vues": 3, "f16": base64.b64encode(struct.pack(f"<{len(v)}e", *v)).decode()}


def alerte(signature=None, immatriculation=None, complete=False, types=("chalutier",), id_piste=1):
    message = {"genre": "alerte", "t": 10.0, "id_piste": id_piste, "complete": complete, "types": list(types),
               "immatriculation": immatriculation, "confiance_immatriculation": 0.9 if immatriculation else None,
               "raison": "essai"}
    if signature is not None:
        message["signature"] = champ_signature(signature)
    return message


class TestRegistre(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.registre = Registre(Path(self.dossier.name) / "registre.db")
        self.a = vecteur(1)

    def tearDown(self):
        self.registre.fermer()
        self.dossier.cleanup()

    def ranger(self, *args, **kwargs):
        return self.registre.enregistrer_alerte(alerte(*args, **kwargs))

    # Signature et contrat

    def test_signature_lue_comme_envoyee(self):
        lu = lire_signature(champ_signature(self.a))
        self.assertEqual(len(lu), DIMENSION)
        self.assertGreater(sum(x * y for x, y in zip(self.a, lu)), 0.999)   # float16 : à peine arrondi

    def test_signature_mal_formee_refusee_par_le_contrat(self):
        message = alerte(self.a)
        message["signature"]["dimension"] = 10
        self.assertTrue(any("signature" in e for e in verifier(message)))
        self.assertEqual(verifier(alerte(self.a)), [])
        self.assertEqual(verifier(alerte()), [])   # le champ reste facultatif

    # Les trois niveaux

    def test_niveau_1_immatriculation_validee(self):
        premiere = self.ranger(self.a, "GV 123456", complete=True)
        suite = self.ranger(vecteur(9), "GV 123456", complete=True, id_piste=7)   # même numéro, autre angle
        self.assertEqual((premiere["rattachement"], suite["rattachement"]), ("creation", "immatriculation"))
        self.assertEqual(premiere["numero"], suite["numero"])
        fiche = self.registre.detail(suite["numero"])
        self.assertEqual((fiche["alertes"], fiche["nb_signatures"]), (2, 2))
        # L'apparence très différente est notée : erreur de lecture, ou deux navires au même numéro ?
        self.assertIn("apparence différente", [h["action"] for h in fiche["historique"]])

    def test_immatriculation_non_validee_ne_prouve_rien(self):
        self.ranger(self.a, "GV 123456", complete=True)
        partielle = self.ranger(vecteur(2), "GV 123456", complete=False)
        self.assertTrue(partielle["nouveau"])
        self.assertIsNone(partielle["immatriculation"])

    def test_niveau_2_ressemblance_sure_rattachee_automatiquement(self):
        premiere = self.ranger(self.a)
        revu = self.ranger(ressemblant(self.a, 0.93, 5), id_piste=8)
        self.assertEqual(revu["numero"], premiere["numero"])
        self.assertEqual(revu["rattachement"], "ressemblance")
        self.assertAlmostEqual(revu["ressemblance"], 0.93, delta=0.01)
        fiche = self.registre.detail(premiere["numero"])
        self.assertEqual((fiche["alertes"], fiche["rattachements_auto"]), (2, 1))
        self.assertIn("rattachement automatique", [h["action"] for h in fiche["historique"]])
        self.assertEqual(len(self.registre.lister()), 1)

    def test_niveau_3_ressemblance_probable_a_verifier(self):
        premiere = self.ranger(self.a)
        revu = self.ranger(ressemblant(self.a, 0.87, 5))
        self.assertNotEqual(revu["numero"], premiere["numero"])
        self.assertEqual((revu["rattachement"], revu["ressemble_a"]), ("creation", premiere["numero"]))
        loin = self.ranger(ressemblant(self.a, 0.6, 6))
        self.assertIsNone(loin["ressemble_a"])

    def test_sure_mais_sans_marge_a_verifier(self):
        # Deux fiches presque aussi ressemblantes l'une que l'autre : on ne choisit pas au hasard.
        b = ressemblant(self.a, 0.80, 3)
        self.ranger(self.a)
        self.ranger(b, types=("peche",))
        milieu = normer([x + y for x, y in zip(self.a, b)])   # ~0,95 avec les deux
        resultat = self.ranger(milieu, types=())
        self.assertEqual(resultat["rattachement"], "creation")
        self.assertIsNotNone(resultat["ressemble_a"])

    def test_types_incompatibles_jamais_rattaches(self):
        premiere = self.ranger(self.a, types=("chalutier",))
        autre = self.ranger(ressemblant(self.a, 0.95, 5), types=("voilier",))
        self.assertNotEqual(autre["numero"], premiere["numero"])
        self.assertIsNone(autre["ressemble_a"])

    def test_autre_immatriculation_jamais_rattachee(self):
        premiere = self.ranger(self.a, "GV 1", complete=True)
        autre = self.ranger(ressemblant(self.a, 0.95, 5), "GV 2", complete=True)
        self.assertNotEqual(autre["numero"], premiere["numero"])

    def test_immatriculation_lue_plus_tard_complete_la_fiche(self):
        premiere = self.ranger(self.a)                                       # vu de loin, rien lu
        lue = self.ranger(ressemblant(self.a, 0.94, 5), "GV 777", complete=True)  # revu de près, lu
        self.assertEqual(lue["numero"], premiere["numero"])
        self.assertEqual(lue["immatriculation"], "GV 777")
        suite = self.ranger(vecteur(12), "GV 777", complete=True)            # ensuite, l'immatriculation suffit
        self.assertEqual(suite["numero"], premiere["numero"])

    # Détacher un rattachement faux

    def test_detacher(self):
        premiere = self.ranger(self.a)
        revu = self.ranger(ressemblant(self.a, 0.94, 5), "GV 777", complete=True)
        fiche = self.registre.detacher(revu["observation"], "Claire")
        self.assertNotEqual(fiche["numero"], premiere["numero"])
        self.assertEqual(fiche["immatriculation"], "GV 777")   # l'immatriculation part avec son observation
        self.assertEqual(fiche["nb_signatures"], 1)
        ancienne = self.registre.detail(premiere["numero"])
        self.assertEqual((ancienne["immatriculation"], ancienne["alertes"], ancienne["nb_signatures"]), (None, 1, 1))
        self.assertIn("détachement", [h["action"] for h in ancienne["historique"]])
        with self.assertRaises(RefusRegistre):   # déjà détachée
            self.registre.detacher(revu["observation"], "Claire")
        with self.assertRaises(RefusRegistre):   # une création ne se détache pas
            self.registre.detacher(premiere["observation"], "Claire")

    # Contrôleurs

    def test_les_controleurs_completent_la_fiche_et_l_historique_le_garde(self):
        n = self.ranger(self.a)["numero"]
        fiche = self.registre.modifier(n, {"nom": "Ar Vag", "statut": "a_surveiller", "notes": "vu deux fois"},
                                       "Claire")
        self.assertEqual((fiche["nom"], fiche["statut"], fiche["modifie_par"]), ("Ar Vag", "a_surveiller", "Claire"))
        actions = [h["action"] for h in self.registre.detail(n)["historique"]]
        self.assertIn("modification : statut", actions)
        self.assertIn("création", actions)
        self.registre.modifier(n, {"immatriculation": "gv 654321"}, "Claire")
        suite = self.ranger(vecteur(30), "GV 654321", complete=True)
        self.assertEqual((suite["numero"], suite["statut"]), (n, "a_surveiller"))

    def test_changements_refuses(self):
        a = self.ranger(self.a, "GV 1", complete=True)["numero"]
        b = self.ranger(vecteur(2))["numero"]
        with self.assertRaises(RefusRegistre):
            self.registre.modifier(b, {"immatriculation": "GV 1"}, "Claire")   # déjà la fiche a
        with self.assertRaises(RefusRegistre):
            self.registre.modifier(b, {"statut": "pirate"}, "Claire")
        with self.assertRaises(RefusRegistre):
            self.registre.modifier(b, {"alertes": 0}, "Claire")
        with self.assertRaises(RefusRegistre):
            self.registre.modifier(b, {"nom": "x"}, "  ")                      # contrôleur anonyme
        with self.assertRaises(RefusRegistre):
            self.registre.modifier(999, {"nom": "x"}, "Claire")
        self.assertEqual(self.registre.detail(a)["immatriculation"], "GV 1")

    def test_fusion_confirmee_par_le_controleur(self):
        a = self.ranger(self.a, "GV 1", complete=True)["numero"]
        b = self.ranger(ressemblant(self.a, 0.87, 5))["numero"]   # probable : fiche à vérifier
        self.registre.modifier(b, {"nom": "Ar Vag", "statut": "en_infraction"}, "Claire")
        fiche = self.registre.fusionner(a, b, "Claire")
        self.assertEqual((fiche["nom"], fiche["statut"], fiche["alertes"]), ("Ar Vag", "en_infraction", 2))
        self.assertEqual(fiche["nb_signatures"], 2)
        self.assertEqual([f["numero"] for f in self.registre.lister()], [a])
        detail = self.registre.detail(a)
        self.assertIn("fusion", [h["action"] for h in detail["historique"]])
        self.assertEqual(len(detail["observations"]), 2)

    def test_fusion_refusee_si_les_immatriculations_different(self):
        a = self.ranger(self.a, "GV 1", complete=True)["numero"]
        b = self.ranger(vecteur(2), "GV 2", complete=True)["numero"]
        with self.assertRaises(RefusRegistre):
            self.registre.fusionner(a, b, "Claire")
        with self.assertRaises(RefusRegistre):
            self.registre.fusionner(a, a, "Claire")

    def test_suppression(self):
        a = self.ranger(self.a)["numero"]
        b = self.ranger(ressemblant(self.a, 0.87, 5))["numero"]
        self.registre.supprimer(a, "Claire")
        self.assertEqual([f["numero"] for f in self.registre.lister()], [b])
        self.assertIsNone(self.registre.detail(b)["ressemble_a"])   # plus de lien vers une fiche disparue
        with self.assertRaises(RefusRegistre):
            self.registre.detail(a)

    def test_toutes_les_signatures_gardees(self):
        n = None
        for i in range(20):
            n = self.ranger(vecteur(100 + i), "GV 1", complete=True)["numero"]
        self.assertEqual(self.registre.detail(n)["nb_signatures"], 20)

    def test_ancien_registre_sans_observations_relu(self):
        chemin = Path(self.dossier.name) / "ancien.db"
        import sqlite3
        base = sqlite3.connect(chemin)
        base.executescript("CREATE TABLE signatures (id INTEGER PRIMARY KEY AUTOINCREMENT, navire INTEGER NOT NULL, "
                           "dimension INTEGER NOT NULL, vecteur BLOB NOT NULL, recue_le TEXT NOT NULL);")
        base.close()
        ancien = Registre(chemin)
        self.assertEqual(ancien.enregistrer_alerte(alerte(self.a))["numero"], 1)
        ancien.fermer()


class TestServeur(unittest.TestCase):
    """Les routes du registre, sur un vrai serveur local."""

    def setUp(self):
        import serveur
        self.dossier = tempfile.TemporaryDirectory()
        serveur.Gestionnaire.station = serveur.Station(None)
        serveur.Gestionnaire.registre = Registre(Path(self.dossier.name) / "registre.db")
        serveur.Gestionnaire.boite = None
        self.serveur = ThreadingHTTPServer(("127.0.0.1", 0), serveur.Gestionnaire)
        self.adresse = f"http://127.0.0.1:{self.serveur.server_address[1]}"
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()
        self.gestionnaire = serveur.Gestionnaire

    def tearDown(self):
        self.serveur.shutdown()
        self.serveur.server_close()
        self.gestionnaire.registre.fermer()
        self.dossier.cleanup()

    def appeler(self, chemin, corps=None):
        donnees = None if corps is None else json.dumps(corps).encode()
        requete = urllib.request.Request(self.adresse + chemin, data=donnees, method="POST" if donnees else "GET",
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(requete, timeout=5) as reponse:
                return reponse.status, json.loads(reponse.read())
        except urllib.error.HTTPError as erreur:
            return erreur.code, json.loads(erreur.read())

    def test_alerte_rangee_dans_le_registre_et_modifiable(self):
        a = vecteur(1)
        code, _ = self.appeler("/message", alerte(a, "GV 1", complete=True))
        self.assertEqual(code, 200)
        self.assertEqual(self.gestionnaire.station.messages[-1]["registre"]["numero"], 1)
        self.appeler("/message", alerte(ressemblant(a, 0.95, 5)))
        revu = self.gestionnaire.station.messages[-1]["registre"]
        self.assertEqual((revu["numero"], revu["rattachement"]), (1, "ressemblance"))
        code, liste = self.appeler("/registre")
        self.assertEqual((code, len(liste["navires"])), (200, 1))
        code, reponse = self.appeler("/registre/1", {"qui": "Claire", "changements": {"statut": "connu"}})
        self.assertEqual((code, reponse["fiche"]["statut"]), (200, "connu"))
        code, reponse = self.appeler("/registre/1", {"changements": {"statut": "connu"}})
        self.assertEqual(code, 400)   # sans nom de contrôleur
        code, reponse = self.appeler("/registre/1/detacher", {"qui": "Claire", "observation": revu["observation"]})
        self.assertEqual((code, reponse["fiche"]["numero"]), (200, 2))
        code, detail = self.appeler("/registre/1")
        self.assertEqual(detail["historique"][0]["qui"], "Claire")
        code, _ = self.appeler("/registre/1/supprimer", {"qui": "Claire"})
        self.assertEqual(code, 200)
        self.assertEqual(self.appeler("/registre/1")[0], 404)


if __name__ == "__main__":
    unittest.main()
