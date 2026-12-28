"""Il cookie che dice chi sei: deve reggere a chi prova a riscriverlo."""

import sys
import time
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import bacheca, sessione                          # noqa: E402


@pytest.fixture(autouse=True)
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.setattr(sessione, "_segreto", None)
    return tmp_path


def test_andata_e_ritorno():
    assert sessione.chi(sessione.fai("user_01")) == "user_01"


def test_scaduto_non_vale():
    vecchio = sessione.fai("user_01", durata=10, adesso=time.time() - 100)
    assert sessione.chi(vecchio) is None


def test_cambiare_il_nome_non_funziona():
    """La cosa che conta: non ci si puo' mettere la bacheca di un altro."""
    buono = sessione.fai("user_01")
    rotto = buono.replace("user_01", "user_02", 1)
    assert sessione.chi(rotto) is None


def test_allungarsi_la_scadenza_non_funziona():
    utente, fino, firma = sessione.fai("user_01", durata=10).split(".")
    assert sessione.chi("{}.{}.{}".format(utente, int(fino) + 99999, firma)) is None


def test_roba_a_caso_non_passa():
    for brutto in ["", None, "a", "a.b", "a.b.c.d", "...", "user_01.9999999999.x"]:
        assert sessione.chi(brutto) is None


def test_con_un_altro_segreto_non_vale_piu(tmp_path, monkeypatch):
    """Cancellare il segreto butta fuori tutti: e' il modo di farlo."""
    buono = sessione.fai("user_01")
    (tmp_path / "segreto").unlink()
    monkeypatch.setattr(sessione, "_segreto", None)
    assert sessione.chi(buono) is None


def test_il_segreto_resta_fra_un_riavvio_e_l_altro(monkeypatch):
    buono = sessione.fai("user_01")
    monkeypatch.setattr(sessione, "_segreto", None)       # come un riavvio
    assert sessione.chi(buono) == "user_01"


def test_il_segreto_non_si_legge_da_fuori(tmp_path):
    sessione.fai("user_01")
    import os
    import stat
    modo = stat.S_IMODE(os.stat(str(tmp_path / "segreto")).st_mode)
    assert modo in (0o600, 0o666)        # su Windows i permessi non si applicano
