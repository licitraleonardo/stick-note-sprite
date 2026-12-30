"""L'agente che apparecchia una vista.

Due cose contano. Che non possa inventare: nomina solo stick che
esistono, e quello che si inventa lo buttiamo via noi. E che la
disposizione sia nostra, non sua - calcolata qui, uguale ogni volta,
senza sovrapposizioni - perche' una vista con due stick uno sopra
l'altro sembra un difetto dell'app, non una scelta dell'agente.
"""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from server import bacheca, vista                            # noqa: E402
from server.avvio import app                                 # noqa: E402


def una_bacheca(quanti=12):
    gruppi = [{"id": "g1", "name": "Esami"}, {"id": "g2", "name": "Casa"}]
    cat = [{"id": "c1", "grp": "g1", "name": "Regole", "color": "#BFD8FF"},
           {"id": "c2", "grp": "g2", "name": "Spesa", "color": "#C9E9C2"}]
    miei = []
    for i in range(quanti):
        g, c = ("g1", "c1") if i % 2 == 0 else ("g2", "c2")
        miei.append({"id": "m%d" % i, "grp": g, "cat": c,
                     "k": "Stick %d" % i, "t": "testo " * 40, "secs": []})
    return {"app": "stick-note", "versione": 7, "gruppi": gruppi, "categorie": cat,
            "miei": miei, "immagini": {}, "viste": [], "vista": ""}


def finto(scelta, costo=0.0004):
    """Un modello che risponde quello che gli diciamo, e si ricorda cosa ha visto."""
    visti = {}

    def chiedi(modello, system, messaggi, schema, max_tokens=None, avanza=None):
        visti["system"] = system
        visti["messaggi"] = messaggi
        visti["schema"] = schema
        return scelta, costo

    chiedi.visti = visti
    return chiedi


@pytest.fixture
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.delenv("TOKEN", raising=False)
    return tmp_path


@pytest.fixture
def c():
    with TestClient(app) as cliente:
        yield cliente


def test_lo_schema_non_usa_parole_che_l_api_rifiuta():
    """L'output strutturato risponde 400 su maxItems e compagnia: non e' un
    vincolo ignorato, e' la richiesta che non parte. Si e' gia' visto in
    faccia una volta, dal vivo."""
    vietate = {"maxItems", "minItems", "minLength", "maxLength",
               "minimum", "maximum", "pattern", "format"}

    def guarda(n, dove="schema"):
        if isinstance(n, dict):
            for k, v in n.items():
                assert k not in vietate, "{} usa {}".format(dove, k)
                guarda(v, dove + "." + k)
        elif isinstance(n, list):
            for x in n:
                guarda(x, dove)
    guarda(vista.SCHEMA)


# ---- quello che vede il modello ----

def test_il_modello_vede_i_titoli_non_la_bacheca_intera():
    """Per scegliere basta sapere di cosa parlano: il testo entra tagliato,
    e mandare tutto costerebbe senza cambiare la scelta."""
    ctx = vista.contesto(una_bacheca(3))
    assert ctx["gruppi"] == ["Esami", "Casa"]
    assert [s["id"] for s in ctx["stick"]] == ["m0", "m1", "m2"]
    assert ctx["stick"][0]["gruppo"] == "Esami" and ctx["stick"][0]["categoria"] == "Regole"
    assert len(ctx["stick"][0]["testo"]) <= 140, "il testo si taglia"


def test_una_bacheca_enorme_non_ci_entra_tutta():
    ctx = vista.contesto(una_bacheca(500), massimo=50)
    assert len(ctx["stick"]) == 50


# ---- quello che torna ----

def test_la_vista_arriva_disposta():
    v = vista.componi(una_bacheca(), {"nome": "Esame", "stick": [
        {"id": "m0", "peso": "grande"}, {"id": "m1", "peso": "medio"},
        {"id": "m2", "peso": "piccolo"}, {"id": "m3", "peso": "piccolo"}]})
    assert v["name"] == "Esame"
    assert v["lay"]["manual"] is True and v["lay"]["ord"] == "mio"
    assert v["lay"]["order"] == ["m0", "m1", "m2", "m3"], "l'ordine e' quello scelto"
    assert v["lay"]["open"] == ["m0", "m1"], "i piccoli restano chiusi"
    assert v["lay"]["size"]["m0"]["w"] == 0.5 and v["lay"]["size"]["m1"]["w"] == 0.33
    assert set(v["lay"]["pos"]) == {"m0", "m1", "m2", "m3"}
    assert v["lay"]["pos"]["m0"] == {"c": 0, "r": 0}, "il primo in alto a sinistra"
    assert v["id"].startswith("v")


def test_gli_stick_che_non_ha_scelto_restano_fuori():
    """Una vista sceglie gruppi, non stick: senza nasconderli, chiederne
    otto su novanta ne farebbe comparire sessanta."""
    v = vista.componi(una_bacheca(10), {"nome": "x", "stick": [
        {"id": "m0", "peso": "grande"}, {"id": "m2", "peso": "piccolo"}]})
    assert v["sel"] == "g1", "m0 e m2 stanno tutti e due in Esami"
    assert set(v["flt"]["s"]) == {"m4", "m6", "m8"}, "gli altri di Esami, nascosti"
    assert "m1" not in v["flt"]["s"], "quelli di un gruppo che non c'e' non serve nasconderli"
    assert v["flt"]["v"] == 2


def test_i_gruppi_della_vista_sono_quelli_degli_stick():
    """Una vista che non mostra i suoi stick non serve a niente."""
    v = vista.componi(una_bacheca(), {"nome": "x", "stick": [{"id": "m1", "peso": "piccolo"}]})
    assert v["sel"] == "g2", "m1 sta in Casa, e basta Casa"
    v2 = vista.componi(una_bacheca(), {"nome": "x", "stick": [
        {"id": "m0", "peso": "piccolo"}, {"id": "m1", "peso": "piccolo"}]})
    assert v2["sel"] == "g1,g2"


def test_niente_si_sovrappone():
    """Il conto e' a caselle: due stick non possono occuparne una uguale."""
    scelta = {"nome": "x", "stick": [{"id": "m%d" % i, "peso": p} for i, p in enumerate(
        ["grande", "medio", "piccolo", "piccolo", "medio", "grande", "piccolo", "piccolo"])]}
    lay = vista.componi(una_bacheca(), scelta)["lay"]
    prese = set()
    for sid, q in lay["pos"].items():
        peso = next(s["peso"] for s in scelta["stick"] if s["id"] == sid)
        p = vista.PESI[peso]
        for c in range(q["c"], q["c"] + p["col"]):
            for r in range(q["r"], q["r"] + p["alt"]):
                assert (c, r) not in prese, "{} finisce sopra un altro".format(sid)
                prese.add((c, r))
        assert q["c"] + p["col"] <= vista.COLONNE, "{} esce dalla griglia".format(sid)


def test_la_stessa_scelta_da_sempre_la_stessa_disposizione():
    """La rifai e non ti si sposta tutto: la disposizione e' calcolata, non estratta."""
    scelta = {"nome": "x", "stick": [{"id": "m0", "peso": "grande"},
                                     {"id": "m1", "peso": "medio"},
                                     {"id": "m2", "peso": "piccolo"}]}
    a = vista.componi(una_bacheca(), scelta)["lay"]["pos"]
    b = vista.componi(una_bacheca(), scelta)["lay"]["pos"]
    assert a == b


# ---- quello che il modello non puo' fare ----

def test_gli_id_inventati_si_buttano():
    v = vista.componi(una_bacheca(), {"nome": "x", "stick": [
        {"id": "non-esiste", "peso": "grande"}, {"id": "m3", "peso": "piccolo"}]})
    assert v["lay"]["order"] == ["m3"]


def test_se_e_tutto_inventato_non_consegniamo_una_vista_vuota():
    with pytest.raises(vista.NonSiPuo):
        vista.componi(una_bacheca(), {"nome": "x", "stick": [{"id": "boh", "peso": "grande"}]})


def test_lo_stesso_stick_due_volte_entra_una():
    v = vista.componi(una_bacheca(), {"nome": "x", "stick": [
        {"id": "m0", "peso": "grande"}, {"id": "m0", "peso": "piccolo"}]})
    assert v["lay"]["order"] == ["m0"]


def test_piu_di_tre_grandi_e_non_guardi_piu_nessuno():
    v = vista.componi(una_bacheca(), {"nome": "x", "stick": [
        {"id": "m%d" % i, "peso": "grande"} for i in range(6)]})
    grandi = [s for s in v["lay"]["order"] if v["lay"]["size"][s]["w"] == 0.5]
    assert len(grandi) == vista.APERTI


def test_una_vista_non_e_la_bacheca():
    v = vista.componi(una_bacheca(40), {"nome": "x", "stick": [
        {"id": "m%d" % i, "peso": "piccolo"} for i in range(40)]})
    assert len(v["lay"]["order"]) == vista.QUANTI


def test_un_peso_che_non_esiste_si_butta():
    v = vista.componi(una_bacheca(), {"nome": "x", "stick": [
        {"id": "m0", "peso": "gigante"}, {"id": "m1", "peso": "piccolo"}]})
    assert v["lay"]["order"] == ["m1"]


# ---- il giro intero, col modello finto ----

def test_prepara_manda_la_richiesta_e_torna_la_vista():
    chiedi = finto({"nome": "Exam week", "stick": [{"id": "m0", "peso": "grande"}]})
    v, costo = vista.prepara(una_bacheca(), "  la vista per l'esame  ", chiedi)
    assert v["name"] == "Exam week" and costo == 0.0004
    detto = chiedi.visti["messaggi"][0]["content"]
    assert "la vista per l'esame" in detto and "Stick 0" in detto
    assert "solo gli id" in chiedi.visti["system"]


def test_senza_richiesta_non_si_chiama_nessuno():
    def mai(*a, **k):
        raise AssertionError("non si doveva chiamare")
    with pytest.raises(vista.NonSiPuo):
        vista.prepara(una_bacheca(), "   ", mai)


def test_con_la_bacheca_vuota_nemmeno():
    def mai(*a, **k):
        raise AssertionError("non si doveva chiamare")
    with pytest.raises(vista.NonSiPuo):
        vista.prepara(una_bacheca(0), "qualcosa", mai)


# ---- dalla rotta ----

def test_la_rotta_prepara_la_vista(c, pulito, monkeypatch):
    bacheca.scrivi(una_bacheca(6))
    monkeypatch.setattr("app.claude.chiedi",
                        finto({"nome": "Oggi", "stick": [{"id": "m0", "peso": "grande"},
                                                         {"id": "m1", "peso": "piccolo"}]}))
    r = c.post("/api/vista", json={"richiesta": "cosa guardo oggi"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["vista"]["name"] == "Oggi"
    assert d["vista"]["lay"]["order"] == ["m0", "m1"]
    assert d["costo"] > 0


def test_la_rotta_dice_di_no_se_non_c_e_niente_da_mostrare(c, pulito, monkeypatch):
    bacheca.scrivi(una_bacheca(3))
    monkeypatch.setattr("app.claude.chiedi",
                        finto({"nome": "x", "stick": [{"id": "inventato", "peso": "grande"}]}))
    r = c.post("/api/vista", json={"richiesta": "qualcosa"})
    assert r.status_code == 422


def test_la_rotta_si_ferma_al_tetto(c, pulito, monkeypatch):
    bacheca.scrivi(una_bacheca(3))
    from server.avvio import app as vera
    monkeypatch.setattr(vera.state.quota, "spesa_finita", lambda: True)

    def mai(*a, **k):
        raise AssertionError("col tetto finito non si spende")
    monkeypatch.setattr("app.claude.chiedi", mai)
    r = c.post("/api/vista", json={"richiesta": "qualcosa"})
    assert r.status_code == 429
