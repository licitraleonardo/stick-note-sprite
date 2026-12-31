# -*- coding: utf-8 -*-
"""Il Box di chi entra: OAuth, token tenuti al chiuso, rinnovo, scollega."""
import json
import time

import httpx
import pytest

from fastapi.testclient import TestClient

from server import bacheca, box, box_mio, conf
from server.avvio import app
from test_accesso import entra_come          # noqa: F401  (lo usano i test qui sotto)


@pytest.fixture
def c():
    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture(autouse=True)
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.setattr(box_mio.sessione, "_segreto", b"segreto-finto-per-i-test")
    monkeypatch.delenv("TOKEN", raising=False)
    return tmp_path


@pytest.fixture
def configurato(pulito, monkeypatch):
    # BOX_PER_UTENTE e' l'interruttore: senza, le chiavi da sole non
    # accendono niente, perche' l'indirizzo di ritorno va registrato
    # nella console di Box e non sempre si puo'.
    valori = {"BOX_PER_UTENTE": "1",
              "BOX_CLIENT_ID": "id-finto", "BOX_CLIENT_SECRET": "chiave-finta",
              "BACHECA_URL": "https://esempio.test"}
    monkeypatch.setattr(box_mio.conf, "valore", lambda n, d="": valori.get(n, d))
    return valori


# ---- i token non si leggono in chiaro ----

def test_quello_che_scriviamo_non_si_legge_a_occhio(pulito):
    box_mio.scrivi("user_aa", {"access": "T0KEN-SEGRET0", "refresh": "R3FRESH", "scade": 1})
    dentro = (pulito / "bacheche" / "user_aa" / "box.json").read_text(encoding="utf-8")
    assert "T0KEN-SEGRET0" not in dentro and "R3FRESH" not in dentro
    assert box_mio.leggi("user_aa")["access"] == "T0KEN-SEGRET0"


def test_un_file_manomesso_non_si_apre(pulito):
    box_mio.scrivi("user_aa", {"access": "T", "refresh": "R", "scade": 1})
    f = pulito / "bacheche" / "user_aa" / "box.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    d["chiuso"] = d["chiuso"][:-4] + "AAAA"
    f.write_text(json.dumps(d), encoding="utf-8")
    assert box_mio.leggi("user_aa") == {}, "firma che non torna: non ci si fida"


def test_con_un_altro_segreto_non_si_apre(pulito, monkeypatch):
    box_mio.scrivi("user_aa", {"access": "T", "refresh": "R", "scade": 1})
    monkeypatch.setattr(box_mio.sessione, "_segreto", b"un-altro-segreto-diverso")
    assert box_mio.leggi("user_aa") == {}


def test_senza_file_non_c_e_niente(pulito):
    assert box_mio.leggi("mai_visto") == {}
    assert box_mio.collegato("mai_visto") is False


# ---- il giro dell'OAuth ----

def test_senza_configurazione_non_si_parte(pulito, monkeypatch):
    monkeypatch.setattr(box_mio.conf, "valore", lambda n, d="": "")
    assert box_mio.acceso() is False
    with pytest.raises(box_mio.ErroreBox):
        box_mio.dove_mandarlo("stato-x")


def test_dove_si_manda_la_persona(configurato):
    u = box_mio.dove_mandarlo("stato-x")
    assert u.startswith("https://account.box.com/api/oauth2/authorize?")
    assert "client_id=id-finto" in u and "state=stato-x" in u
    assert "redirect_uri=https%3A%2F%2Fesempio.test%2Fapi%2Fbox%2Ftorna" in u
    assert "chiave-finta" not in u, "il segreto non esce mai dal server"


def test_niente_parametri_che_box_ignora(configurato):
    """Quale account autorizza non si sceglie: provati e inutili.

    prompt=login vale solo con la sessione di Box vecchia, e la
    schermata che mostra non ha l'accesso con Google; max_age e
    select_account li ignora. Restano i cinque parametri veri, e il
    controllo su chi ha autorizzato si fa dopo, con chi_e().
    """
    u = box_mio.dove_mandarlo("stato-x")
    assert "prompt=" not in u and "max_age=" not in u


def _risposta(monkeypatch, roba, codice=200, chi=None):
    visti = []

    def posta(url, data=None, timeout=None, **k):
        visti.append({"url": url, "data": dict(data or {})})
        r = httpx.Response(codice, json=roba, request=httpx.Request("POST", url))
        return r

    def prendi(url, params=None, headers=None, timeout=None, **k):
        visti.append({"url": url, "headers": dict(headers or {})})
        return httpx.Response(200, json=chi if chi is not None else {},
                              request=httpx.Request("GET", url))

    monkeypatch.setattr(box_mio.httpx, "post", posta)
    monkeypatch.setattr(box_mio.httpx, "get", prendi)
    return visti


def test_il_codice_diventa_due_token(configurato, monkeypatch):
    visti = _risposta(monkeypatch, {"access_token": "AAA", "refresh_token": "RRR",
                                    "expires_in": 3600})
    assert box_mio.entra_con("user_aa", "codice-123") is True
    assert visti[0]["data"]["grant_type"] == "authorization_code"
    assert visti[0]["data"]["code"] == "codice-123"
    assert box_mio.collegato("user_aa") is True
    assert box_mio.token_di("user_aa") == "AAA"


def test_se_box_dice_di_no_si_alza(configurato, monkeypatch):
    _risposta(monkeypatch, {"error": "invalid_grant"}, codice=400)
    with pytest.raises(box_mio.ErroreBox):
        box_mio.entra_con("user_aa", "codice-scaduto")


def test_un_token_scaduto_si_rinnova(configurato, monkeypatch):
    box_mio.scrivi("user_aa", {"access": "VECCHIO", "refresh": "RRR",
                               "scade": int(time.time()) - 10})
    visti = _risposta(monkeypatch, {"access_token": "NUOVO", "refresh_token": "RRR2",
                                    "expires_in": 3600})
    assert box_mio.token_di("user_aa") == "NUOVO"
    assert visti[0]["data"]["grant_type"] == "refresh_token"
    assert box_mio.leggi("user_aa")["refresh"] == "RRR2", "Box ruota il refresh: va riscritto"


def test_un_token_buono_non_si_rinnova(configurato, monkeypatch):
    box_mio.scrivi("user_aa", {"access": "BUONO", "refresh": "RRR",
                               "scade": int(time.time()) + 9999})
    visti = _risposta(monkeypatch, {"access_token": "MAI"})
    assert box_mio.token_di("user_aa") == "BUONO"
    assert visti == [], "nessuna chiamata inutile a Box"


def test_se_box_non_ridà_il_refresh_si_tiene_quello_vecchio(configurato, monkeypatch):
    box_mio.scrivi("user_aa", {"access": "V", "refresh": "RRR",
                               "scade": int(time.time()) - 10})
    _risposta(monkeypatch, {"access_token": "N", "expires_in": 600})
    box_mio.token_di("user_aa")
    assert box_mio.leggi("user_aa")["refresh"] == "RRR"


def test_scollegare_butta_il_file(configurato, monkeypatch):
    _risposta(monkeypatch, {})
    box_mio.scrivi("user_aa", {"access": "A", "refresh": "R", "scade": 9999999999})
    assert box_mio.stacca("user_aa") is True
    assert box_mio.collegato("user_aa") is False


def test_scollegare_chi_non_era_collegato_non_rompe(configurato, monkeypatch):
    _risposta(monkeypatch, {})
    assert box_mio.stacca("mai_visto") is False


def test_se_box_non_risponde_alla_revoca_si_scollega_lo_stesso(configurato, monkeypatch):
    def esplode(*a, **k): raise httpx.ConnectError("niente rete")
    monkeypatch.setattr(box_mio.httpx, "post", esplode)
    box_mio.scrivi("user_aa", {"access": "A", "refresh": "R", "scade": 9999999999})
    assert box_mio.stacca("user_aa") is True
    assert box_mio.collegato("user_aa") is False, "il nostro l'abbiamo buttato"


# ---- la strada verso il suo Box ----

def test_la_via_di_chi_non_ha_collegato_niente(configurato):
    assert box_mio.via_di("user_aa") is None
    assert box_mio.via_di("") is None


def test_la_via_di_chi_ha_collegato(configurato):
    box_mio.scrivi("user_aa", {"access": "AAA", "refresh": "R",
                               "scade": int(time.time()) + 9999})
    v = box_mio.via_di("user_aa")
    assert v.di_una_persona is True
    assert v.url("folders/0/items") == "https://api.box.com/2.0/folders/0/items"
    assert v.intestazioni["Authorization"] == "Bearer AAA"


def test_col_token_si_parla_con_box_non_col_gateway(configurato, monkeypatch):
    """La prova che conta: la chiamata va a api.box.com con la sua chiave."""
    andate = []

    def risposta(r):
        andate.append({"url": str(r.url), "auth": r.headers.get("authorization", "")})
        return httpx.Response(200, json={"entries": [
            {"type": "file", "id": "9", "name": "mio.pdf", "size": 10}]})

    box_mio.scrivi("user_aa", {"access": "AAA", "refresh": "R",
                               "scade": int(time.time()) + 9999})
    with httpx.Client(transport=httpx.MockTransport(risposta)) as c:
        fuori = box.elenca("7", cliente=c, via=box_mio.via_di("user_aa"))
    assert [f["nome"] for f in fuori] == ["mio.pdf"]
    assert andate[0]["url"].startswith("https://api.box.com/2.0/folders/7/items")
    assert andate[0]["auth"] == "Bearer AAA"


# ---- le rotte ----

def test_chi_non_e_entrato_non_collega_niente(c):
    assert c.get("/api/box/collega", follow_redirects=False).status_code == 401
    assert c.post("/api/box/stacca").status_code == 401


def test_senza_configurazione_la_rotta_lo_dice(c, monkeypatch):
    from server import avvio
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: False)
    entra_come(c, monkeypatch, "user_aa")
    assert c.get("/api/box/collega", follow_redirects=False).status_code == 503


def test_collega_manda_a_box_e_si_ricorda_lo_stato(c, monkeypatch, pulito):
    from server import avvio
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: True)
    monkeypatch.setattr(avvio.box_mio, "dove_mandarlo",
                        lambda stato: "https://account.box.com/x?state=" + stato)
    entra_come(c, monkeypatch, "user_aa")
    r = c.get("/api/box/collega", follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"].startswith("https://account.box.com/")
    biscotto = r.headers.get("set-cookie", "")
    assert avvio.STATO_BOX in biscotto and "httponly" in biscotto.lower()


def test_il_ritorno_con_lo_stato_sbagliato_non_entra(c, monkeypatch, pulito):
    from server import avvio
    chiamato = []
    monkeypatch.setattr(avvio.box_mio, "entra_con",
                        lambda u, code: chiamato.append(code))
    entra_come(c, monkeypatch, "user_aa")
    c.cookies.set(avvio.STATO_BOX, "quello-giusto")
    r = c.get("/api/box/torna?code=abc&state=quello-sbagliato", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/?box=no"
    assert chiamato == [], "con lo stato sbagliato non si scambia niente"


def test_il_ritorno_buono_collega(c, monkeypatch, pulito):
    from server import avvio
    chiamato = []
    monkeypatch.setattr(avvio.box_mio, "entra_con",
                        lambda u, code: chiamato.append((u, code)))
    entra_come(c, monkeypatch, "user_aa")
    c.cookies.set(avvio.STATO_BOX, "stato-x")
    r = c.get("/api/box/torna?code=abc&state=stato-x", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/?box=si"
    assert chiamato == [("user_aa", "abc")]


def test_se_la_persona_dice_di_no_a_box(c, monkeypatch, pulito):
    from server import avvio
    entra_come(c, monkeypatch, "user_aa")
    c.cookies.set(avvio.STATO_BOX, "stato-x")
    r = c.get("/api/box/torna?error=access_denied&state=stato-x", follow_redirects=False)
    assert r.headers["location"] == "/?box=no"


def test_il_deposito_dice_se_e_il_tuo_box(c, monkeypatch, pulito):
    from server import avvio
    monkeypatch.setattr(avvio.box, "gateway", (lambda v: (lambda: v))(""))
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: True)
    entra_come(c, monkeypatch, "user_aa")
    d = c.get("/api/deposito").json()
    assert d["collegato"] is False and d["mio"] is False
    assert d["puoi_collegare"] is True, "cosi' il menu sa che puo' offrirlo"


def test_se_il_token_scade_non_si_vede_la_cartella_di_un_altro(c, monkeypatch, pulito):
    """Il caso brutto: hai collegato Box, il token muore, e ti ritrovi
    davanti la cartella della demo - che e' di qualcun altro - senza che
    niente te lo dica. Meglio dire che e' scaduto."""
    from server import avvio
    monkeypatch.setattr(avvio.box, "gateway", (lambda v: (lambda: v))("http://finto/gateway"))
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: True)
    monkeypatch.setattr(avvio.box_mio, "collegato", lambda u: True)
    monkeypatch.setattr(avvio.box_mio, "via_di",
                        lambda u: (_ for _ in ()).throw(box_mio.ErroreBox("refresh morto")))
    monkeypatch.setattr(avvio.box, "da_leggere",
                        lambda **k: [{"id": "1", "nome": "della-demo.pdf", "byte": 1}])
    entra_come(c, monkeypatch, "user_aa")
    d = c.get("/api/deposito").json()
    assert d["scaduto"] is True and d["mio"] is True
    assert d["file"] == [], "non un file che non e' suo"


def test_col_token_scaduto_nemmeno_il_caricamento_prende_roba_altrui(c, monkeypatch, pulito):
    from server import avvio
    monkeypatch.setattr(avvio.box, "gateway", (lambda v: (lambda: v))("http://finto/gateway"))
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: True)
    monkeypatch.setattr(avvio.box_mio, "collegato", lambda u: True)
    monkeypatch.setattr(avvio.box_mio, "via_di",
                        lambda u: (_ for _ in ()).throw(box_mio.ErroreBox("refresh morto")))
    preso = []
    monkeypatch.setattr(avvio.box, "prendi", lambda ids, via=None: preso.append(ids))
    entra_come(c, monkeypatch, "user_aa")
    r = c.post("/api/ingest", data={"deposito": "111"})
    assert r.status_code >= 400
    assert preso == [], "non si e' nemmeno provato a prendere"


def test_a_casa_non_si_offre_di_collegare_box(c, monkeypatch, pulito):
    """Il Box personale e' di chi ha un account. A casa si legge quello del
    connettore, e _la_sua_via(None) non guarda nemmeno: la voce sarebbe un
    pulsante che porta a un 401."""
    from server import avvio
    monkeypatch.setattr(avvio.box, "gateway", (lambda v: (lambda: v))("http://finto/gateway"))
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: True)
    monkeypatch.setattr(avvio.box, "da_leggere", lambda **k: [])
    monkeypatch.setenv("TOKEN", "abc")
    d = c.get("/api/deposito", headers={"authorization": "Bearer abc"}).json()
    assert d["puoi_collegare"] is False


def test_chi_ha_un_account_invece_si(c, monkeypatch, pulito):
    from server import avvio
    monkeypatch.setattr(avvio.box, "gateway", (lambda v: (lambda: v))("http://finto/gateway"))
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: True)
    monkeypatch.setattr(avvio.box_mio, "collegato", lambda u: False)
    monkeypatch.setattr(avvio.box, "da_leggere", lambda **k: [])
    entra_come(c, monkeypatch, "user_aa")
    assert c.get("/api/deposito").json()["puoi_collegare"] is True


def test_senza_interruttore_le_chiavi_non_bastano(monkeypatch, tmp_path):
    """Le chiavi ci sono ma l'indirizzo di ritorno non e' registrato da Box.

    E' il caso vero: la console di Box rifiuta il salvataggio su un
    account senza developer, e il giro finirebbe su
    "redirect_uri_mismatch" dopo che la persona ha premuto un pulsante
    nostro. Meglio non mostrarlo.
    """
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.setattr(conf, "tutte", lambda: {
        "BOX_CLIENT_ID": "id-finto", "BOX_CLIENT_SECRET": "chiave-finta",
        "BACHECA_URL": "https://esempio.test"})
    monkeypatch.delenv("BOX_PER_UTENTE", raising=False)
    assert box_mio.acceso() is False


# ---- la cartella di casa non e' una demo ----
#
# Il connettore Sprites legge la cartella del padrone di casa: la sua, su
# Box, con dentro la sua roba. Finche' non c'era modo di collegare la
# propria, mostrarla a chi si iscriveva era il meno peggio. Adesso che il
# modo c'e', mostrarla sarebbe solo far leggere a uno la cartella di un
# altro senza dirglielo.

def test_chi_non_ha_collegato_non_vede_la_cartella_di_casa(c, monkeypatch, pulito):
    from server import avvio
    # il conftest mette SENZA_TOKEN=1 per comodita', e con quello chiunque
    # passerebbe per il padrone di casa: qui serve una persona qualunque
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setattr(avvio.box, "gateway", (lambda v: (lambda: v))("http://finto/gateway"))
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: True)
    monkeypatch.setattr(avvio.box_mio, "collegato", lambda u: False)
    monkeypatch.setattr(avvio.box, "da_leggere",
                        lambda **k: [{"id": "1", "nome": "di-casa.pdf", "byte": 1}])
    entra_come(c, monkeypatch, "user_aa")
    d = c.get("/api/deposito").json()
    assert d["file"] == [], "la cartella e' di un altro"
    assert d["collegato"] is False
    assert d["serve_collegare"] is True, "cosi' al suo posto si offre di collegare"
    assert d["puoi_collegare"] is True


def test_a_casa_sua_la_cartella_si_vede_ancora(c, monkeypatch, pulito):
    """Il padrone di casa non deve collegare niente a se stesso."""
    from server import avvio
    monkeypatch.setattr(avvio.box, "gateway", (lambda v: (lambda: v))("http://finto/gateway"))
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: True)
    monkeypatch.setattr(avvio.box, "da_leggere",
                        lambda **k: [{"id": "1", "nome": "di-casa.pdf", "byte": 1}])
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "abc")
    d = c.get("/api/deposito", headers={"authorization": "Bearer abc"}).json()
    assert [f["nome"] for f in d["file"]] == ["di-casa.pdf"]
    assert not d.get("serve_collegare")


def test_senza_collegamento_non_si_scarica_dalla_cartella_di_casa(c, monkeypatch, pulito):
    """L'elenco non glieli mostra, ma gli id sono numeri: si indovinano."""
    from server import avvio
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setattr(avvio.box, "gateway", (lambda v: (lambda: v))("http://finto/gateway"))
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: True)
    monkeypatch.setattr(avvio.box_mio, "collegato", lambda u: False)
    preso = []
    monkeypatch.setattr(avvio.box, "prendi", lambda ids, via=None: preso.append(ids))
    entra_come(c, monkeypatch, "user_aa")
    r = c.post("/api/ingest", data={"deposito": "111"})
    assert r.status_code >= 400
    assert preso == [], "non si e' nemmeno provato a prendere"


def test_con_l_interruttore_spento_la_demo_resta(c, monkeypatch, pulito):
    """Chi monta questa bacheca senza l'OAuth di Box non perde la cartella:
    senza un modo di collegare la propria, toglierla lascerebbe soltanto
    un pannello vuoto."""
    from server import avvio
    monkeypatch.setattr(avvio.box, "gateway", (lambda v: (lambda: v))("http://finto/gateway"))
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: False)
    monkeypatch.setattr(avvio.box, "da_leggere",
                        lambda **k: [{"id": "1", "nome": "di-casa.pdf", "byte": 1}])
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    entra_come(c, monkeypatch, "user_aa")
    d = c.get("/api/deposito").json()
    assert [f["nome"] for f in d["file"]] == ["di-casa.pdf"]
    assert not d.get("serve_collegare")


# ---- di chi e' il Box che hai collegato ----
#
# Il browser puo' essere dentro Box con un account diverso da quello con
# cui entri qui: il consenso lo prende quello, e se nessuno lo dice te ne
# accorgi solo davanti a una cartella che non riconosci.

def test_al_ritorno_si_chiede_a_box_chi_e(configurato, monkeypatch):
    visti = _risposta(monkeypatch, {"access_token": "AAA", "refresh_token": "RRR",
                                    "expires_in": 3600},
                      chi={"login": "io@esempio.test", "name": "Chi Entra"})
    assert box_mio.entra_con("user_aa", "codice-123") is True
    assert box_mio.email_del_box("user_aa") == "io@esempio.test"
    assert visti[-1]["url"] == box_mio.ME
    assert visti[-1]["headers"]["Authorization"] == "Bearer AAA"


def test_se_box_non_dice_chi_e_il_collegamento_vale_lo_stesso(configurato, monkeypatch):
    _risposta(monkeypatch, {"access_token": "AAA", "refresh_token": "RRR",
                            "expires_in": 3600})
    monkeypatch.setattr(box_mio.httpx, "get",
                        lambda *a, **k: (_ for _ in ()).throw(httpx.ConnectError("giu'")))
    assert box_mio.entra_con("user_aa", "codice-123") is True
    assert box_mio.collegato("user_aa") is True, "il token e' buono: e' il nome che manca"
    assert box_mio.email_del_box("user_aa") == ""


def test_il_deposito_dice_se_e_lo_stesso_account(c, monkeypatch, pulito):
    from server import avvio
    monkeypatch.setattr(avvio.box, "gateway", (lambda v: (lambda: v))("http://finto/gateway"))
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: True)
    monkeypatch.setattr(avvio.box_mio, "collegato", lambda u: True)
    monkeypatch.setattr(avvio.box_mio, "via_di", lambda u: box.Via("http://finto", "2.0/"))
    monkeypatch.setattr(avvio.box_mio, "email_del_box", lambda u: "user_aa@x")
    monkeypatch.setattr(avvio.box, "da_leggere", lambda **k: [])
    entra_come(c, monkeypatch, "user_aa")      # l'email del profilo e' user_aa@x
    d = c.get("/api/deposito").json()
    assert d["box_email"] == "user_aa@x"
    assert d["stesso_account"] is True


def test_il_deposito_dice_quando_e_un_altro_account(c, monkeypatch, pulito):
    from server import avvio
    monkeypatch.setattr(avvio.box, "gateway", (lambda v: (lambda: v))("http://finto/gateway"))
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: True)
    monkeypatch.setattr(avvio.box_mio, "collegato", lambda u: True)
    monkeypatch.setattr(avvio.box_mio, "via_di", lambda u: box.Via("http://finto", "2.0/"))
    monkeypatch.setattr(avvio.box_mio, "email_del_box", lambda u: "un-altro@esempio.test")
    monkeypatch.setattr(avvio.box, "da_leggere", lambda **k: [])
    entra_come(c, monkeypatch, "user_aa")
    d = c.get("/api/deposito").json()
    assert d["box_email"] == "un-altro@esempio.test"
    assert d["stesso_account"] is False, "cosi' il menu scrive quale, invece di «Box collegato»"


def test_se_non_sappiamo_la_tua_email_non_diciamo_che_e_un_altro(c, monkeypatch, pulito):
    """Senza l'email del profilo il confronto non si puo' fare: tacere."""
    from server import avvio
    monkeypatch.setattr(avvio.box, "gateway", (lambda v: (lambda: v))("http://finto/gateway"))
    monkeypatch.setattr(avvio.box_mio, "acceso", lambda: True)
    monkeypatch.setattr(avvio.box_mio, "collegato", lambda u: True)
    monkeypatch.setattr(avvio.box_mio, "via_di", lambda u: box.Via("http://finto", "2.0/"))
    monkeypatch.setattr(avvio.box_mio, "email_del_box", lambda u: "qualcuno@esempio.test")
    monkeypatch.setattr(avvio.profilo, "email_di", lambda u: "")
    monkeypatch.setattr(avvio.box, "da_leggere", lambda **k: [])
    entra_come(c, monkeypatch, "user_aa")
    d = c.get("/api/deposito").json()
    assert d["box_email"] == "qualcuno@esempio.test"
    assert "stesso_account" not in d
