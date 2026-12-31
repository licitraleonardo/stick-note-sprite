# -*- coding: utf-8 -*-
"""Il conteggio della demo: conta, e non si porta dietro altro."""
import json
import os

import pytest
from fastapi.testclient import TestClient

from server import avvio, conta


@pytest.fixture
def c():
    return TestClient(avvio.app)


def righe(giorno=None):
    f = conta._dove(giorno or conta.oggi())
    if not os.path.exists(f):
        return []
    with open(f, encoding="utf-8") as fp:
        return [json.loads(r) for r in fp if r.strip()]


def test_una_richiesta_una_riga(c):
    prima = len(righe())
    c.get("/api/io")
    dopo = righe()
    assert len(dopo) == prima + 1
    assert dopo[-1]["r"] == "/api/io" and dopo[-1]["s"] == 200
    assert dopo[-1]["v"] == "GET" and "ms" in dopo[-1]


def test_gli_identificativi_non_entrano(c):
    """Senza toglierli, ogni bacheca sarebbe una rotta a se'."""
    assert conta.rotta("/api/fonte/ab12cd34ef") == "/api/fonte/*"
    assert conta.rotta("/api/bacheca") == "/api/bacheca"


def test_di_una_richiesta_non_si_tiene_altro(c):
    """Nella riga non ci deve finire ne' l'indirizzo ne' quel che porta."""
    c.get("/api/bacheca?b=unabachecasegreta&token=unsegreto")
    r = righe()[-1]
    scritto = json.dumps(r)
    assert "unabachecasegreta" not in scritto
    assert "unsegreto" not in scritto
    assert set(r) <= {"t", "v", "r", "s", "ms", "u"}


def test_i_file_non_si_contano(c):
    assert conta.statico("/web/sincronizza.js") is True
    assert conta.statico("/api/io") is False


def test_il_riassunto_conta_persone_e_rotti(monkeypatch, pulito=None):
    monkeypatch.setattr(conta, "oggi", lambda: "2026-12-30")
    conta.segna("/api/io", chi="user_1")
    conta.segna("/api/io", chi="user_1")
    conta.segna("/api/giro", chi="user_2")
    conta.segna("/api/boom", stato=500)
    d = conta.riassunto()["giorni"]
    suo = [g for g in d if g["giorno"] == "2026-12-30"][0]
    assert suo["richieste"] == 4
    assert suo["persone"] == 2, "le persone, non le richieste"
    assert suo["rotti"] == 1
    assert suo["rotte"]["/api/io"] == 2


def test_le_metriche_sono_solo_di_casa(c, monkeypatch):
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "unsegreto")
    assert c.get("/api/metriche").status_code == 404, "di fuori non esiste"
    r = c.get("/api/metriche", headers={"authorization": "Bearer unsegreto"})
    assert r.status_code == 200 and "giorni" in r.json()


def test_i_giorni_vecchi_vanno_via(monkeypatch):
    for g in ["2026-11-01", "2026-11-02", "2026-11-03"]:
        monkeypatch.setattr(conta, "oggi", lambda g=g: g)
        conta.segna("/api/io")
    conta.pulisci(tieni=1)
    restano = conta._giorni()
    assert "2026-11-01" not in restano and "2026-11-02" not in restano
