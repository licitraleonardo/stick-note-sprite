"""I promemoria che scadono e l'email che lo dice. Resend non si chiama mai."""

import json
import sys
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import avvisi, bacheca, conf, resend             # noqa: E402
from server.avvio import app                                 # noqa: E402

ORA = datetime(2027, 1, 20, 10, 0)


def dt(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M")


@pytest.fixture(autouse=True)
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.delenv("TOKEN", raising=False)
    return tmp_path


def stick(id, k, at=None, ogni=None, t=""):
    m = {"id": id, "grp": "g1", "cat": "mio", "k": k, "t": t, "secs": []}
    if at:
        m["rem"] = {"at": at}
        if ogni:
            m["rem"]["ogni"] = ogni
    return m


def bacheca_con(*miei):
    return {**bacheca.vuota(),
            "gruppi": [{"id": "g1", "name": "Prova"}],
            "miei": list(miei),
            "viste": [{"id": "v1", "name": "", "sel": "g1",
                       "lay": {"manual": False, "order": [], "size": {}, "open": []}}]}


# ---------- quando scatta ----------

def test_una_volta_sola_prima_del_momento_niente():
    assert avvisi.occorrenza("2027-01-20T18:00", "", ORA) is None


def test_una_volta_sola_dopo_il_momento_scatta():
    assert avvisi.occorrenza("2027-01-20T09:00", "", ORA) == dt("2027-01-20T09:00")


def test_ogni_giorno_prende_quella_di_oggi():
    assert avvisi.occorrenza("2027-01-01T08:00", "giorno", ORA) == dt("2027-01-20T08:00")


def test_ogni_giorno_se_l_ora_non_e_ancora_passata_prende_ieri():
    assert avvisi.occorrenza("2027-01-01T23:00", "giorno", ORA) == dt("2027-01-19T23:00")


def test_ogni_settimana():
    # il 6 gennaio 2027 e' un mercoledi: la serie cade di mercoledi
    assert avvisi.occorrenza("2027-01-06T09:00", "settimana", ORA) == dt("2027-01-20T09:00")


def test_ogni_mese():
    assert avvisi.occorrenza("2026-11-15T09:00", "mese", ORA) == dt("2027-01-15T09:00")


def test_ogni_mese_se_il_giorno_non_e_ancora_arrivato_torna_al_mese_prima():
    assert avvisi.occorrenza("2026-11-25T09:00", "mese", ORA) == dt("2026-12-25T09:00")


def test_il_31_in_un_mese_corto_non_sfora():
    """31 gennaio + un mese e' il 28 febbraio, non il 3 marzo."""
    quando = avvisi.occorrenza("2027-01-31T09:00", "mese", datetime(2027, 2, 28, 12, 0))
    assert quando == dt("2027-02-28T09:00")


def test_ogni_anno():
    assert avvisi.occorrenza("2024-03-02T09:00", "anno", ORA) == dt("2026-03-02T09:00")


def test_una_data_storta_non_fa_male():
    assert avvisi.occorrenza("domani", "", ORA) is None
    assert avvisi.occorrenza("", "giorno", ORA) is None
    assert avvisi.occorrenza(None, None, ORA) is None


def test_un_ogni_che_non_conosciamo_vale_una_volta_sola():
    assert avvisi.occorrenza("2027-01-19T09:00", "luna piena", ORA) == dt("2027-01-19T09:00")


# ---------- chi va avvisato ----------

def test_chi_e_scaduto_e_chi_no():
    s = bacheca_con(stick("m1", "Bolletta", "2027-01-19T09:00"),
                    stick("m2", "Dentista", "2027-02-01T09:00"),
                    stick("m3", "Senza promemoria"))
    voci = avvisi.da_avvisare(s, {}, ORA)
    assert [m["k"] for m, _ in voci] == ["Bolletta"]


def test_chi_e_gia_stato_avvisato_non_si_ripete():
    s = bacheca_con(stick("m1", "Bolletta", "2027-01-19T09:00"))
    assert avvisi.da_avvisare(s, {"m1": "2027-01-19T09:00"}, ORA) == []


def test_ma_la_volta_dopo_si():
    """Avvisato ieri, oggi il promemoria quotidiano torna."""
    s = bacheca_con(stick("m1", "Pillola", "2027-01-01T08:00", "giorno"))
    voci = avvisi.da_avvisare(s, {"m1": "2027-01-19T08:00"}, ORA)
    assert [segno for _, segno in voci] == ["2027-01-20T08:00"]


# ---------- l'email ----------

def test_un_promemoria_solo_ha_il_titolo_nell_oggetto():
    oggetto, testo = avvisi.messaggio([(stick("m1", "Bolletta", t="da pagare"), "2027-01-19T09:00")])
    assert oggetto == "Reminder: Bolletta"
    assert "Bolletta (19/01 at 09:00)" in testo and "da pagare" in testo


def test_tanti_promemoria_una_email_sola():
    voci = [(stick("m1", "Uno"), "2027-01-19T09:00"), (stick("m2", "Due"), "2027-01-20T08:00")]
    oggetto, testo = avvisi.messaggio(voci)
    assert oggetto == "2 reminders"
    assert "Uno" in testo and "Due" in testo


def test_il_link_alla_bacheca_se_c_e():
    _, testo = avvisi.messaggio([(stick("m1", "Uno"), "2027-01-19T09:00")], dove="https://qui.invalid/")
    assert "https://qui.invalid/" in testo


def test_l_email_dei_promemoria_e_in_inglese():
    """L'app nasce in inglese e il salvataggio non dice in che lingua la
    legge chi l'ha scritta: allora l'email parla la lingua di partenza.
    L'avviso di spesa no, quello arriva a chi tiene la bacheca."""
    oggetto, testo = avvisi.messaggio([(stick("m1", "Rent"), "2027-01-19T09:00")],
                                      dove="https://qui.invalid/")
    _, tanti = avvisi.messaggio([(stick("m1", "Rent"), "2027-01-19T09:00"),
                                 (stick("m2", "Gym"), "2027-01-20T08:00")])
    tutto = oggetto + "\n" + testo + "\n" + tanti
    for italiana in ("Promemoria", "promemoria", "Era l'ora", "La bacheca", " alle "):
        assert italiana not in tutto, "{} e' rimasta in italiano".format(italiana)
    assert "Reminder: Rent" in oggetto
    assert "This one was due:" in testo and "Your board:" in testo


# ---------- il giro intero ----------

def mandate():
    partite = []
    def finta(oggetto, testo, a=None, html=None, cliente=None):
        partite.append((oggetto, testo))
        return "em_1"
    return partite, finta


def test_il_giro_manda_una_email_e_se_lo_segna(tmp_path):
    bacheca.scrivi(bacheca_con(stick("m1", "Bolletta", "2027-01-19T09:00")), rev_attesa=0)
    partite, finta = mandate()
    r = avvisi.giro(manda=finta, ora=ORA)
    assert r["mandati"] == 1 and len(partite) == 1
    assert json.loads((tmp_path / "avvisati.json").read_text())["m1"] == "2027-01-19T09:00"


def test_due_giri_di_fila_una_email_sola(tmp_path):
    bacheca.scrivi(bacheca_con(stick("m1", "Bolletta", "2027-01-19T09:00")), rev_attesa=0)
    partite, finta = mandate()
    avvisi.giro(manda=finta, ora=ORA)
    r = avvisi.giro(manda=finta, ora=ORA)
    assert len(partite) == 1 and r["mandati"] == 0


def test_la_bacheca_non_viene_toccata(tmp_path):
    """Il promemoria che si ripete non si riscrive: la revisione non si muove."""
    bacheca.scrivi(bacheca_con(stick("m1", "Pillola", "2027-01-01T08:00", "giorno")), rev_attesa=0)
    rev_prima, prima = bacheca.leggi()
    partite, finta = mandate()
    avvisi.giro(manda=finta, ora=ORA)
    rev_dopo, dopo = bacheca.leggi()
    assert rev_prima == rev_dopo and prima == dopo


def test_uno_stick_cancellato_esce_dal_registro(tmp_path):
    bacheca.scrivi(bacheca_con(stick("m1", "Bolletta", "2027-01-19T09:00")), rev_attesa=0)
    partite, finta = mandate()
    avvisi.giro(manda=finta, ora=ORA)
    rev, _ = bacheca.leggi()
    bacheca.scrivi(bacheca_con(stick("m2", "Altro")), rev_attesa=rev)
    avvisi.giro(manda=finta, ora=ORA)
    assert json.loads((tmp_path / "avvisati.json").read_text()) == {}


def test_senza_niente_da_dire_non_manda(tmp_path):
    bacheca.scrivi(bacheca_con(stick("m1", "Dentista", "2027-02-01T09:00")), rev_attesa=0)
    partite, finta = mandate()
    r = avvisi.giro(manda=finta, ora=ORA)
    assert r["mandati"] == 0 and partite == []


# ---------- la rotta ----------

@pytest.fixture
def c():
    with TestClient(app) as cliente:
        yield cliente


def test_senza_email_collegata_la_rotta_lo_dice(c, monkeypatch):
    monkeypatch.setattr(resend, "disponibile", lambda: False)
    r = c.post("/api/avvisi")
    assert r.status_code == 200 and r.json()["mandati"] == 0


def test_la_rotta_vuole_il_token(c, monkeypatch):
    monkeypatch.setenv("TOKEN", "unsegreto")
    assert c.post("/api/avvisi").status_code == 401


def test_se_resend_si_lamenta_la_rotta_lo_dice(c, monkeypatch):
    monkeypatch.setattr(resend, "disponibile", lambda: True)
    def rotto(*a, **k): raise resend.ErroreEmail("503 da Resend", "http")
    monkeypatch.setattr(resend, "manda", rotto)
    bacheca.scrivi(bacheca_con(stick("m1", "Bolletta", "2020-01-01T09:00")), rev_attesa=0)
    r = c.post("/api/avvisi")
    assert r.status_code == 502 and "Resend" in r.json()["detail"]


# ---------- il modulo che parla con Resend ----------

import httpx                                                  # noqa: E402


def cliente_che(risponde):
    return httpx.Client(transport=httpx.MockTransport(risponde))


def test_manda_una_email_come_la_vuole_resend(monkeypatch):
    conf.scrivi({"RESEND_GATEWAY": "http://sprite.internal/v1/gateway/resend/x",
                 "AVVISI_DA": "Stick Note <prove@esempio.invalid>"})
    visto = {}

    def risponde(req):
        visto["url"] = str(req.url)
        visto["corpo"] = json.loads(req.content)
        visto["auth"] = req.headers.get("authorization")
        return httpx.Response(200, json={"id": "em_42"})

    idm = resend.manda("Oggetto", "Corpo", a="io@esempio.invalid", cliente=cliente_che(risponde))
    assert idm == "em_42"
    assert visto["url"].endswith("/emails")
    assert visto["corpo"]["to"] == ["io@esempio.invalid"]
    assert visto["corpo"]["subject"] == "Oggetto" and visto["corpo"]["text"] == "Corpo"
    assert visto["auth"] is None            # la chiave la mette il gateway, non noi


def test_senza_gateway_non_ci_prova_nemmeno(monkeypatch):
    with pytest.raises(resend.ErroreEmail) as e:
        resend.manda("O", "C", a="io@esempio.invalid")
    assert e.value.codice == "senza-chiave"


def test_senza_destinatario_si_ferma(monkeypatch):
    conf.scrivi({"RESEND_GATEWAY": "http://sprite.internal/v1/gateway/resend/x"})
    with pytest.raises(resend.ErroreEmail) as e:
        resend.manda("O", "C")
    assert e.value.codice == "senza-destinatario"


def test_se_resend_risponde_male_lo_dice(monkeypatch):
    conf.scrivi({"RESEND_GATEWAY": "http://sprite.internal/v1/gateway/resend/x"})
    cliente = cliente_che(lambda req: httpx.Response(422, text="dominio non verificato"))
    with pytest.raises(resend.ErroreEmail) as e:
        resend.manda("O", "C", a="io@esempio.invalid", cliente=cliente)
    assert e.value.codice == "http" and "422" in str(e.value)


def test_disponibile_vuole_gateway_e_destinatario(monkeypatch):
    assert not resend.disponibile()
    conf.scrivi({"RESEND_GATEWAY": "http://x"})
    assert not resend.disponibile()
    conf.scrivi({"AVVISI_A": "io@esempio.invalid"})
    assert resend.disponibile()


def test_l_ambiente_vince_sul_file(monkeypatch):
    """Quello che sta nel servizio e' voluto li': il file non lo scavalca."""
    conf.scrivi({"AVVISI_A": "dal-file@esempio.invalid"})
    assert resend.destinatario() == "dal-file@esempio.invalid"
    monkeypatch.setenv("AVVISI_A", "dall-ambiente@esempio.invalid")
    assert resend.destinatario() == "dall-ambiente@esempio.invalid"


def test_le_impostazioni_si_cambiano_una_alla_volta():
    conf.scrivi({"AVVISI_A": "io@esempio.invalid", "FUSO": "Europe/Rome"})
    conf.scrivi({"AVVISI_A": "altro@esempio.invalid"})
    assert conf.tutte() == {"AVVISI_A": "altro@esempio.invalid", "FUSO": "Europe/Rome"}
    conf.scrivi({"FUSO": None})
    assert conf.tutte() == {"AVVISI_A": "altro@esempio.invalid"}
