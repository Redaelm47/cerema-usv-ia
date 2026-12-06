# Changements

Ce fichier répertorie les principales évolutions du projet.

## 2026-11-30

- Ré-identification : collecte d'empreintes pendant la vie de la piste, hors de la file des experts (jusqu'à 4 vues dès 48 px, une par 0,5 s, un calcul au plus par image) ; la mémoire accepte les vues dès 48 px au lieu de 80. Sur la scène Blender : 9 alertes sur 10 avec empreinte au lieu de 4, registre de 10 à 3 fiches, 7 rattachements automatiques justes. Étude de cas et chiffres dans `ia/chaine/REIDENTIFICATION.md`.
- Registre des navires (`station_sol/registre.py`) : une fiche par navire dans une base SQLite de la station, avec sa signature visuelle (768 nombres) envoyée par le drone dans le nouveau champ `signature` de l'alerte (avec `--reid`). Une immatriculation validée désigne toujours la même fiche ; une ressemblance est signalée, jamais fusionnée sans un contrôleur. Depuis la page, les contrôleurs renseignent nom, propriétaire, port, statut et notes, corrigent l'immatriculation, fusionnent ou suppriment une fiche, avec historique. `python -m chaine.outils.registre_vers_memoire` recopie le registre dans la mémoire du drone avant une mission. Ajout au contrat 3 à valider avec Reda.
- Registre des navires, trois niveaux : immatriculation validée (même fiche), ressemblance sûre >= 0,90 avec marge 0,03 et types compatibles (rattachement automatique, détachable par un contrôleur, et l'immatriculation lue plus tard complète la fiche), ressemblance probable 0,85 à 0,90 (fiche à vérifier). Une observation par alerte, toutes les signatures gardées. Le drone écrit sa mémoire des navires après chaque alerte, de façon atomique.
- Station sol : contenu des messages dans l'encart de la boîte d'envoi (résumé, message complet au clic, filtre par genre).
- Station sol : encart « Boîte d'envoi du drone » sur la page (`serveur.py --boite FICHIER`) avec compteurs en direct (en attente, accusés, états périmés, refusés) et dernières lignes de la base, et bouton qui simule une coupure de liaison, pour montrer qu'aucun message ne se perd.

## 2026-11-29

- Résultats sur GitHub (`docs/resultats/`) : la campagne de nuit du 27/11/2026 sur le cluster (1969 épisodes, 98,45 h simulées : bilan, graphes, une ligne par épisode, paramètres de lancement, analyse des problèmes ; journaux détaillés joints à la publication `resultats-campagne-2026-11-27`), et les essais de la démo du tuteur avec leurs temps, les corrections et les limites connues. Le lanceur de la démo et sa vérification sans écran sont dans `ia/simulateur/demo/`.
- Chaîne : une immatriculation déjà signalée n'est plus renvoyée pendant 10 minutes, même sous un autre numéro de piste (sans `--reid` ; avec, l'alerte garde le champ `deja_vu`). Dans la démo, le chalutier sorti de l'image puis revenu était signalé trois fois. L'OCR factice des tests donne maintenant une immatriculation par piste.
- Démo du tuteur : le drone patrouille d'abord cap au sud, puis vire et découvre le chalutier vers 6 s ; on voit la détection, la confirmation puis l'approche. Alerte complète vers 40 s.
- Simulateur, alerte animée pour la démo : quand la chaîne lit la plaque, une carte « Navire identifié » (immatriculation en grand, type, piste, confiance de lecture, position) s'affiche sur la mer, puis part vers la station sol comme un mail envoyé et la station confirme « Alerte envoyée à la station sol », en 4 s. Elle reste visible interface masquée, jamais dans l'image envoyée à la chaîne ni en mode campagne ; l'alerte partielle garde un bandeau discret. La passerelle ajoute au message `alert` des champs facultatifs repris du contrat 3 (`complete`, `immatriculation`, `types`, `id_piste`, `confiance_immatriculation`, `raison`) ; les anciens messages restent acceptés.
- Simulateur, panneau « Chaîne IA » pour la démo : en haut à gauche, les six étapes de la chaîne pour le navire suivi (détecté, confirmé, type, approche avec la distance jusqu'à l'arrêt, lecture, alerte envoyée), l'étape en cours animée, un abandon dit en une ligne. Visible interface masquée, caché en mode campagne. La passerelle ajoute aux boîtes du message `detections` des champs facultatifs (`id_piste`, `etat`, `images_sures`, `types`, `confiance_type`, `immatriculation`, `lecture`, `essais_ocr`, `cible`, `distance_m`, `distance_arret_m`).
- Présentation du point tuteur du 30/11 (`docs/point_tuteur_simulation/`, PDF, version web et sources) : le problème de la donnée, le simulateur 3D Iroise, les résultats de la campagne de nuit du 27/11 (100 h simulées : navires lointains, fausses alertes, pluie et grain) et les propositions (ignorer le ciel, pleine résolution sur l'horizon, insister sur les plaques).
- Fausses alertes relevées par la campagne de nuit du 27/11/2026, deux corrections. Le suivi (`ia/suivi`) n'ouvre plus de piste sur une boîte qui couvre d'un coup plus de 40 % de l'image (gouttes, buée, éblouissement : 28 % des épisodes de pluie, 24 % des couchers de soleil) ; ces boîtes ne cachent plus les navires visibles dessous, et un vrai navire tout proche garde sa piste. La chaîne (`ia/chaine`) : les images rejetées par le filtre qualité avant l'expert type ont leur propre budget, elles ne lui volent plus son second avis ; une piste jugée deux fois « pas un navire » est de nouveau écartée au lieu de finir en alerte « immatriculation illisible ».

## 2026-11-27

- Démo du tuteur fiable : la plaque est lue et l'alerte complète envoyée dans 5 essais en temps réel sur 5 (de 38 à 78 s), contre 1 sur 3 avant. Trois causes corrigées. Le suivi (`ia/suivi`) tient compte du tangage de la caméra à ras de l'eau : l'écart vertical compte moins et la vitesse verticale n'est plus prolongée (changements de numéro sur le chalutier de 104 à 16, rien ne change sur Dingle ni sur la scène Blender 01). La chaîne (`ia/chaine`) n'abandonne plus une approche sur une seule boîte plus petite : la largeur est lissée sur une demi-seconde. Le scénario fixe son chalutier : le modèle 3D était tiré au hasard, et une fois sur quatre c'était un chalutier hauturier de 80 m, jugé assez gros pour lire de 200 m alors que ses lettres font 11 px. Scénarios : modèle 3D et immatriculation fixables par navire, et `?campagne=1&scenario=nom` pour rejouer un scénario à l'identique.

## 2026-11-26

- Simulateur, campagnes plus rapides : le simulateur dessine l'image suivante pendant que la chaîne traite la précédente (`?chevauchement=0` pour revenir à une image à la fois), le détecteur YOLO tourne sur la carte graphique quand il y en a une (NVIDIA ou Apple, mêmes boîtes, `--appareil cpu` pour le processeur), et la campagne se lance dans Chrome sans écran : une page cachée était ralentie dix fois par le navigateur. Sur un Mac : 4,5 h simulées par heure au lieu de 0,28. Le lien `ia/chaine/modeles/dinov3_vits16`, versionné par erreur vers un chemin du Mac, est retiré (dossier ignoré par git).
- Simulateur, mode campagne : épisodes tirés au hasard et reproductibles (météo, heure, houle, 0 à 3 navires, 5 routes de patrouille), temps simulé indépendant de la machine (une image, puis attente de la chaîne), mesures de chaque épisode contre la vérité terrain (`bridge/campagne.py` : détection, alertes, plaques, hallucinations, approches, délais) et bilan de plusieurs campagnes avec graphes (`bridge/bilan.py`). Lancement sans écran sur le cluster préparé à part (`ia/simulateur/campagne/`).
- Compte rendu du point de séance du 26/11 (`docs/comptes_rendus/2026-11-26_point-de-seance.pdf`) : premier essai du système complet avec des missions programmées (point validé à l'arrivée), GPS peu cohérent, direction à passer sur le moteur pas à pas (pièces demandées au Cerema), simulations longues sur toute la chaîne, réunion avec Antoine Douchin le 30/11. Sommaire des comptes rendus mis à jour.
- Réglages de Guillaume dans la chaîne : `best4_2` détecteur par défaut sur ordinateur, vidéo et simulateur (`--detecteur`), détection sûre à 55 % (son seuil optimal), experts lancés après 5 détections sûres d'affilée (`images_confirmation`, au lieu de 3 images à 30 %). Sur le Pi, le modèle COCO de l'IMX500 garde 30 %. BoT-SORT n'est pas repris : le suivi de `ia/suivi` fait déjà mieux sur la scène Blender. Le simulateur passe par `Suivi.pas`, le même suivi que le Pi.
- Simulateur, mode mission : route du drone tracée sur la carte et suivie en boucle à 3 nœuds, prise en main par la chaîne IA pendant l'approche puis reprise de la route ; scénarios rejouables (`?scenario=`, `ia/simulateur/public/scenarios/`) dont la démo pour le tuteur (`demo-tuteur`) ; distance réelle au navire transmise à la chaîne pendant l'approche ; détecteur par défaut de la passerelle : `yolo11n`, comme sur l'IMX500 (`best4_2` voit des navires dans les nuages et sur la mer vide du simulateur).
- Boîte d'envoi SQLite (`ia/chaine/boite.py`, option `--boite`) : les messages vers la station sont gardés dans un fichier jusqu'à l'accusé de réception, même si la liaison coupe ou si le programme est relancé ; alertes d'abord, seul le dernier état compte pendant une coupure. Sans `--boite`, rien ne change.
- Rangement des branches : la chaîne de vision embarquée (`ia/suivi`, `ia/chaine`, `ia/embarque`, scène Blender, contrats), la ré-identification et la boîte d'envoi sont dans `main` (pull request #2). Branches `ia/chaine-squelette`, `ia/reidentification` et `claude/loving-edison-apkb5o` supprimées, leur contenu étant entièrement dans `main`.
- Ajout du simulateur 3D Iroise (`ia/simulateur/`) : Goulet et rade de Brest réels (relief LiDAR et orthophotos IGN, bathymétrie EMODnet), mer, ciel, trafic et modèles 3D de navires, caméra du drone à 45 cm de l'eau avec pluie, gouttes et buée sur l'objectif, carte pour téléporter le drone et poser des navires, passerelle vers la chaîne IA (`bridge/chaine_cerema.py`). Relief, images et modèles 3D (83 Mo) versionnés en exception à la règle des fichiers lourds, pour lancer le simulateur sans téléchargement.
- Consignes pour les agents de code : `ia/simulateur/AGENTS.md`, skill Claude Code `simulateur-iroise` et aperçu `simulateur` dans `.claude/launch.json`.

## 2026-11-23

- Ré-identification (`ia/chaine`) : indices complémentaires (nom, fragment d'immatriculation, couleur par bandes, taille, trajet) en plus de la signature DINOv2, mémoire des navires en version 2, détail dans `ia/chaine/REIDENTIFICATION.md`.
- Compte rendu du point de séance du 23/11 (`docs/comptes_rendus/2026-11-23_point-de-seance.pdf`) : GPS à une dizaine de mètres près, gouverne pas à pas et propulsion fonctionnelles, missions limitées à une zone, test de suivi de zone le 26/11, réunion du 26/11 avec le Cerema reportée. Sommaire des comptes rendus mis à jour.

## 2026-11-20

- Compte rendu du point de fin de séance du 20/11 (`docs/comptes_rendus/2026-11-20_point-de-seance.pdf`) : nouveau GPS fonctionnel, tests de missions par manettes virtuelles, recherche d'immatriculation de 50 à 10 s en simulation, caméra nocturne seule retenue, simulation 3D, réunion du 26/11 avec le Cerema. Sommaire des comptes rendus mis à jour.

## 2026-11-09

- Compte rendu du point de fin de séance du 09/11 (`docs/comptes_rendus/2026-11-09_point-de-seance.pdf`) : premier moteur testé, GPS bloqué faute d'adaptateur 10 broches, nouveau modèle de détection sur images dégradées, mémoire des bateaux déjà vus pour la ré-identification. Sommaire des comptes rendus mis à jour.

## 2026-11-05

- Rangement du dépôt : page d'accueil d'une page ; comptes rendus, guides (Raspberry Pi, ex-`sandbox/`, et Git, ex-README) et historique regroupés dans `docs/` ; `detections.json` déplacé en exemple dans `ia/raspberry_pi/` et ignoré à la racine ; branches déjà fusionnées supprimées.
- Ajout du plan d'actions de l'atelier 6 de co-développement (`docs/plan_actions_USV-IA.pdf`) : tableau des tâches sur GitHub, un responsable du suivi par sous-groupe, points de début et de fin de séance, horaires fixes.
- Comptes rendus en PDF : point de fin de séance, répartition des tâches IA et plateforme, et point d'étape du 21/10 (jusque-là en Markdown seulement).
- Rangement de `comptes_rendus/` : seuls les PDF et le sommaire restent à la racine du dossier ; textes, sources LaTeX, style commun et modèles sont dans `comptes_rendus/sources/`.
- Ajout de deux skills Claude Code dans `.claude/skills/` : `compte-rendu-reunion` (d'une transcription de réunion au compte rendu PDF rangé et poussé) et `projet-cerema` (conventions du projet).

## 2026-10-19

- Ajout de la revue de projet (`docs/revue_de_projet/`) : présentation (PPTX et PDF) et tableau de suivi (planning v1/v2, risques, actions, données client, responsabilités, réunions).

## 2026-10-12

- Ajout de la station sol (`station_sol/`) : serveur, page opérateur en direct, vérification du contrat n°3 et rejeu de faux messages.
- Réorganisation des README : tableau « Par où commencer », lots et répartition du lot L2, arborescence, méthode Git pas à pas ; README pour `sandbox/` ; liens entre `ia/`, `sandbox/` et `docs/`.
- Document de synthèse version 1 déplacé de la racine vers `docs/`.

## 2026-10-08

- Ajout du document de synthèse version 2 (PDF et sources LaTeX) dans `docs/`.
- Ajout de la proposition d'architecture de la vision embarquée et de la répartition du travail (PDF) dans `docs/`.

## 2026-10-01

- Ajout des documents du projet 2025 (comptes rendus, définition, livrables, poster).
- Ajout des scripts YOLO 2025 (PC et Raspberry Pi).
- Ajout du sujet et de la présentation du projet 20.

## 2026-09-28

- Création du dépôt et de son organisation.
- Récupération du travail du projet 2025 (clé USB fournie par le Cerema).
