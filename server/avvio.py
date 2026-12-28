"""Il server che gira sullo Sprite.

Prende l'app del backend dal sottomodulo (crea_app, intatta: onboarding,
ingest, nota, dettatura) e le attacca accanto le rotte nuove, quelle che
servono perche' la bacheca viva sul server invece che solo nel browser.

Niente di quello che c'e' in bacheca/ viene modificato: crea_app accetta da
fuori le funzioni che parlano col mondo, e FastAPI accetta rotte aggiunte dopo.
"""

import json
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE / "bacheca" / "server"))   # prima dell'import qui sotto

from app.main import crea_app                                       # noqa: E402
from fastapi import Body, Header, HTTPException                     # noqa: E402
from fastapi.responses import HTMLResponse                           # noqa: E402
from fastapi.staticfiles import StaticFiles                          # noqa: E402

from . import bacheca                                                # noqa: E402

app = crea_app()
SITO = RADICE / "sito"
PAGINA = SITO / "index.html"
SEGNAPOSTO = '<script type="application/json" id="bacheca-server">{"rev":0}</script>'


def _controlla(token):
    if not bacheca.token_giusto(token):
        raise HTTPException(401, "token mancante o sbagliato")


@app.get("/api/bacheca")
def leggi_bacheca():
    """La bacheca com'e' adesso, con la sua revisione.

    Si legge senza token: una bacheca si guarda. Per cambiarla ci vuole."""
    rev, salvataggio = bacheca.leggi()
    return {"rev": rev, "salvataggio": salvataggio}


@app.post("/api/bacheca")
def scrivi_bacheca(corpo: dict = Body(...), authorization: str = Header("")):
    """Rimanda su la bacheca. Serve la revisione che hai letto: se nel
    frattempo l'agente ha scritto, torna 409 con quella giusta."""
    _controlla(authorization)
    salvataggio = corpo.get("salvataggio")
    if not isinstance(salvataggio, dict):
        raise HTTPException(400, "manca il salvataggio")
    rev = corpo.get("rev")
    if not isinstance(rev, int) or rev < 0:
        raise HTTPException(400, "manca la revisione")
    try:
        nuova = bacheca.scrivi(salvataggio, rev_attesa=rev)
    except bacheca.Conflitto as e:
        raise HTTPException(409, detail={"rev": e.rev, "motivo": "revisione vecchia"})
    except bacheca.NonValido as e:
        raise HTTPException(422, "salvataggio non valido: {}".format(e))
    return {"rev": nuova}


@app.get("/", response_class=HTMLResponse)
def pagina():
    """La bacheca, con dentro gia' i dati.

    Invece di far partire l'app vuota e poi riempirla con una richiesta, il
    salvataggio viaggia dentro la pagina: si apre piena, senza un lampo.
    """
    if not PAGINA.exists():
        raise HTTPException(503, "la pagina non e' stata costruita: python costruisci.py")
    testo = PAGINA.read_text(encoding="utf-8")
    rev, salvataggio = bacheca.leggi()
    dentro = json.dumps({"rev": rev, "salvataggio": salvataggio},
                        ensure_ascii=False, separators=(",", ":"))
    dentro = dentro.replace("</", "<\\/")          # niente </script> dentro lo script
    testo = testo.replace(
        SEGNAPOSTO,
        '<script type="application/json" id="bacheca-server">' + dentro + "</script>", 1)
    return HTMLResponse(testo, headers={"cache-control": "no-store"})


# il resto della cartella (se un giorno ci sara' altro). Va montato per ultimo,
# se no si mangia le rotte qui sopra.
if SITO.is_dir():
    app.mount("/", StaticFiles(directory=str(SITO), html=True), name="sito")
