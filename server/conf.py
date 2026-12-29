"""Le impostazioni che si cambiano senza ricreare il servizio.

Le variabili d'ambiente di un servizio Sprites si danno quando lo si crea:
per cambiarne una bisognerebbe rifare il servizio, cioe' rischiare l'URL
pubblico per un indirizzo email. Quindi: prima l'ambiente - che resta il
posto giusto per le cose decise una volta - e poi un file sul disco
durevole, che si scrive e si rilegge quando si vuole.
"""

import json
import os

from . import bacheca

NOME = "impostazioni.json"


def tutte():
    try:
        with open(str(bacheca.CARTELLA / NOME), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def valore(nome, difetto=""):
    """L'ambiente vince sul file: se una cosa e' nel servizio, e' voluta li'."""
    dalla_macchina = os.environ.get(nome, "").strip()
    if dalla_macchina:
        return dalla_macchina
    v = tutte().get(nome)
    return str(v).strip() if v is not None else difetto


def scrivi(nuove):
    """Cambia solo le chiavi passate, lascia stare le altre."""
    d = tutte()
    for k, v in nuove.items():
        if v is None:
            d.pop(k, None)
        else:
            d[k] = str(v)
    p = bacheca.CARTELLA / NOME
    tmp = str(p) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
    os.replace(tmp, str(p))
    return d


def in_ambiente():
    """Mette nell'ambiente le impostazioni MAIUSCOLE che non ci sono gia'.

    Serve al sottomodulo, che legge la sua configurazione da os.environ e
    non sa che qui c'e' un file. Quello che la macchina dice gia' vince:
    il file e' il posto dove si scrive senza ricreare il servizio, non un
    modo per scavalcare l'ambiente. Torna le chiavi copiate.
    """
    messe = []
    for chiave, valore in (tutte() or {}).items():
        if chiave.isupper() and chiave not in os.environ and isinstance(valore, str):
            os.environ[chiave] = valore
            messe.append(chiave)
    return messe
