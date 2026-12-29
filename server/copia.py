"""Una copia della bacheca, per email, una volta al giorno.

Il disco dello Sprite e' uno solo. Sopravvive allo spegnersi e
riaccendersi, ma se lo Sprite sparisce se ne va con lui, e non c'e'
nessuno snapshot. Mandarsela per email e' il backup piu' semplice che
esista: niente da configurare, niente da ricordare, e arriva dove si
guarda comunque tutti i giorni.

Si manda SOLO la bacheca di casa. Quelle di chi si iscrive sono sue:
spedirle per email a chi ospita sarebbe una cosa che nessuno ha
chiesto. Se un giorno andranno salvate, andranno salvate altrove.

Nemmeno i vettori: quasi un mega, e si rifanno indicizzando.
"""

import base64
import datetime
import json
import os

from . import bacheca, resend


def _oggi():
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def nome_file(giorno=None):
    return "stick-note-{}.json".format(giorno or _oggi())


def quanta_roba(salvataggio):
    """Due numeri per l'oggetto: quanto c'e' dentro."""
    s = salvataggio or {}
    return len(s.get("miei") or []), len(s.get("gruppi") or [])


def manda(a=None, cliente=None):
    """Spedisce la bacheca di casa come allegato. Torna cosa e' partito."""
    rev, salvataggio = bacheca.leggi(None, "")
    stick, gruppi = quanta_roba(salvataggio)
    # Una bacheca mai usata non e' un dizionario vuoto: e' un salvataggio
    # regolare senza niente dentro. Mandarla vorrebbe dire un'email al
    # giorno che non serve - e, il giorno che qualcosa si rompe, togliere
    # il segnale piu' chiaro che c'e': la copia che non arriva.
    if not stick and not gruppi:
        raise resend.ErroreEmail("la bacheca di casa e' vuota: non mando niente",
                                 "vuota")
    testo = json.dumps({"rev": rev, "salvataggio": salvataggio},
                       ensure_ascii=False, separators=(",", ":"))
    grezzo = testo.encode("utf-8")
    oggetto = "Stick Note: copia del {} ({} stick)".format(_oggi(), stick)
    corpo = ("In allegato la bacheca di casa.\n\n"
             "{} stick, {} gruppi, revisione {}, {} byte.\n\n"
             "Per rimetterla a posto: Carica un salvataggio, "
             "oppure il file dritto in dati/bacheca.json.").format(
                 stick, gruppi, rev, len(grezzo))
    id_email = resend.manda(
        oggetto, corpo, a=a, cliente=cliente,
        allegati=[{"filename": nome_file(),
                   "content": base64.b64encode(grezzo).decode("ascii")}])
    return {"mandata": True, "id": id_email, "stick": stick, "gruppi": gruppi,
            "rev": rev, "byte": len(grezzo), "file": nome_file()}
