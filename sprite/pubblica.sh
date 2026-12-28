#!/bin/sh
# Rimette online la bacheca dopo un cambiamento al codice.
#
#   sh /home/sprite/stick-note-sprite/sprite/pubblica.sh
#
# DATI e' la stessa cartella che ha il servizio: senza, costruisci.py non
# trova BACHECA_URL, la pagina esce con data-api vuoto e l'app si
# comporta come se il backend non ci fosse - niente microfono, niente
# appunto, niente riassumi, e nessun salvataggio verso il server. E'
# gia' successo: per questo il deploy e' uno script e non un comando a
# mano.
set -eu
cd "$(dirname "$0")/.."
export DATI="${DATI:-/home/sprite/dati}"

# Il python del venv, lo stesso che fa girare il servizio: quello di
# sistema non ha jsonschema, e costruisci.py se ne accorge solo
# tornando una pagina senza backend.
PY=/home/sprite/venv/bin/python
[ -x "$PY" ] || PY=python3

git pull --quiet
git submodule update --init --quiet bacheca
echo "codice:   $(git log --oneline -1)"
echo "bacheca:  $(git -C bacheca log --oneline -1)"

"$PY" costruisci.py
API=$(grep -o 'data-api="[^"]*"' sito/index.html | head -1)
case "$API" in
  'data-api=""') echo "ATTENZIONE: $API - l'app non sapra' di avere un server" ;;
  *) echo "pagina:   $API" ;;
esac

sprite-env services restart http >/dev/null 2>&1
sleep 7
echo "in piedi: $(curl -s -o /dev/null -w '%{http_code}' localhost:8080/) / $(curl -s localhost:8080/api/io)"
