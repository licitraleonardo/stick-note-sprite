#!/bin/sh
# Mette una o piu' impostazioni nel file dello Sprite, senza farle passare
# da nessun'altra parte.
#
#   WORKOS_CLIENT_ID=client_xxx WORKOS_API_KEY=sk_xxx \
#     sh sprite/imposta.sh WORKOS_CLIENT_ID WORKOS_API_KEY
#
# I valori li legge dall'ambiente: non stanno negli argomenti, cosi' non
# finiscono nell'elenco dei processi mentre il comando gira. Il file e'
# leggibile solo dal suo padrone.
set -eu
F=/home/sprite/dati/impostazioni.json
[ -f "$F" ] || echo '{}' > "$F"

for NOME in "$@"; do
  eval "VALORE=\${$NOME:-}"
  [ -n "$VALORE" ] || { echo "$NOME: vuoto, salto"; continue; }
  NOME="$NOME" VALORE="$VALORE" python3 - "$F" <<'PY'
import json, os, sys
p = sys.argv[1]
try:
    d = json.load(open(p))
    if not isinstance(d, dict):
        d = {}
except Exception:
    d = {}
d[os.environ["NOME"]] = os.environ["VALORE"]
with open(p, "w") as f:
    json.dump(d, f, indent=1)
print("{}: a posto ({} caratteri)".format(os.environ["NOME"], len(os.environ["VALORE"])))
PY
done
chmod 600 "$F"
echo "impostazioni: $(python3 -c "import json;print(', '.join(sorted(json.load(open('$F')))))")"
