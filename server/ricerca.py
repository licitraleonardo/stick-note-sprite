"""Cercare la bacheca per significato: indicizzare, e poi rispondere.

I vettori stanno in /dati/vettori.json, uno per stick, con l'impronta del
testo da cui sono nati: se l'impronta non cambia, l'embedding non si
rifa' - muovere uno stick o cambiargli colore non costa niente.

La ricerca e' in due tempi. Prima il coseno sceglie una rosa larga, in
casa e senza chiamare nessuno. Poi Pinecone la riordina leggendo domanda
e testo insieme, che e' il momento in cui "pagamenti" trova la bolletta.
Se il riordino non risponde, resta l'ordine del coseno: peggio, ma c'e'.
"""

import json
import os

from . import bacheca, pinecone, semantica

NOME = "vettori.json"
ROSA = 20               # quanti ne passano al riordino
QUANTI = 8              # quanti ne escono


def leggi(utente=None):
    """I vettori di uno. Quelli di un altro non si vedono e non si cercano."""
    try:
        with open(str(bacheca.cartella_di(utente) / NOME), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def scrivi(d, utente=None):
    bacheca.cartella_di(utente).mkdir(parents=True, exist_ok=True)
    p = bacheca.cartella_di(utente) / NOME
    tmp = str(p) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(tmp, str(p))


def indicizza(salvataggio=None, embed=None, tutto=False, utente=None):
    """Mette in pari l'indice con la bacheca. Torna cosa ha fatto."""
    embed = embed or pinecone.embed
    if salvataggio is None:
        _, salvataggio = bacheca.leggi(utente)
    miei = [m for m in salvataggio.get("miei") or [] if m.get("id")]
    vecchi = {} if tutto else leggi(utente)

    da_fare, testi = [], []
    for m in miei:
        testo = semantica.testo_di(m)
        if not testo:
            continue
        segno = semantica.impronta(m)
        gia = vecchi.get(m["id"])
        if gia and gia.get("i") == segno and gia.get("v"):
            continue
        da_fare.append((m["id"], segno))
        testi.append(testo)

    nuovi = {k: v for k, v in vecchi.items() if k in {m["id"] for m in miei}}
    if da_fare:
        for (ident, segno), vettore in zip(da_fare, embed(testi)):
            if vettore:
                nuovi[ident] = {"i": segno, "v": vettore}
    scrivi(nuovi, utente)
    return {"rifatti": len(da_fare), "in_tutto": len(nuovi),
            "tolti": len(vecchi) - len([k for k in vecchi if k in nuovi])}


def cerca(domanda, quanti=QUANTI, salvataggio=None, embed=None, riordina=None,
          utente=None):
    """[{id, k, punteggio}] dal piu' pertinente. Lista vuota se non c'e' niente."""
    domanda = str(domanda or "").strip()
    if not domanda:
        return []
    embed = embed or pinecone.embed
    riordina = riordina or pinecone.riordina
    if salvataggio is None:
        _, salvataggio = bacheca.leggi(utente)
    per_id = {m["id"]: m for m in salvataggio.get("miei") or [] if m.get("id")}
    vettori = {k: v["v"] for k, v in leggi(utente).items() if k in per_id and v.get("v")}
    if not vettori:
        return []

    fatto = embed([domanda], domanda=True)
    if not fatto or not fatto[0]:
        return []
    rosa = semantica.piu_vicini(fatto[0], vettori, quanti=ROSA)
    if not rosa:
        return []

    ident = [i for i, _ in rosa]
    testi = [semantica.testo_di(per_id[i]) for i in ident]
    try:
        ordine = riordina(domanda, testi, quanti=quanti)
        coppie = [(ident[i], p) for i, p in ordine]
    except Exception:
        coppie = rosa[:quanti]          # il riordino non e' indispensabile

    return [{"id": i, "k": per_id[i].get("k", ""), "punteggio": p}
            for i, p in coppie if i in per_id]
