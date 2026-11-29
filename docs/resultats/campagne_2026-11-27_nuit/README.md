# Campagne de nuit du 27/11/2026

La chaîne de vision du drone (`ia/suivi`, `ia/chaine`) a tourné sur des épisodes tirés au hasard dans le simulateur 3D (`ia/simulateur`, mode campagne), sur le cluster de l'école. Chaque épisode dure 180 s simulées, avec 0 à 3 navires, une météo parmi 8 et une heure, un vent et une houle tirés au hasard. Les mesures sont faites contre la vérité terrain du simulateur.

**1969 épisodes, 98,45 h simulées.**

| | |
|---|---|
| Matériel | 3 RTX 3080, 2 instances par GPU (6 tâches), rendu WebGL sur le GPU (ANGLE, vérifié) |
| Durée | 27/11/2026, de 0 h 52 à 6 h 35 (arrêt propre à heure fixe), environ 17 h simulées par heure au total |
| Code | `main` 00cbc6a (PR #7) et `ia/simulateur/campagne/` au commit 3ee1576 (PR #10) |
| Chaîne | détecteur `best4_2` sur GPU, détection sûre à 55 %, 5 détections sûres d'affilée avant les experts, expert type DINOv2 |
| Graines | tâche k : 1000 k + n ; tâche kb : 1000 k + 500 + n (k = 1, 2, 3) |

## Résultats

| épisodes | heures simulées | navires détectés | navires alertés | plaques lues | lectures fausses | alertes sur hallucination / h | approches sur hallucination / h | alertes en double | précision des boîtes | rappel des boîtes |
|---|---|---|---|---|---|---|---|---|---|---|
| 1969 | 98,45 | 39 % | 32 % | 6 % | 14 | 5,0 | 3,1 | 1093 | 22 % | 30 % |

Le détail par météo et par nombre de navires est dans [`bilan/bilan.md`](bilan/bilan.md). L'analyse des problèmes, du plus grave au moins grave, est dans [`PROBLEMES.md`](PROBLEMES.md). En résumé :

1. **Les navires lointains ne sont pas détectés.** 1 % des navires de 20 à 50 px, 15 % de 50 à 150 px, 74 % au-delà de 150 px. Délai médian avant la détection : 7,4 s.
2. **Trop d'hallucinations.** 75 % des pistes sont hallucinées, surtout sur les crêtes de vagues. Elles donnent 5,0 alertes fausses par heure (2,1 sur mer vide), et 25 % des approches partent vers une hallucination.
3. **Alertes en double et presque jamais complètes.** 1093 alertes en double sur 2168, et 52 alertes complètes (2,4 %).
4. **Plaques presque jamais lues.** 42 lues sur 760 (6 %), 14 lectures fausses.
5. **Mauvais temps.** Par grain et par pluie, 10 à 20 % des navires sont détectés.

**Réserve :** on ne sait pas encore quelle part vient de la chaîne et quelle part vient du simulateur. `best4_2` a été entraîné sur de vraies images ; des navires lointains ou des crêtes de vagues mal rendus peuvent fausser les points 1 et 2.

![Taux par météo](bilan/taux_par_meteo.png)

![Hallucinations par météo](bilan/hallucinations_par_meteo.png)

![Distance de détection](bilan/distance_detection.png)

![Délai avant l'alerte](bilan/delai_alerte.png)

## Corrigé depuis, pas encore mesuré sur une campagne

| PR | Correction | Point visé |
|---|---|---|
| #8 | Suivi tolérant au tangage de la caméra : moins de changements de numéro (104 à 16 sur la démo) ; approche abandonnée sur la largeur lissée, plus sur une seule boîte | 3 (doublons, alertes partielles) |
| #9 | Une immatriculation déjà signalée n'est plus renvoyée pendant 10 minutes, même sous un autre numéro de piste | 3 (doublons) |
| #11 | Une boîte qui couvre plus de 40 % de l'image n'ouvre plus de piste ; les images rejetées par le filtre qualité ne consomment plus les avis de l'expert type | 2 (hallucinations) |

Une nouvelle campagne avec le code actuel de `main` dira ce que ces corrections changent.

## Fichiers

| | |
|---|---|
| [`bilan/`](bilan) | sortie de `ia/simulateur/bridge/bilan.py` : `bilan.md`, `episodes.csv` (une ligne par épisode), 4 graphes |
| `tache_*/episodes.jsonl` | une ligne par épisode : scénario (graine, zone, météo, navires) et mesures |
| `tache_*/lancement.json` | paramètres de la tâche, commit, nœud, rendu WebGL, raison de l'arrêt |
| `tache_*/passerelle.log` | sortie de la passerelle de la chaîne pendant la tâche |
| `tache_*/derniere_image.jpg` | dernière image vue par la chaîne |
| [`PROBLEMES.md`](PROBLEMES.md) | analyse de la campagne et problèmes d'outillage, écrite sur le cluster |

Les journaux détaillés de chaque épisode (`tache_*/journaux/`, 4000 fichiers, 57 Mo) sont trop lourds pour le dépôt. Ils sont joints à la publication [`resultats-campagne-2026-11-27`](https://github.com/Redaelm47/cerema-usv-ia/releases/tag/resultats-campagne-2026-11-27).

Pas de `bilan.json` : la passerelle ne l'écrit qu'à la fin d'une campagne, et celle-ci a été arrêtée à 6 h 35, avant les 400 épisodes prévus par tâche. Les `episodes.jsonl` sont complets.

Les chemins du cluster sont abrégés en `~/` dans ces fichiers.

### Essais préparatoires

Juste avant la campagne, sur le cluster, avec le commit b530b88 ([`essais_preparatoires/`](essais_preparatoires)) :

- `essai_0045_mode_normal` : la chaîne en mode normal (temps réel) pendant 120 s, pour mesurer le débit hors campagne (0,6 img/s relevé, chiffre peu fiable, voir `PROBLEMES.md`) ;
- `essai_0048_campagne_courte` : une campagne de 2 épisodes de 60 s, pour vérifier la chaîne complète sur le nœud (`bilan.json` : 0,033 h simulée en 59 s, `best4_2` sur `cuda:0`).

## Refaire

Le bilan, depuis la racine du dépôt :

```bash
python3 ia/simulateur/bridge/bilan.py docs/resultats/campagne_2026-11-27_nuit/tache_* --sortie /tmp/bilan
```

Une campagne : voir [`ia/simulateur/campagne/README.md`](../../../ia/simulateur/campagne/README.md) (cluster Slurm) et la section « Mode campagne » du [README du simulateur](../../../ia/simulateur/README.md).
