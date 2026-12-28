"""La pagina che finisce online: cosa le viene attaccato addosso."""

import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

import costruisci                                             # noqa: E402


def apertura(pagina):
    """L'apertura del tag <html>, dove stanno gli attributi."""
    i = pagina.index("<html")
    return pagina[i:pagina.index(">", i) + 1]


@pytest.fixture
def fatta(tmp_path, monkeypatch):
    monkeypatch.setattr(costruisci, "FUORI", tmp_path / "sito" / "index.html")
    def costruisci_con(**kw):
        return costruisci.costruisci(**kw).read_text(encoding="utf-8")
    return costruisci_con


def test_la_bacheca_arriva_intera(fatta):
    """Il sottomodulo non si tocca: dentro ci deve essere l'app vera."""
    p = fatta()
    assert "<title>" in p and "postit-miei" in p and len(p) > 200000


def test_di_suo_sa_dove_cercare(fatta):
    assert 'data-cerca="/api/cerca"' in apertura(fatta())


def test_senza_ricerca_non_si_mette_niente(fatta):
    """Vuoto vuol dire: la bacheca cerca per lettere, come ha sempre fatto."""
    assert 'data-cerca=""' in apertura(fatta(cerca=""))


def test_l_indirizzo_del_backend_ci_finisce(fatta):
    assert 'data-api="https://esempio.sprites.app"' in apertura(
        fatta(api="https://esempio.sprites.app"))


def test_gli_apici_non_scappano_dall_attributo(fatta):
    """Un indirizzo con un apice non deve aprire un buco nell'HTML."""
    t = apertura(fatta(api='https://x/"onload="alert(1)'))
    assert 'onload="alert(1)"' not in t and "&quot;" in t


def test_la_sincronizzazione_e_dentro(fatta):
    p = fatta()
    assert p.index("stick-note-token") < p.index("var API = document.documentElement")


def test_non_si_appiccica_due_volte(fatta, monkeypatch):
    """Se la pagina ha gia' un data-api, meglio fermarsi che raddoppiarlo."""
    monkeypatch.setattr(costruisci, "SORGENTE", costruisci.FUORI)
    with pytest.raises(SystemExit):
        fatta(api="http://x")


def test_sullo_sprite_l_indirizzo_si_trova_da_solo(fatta, monkeypatch, tmp_path):
    """Senza data-api l'app nasconde riassumi, appunto e microfono."""
    from server import bacheca, conf
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    conf.scrivi({"BACHECA_URL": "https://bacheca-xyz.sprites.app/"})
    assert 'data-api="https://bacheca-xyz.sprites.app"' in apertura(fatta())


def test_e_se_non_c_e_niente_resta_senza_backend(fatta, monkeypatch, tmp_path):
    from server import bacheca
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    assert 'data-api=""' in apertura(fatta())


def test_dirlo_a_mano_vince_sempre(fatta, monkeypatch, tmp_path):
    from server import bacheca, conf
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    conf.scrivi({"BACHECA_URL": "https://trovato.example"})
    assert 'data-api="https://detto.example"' in apertura(fatta(api="https://detto.example"))
