"""Pinecone, per quello che il gateway lascia passare.

Provato a mano, connettore alla mano:

    GET  /indexes          200
    POST /embed            200
    POST /rerank           200
    POST /vectors/upsert   403  endpoint is not supported by the Pinecone connector
    POST /query            403  idem
    POST /records/.../upsert e describe_index_stats   403

Il gateway inoltra solo api.pinecone.io, che e' il control plane piu'
l'inference. I vettori di un indice stanno su un host suo, e li' il
connettore non va. Niente database vettoriale, quindi: Pinecone fa i
numeri - embedding e riordino - e i vettori restano sul disco dello
Sprite, dove per qualche centinaio di post-it stanno comodi.

Il riordino e' il motivo per cui questa non e' una resa. Una ricerca in
due tempi - prima i vicini per vettore, poi un modello che legge domanda
e testo insieme e li rimette in fila - risponde meglio della sola
distanza fra vettori.
"""

import os

import httpx

from . import conf

MODELLO = "llama-text-embed-v2"
RIORDINO = "bge-reranker-v2-m3"
A_PACCHETTI = 90          # quanti testi per chiamata: l'API ne prende 96


class ErroreRicerca(Exception):
    def __init__(self, messaggio, codice="rete"):
        super().__init__(messaggio)
        self.codice = codice


def gateway():
    return conf.valore("PINECONE_GATEWAY").rstrip("/")


def timeout():
    try:
        return float(conf.valore("PINECONE_TIMEOUT", "60"))
    except ValueError:
        return 60.0


def disponibile():
    return bool(gateway())


def _chiedi(pezzo, corpo, cliente=None):
    dove = gateway()
    if not dove:
        raise ErroreRicerca("manca PINECONE_GATEWAY", "senza-chiave")
    mio = cliente or httpx.Client(timeout=timeout())
    try:
        r = mio.post(dove + pezzo, json=corpo)
        if r.status_code >= 400:
            raise ErroreRicerca("Pinecone dice {}: {}".format(r.status_code, r.text[:200]), "http")
        try:
            return r.json()
        except ValueError:
            raise ErroreRicerca("Pinecone ha risposto una cosa che non e' JSON", "json")
    except httpx.HTTPError as e:
        raise ErroreRicerca("non arrivo a Pinecone: {}".format(e), "rete")
    finally:
        if cliente is None:
            mio.close()


def embed(testi, domanda=False, cliente=None):
    """I vettori dei testi, nello stesso ordine.

    Una domanda e un documento si rappresentano in modo diverso anche
    quando le parole sono le stesse: input_type lo dice al modello.
    """
    testi = [t for t in (testi or []) if str(t).strip()]
    if not testi:
        return []
    fuori = []
    for i in range(0, len(testi), A_PACCHETTI):
        pezzo = testi[i:i + A_PACCHETTI]
        d = _chiedi("/embed", {
            "model": MODELLO,
            "inputs": [{"text": str(t)} for t in pezzo],
            "parameters": {"input_type": "query" if domanda else "passage",
                           "truncate": "END"},
        }, cliente=cliente)
        dati = d.get("data") or []
        if len(dati) != len(pezzo):
            raise ErroreRicerca("Pinecone ha reso {} vettori su {}".format(len(dati), len(pezzo)), "json")
        fuori.extend([v.get("values") or [] for v in dati])
    return fuori


def riordina(domanda, documenti, quanti=8, cliente=None):
    """[(indice, punteggio)] dal piu' pertinente, con gli indici di `documenti`.

    Se il riordino non risponde, chi chiama tiene l'ordine che aveva: e'
    un miglioramento, non una dipendenza.
    """
    documenti = list(documenti or [])
    if not documenti:
        return []
    d = _chiedi("/rerank", {
        "model": RIORDINO,
        "query": str(domanda),
        "documents": [{"text": str(t)} for t in documenti],
        "top_n": min(quanti, len(documenti)),
        "return_documents": False,
    }, cliente=cliente)
    fuori = []
    for v in d.get("data") or []:
        i = v.get("index")
        if isinstance(i, int) and 0 <= i < len(documenti):
            fuori.append((i, round(float(v.get("score") or 0), 4)))
    return fuori
