# -*- coding: utf-8 -*-
"""Il consumo su disco, cosi' un riavvio non lo azzera.

La Quota di Stick Note tiene il conto in memoria e accetta un archivio:
questo e' l'archivio. Un file solo, riscritto per intero a ogni spesa -
sono poche decine di byte per giorno e al massimo novanta giorni, quindi
non vale la pena di fare di meglio.

Scrittura con rinomina, come il resto di questo server: un riavvio nel
mezzo lascia il file vecchio, non un file a meta'.
"""
import json
import os
import threading

from . import bacheca

NOME = "consumi.json"
VECCHIO = "quota.json"      # com'era prima: solo la giornata in corso
_lock = threading.Lock()


def _dove(nome=NOME):
    return os.path.join(bacheca.cartella_di(), nome)


def _oggi():
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def _da_prima():
    """Il conto di oggi scritto dal meccanismo vecchio, se c'e' ed e' di oggi.

    Prima della storia, il file teneva un giorno solo e lo teneva cosi':
    {"giorno": ..., "spesa": ..., "usate": [...]}. Le prove per persona non
    esistono piu', quindi di quel file serve solo la spesa - ma serve, se no
    cambiare meccanismo a meta' giornata regala a tutti un tetto nuovo.
    """
    try:
        with open(_dove(VECCHIO), encoding="utf-8") as f:
            d = json.load(f)
    except (IOError, OSError, ValueError):
        return {}
    if not isinstance(d, dict) or d.get("giorno") != _oggi():
        return {}
    speso = float(d.get("spesa") or 0)
    return {"giorni": {_oggi(): {"spesa": speso, "chi": {}}}} if speso else {}


class SuDisco(object):
    """Quello che la Quota si aspetta: leggi() e scrivi(stato)."""

    def leggi(self):
        try:
            with open(_dove(), encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and d.get("giorni"):
                return d
        except (IOError, OSError, ValueError):
            pass
        return _da_prima()

    def scrivi(self, stato):
        f = _dove()
        os.makedirs(os.path.dirname(f), exist_ok=True)
        tmp = f + ".tmp"
        with _lock:
            with open(tmp, "w", encoding="utf-8") as fp:
                json.dump(stato, fp, ensure_ascii=False)
            os.replace(tmp, f)
