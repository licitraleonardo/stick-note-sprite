"""La trascrizione passa da Deepgram, attraverso il gateway dei connettori.

Il backend nel sottomodulo ha un solo punto che parla con la trascrizione -
audio.trascrivi(nome, media, dati) -> (testo, secondi) - ed e' un parametro di
crea_app. Qui c'e' la stessa funzione, con la stessa firma e gli stessi errori,
che invece di Whisper chiama Deepgram. Nessuna riga del sottomodulo cambia.

Lo streaming dal vivo (wss://) il gateway non lo inoltra: provato, risponde
403 "endpoint is not supported". Quindi si manda l'audio intero e si aspetta
il testo: per un appunto va bene, e la credenziale resta dove deve stare.
"""

import os

import httpx

GATEWAY = os.environ.get("DEEPGRAM_GATEWAY", "").rstrip("/")
MODELLO = os.environ.get("DEEPGRAM_MODELLO", "nova-3")
# La lingua non si sceglie piu': nova-3 con "multi" la riconosce da solo.
# Provato sullo Sprite, stesso audio, stesso modello:
#   inglese  + language=it     -> "To send the sign dental agreement back by Friday."
#   inglese  + language=multi  -> "Remember to send the signed rental agreement back by Friday."
#   italiano + language=it     -> giusta, parola per parola
#   italiano + language=multi  -> la stessa, identica
# Quindi "multi" non e' un compromesso fra le due: e' meglio in inglese e
# uguale in italiano. DEEPGRAM_LINGUA=it e' rimasta nel servizio da quando
# l'app parlava una lingua sola, e adesso sarebbe un danno: si ignora, che
# costa meno di rifare il servizio e rischiare l'indirizzo pubblico.
# Per forzarne una, DEEPGRAM_LINGUA_FORZATA.
LINGUA = os.environ.get("DEEPGRAM_LINGUA_FORZATA", "").strip() or "multi"
TIMEOUT = float(os.environ.get("DEEPGRAM_TIMEOUT", "180"))


class ErroreAudio(Exception):
    """Stesso errore che alza audio.py nel sottomodulo, con lo stesso codice."""

    def __init__(self, messaggio, codice):
        super().__init__(messaggio)
        self.codice = codice


def disponibile():
    return bool(GATEWAY)


def trascrivi(nome, media, dati, cliente=None):
    """Torna (testo, secondi), come la trascrizione di prima.

    I secondi servono al conto della spesa: li dice Deepgram nei metadati.
    """
    if not GATEWAY:
        raise ErroreAudio("manca il connettore per la trascrizione", "senza-chiave")
    if not dati:
        raise ErroreAudio("nella registrazione non c'era niente", "vuoto")

    mio = cliente or httpx.Client(timeout=TIMEOUT)
    try:
        r = mio.post(
            GATEWAY + "/v1/listen",
            params={"model": MODELLO, "language": LINGUA,
                    "smart_format": "true", "punctuate": "true"},
            headers={"content-type": media or "application/octet-stream"},
            content=dati,
        )
    except Exception as e:
        raise ErroreAudio("la trascrizione non ha risposto: " + type(e).__name__, "rete")
    finally:
        if cliente is None:
            mio.close()

    if r.status_code != 200:
        raise ErroreAudio("trascrizione: HTTP " + str(r.status_code), "http")
    try:
        d = r.json()
    except ValueError:
        raise ErroreAudio("la trascrizione non ha risposto in JSON", "json")

    testo = _testo(d)
    if not testo:
        raise ErroreAudio("nella registrazione non c'era parlato", "vuoto")
    secondi = ((d.get("metadata") or {}).get("duration")) or 0
    return testo, secondi


def _testo(d):
    """Il testo dentro la risposta di Deepgram, che lo annida parecchio."""
    canali = ((d.get("results") or {}).get("channels")) or []
    pezzi = []
    for c in canali:
        for a in (c.get("alternatives") or [])[:1]:
            t = str(a.get("transcript") or "").strip()
            if t:
                pezzi.append(t)
    return " ".join(pezzi).strip()
