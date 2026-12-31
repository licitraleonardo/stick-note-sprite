"""Un'email quando la spesa del giorno comincia a correre.

Il tetto giornaliero c'e' e ferma tutto, ma e' piu' alto del credito che
sta davvero sul conto del modello: quando scatta, i soldi sono gia'
finiti. Questo non ferma niente - guarda la spesa dopo ogni chiamata e,
la prima volta che passa una soglia, manda un'email. Una per soglia e
per giorno, perche' un allarme che suona dieci volte si impara a
ignorarlo.

Le soglie stanno in SPESA_AVVISA ("1,5" vuol dire: a un euro e a
cinque). La virgola separa le soglie, quindi i centesimi si scrivono
col punto: "0.5,2" sono cinquanta centesimi e due euro. A chi scrivere
lo dice AVVISI_A, lo stesso dei promemoria.
Senza l'uno o senza l'altro non succede niente e chi chiama tira
dritto: la bacheca deve funzionare anche quando non c'e' collegato
niente.

Quello che ricordiamo e' solo il giorno e le soglie gia' annunciate, in
un file suo: /dati/spesa_avvisata.json.
"""

import json
from datetime import date

from . import bacheca, conf, resend

NOME = "spesa_avvisata.json"
PREDEFINITE = "1,5"


def soglie():
    """Gli euro a cui suonare, in ordine. Una scritta storta non suona."""
    fuori = []
    for pezzo in conf.valore("SPESA_AVVISA", PREDEFINITE).replace(" ", ",").split(","):
        pezzo = pezzo.strip()
        if not pezzo:
            continue
        try:
            v = float(pezzo)
        except ValueError:
            continue
        if v > 0:
            fuori.append(v)
    return sorted(fuori)


def _file():
    return str(bacheca.CARTELLA / NOME)


def gia(oggi):
    """Le soglie gia' annunciate oggi. Un altro giorno: nessuna."""
    try:
        with open(_file(), encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return []
    if not isinstance(d, dict) or d.get("giorno") != oggi:
        return []
    return [float(x) for x in d.get("fatte", []) if isinstance(x, (int, float))]


def segna(oggi, fatte):
    try:
        bacheca.CARTELLA.mkdir(parents=True, exist_ok=True)
        with open(_file(), "w", encoding="utf-8") as f:
            json.dump({"giorno": oggi, "fatte": sorted(fatte)}, f)
    except Exception:
        pass            # non saperlo costa una mail in piu', non un errore


def messaggio(spesa, soglia, tetto):
    """Cosa c'e' scritto nell'email. Niente nomi, niente indirizzi."""
    righe = ["Oggi la demo ha speso {:.2f} euro. L'avviso parte a "
             "{:.2f}.".format(spesa, soglia), ""]
    if tetto:
        righe += ["Il tetto del giorno e' {:.2f} euro: finche' non lo tocca, "
                  "l'app risponde a tutti.".format(tetto), ""]
    righe += ["Se questa spesa non te l'aspettavi, guarda chi sta chiamando",
              "(sprite/metriche.sh) e, se serve, abbassa il tetto o ferma il",
              "servizio."]
    return "\n".join(righe)


def controlla(spesa, tetto=0.0, manda=None, oggi=None):
    """Suona per ogni soglia appena passata. Torna quelle annunciate adesso.

    Non solleva mai: e' un avviso, e un avviso che non parte non puo'
    far cadere la richiesta che lo ha svegliato.
    """
    try:
        spesa = float(spesa or 0)
    except (TypeError, ValueError):
        return []
    manda = manda or resend.manda
    oggi = oggi or date.today().isoformat()
    passate = [s for s in soglie() if spesa >= s]
    if not passate:
        return []
    fatte = gia(oggi)
    nuove = [s for s in passate if s not in fatte]
    if not nuove:
        return []
    suonate = []
    for s in nuove:
        try:
            manda("Stick Note: oggi la demo ha speso {:.2f} euro".format(spesa),
                  messaggio(spesa, s, tetto))
            suonate.append(s)
        except Exception:
            pass        # niente gateway, niente destinatario, rete giu'
    if suonate:
        segna(oggi, fatte + suonate)
    return suonate
