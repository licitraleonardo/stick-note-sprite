"""L'indice e la ricerca per senso. Pinecone non si chiama mai davvero."""

import json
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import bacheca, conf, pinecone, ricerca                 # noqa: E402
from server.avvio import app                                        # noqa: E402


@pytest.fixture(autouse=True)
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.delenv("TOKEN", raising=False)
    return tmp_path


def stick(id, k, t="", secs=None):
    return {"id": id, "grp": "g1", "cat": "mio", "k": k, "t": t, "secs": secs or []}


def bacheca_con(*miei):
    return {**bacheca.vuota(),
            "gruppi": [{"id": "g1", "name": "Prova"}],
            "miei": list(miei),
            "viste": [{"id": "v1", "name": "", "sel": "g1",
                       "lay": {"manual": False, "order": [], "size": {}, "open": []}}]}


def finto_embed(mappa, conto=None):
    """Vettori decisi da noi: cosi' si controlla chi e' vicino a chi."""
    def embed(testi, domanda=False, cliente=None):
        if conto is not None:
            conto.append(list(testi))
        fuori = []
        for t in testi:
            trovato = [0.0, 0.0, 0.0]
            for chiave, v in mappa.items():
                if chiave in t:
                    trovato = v
                    break
            fuori.append(trovato)
        return fuori
    return embed


# ---------- l'indice ----------

def test_indicizza_quello_che_c_e(tmp_path):
    s = bacheca_con(stick("m1", "Bolletta", "da pagare"), stick("m2", "Torta", "ricetta"))
    r = ricerca.indicizza(s, embed=finto_embed({"Bolletta": [1, 0, 0], "Torta": [0, 1, 0]}))
    assert r["rifatti"] == 2 and r["in_tutto"] == 2
    assert set(json.loads((tmp_path / "vettori.json").read_text())) == {"m1", "m2"}


def test_chi_non_e_cambiato_non_si_rifa(tmp_path):
    s = bacheca_con(stick("m1", "Bolletta", "da pagare"))
    conto = []
    e = finto_embed({"Bolletta": [1, 0, 0]}, conto)
    ricerca.indicizza(s, embed=e)
    r = ricerca.indicizza(s, embed=e)
    assert r["rifatti"] == 0 and len(conto) == 1


def test_chi_e_cambiato_si_rifa(tmp_path):
    e = finto_embed({"Bolletta": [1, 0, 0]})
    ricerca.indicizza(bacheca_con(stick("m1", "Bolletta", "da pagare")), embed=e)
    r = ricerca.indicizza(bacheca_con(stick("m1", "Bolletta", "pagata")), embed=e)
    assert r["rifatti"] == 1


def test_uno_stick_cancellato_esce_dall_indice(tmp_path):
    e = finto_embed({"Bolletta": [1, 0, 0], "Torta": [0, 1, 0]})
    ricerca.indicizza(bacheca_con(stick("m1", "Bolletta"), stick("m2", "Torta")), embed=e)
    ricerca.indicizza(bacheca_con(stick("m1", "Bolletta")), embed=e)
    assert set(ricerca.leggi()) == {"m1"}


def test_con_tutto_si_rifa_da_capo(tmp_path):
    s = bacheca_con(stick("m1", "Bolletta"))
    e = finto_embed({"Bolletta": [1, 0, 0]})
    ricerca.indicizza(s, embed=e)
    assert ricerca.indicizza(s, embed=e, tutto=True)["rifatti"] == 1


def test_uno_stick_senza_niente_dentro_non_si_indicizza(tmp_path):
    s = bacheca_con({"id": "m9", "grp": "g1", "cat": "mio", "k": "", "t": "", "secs": []})
    assert ricerca.indicizza(s, embed=finto_embed({}))["rifatti"] == 0


# ---------- la ricerca ----------

def niente_riordino(domanda, testi, quanti=8):
    raise RuntimeError("il riordino non risponde")


def test_trova_per_senso_non_per_lettere(tmp_path):
    """"pagamenti" non e' scritto da nessuna parte, ma la bolletta esce."""
    s = bacheca_con(stick("m1", "Bolletta", "scadenza di venerdi"), stick("m2", "Torta", "ricetta"))
    e = finto_embed({"Bolletta": [1, 0, 0], "Torta": [0, 1, 0], "pagamenti": [1, 0, 0]})
    ricerca.indicizza(s, embed=e)
    fuori = ricerca.cerca("pagamenti", salvataggio=s, embed=e,
                          riordina=lambda d, t, quanti=8: [(0, 0.9)])
    assert [x["id"] for x in fuori] == ["m1"] and fuori[0]["k"] == "Bolletta"


def test_il_riordino_decide_l_ordine(tmp_path):
    s = bacheca_con(stick("m1", "Uno", "cosa"), stick("m2", "Due", "cosa"))
    e = finto_embed({"Uno": [1, 0, 0], "Due": [0.99, 0.1, 0], "cerco": [1, 0, 0]})
    ricerca.indicizza(s, embed=e)
    fuori = ricerca.cerca("cerco", salvataggio=s, embed=e,
                          riordina=lambda d, t, quanti=8: [(1, 0.95), (0, 0.4)])
    assert [x["id"] for x in fuori] == ["m2", "m1"]


def test_se_il_riordino_non_risponde_resta_il_coseno(tmp_path):
    s = bacheca_con(stick("m1", "Bolletta", "scadenza"))
    e = finto_embed({"Bolletta": [1, 0, 0], "cerco": [1, 0, 0]})
    ricerca.indicizza(s, embed=e)
    fuori = ricerca.cerca("cerco", salvataggio=s, embed=e, riordina=niente_riordino)
    assert [x["id"] for x in fuori] == ["m1"]


def test_chi_non_c_entra_non_esce(tmp_path):
    s = bacheca_con(stick("m1", "Torta", "ricetta"))
    e = finto_embed({"Torta": [0, 1, 0], "motore": [1, 0, 0]})
    ricerca.indicizza(s, embed=e)
    assert ricerca.cerca("motore", salvataggio=s, embed=e,
                         riordina=lambda d, t, quanti=8: [(0, 0.9)]) == []


def test_senza_indice_nessuna_risposta(tmp_path):
    s = bacheca_con(stick("m1", "Bolletta"))
    assert ricerca.cerca("qualcosa", salvataggio=s, embed=finto_embed({})) == []


def test_una_domanda_vuota_non_chiama_nessuno(tmp_path):
    conto = []
    assert ricerca.cerca("   ", embed=finto_embed({}, conto)) == []
    assert conto == []


def test_gli_stick_spariti_non_escono_dai_risultati(tmp_path):
    """L'indice puo' essere piu' vecchio della bacheca: non si inventa stick."""
    vecchia = bacheca_con(stick("m1", "Bolletta"), stick("m2", "Torta"))
    e = finto_embed({"Bolletta": [1, 0, 0], "Torta": [0, 1, 0], "cerco": [1, 0, 0]})
    ricerca.indicizza(vecchia, embed=e)
    nuova = bacheca_con(stick("m2", "Torta"))
    fuori = ricerca.cerca("cerco", salvataggio=nuova, embed=e,
                          riordina=lambda d, t, quanti=8: [(0, 0.9)])
    assert all(x["id"] != "m1" for x in fuori)


# ---------- il modulo che parla con Pinecone ----------

def cliente_che(risponde):
    return httpx.Client(transport=httpx.MockTransport(risponde))


def test_embed_chiede_come_si_deve(tmp_path):
    conf.scrivi({"PINECONE_GATEWAY": "http://sprite.internal/v1/gateway/pinecone/x"})
    visto = {}

    def risponde(req):
        visto["url"] = str(req.url)
        visto["corpo"] = json.loads(req.content)
        return httpx.Response(200, json={"data": [{"values": [0.1, 0.2]}]})

    v = pinecone.embed(["ciao"], cliente=cliente_che(risponde))
    assert v == [[0.1, 0.2]]
    assert visto["url"].endswith("/embed")
    assert visto["corpo"]["parameters"]["input_type"] == "passage"


def test_una_domanda_si_rappresenta_diversamente(tmp_path):
    conf.scrivi({"PINECONE_GATEWAY": "http://x"})
    visto = {}

    def risponde(req):
        visto["corpo"] = json.loads(req.content)
        return httpx.Response(200, json={"data": [{"values": [0.1]}]})

    pinecone.embed(["ciao"], domanda=True, cliente=cliente_che(risponde))
    assert visto["corpo"]["parameters"]["input_type"] == "query"


def test_se_pinecone_rende_meno_vettori_del_dovuto_lo_dice(tmp_path):
    conf.scrivi({"PINECONE_GATEWAY": "http://x"})
    cliente = cliente_che(lambda req: httpx.Response(200, json={"data": [{"values": [0.1]}]}))
    with pytest.raises(pinecone.ErroreRicerca):
        pinecone.embed(["uno", "due"], cliente=cliente)


def test_niente_testi_niente_chiamata(tmp_path):
    conf.scrivi({"PINECONE_GATEWAY": "http://x"})
    def mai(req): raise AssertionError("non doveva chiamare")
    assert pinecone.embed(["", "  "], cliente=cliente_che(mai)) == []


def test_il_riordino_torna_indici_e_punteggi(tmp_path):
    conf.scrivi({"PINECONE_GATEWAY": "http://x"})
    cliente = cliente_che(lambda req: httpx.Response(200, json={
        "data": [{"index": 1, "score": 0.9}, {"index": 0, "score": 0.3}]}))
    assert pinecone.riordina("q", ["a", "b"], cliente=cliente) == [(1, 0.9), (0, 0.3)]


def test_un_indice_fuori_posto_si_butta(tmp_path):
    conf.scrivi({"PINECONE_GATEWAY": "http://x"})
    cliente = cliente_che(lambda req: httpx.Response(200, json={
        "data": [{"index": 9, "score": 0.9}, {"index": 0, "score": 0.3}]}))
    assert pinecone.riordina("q", ["a"], cliente=cliente) == [(0, 0.3)]


# ---------- le rotte ----------

@pytest.fixture
def c():
    with TestClient(app) as cliente:
        yield cliente


def test_senza_pinecone_la_ricerca_lo_dice(c):
    r = c.get("/api/cerca?q=qualcosa")
    assert r.status_code == 200 and r.json()["trovati"] == []


def test_cercare_non_vuole_il_token(c, monkeypatch):
    """Guardare la bacheca e' libero, e cercarla pure."""
    monkeypatch.setenv("TOKEN", "unsegreto")
    assert c.get("/api/cerca?q=x").status_code == 200


def test_rifare_l_indice_invece_si(c, monkeypatch):
    monkeypatch.setenv("TOKEN", "unsegreto")
    assert c.post("/api/indicizza").status_code == 401


# ---------- l'indice e' di chi entra, non della casa ----------
#
# Trovato girando il video: /api/indicizza metteva in pari sempre la
# bacheca di casa. Per chi era entrato con un account l'indice restava
# vuoto, e la ricerca per senso non poteva che rispondere niente.

def test_indicizza_la_bacheca_di_chi_chiama(c, monkeypatch):
    visti = {}

    def finto(salvataggio=None, embed=None, tutto=False, utente=None):
        visti["utente"] = utente
        return {"rifatti": 1, "in_tutto": 1, "tolti": 0}

    monkeypatch.setattr(ricerca, "indicizza", finto)
    monkeypatch.setattr(pinecone, "disponibile", lambda: True)
    from server import avvio
    monkeypatch.setattr(avvio, "chi_sei", lambda request: "user_77")
    r = c.post("/api/indicizza", json={})
    assert r.status_code == 200
    assert visti["utente"] == "user_77", "la sua, non quella di casa"


def test_senza_accesso_resta_la_bacheca_di_casa(c, monkeypatch):
    """L'automation chiama col token e non e' nessuno: li' non cambia niente."""
    visti = {}
    monkeypatch.setattr(ricerca, "indicizza",
                        lambda **k: visti.update(k) or {"rifatti": 0})
    monkeypatch.setattr(pinecone, "disponibile", lambda: True)
    from server import avvio
    monkeypatch.setattr(avvio, "chi_sei", lambda request: None)
    c.post("/api/indicizza", json={})
    assert visti["utente"] is None
