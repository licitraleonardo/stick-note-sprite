"""Due giri sullo stesso gruppo devono fare un gruppo solo.

L'agente gira ogni quarto d'ora: senza fusione, a sera la bacheca e' una
fila di gruppi con lo stesso nome.
"""

import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import bacheca, converti                           # noqa: E402


@pytest.fixture(autouse=True)
def cartella(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    return tmp_path


def giro(nome, titoli, categoria="Scadenze"):
    """Quello che il convertitore produce da una bozza dell'agente."""
    return converti.bozza_a_v7({"gruppi": [{
        "nome": nome,
        "categorie": [{"nome": categoria, "colore": ""}],
        "postit": [{"titolo": t, "descrizione": "d", "categoria": categoria,
                    "sezioni": [], "fonti": []} for t in titoli],
    }], "viste": []})


def conta():
    _, s = bacheca.leggi()
    return {"gruppi": len(s["gruppi"]), "categorie": len(s["categorie"]),
            "stick": len(s["miei"]), "viste": len(s["viste"])}


def test_lo_stesso_gruppo_due_volte_resta_uno():
    bacheca.unisci(giro("Da Box - 28 dicembre", ["Uno", "Due"]))
    bacheca.unisci(giro("Da Box - 28 dicembre", ["Tre"]))
    assert conta() == {"gruppi": 1, "categorie": 1, "stick": 3, "viste": 1}


def test_gli_stick_finiscono_davvero_nel_gruppo_che_c_era():
    bacheca.unisci(giro("Lavoro", ["Uno"]))
    _, prima = bacheca.leggi()
    gid = prima["gruppi"][0]["id"]
    cid = prima["categorie"][0]["id"]

    bacheca.unisci(giro("Lavoro", ["Due"]))
    _, dopo = bacheca.leggi()
    assert [m["grp"] for m in dopo["miei"]] == [gid, gid]
    assert [m["cat"] for m in dopo["miei"]] == [cid, cid]


def test_due_gruppi_diversi_restano_due():
    bacheca.unisci(giro("Lavoro", ["Uno"]))
    bacheca.unisci(giro("Casa", ["Due"]))
    assert conta() == {"gruppi": 2, "categorie": 2, "stick": 2, "viste": 2}


def test_il_nome_si_confronta_senza_badare_a_maiuscole_e_spazi():
    bacheca.unisci(giro("Da Box - 28 dicembre", ["Uno"]))
    bacheca.unisci(giro("da box -  28 DICEMBRE", ["Due"]))
    assert conta()["gruppi"] == 1


def test_la_stessa_categoria_in_gruppi_diversi_resta_distinta():
    bacheca.unisci(giro("Lavoro", ["Uno"], categoria="Scadenze"))
    bacheca.unisci(giro("Casa", ["Due"], categoria="Scadenze"))
    _, s = bacheca.leggi()
    assert len(s["categorie"]) == 2
    assert {c["grp"] for c in s["categorie"]} == {g["id"] for g in s["gruppi"]}


def test_due_categorie_nello_stesso_gruppo_si_fondono():
    bacheca.unisci(giro("Lavoro", ["Uno"], categoria="Scadenze"))
    bacheca.unisci(giro("Lavoro", ["Due"], categoria="scadenze"))
    bacheca.unisci(giro("Lavoro", ["Tre"], categoria="Da fare"))
    _, s = bacheca.leggi()
    assert sorted(c["name"] for c in s["categorie"]) == ["Da fare", "Scadenze"]


def test_due_stick_con_lo_stesso_titolo_restano_due():
    """Gli stick non si fondono mai: buttarne uno vuol dire perdere cosa diceva."""
    bacheca.unisci(giro("Lavoro", ["Da chiarire"]))
    bacheca.unisci(giro("Lavoro", ["Da chiarire"]))
    _, s = bacheca.leggi()
    assert len(s["miei"]) == 2
    assert s["miei"][0]["id"] != s["miei"][1]["id"]


def test_la_roba_nuova_compare_dove_stai_guardando():
    bacheca.unisci(giro("Lavoro", ["Uno"]))
    _, s = bacheca.leggi()
    gid = s["gruppi"][0]["id"]
    s["vista"] = s["viste"][0]["id"]
    s["viste"][0]["sel"] = ""                      # una vista che non mostra niente
    bacheca.scrivi(s)

    bacheca.unisci(giro("Lavoro", ["Due"]), anche_qui=True)
    _, dopo = bacheca.leggi()
    corrente = [v for v in dopo["viste"] if v["id"] == dopo["vista"]][0]
    assert gid in corrente["sel"].split(",")       # anche se il gruppo c'era gia'


def test_la_bacheca_resta_valida_dopo_tanti_giri():
    for i in range(6):
        bacheca.unisci(giro("Da Box - 28 dicembre", ["Stick %d" % i]))
    _, s = bacheca.leggi()
    bacheca.valida(s)                              # alza NonValido se qualcosa non torna
    assert conta() == {"gruppi": 1, "categorie": 1, "stick": 6, "viste": 1}
    assert all(m["grp"] == s["gruppi"][0]["id"] for m in s["miei"])


def test_la_vista_che_si_apre_mostra_tutti_i_gruppi():
    """Se la vista corrente ne mostra solo una parte, l'app le mette in titolo
    i nomi dei gruppi dentro: con cinque gruppi diventa una riga illeggibile."""
    bacheca.unisci(giro("Lavoro", ["Uno"]))
    bacheca.unisci(giro("Casa", ["Due"]))
    bacheca.unisci(giro("Studio", ["Tre"]))

    _, s = bacheca.leggi()
    corrente = [v for v in s["viste"] if v["id"] == s["vista"]]
    assert corrente, "una vista corrente ci deve essere"
    dentro = [x for x in corrente[0]["sel"].split(",") if x]
    assert sorted(dentro) == sorted(g["id"] for g in s["gruppi"])


def test_anche_il_primo_giro_finisce_nella_vista_corrente():
    pezzi = converti.bozza_a_v7({"gruppi": [
        {"nome": "Uno", "categorie": [], "postit": [
            {"titolo": "a", "descrizione": "prima", "categoria": "", "sezioni": [], "fonti": []}]},
        {"nome": "Due", "categorie": [], "postit": [
            {"titolo": "b", "descrizione": "seconda", "categoria": "", "sezioni": [], "fonti": []}]},
    ], "viste": []})
    bacheca.unisci(pezzi)
    _, s = bacheca.leggi()
    corrente = [v for v in s["viste"] if v["id"] == s["vista"]][0]
    assert len([x for x in corrente["sel"].split(",") if x]) == 2
