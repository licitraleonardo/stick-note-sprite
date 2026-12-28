"""Le rotte nuove sul server, col token davanti a quelle che spendono."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import bacheca                                     # noqa: E402
from server.avvio import app                                   # noqa: E402


@pytest.fixture(autouse=True)
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.delenv("TOKEN", raising=False)
    return tmp_path


@pytest.fixture
def c():
    with TestClient(app) as cliente:
        yield cliente


def una_bacheca():
    return {**bacheca.vuota(),
            "gruppi": [{"id": "gprova", "name": "Prova"}],
            "miei": [{"id": "m1", "grp": "gprova", "cat": "mio", "k": "Uno", "t": "", "secs": []}],
            "viste": [{"id": "vprova", "name": "", "sel": "gprova",
                       "lay": {"manual": False, "order": [], "size": {}, "open": []}}]}


def test_la_bacheca_si_legge_e_si_riscrive(c):
    assert c.get("/api/bacheca").json() == {"rev": 0, "salvataggio": bacheca.vuota()}
    r = c.post("/api/bacheca", json={"rev": 0, "salvataggio": una_bacheca()})
    assert r.status_code == 200 and r.json() == {"rev": 1}
    assert c.get("/api/bacheca").json()["salvataggio"]["miei"][0]["k"] == "Uno"


def test_una_revisione_vecchia_torna_409_con_quella_giusta(c):
    c.post("/api/bacheca", json={"rev": 0, "salvataggio": una_bacheca()})
    r = c.post("/api/bacheca", json={"rev": 0, "salvataggio": una_bacheca()})
    assert r.status_code == 409
    assert r.json()["detail"]["rev"] == 1


def test_un_salvataggio_storto_torna_422(c):
    r = c.post("/api/bacheca", json={"rev": 0, "salvataggio": {"app": "stick-note"}})
    assert r.status_code == 422
    r = c.post("/api/bacheca", json={"salvataggio": una_bacheca()})
    assert r.status_code == 400


def test_col_token_la_bacheca_si_legge_lo_stesso(c, monkeypatch):
    monkeypatch.setenv("TOKEN", "segreto")
    assert c.get("/api/bacheca").status_code == 200, "guardare non costa niente"


def test_col_token_scrivere_vuole_il_token(c, monkeypatch):
    monkeypatch.setenv("TOKEN", "segreto")
    assert c.post("/api/bacheca", json={"rev": 0, "salvataggio": una_bacheca()}).status_code == 401
    r = c.post("/api/bacheca", json={"rev": 0, "salvataggio": una_bacheca()},
               headers={"authorization": "Bearer segreto"})
    assert r.status_code == 200


def test_il_giro_e_l_agente_vogliono_il_token(c, monkeypatch):
    monkeypatch.setenv("TOKEN", "segreto")
    for dove in ("/api/giro", "/api/onboarding", "/api/ingest", "/api/nota"):
        assert c.post(dove, json={}).status_code == 401, dove
    assert c.get("/api/giro").status_code == 401


def test_senza_token_nell_ambiente_il_giro_si_guarda(c):
    r = c.get("/api/giro")
    assert r.status_code == 200
    assert r.json()["in_corso"] is False
    assert r.json()["collegato"] is False, "il connettore Box non c'e' ancora"


def test_la_salute_resta_aperta(c):
    assert c.get("/api/salute").status_code == 200
