"""Piu' bacheche per lo stesso account.

La cosa a cui stare attenti e' una sola: che quella che c'e' gia' non si
muova e non si confonda con le altre. Il resto - nomi, elenco, buttarne
una - e' contorno.
"""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from server import bacheca, bacheche, sessione, workos      # noqa: E402
from server.avvio import app                        # noqa: E402


@pytest.fixture
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.delenv("TOKEN", raising=False)
    return tmp_path


@pytest.fixture
def c():
    with TestClient(app) as cliente:
        yield cliente


def una_bacheca(titolo="Uno"):
    return {**bacheca.vuota(),
            "gruppi": [{"id": "g1", "name": "Prova"}],
            "miei": [{"id": "m1", "grp": "g1", "cat": "c", "k": titolo, "t": "", "secs": []}],
            "viste": [{"id": "v1", "name": "", "sel": "g1",
                       "lay": {"manual": False, "order": [], "size": {}, "open": []}}]}


def entra(c, chi="user_prova"):
    c.cookies.set(sessione.NOME, sessione.fai(chi))
    return chi


# ---- dove finiscono i file ----

def test_la_prima_bacheca_resta_dov_era(pulito):
    """Nessuna migrazione: chi ne ha gia' una non se la vede spostare."""
    assert bacheca.file_bacheca("user_x") == bacheca.file_bacheca("user_x", "")
    assert "s" not in bacheca.file_bacheca("user_x").parts


def test_le_altre_stanno_ognuna_per_conto_suo(pulito):
    bacheca.scrivi(una_bacheca("Lavoro"), utente="user_x")
    bacheca.scrivi(una_bacheca("Casa"), utente="user_x", spazio="b123")
    assert bacheca.leggi("user_x")[1]["miei"][0]["k"] == "Lavoro"
    assert bacheca.leggi("user_x", "b123")[1]["miei"][0]["k"] == "Casa"


def test_le_revisioni_non_si_mescolano(pulito):
    bacheca.scrivi(una_bacheca(), utente="user_x")
    bacheca.scrivi(una_bacheca(), utente="user_x")
    assert bacheca.leggi("user_x")[0] == 2
    assert bacheca.leggi("user_x", "b123")[0] == 0, "una bacheca nuova parte da zero"


def test_un_nome_storto_non_esce_dalla_cartella(pulito):
    for brutto in ("../..", "s/../..", "a b"):
        with pytest.raises(ValueError):
            bacheca.cartella_di("user_x", brutto)


# ---- l'elenco ----

def test_la_prima_c_e_sempre_anche_se_vuota(pulito):
    e = bacheche.elenco("user_nuovo")
    assert len(e) == 1 and e[0]["id"] == "" and e[0]["prima"] is True


def test_se_ne_aggiungono_e_si_rinominano(pulito):
    v = bacheche.aggiungi("user_x", "  Corso   di   latino ")
    assert v["nome"] == "Corso di latino", "lo spazio di troppo non si tiene"
    assert v["id"].startswith("b")
    bacheche.rinomina("user_x", v["id"], "Latino")
    assert [x["nome"] for x in bacheche.elenco("user_x")][1] == "Latino"


def test_troppe_non_se_ne_fanno(pulito):
    for i in range(bacheche.MASSIMO - 1):
        bacheche.aggiungi("user_x", "n%d" % i)
    with pytest.raises(ValueError):
        bacheche.aggiungi("user_x", "una di troppo")


def test_buttarne_una_porta_via_i_suoi_file_e_non_gli_altri(pulito):
    v = bacheche.aggiungi("user_x", "Da buttare")
    bacheca.scrivi(una_bacheca("Resta"), utente="user_x")
    bacheca.scrivi(una_bacheca("Sparisce"), utente="user_x", spazio=v["id"])
    assert bacheca.file_bacheca("user_x", v["id"]).exists()
    bacheche.togli("user_x", v["id"])
    assert not bacheca.cartella_di("user_x", v["id"]).exists()
    assert bacheca.leggi("user_x")[1]["miei"][0]["k"] == "Resta"
    assert len(bacheche.elenco("user_x")) == 1


def test_la_prima_si_rinomina_come_le_altre(pulito):
    """Prima non si poteva: "si chiama come l'account". Da fuori era un
    difetto - una bacheca che non si puo' chiamare come vuoi."""
    bacheche.rinomina("user_x", "", "  Studio   legale ")
    e = bacheche.elenco("user_x")
    assert e[0]["nome"] == "Studio legale" and e[0]["prima"] is True
    with pytest.raises(ValueError):
        bacheche.rinomina("user_x", "", "   ")


def test_la_prima_si_butta_e_sale_quella_dopo(pulito):
    """Il suo posto nel percorso resta - e' quello di sempre - ma dentro
    ci va la bacheca che viene dopo. Chi guarda vede sparire quella che
    voleva buttare, e le altre sono tutte li'."""
    bacheca.scrivi(una_bacheca("La prima"), utente="user_x")
    bacheche.rinomina("user_x", "", "La prima")
    due = bacheche.aggiungi("user_x", "La seconda")
    tre = bacheche.aggiungi("user_x", "La terza")
    bacheca.scrivi(una_bacheca("Contenuto due"), utente="user_x", spazio=due["id"])
    bacheca.scrivi(una_bacheca("Contenuto tre"), utente="user_x", spazio=tre["id"])

    bacheche.togli("user_x", "")

    e = bacheche.elenco("user_x")
    assert [x["nome"] for x in e] == ["La seconda", "La terza"], "la prima e' sparita"
    assert e[0]["id"] == "" and e[1]["id"] == tre["id"]
    assert bacheca.leggi("user_x")[1]["miei"][0]["k"] == "Contenuto due", \
        "al posto di sempre adesso c'e' quella che e' salita"
    assert not bacheca.cartella_di("user_x", due["id"]).exists(), "e la sua cartella non c'e' piu'"
    assert bacheca.leggi("user_x", tre["id"])[1]["miei"][0]["k"] == "Contenuto tre", \
        "la terza non l'ha toccata nessuno"


def test_l_ultima_bacheca_non_si_butta(pulito):
    """Una sola che si butta lascia un account senza niente: quello si
    chiama chiudere il profilo, ed e' un altro pulsante."""
    with pytest.raises(ValueError):
        bacheche.togli("user_x", "")


# ---- dalle rotte ----

def test_senza_account_di_bacheche_ce_n_e_una(c, pulito):
    d = c.get("/api/bacheche").json()
    assert d["piu_di_una"] is False and d["bacheche"] == []
    assert c.post("/api/bacheche", json={"fai": "nuova", "nome": "x"}).status_code == 403


def test_con_l_account_si_apre_e_si_scrive_in_quella_giusta(c, pulito):
    entra(c)
    nuova = c.post("/api/bacheche", json={"fai": "nuova", "nome": "Casa"}).json()["fatto"]
    assert len(c.get("/api/bacheche").json()["bacheche"]) == 2

    c.post("/api/bacheca", json={"rev": 0, "salvataggio": una_bacheca("Sulla prima")})
    c.post("/api/bacheca?b=" + nuova["id"],
           json={"rev": 0, "salvataggio": una_bacheca("Sulla seconda")})

    prima = c.get("/api/bacheca").json()
    poi = c.get("/api/bacheca?b=" + nuova["id"]).json()
    assert prima["salvataggio"]["miei"][0]["k"] == "Sulla prima"
    assert poi["salvataggio"]["miei"][0]["k"] == "Sulla seconda"
    assert prima["rev"] == 1 and poi["rev"] == 1, "due revisioni separate"


def test_una_bacheca_che_non_e_tua_ti_riporta_alla_tua(c, pulito):
    """Un identificativo vecchio non deve diventare una schermata di errore."""
    entra(c, "user_uno")
    c.post("/api/bacheca", json={"rev": 0, "salvataggio": una_bacheca("La mia")})
    d = c.get("/api/bacheca?b=bdiunaltro").json()
    assert d["salvataggio"]["miei"][0]["k"] == "La mia"


def test_scrivere_su_una_che_non_e_tua_non_la_crea(c, pulito):
    entra(c, "user_uno")
    c.post("/api/bacheca?b=bfinta", json={"rev": 0, "salvataggio": una_bacheca("Tentativo")})
    assert not bacheca.cartella_di("user_uno", "bfinta").exists()
    assert bacheca.leggi("user_uno")[1]["miei"][0]["k"] == "Tentativo", "e' finita sulla sua"


def test_la_pagina_di_un_altra_bacheca_tiene_le_chiavi_separate(c, pulito, monkeypatch):
    """data-spazio prefissa localStorage: due bacheche non si mescolano.

    L'app ce l'ha da sempre - serviva alla versione di giurisprudenza - e
    qui tiene separate le bacheche senza che nell'app cambi una riga.

    Prima questo test chiedeva che la PRIMA bacheca restasse senza
    prefisso. Era il bug: senza prefisso finiva sotto le stesse chiavi
    della prima bacheca di chiunque altro apra la pagina su quel
    computer. Ora ogni bacheca di chi ha un account ne ha uno; resta
    senza solo casa, che un account non ce l'ha.
    """
    monkeypatch.setattr(workos, "disponibile", lambda: False)
    entra(c, "user_due")
    v = bacheche.aggiungi("user_due", "Casa")

    def tag(url):
        """Solo l'apertura di <html>: "data-spazio" compare anche nel codice."""
        t = c.get(url).text
        return t[t.index("<html"):t.index(">", t.index("<html")) + 1]

    import re
    quale = lambda u: (re.search(r'data-spazio="([^"]*)"', tag(u)) or [None, ""])[1]
    prima, altra = quale("/"), quale("/?b=" + v["id"])
    assert prima and altra, "ogni bacheca di chi ha un account ha il suo nome"
    assert prima != altra, "due bacheche sue non si mescolano"
    assert v["id"] in altra, "si vede di quale bacheca si tratta"
    assert quale("/?b=bnonesiste") == prima, "una non sua riporta alla sua"
