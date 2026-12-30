import pytest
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


# ---------- le parole che mette questo repo ----------

def _sincronizza():
    import pathlib
    return (pathlib.Path(__file__).resolve().parent.parent / "web" / "sincronizza.js").read_text(encoding="utf-8")


def test_le_due_lingue_dicono_le_stesse_cose():
    """Una voce tradotta a meta' non da' errore: da' "undefined" sullo schermo."""
    import re
    blocco = re.search(r"var DETTO = \{(.*?)\n  \};", _sincronizza(), re.S).group(1)
    meta = blocco.split("en: {", 1)
    # Solo le chiavi vere: quelle che aprono il blocco, o vengono dopo una
    # virgola, o aprono una riga. Prima bastava "parola:", e una frase come
    # "Box collegato: la tua cartella" diventava una voce che l'altra lingua
    # non aveva - il test si lamentava di una traduzione che c'era.
    chiavi = lambda b: set(re.findall(r"(?:^|[{,])\s*(\w+):", b, re.M))
    it, en = chiavi(meta[0].replace("it: {", "")), chiavi(meta[1])
    assert it == en, "non dicono le stesse cose: {}".format(it ^ en)


def test_la_lingua_si_guarda_quando_serve_non_prima():
    """Questo file gira prima dell'app, e la lingua sull'<html> la scrive l'app:
    letta all'avvio sarebbe sempre quella scritta a mano nella pagina."""
    js = _sincronizza()
    assert "function parole()" in js
    assert "var PAROLE =" not in js, "la lingua va guardata al momento di scrivere"


def test_non_e_rimasta_una_parola_italiana_in_vista():
    import re
    js = _sincronizza()
    blocco = re.search(r"var DETTO = \{.*?\n  \};", js, re.S).group(0)
    fuori = js.replace(blocco, "")
    for parola in ('"Entra"', '"Esci"', '"letture"', '"appunti"'):
        assert parola not in fuori, "{} e' scritta fuori dalle due lingue".format(parola)


@pytest.fixture
def ricarica_deepgram():
    """Ricaricare un modulo lo lascia ricaricato anche per i test dopo.

    Senza il giro di ritorno, il test che impone il francese lo lasciava
    acceso e il test della richiesta, piu' avanti, trovava language=fr.
    """
    import importlib
    import os
    from server import deepgram
    CHIAVI = ("DEEPGRAM_LINGUA", "DEEPGRAM_LINGUA_FORZATA")

    def con(**env):
        for k in CHIAVI:
            os.environ.pop(k, None)
        os.environ.update(env)
        return importlib.reload(deepgram)

    yield con
    for k in CHIAVI:
        os.environ.pop(k, None)
    importlib.reload(deepgram)


def test_la_trascrizione_non_segue_piu_la_lingua_del_servizio(ricarica_deepgram):
    """DEEPGRAM_LINGUA=it e' rimasta nel servizio da quando l'app parlava una
    lingua sola: oggi farebbe trascrivere l'inglese come italiano."""
    assert ricarica_deepgram(DEEPGRAM_LINGUA="it").LINGUA == "multi"


def test_ma_una_lingua_si_puo_ancora_imporre(ricarica_deepgram):
    assert ricarica_deepgram(DEEPGRAM_LINGUA_FORZATA="fr").LINGUA == "fr"


def test_una_voce_tradotta_a_meta_si_vede():
    """Il controllo di sopra deve ancora saper fallire: se no non prova niente."""
    import re
    finto = """var DETTO = {
    it: {ciao: "Ciao", soloQui: "Solo in italiano"},
    en: {ciao: "Hi"}
  };"""
    blocco = re.search(r"var DETTO = \{(.*?)\n  \};", finto, re.S).group(1)
    meta = blocco.split("en: {", 1)
    chiavi = lambda b: set(re.findall(r"(?:^|[{,])\s*(\w+):", b, re.M))
    assert chiavi(meta[0].replace("it: {", "")) ^ chiavi(meta[1]) == {"soloQui"}


def test_una_frase_coi_due_punti_non_e_una_voce():
    """Quello che ha ingannato il controllo di prima."""
    import re
    finto = """var DETTO = {
    it: {boxOk: "Box collegato: la tua cartella e' pronta"},
    en: {boxOk: "Box connected: your folder is ready"}
  };"""
    blocco = re.search(r"var DETTO = \{(.*?)\n  \};", finto, re.S).group(1)
    meta = blocco.split("en: {", 1)
    chiavi = lambda b: set(re.findall(r"(?:^|[{,])\s*(\w+):", b, re.M))
    assert chiavi(meta[0].replace("it: {", "")) == chiavi(meta[1]) == {"boxOk"}


def test_chi_sta_a_casa_puo_comunque_entrare():
    """Chi arriva col token non incontra mai la pagina di benvenuto: il
    server gli serve la bacheca. Se il menu non gli offre l'iscrizione,
    e' l'unico posto da cui non si puo' entrare."""
    js = _sincronizza()
    assert 'if (d.casa && !d.dentro) return;' not in js, \
        "il menu torna indietro prima di offrire l'accesso"
    assert '"/api/entra"' in js


# ---- le scadenze, dette all'apertura ----
# I promemoria vanno per email, ma l'email arriva solo dove Resend puo'
# consegnare. La scadenza pero' e' scritta negli stick: chi apre la
# bacheca ce l'ha davanti, e per dirgliela non serve nessun servizio.

def test_la_bacheca_dice_cosa_e_scaduto_quando_la_apri():
    js = _sincronizza()
    assert "function scadute()" in js
    assert "dilloSubito()" in js, "non viene chiamata all'avvio"


def test_guarda_gli_stick_dello_spazio_giusto():
    """Con due bacheche nello stesso browser le chiavi sono prefissate:
    senza NS si conterebbero le scadenze di un'altra persona."""
    js = _sincronizza()
    i = js.index("function scadute()")
    assert 'NS + "postit-miei"' in js[i:i + 400], "legge le chiavi senza prefisso"


def test_se_il_salvataggio_e_rotto_non_si_pianta_la_pagina():
    """scadute() gira prima di tutto: se alza, non parte nemmeno il menu."""
    js = _sincronizza()
    i = js.index("function scadute()")
    pezzo = js[i:i + 700]
    assert "try {" in pezzo and "catch" in pezzo


def test_le_due_lingue_hanno_le_parole_delle_scadenze():
    js = _sincronizza()
    for p in ("unaScaduta", "tanteScadute"):
        assert js.count(p + ":") == 2, p + " non sta in tutte e due le lingue"
