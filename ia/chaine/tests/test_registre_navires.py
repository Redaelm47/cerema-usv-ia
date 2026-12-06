"""Signature jointe aux alertes pour le registre de la station sol, et retour du registre dans la mémoire du drone."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from chaine.outils.registre_vers_memoire import lire_registre, memoire_depuis_registre
from chaine.reidentification import SUR, MemoireNavires, lire_signature_message, signature_message

from . import test_reidentification as reid
from .test_reidentification import derouler, navire, vue

STATION = Path(__file__).resolve().parents[3] / "station_sol"


def module_station(nom):
    """Module de la station sol (bibliothèque standard), chargé comme le serveur le fait."""
    if str(STATION) not in sys.path:
        sys.path.insert(0, str(STATION))
    spec = importlib.util.spec_from_file_location(nom, STATION / f"{nom}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestSignatureMessage(unittest.TestCase):
    def test_aller_retour(self):
        vues = np.stack([vue(navire()) for _ in range(3)])
        champ = signature_message(vues)
        self.assertEqual((champ["dimension"], champ["vues"]), (768, 3))
        self.assertLess(len(champ["f16"]), 2100)   # 2 Ko de texte
        moyenne = vues.mean(axis=0)
        moyenne /= np.linalg.norm(moyenne)
        self.assertGreater(float(lire_signature_message(champ) @ moyenne), 0.999)

    def test_aucune_vue(self):
        self.assertIsNone(signature_message(None))
        self.assertIsNone(signature_message(np.zeros((0, 768), np.float32)))


@unittest.skipUnless(STATION.exists(), "station_sol absente")
class TestRegistreDeBoutEnBout(unittest.TestCase):
    def test_alerte_signee_rangee_puis_reconnue_a_la_mission_suivante(self):
        contrat, registre = module_station("contrat"), module_station("registre")
        a = navire()
        # Mission 1 : le drone alerte, la station range le navire et le contrôleur le nomme.
        chaine = reid.TestChaineAvecReid().chaine({1: a})
        derouler(chaine, 0.0, 2.0, (1, 700))
        alerte = chaine.alertes[-1]
        self.assertIn("signature", alerte)
        self.assertEqual(contrat.verifier(alerte), [])
        with tempfile.TemporaryDirectory() as dossier:
            base = registre.Registre(Path(dossier) / "registre.db")
            numero = base.enregistrer_alerte(alerte)["numero"]
            base.modifier(numero, {"nom": "Ar Vag", "statut": "a_surveiller"}, "Claire")
            base.fermer()
            # Avant la mission 2 : le registre est recopié sur le drone.
            memoire = memoire_depuis_registre(lire_registre(Path(dossier) / "registre.db"))
            memoire.sauver(Path(dossier) / "memoire")
            relue = MemoireNavires.charger(Path(dossier) / "memoire")
        self.assertEqual(list(relue.navires), [numero])
        self.assertEqual(relue.navires[numero].noms, {"AR VAG": 1})
        # Mission 2 : le même navire, revu de loin sans lecture, est reconnu grâce au registre.
        chaine = reid.TestChaineAvecReid().chaine({5: a})
        chaine.reid = relue
        derouler(chaine, 20.0, 22.0, (5, 100))
        self.assertEqual(chaine.alertes[-1]["deja_vu"]["niveau"], SUR)
        self.assertEqual(chaine.alertes[-1]["deja_vu"]["immatriculation"], "GV 111111")

    def test_fiche_sans_signature_ni_immatriculation_pas_recopiee(self):
        fiches = [{"id": 1, "immatriculation": None, "types": "[]", "nom": "", "signatures": []},
                  {"id": 2, "immatriculation": "GV 2", "types": '["chalutier"]', "nom": "", "signatures": []}]
        memoire = memoire_depuis_registre(fiches)
        self.assertEqual(list(memoire.navires), [2])
        self.assertEqual(memoire._prochain, 3)


class TestPatrouilleCoupee(unittest.TestCase):
    def test_memoire_ecrite_des_la_premiere_alerte(self):
        """Patrouille coupée net (batterie, plantage) après une alerte : la mémoire est déjà sur le disque."""
        a = navire()
        chaine = reid.TestChaineAvecReid().chaine({1: a})
        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "memoire"
            chaine.sauver_reid = lambda: chaine.reid.sauver(chemin)
            derouler(chaine, 0.0, 2.0, (1, 700))            # une alerte, pas de clôture de mission
            self.assertTrue(chaine.alertes)
            relue = MemoireNavires.charger(chemin)
            self.assertEqual([n.immatriculation for n in relue.navires.values()], ["GV 111111"])
            self.assertFalse(list(Path(dossier).glob("*.tmp")))   # pas de fichier provisoire laissé

    def test_ecriture_impossible_la_mission_continue(self):
        def disque_plein():
            raise OSError("disque plein")
        chaine = reid.TestChaineAvecReid().chaine({1: navire()})
        chaine.sauver_reid = disque_plein
        derouler(chaine, 0.0, 2.0, (1, 700))
        self.assertTrue(chaine.alertes)
        self.assertTrue(any("non écrite" in str(l.get("raison", "")) for l in chaine.journal.lignes))


if __name__ == "__main__":
    unittest.main()
