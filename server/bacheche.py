"""Piu' bacheche per lo stesso account.

Uno che entra ha una bacheca; se gli serve tenere separate due cose -
il lavoro e un corso, un cliente e un altro - ne apre un'altra. Sono
separate per davvero: file diversi, revisioni diverse, niente in comune
se non chi le apre.

La prima si chiama "principale" e non e' in s/: sta dove la bacheca di
quell'utente e' sempre stata. Cosi' chi ne ha gia' una non se la vede
spostare, e non c'e' nessuna migrazione da fare - che e' il genere di
cosa che si rompe una volta sola, e ti porta via i dati.

Quella scelta pero' le aveva tolto due cose che le altre hanno: il nome
non si cambiava ("si chiama come l'account") e non si buttava. Da fuori
sembrava un difetto, e lo era. Adesso il suo nome sta in elenco.json
come le altre, e buttarla vuol dire prendere la bacheca che viene dopo
e portarla al suo posto: chi guarda vede sparire quella che voleva
buttare, e i percorsi restano quelli di sempre.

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


def _dentro(utente):
    """Il file com'e': {"prima": nome o "", "altre": [...]}.

    Una volta era solo la lista delle altre. Un file vecchio si legge
    ancora, e diventa questa forma alla prima scrittura.
    """
    try:
        with open(str(_file(utente)), encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return {"prima": "", "altre": []}
    if isinstance(d, list):
        return {"prima": "", "altre": d}
    if isinstance(d, dict):
        a = d.get("altre")
        return {"prima": pulisci(d.get("prima")),
                "altre": a if isinstance(a, list) else []}
    return {"prima": "", "altre": []}


def _leggi(utente):
    return _dentro(utente)["altre"]


def _scrivi(utente, elenco, prima=None):
    d = _dentro(utente)
    d["altre"] = elenco
    if prima is not None:
        d["prima"] = pulisci(prima)
    bacheca.cartella_di(utente).mkdir(parents=True, exist_ok=True)
    p = _file(utente)
    tmp = str(p) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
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
    d = _dentro(utente)
    fuori = [{"id": PRINCIPALE, "nome": d["prima"] or come_si_chiama_la_prima,
              "prima": True}]
    for v in d["altre"]:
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
        # La prima non ha uno spazio nel percorso, ma un nome si': sta
        # nel file dell'elenco, accanto a quelli delle altre.
        buono = pulisci(nome)
        if not buono:
            raise ValueError("un nome ci vuole")
        _scrivi(utente, _leggi(utente), prima=buono)
        return {"id": PRINCIPALE, "nome": buono, "prima": True}
    dentro = _leggi(utente)
    for v in dentro:
        if v.get("id") == spazio:
            v["nome"] = pulisci(nome) or "Senza nome"
            _scrivi(utente, dentro)
            return v
    raise ValueError("questa bacheca non c'e'")


def togli(utente, spazio):
    """Via una bacheca, con i suoi file.

    La prima si butta come le altre, se ce n'e' almeno un'altra: il suo
    posto nel percorso resta - e' quello di sempre - ma dentro ci va la
    bacheca che viene dopo, che sparisce da s/. Da fuori: hai buttato
    quella che volevi buttare, le altre sono tutte li'.

    L'ultima no: una bacheca sola che si butta lascia un account senza
    niente, e quello si chiama chiudere il profilo.
    """
    if not spazio:
        return _togli_la_prima(utente)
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


def _togli_la_prima(utente):
    """La prima se ne va e al suo posto sale quella dopo."""
    d = _dentro(utente)
    altre = d["altre"]
    if not altre:
        raise ValueError("e' l'ultima bacheca: si chiude il profilo")
    sale = altre[0]
    casa = bacheca.cartella_di(utente)
    da = bacheca.cartella_di(utente, str(sale["id"]))
    suo = casa / "bacheca.json"
    if suo.exists():
        suo.unlink()
    nuovo = da / "bacheca.json"
    if nuovo.exists():
        os.replace(str(nuovo), str(suo))
    if da.exists():
        for q in sorted(da.rglob("*"), key=lambda x: len(str(x)), reverse=True):
            if q.is_file():
                q.unlink()
            elif q.is_dir():
                q.rmdir()
        da.rmdir()
    _scrivi(utente, altre[1:], prima=sale.get("nome") or "")
    return len(altre)
