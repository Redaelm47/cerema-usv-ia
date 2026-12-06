# Sea Recon Drone

**An autonomous surface drone that spots ships, identifies them and alerts the shore.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![ONNX Runtime](https://img.shields.io/badge/ONNX_Runtime-005CED?logo=onnx&logoColor=white)
![YOLO11](https://img.shields.io/badge/YOLO11-IMX500-111F68)
![Raspberry Pi 4](https://img.shields.io/badge/Raspberry_Pi_4-A22846?logo=raspberrypi&logoColor=white)
![Three.js](https://img.shields.io/badge/Three.js-WebGL_2-000000?logo=threedotjs&logoColor=white)
[![Simulator](https://img.shields.io/badge/Simulator-open_in_browser-0D9488)](https://redaelm47.github.io/sea-recon-drone/)

A small catamaran patrols the Brest Goulet. Its camera finds a ship, the drone tracks it, guesses its type, moves closer to read the registration number, and sends a short alert to the ground station. Every decision is taken on board, on a Raspberry Pi 4.

Student project USV-IA (project 20), IMT Atlantique × Cerema, 2026-2027.

<p align="center">
  <img src="docs/media/demo-chaine-ia.gif" width="640" alt="The onboard AI chain drives the drone in the 3D simulator: detection, approach, registration read, alert">
  <br><em>The onboard AI chain driving the drone in the 3D simulator: detection, approach, registration read, alert sent.</em>
</p>

## How it works

```
IMX500 camera ──► tracking ──► decision ──► experts ──────────────────► alert ──► ground station
 (YOLO11n on       one ID per   one expert   quality · type · OCR ·
  the sensor)      ship         at a time    approach · re-identification
```

- **Tracking** (`ia/suivi`): detections from the camera, one stable ID per ship.
- **Decision and experts** (`ia/chaine`): a rule-based decider runs one expert at a time: image quality, ship type, registration reading (OCR), approach, and re-identification of ships already reported.
- **Ground station** (`station_sol`): live drone status, alerts, and a ship registry that groups alerts by ship.
- **Simulator** (`ia/simulateur`): the real Brest Goulet in 3D (IGN LiDAR terrain, bathymetry, shipping lanes, weather, rain on the lens), streamed to the AI chain to test it end to end.

The message formats between the parts are in [`ia/INTERFACES.md`](ia/INTERFACES.md).

## See it

| The chain on a test video | The ground station |
|---|---|
| <img src="docs/media/chaine-video-blender.gif" alt="The chain tracks a fishing boat, finds its type and reads GV 642410"> | <img src="docs/media/station-sol.gif" alt="Ground station page with drone status, ship registry and alerts"> |

<p align="center">
  <img src="docs/media/simulateur-meteo.gif" width="640" alt="The simulator: the drone at sea, a sunset, a squall with drops on the lens">
  <br><em>The simulator: the drone seen from behind, a sunset, a squall with drops on the lens.</em>
</p>

## Quick start

Simulator, in the browser ([online version](https://redaelm47.github.io/sea-recon-drone/), or locally with Node.js 20.19+):

```bash
cd ia/simulateur && npm install && npm run dev        # http://127.0.0.1:5173
```

Ground station, Python standard library only:

```bash
cd station_sol && python3 serveur.py                  # http://localhost:8000
python3 rejouer.py                                    # in a second terminal: replay a demo mission
```

Onboard chain (from `ia/`):

```bash
pip install -r chaine/requirements.txt
python3 -m chaine                                     # simulated scenario, no model needed
python3 -m chaine.outils.telecharger_modeles          # once, about 100 MB
python3 -m unittest discover -s chaine/tests -t .     # tests
```

Full demo, simulator and AI chain together (macOS): `ia/simulateur/demo/lancer_demo.command`, see [its README](ia/simulateur/demo/README.md).

## Repository

| Folder | Content |
|---|---|
| [`ia/suivi`](ia/suivi) | camera, detection and tracking |
| [`ia/chaine`](ia/chaine) | decision and experts: quality, type, OCR, approach, re-identification |
| [`ia/embarque`](ia/embarque) | the full program that runs on the Raspberry Pi |
| [`ia/simulateur`](ia/simulateur) | 3D simulator of the Brest Goulet, seen from the drone camera |
| [`ia/detection`](ia/detection) | detector training (`best4` models) and degradation tests |
| [`ia/raspberry_pi`](ia/raspberry_pi) | deployment on the Pi and setup guide |
| [`station_sol`](station_sol) | ground station server and operator page |
| [`docs`](docs) | architecture and message contracts (PDF), README media |

Most folders have their own README. Code, comments and folder READMEs are in French. Coding agents: read [`AGENTS.md`](AGENTS.md).

## Team

| | Work package | Role |
|---|---|---|
| Guillaume Leroy | Onboard vision | Project lead |
| Reda El Mekkaoui | Onboard vision | Client contact |
| Adam-Sabri Hlaoua | Onboard vision | Meeting reports |
| Ewen Gourmelen | Platform | Hardware |
| Rana Brini | Platform | Hardware |
| Selma Ben-Abdelkader | Platform | Deliverables |

Client: Antoine Douchin, Cerema (drone and data processing unit). School supervisor: Matthieu Arzel, IMT Atlantique.

## License

Our code is released under the [MIT License](LICENSE). Third-party files keep their own licenses: YOLO11 weights and the `best4` detectors fine-tuned from them (Ultralytics, AGPL-3.0), OCR models (PaddleOCR, Apache 2.0), 3D ship models (CC BY 4.0, credits in [`ATTRIBUTION.md`](ia/simulateur/public/models/ATTRIBUTION.md)), terrain and bathymetry (IGN, Licence Ouverte 2.0; EMODnet, CC BY 4.0).
