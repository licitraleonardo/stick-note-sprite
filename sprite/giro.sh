#!/bin/sh
# Il giro dell'agente, lanciato dall'automation di Sprites anche mentre lo
# Sprite dorme (fly sprites automations create ... --exec -- sh giro.sh).
#
# Fa due cose, e nessuna delle due scrive in bacheca:
# 1. i promemoria scaduti, che vanno per email;
# 2. una sbirciata in cartella: se e' arrivato qualcosa di nuovo e la
#    sincronizzazione e' accesa, un'email al giorno lo dice.
#
# Prima /api/giro leggeva i file nuovi e metteva gli stick da solo. Scriveva
# bene, ma decideva al posto di chi la bacheca ce l'ha: in una cartella di
# lavoro ci sono file che in bacheca non ci vuoi, e una volta dentro toglierli
# e' lavoro tuo. Adesso l'agente avvisa, e la scelta si fa da "Carica e
# riassumi - Da Box". /api/giro c'e' ancora e scrive ancora: lo si chiama
# apposta, non ogni quarto d'ora.
#
# Il token sta in un file perche' l'automation non eredita l'ambiente del
# servizio. Niente token, niente giro: sono rotte che spendono.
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

# i promemoria scaduti: non si ferma se falliscono. Un'email che non parte
# non deve impedire il resto.
AV=$(curl -fsS -X POST "$A/api/avvisi" -H "authorization: Bearer $T" || echo "avvisi: niente")
echo "$AV"

# "x-sveglia: si" vuol dire: sono l'automation, l'email mandala. Una pagina
# aperta chiama la stessa rotta senza, perche' la domanda la fa da se'.
NV=$(curl -fsS -X POST "$A/api/sbircia" \
     -H "authorization: Bearer $T" -H "x-sveglia: si" || echo "sbirciata: niente")
echo "$NV"
