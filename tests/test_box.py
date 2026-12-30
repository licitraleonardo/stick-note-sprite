"""La cartella su Box, con un Box finto: qui non si chiama niente di vero."""

import sys
from pathlib import Path

import httpx
import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import box                                          # noqa: E402

GATEWAY = "http://sprite.internal/v1/gateway/box/conn-finta"

ELENCO = {"entries": [
    {"type": "folder", "id": "11", "name": "Stick Note"},
    {"type": "file", "id": "22", "name": "appunti.pdf", "size": 1234},
    {"type": "file", "id": "33", "name": "lavagna.png", "size": 50},
    {"type": "file", "id": "44", "name": "nota.m4a", "size": 900},
]}


@pytest.fixture(autouse=True)
def pulito(monkeypatch):
    # Il gateway adesso si chiede a ogni giro invece di essere una
    # costante presa all'avvio: qui gliene diamo uno finto.
    monkeypatch.setattr(box, "gateway", lambda: GATEWAY)
    monkeypatch.setattr(box, "_prefisso", "2.0/")
    yield


def finto(risposta, visti=None):
    """Un Box che risponde quello che gli diciamo e annota cosa gli hanno chiesto."""
    def gestisci(req):
        if visti is not None:
            visti.append(str(req.url))
        return risposta(req)
    return httpx.Client(transport=httpx.MockTransport(gestisci), follow_redirects=True)


def test_elenca_tiene_i_file_e_lascia_stare_le_cartelle():
    with finto(lambda r: httpx.Response(200, json=ELENCO)) as c:
        dentro = box.elenca("0", cliente=c)
    assert [f["nome"] for f in dentro] == ["appunti.pdf", "lavagna.png", "nota.m4a"]
    assert dentro[0]["media"] == "application/pdf"
    assert dentro[1]["media"] == "image/png"
    assert dentro[2]["media"] == "audio/x-m4a"
    assert dentro[0]["byte"] == 1234


def test_un_file_senza_estensione_non_fa_male():
    strano = {"entries": [{"type": "file", "id": "9", "name": "senzanome", "size": 1}]}
    with finto(lambda r: httpx.Response(200, json=strano)) as c:
        dentro = box.elenca("0", cliente=c)
    assert dentro[0]["media"] == "application/octet-stream"


def test_la_cartella_si_trova_per_nome_senza_badare_alle_maiuscole():
    with finto(lambda r: httpx.Response(200, json=ELENCO)) as c:
        assert box.cartella_per_nome("stick note", cliente=c) == "11"
        assert box.cartella_per_nome("mai vista", cliente=c) is None


def test_senza_la_cartella_giusta_si_guarda_la_radice():
    visti = []
    with finto(lambda r: httpx.Response(200, json=ELENCO), visti) as c:
        dentro = box.da_leggere("mai vista", cliente=c)
    assert len(dentro) == 3
    assert visti[-1].endswith("folders/0/items?fields=id%2Cname%2Csize%2Ctype&limit=200")


@pytest.fixture(autouse=True)
def senza_memoria():
    """L'id della cartella se lo ricorda: fra un test e l'altro, no."""
    box._dove_sta.clear()
    yield
    box._dove_sta.clear()


def test_con_la_cartella_giusta_si_guarda_quella():
    visti = []
    with finto(lambda r: httpx.Response(200, json=ELENCO), visti) as c:
        box.da_leggere("Stick Note", cliente=c)
    assert "folders/11/items" in visti[-1]


def test_scarica_torna_i_byte():
    with finto(lambda r: httpx.Response(200, content=b"%PDF-1.7 ciao")) as c:
        assert box.scarica("22", cliente=c) == b"%PDF-1.7 ciao"


def test_un_file_troppo_grosso_si_lascia_dov_e():
    with finto(lambda r: httpx.Response(200, content=b"x" * 500)) as c:
        with pytest.raises(ValueError):
            box.scarica("22", cliente=c, massimo=100)


def test_il_prefisso_del_gateway_si_scopre_da_solo(monkeypatch):
    monkeypatch.setattr(box, "_prefisso", None)
    visti = []

    def gestisci(req):
        if "/2.0/" in str(req.url):
            return httpx.Response(404, json={"message": "not found"})
        return httpx.Response(200, json=ELENCO)

    with finto(gestisci, visti) as c:
        dentro = box.elenca("0", cliente=c)
    assert len(dentro) == 3
    assert box._prefisso == "", "la prossima volta ci va dritto"
    assert len(visti) == 2, "una prova sola, poi se lo ricorda"


def test_un_errore_vero_resta_un_errore(monkeypatch):
    monkeypatch.setattr(box, "_prefisso", None)
    with finto(lambda r: httpx.Response(500, json={"message": "rotto"})) as c:
        with pytest.raises(httpx.HTTPStatusError):
            box.elenca("0", cliente=c)


def test_senza_connettore_lo_dice_chiaro(monkeypatch):
    monkeypatch.setattr(box, "gateway", (lambda v: (lambda: v))(""))
    with pytest.raises(box.NonCollegato):
        box.apri()


def test_la_cartella_si_cerca_una_volta_sola():
    """Trovarla vuol dire elencare la radice: chiesto a ogni giro, Box si stufa."""
    visti = []
    with finto(lambda r: httpx.Response(200, json=ELENCO), visti) as c:
        box.da_leggere("Stick Note", cliente=c)
        quante = len(visti)
        box.da_leggere("Stick Note", cliente=c)
        assert len(visti) == quante + 1, "la seconda volta e' una chiamata sola"
    assert "folders/11/items" in visti[-1]


def test_se_la_cartella_sparisce_si_cerca_di_nuovo():
    """Un id tenuto da parte puo' morire: la cartella viene spostata o buttata.

    Allora si ricerca; non trovandola si guarda la radice, che e' quello che
    questo modulo fa da sempre quando una cartella con quel nome non c'e'.
    """
    visti = []
    stato = {"sparita": False}
    senza = {"entries": [v for v in ELENCO["entries"] if v["type"] != "folder"]}

    def risposta(r):
        u = str(r.url)
        if stato["sparita"]:
            if "folders/11/items" in u:
                return httpx.Response(404, json={"message": "non c'e' piu'"})
            if "folders/0/items" in u:
                return httpx.Response(200, json=senza)
        return httpx.Response(200, json=ELENCO)

    with finto(risposta, visti) as c:
        box.da_leggere("Stick Note", cliente=c)
        stato["sparita"] = True
        fuori = box.da_leggere("Stick Note", cliente=c)   # non deve alzare
    assert [f["nome"] for f in fuori] == ["appunti.pdf", "lavagna.png", "nota.m4a"]
    assert list(box._dove_sta.values()) == ["0"], "si e' ripiegati sulla radice"
