"""La bacheca che vive sul disco dello Sprite, non nel browser.

Un file solo, /data/bacheca.json, con dentro il salvataggio v7 e un numero di
revisione. La pagina lo legge all'avvio e lo rimanda quando cambia; l'agente ci
scrive dentro mentre nessuno guarda. Chi scrive con una revisione vecchia si
prende un 409: l'ultimo che scrive vince, ma sa di aver vinto.

Niente database: un file di qualche centinaio di kB su un disco durevole e' il
posto giusto per una bacheca di post-it, e sopravvive a uno Sprite che dorme.
"""

import json
import logging
import os
import re
import threading
from pathlib import Path

import jsonschema

log = logging.getLogger("stick-note")

CARTELLA = Path(os.environ.get("DATI", "/data"))
RADICE = Path(__file__).resolve().parent.parent
SCHEMA = RADICE / "bacheca" / "schema" / "stick-note-v7.schema.json"

_serratura = threading.Lock()
_schema = None


class Conflitto(Exception):
    """Qualcuno ha scritto prima di te: la tua revisione non e' piu' l'ultima."""

    def __init__(self, rev):
        super().__init__("revisione {} non e' piu' l'ultima".format(rev))
        self.rev = rev


class NonValido(Exception):
    """Il salvataggio non rispetta lo schema v7."""


NOME_OK = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def cartella_di(utente=None, spazio=""):
    """Dove stanno le cose di uno.

    Senza utente e' la cartella di sempre: la bacheca del padrone di casa,
    quella che l'agente riempie da Box e che il token di prima apre. Cosi'
    l'automation e chi aveva gia' un link non si accorgono di niente.

    Con un utente e' una cartella sua, dentro bacheche/. Il nome arriva da
    fuori (lo da' WorkOS), quindi si controlla: un "../.." qui dentro
    vorrebbe dire leggere la bacheca di un altro.

    Uno puo' avere piu' bacheche - lavoro, casa, un corso - e quelle in
    piu' stanno in s/<spazio>. Senza spazio si resta dove si e' sempre
    stati: chi ha gia' una bacheca non se la vede spostare, e non serve
    nessuna migrazione.
    """
    if not utente:
        base = CARTELLA
    else:
        u = str(utente)
        if not NOME_OK.match(u):
            raise ValueError("nome utente che non mi piace")
        base = CARTELLA / "bacheche" / u
    if not spazio:
        return base
    sp = str(spazio)
    if not NOME_OK.match(sp):
        raise ValueError("nome bacheca che non mi piace")
    return base / "s" / sp


def file_bacheca(utente=None, spazio=""):
    return cartella_di(utente, spazio) / "bacheca.json"


def vuota():
    """Un salvataggio v7 valido e vuoto: la bacheca appena nata."""
    return {"app": "stick-note", "versione": 7, "gruppi": [], "categorie": [],
            "miei": [], "immagini": {}, "viste": [], "vista": ""}


def schema():
    global _schema
    if _schema is None:
        _schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    return _schema


def valida(salvataggio):
    """Solleva NonValido se il salvataggio non sta nello schema v7."""
    try:
        jsonschema.validate(salvataggio, schema())
    except jsonschema.ValidationError as e:
        posto = "/".join(str(x) for x in e.absolute_path) or "(radice)"
        raise NonValido("{}: {}".format(posto, e.message))


def leggi(utente=None, spazio=""):
    """Torna (rev, salvataggio). Senza file: (0, bacheca vuota)."""
    percorso = file_bacheca(utente, spazio)
    if not percorso.exists():
        return 0, vuota()
    try:
        dentro = json.loads(percorso.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return 0, vuota()
    if not isinstance(dentro, dict) or not isinstance(dentro.get("salvataggio"), dict):
        return 0, vuota()
    rev = dentro.get("rev")
    return (rev if isinstance(rev, int) and rev >= 0 else 0), dentro["salvataggio"]


def cancella_tutto(utente):
    """Via la cartella di chi se ne va, con dentro tutto quello che c'era.

    Chi chiude il profilo si aspetta che sparisca, non che resti "per
    sicurezza" su un disco che non controlla. La cartella di casa non si
    tocca: quella e' lo Sprite, non un profilo.

    Torna quanti file ha buttato, cosi' chi chiama puo' dirlo.
    """
    if not utente:
        raise ValueError("la bacheca di casa non si cancella")
    dove = cartella_di(utente)                   # controlla gia' il nome
    if dove == CARTELLA:
        raise ValueError("la bacheca di casa non si cancella")
    with _serratura:
        if not dove.exists():
            return 0
        quanti = 0
        for p in sorted(dove.rglob("*"), key=lambda x: len(str(x)), reverse=True):
            if p.is_file():
                p.unlink()
                quanti += 1
            elif p.is_dir():
                p.rmdir()
        dove.rmdir()
        return quanti


def scrivi(salvataggio, rev_attesa=None, utente=None, spazio=""):
    """Salva e torna la revisione nuova.

    rev_attesa=None scrive e basta (e' l'agente, che e' l'unico a scrivere in
    quel momento). Con un numero, scrive solo se e' ancora l'ultima revisione,
    altrimenti alza Conflitto.
    """
    valida(salvataggio)
    with _serratura:
        rev, _ = leggi(utente, spazio)
        if rev_attesa is not None and int(rev_attesa) != rev:
            raise Conflitto(rev)
        nuova = rev + 1
        cartella_di(utente, spazio).mkdir(parents=True, exist_ok=True)
        temporaneo = file_bacheca(utente, spazio).with_suffix(".json.tmp")
        temporaneo.write_text(
            json.dumps({"rev": nuova, "salvataggio": salvataggio},
                       ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8")
        os.replace(temporaneo, file_bacheca(utente, spazio))  # o il vecchio o il nuovo, mai mezzo
        return nuova


def _nome(x):
    """Il nome come si confronta: spazi normali, maiuscole indifferenti."""
    return " ".join(str(x or "").split()).casefold()


def fondi(salvataggio, pezzi):
    """I pezzi nuovi, ma attaccati a quello che c'e' gia'.

    Senza questo, ogni giro dell'agente fonda un gruppo nuovo con lo stesso
    nome del giro prima: dopo una giornata a un giro ogni quarto d'ora la
    bacheca e' una fila di "Da Box - 28 dicembre" tutti uguali. Il convertitore
    non puo' farlo da solo, perche' non vede la bacheca: vede solo la bozza.

    Un gruppo che esiste gia' si riusa, e con lui le sue categorie e la sua
    vista; gli stick si rimappano. Gli stick non si fondono mai fra loro,
    nemmeno con lo stesso titolo: due appunti simili sono comunque due appunti,
    e buttarne via uno vorrebbe dire perdere quello che diceva.

    Torna (pezzi rimappati, id dei gruppi toccati, quanti gruppi fusi).
    """
    gia_gruppi = {}
    for g in (salvataggio.get("gruppi") or []):
        gia_gruppi.setdefault(_nome(g.get("name")), g.get("id"))

    # (gruppo, nome categoria) -> id, sia di quelle che c'erano sia di quelle nuove
    gia_cat = {}
    for c in (salvataggio.get("categorie") or []):
        gia_cat.setdefault((c.get("grp"), _nome(c.get("name"))), c.get("id"))

    g_nuovi, altro_g, fusi = [], {}, 0
    for g in (pezzi.get("gruppi") or []):
        vecchio = gia_gruppi.get(_nome(g.get("name")))
        if vecchio:
            altro_g[g["id"]] = vecchio
            fusi += 1
        else:
            gia_gruppi[_nome(g.get("name"))] = g["id"]
            g_nuovi.append(g)

    c_nuove, altro_c = [], {}
    for c in (pezzi.get("categorie") or []):
        grp = altro_g.get(c.get("grp"), c.get("grp"))
        chiave = (grp, _nome(c.get("name")))
        vecchia = gia_cat.get(chiave)
        if vecchia:
            altro_c[c["id"]] = vecchia
        else:
            gia_cat[chiave] = c["id"]
            c_nuove.append({**c, "grp": grp})

    miei = [{**m, "grp": altro_g.get(m.get("grp"), m.get("grp")),
             "cat": altro_c.get(m.get("cat"), m.get("cat"))}
            for m in (pezzi.get("miei") or [])]

    # la vista di un gruppo fuso esiste gia': quella nuova sarebbe un doppione
    viste = [v for v in (pezzi.get("viste") or []) if v.get("sel") not in altro_g]

    toccati = [g["id"] for g in g_nuovi] + sorted(set(altro_g.values()))
    return ({"gruppi": g_nuovi, "categorie": c_nuove, "miei": miei, "viste": viste},
            toccati, fusi)


def unisci(pezzi, anche_qui=True):
    """Appende alla bacheca i pezzi che arrivano dal convertitore.

    Gruppi, categorie, stick e viste nuovi si aggiungono in fondo: gli id sono
    appena stati inventati, quindi non si scontrano con niente. Torna
    (rev, quanti stick).

    anche_qui: i gruppi nuovi entrano anche nella vista che stai guardando, in
    coda ai filtri. Hanno gia' la loro vista, ma se l'agente scrive mentre sei
    davanti alla bacheca, la roba nuova deve comparire dove guardi tu, non in
    una vista che devi andare a cercare.
    """
    with _serratura:
        rev, salvataggio = leggi()
        corrente = salvataggio.get("vista") or ""
        pezzi, toccati, fusi = fondi(salvataggio, pezzi)
        if fusi:
            log.info("unisci: %d gruppi riusati invece di rifarli", fusi)
        for chiave in ("gruppi", "categorie", "miei", "viste"):
            dentro = salvataggio.get(chiave)
            if not isinstance(dentro, list):
                dentro = []
            salvataggio[chiave] = dentro + list(pezzi.get(chiave) or [])
        if not corrente and salvataggio["viste"]:
            # bacheca appena nata: la prima vista diventa quella che si apre.
            # Va scelta prima di allargarla, o al primo giro resta a mostrare
            # un gruppo solo e l'app le mette in titolo i nomi di quelli dentro.
            corrente = salvataggio["viste"][0]["id"]
            salvataggio["vista"] = corrente
        if anche_qui and corrente:
            nuovi = toccati          # anche i gruppi riusati: la roba nuova sta li'
            for v in salvataggio["viste"]:
                if v.get("id") != corrente:
                    continue
                dentro = [x for x in str(v.get("sel") or "").split(",") if x]
                v["sel"] = ",".join(dentro + [g for g in nuovi if g not in dentro])
        salvataggio.setdefault("app", "stick-note")
        salvataggio["versione"] = 7
        valida(salvataggio)
        rev_nuova = rev + 1
        CARTELLA.mkdir(parents=True, exist_ok=True)
        temporaneo = file_bacheca().with_suffix(".json.tmp")
        temporaneo.write_text(
            json.dumps({"rev": rev_nuova, "salvataggio": salvataggio},
                       ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8")
        os.replace(temporaneo, file_bacheca())
        return rev_nuova, len(pezzi.get("miei") or [])


def token_giusto(intestazione):
    """Il token dell'ambiente contro quello dell'intestazione.

    Un TOKEN vuoto NON apre la porta a tutti. Prima era cosi' - "nessun
    token, nessun controllo" - e voleva dire che bastava una variabile
    persa in un riavvio perche' la bacheca diventasse di chiunque, senza
    che niente lo dicesse. Una configurazione a meta' deve chiudere, non
    aprire.

    Per provare in locale si dice a voce alta: SENZA_TOKEN=1.
    """
    atteso = os.environ.get("TOKEN", "").strip()
    if not atteso:
        return os.environ.get("SENZA_TOKEN", "").strip() == "1"
    dato = str(intestazione or "").strip()
    if dato.lower().startswith("bearer "):
        dato = dato[7:].strip()
    return _uguali(dato, atteso)


def _uguali(a, b):
    """Confronto a tempo costante, cosi' il token non si indovina a tentativi."""
    if len(a) != len(b):
        return False
    diverso = 0
    for x, y in zip(a, b):
        diverso |= ord(x) ^ ord(y)
    return diverso == 0
