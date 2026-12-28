"""Da bozza dell'agente a pezzi di salvataggio v7 di Stick Note.

Il convertitore vero e proprio resta quello JavaScript dentro la bacheca
(bozzaToBackup): sa le immagini, le viste della bozza e la fusione per nome, ed
e' il convertitore di chi lavora a mano. Questo fa il minimo che serve
all'agente quando scrive da solo: un gruppo nuovo per ogni giro, con le sue
categorie, i suoi stick e una vista che lo mostra. Niente immagini, niente
fusione: cosi' due giri non si pestano i piedi.

Lo schema di partenza e' bacheca/schema/bozza.schema.json, quello di arrivo
bacheca/schema/stick-note-v7.schema.json.
"""

import random
import re
import time
import unicodedata

# gli stessi otto colori della bacheca (PALETTE in app/stick-note.html)
PALETTE = ["#FFF1A8", "#CFF0D8", "#FFD6E0", "#CFE4FF",
           "#FFDDB8", "#B8EBE3", "#F3D1FF", "#FFC4C4"]

_contatore = 0


def norm(s):
    """Minuscolo, senza accenti, senza spazi ai bordi: per confrontare i nomi."""
    testo = unicodedata.normalize("NFD", str(s or "").lower())
    return "".join(c for c in testo if not unicodedata.combining(c)).strip()


def taglia(v, n):
    """Stringa ripulita e tagliata a n caratteri (tagliaB nel JavaScript)."""
    return str("" if v is None else v).strip()[:n]


def uid(prefisso):
    """Un id come quelli dell'app: prefisso + tempo + contatore + tre a caso."""
    global _contatore
    _contatore += 1
    return "{}{}{}{}".format(
        prefisso,
        _base36(int(time.time() * 1000)),
        _base36(_contatore),
        "".join(random.choice("0123456789abcdefghijklmnopqrstuvwxyz") for _ in range(3)),
    )


def _base36(n):
    cifre = "0123456789abcdefghijklmnopqrstuvwxyz"
    if n == 0:
        return "0"
    fuori = ""
    while n:
        n, resto = divmod(n, 36)
        fuori = cifre[resto] + fuori
    return fuori


def colore_libero(usati):
    """Il primo colore della palette che nessuno ha ancora preso."""
    presi = [c.lower() for c in usati]
    for c in PALETTE:
        if c.lower() not in presi:
            return c
    return PALETTE[len(usati) % len(PALETTE)]


def is_nota(nome):
    """'Nota' e i suoi sinonimi: e' la categoria predefinita, non si ricrea."""
    return norm(nome) in ("nota", "note", "mio", "miei")


def righe_lista(corpo):
    """Le righe di un elenco, senza trattini e senza righe vuote."""
    righe = []
    for riga in str(corpo or "").split("\n"):
        riga = re.sub(r"^\s*[-*\u2022]\s+", "", riga).strip()
        if riga:
            righe.append(riga)
    return righe


def sembra_lista(corpo):
    """Piu' righe e tutte col trattino: e' un elenco anche se non lo dice."""
    righe = [r for r in str(corpo or "").split("\n") if r.strip()]
    return len(righe) > 1 and all(re.match(r"^\s*[-*\u2022]\s+\S", r) for r in righe)


GENERICI = ("", "generale", "generico", "appunti", "note", "varie", "altro",
            "documenti", "senza nome", "file", "miscellanea")


def bozza_a_v7(bozza, etichetta=None, fonti=None):
    """Torna {gruppi, categorie, miei, viste}, pronti da unire alla bacheca.

    etichetta: un nome di ripiego, per esempio "Da Box - 28 dicembre". Si usa
    solo se il modello non ne ha trovato uno suo, e solo quando il gruppo e'
    uno: il nome che sceglie lui dice di cosa si parla, e soprattutto gli
    permette di riusare un gruppo che esiste gia' (il contesto glieli passa).
    Sovrascriverlo con la data, come si faceva prima, significava buttare via
    quel lavoro e ritrovarsi ogni giro con un gruppo nuovo uguale al vecchio.
    """
    bozza = bozza if isinstance(bozza, dict) else {}
    dentro = bozza.get("gruppi")
    dentro = [g for g in dentro if isinstance(g, dict)] if isinstance(dentro, list) else []

    gruppi, categorie, miei, viste = [], [], [], []
    visti = {}

    for g in dentro:
        nome = taglia(g.get("nome"), 30)
        if etichetta and len(dentro) == 1 and norm(nome) in GENERICI:
            nome = taglia(etichetta, 30)           # il modello non ha saputo dargliene uno
        if not nome or norm(nome) in visti:
            continue                                   # nomi doppi: tengo il primo
        gid = uid("g")
        visti[norm(nome)] = gid
        gruppi.append({"id": gid, "name": nome})

        per_nome, usati = {}, []
        lista = g.get("categorie")
        for c in lista if isinstance(lista, list) else []:
            if not isinstance(c, dict):
                continue
            cn = taglia(c.get("nome"), 24)
            if not cn or is_nota(cn) or norm(cn) in per_nome:
                continue
            colore = str(c.get("colore") or "").lower()
            ok = next((x for x in PALETTE if x.lower() == colore), None)
            if not ok or colore in usati:
                ok = colore_libero(usati)
            usati.append(ok.lower())
            cid = uid("u")
            per_nome[norm(cn)] = cid
            categorie.append({"id": cid, "grp": gid, "name": cn, "color": ok})

        titoli = {}
        lista = g.get("postit")
        for p in lista if isinstance(lista, list) else []:
            if not isinstance(p, dict):
                continue
            stick = _stick(p, gid, per_nome, titoli, fonti)
            if stick:
                miei.append(stick)

        viste.append({"id": uid("v"), "name": "", "sel": gid,
                      "lay": {"manual": False, "order": [], "size": {}, "open": []},
                      "flt": {"g": [], "c": []}})

    # un gruppo senza stick non serve a nessuno: via lui e via la sua vista
    pieni = {m["grp"] for m in miei}
    gruppi = [g for g in gruppi if g["id"] in pieni]
    rimasti = {g["id"] for g in gruppi}
    categorie = [c for c in categorie if c["grp"] in rimasti]
    viste = [v for v in viste if v["sel"] in rimasti]

    return {"gruppi": gruppi, "categorie": categorie, "miei": miei, "viste": viste}


def _stick(p, gid, per_nome, titoli, fonti=None):
    """Un post-it della bozza come voce di 'miei', o None se e' vuoto."""
    titolo = taglia(p.get("titolo"), 40)
    if not titolo:
        return None
    descrizione = taglia(p.get("descrizione"), 90)

    secs = []
    sezioni = p.get("sezioni")
    for q in (sezioni if isinstance(sezioni, list) else [])[:5]:
        if not isinstance(q, dict):
            continue
        if q.get("tipo") == "immagine":
            continue                                   # le immagini le mette solo l'app
        corpo = str(q.get("testo") or "")
        if not corpo.strip():
            continue
        sez = {"type": "text", "title": taglia(q.get("titolo"), 60), "body": corpo}
        if q.get("tipo") == "elenco" or sembra_lista(corpo):
            sez["stile"] = "lista"
            sez["body"] = "\n".join(righe_lista(corpo))
        secs.append(sez)

    if not secs and not descrizione:
        return None

    if norm(titolo) in titoli:                          # titoli doppi: " (2)", " (3)", ...
        n = 2
        while n < 99:
            suf = " ({})".format(n)
            prova = titolo[:40 - len(suf)] + suf
            if norm(prova) not in titoli:
                titolo = prova
                break
            n += 1

    mid = uid("m")
    titoli[norm(titolo)] = mid
    cat = taglia(p.get("categoria"), 24)
    stick = {"id": mid, "grp": gid, "cat": per_nome.get(norm(cat), "mio"),
             "k": titolo, "t": descrizione, "secs": secs}
    src = _fonti_di(p.get("fonti"), fonti)
    if src:
        stick["src"] = src
    return stick


def _fonti_di(indici, fonti):
    """Da quale file viene questo stick: indici della bozza -> [{n, u}].

    Il modello numera i file nell'ordine in cui glieli abbiamo dati. Un indice
    che non torna si butta via senza far rumore: meglio uno stick senza
    provenienza che uno che manda a leggere il file sbagliato.
    """
    if not fonti or not isinstance(indici, list):
        return []
    fuori, gia = [], set()
    for i in indici[:6]:
        if not isinstance(i, int) or i < 0 or i >= len(fonti) or i in gia:
            continue
        gia.add(i)
        f = fonti[i]
        voce = {"n": taglia(f.get("n"), 120)}
        if f.get("u"):
            voce["u"] = taglia(f.get("u"), 500)
        if voce["n"]:
            fuori.append(voce)
    return fuori
