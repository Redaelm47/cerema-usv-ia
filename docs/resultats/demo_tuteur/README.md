# Démo du tuteur : essais et résultats

La démo fait tourner la chaîne IA du dépôt sur le simulateur 3D. Le drone patrouille, découvre un chalutier, s'en approche, lit sa plaque et envoie l'alerte complète à la station sol. Pour la lancer et la vérifier : [`ia/simulateur/demo/`](../../../ia/simulateur/demo/).

| Patrouille (4 s) | Détection et approche (11 s) |
|---|---|
| ![Patrouille](patrouille_4s.jpg) | ![Détection](detection_11s.jpg) |

| Plaque lue, interface masquée | Alerte envoyée |
|---|---|
| ![Carte de l'alerte](../../../ia/simulateur/docs/alerte-carte.jpg) | ![Alerte envoyée](../../../ia/simulateur/docs/alerte-envoyee.jpg) |

![Étapes du panneau Chaîne IA](../../../ia/simulateur/docs/chaine-ia-etapes.jpg)

## Essais

Tous en temps réel sur un MacBook Air (puce Apple, 16 Go), Chrome au premier plan ou sans écran. Les temps sont ceux du simulateur, depuis le début de l'épisode.

| Date | Code | Essais | Résultat |
|---|---|---|---|
| 27/11 | avant la PR #8 | 3 | alerte complète dans 1 essai sur 3 ; 5 à 15 alertes partielles par essai |
| 27/11 | PR #8, rejeu à l'identique | 4 | alerte complète dans 4 sur 4, vers 36 s |
| 27/11 | PR #8, temps réel | 5 | alerte complète dans 5 sur 5 : 38, 39, 39, 50 et 78 s |
| 29/11 | `main` 5996123 (ancien scénario) | 1 | alerte complète à 37 s ; le chalutier revient sous un autre numéro et il est rapproché à 63 s : alerte partielle à 69 s |
| 29/11 | PR #9, nouveau scénario, avant le filtre des doublons | 1 | approche à 8,7 s, alerte complète à 37,9 s, puis **deux autres alertes complètes** (53 et 59 s) et une partielle pour le même chalutier |
| 29/11 | PR #9 finale | 2 | première décision à 6,6 s, approche à 8,7 s ; une seule alerte complète (40,3 et 38,4 s) ; doublon évité (42,9 et 47,9 s) |
| 29/11 | `main` 318548f (PR #9, #10, #11) | 4 | alerte complète dans 4 sur 4 : 39,9, 38,7, 38,5 et 36,2 s ; une alerte partielle « s'éloigne » en plus dans 3 essais sur 4 (à 34,6, 48,6 et 40,6 s) |

La dernière ligne s'obtient avec `APRES=30 ia/simulateur/demo/verifier_demo.sh`.

## Ce qui a été corrigé pour la démo

| Problème | Cause | Correction |
|---|---|---|
| La plaque n'était lue qu'une fois sur trois | le tangage de la caméra (à 45 cm de l'eau) faisait sauter les navires verticalement de plus que leur hauteur : le suivi changeait de numéro à presque chaque image | PR #8 : l'écart vertical compte moins dans le suivi, la vitesse verticale n'est plus prolongée |
| Approches abandonnées « le navire s'éloigne » alors qu'il grossissait | une seule boîte plus petite (bruit du détecteur, de loin) suffisait | PR #8 : largeur lissée sur une demi-seconde |
| Chalutier jugé lisible de 200 m | modèle 3D tiré au hasard : une fois sur quatre un chalutier de 80 m | PR #8 : modèle et immatriculation fixés dans le scénario |
| On ne voyait pas la détection | le chalutier était dans l'image dès la première seconde | PR #9 : le drone patrouille cap au sud, puis vire et découvre le chalutier vers 6 s |
| Trois alertes complètes pour le même chalutier | sorti de l'image puis revenu, il recevait un nouveau numéro et sa plaque était relue | PR #9 : une immatriculation déjà signalée n'est plus renvoyée pendant 10 minutes (sans `--reid`) |

### Suivi et tangage (PR #8)

Mêmes détections brutes de `best4_2`, ancien réglage du suivi contre nouveau :

| Séquence | Ancien | Nouveau |
|---|---|---|
| Démo du simulateur | 104 changements de numéro sur le chalutier, 19 numéros, suivi 81 % du temps | 16 changements, 8 numéros, suivi 93 % du temps |
| Scène Blender 01 | 10 numéros | 10 numéros |
| Vidéo réelle (Dingle) | 1 numéro | 1 numéro |

## Limites connues

- **Une alerte partielle peut suivre ou précéder l'alerte complète** (3 essais sur 4 avec le code actuel). La plaque est lue sur un numéro de piste pendant que le drone approche encore le même chalutier sous un autre numéro. Cette autre piste est ensuite abandonnée (« le navire s'éloigne plus vite que le drone ») et, sans plaque, elle n'est pas reconnue comme un doublon.
- **Le même chalutier peut être rapproché une seconde fois** s'il sort de l'image puis revient avant que sa plaque soit relue. La règle « une seule approche » vaut pour un numéro de piste. La ré-identification de la chaîne (`--reid`) traite ce cas, mais elle n'est pas branchée dans la passerelle du simulateur.
- **Dans le simulateur, la distance au navire est mesurée exactement**, comme avec un AIS ou un télémètre. Sur le Pi, elle est estimée d'après une longueur supposée du navire.
- **Le détecteur diffère de celui du Pi.** Le simulateur utilise `best4_2` (réglages de Guillaume) ; le Pi utilise le modèle COCO de la caméra IMX500.
- Sur des épisodes tirés au hasard, la chaîne fait bien moins bien que sur ce scénario : voir la [campagne du 27/11](../campagne_2026-11-27_nuit/).
