# -*- coding: utf-8 -*-
"""Quel poco che sappiamo di chi e' entrato: come si chiama, e da quando.

L'email arriva da WorkOS a ogni accesso e serve ai promemoria: senza,
gli stick con una data non avvisano nessuno.

Per un po' qui c'era solo quella, e scritto che bastava. Poi sono
arrivati due account - uno per entrare, un altro aperto su Box - e si
e' visto che una bacheca che non sa dirti con chi sei dentro ti lascia
indovinare. Quindi anche il nome e l'indirizzo della foto, che WorkOS
manda insieme all'email e che prima buttavamo via: non per sapere chi
sei, per potertelo dire.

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


def scrivi(utente, email="", quando="", nome="", foto=""):
    """Segna chi e'. Il vecchio si sovrascrive: WorkOS e' la fonte.

    Chi cambia indirizzo, nome o foto da WorkOS li cambia anche qui al
    primo accesso, senza passare da nessun'altra parte.
    """
    if not utente:
        return {}
    vecchio = leggi(utente)
    d = dict(vecchio)
    if email:
        d["email"] = str(email)[:200]
    if nome:
        d["nome"] = str(nome)[:100]
    if foto:
        d["foto"] = str(foto)[:500]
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


def chi_e(utente):
    """Nome, email e foto, per dire con che account si e' dentro."""
    d = leggi(utente) or {}
    return {"nome": d.get("nome") or "", "email": d.get("email") or "",
            "foto": d.get("foto") or "", "dal": d.get("dal") or ""}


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
