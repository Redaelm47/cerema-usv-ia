# Changements

Ce fichier répertorie les principales évolutions du projet.

## 2026-11-30

- Ré-identification : collecte d'empreintes pendant la vie de la piste, hors de la file des experts (jusqu'à 4 vues dès 48 px, une par 0,5 s, un calcul au plus par image) ; la mémoire accepte les vues dès 48 px au lieu de 80. Sur la scène Blender : 9 alertes sur 10 avec empreinte au lieu de 4, registre de 10 à 3 fiches, 7 rattachements automatiques justes. Étude de cas et chiffres dans `ia/chaine/REIDENTIFICATION.md`.
- Registre des navires (`station_sol/registre.py`) : une fiche par navire dans une base SQLite de la station, avec sa signature visuelle (768 nombres) envoyée par le drone dans le nouveau champ `signature` de l'alerte (avec `--reid`). Une immatriculation validée désigne toujours la même fiche ; une ressemblance est signalée, jamais fusionnée sans un contrôleur. Depuis la page, les contrôleurs renseignent nom, propriétaire, port, statut et notes, corrigent l'immatriculation, fusionnent ou suppriment une fiche, avec historique. `python -m chaine.outils.registre_vers_memoire` recopie le registre dans la mémoire du drone avant une mission. Ajout au contrat 3 à valider avec Reda.
- Registre des navires, trois niveaux : immatriculation validée (même fiche), ressemblance sûre >= 0,90 avec marge 0,03 et types compatibles (rattachement automatique, détachable par un contrôleur, et l'immatriculation lue plus tard complète la fiche), ressemblance probable 0,85 à 0,90 (fiche à vérifier). Une observation par alerte, toutes les signatures gardées. Le drone écrit sa mémoire des navires après chaque alerte, de façon atomique.
- Station sol : contenu des messages dans l'encart de la boîte d'envoi (résumé, message complet au clic, filtre par genre).
- Station sol : encart « Boîte d'envoi du drone » sur la page (`serveur.py --boite FICHIER`) avec compteurs en direct (en attente, accusés, états périmés, refusés) et dernières lignes de la base, et bouton qui simule une coupure de liaison, pour montrer qu'aucun message ne se perd.

## 2026-11-26

- Boîte d'envoi SQLite (`ia/chaine/boite.py`, option `--boite`) : les messages vers la station sont gardés dans un fichier jusqu'à l'accusé de réception, même si la liaison coupe ou si le programme est relancé ; alertes d'abord, seul le dernier état compte pendant une coupure. Sans `--boite`, rien ne change.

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
