# -*- coding: utf-8 -*-
"""Il consumo su disco: sopravvive al risveglio e si porta dietro il vecchio file."""
import json

import pytest

from app.quota import Quota
from server import bacheca, consumi


@pytest.fixture
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    return tmp_path


def test_scrive_e_rilegge(pulito):
    q = Quota(archivio=consumi.SuDisco())
    q.segna_spesa(0.42, "tizio")
    assert (pulito / "consumi.json").exists()
    dopo = Quota(archivio=consumi.SuDisco())
    assert dopo.spesa_oggi() == 0.42
    assert dopo.andamento("tizio")[-1]["tua"] == 0.42


def test_senza_file_si_parte_da_zero(pulito):
    assert Quota(archivio=consumi.SuDisco()).spesa_oggi() == 0.0


def test_un_file_illeggibile_non_ferma_niente(pulito):
    (pulito / "consumi.json").write_text("{questo non e' json", encoding="utf-8")
    q = Quota(archivio=consumi.SuDisco())
    assert q.spesa_oggi() == 0.0
    q.segna_spesa(0.1, "tizio")                 # e si riparte scrivendo bene
    assert json.loads((pulito / "consumi.json").read_text(encoding="utf-8"))["giorni"]


def test_il_conto_di_oggi_del_meccanismo_vecchio_non_si_perde(pulito):
    """Cambiare meccanismo a meta' giornata non deve regalare un tetto nuovo."""
    (pulito / "quota.json").write_text(json.dumps(
        {"giorno": consumi._oggi(), "spesa": 3.5, "usate": [["tizio", "nota", 2]]}),
        encoding="utf-8")
    assert Quota(archivio=consumi.SuDisco()).spesa_oggi() == 3.5


def test_del_file_vecchio_si_ignora_il_giorno_sbagliato(pulito):
    (pulito / "quota.json").write_text(json.dumps(
        {"giorno": "2020-01-01", "spesa": 9.0, "usate": []}), encoding="utf-8")
    assert Quota(archivio=consumi.SuDisco()).spesa_oggi() == 0.0


def test_il_file_nuovo_vince_su_quello_vecchio(pulito):
    (pulito / "quota.json").write_text(json.dumps(
        {"giorno": consumi._oggi(), "spesa": 3.5, "usate": []}), encoding="utf-8")
    (pulito / "consumi.json").write_text(json.dumps(
        {"giorni": {consumi._oggi(): {"spesa": 0.2, "chi": {}}}}), encoding="utf-8")
    assert Quota(archivio=consumi.SuDisco()).spesa_oggi() == 0.2


def test_non_lascia_file_a_meta(pulito):
    q = Quota(archivio=consumi.SuDisco())
    q.segna_spesa(0.1, "tizio")
    assert not list(pulito.glob("*.tmp")), "il temporaneo si rinomina, non resta"
