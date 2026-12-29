#!/bin/sh
# Una copia della bacheca di casa, per email, una volta al giorno.
#
# Il disco dello Sprite e' uno solo: sopravvive allo spegnersi e
# riaccendersi, ma se lo Sprite sparisce se ne va con lui, e non c'e'
# nessuno snapshot. L'email e' il backup piu' semplice che esista.
#
# Non aspetta il servizio all'infinito: se dopo un minuto non risponde,
# meglio saltare un giorno che lasciare appesa l'automation. Il giorno
# dopo riprova da sola.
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

curl -fsS -X POST "$A/api/copia" -H "authorization: Bearer $T" || echo "copia: niente"
