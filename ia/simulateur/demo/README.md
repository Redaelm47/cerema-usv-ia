# Démo du tuteur

La chaîne IA du dépôt (`ia/suivi`, `ia/chaine`) pilote le drone du simulateur sur le scénario `demo-tuteur` (`public/scenarios/demo-tuteur.json`). Le drone patrouille devant Le Dellec, cap au sud. Vers 6 s, il vire vers l'ouest et découvre un petit chalutier breton à 150 m (12 m, BR 521347). La chaîne le détecte, le confirme, devine son type et s'en approche. Elle lit ensuite la plaque et envoie l'alerte complète à la station sol vers 40 s, puis le drone reprend sa route.

À l'écran :

- le panneau « Chaîne IA », en haut à gauche, allume les étapes une à une : détecté, confirmé (1 à 5 détections sûres), type, approche (distance), lecture, alerte envoyée ;
- la carte « Navire identifié » affiche la plaque en grand, puis part vers la station sol ;
- les boîtes bleues montrent ce que voit la chaîne.

L'œil en haut à droite (touche H) masque l'interface ; le panneau et la carte restent visibles.

## Lancer

| Fichier | Rôle |
|---|---|
| `lancer_demo.command` | simulateur (Vite, port 5180), chaîne IA (passerelle `bridge/chaine_cerema.py`), page ouverte dans Chrome. Double-clic sur macOS |
| `verifier_demo.sh` | la même démo sans écran (Chrome sans écran), captures et bilan en une ligne |
| `capture_cdp.py` | capture d'écran de la page sans écran, pour `verifier_demo.sh` |

Une fois :

```bash
cd ia/simulateur && npm install
```

Il faut aussi un Python avec les paquets de la chaîne (`ia/chaine/requirements.txt`, `ultralytics`) et `websockets`. Le lanceur prend `$PYTHON`, sinon `.venv/bin/python` à la racine du dépôt, sinon `python3`.

Ensuite : double-clic sur `lancer_demo.command`, ou dans un terminal :

```bash
ia/simulateur/demo/lancer_demo.command
```

- **Arrêter :** fermer la fenêtre du terminal (ou Ctrl+C), puis l'onglet du navigateur.
- **Rejouer :** arrêter puis relancer. Ne pas recharger la page : la chaîne garderait l'essai précédent (pistes et horloge).
- Le port de la chaîne change à chaque lancement (8790 à 8799) : un ancien onglet resté ouvert se reconnecte tout seul, mais il ne peut plus envoyer ses images à la nouvelle chaîne. Il continue pourtant de calculer : le fermer.
- Une ancienne démo de ce dépôt restée ouverte est arrêtée au lancement suivant.
- Garder la page au premier plan : un onglet caché est ralenti environ dix fois par le navigateur.

## Vérifier

```bash
ia/simulateur/demo/verifier_demo.sh essai "4 11"     # captures à 4 et 11 s
APRES=40 ia/simulateur/demo/verifier_demo.sh         # continuer 40 s après l'alerte, pour voir les doublons
```

Le script ne démarre pas sous 40 % de mémoire libre et coupe tout sous 30 %. Sur un MacBook Air de 16 Go, deux simulateurs ouverts en même temps ont saturé la mémoire. Une seule démo à la fois, donc.

Résultat attendu, par exemple :

```
essai : alerte complète ; première décision à 6.6 s ; approches à [8.7] ; alertes [(40.3, 'complète', 'BR 521347', 'immatriculation lue')] ; doublons évités à [42.9] ; mémoire libre minimale 52 %
```

Les essais et leurs résultats sont dans [`docs/resultats/demo_tuteur/`](../../../docs/resultats/demo_tuteur/).
