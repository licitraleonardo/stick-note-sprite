"""Il giro: guarda la cartella su Box, legge quello che non ha mai letto, e
mette gli stick nella bacheca.

Il lavoro vero - capire cosa c'e' dentro un PDF, raggrupparlo, scrivere i
post-it - lo fa il grafo "carica e riassumi" che sta nel sottomodulo, uguale a
quando lo lanci tu dal pulsante. Qui c'e' solo quello che cambia: i file
arrivano da una cartella invece che da una finestra di dialogo, e il risultato
finisce sul disco invece che nel browser.

Chi e' gia' stato letto sta in visti.json, accanto alla bacheca: cosi' l'agente
puo' passare ogni quarto d'ora senza rifare dieci volte lo stesso stick.
"""

import datetime
import json
import sys
from pathlib import Path

from . import bacheca, box, converti, deepgram

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE / "bacheca" / "server"))

MESI = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre")


def file_visti(utente=None):
    """Chi ha il suo Box ha i suoi file letti: la cartella e' un'altra."""
    return bacheca.cartella_di(utente) / "visti.json"


def visti(utente=None):
    try:
        dentro = json.loads(file_visti(utente).read_text(encoding="utf-8"))
        return dentro if isinstance(dentro, dict) else {}
    except (ValueError, OSError):
        return {}


def segna(nuovi, utente=None):
    dentro = visti(utente)
    quando = datetime.datetime.now().isoformat(timespec="seconds")
    for f in nuovi:
        dentro[f["id"]] = {"nome": f["nome"], "quando": quando}
    f = file_visti(utente)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(dentro, ensure_ascii=False, indent=1), encoding="utf-8")


def etichetta_di_oggi():
    oggi = datetime.date.today()
    return "Da Box - {} {}".format(oggi.day, MESI[oggi.month - 1])


def contesto(salvataggio, per_gruppo=10):
    """I gruppi che ci sono gia', come li vuole il prompt: cosi' il modello non
    rifa' da capo quello che c'e' e usa le categorie che gia' usi tu."""
    categorie = {}
    for c in salvataggio.get("categorie") or []:
        categorie.setdefault(c.get("grp"), []).append(c.get("name"))
    titoli = {}
    for m in salvataggio.get("miei") or []:
        dentro = titoli.setdefault(m.get("grp"), [])
        if len(dentro) < per_gruppo:
            dentro.append(m.get("k"))
    return [{"nome": g.get("name"), "categorie": categorie.get(g.get("id"), []),
             "titoli": titoli.get(g.get("id"), [])}
            for g in (salvataggio.get("gruppi") or []) if g.get("name")]


def giro(limite=6, cartella=None, grafo=None, chiedi=None, trascrivi=None,
         cliente=None, etichetta=None):
    """Un giro intero. Torna cosa ha fatto, in modo che si possa raccontare.

    limite: quanti file per volta. Meglio pochi e spesso che tutta la cartella
    in un colpo: un giro che fallisce a meta' non ha letto niente, e i file
    restano li' per il giro dopo.
    """
    tutti = box.da_leggere(cartella, cliente=cliente)
    gia = visti()
    nuovi = [f for f in tutti if f["id"] not in gia][:limite]
    if not nuovi:
        return {"letti": [], "stick": 0, "rev": bacheca.leggi()[0],
                "in_cartella": len(tutti), "motivo": "niente di nuovo"}

    arrivati, saltati = [], []
    for f in nuovi:
        try:
            arrivati.append({"nome": f["nome"], "media": f["media"],
                             "dati": box.scarica(f["id"], cliente=cliente),
                             "_box": f["id"]})
        except Exception as e:                      # un file rotto non ferma gli altri
            saltati.append({"nome": f["nome"], "perche": str(e)})
    arrivati_ok = [a for a in arrivati if a["dati"]]
    if not arrivati_ok:
        return {"letti": [], "stick": 0, "rev": bacheca.leggi()[0],
                "in_cartella": len(tutti), "saltati": saltati,
                "motivo": "nessun file leggibile"}

    rev, salvataggio = bacheca.leggi()
    if grafo is None:
        from app.ingest import crea_grafo       # il grafo del sottomodulo, intatto
        if trascrivi is None and deepgram.disponibile():
            trascrivi = deepgram.trascrivi      # le note vocali le legge Deepgram
        grafo = crea_grafo(chiedi=chiedi, trascrivi=trascrivi)

    # al grafo va quello che il grafo si aspetta: l'id di Box resta di qua
    per_grafo = [{"nome": a["nome"], "media": a["media"], "dati": a["dati"]}
                 for a in arrivati_ok]
    fuori = grafo.invoke({"arrivati": per_grafo, "testo": "",
                          "contesto": contesto(salvataggio),
                          "vista": etichetta or etichetta_di_oggi()})
    errore = fuori.get("errore") or fuori.get("errori")
    if errore:
        raise RuntimeError("il grafo si e' fermato: {}".format(errore))
    bozza = fuori.get("bozza")
    if not isinstance(bozza, dict):
        raise RuntimeError("il grafo non ha prodotto nessuna bozza")

    # da dove viene ogni stick: stesso ordine in cui i file sono andati al modello
    fonti = [{"n": a["nome"], "u": "/api/fonte/{}".format(a["_box"])}
             for a in arrivati_ok]
    pezzi = converti.bozza_a_v7(bozza, etichetta=etichetta or etichetta_di_oggi(),
                                fonti=fonti)
    rev, quanti = bacheca.unisci(pezzi)
    letti = [a["nome"] for a in arrivati_ok]
    segna([f for f in nuovi if f["nome"] in letti])

    return {"letti": letti, "stick": quanti, "rev": rev,
            "gruppi": [g["name"] for g in pezzi["gruppi"]],
            "in_cartella": len(tutti), "saltati": saltati,
            "costo": round(float(fuori.get("costo") or 0), 4)}
