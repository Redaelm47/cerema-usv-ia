# Raspberry Pi 4 et caméra IMX500

| Fichier | Rôle |
|---|---|
| `deployer.sh` | copie le programme embarqué sur le Pi et installe ses dépendances : `sh ia/raspberry_pi/deployer.sh` |
| `imx500_yolo_stream.py` | détection YOLO sur la puce de la caméra IMX500, images annotées affichées en direct sur un autre ordinateur par ssh |
| `run_program_on_pi.py` | lance un script de détection sur le Pi à distance et rapatrie `detections.json` (exemple : `exemple_detections.json`) |
| [guide](guide) | prise en main : connexion SSH, première installation, caméra |

Le programme complet qui tourne sur le Pi (caméra, suivi, décision, alertes) est dans [ia/embarque](../embarque).

Toujours éteindre le Pi (`sudo shutdown now`) avant de brancher ou débrancher la nappe de la caméra.
