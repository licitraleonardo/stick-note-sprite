"""Il tetto di spesa sopravvive al risveglio.

La Quota del sottomodulo sta in memoria, e il suo docstring lo dice chiaro:
si azzera a mezzanotte UTC "ma anche a ogni riavvio". Quando l'app girava
su una macchina sempre accesa era un dettaglio; qui lo Sprite si addormenta
e un'automation lo sveglia ogni quarto d'ora, quindi un tetto che si azzera
a ogni risveglio non e' un tetto.

Questo modulo non cambia la Quota: le si siede accanto. Al momento di
montarla rilegge il conto di oggi dal disco, e dopo ogni mossa che lo
modifica lo riscrive. Se il file e' di ieri lo ignora: ci pensa gia' il
giro di mezzanotte della Quota.
"""

import json
import os
import threading

CAMBIANO = ("prendi", "rendi", "segna_spesa")      # i metodi che toccano il conto


def _oggi():
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def leggi(percorso):
    """Il conto di oggi, o niente se il file manca, e' rotto o e' di ieri."""
    try:
        with open(percorso, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or d.get("giorno") != _oggi():
        return None
    return d


def scrivi(percorso, giorno, usate, spesa):
    """Scrive il conto, senza lasciare un file mezzo scritto se cade la luce."""
    d = {"giorno": giorno, "spesa": round(float(spesa), 6),
         "usate": [[c, t, n] for (c, t), n in sorted(usate.items())]}
    tmp = str(percorso) + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, percorso)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def attacca(q, percorso):
    """Riempie la quota con quello che c'e' sul disco e tiene aggiornato il file.

    Torna quanto si era gia' speso oggi, per poterlo scrivere nel log.
    """
    salvato = leggi(percorso)
    if salvato:
        with q._lock:
            q._giorno = __import__("datetime").date.fromisoformat(salvato["giorno"])
            q._spesa = float(salvato.get("spesa") or 0.0)
            q._usate = {(str(c), str(t)): int(n)
                        for c, t, n in (salvato.get("usate") or []) if n}

    penna = threading.Lock()

    def salva():
        with penna:                                 # il lock della quota e' gia' libero qui
            with q._lock:
                giorno, usate, spesa = q._giorno.isoformat(), dict(q._usate), q._spesa
            scrivi(percorso, giorno, usate, spesa)

    for nome in CAMBIANO:
        vecchio = getattr(q, nome)
        if getattr(vecchio, "_su_disco", False):
            continue                                # gia' attaccato
        setattr(q, nome, _avvolgi(vecchio, salva))

    return (salvato or {}).get("spesa") or 0.0


def _avvolgi(metodo, salva):
    def dentro(*a, **k):
        esito = metodo(*a, **k)
        salva()
        return esito
    dentro._su_disco = True
    return dentro
