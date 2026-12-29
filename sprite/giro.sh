#!/bin/sh
# I promemoria scaduti, lanciati dall'automation di Sprites anche mentre lo
# Sprite dorme (fly sprites automations create ... --exec -- sh giro.sh).
#
# Non legge la cartella Box. C'e' stato un periodo in cui lo faceva: prima
# metteva gli stick da solo, poi si limitava ad avvisare che c'era roba
# nuova. Tutte e due le versioni funzionavano e tutte e due erano di
# troppo, perche' i file da Box si scelgono a mano - "Carica e riassumi",
# "Da Box" - e chi apre la bacheca la cartella la guarda da li', quando
# gli serve. Un agente che guarda per conto suo serviva a riempire la
# bacheca; se non la riempie piu', non serve che guardi.
#
# Il token sta in un file perche' l'automation non eredita l'ambiente del
# servizio. Niente token, niente avvisi: e' una rotta che spende.
set -u

A=${BACHECA:-http://127.0.0.1:8080}
F=${TOKEN_FILE:-/home/sprite/dati/token}
T=$(cat "$F" 2>/dev/null || echo "")

i=0
while [ $i -lt 30 ]; do
  curl -fsS -o /dev/null "$A/api/salute" && break
  i=$((i + 1))
  sleep 2
done

curl -fsS -X POST "$A/api/avvisi" -H "authorization: Bearer $T" || echo "avvisi: niente"
