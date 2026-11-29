#!/bin/bash
# Vérifie la démo du tuteur de bout en bout, sans écran : lanceur, Chrome sans écran, captures, bilan.
#
#   ia/simulateur/demo/verifier_demo.sh [NOM] ["4 11"]     # captures aux secondes données
#   APRES=40 ia/simulateur/demo/verifier_demo.sh            # continuer 40 s après l'alerte (doublons)
#
# Garde-fou : ne démarre pas sous 40 % de mémoire libre et coupe tout sous 30 % (macOS, memory_pressure).
# Une seule démo à la fois : ne pas lancer pendant qu'une autre page du simulateur tourne.
# Sortie : une ligne de bilan (première décision, approches, alertes, doublons évités), captures dans
# .lanceur/verification/ à la racine du dépôt.

ICI=$(cd "$(dirname "$0")" && pwd)
DEPOT=$(cd "$ICI/../../.." && pwd)
NOM=${1:-essai}; CAPS=${2:-}
OUT="$DEPOT/.lanceur/verification"; LOG="$DEPOT/.lanceur/journaux/chaine.log"; RUNS="$DEPOT/ia/simulateur/bridge/runs"
CHROME=${CHROME:-"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}
PY=${PYTHON:-}
[ -z "$PY" ] && [ -x "$DEPOT/.venv/bin/python" ] && PY="$DEPOT/.venv/bin/python"
[ -z "$PY" ] && PY=python3
[ -d "$DEPOT/.lanceur/paquets" ] && export PYTHONPATH="$DEPOT/.lanceur/paquets${PYTHONPATH:+:$PYTHONPATH}"

libre() { memory_pressure -Q 2>/dev/null | grep -o "[0-9]*%" | tr -d % || echo 100; }
m0=$(libre); m0=${m0:-100}
[ "$m0" -ge 40 ] || { echo "$NOM : mémoire libre $m0 %, vérification annulée"; exit 1; }
mkdir -p "$OUT"; rm -f "$DEPOT/.lanceur/url"

DEMO_SANS_NAVIGATEUR=1 perl -e '$SIG{INT}="DEFAULT"; exec @ARGV' bash "$ICI/lancer_demo.command" > "$OUT/lanceur.log" 2>&1 &
L=$!
for i in $(seq 1 90); do [ -s "$DEPOT/.lanceur/url" ] && break; sleep 1; done
[ -s "$DEPOT/.lanceur/url" ] || { echo "$NOM : le lanceur n'a pas démarré"; tail -5 "$OUT/lanceur.log"; kill -INT $L 2>/dev/null; exit 1; }

PROFIL=$(mktemp -d)
"$CHROME" --headless=new --remote-debugging-port=9334 '--remote-allow-origins=*' --user-data-dir="$PROFIL" \
  --window-size=1600,1000 --force-device-scale-factor=1 --disable-background-timer-throttling \
  --disable-renderer-backgrounding --no-first-run --no-default-browser-check --disable-extensions \
  "$(cat "$DEPOT/.lanceur/url")" > /dev/null 2>&1 &
CH=$!

debut=$(date +%s); mmin=$m0; issue="pas d'alerte complète en 140 s"; faites=""; t_alerte=""
while [ $(( $(date +%s) - debut )) -lt 140 ]; do
  sleep 1; e=$(( $(date +%s) - debut ))
  for c in $CAPS; do
    if [ $e -ge $c ] && [[ " $faites " != *" $c "* ]]; then
      faites="$faites $c"; "$PY" "$ICI/capture_cdp.py" "$OUT/${NOM}_${c}s.jpg" 2>&1 | tail -1
    fi
  done
  m=$(libre); m=${m:-100}; [ "$m" -lt "$mmin" ] && mmin=$m
  if [ "$m" -lt 30 ]; then issue="ARRÊT : mémoire libre tombée à $m %"; break; fi
  if [ -z "$t_alerte" ] && grep -q "Alerte complète" "$LOG"; then t_alerte=$e; issue="alerte complète"; fi
  if [ -n "$t_alerte" ] && [ $(( e - t_alerte )) -ge ${APRES:-0} ]; then break; fi
done

kill $CH 2>/dev/null; wait $CH 2>/dev/null; rm -rf "$PROFIL"
kill -INT $L 2>/dev/null; sleep 3

python3 - "$RUNS/messages.jsonl" "$RUNS/journal.jsonl" "$NOM" "$issue" "$mmin" <<'PYEOF'
import json, sys
m_path, j_path, nom, issue, mmin = sys.argv[1:]
J = [json.loads(l) for l in open(j_path)]
M = [json.loads(l) for l in open(m_path)]
prem = min((l["t"] for l in J), default=None)
appro = [round(l["t"], 1) for l in J if l.get("action") == "approche"]
evitees = [round(l["t"], 1) for l in J if l.get("action") == "alerte_evitee"]
al = [(round(m["t"], 1), "complète" if m.get("complete") else "partielle", m.get("immatriculation"), m.get("raison"))
      for m in M if m.get("genre") == "alerte"]
print(f"{nom} : {issue} ; première décision à {prem and round(prem, 1)} s ; approches à {appro} ; "
      f"alertes {al} ; doublons évités à {evitees} ; mémoire libre minimale {mmin} %")
PYEOF
reste=$(pgrep -f "$DEPOT/ia/simulateur" | wc -l | tr -d ' ')
echo "  processus de la démo restants : $reste"
