"""La bacheca cercata per significato, non per parole.

La ricerca che c'e' nell'app guarda se le lettere che scrivi stanno nel
testo: cerchi "pagamenti" e la bolletta non esce, perche' sullo stick
c'e' scritto "scadenza". Qui si cerca per senso.

Questo modulo fa la parte che non dipende da chi calcola i numeri: cosa
di uno stick vale la pena indicizzare, e come si confrontano due vettori.
Chi li calcola - e dove finiscono - sta in pinecone.py.
"""

import hashlib
import math
import re

LUNGHEZZA = 1200        # oltre non serve: un post-it non e' un libro


def testo_di(stick):
    """Tutto quello che su uno stick vuol dire qualcosa, in un pezzo solo.

    Titolo e descrizione per primi perche' sono la cosa piu' densa; le
    sezioni dopo, senza i loro titoletti quando sono vuoti.
    """
    pezzi = [str(stick.get("k") or ""), str(stick.get("t") or "")]
    for s in stick.get("secs") or []:
        if not isinstance(s, dict):
            continue
        titolo, corpo = str(s.get("title") or ""), str(s.get("body") or "")
        if titolo:
            pezzi.append(titolo)
        if corpo:
            pezzi.append(corpo)
    for f in stick.get("src") or []:
        if isinstance(f, dict) and f.get("n"):
            pezzi.append(str(f["n"]))        # il nome del file dice da dove viene
    testo = "\n".join(p.strip() for p in pezzi if p.strip())
    return re.sub(r"\n{3,}", "\n\n", testo)[:LUNGHEZZA]


def impronta(stick):
    """Cambia quando cambia quello che si cerca, non quando si sposta.

    Serve a non rimandare a indicizzare tutta la bacheca a ogni salvataggio:
    muovere uno stick o cambiargli colore non cambia cosa vuol dire.

    hash() di Python cambia a ogni avvio: qui serve un numero che resti
    lo stesso anche dopo un riavvio dello Sprite, se no si rifa' tutto.
    """
    return hashlib.sha1(testo_di(stick).encode("utf-8")).hexdigest()[:16]


def coseno(a, b):
    """Quanto due vettori puntano dalla stessa parte: da -1 a 1."""
    if not a or not b or len(a) != len(b):
        return 0.0
    su = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return su / (na * nb) if na and nb else 0.0


def piu_vicini(domanda, vettori, quanti=8, soglia=0.25):
    """[(id, quanto)] dal piu' vicino, saltando quelli che non c'entrano.

    vettori: {id_stick: [numeri]}. La soglia tiene fuori le risposte date
    per disperazione: meglio "non ho trovato niente" di uno stick a caso.
    """
    punteggi = []
    for ident, v in (vettori or {}).items():
        p = coseno(domanda, v)
        if p >= soglia:
            punteggi.append((ident, round(p, 4)))
    punteggi.sort(key=lambda x: (-x[1], x[0]))
    return punteggi[:quanti]
