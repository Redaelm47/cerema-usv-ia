#!/bin/bash
# Démo du tuteur : simulateur Iroise + chaîne IA de ce dépôt, puis la page dans Chrome.
# Sur macOS, un double-clic suffit. Fermer la fenêtre (ou Ctrl+C) arrête tout.
# Rejouer : arrêter puis relancer (pas Cmd+R : la chaîne garderait l'essai précédent).
#
# Python : $PYTHON s'il est donné, sinon .venv/bin/python à la racine du dépôt, sinon python3. Il lui faut
# les paquets de la chaîne (ia/chaine/requirements.txt, ultralytics) et websockets. Un dossier .lanceur/paquets
# à la racine du dépôt (ignoré par git), s'il existe, est ajouté au PYTHONPATH pour un paquet manquant.
# DEMO_SANS_NAVIGATEUR=1 : n'ouvre pas de navigateur et écrit l'adresse dans .lanceur/url (verifier_demo.sh).

ICI=$(cd "$(dirname "$0")" && pwd)
DEPOT=$(cd "$ICI/../../.." && pwd)
SIMU="$DEPOT/ia/simulateur"
PORT_WEB=5180
LOGS="$DEPOT/.lanceur/journaux"
[ -d "$DEPOT/.lanceur/paquets" ] && export PYTHONPATH="$DEPOT/.lanceur/paquets${PYTHONPATH:+:$PYTHONPATH}"

PY=${PYTHON:-}
[ -z "$PY" ] && [ -x "$DEPOT/.venv/bin/python" ] && PY="$DEPOT/.venv/bin/python"
[ -z "$PY" ] && PY=python3

attendre_entree() { [ -t 0 ] && read -r -p "Appuie sur Entrée pour fermer." _; }

mkdir -p "$LOGS"
if [ ! -x "$SIMU/node_modules/.bin/vite" ]; then
  echo "Simulateur pas installé : cd ia/simulateur && npm install"; attendre_entree; exit 1
fi
if ! "$PY" -c "import websockets, ultralytics, cv2" 2>/dev/null; then
  echo "Il manque des paquets Python à $PY (websockets, ultralytics, opencv) : voir ia/chaine/requirements.txt"
  attendre_entree; exit 1
fi

# Port de la chaîne différent à chaque lancement (8790 à 8799) : un ancien onglet de la démo resté ouvert
# se reconnecte tout seul, il ne doit pas envoyer ses images à la nouvelle chaîne.
n=$(( ( $(cat "$DEPOT/.lanceur/compteur" 2>/dev/null || echo 0) + 1 ) % 10 ))
echo $n > "$DEPOT/.lanceur/compteur"
PORT_WS=$(( 8790 + n ))

# Une ancienne démo de ce dépôt restée ouverte : on l'arrête. Autre chose sur le port : on ne touche à rien.
for p in $PORT_WEB 8790 8791 8792 8793 8794 8795 8796 8797 8798 8799; do
  for pid in $(lsof -nP -tiTCP:$p -sTCP:LISTEN 2>/dev/null); do
    if ps -o command= -p "$pid" | grep -qF "$DEPOT"; then
      echo "Ancienne démo encore ouverte : arrêt."
      kill "$pid" 2>/dev/null; sleep 1; kill -9 "$pid" 2>/dev/null
    else
      echo "Le port $p est pris par un autre programme : $(ps -o comm= -p "$pid")"
      attendre_entree; exit 1
    fi
  done
done

libre=$(memory_pressure -Q 2>/dev/null | grep -o "[0-9]*%" | tr -d %)
if [ -n "$libre" ] && [ "$libre" -lt 30 ]; then
  echo "Attention : il reste $libre % de mémoire libre. Ferme des applications avant la démo."
fi

arreter() {
  trap - EXIT INT TERM HUP
  pkill -TERM -P $$ 2>/dev/null
  sleep 1
  pkill -KILL -P $$ 2>/dev/null
  echo; echo "Démo arrêtée."
  exit 0
}
trap arreter EXIT INT TERM HUP

echo "1/3  Simulateur"
(cd "$SIMU" && exec ./node_modules/.bin/vite --port $PORT_WEB --strictPort --host 127.0.0.1) > "$LOGS/simulateur.log" 2>&1 &
WEB=$!

echo "2/3  Chaîne IA (chargement des modèles, 10 à 20 s)"
"$PY" -u "$SIMU/bridge/chaine_cerema.py" --port $PORT_WS > "$LOGS/chaine.log" 2>&1 &
CHAINE=$!
until grep -q "en attente du simulateur" "$LOGS/chaine.log" 2>/dev/null; do
  sleep 1
  if ! kill -0 $CHAINE 2>/dev/null; then echo "La chaîne IA s'est arrêtée :"; tail -20 "$LOGS/chaine.log"; attendre_entree; exit 1; fi
done
until curl -s -o /dev/null "http://127.0.0.1:$PORT_WEB/"; do
  sleep 0.5
  if ! kill -0 $WEB 2>/dev/null; then echo "Le simulateur s'est arrêté :"; tail -20 "$LOGS/simulateur.log"; attendre_entree; exit 1; fi
done

URL="http://127.0.0.1:$PORT_WEB/?scenario=demo-tuteur&bridge=1&ws=ws://127.0.0.1:$PORT_WS"
if [ -n "$DEMO_SANS_NAVIGATEUR" ]; then
  echo "$URL" > "$DEPOT/.lanceur/url"
else
  echo "3/3  Ouverture dans Chrome"
  open -a "Google Chrome" "$URL" 2>/dev/null || open "$URL" 2>/dev/null || xdg-open "$URL" 2>/dev/null || echo "Ouvrir : $URL"
fi

echo
echo "La démo tourne. Le drone patrouille, découvre le chalutier vers 6 s ; alerte complète (BR 521347) vers 40 s."
echo "Touche F : plein écran. L'œil en haut à droite masque l'interface (le panneau Chaîne IA et la carte restent)."
echo "Garde la page au premier plan, sinon le navigateur la ralentit."
echo "Arrêter : ferme cette fenêtre (ou Ctrl+C), puis l'onglet.   Rejouer : arrête, puis relance."
echo
tail -n 0 -f "$LOGS/chaine.log" | grep --line-buffered -E "ALERTE|approche|simulateur (connecté|déconnecté)" &
wait $CHAINE
echo "La chaîne IA s'est arrêtée."
