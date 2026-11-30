# Station sol

Responsable : Adam-Sabri Hlaoua (lot L2, vision embarquée). Voir [docs/repartition_travail.pdf](../docs/repartition_travail.pdf).

Serveur qui tourne sur le Mac, reçoit les messages du drone (contrat n°3) et les affiche **en direct** sur une page opérateur : alertes, navires suivis, état du drone.

Uniquement la bibliothèque standard de Python (3.10 ou plus) : rien à installer.

## Lancer

```bash
cd station_sol
python serveur.py           # puis ouvrir http://localhost:8000
```

Dans un second terminal, pour tester sans le drone :

```bash
python rejouer.py                   # rejoue exemples/scenario_demo.jsonl (~22 s)
python rejouer.py --vitesse 3 --boucle
```

## Montrer la boîte d'envoi du drone (démonstration)

La page a un encart « Boîte d'envoi du drone » : il montre la base SQLite où la chaîne garde ses messages jusqu'à l'accusé de la station (`ia/chaine/boite.py`), et un bouton qui simule une coupure de liaison. Le tout tourne sur un seul ordinateur, la station lisant directement le fichier du drone, en lecture seule.

```bash
cd station_sol
python serveur.py --boite ../ia/runs/boite.db       # terminal 1, puis ouvrir http://localhost:8000

cd ia
python -m chaine --messages http://localhost:8000/message --boite runs/boite.db   # terminal 2
```

1. Les messages arrivent : « accusés par la station » monte, « en attente à bord » reste à 0.
2. **Couper la liaison** : la station refuse les messages (réponse 503, comme un réseau en panne). L'encart passe en rouge, « en attente » monte, les anciens `etat` sont marqués périmés : seul le dernier partira.
3. **Rétablir la liaison** : les messages gardés partent, les alertes d'abord, et apparaissent sur la page. Le drone réessaie de plus en plus espacé pendant une coupure (1 s, 2 s, 4 s... jusqu'à 30 s) : après une longue coupure, compter jusqu'à 30 s avant le renvoi, ou moins si une alerte arrive entre-temps.

Sans `--boite`, l'encart n'affiche que le bouton de coupure. En mer, le fichier reste à bord : la station ne peut pas le lire, cette vue ne sert qu'à la démonstration.

## Registre des navires

La station tient un registre des navires (`registre.py`, fichier SQLite `registre/registre.db`, non versionné) :
**une fiche par navire**, avec toutes ses signatures visuelles (768 nombres DINOv2, 3 Ko chacune), que les
contrôleurs complètent depuis la page. Chaque alerte reçue devient une **observation**, rangée selon trois niveaux :

| Cas | Ce que fait le registre |
|---|---|
| Immatriculation **validée** déjà connue | même fiche (preuve d'identité) ; une apparence très différente est notée dans l'historique |
| Ressemblance **sûre** (≥ 0,90), nettement meilleure que la 2e fiche (marge 0,03), types et immatriculations compatibles | **rattachée automatiquement** à la fiche ; une immatriculation validée qu'elle apporte complète la fiche. Bouton « Détacher » si c'était faux |
| Ressemblance **probable** (0,85 à 0,90), ou sûre sans marge | nouvelle fiche « à vérifier : ressemble à n° X » ; le contrôleur fusionne ou non |
| En dessous de 0,85, ou sans signature | nouvelle fiche |

0,90 parce que les photos de mesure (`ia/chaine/REIDENTIFICATION.md`) n'y montrent aucune confusion entre navires
différents, contre 1 % à 0,85.

- **Contrôleurs** (section « Registre des navires » de la page, nom du contrôleur obligatoire) : nom, propriétaire,
  port d'attache, notes, statut (nouveau, connu, à surveiller, en infraction), correction de l'immatriculation,
  fusion de deux fiches d'un même navire, détachement d'un rattachement automatique faux, suppression. Chaque
  changement est noté dans l'historique de la fiche, chaque alerte dans ses observations.
- **Résultat sur `scene-blender-01.mp4`** (deux navires, 10 alertes) : avec une seule vue par alerte, 6 alertes
  arrivaient sans signature et le registre gardait 10 fiches. Depuis la collecte d'empreintes du drone (jusqu'à
  4 vues dès 48 px, voir `ia/chaine/REIDENTIFICATION.md`), 9 alertes sur 10 ont une signature et le registre tombe
  à **3 fiches**, avec 7 rattachements automatiques, tous justes. La 3e fiche est une piste restée sous 48 px.
- **Sur les alertes** : la station ajoute à chaque alerte la fiche où elle l'a rangée (champ `registre`), la page
  l'affiche avec le statut.
- **Retour vers le drone**, avant une mission : le registre devient la mémoire de ré-identification du drone, qui
  reconnaît alors les navires du registre (champ `deja_vu` de l'alerte).

```bash
cd ia
python -m chaine.outils.registre_vers_memoire ../station_sol/registre/registre.db runs/memoire
python -m chaine --reid --memoire-navires runs/memoire --messages http://<station>:8000/message ...
```

Le drone n'envoie la signature qu'avec `--reid` (ou `--memoire-navires`), et seulement quand l'expert type a vu le
navire ; sans signature, la fiche est créée quand même. Avec `--memoire-navires`, le drone écrit sa mémoire après
chaque alerte (et non plus seulement en fin de mission) : une patrouille coupée ne perd pas les navires déjà
signalés. Le registre garde toutes les vues ; la recopie à bord prend les 12 plus récentes de chaque navire. Options du serveur : `--registre FICHIER`, `--sans-registre`.
Le registre ne se modifie que depuis la page servie par la station elle-même.

Tests : `python -m unittest discover tests` (dans `station_sol`).

## Suivre la mission depuis un téléphone

Le téléphone doit être sur le même réseau que le Mac. Le serveur affiche au démarrage l'adresse à ouvrir, de la forme `http://nom-du-mac.local:8000`. La page s'adapte à un écran étroit.

## Quand le Pi et le Mac ne sont pas sur le même réseau

Le Pi ne peut alors pas joindre le Mac directement. Il faut une adresse publique qui mène au serveur du Mac : un tunnel. Avec `cloudflared` (`brew install cloudflared`), dans un second terminal :

```bash
cloudflared tunnel --url http://localhost:8000
```

La commande affiche une adresse de la forme `https://quelque-chose.trycloudflare.com`. Cette adresse sert à tout : le Pi y envoie ses messages (`--station https://quelque-chose.trycloudflare.com`), et la page s'ouvre dessus depuis n'importe quel appareil, téléphone compris. Elle change à chaque lancement.

Tant que le tunnel est ouvert, quiconque connaît l'adresse peut voir la page et envoyer de faux messages : le fermer (Ctrl+C) après l'essai.

La copie de la page sur GitHub Pages (https://redaelm47.github.io/cerema-station-sol-test/) fonctionne aussi avec le tunnel, en ajoutant `?serveur=https://quelque-chose.trycloudflare.com` à son adresse. GitHub Pages ne peut pas remplacer le serveur : il ne sait que distribuer des fichiers, pas recevoir les messages du Pi.

## Envoyer des messages depuis le drone

Le décideur (Reda) envoie chaque message par `POST /message` vers `http://<ip-du-mac>:8000`. Le Mac et le Pi doivent être sur le même réseau ; l'adresse du Mac s'obtient avec `ipconfig getifaddr en0`.

```python
from client import envoyer   # station_sol/client.py, à copier sur le Pi

envoyer({"genre": "decision", "t": 0.6, "id_piste": 7,
         "action": "approche", "raison": "navire trop petit pour lire"},
        url="http://192.168.1.20:8000")
```

Ou depuis un terminal :

```bash
curl -X POST http://localhost:8000/message -d '{"genre": "etat", "t": 48.0, "mode": "patrouille", "batterie": 0.82, "navires_suivis": 2, "temperature_pi": 61.5}'
```

Le serveur vérifie chaque message ([contrat.py](contrat.py)) et refuse ceux qui ne respectent pas le contrat (réponse 400 avec la liste des erreurs). On peut aussi envoyer plusieurs messages d'un coup, un objet JSON par ligne.

## Contrat n°3 : messages de Reda vers Adam-Sabri

Un objet JSON par message, aucune image.

| Genre | Champs |
|---|---|
| `alerte` | `t`, `id_piste`, `complete`, `types` (liste, vide si inconnu), `immatriculation` (ou `null`), `confiance_immatriculation` (ou `null`), `raison`, et parfois `textes_lus` (liste des textes lus sur la coque qui ne sont pas une immatriculation française), `deja_vu` (navire déjà signalé reconnu par la ré-identification, voir `ia/chaine/REIDENTIFICATION.md`) et `signature` (signature visuelle pour le registre : `{"dimension": 768, "vues": n, "f16": "<base64>"}`, 768 float16 petit-boutistes, environ 2 Ko) |
| `decision` | `t`, `id_piste`, `action`, `raison` |
| `etat` | `t`, `mode`, `batterie` (simulée, entre 0 et 1), `navires_suivis`, `temperature_pi` (`null` ailleurs que sur le Pi) |

- `t` : secondes depuis le démarrage du drone.
- Actions : `expert_type`, `expert_ocr`, `approche`, `alerte_complete`, `alerte_partielle`.
- Modes : `patrouille`, `approche`.

Si le contrat change, mettre à jour ensemble `contrat.py`, ce tableau et `exemples/scenario_demo.jsonl`.

## Contenu du dossier

| Fichier | Rôle |
|---|---|
| `serveur.py` | reçoit les messages, les vérifie, les pousse vers la page (Server-Sent Events) et les enregistre dans `journaux/` ; avec `--boite`, montre la boîte d'envoi du drone et simule une coupure de liaison |
| `contrat.py` | vérification des messages selon le contrat n°3 |
| `registre.py` | registre des navires : une fiche par navire avec sa signature, modifiable par les contrôleurs |
| `tests/` | tests du registre (trois niveaux, détachement, fusion...) et de ses routes |
| `client.py` | fonction `envoyer()` à utiliser côté drone |
| `rejouer.py` | rejoue un fichier de faux messages au rythme de leur `t` |
| `exemples/scenario_demo.jsonl` | scénario de démonstration : trois navires, une alerte partielle, une montée en température |
| `page/` | page opérateur (HTML, CSS, JavaScript sans bibliothèque) |
| `journaux/` | messages reçus, un fichier par lancement (non versionné) |
| `registre/` | base du registre des navires (non versionnée) |

Un journal enregistré peut être rejoué : `python rejouer.py journaux/messages_<date>.jsonl`.

## Jalons

- [x] 09/10 (prévu) : faux messages rejoués pour le tableau de bord
- [ ] 12/10 : chaîne complète sur ordinateur (messages réels du décideur)
- [ ] 14/10 : tout sur le Pi, station sol sur le Mac
- [ ] Veille de la réunion : répétition
