"""Collecte d'empreintes pour la ré-identification : plusieurs vues dès 48 px, hors de la file des experts."""
import unittest

import numpy as np

from chaine.chaine import Chaine
from chaine.experts import ExpertApprocheFactice, ExpertOCRFactice, Resultat
from chaine.reglages import Reglages
from chaine.reidentification import MemoireNavires, lire_signature_message

from .outils import observations
from .test_reidentification import navire, vue

IMAGE = np.zeros((1080, 1920, 3), np.uint8)   # la collecte ne regarde que s'il y a une image


class ExpertTypeEmpreinte:
    """Expert type factice : rend le type (comme d'habitude) et sait donner l'empreinte seule."""
    nom = "type"

    def __init__(self, apparences):
        self.apparences = apparences
        self.empreintes = []   # pistes pour lesquelles une empreinte a été calculée, dans l'ordre

    def lancer(self, fiche, image):
        return Resultat(True, {"types": ["peche"], "confiance": 0.9,
                               "signature": vue(self.apparences[fiche.id_piste]), "largeur_recadrage": fiche.largeur_px})

    def empreinte(self, fiche, image):
        self.empreintes.append(fiche.id_piste)
        return {"signature": vue(self.apparences[fiche.id_piste]), "largeur_recadrage": fiche.largeur_px}


def chaine_avec(apparences, reid=True, reglages=None):
    reglages = reglages or Reglages()
    expert = ExpertTypeEmpreinte(apparences)
    chaine = Chaine([expert, ExpertOCRFactice(reglages, "GV 111111"), ExpertApprocheFactice()], reglages,
                    reid=MemoireNavires() if reid else None)
    return chaine, expert


def derouler(chaine, debut, fin, *pistes, pas=0.1, image=IMAGE):
    t = debut
    while t < fin - 1e-9:
        chaine.pas(observations(round(t, 2), *pistes), image)
        t += pas
    return round(t, 2)


class TestCollecte(unittest.TestCase):
    def test_quatre_vues_des_48_px_espacees_d_une_demi_seconde(self):
        chaine, expert = chaine_avec({1: navire()})
        derouler(chaine, 0.0, 3.0, (1, 50))   # trop petit pour l'expert type (64 px), assez pour l'empreinte
        self.assertEqual(expert.empreintes, [1, 1, 1, 1])
        self.assertEqual(len(chaine.reid.signatures(1)), 4)

    def test_espacement(self):
        chaine, expert = chaine_avec({1: navire()})
        derouler(chaine, 0.0, 1.0, (1, 50))
        self.assertLessEqual(len(expert.empreintes), 2)   # confirmée vers 0,2 s, puis une vue par 0,5 s

    def test_trop_petit(self):
        chaine, expert = chaine_avec({1: navire()})
        derouler(chaine, 0.0, 3.0, (1, 40))
        self.assertEqual(expert.empreintes, [])

    def test_une_empreinte_par_image_au_plus(self):
        chaine, expert = chaine_avec({1: navire(), 2: navire(), 3: navire()})
        t = 0.0
        while t < 3.0:
            avant = len(expert.empreintes)
            chaine.pas(observations(round(t, 2), (1, 50), (2, 50), (3, 50)), IMAGE)
            self.assertLessEqual(len(expert.empreintes) - avant, 1)
            t += 0.1
        self.assertEqual(sorted(set(expert.empreintes)), [1, 2, 3])   # chacune a son tour

    def test_sans_reid_ou_sans_image_rien(self):
        chaine, expert = chaine_avec({1: navire()}, reid=False)
        derouler(chaine, 0.0, 3.0, (1, 50))
        self.assertEqual(expert.empreintes, [])
        chaine, expert = chaine_avec({1: navire()})
        derouler(chaine, 0.0, 3.0, (1, 50), image=None)
        self.assertEqual(expert.empreintes, [])

    def test_piste_perdue_part_avec_la_moyenne_de_ses_vues(self):
        """Le cas de l'étude : une piste qui se perd avant l'expert type part quand même avec une empreinte fiable."""
        a = navire()
        chaine, _ = chaine_avec({1: a})
        t = derouler(chaine, 0.0, 2.5, (1, 50))
        derouler(chaine, t, t + 8.0)          # plus d'observation : la piste se perd, alerte partielle
        alerte = chaine.alertes[-1]
        self.assertEqual(alerte["raison"], "piste perdue")
        self.assertEqual(alerte["signature"]["vues"], 4)
        moyenne = lire_signature_message(alerte["signature"])
        self.assertGreater(float(moyenne @ a), float(np.median([vue(a) @ a for _ in range(20)])))   # moins bruitée


if __name__ == "__main__":
    unittest.main()
