"""Piu' bacheche per lo stesso account.

Uno che entra ha una bacheca; se gli serve tenere separate due cose -
il lavoro e un corso, un cliente e un altro - ne apre un'altra. Sono
separate per davvero: file diversi, revisioni diverse, niente in comune
se non chi le apre.

La prima si chiama "principale" e non e' in s/: sta dove la bacheca di
quell'utente e' sempre stata. Cosi' chi ne ha gia' una non se la vede
spostare, e non c'e' nessuna migrazione da fare - che e' il genere di
cosa che si rompe una volta sola, e ti porta via i dati.

I nomi che uno scrive stanno in elenco.json; gli identificativi li
facciamo noi, corti e senza sorprese, perche' finiscono in un percorso.
"""

import json
import os
import re
import secrets

from . import bacheca

NOME = "elenco.json"
PRINCIPALE = ""              # la bacheca di sempre: nessuno spazio nel percorso
MASSIMO = 12                 # oltre, e' un elenco da cercare, non da guardare


def _file(utente):
    return bacheca.cartella_di(utente) / NOME


def _leggi(utente):
    try:
        with open(str(_file(utente)), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except Exception:
        return []


def _scrivi(utente, elenco):
    bacheca.cartella_di(utente).mkdir(parents=True, exist_ok=True)
    p = _file(utente)
    tmp = str(p) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(elenco, f, ensure_ascii=False, indent=1)
    os.replace(tmp, str(p))
    return elenco


def pulisci(nome):
    """Un nome da leggere, non da eseguire: niente a capo, niente righe lunghe."""
    n = re.sub(r"\s+", " ", str(nome or "")).strip()
    return n[:40]


def elenco(utente, come_si_chiama_la_prima="La mia bacheca"):
    """Tutte le sue bacheche, la principale per prima.

    La principale c'e' sempre, anche se non e' mai stata scritta: e'
    quella che vede appena entra.
    """
    fuori = [{"id": PRINCIPALE, "nome": come_si_chiama_la_prima, "prima": True}]
    for v in _leggi(utente):
        if isinstance(v, dict) and v.get("id"):
            fuori.append({"id": str(v["id"]), "nome": pulisci(v.get("nome")) or "Senza nome",
                          "prima": False})
    return fuori


def esiste(utente, spazio):
    if not spazio:
        return True
    return any(v["id"] == spazio for v in elenco(utente))


def aggiungi(utente, nome):
    """Una bacheca nuova, vuota. Torna la voce; alza ValueError se sono troppe."""
    dentro = _leggi(utente)
    if len(dentro) + 1 >= MASSIMO:
        raise ValueError("troppe bacheche")
    voce = {"id": "b" + secrets.token_hex(4), "nome": pulisci(nome) or "Senza nome"}
    dentro.append(voce)
    _scrivi(utente, dentro)
    return voce


def rinomina(utente, spazio, nome):
    if not spazio:
        raise ValueError("la prima bacheca si chiama come l'account")
    dentro = _leggi(utente)
    for v in dentro:
        if v.get("id") == spazio:
            v["nome"] = pulisci(nome) or "Senza nome"
            _scrivi(utente, dentro)
            return v
    raise ValueError("questa bacheca non c'e'")


def togli(utente, spazio):
    """Via una bacheca in piu', con i suoi file. La prima non si tocca."""
    if not spazio:
        raise ValueError("la prima bacheca non si butta: si chiude il profilo")
    dentro = _leggi(utente)
    resta = [v for v in dentro if v.get("id") != spazio]
    if len(resta) == len(dentro):
        raise ValueError("questa bacheca non c'e'")
    dove = bacheca.cartella_di(utente, spazio)
    if dove.exists():
        for p in sorted(dove.rglob("*"), key=lambda x: len(str(x)), reverse=True):
            if p.is_file():
                p.unlink()
            elif p.is_dir():
                p.rmdir()
        dove.rmdir()
    _scrivi(utente, resta)
    return len(resta) + 1
