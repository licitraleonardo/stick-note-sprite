# -*- coding: utf-8 -*-
"""Quel poco che sappiamo di chi e' entrato: l'email, e da quando.

L'email arriva da WorkOS a ogni accesso e serve a una cosa sola: mandare a
quella persona i promemoria dei suoi stick. Non ne teniamo altro - niente
nome, niente foto, niente da dove viene - perche' non serve a niente che
questa bacheca sappia fare.

Sta accanto alla sua bacheca, cosi' chiudere il profilo la porta via con
tutto il resto senza doversene ricordare qui.
"""
import json
import os

from . import bacheca

NOME = "profilo.json"


def _dove(utente):
    return os.path.join(bacheca.cartella_di(utente), NOME)


def leggi(utente):
    if not utente:
        return {}
    try:
        with open(_dove(utente), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (IOError, OSError, ValueError):
        return {}


def scrivi(utente, email="", quando=""):
    """Segna l'email. Quella vecchia si sovrascrive: WorkOS e' la fonte.

    Chi cambia indirizzo da WorkOS deve ricevere i promemoria al nuovo,
    senza passare di qui.
    """
    if not utente:
        return {}
    vecchio = leggi(utente)
    d = dict(vecchio)
    if email:
        d["email"] = str(email)[:200]
    if quando and not d.get("dal"):
        d["dal"] = quando
    f = _dove(utente)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    tmp = f + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fp:
        json.dump(d, fp, ensure_ascii=False)
    os.replace(tmp, f)
    return d


def email_di(utente):
    return (leggi(utente) or {}).get("email") or ""


def tutti():
    """Gli utenti che hanno una cartella: [(utente, email)].

    Serve al giro dei promemoria, che deve passare da tutte le bacheche e
    non solo da quella di casa.
    """
    base = os.path.join(str(bacheca.CARTELLA), "bacheche")
    try:
        nomi = sorted(os.listdir(base))
    except (IOError, OSError):
        return []
    fuori = []
    for u in nomi:
        if os.path.isdir(os.path.join(base, u)):
            fuori.append((u, email_di(u)))
    return fuori
