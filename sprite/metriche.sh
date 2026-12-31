#!/bin/sh
# Quante visite, quante persone, cosa si e' rotto.
#
#   fly sprites exec --sprite sticknote -- sh -lc \
#     'cd /home/sprite/stick-note-sprite && sh sprite/metriche.sh'
#
# C'e' anche GET /api/metriche, che vuole il token di casa: questo Sprite
# non ne ha uno impostato, quindi quella rotta e' chiusa a tutti e i numeri
# si leggono da qui, entrando nello Sprite - che e' il modo giusto, visto
# che da fuori non devono uscire.
cd "$(dirname "$0")/.." || exit 1

# Il python del venv, come in pubblica.sh: quello di sistema non ha
# jsonschema, che bacheca.py importa appena lo si tocca.
PY=/home/sprite/venv/bin/python
[ -x "$PY" ] || PY=python3

DATI="${DATI:-/home/sprite/dati}" GIORNI="${GIORNI:-7}" "$PY" - <<'FINE'
import json
import os

from server import conta

d = conta.riassunto(int(os.environ.get("GIORNI", "7")))
for g in d["giorni"]:
    print("{giorno}  {richieste:5} richieste  {persone:3} persone  "
          "{rotti:3} rotti  {ms_medio:4} ms".format(**g))
    for r, n in g["rotte"].items():
        print("            {:5}  {}".format(n, r))
if not d["giorni"]:
    print("ancora niente")
FINE
