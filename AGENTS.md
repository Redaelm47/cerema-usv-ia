# AGENTS.md

Instructions for coding agents (Claude Code, Codex, Cursor...) working in this repository. The [README](README.md) describes the project; each folder's README gives the details.

## Project in one paragraph

USV-IA is an autonomous surface drone that detects ships, identifies them (type, registration number) and sends alerts to a ground station. The onboard chain runs on a Raspberry Pi 4 with an IMX500 AI camera: tracking (`ia/suivi`), then a rule-based decider that runs one expert at a time (`ia/chaine`), then alerts to `station_sol`. The drone is truly autonomous: approaching a ship is decided and executed on board, never after a human validation. Do not propose designs where a mission decision waits for an operator; add onboard safeguards instead.

## Map

| Path | What it is |
|---|---|
| `ia/suivi` | camera, detection, tracking (contract 1) |
| `ia/chaine` | decision and experts: quality, type, OCR, approach, re-identification (contracts 2 and 3) |
| `ia/embarque` | single process that runs suivi + chaine on the Pi |
| `ia/simulateur` | Three.js simulator of the Brest Goulet, streams frames to the chain over WebSocket |
| `ia/detection` | YOLO detector training (`best4`, `best4_2`) and degradation benchmarks |
| `ia/raspberry_pi` | deployment script and Pi setup guide |
| `station_sol` | ground station: HTTP server, operator page, ship registry (SQLite) |
| `ia/INTERFACES.md` | message formats between the three parts: read it before changing any message |
| `docs/` | architecture and contracts (PDF), README media |

`data/` (videos, datasets) and downloaded models are not versioned. They are not in the repository: ask the team where to get them.

## Commands

Python commands run from `ia/` (packages `suivi`, `chaine`, `embarque`):

```bash
pip install -r chaine/requirements.txt
python3 -m chaine                                      # simulated scenario, fake experts, no dependency
python3 -m chaine.outils.telecharger_modeles           # once: real expert models (about 100 MB)
python3 -m chaine --video ../data/scene-blender-01.mp4 --sans-zoom --seuil-ocr 300
python3 -m unittest discover -s chaine/tests -t .      # chain tests
python3 -m unittest discover -s suivi/tests -t .       # tracking tests
```

Ground station (standard library only), from `station_sol/`:

```bash
python3 serveur.py                    # http://localhost:8000
python3 rejouer.py                    # replay a demo mission
python3 -m unittest discover tests
```

Simulator, from `ia/simulateur/` (Node.js 20.19+, nothing else to install):

```bash
npm install && npm run dev            # http://127.0.0.1:5173 (fixed port: if busy, reuse the running server)
npm run build                         # must pass after any change
```

Run the relevant tests before and after a change. Tests that draw random data must not depend on test order: reset the generator in `setUp`.

## Simulator

- Useful URL parameters: `?scenario=demo-tuteur` (replayable scenario from `public/scenarios/`), `?bridge=1` (connect to the AI chain on `ws://127.0.0.1:8765`, or `?ws=`), `?weather=Couchant`, `?hour=20.5&month=6`, `?ui=0`, `?gt=1` (ground-truth boxes), `?ships=0`, `?campagne=1` (long runs in simulated time). Full list in `ia/simulateur/README.md`.
- AI chain bridge: `ia/simulateur/bridge/chaine_cerema.py` runs this repository's `ia/suivi` and `ia/chaine` on simulator frames. Protocol (both directions) in the simulator README; any protocol change must be made on both sides at once (`src/bridge/Bridge.js`, `frameMeta` in `src/main.js`, the bridge scripts, the README).
- Asset paths are relative (`data/`, `models/`) and Vite uses `base: './'`, so the build also works from a subfolder (GitHub Pages, branch `gh-pages`). Keep it that way.
- After every visible change: open the page, check the console has no error, take a screenshot, run `npm run build`. Stay above about 42 fps on a recent laptop; no allocation inside the render loop.
- Do not edit `public/data/` by hand: change `tools/` and regenerate. New 3D models must be CC BY or CC0, credited in `public/models/ATTRIBUTION.md`.
- A hidden browser tab is throttled about ten times: run long campaigns in headless Chrome, never in a background tab.

## Conventions

- Code, comments, UI text, folder READMEs and commit messages are in French. Keep that consistency.
- One branch per topic, then a pull request to `main` reviewed by another team member. Never force-push, never rewrite another member's branch.
- The client and the school supervisor read this repository: everything pushed must be readable by them. Never assign or mention them.
- Keep the root minimal: `README.md`, `LICENSE`, `AGENTS.md`, `.gitignore`, `ia/`, `station_sol/`, `docs/`. Script outputs are not committed (add them to `.gitignore`). No new heavy file without the team's agreement.
- No secrets in the repository (it is public): no passwords, tokens or keys. The Pi password is read from `PI_MOT_DE_PASSE` or asked at runtime.
- Raspberry Pi: say what you are about to do and wait for agreement before connecting to it, installing anything or using the camera. Only one program can hold the camera at a time.
