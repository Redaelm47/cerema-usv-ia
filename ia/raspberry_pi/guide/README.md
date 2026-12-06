# Raspberry Pi et caméra IMX500

Notes de prise en main du Raspberry Pi et de la caméra IMX500. Les scripts sont dans [ia/raspberry_pi](..).

| Fichier | Contenu |
|---|---|
| [use_raspberry_pi.md](use_raspberry_pi.md) | **à lire en premier** : guide d'utilisation courant (connexion SSH, détection YOLO, flux vidéo en direct, export JSON, récupération des fichiers) |
| [start_rapsberry_pi.md](start_rapsberry_pi.md) | première installation, en anglais : connexion par Ethernet sans Wi-Fi, création de l'environnement Python, installation de YOLO |
| [test_pi_camera.txt](test_pi_camera.txt) | notes brutes du premier essai, dont `start_rapsberry_pi.md` est la version rédigée |

Exemple de sortie (JSON de détections) : [exemple_detections.json](../exemple_detections.json).

Toujours éteindre le Pi (`sudo shutdown now`) avant de brancher ou débrancher la nappe de la caméra.
