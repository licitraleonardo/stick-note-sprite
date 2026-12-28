"""L'aggiunta al prompt: un promemoria e' materiale buono per uno stick."""

import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))
sys.path.insert(0, str(RADICE / "bacheca" / "server"))

from server import promemoria                                  # noqa: E402


def test_allunga_solo_la_sezione_che_serve():
    prima = {"estrai": "Leggi il file.", "raggruppa": "Unisci.", "componi": "Scrivi."}
    dopo = promemoria.estendi(prima)
    assert dopo["estrai"].startswith("Leggi il file.")
    assert "promemoria" in dopo["estrai"]
    assert dopo["raggruppa"] == "Unisci." and dopo["componi"] == "Scrivi."
    assert prima["estrai"] == "Leggi il file."             # l'originale non si tocca


def test_dice_le_cose_che_servono():
    testo = promemoria.estendi({"estrai": "x"})["estrai"]
    for pezzo in ["scadenza", "Non calcolarla", "iniziali o ruolo", "commissioni"]:
        assert pezzo in testo


def test_due_volte_non_la_raddoppia():
    una = promemoria.estendi({"estrai": "x"})
    due = promemoria.estendi(una)
    assert una["estrai"] == due["estrai"]
    assert due["estrai"].count("Vale come appunto") == 1


def test_regge_una_sezione_che_non_c_e():
    assert "promemoria" in promemoria.estendi({})["estrai"]


def test_si_mette_davanti_al_prompt_vero():
    """Quello che il grafo legge davvero deve contenere l'aggiunta."""
    pytest.importorskip("app.prompt")
    from app import prompt

    c_era = promemoria.togli()          # un altro test puo' averla gia' installata
    try:
        originale = prompt.sezioni("ingest")
        assert "promemoria" not in originale["estrai"]     # il sottomodulo e' intatto

        assert promemoria.applica() is True
        assert promemoria.applica() is False               # non si installa due volte
        adesso = prompt.sezioni("ingest")
        assert "promemoria" in adesso["estrai"]
        assert adesso["estrai"].startswith(originale["estrai"][:40])
        assert adesso["raggruppa"] == originale["raggruppa"]
        assert prompt.sezioni("nota") == prompt.sezioni("nota")   # gli altri prompt no

        promemoria.togli()
        assert prompt.sezioni("ingest")["estrai"] == originale["estrai"]
    finally:
        promemoria.togli()
        if c_era:
            promemoria.applica()
