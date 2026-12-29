"""Le rotte nuove sul server, col token davanti a quelle che spendono."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import bacheca                                     # noqa: E402
from server.avvio import app                                   # noqa: E402


@pytest.fixture(autouse=True)
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.delenv("TOKEN", raising=False)
    return tmp_path


@pytest.fixture
def c():
    with TestClient(app) as cliente:
        yield cliente


def una_bacheca():
    return {**bacheca.vuota(),
            "gruppi": [{"id": "gprova", "name": "Prova"}],
            "miei": [{"id": "m1", "grp": "gprova", "cat": "mio", "k": "Uno", "t": "", "secs": []}],
            "viste": [{"id": "vprova", "name": "", "sel": "gprova",
                       "lay": {"manual": False, "order": [], "size": {}, "open": []}}]}


def test_la_bacheca_si_legge_e_si_riscrive(c):
    assert c.get("/api/bacheca").json() == {"rev": 0, "salvataggio": bacheca.vuota()}
    r = c.post("/api/bacheca", json={"rev": 0, "salvataggio": una_bacheca()})
    assert r.status_code == 200 and r.json() == {"rev": 1}
    assert c.get("/api/bacheca").json()["salvataggio"]["miei"][0]["k"] == "Uno"


def test_una_revisione_vecchia_torna_409_con_quella_giusta(c):
    c.post("/api/bacheca", json={"rev": 0, "salvataggio": una_bacheca()})
    r = c.post("/api/bacheca", json={"rev": 0, "salvataggio": una_bacheca()})
    assert r.status_code == 409
    assert r.json()["detail"]["rev"] == 1


def test_un_salvataggio_storto_torna_422(c):
    r = c.post("/api/bacheca", json={"rev": 0, "salvataggio": {"app": "stick-note"}})
    assert r.status_code == 422
    r = c.post("/api/bacheca", json={"salvataggio": una_bacheca()})
    assert r.status_code == 400


def test_col_token_la_bacheca_si_legge_lo_stesso(c, monkeypatch):
    monkeypatch.setenv("TOKEN", "segreto")
    assert c.get("/api/bacheca").status_code == 200, "guardare non costa niente"


def test_col_token_scrivere_vuole_il_token(c, monkeypatch):
    monkeypatch.setenv("TOKEN", "segreto")
    assert c.post("/api/bacheca", json={"rev": 0, "salvataggio": una_bacheca()}).status_code == 401
    r = c.post("/api/bacheca", json={"rev": 0, "salvataggio": una_bacheca()},
               headers={"authorization": "Bearer segreto"})
    assert r.status_code == 200


def test_il_giro_e_l_agente_vogliono_il_token(c, monkeypatch):
    monkeypatch.setenv("TOKEN", "segreto")
    for dove in ("/api/giro", "/api/onboarding", "/api/ingest", "/api/nota"):
        assert c.post(dove, json={}).status_code == 401, dove
    assert c.get("/api/giro").status_code == 401


def test_senza_token_nell_ambiente_il_giro_si_guarda(c):
    r = c.get("/api/giro")
    assert r.status_code == 200
    assert r.json()["in_corso"] is False
    assert r.json()["collegato"] is False, "il connettore Box non c'e' ancora"


def test_la_salute_resta_aperta(c):
    assert c.get("/api/salute").status_code == 200


# --- il giro spende, quindi il tetto deve vederlo ---

def _agente_finto(monkeypatch, costo):
    """Un giro che non chiama nessuno e dice di aver speso quello che gli diciamo."""
    from server import agente
    monkeypatch.setattr(agente, "giro", lambda **k: {
        "letti": ["prova.md"], "stick": 2, "rev": 1, "gruppi": ["Prova"],
        "in_cartella": 1, "saltati": [], "costo": costo})


def _aspetta_la_fine(c, secondi=5.0):
    """Il POST torna subito e il giro continua in un thread: qui lo si aspetta."""
    import time
    for _ in range(int(secondi * 50)):
        if not c.get("/api/giro").json()["in_corso"]:
            return
        time.sleep(0.02)
    raise AssertionError("il giro non finisce piu'")


def test_il_giro_segna_quello_che_spende(c, monkeypatch):
    """Per mesi l'ha speso di nascosto: la quota la guardavano solo le persone."""
    from server.avvio import app as applicazione
    _agente_finto(monkeypatch, 0.37)
    prima = applicazione.state.quota.spesa_oggi()
    assert c.post("/api/giro").json()["avviato"] is True
    _aspetta_la_fine(c)
    assert applicazione.state.quota.spesa_oggi() == round(prima + 0.37, 4)


def test_col_tetto_finito_il_giro_non_parte(c, monkeypatch):
    from server.avvio import app as applicazione
    _agente_finto(monkeypatch, 0.01)
    monkeypatch.setattr(applicazione.state.quota, "spesa_finita", lambda: True)
    r = c.post("/api/giro").json()
    assert r["avviato"] is False and r["spesa_finita"] is True


def test_e_la_spesa_del_giro_finisce_sul_disco(c, monkeypatch, pulito):
    """Lo Sprite si addormenta: un tetto che non sopravvive non serve."""
    import json
    from server import quota_disco
    from server.avvio import app as applicazione
    _agente_finto(monkeypatch, 0.11)
    quota_disco.attacca(applicazione.state.quota, pulito / "quota.json")
    c.post("/api/giro")
    _aspetta_la_fine(c)
    salvato = json.loads((pulito / "quota.json").read_text(encoding="utf-8"))
    assert salvato["spesa"] >= 0.11


# --- scegliere i file invece di subirli tutti ---

def test_senza_box_il_deposito_lo_dice(c, monkeypatch):
    from server import box
    monkeypatch.setattr(box, "GATEWAY", "")
    d = c.get("/api/deposito").json()
    assert d["collegato"] is False and d["file"] == []


def test_il_deposito_elenca_e_segna_quelli_gia_letti(c, monkeypatch, pulito):
    import json
    from server import agente, box
    monkeypatch.setattr(box, "GATEWAY", "http://finto")
    monkeypatch.setattr(box, "da_leggere", lambda *a, **k: [
        {"id": "1", "nome": "contratto.pdf", "media": "application/pdf", "byte": 900},
        {"id": "2", "nome": "nota.wav", "media": "audio/wav", "byte": 1200},
    ])
    (pulito / "visti.json").write_text(
        json.dumps({"1": {"nome": "contratto.pdf", "quando": "2026-12-29T09:00:00"}}),
        encoding="utf-8")
    d = c.get("/api/deposito").json()
    assert d["collegato"] is True
    per_nome = {f["nome"]: f for f in d["file"]}
    assert per_nome["contratto.pdf"]["letto"] is True
    assert per_nome["contratto.pdf"]["quando"].startswith("2026-12-29")
    assert per_nome["nota.wav"]["letto"] is False, "mai letto, quindi da scegliere"


def test_se_box_non_risponde_il_deposito_non_si_pianta(c, monkeypatch):
    from server import box
    monkeypatch.setattr(box, "GATEWAY", "http://finto")
    def rotto(*a, **k):
        raise RuntimeError("Box non risponde")
    monkeypatch.setattr(box, "da_leggere", rotto)
    d = c.get("/api/deposito").json()
    assert d["file"] == [] and "Box non risponde" in d["errore"]


# --- la sincronizzazione si sceglie, e il giro chiede invece di scrivere ---

def test_la_sincronizzazione_parte_spenta_e_si_accende(c, monkeypatch, pulito):
    from server import box
    monkeypatch.setattr(box, "GATEWAY", "http://finto")
    monkeypatch.delenv("SINCRONIZZA_BOX", raising=False)
    d = c.get("/api/preferenze").json()
    assert d["sincronizza"] is False and d["puoi"] is True
    assert c.post("/api/preferenze", json={"sincronizza": True}).json()["sincronizza"] is True
    assert c.get("/api/preferenze").json()["sincronizza"] is True
    assert c.post("/api/preferenze", json={"sincronizza": False}).json()["sincronizza"] is False


def test_senza_cartella_non_c_e_niente_da_sincronizzare(c, monkeypatch, pulito):
    from server import box
    monkeypatch.setattr(box, "GATEWAY", "")
    assert c.get("/api/preferenze").json()["puoi"] is False


def test_spenta_la_sbirciata_non_guarda_nemmeno(c, monkeypatch, pulito):
    from server import box
    monkeypatch.delenv("SINCRONIZZA_BOX", raising=False)
    def mai(*a, **k):
        raise AssertionError("ha guardato in cartella con la spunta spenta")
    monkeypatch.setattr(box, "da_leggere", mai)
    d = c.post("/api/sbircia").json()
    assert d == {"acceso": False, "nuovi": 0}


def test_la_sbirciata_conta_i_nuovi_e_non_tocca_la_bacheca(c, monkeypatch, pulito):
    import json
    from server import agente, bacheca, box
    monkeypatch.setenv("SINCRONIZZA_BOX", "1")
    monkeypatch.setattr(box, "GATEWAY", "http://finto")
    monkeypatch.setattr(box, "da_leggere", lambda *a, **k: [
        {"id": "1", "nome": "vecchio.md", "media": "text/markdown", "byte": 10},
        {"id": "2", "nome": "nuovo.pdf", "media": "application/pdf", "byte": 20},
    ])
    (pulito / "visti.json").write_text(json.dumps({"1": {"nome": "vecchio.md"}}), encoding="utf-8")
    bacheca.scrivi(una_bacheca())
    rev_prima = bacheca.leggi()[0]
    d = c.post("/api/sbircia").json()
    assert d["acceso"] is True and d["nuovi"] == 1 and d["nomi"] == ["nuovo.pdf"]
    assert d["avvisato"] is False, "senza l'automation non manda email"
    assert bacheca.leggi()[0] == rev_prima, "guarda e basta: la bacheca non si muove"


def test_solo_l_automation_manda_l_email(c, monkeypatch, pulito):
    from server import avvisi, box
    monkeypatch.setenv("SINCRONIZZA_BOX", "1")
    monkeypatch.setattr(box, "GATEWAY", "http://finto")
    monkeypatch.setattr(box, "da_leggere", lambda *a, **k: [
        {"id": "9", "nome": "contratto.pdf", "media": "application/pdf", "byte": 20}])
    mandate = []
    monkeypatch.setattr(avvisi, "nuovi_in_cartella", lambda nomi: mandate.append(nomi) or True)
    assert c.post("/api/sbircia").json()["avvisato"] is False and mandate == []
    d = c.post("/api/sbircia", headers={"x-sveglia": "si"}).json()
    assert d["avvisato"] is True and mandate == [["contratto.pdf"]]


def test_se_box_tace_la_sbirciata_lo_dice_e_basta(c, monkeypatch, pulito):
    from server import box
    monkeypatch.setenv("SINCRONIZZA_BOX", "1")
    monkeypatch.setattr(box, "GATEWAY", "http://finto")
    def rotto(*a, **k):
        raise RuntimeError("niente rete")
    monkeypatch.setattr(box, "da_leggere", rotto)
    d = c.post("/api/sbircia").json()
    assert d["nuovi"] == 0 and "niente rete" in d["errore"]
