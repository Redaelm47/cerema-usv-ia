"""Capture d'écran de la page ouverte dans Chrome sans écran (port de débogage 9334), pour verifier_demo.sh.

    python capture_cdp.py sortie.jpg
"""
import base64
import json
import sys
import urllib.request

from websockets.sync.client import connect

cibles = json.load(urllib.request.urlopen("http://127.0.0.1:9334/json"))
page = next(c for c in cibles if c.get("type") == "page")
with connect(page["webSocketDebuggerUrl"], max_size=64 * 1024 * 1024) as ws:
    ws.send(json.dumps({"id": 1, "method": "Page.captureScreenshot", "params": {"format": "jpeg", "quality": 70}}))
    while True:
        reponse = json.loads(ws.recv())
        if reponse.get("id") == 1:
            break
with open(sys.argv[1], "wb") as f:
    f.write(base64.b64decode(reponse["result"]["data"]))
