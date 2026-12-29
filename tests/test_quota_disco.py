"""Il tetto di spesa deve sopravvivere a un riavvio."""

import json
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))
sys.path.insert(0, str(RADICE / "bacheca" / "server"))

from server import quota_disco                                 # noqa: E402


@pytest.fixture
def Quota():
    from app.quota import Quota as Q
    return Q


def test_la_spesa_resta_dopo_un_riavvio(tmp_path, Quota):
    f = tmp_path / "quota.json"

    prima = Quota()
    quota_disco.attacca(prima, f)
    prima.segna_spesa(3.5)
    prima.segna_spesa(1.25)
    assert prima.spesa_oggi() == 4.75

    dopo = Quota()                                  # come se il processo fosse ripartito
    gia = quota_disco.attacca(dopo, f)
    assert dopo.spesa_oggi() == 4.75
    assert gia == 4.75


def test_anche_le_prove_usate_restano(tmp_path, Quota):
    f = tmp_path / "quota.json"
    prima = Quota()
    quota_disco.attacca(prima, f)
    assert prima.prendi("tizio", "ingest") is True
    restavano = prima.rimaste("tizio", "ingest")

    dopo = Quota()
    quota_disco.attacca(dopo, f)
    assert dopo.rimaste("tizio", "ingest") == restavano
    assert dopo.rimaste("caio", "ingest") == dopo.totale("ingest")


def test_una_prova_resa_si_vede_sul_disco(tmp_path, Quota):
    f = tmp_path / "quota.json"
    q = Quota()
    quota_disco.attacca(q, f)
    q.prendi("tizio", "nota")
    q.rendi("tizio", "nota")
    dopo = Quota()
    quota_disco.attacca(dopo, f)
    assert dopo.rimaste("tizio", "nota") == dopo.totale("nota")


def test_il_conto_di_ieri_non_vale(tmp_path, Quota):
    f = tmp_path / "quota.json"
    f.write_text(json.dumps({"giorno": "2020-01-01", "spesa": 9.9, "usate": []}))
    q = Quota()
    assert quota_disco.attacca(q, f) == 0.0
    assert q.spesa_oggi() == 0.0


def test_un_file_rotto_non_ferma_il_server(tmp_path, Quota):
    f = tmp_path / "quota.json"
    f.write_text("{non sono json")
    q = Quota()
    assert quota_disco.attacca(q, f) == 0.0
    q.segna_spesa(1.0)
    assert q.spesa_oggi() == 1.0                    # e da li' in poi riprende a scrivere
    assert json.loads(f.read_text())["spesa"] == 1.0


def test_il_tetto_si_ricorda_di_essere_finito(tmp_path, Quota):
    from app import config
    f = tmp_path / "quota.json"
    q = Quota()
    quota_disco.attacca(q, f)
    q.segna_spesa(config.DAILY_BUDGET_EUR + 1)
    assert q.spesa_finita() is True

    dopo = Quota()
    quota_disco.attacca(dopo, f)
    assert dopo.spesa_finita() is True              # il riavvio non rida da spendere


def test_attaccarlo_due_volte_non_raddoppia(tmp_path, Quota):
    f = tmp_path / "quota.json"
    q = Quota()
    quota_disco.attacca(q, f)
    quota_disco.attacca(q, f)
    q.segna_spesa(2.0)
    assert q.spesa_oggi() == 2.0
    assert json.loads(f.read_text())["spesa"] == 2.0


def test_attaccarla_di_nuovo_sposta_il_file(tmp_path, Quota):
    """Prima il percorso nuovo spariva in silenzio: restava quello di prima."""
    from server.quota_disco import attacca
    q = Quota()
    attacca(q, tmp_path / "primo.json")
    q.segna_spesa(0.5)
    attacca(q, tmp_path / "secondo.json")
    q.segna_spesa(0.25)
    assert (tmp_path / "secondo.json").exists(), "scriveva ancora sul primo file"
    assert json.loads((tmp_path / "secondo.json").read_text(encoding="utf-8"))["spesa"] == 0.75
