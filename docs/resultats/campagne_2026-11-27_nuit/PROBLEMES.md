# Problèmes relevés par la campagne de nuit du 27/11/2026

Écrit par la session du cluster Minos, pour l'agent qui reprend sur le Mac. Constat seulement : rien n'a été corrigé.

## La campagne

- Job Slurm 84291 : 3 RTX 3080 (Mee_Global_GPU), 2 instances par GPU, de 0 h 52 à 6 h 35 (arrêt propre à heure fixe).
- Code : `main` 00cbc6a (PR #7) + `ia/simulateur/campagne/` de la branche `ia/simulateur-cluster` (commit 3ee1576, poussée, pas fusionnée).
- Détecteur `best4_2` sur `cuda:0` (torch 2.14.1+cu126), expert type DINOv2, rendu WebGL sur la RTX 3080 (ANGLE, vérifié, pas SwiftShader).
- **1969 épisodes de 180 s, 98,45 h simulées.** Graines : tâche k = 1000 k + n, tâche kb = 1000 k + 500 + n (k = 1, 2, 3).
- Débit : ~2,9 h simulées par heure et par instance, ~5,7 h par heure de GPU, ~17 h/h au total. Pour 1000 h : ~59 h sur 3 GPU, ~22 h sur 8 GPU.

## Où sont les données

`gdrive:Minos/cerema-usv-ia/campagnes/2026-11-27_nuit/`

- `tache_1`, `tache_1b`, `tache_2`, `tache_2b`, `tache_3`, `tache_3b` : `episodes.jsonl` (une ligne par épisode), `journaux/`, `lancement.json` (paramètres, commit, nœud, rendu WebGL, raison de l'arrêt), `passerelle.log`, `navigateur.log`, `derniere_image.jpg`.
- `bilan/` : sortie de `bridge/bilan.py` (`bilan.md`, `episodes.csv`, 4 graphes).
- Pas de `bilan.json` : la passerelle ne l'écrit qu'au message `campagne_fin`, et la campagne a été coupée à 6 h 35 avant la fin des 400 épisodes prévus. Les `episodes.jsonl` sont complets.

## Problèmes de la chaîne IA, du plus grave au moins grave

Sur 1807 navires vus par la caméra.

### 1. Les navires lointains ne sont pas détectés (39 % détectés en tout)

| Largeur maximale du navire dans l'image | Navires | Détectés |
|---|---|---|
| 20 à 50 px | 392 | 1 % |
| 50 à 150 px | 587 | 15 % |
| plus de 150 px | 828 | 74 % |

| Distance minimale au drone | Navires | Détectés |
|---|---|---|
| moins de 200 m | 683 | 64 % |
| 200 à 500 m | 602 | 33 % |
| 500 m à 1 km | 395 | 16 % |
| 1 à 3 km | 127 | 4 % |

Délai médian entre la première apparition d'un navire et sa détection : 7,4 s ; avant l'alerte : 25,1 s.

### 2. Trop d'hallucinations, qui déclenchent alertes et approches

- 22 145 pistes, dont **16 550 hallucinées (75 %)**, surtout sur les crêtes de vagues (déjà signalé dans `AGENTS.md` pour le bord de l'image).
- 955 pistes hallucinées passent la confirmation (5 détections sûres d'affilée).
- **489 alertes sur hallucination, soit 5,0 par heure** ; 2,1 par heure sur mer vide (428 épisodes sans navire).
- **306 approches sur 1249 (25 %) partent vers une hallucination** : le drone quitte sa route pour rien.
- Pire par beau temps : Nuageux 10,0 alertes fausses / h, Clair 7,2 / h ; moins par Couvert 1,2 / h et Grain 0,6 / h.

### 3. Alertes en double et presque jamais complètes

- 2168 alertes, dont **1093 en double** (même navire).
- **52 alertes complètes (2,4 %).**

### 4. Plaques presque jamais lues

- 760 plaques à lire, **42 lues (6 %)**, 14 lectures fausses.
- Incohérence à vérifier dans `bridge/campagne.py` : 53 `lectures_justes` pour 42 `plaques_lues` (le compteur compte sans doute plusieurs lectures par plaque).

### 5. Mauvais temps

| Météo | Navires détectés | Navires alertés | Plaques lues |
|---|---|---|---|
| Grain | 10 % | 7 % | 2 % |
| Pluie | 20 % | 12 % | 0 % |
| Couchant (contre-jour) | 31 % | 27 % | 6 % |
| Nuageux | 49 % | 39 % | 7 % |
| Brume | 47 % | 42 % | 5 % |

Le détail par météo et par nombre de navires est dans `bilan/bilan.md`.

## Réserve importante

On ne sait pas encore quelle part vient de la chaîne et quelle part vient du simulateur. `best4_2` a été entraîné sur de vraies images : des navires lointains ou des crêtes de vagues mal rendus par le simulateur peuvent fausser les points 1 et 2. Pour trancher : comparer avec des images réelles aux mêmes distances, ou regarder les `journaux/` et `derniere_image.jpg` des épisodes concernés.

## Problèmes d'outillage (lancement sur le cluster)

- **Copies partielles sur le Drive :** toutes les 10 min, rclone échoue sur les journaux en cours d'écriture (« md5 hashes differ »). Sans gravité : les `episodes.jsonl` arrivent, et la copie finale, faite après l'arrêt, est complète. Correction possible : copier un instantané du dossier, ou exclure `journaux/` des copies partielles.
- **« FAILED » dans Slurm :** `lancer.py` sort avec le code 2 à l'heure d'arrêt (`--arret-a`), donc Slurm affiche FAILED alors que l'arrêt est voulu.
- **torch :** la 2.15 n'existe pas en cu126 ; celle de PyPI (cu132) demande un pilote ≥ 580, alors que les nœuds RTX 3080 ont le 550. Installé : torch 2.14.1+cu126 dans `venv_chaine`.
- **Mode normal (étape 2) :** 0,6 img/s relevé, mais le compteur de la passerelle part de son démarrage, temps de chargement compris, sur un seul relevé de 2 min : chiffre peu fiable, non revérifié.
- **GPU peu chargé :** une instance seule occupe la RTX 3080 à environ 10 %. Deux instances par GPU ne se ralentissent pas ; on peut sans doute en mettre plus (non essayé).

## Relancer une campagne sur le cluster

```bash
cd ~/projets/cerema-usv-ia
CAMPAGNE=<nom> EPISODES=400 DUREE=180 PAR_GPU=2 ARRET_A=06:35 \
  sbatch --array=1-3 --cpus-per-task=4 --mem=20G --time=05:50:00 ia/simulateur/campagne/campagne.sbatch
```

Détails dans `ia/simulateur/campagne/README.md`. Sur le cluster, toute soumission se fait avec l'accord de Reda.
