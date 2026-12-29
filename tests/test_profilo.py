# -*- coding: utf-8 -*-
"""L'email di chi si iscrive, e i promemoria che vanno a lui invece che a me."""
import json

import pytest

from server import avvisi, bacheca, profilo


@pytest.fixture
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    return tmp_path


def test_si_scrive_e_si_rilegge(pulito):
    profilo.scrivi("user_aa", email="tizio@example.com", quando="2026-12-29T10:00:00")
    assert profilo.email_di("user_aa") == "tizio@example.com"
    assert profilo.leggi("user_aa")["dal"] == "2026-12-29T10:00:00"


def test_l_email_nuova_sostituisce_la_vecchia(pulito):
    """WorkOS e' la fonte: chi la cambia la' la cambia qui."""
    profilo.scrivi("user_aa", email="prima@example.com", quando="2026-12-01T00:00:00")
    profilo.scrivi("user_aa", email="dopo@example.com", quando="2026-12-29T00:00:00")
    d = profilo.leggi("user_aa")
    assert d["email"] == "dopo@example.com"
    assert d["dal"] == "2026-12-01T00:00:00", "da quando c'e' non si riscrive"


def test_senza_profilo_non_si_inventa_niente(pulito):
    assert profilo.leggi("mai_visto") == {}
    assert profilo.email_di("mai_visto") == ""


def test_un_file_rotto_non_alza(pulito):
    import os
    d = pulito / "bacheche" / "user_aa"
    os.makedirs(str(d))
    (d / "profilo.json").write_text("{rotto", encoding="utf-8")
    assert profilo.email_di("user_aa") == ""


def test_tutti_elenca_chi_ha_una_cartella(pulito):
    profilo.scrivi("user_aa", email="a@example.com")
    profilo.scrivi("user_bb", email="b@example.com")
    bacheca.scrivi(bacheca.vuota(), rev_attesa=0, utente="user_cc")
    assert dict(profilo.tutti()) == {"user_aa": "a@example.com",
                                     "user_bb": "b@example.com", "user_cc": ""}


def test_un_nome_utente_storto_non_esce_dalla_cartella(pulito):
    with pytest.raises(ValueError):
        profilo.scrivi("../../fuori", email="x@example.com")


# ---- i promemoria vanno a ciascuno ----

def _bacheca_con_scadenza(testo="Bolletta"):
    """Uno stick con un promemoria gia' scaduto, nella forma dello schema v7."""
    return {**bacheca.vuota(),
            "gruppi": [{"id": "g1", "name": "Prova"}],
            "miei": [{"id": "m1", "grp": "g1", "cat": "mio", "k": testo, "t": "",
                      "secs": [], "rem": {"at": "2020-01-01T09:00"}}],
            "viste": [{"id": "v1", "name": "", "sel": "g1",
                       "lay": {"manual": False, "order": [], "size": {}, "open": []}}]}


def test_ognuno_riceve_i_suoi_promemaria_al_suo_indirizzo(pulito, monkeypatch):
    spedite = []
    monkeypatch.setattr(avvisi.resend, "manda",
                        lambda o, t, a=None, **k: spedite.append(a) or "id")
    monkeypatch.setattr(avvisi.conf, "valore", lambda *a, **k: "")
    bacheca.scrivi(_bacheca_con_scadenza("Casa"), rev_attesa=0)
    for u, e in (("user_aa", "a@example.com"), ("user_bb", "b@example.com")):
        profilo.scrivi(u, email=e)
        bacheca.scrivi(_bacheca_con_scadenza(u), rev_attesa=0, utente=u)

    esito = avvisi.giro_di_tutti()
    assert esito["mandati"] == 3
    assert sorted(x for x in spedite if x) == ["a@example.com", "b@example.com"]
    assert None in spedite, "quella di casa va dove dicono le impostazioni"


def test_chi_non_ha_email_si_salta(pulito, monkeypatch):
    """Meglio nessun avviso che l'avviso di uno mandato a un altro."""
    spedite = []
    monkeypatch.setattr(avvisi.resend, "manda",
                        lambda o, t, a=None, **k: spedite.append(a) or "id")
    monkeypatch.setattr(avvisi.conf, "valore", lambda *a, **k: "")
    bacheca.scrivi(_bacheca_con_scadenza("Senza"), rev_attesa=0, utente="user_muto")
    esito = avvisi.giro_di_tutti()
    assert esito["senza_email"] == 1
    assert spedite == [], "nemmeno a casa: la bacheca di casa non ha scadenze qui"


def test_un_indirizzo_rifiutato_non_ferma_gli_altri(pulito, monkeypatch):
    arrivate = []

    def manda(o, t, a=None, **k):
        if a == "rotto@example.com":
            raise avvisi.resend.ErroreEmail("422 indirizzo rifiutato", "http")
        arrivate.append(a)
        return "id"

    monkeypatch.setattr(avvisi.resend, "manda", manda)
    monkeypatch.setattr(avvisi.conf, "valore", lambda *a, **k: "")
    for u, e in (("user_aa", "rotto@example.com"), ("user_bb", "buono@example.com")):
        profilo.scrivi(u, email=e)
        bacheca.scrivi(_bacheca_con_scadenza(u), rev_attesa=0, utente=u)

    esito = avvisi.giro_di_tutti()
    assert arrivate == ["buono@example.com"]
    assert esito["mandati"] == 1 and len(esito["guai"]) == 1


def test_due_bacheche_della_stessa_persona_non_si_avvisano_a_vicenda(pulito, monkeypatch):
    """Un file "gia' avvisati" per bacheca: se no la seconda crede di aver gia' fatto."""
    from server import bacheche
    quante = []
    monkeypatch.setattr(avvisi.resend, "manda",
                        lambda o, t, a=None, **k: quante.append(a) or "id")
    monkeypatch.setattr(avvisi.conf, "valore", lambda *a, **k: "")
    profilo.scrivi("user_aa", email="a@example.com")
    seconda = bacheche.aggiungi("user_aa", "Casa")["id"]
    bacheca.scrivi(_bacheca_con_scadenza("prima"), rev_attesa=0, utente="user_aa")
    bacheca.scrivi(_bacheca_con_scadenza("seconda"), rev_attesa=0,
                   utente="user_aa", spazio=seconda)
    esito = avvisi.giro_di_tutti()
    assert esito["mandati"] == 2, "una per bacheca"
