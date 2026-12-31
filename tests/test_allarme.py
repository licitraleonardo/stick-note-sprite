"""L'email che avvisa quando la spesa del giorno corre. Resend non si chiama."""

import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import allarme, bacheca, conf                    # noqa: E402

OGGI = "2026-12-31"


@pytest.fixture(autouse=True)
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.delenv("SPESA_AVVISA", raising=False)
    return tmp_path


class Posta:
    """Un Resend finto: si ricorda cosa gli hanno chiesto di mandare."""

    def __init__(self, rotto=False):
        self.mandate = []
        self.rotto = rotto

    def __call__(self, oggetto, testo, **altro):
        if self.rotto:
            raise RuntimeError("niente gateway")
        self.mandate.append((oggetto, testo))
        return "id-finto"


def test_sotto_la_soglia_non_suona():
    p = Posta()
    assert allarme.controlla(0.40, 50.0, manda=p, oggi=OGGI) == []
    assert p.mandate == []


def test_passata_la_soglia_arriva_una_email():
    p = Posta()
    assert allarme.controlla(1.04, 50.0, manda=p, oggi=OGGI) == [1.0]
    assert len(p.mandate) == 1
    oggetto, testo = p.mandate[0]
    assert "1.04 euro" in oggetto
    assert "L'avviso parte a 1.00" in testo
    assert "Il tetto del giorno e' 50.00 euro" in testo


def test_lo_stesso_giorno_suona_una_volta_sola():
    p = Posta()
    allarme.controlla(1.04, 50.0, manda=p, oggi=OGGI)
    allarme.controlla(1.90, 50.0, manda=p, oggi=OGGI)
    allarme.controlla(2.50, 50.0, manda=p, oggi=OGGI)
    assert len(p.mandate) == 1


def test_la_seconda_soglia_suona_di_nuovo():
    p = Posta()
    allarme.controlla(1.04, 50.0, manda=p, oggi=OGGI)
    assert allarme.controlla(5.20, 50.0, manda=p, oggi=OGGI) == [5.0]
    assert len(p.mandate) == 2


def test_chi_parte_gia_sopra_tutte_le_soglie_le_annuncia_tutte():
    p = Posta()
    assert allarme.controlla(9.0, 50.0, manda=p, oggi=OGGI) == [1.0, 5.0]
    assert len(p.mandate) == 2


def test_domani_la_campanella_torna_a_zero():
    p = Posta()
    allarme.controlla(1.04, 50.0, manda=p, oggi=OGGI)
    assert allarme.controlla(1.04, 50.0, manda=p, oggi="2027-01-01") == [1.0]
    assert len(p.mandate) == 2


def test_se_l_email_non_parte_la_soglia_resta_da_suonare():
    """Un gateway spento non deve consumare l'avviso: domani, o fra un
    minuto, quando torna, l'email parte."""
    rotta = Posta(rotto=True)
    assert allarme.controlla(1.04, 50.0, manda=rotta, oggi=OGGI) == []
    buona = Posta()
    assert allarme.controlla(1.04, 50.0, manda=buona, oggi=OGGI) == [1.0]


def test_le_soglie_si_cambiano_senza_toccare_il_codice(monkeypatch):
    monkeypatch.setenv("SPESA_AVVISA", "0.5 , 2")
    assert allarme.soglie() == [0.5, 2.0]
    p = Posta()
    assert allarme.controlla(0.60, 0, manda=p, oggi=OGGI) == [0.5]
    assert "tetto del giorno" not in p.mandate[0][1]


def test_una_soglia_scritta_storta_non_ferma_le_altre(monkeypatch):
    monkeypatch.setenv("SPESA_AVVISA", "uno, 3, -2, 0,5x")
    assert allarme.soglie() == [3.0]


def test_le_rotte_che_spendono_passano_dalla_campanella():
    """Se qualcuno aggiunge un q.segna_spesa diretto, l'avviso lo salta:
    questo test e' li' per accorgersene."""
    testo = (RADICE / "server" / "avvio.py").read_text(encoding="utf-8")
    assert "def segna_spesa(q, costo):" in testo
    assert testo.count("q.segna_spesa(") == 1       # solo quello dentro la funzione
    chiamate = testo.count("segna_spesa(q,") - testo.count("def segna_spesa(q,")
    assert chiamate == 3


def test_il_destinatario_e_quello_degli_avvisi(monkeypatch, tmp_path):
    """Non c'e' un secondo indirizzo da tenere allineato: se i promemoria
    arrivano, arriva anche questo."""
    conf.scrivi({"AVVISI_A": "qualcuno@esempio.invalid"})
    from server import resend
    assert resend.destinatario() == "qualcuno@esempio.invalid"
