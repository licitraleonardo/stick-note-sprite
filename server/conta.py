# -*- coding: utf-8 -*-
"""Quante volte, quali cose, com'e' andata. Niente di piu'.

Serve a sapere se la demo la sta usando qualcuno e cosa prova: quante
visite, quante persone, quante volte e' partito l'agente, cos'e' andato
storto. Sta qui in chiaro apposta - un conteggio nascosto in un repo
pubblico e' una brutta cosa trovata da qualcun altro, e questo conta
cose che si possono dire a voce.

Cosa NON entra, e non perche' sia difficile:
  - il testo degli stick, le domande all'agente, i nomi dei file;
  - le email, le query degli indirizzi (dentro ci sono gli id delle
    bacheche), i corpi delle richieste, gli indirizzi IP.
Dentro ci va l'identificativo dell'utente, che e' gia' uno pseudonimo
di WorkOS e qui serve solo a contare le persone invece delle richieste.

Un file al giorno, nei dati dello Sprite, che nel repo non finisce mai.
"""
import json
import os
import re
import time
from datetime import datetime

from . import bacheca

CARTELLA = "metriche"
TETTO = 5 * 1024 * 1024        # oltre, quel giorno smette: il disco e' piccolo
GIORNI = 14                    # quanto si tiene

# Gli identificativi dentro il percorso: senza toglierli ogni bacheca
# sarebbe una rotta diversa e non si conterebbe piu' niente.
_ID = re.compile(r"/(?:[0-9a-fA-F][0-9a-fA-F-]{7,}|user_[A-Za-z0-9]+|\d+)(?=/|$)")


def rotta(percorso):
    """Il percorso senza gli identificativi: /api/fonte/ab12 -> /api/fonte/*"""
    return _ID.sub("/*", str(percorso or ""))[:80]


def statico(percorso):
    """I file (.js, .css, .png) non si contano: sono rumore, non visite."""
    return "." in str(percorso or "").rsplit("/", 1)[-1]


def _cartella():
    return os.path.join(str(bacheca.CARTELLA), CARTELLA)


def _dove(giorno):
    return os.path.join(_cartella(), giorno + ".jsonl")


def oggi():
    return datetime.now().strftime("%Y-%m-%d")


def segna(rotta_, verso="GET", stato=200, ms=0, chi=""):
    """Una riga, e se qualcosa va storto si tace: contare non e' servire."""
    try:
        f = _dove(oggi())
        os.makedirs(os.path.dirname(f), exist_ok=True)
        try:
            if os.path.getsize(f) > TETTO:
                return False
        except OSError:
            pass
        riga = {"t": datetime.now().strftime("%H:%M"), "v": str(verso)[:6],
                "r": str(rotta_)[:80], "s": int(stato), "ms": int(ms)}
        if chi:
            riga["u"] = str(chi)[:40]
        with open(f, "a", encoding="utf-8") as fp:
            fp.write(json.dumps(riga, ensure_ascii=False) + "\n")
        return True
    except Exception:
        return False


def _giorni():
    try:
        nomi = [n[:-6] for n in os.listdir(_cartella()) if n.endswith(".jsonl")]
    except OSError:
        return []
    return sorted(nomi)


def pulisci(tieni=GIORNI):
    """I giorni vecchi vanno via da soli: non servono a nessuno."""
    vecchi = _giorni()[:-tieni] if tieni > 0 else []
    for g in vecchi:
        try:
            os.remove(_dove(g))
        except OSError:
            pass
    return len(vecchi)


def riassunto(quanti=7):
    """Per giorno: quante richieste, quante persone, cosa si e' rotto."""
    fuori = []
    for g in _giorni()[-quanti:]:
        righe = []
        try:
            with open(_dove(g), encoding="utf-8") as fp:
                for r in fp:
                    try:
                        righe.append(json.loads(r))
                    except ValueError:
                        pass
        except OSError:
            continue
        rotte, persone, rotti, tempi = {}, set(), 0, []
        for r in righe:
            k = r.get("r") or "?"
            rotte[k] = rotte.get(k, 0) + 1
            if r.get("u"):
                persone.add(r["u"])
            if int(r.get("s") or 0) >= 400:
                rotti += 1
            tempi.append(int(r.get("ms") or 0))
        fuori.append({
            "giorno": g, "richieste": len(righe), "persone": len(persone),
            "rotti": rotti,
            "ms_medio": int(sum(tempi) / len(tempi)) if tempi else 0,
            # le prime dodici bastano: la coda sono i dettagli di un giro solo
            "rotte": dict(sorted(rotte.items(), key=lambda x: -x[1])[:12]),
        })
    return {"giorni": fuori}
