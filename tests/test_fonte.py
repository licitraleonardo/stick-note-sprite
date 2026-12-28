"""Da uno stick al file da cui viene: il campo src e la rotta che lo serve."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import bacheca, box, converti                      # noqa: E402
from server.avvio import app                                   # noqa: E402

FONTI = [{"n": "riunione.pdf", "u": "/api/fonte/111"},
         {"n": "nota.wav", "u": "/api/fonte/222"}]


def bozza(fonti_di_uno):
    return {"gruppi": [{"nome": "Lavori", "categorie": [],
                        "postit": [{"titolo": "Uno", "descrizione": "primo",
                                    "categoria": "", "sezioni": [], "fonti": fonti_di_uno},
                                   {"titolo": "Due", "descrizione": "secondo",
                                    "categoria": "", "sezioni": [], "fonti": []}]}],
            "viste": []}


# ---------- il campo src ----------

def test_lo_stick_porta_il_file_da_cui_viene():
    pezzi = converti.bozza_a_v7(bozza([0]), fonti=FONTI)
    uno = [m for m in pezzi["miei"] if m["k"] == "Uno"][0]
    assert uno["src"] == [{"n": "riunione.pdf", "u": "/api/fonte/111"}]


def test_senza_fonti_il_campo_non_c_e():
    pezzi = converti.bozza_a_v7(bozza([0]), fonti=FONTI)
    due = [m for m in pezzi["miei"] if m["k"] == "Due"][0]
    assert "src" not in due


def test_senza_l_elenco_dei_file_nessuno_ha_la_fonte():
    """Il grafo gira anche da solo: senza fonti gli stick restano come prima."""
    pezzi = converti.bozza_a_v7(bozza([0, 1]))
    assert all("src" not in m for m in pezzi["miei"])


def test_due_file_per_uno_stick():
    pezzi = converti.bozza_a_v7(bozza([1, 0]), fonti=FONTI)
    uno = [m for m in pezzi["miei"] if m["k"] == "Uno"][0]
    assert [f["n"] for f in uno["src"]] == ["nota.wav", "riunione.pdf"]


def test_un_indice_inventato_si_butta_via():
    """Il modello puo' sbagliare numero: meglio nessuna fonte che una falsa."""
    pezzi = converti.bozza_a_v7(bozza([7, 0, -1, "x", None]), fonti=FONTI)
    uno = [m for m in pezzi["miei"] if m["k"] == "Uno"][0]
    assert uno["src"] == [{"n": "riunione.pdf", "u": "/api/fonte/111"}]


def test_lo_stesso_file_due_volte_conta_una():
    pezzi = converti.bozza_a_v7(bozza([0, 0, 0]), fonti=FONTI)
    uno = [m for m in pezzi["miei"] if m["k"] == "Uno"][0]
    assert len(uno["src"]) == 1


def test_la_bacheca_con_le_fonti_resta_valida(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    pezzi = converti.bozza_a_v7(bozza([0]), fonti=FONTI)
    rev, quanti = bacheca.unisci(pezzi)         # valida contro lo schema v7
    assert rev == 1 and quanti == 2


# ---------- la rotta ----------

@pytest.fixture(autouse=True)
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.delenv("TOKEN", raising=False)


@pytest.fixture
def c():
    with TestClient(app) as cliente:
        yield cliente


class FintoBox:
    """Box per finta: niente rete nei test."""
    def __init__(self): self.chiusi = 0
    def close(self): self.chiusi += 1


@pytest.fixture
def box_finto(monkeypatch):
    finto = FintoBox()
    monkeypatch.setattr(box, "apri", lambda *a, **k: finto)
    monkeypatch.setattr(box, "dettagli", lambda fid, cliente=None: {
        "nome": "riunione.pdf", "media": "application/pdf", "byte": 9})
    monkeypatch.setattr(box, "scarica", lambda fid, cliente=None, **k: b"%PDF-1.7\n")
    return finto


def test_il_file_arriva_col_suo_tipo(c, box_finto):
    r = c.get("/api/fonte/111")
    assert r.status_code == 200
    assert r.content == b"%PDF-1.7\n"
    assert r.headers["content-type"].startswith("application/pdf")
    assert 'filename="riunione.pdf"' in r.headers["content-disposition"]
    assert box_finto.chiusi == 1               # la connessione non resta aperta


def test_senza_token_non_si_scarica(c, box_finto, monkeypatch):
    monkeypatch.setenv("TOKEN", "unsegreto")
    assert c.get("/api/fonte/111").status_code == 401


def test_col_token_nell_intestazione_si(c, box_finto, monkeypatch):
    monkeypatch.setenv("TOKEN", "unsegreto")
    r = c.get("/api/fonte/111", headers={"authorization": "Bearer unsegreto"})
    assert r.status_code == 200


def test_col_token_nel_cookie_pure(c, box_finto, monkeypatch):
    """Un clic su un link non manda intestazioni: il cookie e' l'unico modo."""
    monkeypatch.setenv("TOKEN", "unsegreto")
    c.cookies.set("stick-note-token", "unsegreto")
    assert c.get("/api/fonte/111").status_code == 200


def test_un_cookie_sbagliato_non_apre(c, box_finto, monkeypatch):
    monkeypatch.setenv("TOKEN", "unsegreto")
    c.cookies.set("stick-note-token", "quasi-giusto")
    assert c.get("/api/fonte/111").status_code == 401


def test_solo_numeri_di_box(c, box_finto):
    """Niente percorsi, niente nomi: solo l'id che ci ha dato Box."""
    for brutto in ["../../etc/passwd", "riunione.pdf", "1a", "%2e%2e"]:
        assert c.get("/api/fonte/" + brutto).status_code in (400, 404)


def test_se_box_non_risponde_lo_dice(c, monkeypatch):
    monkeypatch.setattr(box, "apri", lambda *a, **k: FintoBox())
    def rotto(*a, **k): raise RuntimeError("Box e' giu'")
    monkeypatch.setattr(box, "dettagli", rotto)
    r = c.get("/api/fonte/111")
    assert r.status_code == 502 and "Box" in r.json()["detail"]


def test_il_nome_non_puo_spezzare_l_intestazione(c, monkeypatch):
    """Un file chiamato con le virgolette dentro non deve rompere l'header."""
    monkeypatch.setattr(box, "apri", lambda *a, **k: FintoBox())
    monkeypatch.setattr(box, "dettagli", lambda fid, cliente=None: {
        "nome": 'cat"tivo\r\nX-Finto: si.pdf', "media": "application/pdf", "byte": 1})
    monkeypatch.setattr(box, "scarica", lambda fid, cliente=None, **k: b"x")
    r = c.get("/api/fonte/111")
    assert r.status_code == 200
    assert "x-finto" not in {k.lower() for k in r.headers}
    assert "\n" not in r.headers["content-disposition"]
