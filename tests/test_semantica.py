"""Cosa di uno stick si indicizza, e come si confrontano i vettori."""

import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import semantica                                 # noqa: E402


def stick(**kw):
    base = {"id": "m1", "grp": "g", "cat": "mio", "k": "Titolo", "t": "", "secs": []}
    base.update(kw)
    return base


def test_il_testo_mette_insieme_titolo_descrizione_e_sezioni():
    t = semantica.testo_di(stick(k="Bolletta", t="da pagare", secs=[
        {"type": "text", "title": "Importo", "body": "214 euro"}]))
    assert "Bolletta" in t and "da pagare" in t and "Importo" in t and "214 euro" in t


def test_le_sezioni_vuote_non_lasciano_buchi():
    t = semantica.testo_di(stick(secs=[{"type": "text", "title": "", "body": ""},
                                       {"type": "text", "title": "", "body": "qualcosa"}]))
    assert "\n\n\n" not in t and "qualcosa" in t


def test_anche_il_nome_del_file_conta():
    """Da dove viene uno stick e' un indizio: "riunione" e' una parola buona."""
    t = semantica.testo_di(stick(src=[{"n": "riunione-condominio.md", "u": "/api/fonte/1"}]))
    assert "riunione-condominio.md" in t


def test_un_post_it_non_e_un_libro():
    t = semantica.testo_di(stick(t="parola " * 5000))
    assert len(t) <= semantica.LUNGHEZZA


def test_l_impronta_cambia_col_contenuto_non_col_resto():
    uno = stick(k="Bolletta", t="da pagare")
    assert semantica.impronta(uno) == semantica.impronta(dict(uno, cat="u7", grp="altro"))
    assert semantica.impronta(uno) != semantica.impronta(dict(uno, t="pagata"))


def test_l_impronta_e_sempre_la_stessa():
    """Dopo un riavvio dello Sprite non si rifa' tutta la bacheca."""
    a = semantica.impronta(stick(k="Bolletta", t="da pagare"))
    b = semantica.impronta(stick(k="Bolletta", t="da pagare"))
    assert a == b and len(a) == 16


def test_coseno():
    assert semantica.coseno([1, 0], [1, 0]) == 1.0
    assert semantica.coseno([1, 0], [0, 1]) == 0.0
    assert round(semantica.coseno([1, 0], [-1, 0]), 6) == -1.0
    assert semantica.coseno([], [1, 0]) == 0.0
    assert semantica.coseno([1, 0], [1, 0, 0]) == 0.0      # lunghezze diverse
    assert semantica.coseno([0, 0], [1, 0]) == 0.0         # vettore nullo


def test_i_piu_vicini_in_ordine():
    v = {"a": [1, 0], "b": [0.9, 0.44], "c": [0, 1]}
    fuori = semantica.piu_vicini([1, 0], v, quanti=2)
    assert [i for i, _ in fuori] == ["a", "b"]


def test_chi_non_c_entra_resta_fuori():
    """Meglio nessuna risposta che una a caso."""
    v = {"lontano": [0, 1]}
    assert semantica.piu_vicini([1, 0], v, soglia=0.25) == []


def test_senza_vettori_nessun_risultato():
    assert semantica.piu_vicini([1, 0], {}) == []
    assert semantica.piu_vicini([1, 0], None) == []
