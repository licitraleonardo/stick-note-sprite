# -*- coding: utf-8 -*-
"""La copia della bacheca che si manda per email da sola."""

import base64
import json

import pytest

from fastapi.testclient import TestClient

from server import bacheca, copia, resend
from server.avvio import app


@pytest.fixture
def c():
    return TestClient(app)


def _bacheca(n=2):
    """La forma vera, presa da test_avvisi: lo schema v7 e' severo e un
    dizionario inventato a mano non lo passa."""
    return {**bacheca.vuota(),
            "gruppi": [{"id": "g1", "name": "Casa"}],
            "miei": [{"id": "s%d" % i, "grp": "g1", "cat": "mio",
                      "k": "Titolo %d" % i, "t": "testo", "secs": []}
                     for i in range(n)],
            "viste": [{"id": "v1", "name": "", "sel": "g1",
                       "lay": {"manual": False, "order": [], "size": {},
                               "open": []}}]}


@pytest.fixture
def casa(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    bacheca.scrivi(_bacheca(3), None, None, "")
    return tmp_path


class FintaResend(object):
    def __init__(self, rotto=None):
        self.visto = []
        self.rotto = rotto

    def __call__(self, oggetto, testo, a=None, html=None, cliente=None, allegati=None):
        if self.rotto:
            raise self.rotto
        self.visto.append({"oggetto": oggetto, "testo": testo, "a": a,
                           "allegati": allegati})
        return "email_123"


def test_la_copia_parte_con_la_bacheca_attaccata(casa, monkeypatch):
    finta = FintaResend()
    monkeypatch.setattr(resend, "manda", finta)
    d = copia.manda()
    assert d["mandata"] and d["stick"] == 3
    allegato = finta.visto[0]["allegati"][0]
    dentro = json.loads(base64.b64decode(allegato["content"]).decode("utf-8"))
    assert len(dentro["salvataggio"]["miei"]) == 3


def test_l_allegato_e_un_salvataggio_che_si_puo_ricaricare(casa, monkeypatch):
    """Se non ha la forma giusta non serve a niente il giorno che serve."""
    finta = FintaResend()
    monkeypatch.setattr(resend, "manda", finta)
    copia.manda()
    dentro = json.loads(base64.b64decode(
        finta.visto[0]["allegati"][0]["content"]).decode("utf-8"))
    s = dentro["salvataggio"]
    for campo in ("app", "versione", "gruppi", "categorie", "miei", "immagini",
                  "viste", "vista"):
        assert campo in s, "manca " + campo
    assert s["versione"] == 7


def test_il_nome_del_file_dice_il_giorno(casa, monkeypatch):
    import datetime
    finta = FintaResend()
    monkeypatch.setattr(resend, "manda", finta)
    oggi = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    assert oggi in finta.visto[0]["allegati"][0]["filename"] if copia.manda() else False
    assert oggi in copia.nome_file()


def test_l_oggetto_dice_quanti_stick(casa, monkeypatch):
    """Si vede dall'elenco delle email se un giorno e' partita vuota."""
    finta = FintaResend()
    monkeypatch.setattr(resend, "manda", finta)
    copia.manda()
    assert "3 stick" in finta.visto[0]["oggetto"]


def test_una_bacheca_vuota_non_si_manda(tmp_path, monkeypatch):
    """Meglio un errore che sovrascrivere una copia buona con una vuota."""
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.setattr(resend, "manda", FintaResend())
    with pytest.raises(resend.ErroreEmail):
        copia.manda()


def test_se_resend_si_lamenta_lo_dice(casa, monkeypatch):
    monkeypatch.setattr(resend, "manda",
                        FintaResend(rotto=resend.ErroreEmail("no", "http")))
    with pytest.raises(resend.ErroreEmail):
        copia.manda()


def test_non_si_mandano_le_bacheche_degli_iscritti(casa, monkeypatch):
    """Sono loro: spedirle a chi ospita non l'ha chiesto nessuno."""
    bacheca.scrivi(_bacheca(9), None, "user_aa", "")
    finta = FintaResend()
    monkeypatch.setattr(resend, "manda", finta)
    d = copia.manda()
    assert d["stick"] == 3, "ha preso quella di casa, non quella dell'iscritto"
    dentro = json.loads(base64.b64decode(
        finta.visto[0]["allegati"][0]["content"]).decode("utf-8"))
    assert len(dentro["salvataggio"]["miei"]) == 3


def test_resend_sa_mettere_un_allegato():
    """Il modulo deve passarlo a Resend com'e', non inventarselo."""
    visto = {}

    class Cliente(object):
        def post(self, url, json=None):
            visto.update(json or {})

            class R(object):
                status_code = 200

                @staticmethod
                def json():
                    return {"id": "x"}
            return R()

    import os
    os.environ["RESEND_GATEWAY"] = "http://finto"
    os.environ["AVVISI_A"] = "chi@esempio.it"
    try:
        resend.manda("o", "t", cliente=Cliente(),
                     allegati=[{"filename": "a.json", "content": "eyJ9"}])
    finally:
        os.environ.pop("RESEND_GATEWAY", None)
        os.environ.pop("AVVISI_A", None)
    assert visto["attachments"] == [{"filename": "a.json", "content": "eyJ9"}]


def test_senza_allegati_non_compare_il_campo():
    """Un campo vuoto in piu' e' un modo in buona fede di farsi dire di no."""
    visto = {}

    class Cliente(object):
        def post(self, url, json=None):
            visto.update(json or {})

            class R(object):
                status_code = 200

                @staticmethod
                def json():
                    return {"id": "x"}
            return R()

    import os
    os.environ["RESEND_GATEWAY"] = "http://finto"
    os.environ["AVVISI_A"] = "chi@esempio.it"
    try:
        resend.manda("o", "t", cliente=Cliente())
    finally:
        os.environ.pop("RESEND_GATEWAY", None)
        os.environ.pop("AVVISI_A", None)
    assert "attachments" not in visto


def test_una_bacheca_coi_gruppi_ma_senza_stick_si_manda(tmp_path, monkeypatch):
    """Vuota per davvero e' una cosa, svuotata apposta e' un'altra."""
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    b = {**bacheca.vuota(), "gruppi": [{"id": "g1", "name": "Casa"}],
         "viste": [{"id": "v1", "name": "", "sel": "g1",
                    "lay": {"manual": False, "order": [], "size": {}, "open": []}}]}
    bacheca.scrivi(b, None, None, "")
    finta = FintaResend()
    monkeypatch.setattr(resend, "manda", finta)
    assert copia.manda()["stick"] == 0


# ---- la rotta, non solo la funzione ----
# La prima volta avevo provato solo copia.manda(): i test erano verdi e
# la rotta non esisteva nemmeno, perche' il punto dove credevo di averla
# messa sta nel sottomodulo. Dieci test e nessuno che bussasse alla porta.

def test_la_rotta_esiste_e_vuole_il_token(c, monkeypatch):
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "abc")
    assert c.post("/api/copia").status_code == 401


def test_col_token_la_rotta_manda(c, monkeypatch, tmp_path):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    bacheca.scrivi(_bacheca(4), None, None, "")
    monkeypatch.setenv("TOKEN", "abc")
    finta = FintaResend()
    monkeypatch.setattr(resend, "manda", finta)
    r = c.post("/api/copia", headers={"authorization": "Bearer abc"})
    assert r.status_code == 200, r.text
    assert r.json()["stick"] == 4
    assert finta.visto, "non ha davvero chiamato Resend"


def test_se_la_copia_non_parte_la_rotta_lo_dice(c, monkeypatch, tmp_path):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    bacheca.scrivi(_bacheca(2), None, None, "")
    monkeypatch.setenv("TOKEN", "abc")
    monkeypatch.setattr(resend, "manda",
                        FintaResend(rotto=resend.ErroreEmail("no", "http")))
    r = c.post("/api/copia", headers={"authorization": "Bearer abc"})
    assert r.status_code == 502
