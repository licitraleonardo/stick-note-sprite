#!/bin/sh
# Il giro dell'agente, lanciato dall'automation di Sprites anche mentre lo
# Sprite dorme (fly sprites automations create ... --exec -- sh giro.sh).
#
# Due attese, tutte e due necessarie:
# 1. al risveglio il servizio http ci mette qualche secondo a rispondere;
# 2. POST /api/giro torna subito e lavora in un thread, quindi bisogna
#    restare qui finche' non finisce: se uscissimo prima, lo Sprite
#    tornerebbe a dormire con il giro a meta'.
#
# Il token sta in un file perche' l'automation non eredita l'ambiente del
# servizio. Niente token, niente giro: /api/giro e' una rotta che spende.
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

# i promemoria scaduti: non c'entrano con Box, quindi prima e senza
# fermarsi se falliscono. Un'email che non parte non deve bloccare il giro.
AV=$(curl -fsS -X POST "$A/api/avvisi" -H "authorization: Bearer $T" || echo "avvisi: niente")
echo "$AV"

if ! curl -fsS -X POST "$A/api/giro" \
     -H "authorization: Bearer $T" \
     -H "content-type: application/json" -d "{}" > /dev/null; then
  echo "il giro non riesce a partire"
  exit 1
fi

i=0
while [ $i -lt 90 ]; do
  sleep 4
  S=$(curl -fsS "$A/api/giro" -H "authorization: Bearer $T" || echo "{}")
  case "$S" in
    *'"in_corso":false'*)
      echo "$S"
      # gli stick nuovi diventano cercabili per senso. Se non riesce,
      # pazienza: si rifa' al giro dopo, e la bacheca e' gia' a posto.
      curl -fsS -X POST "$A/api/indicizza" -H "authorization: Bearer $T" || echo "indice: non aggiornato"
      exit 0
      ;;
  esac
  i=$((i + 1))
done

echo "il giro non ha finito in tempo"
exit 1
