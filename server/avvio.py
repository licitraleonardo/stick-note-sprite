"""Il server che gira sullo Sprite.

Prende l'app del backend dal sottomodulo (crea_app, intatta: onboarding,
ingest, nota, dettatura) e le attacca accanto le rotte nuove, quelle che
servono perche' la bacheca viva sul server invece che solo nel browser.

Niente di quello che c'e' in bacheca/ viene modificato: crea_app accetta da
fuori le funzioni che parlano col mondo, e FastAPI accetta rotte aggiunte dopo.
"""

import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE / "bacheca" / "server"))   # prima dell'import qui sotto

from app.main import crea_app                                       # noqa: E402
from fastapi import Body, Header, HTTPException                     # noqa: E402
from fastapi.staticfiles import StaticFiles                          # noqa: E402

from . import bacheca                                                # noqa: E402

app = crea_app()
SITO = RADICE / "sito"


def _controlla(token):
    if not bacheca.token_giusto(token):
        raise HTTPException(401, "token mancante o sbagliato")


@app.get("/api/bacheca")
def leggi_bacheca(authorization: str = Header("")):
    """La bacheca com'e' adesso, con la sua revisione."""
    _controlla(authorization)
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


# la pagina, se e' stata costruita: cosi' bacheca e API stanno sullo stesso
# indirizzo e non c'e' nessun CORS di mezzo. Va montata per ultima, se no si
# mangia le rotte qui sopra.
if SITO.is_dir():
    app.mount("/", StaticFiles(directory=str(SITO), html=True), name="sito")
