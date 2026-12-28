"""Il convertitore in Python: quello che produce deve stare nello schema v7."""

import json
import sys
from pathlib import Path

import jsonschema
import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import converti                                  # noqa: E402

SCHEMA = json.loads((RADICE / "bacheca" / "schema" / "stick-note-v7.schema.json")
                    .read_text(encoding="utf-8"))
BOZZA = json.loads((RADICE / "bacheca" / "tests" / "fixtures" / "bozza-esempio.json")
                   .read_text(encoding="utf-8"))


def salvataggio(pezzi):
    """I pezzi dentro un salvataggio completo, da dare allo schema."""
    return {"app": "stick-note", "versione": 7, "immagini": {}, "vista": "", **pezzi}


def test_la_bozza_di_esempio_diventa_un_salvataggio_valido():
    pezzi = converti.bozza_a_v7(BOZZA)
    jsonschema.validate(salvataggio(pezzi), SCHEMA)
    assert pezzi["gruppi"], "almeno un gruppo"
    assert pezzi["miei"], "almeno uno stick"


def test_ogni_gruppo_sta_in_almeno_una_vista():
    pezzi = converti.bozza_a_v7(BOZZA)
    dentro = set()
    for v in pezzi["viste"]:
        dentro.update(v["sel"].split(","))
    for g in pezzi["gruppi"]:
        assert g["id"] in dentro, "il gruppo {} non si vede da nessuna parte".format(g["name"])


def test_gli_id_sono_tutti_diversi():
    pezzi = converti.bozza_a_v7(BOZZA)
    ids = ([g["id"] for g in pezzi["gruppi"]] + [c["id"] for c in pezzi["categorie"]]
           + [m["id"] for m in pezzi["miei"]] + [v["id"] for v in pezzi["viste"]])
    assert len(ids) == len(set(ids))


def test_le_categorie_e_gli_stick_puntano_al_loro_gruppo():
    pezzi = converti.bozza_a_v7(BOZZA)
    gruppi = {g["id"] for g in pezzi["gruppi"]}
    categorie = {c["id"] for c in pezzi["categorie"]}
    for c in pezzi["categorie"]:
        assert c["grp"] in gruppi
    for m in pezzi["miei"]:
        assert m["grp"] in gruppi
        assert m["cat"] == "mio" or m["cat"] in categorie


def test_il_nome_del_modello_batte_l_etichetta():
    """Se il modello ha scelto un nome, quello resta: e' con quel nome che il
    giro dopo riconosce il gruppo e ci scrive dentro invece di rifarlo."""
    bozza = {"gruppi": [BOZZA["gruppi"][0]], "viste": []}
    pezzi = converti.bozza_a_v7(bozza, etichetta="Da Box - 28 dicembre")
    assert pezzi["gruppi"][0]["name"] == BOZZA["gruppi"][0]["nome"]


def test_l_etichetta_salva_il_gruppo_senza_nome():
    for vuoto in ("", "   ", "Generale", "appunti", "VARIE"):
        bozza = {"gruppi": [{**BOZZA["gruppi"][0], "nome": vuoto}], "viste": []}
        pezzi = converti.bozza_a_v7(bozza, etichetta="Da Box - 28 dicembre")
        assert pezzi["gruppi"][0]["name"] == "Da Box - 28 dicembre", vuoto


def test_l_etichetta_sta_in_trenta_caratteri():
    bozza = {"gruppi": [{**BOZZA["gruppi"][0], "nome": ""}], "viste": []}
    pezzi = converti.bozza_a_v7(bozza, etichetta="Un nome lunghissimo che non ci sta di sicuro")
    assert len(pezzi["gruppi"][0]["name"]) <= 30


def test_con_piu_gruppi_i_nomi_restano_quelli_della_bozza():
    pezzi = converti.bozza_a_v7(BOZZA, etichetta="Da Box - 28 dicembre")
    assert [g["name"] for g in pezzi["gruppi"]] == ["Tirocinio", "Casa"]


def test_i_titoli_doppi_prendono_un_numero():
    bozza = {"gruppi": [{"nome": "G", "categorie": [], "postit": [
        {"titolo": "Uguale", "descrizione": "a", "categoria": "", "sezioni": [], "fonti": []},
        {"titolo": "Uguale", "descrizione": "b", "categoria": "", "sezioni": [], "fonti": []},
    ]}], "viste": []}
    pezzi = converti.bozza_a_v7(bozza)
    titoli = [m["k"] for m in pezzi["miei"]]
    assert titoli == ["Uguale", "Uguale (2)"]


def test_le_sezioni_immagine_si_saltano():
    bozza = {"gruppi": [{"nome": "G", "categorie": [], "postit": [
        {"titolo": "Con foto", "descrizione": "", "categoria": "", "fonti": [], "sezioni": [
            {"tipo": "immagine", "titolo": "", "testo": "", "immagine": 0},
            {"tipo": "testo", "titolo": "", "testo": "questo resta", "immagine": -1},
        ]},
    ]}], "viste": []}
    pezzi = converti.bozza_a_v7(bozza)
    secs = pezzi["miei"][0]["secs"]
    assert len(secs) == 1 and secs[0]["body"] == "questo resta"
    assert all("imgs" not in s for s in secs)


def test_l_elenco_diventa_stile_lista():
    bozza = {"gruppi": [{"nome": "G", "categorie": [], "postit": [
        {"titolo": "Lista", "descrizione": "", "categoria": "", "fonti": [], "sezioni": [
            {"tipo": "elenco", "titolo": "", "testo": "- uno\n- due", "immagine": -1},
        ]},
    ]}], "viste": []}
    pezzi = converti.bozza_a_v7(bozza)
    sez = pezzi["miei"][0]["secs"][0]
    assert sez["stile"] == "lista" and sez["body"] == "uno\ndue"


def test_un_gruppo_senza_stick_non_entra():
    bozza = {"gruppi": [{"nome": "Vuoto", "categorie": [{"nome": "C", "colore": "#FFF1A8"}],
                         "postit": []}], "viste": []}
    pezzi = converti.bozza_a_v7(bozza)
    assert pezzi == {"gruppi": [], "categorie": [], "miei": [], "viste": []}


def test_due_categorie_dello_stesso_colore_si_dividono_la_palette():
    bozza = {"gruppi": [{"nome": "G", "postit": [
        {"titolo": "S", "descrizione": "d", "categoria": "A", "sezioni": [], "fonti": []}],
        "categorie": [{"nome": "A", "colore": "#FFF1A8"}, {"nome": "B", "colore": "#FFF1A8"}]}],
        "viste": []}
    pezzi = converti.bozza_a_v7(bozza)
    colori = [c["color"] for c in pezzi["categorie"]]
    assert len(set(colori)) == 2


def test_una_categoria_che_non_esiste_diventa_nota():
    bozza = {"gruppi": [{"nome": "G", "categorie": [], "postit": [
        {"titolo": "S", "descrizione": "d", "categoria": "Mai vista", "sezioni": [], "fonti": []},
    ]}], "viste": []}
    pezzi = converti.bozza_a_v7(bozza)
    assert pezzi["miei"][0]["cat"] == "mio"


def test_la_categoria_nota_non_si_ricrea():
    bozza = {"gruppi": [{"nome": "G", "categorie": [{"nome": "Nota", "colore": "#FFF1A8"}],
                         "postit": [{"titolo": "S", "descrizione": "d", "categoria": "Nota",
                                     "sezioni": [], "fonti": []}]}], "viste": []}
    pezzi = converti.bozza_a_v7(bozza)
    assert pezzi["categorie"] == []
    assert pezzi["miei"][0]["cat"] == "mio"


@pytest.mark.parametrize("roba", [None, {}, {"gruppi": None}, {"gruppi": ["no"]},
                                  {"gruppi": [{"nome": "", "postit": []}]}])
def test_una_bozza_rotta_non_fa_esplodere_niente(roba):
    pezzi = converti.bozza_a_v7(roba)
    jsonschema.validate(salvataggio(pezzi), SCHEMA)
