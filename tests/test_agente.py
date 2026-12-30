"""Il giro dell'agente, con Box e il grafo finti: non si chiama niente di vero."""

import json
import sys
from pathlib import Path

import httpx
import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import agente, bacheca, box                        # noqa: E402

BOZZA = json.loads((RADICE / "bacheca" / "tests" / "fixtures" / "bozza-esempio.json")
                   .read_text(encoding="utf-8"))
UN_GRUPPO = {"gruppi": [BOZZA["gruppi"][0]], "viste": []}

ELENCO = {"entries": [
    {"type": "file", "id": "22", "name": "appunti.pdf", "size": 10},
    {"type": "file", "id": "33", "name": "lavagna.png", "size": 10},
]}


class GrafoFinto:
    """Un grafo che risponde sempre la stessa bozza e si ricorda cosa ha visto."""

    def __init__(self, fuori=None):
        self.fuori = fuori if fuori is not None else {"bozza": UN_GRUPPO, "costo": 0.12}
        self.stato = None

    def invoke(self, stato):
        self.stato = stato
        return self.fuori


@pytest.fixture(autouse=True)
def cartella(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.setattr(box, "gateway", (lambda v: (lambda: v))("http://sprite.internal/v1/gateway/box/finta"))
    monkeypatch.setattr(box, "_prefisso", "2.0/")
    monkeypatch.delenv("TOKEN", raising=False)
    return tmp_path


def box_finto(elenco=None):
    def gestisci(req):
        if "/content" in str(req.url):
            return httpx.Response(200, content=b"%PDF-1.7 finto")
        return httpx.Response(200, json=elenco if elenco is not None else ELENCO)
    return httpx.Client(transport=httpx.MockTransport(gestisci), follow_redirects=True)


def test_un_giro_mette_gli_stick_nella_bacheca():
    grafo = GrafoFinto()
    with box_finto() as c:
        esito = agente.giro(grafo=grafo, cliente=c)
    assert esito["stick"] > 0
    assert esito["letti"] == ["appunti.pdf", "lavagna.png"]
    assert esito["rev"] == 1
    _, salvataggio = bacheca.leggi()
    assert salvataggio["miei"], "gli stick sono finiti davvero sul disco"
    bacheca.valida(salvataggio)


def test_il_nome_che_sceglie_il_modello_resta():
    """L'etichetta col giorno non sovrascrive il nome del modello: e' con quel
    nome che il giro dopo ritrova il gruppo invece di rifarne uno uguale."""
    with box_finto() as c:
        esito = agente.giro(grafo=GrafoFinto(), cliente=c, etichetta="Da Box - 28 dicembre")
    assert esito["gruppi"] == [BOZZA["gruppi"][0]["nome"]]


def test_il_giorno_fa_da_nome_quando_il_modello_non_ne_ha_uno():
    senza = {"bozza": {"gruppi": [{**BOZZA["gruppi"][0], "nome": "Generale"}], "viste": []},
             "costo": 0.1}
    with box_finto() as c:
        esito = agente.giro(grafo=GrafoFinto(senza), cliente=c, etichetta="Da Box - 28 dicembre")
    assert esito["gruppi"] == ["Da Box - 28 dicembre"]


def test_al_secondo_giro_non_rilegge_gli_stessi_file():
    with box_finto() as c:
        agente.giro(grafo=GrafoFinto(), cliente=c)
        secondo = agente.giro(grafo=GrafoFinto(), cliente=c)
    assert secondo["letti"] == []
    assert secondo["stick"] == 0
    assert secondo["motivo"] == "niente di nuovo"


def test_un_file_nuovo_nella_cartella_viene_letto():
    with box_finto() as c:
        agente.giro(grafo=GrafoFinto(), cliente=c)
    piu_uno = {"entries": ELENCO["entries"] + [{"type": "file", "id": "44", "name": "nuovo.pdf", "size": 9}]}
    with box_finto(piu_uno) as c:
        esito = agente.giro(grafo=GrafoFinto(), cliente=c)
    assert esito["letti"] == ["nuovo.pdf"]


def test_il_limite_tiene_i_file_per_il_giro_dopo():
    with box_finto() as c:
        esito = agente.giro(grafo=GrafoFinto(), cliente=c, limite=1)
    assert esito["letti"] == ["appunti.pdf"]
    assert esito["in_cartella"] == 2


def test_al_grafo_arrivano_i_byte_del_file():
    grafo = GrafoFinto()
    with box_finto() as c:
        agente.giro(grafo=grafo, cliente=c)
    arrivati = grafo.stato["arrivati"]
    assert arrivati[0]["dati"] == b"%PDF-1.7 finto"
    assert arrivati[0]["media"] == "application/pdf"
    assert grafo.stato["contesto"] == [], "la prima volta la bacheca e' vuota"


def test_al_secondo_giro_il_modello_sa_cosa_c_e_gia():
    with box_finto() as c:
        agente.giro(grafo=GrafoFinto(), cliente=c)
    dopo = {"entries": [{"type": "file", "id": "99", "name": "secondo.pdf", "size": 9}]}
    secondo = GrafoFinto()
    with box_finto(dopo) as c:
        agente.giro(grafo=secondo, cliente=c)
    gruppi = secondo.stato["contesto"]
    assert [g["nome"] for g in gruppi] == [BOZZA["gruppi"][0]["nome"]]
    assert gruppi[0]["categorie"], "con le sue categorie"
    assert gruppi[0]["titoli"], "e i titoli che ci sono gia'"


def test_se_il_grafo_si_ferma_non_si_perde_niente():
    rotto = GrafoFinto({"errore": "il modello non ha risposto"})
    with box_finto() as c:
        with pytest.raises(RuntimeError):
            agente.giro(grafo=rotto, cliente=c)
    assert agente.visti() == {}, "i file restano da leggere"
    assert bacheca.leggi()[0] == 0, "la bacheca non si e' mossa"


def test_una_bozza_che_non_c_e_e_un_errore():
    with box_finto() as c:
        with pytest.raises(RuntimeError):
            agente.giro(grafo=GrafoFinto({"costo": 0.1}), cliente=c)


def test_la_cartella_vuota_non_e_un_problema():
    with box_finto({"entries": []}) as c:
        esito = agente.giro(grafo=GrafoFinto(), cliente=c)
    assert esito == {"letti": [], "stick": 0, "rev": 0, "in_cartella": 0,
                     "motivo": "niente di nuovo"}
