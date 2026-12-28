"""La bacheca sul disco: revisioni, conflitti, unione, token."""

import json
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import bacheca, converti                         # noqa: E402


@pytest.fixture(autouse=True)
def cartella(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.delenv("TOKEN", raising=False)
    return tmp_path


def un_gruppo(nome="Prova"):
    return converti.bozza_a_v7({"gruppi": [{"nome": nome, "categorie": [], "postit": [
        {"titolo": "Stick", "descrizione": "d", "categoria": "", "sezioni": [], "fonti": []},
    ]}], "viste": []})


def test_senza_file_la_bacheca_e_vuota():
    rev, salvataggio = bacheca.leggi()
    assert rev == 0
    assert salvataggio == bacheca.vuota()
    bacheca.valida(salvataggio)


def test_scrivi_alza_la_revisione_e_si_rilegge():
    salvataggio = {**bacheca.vuota(), **un_gruppo()}
    assert bacheca.scrivi(salvataggio) == 1
    rev, letto = bacheca.leggi()
    assert rev == 1
    assert letto["miei"][0]["k"] == "Stick"
    assert bacheca.scrivi(letto, rev_attesa=1) == 2


def test_una_revisione_vecchia_si_becca_un_conflitto():
    salvataggio = {**bacheca.vuota(), **un_gruppo()}
    bacheca.scrivi(salvataggio)
    bacheca.scrivi(salvataggio)
    with pytest.raises(bacheca.Conflitto) as e:
        bacheca.scrivi(salvataggio, rev_attesa=1)
    assert e.value.rev == 2


def test_un_salvataggio_non_valido_non_tocca_il_file():
    bacheca.scrivi({**bacheca.vuota(), **un_gruppo()})
    with pytest.raises(bacheca.NonValido):
        bacheca.scrivi({"app": "stick-note", "versione": 7})
    rev, letto = bacheca.leggi()
    assert rev == 1 and letto["miei"]


def test_unisci_appende_senza_buttare_via_niente():
    bacheca.scrivi({**bacheca.vuota(), **un_gruppo("Primo")})
    rev, quanti = bacheca.unisci(un_gruppo("Secondo"))
    assert rev == 2 and quanti == 1
    _, letto = bacheca.leggi()
    assert [g["name"] for g in letto["gruppi"]] == ["Primo", "Secondo"]
    assert len(letto["miei"]) == 2
    bacheca.valida(letto)


def test_unisci_su_una_bacheca_che_non_c_e_ancora():
    rev, quanti = bacheca.unisci(un_gruppo())
    assert rev == 1 and quanti == 1
    _, letto = bacheca.leggi()
    assert letto["vista"] == letto["viste"][0]["id"]


def test_un_file_illeggibile_non_blocca_la_bacheca(cartella):
    (cartella / "bacheca.json").write_text("{ rotto", encoding="utf-8")
    rev, salvataggio = bacheca.leggi()
    assert rev == 0 and salvataggio == bacheca.vuota()


def test_il_file_resta_json_leggibile_a_mano(cartella):
    bacheca.scrivi({**bacheca.vuota(), **un_gruppo()})
    dentro = json.loads((cartella / "bacheca.json").read_text(encoding="utf-8"))
    assert dentro["rev"] == 1 and dentro["salvataggio"]["versione"] == 7
    assert not list(cartella.glob("*.tmp")), "il temporaneo non deve restare in giro"


def test_senza_token_nell_ambiente_passano_tutti():
    assert bacheca.token_giusto(None)
    assert bacheca.token_giusto("qualunque cosa")


def test_col_token_nell_ambiente_passa_solo_quello(monkeypatch):
    monkeypatch.setenv("TOKEN", "segreto")
    assert bacheca.token_giusto("segreto")
    assert bacheca.token_giusto("Bearer segreto")
    assert not bacheca.token_giusto("altro")
    assert not bacheca.token_giusto("")
    assert not bacheca.token_giusto(None)


def test_i_gruppi_nuovi_entrano_anche_nella_vista_che_guardi():
    bacheca.scrivi({**bacheca.vuota(), **un_gruppo("Primo")})
    _, prima = bacheca.leggi()
    corrente = prima["viste"][0]["id"]
    prima["vista"] = corrente
    bacheca.scrivi(prima, rev_attesa=1)

    pezzi = un_gruppo("Dall'agente")
    bacheca.unisci(pezzi)
    _, dopo = bacheca.leggi()
    vista = [v for v in dopo["viste"] if v["id"] == corrente][0]
    assert pezzi["gruppi"][0]["id"] in vista["sel"].split(",")
    assert len(vista["sel"].split(",")) == 2, "il gruppo di prima non si perde"


def test_con_anche_qui_falso_la_vista_resta_com_era():
    bacheca.scrivi({**bacheca.vuota(), **un_gruppo("Primo")})
    _, prima = bacheca.leggi()
    prima["vista"] = prima["viste"][0]["id"]
    bacheca.scrivi(prima, rev_attesa=1)
    bacheca.unisci(un_gruppo("Dall'agente"), anche_qui=False)
    _, dopo = bacheca.leggi()
    vista = [v for v in dopo["viste"] if v["id"] == prima["vista"]][0]
    assert len(vista["sel"].split(",")) == 1
