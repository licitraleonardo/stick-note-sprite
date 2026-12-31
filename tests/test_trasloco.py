# -*- coding: utf-8 -*-
"""Il vecchio Sprite indica il nuovo.

Uno Sprite non si rinomina: si fa un fork col nome giusto e si sposta il
dominio. L'inoltro di prima era un 301, e quello i browser se lo tengono:
chi era gia' passato continua ad arrivare al vecchio indirizzo. Spegnerlo
gli darebbe un errore, lasciarlo vivo gli darebbe una seconda copia
dell'app con dati che divergono. Quindi resta acceso e non fa altro che
mandare tutti al posto nuovo.
"""
import pytest

from fastapi.testclient import TestClient

from server import bacheca
from server.avvio import app

NUOVO = "https://sticknote-b3jwt.sprites.app"


@pytest.fixture
def c():
    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture(autouse=True)
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.delenv("TRASLOCATO_A", raising=False)
    return tmp_path


def test_senza_trasloco_il_sito_risponde_come_sempre(c):
    r = c.get("/api/io", follow_redirects=False)
    assert r.status_code == 200, "chi non ha traslocato non manda via nessuno"


def test_chi_arriva_al_vecchio_indirizzo_viene_mandato_al_nuovo(c, monkeypatch):
    monkeypatch.setenv("TRASLOCATO_A", NUOVO)
    r = c.get("/", follow_redirects=False)
    assert r.status_code == 307
    assert r.headers["location"] == NUOVO + "/"


def test_il_percorso_e_la_domanda_restano(c, monkeypatch):
    monkeypatch.setenv("TRASLOCATO_A", NUOVO + "/")   # anche con la barra in fondo
    r = c.get("/esempio/sviluppo?lingua=it", follow_redirects=False)
    assert r.status_code == 307
    assert r.headers["location"] == NUOVO + "/esempio/sviluppo?lingua=it", \
        "chi apriva una vetrina deve ritrovarsi la stessa, non la porta d'ingresso"


def test_anche_le_api_vanno_di_la(c, monkeypatch):
    monkeypatch.setenv("TRASLOCATO_A", NUOVO)
    r = c.post("/api/bacheca", json={}, follow_redirects=False)
    assert r.status_code == 307, "307 e non 302: una POST deve restare una POST"
    assert r.headers["location"] == NUOVO + "/api/bacheca"


def test_non_e_un_301(c, monkeypatch):
    """Di 301 ne abbiamo gia' uno di troppo: e' il motivo di tutto questo."""
    monkeypatch.setenv("TRASLOCATO_A", NUOVO)
    r = c.get("/", follow_redirects=False)
    assert r.status_code != 301
