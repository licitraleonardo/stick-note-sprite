"""Entrare, uscire, e soprattutto non finire nella bacheca di un altro."""

import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import bacheca, benvenuto, conf, ricerca, sessione, workos   # noqa: E402


def e_la_porta(testo):
    """La pagina servita e' la porta, non la bacheca.

    Cercare "Sign in" non va: la bacheca si porta dentro
    sincronizza.js, che ha i nomi delle voci del menu in tutte e due
    le lingue - quella stringa c'e' sempre. Per un po' il test e'
    passato lo stesso, perche' sito/index.html in locale era una
    build vecchia, fatta prima che quelle voci esistessero: verde
    senza controllare niente. La riga della porta, invece, sta solo
    nella porta.
    """
    return benvenuto.RIGA in testo
from server.avvio import app                                     # noqa: E402


@pytest.fixture(autouse=True)
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.setattr(sessione, "_segreto", None)
    monkeypatch.delenv("TOKEN", raising=False)
    return tmp_path


@pytest.fixture
def c():
    with TestClient(app) as cliente:
        yield cliente


def acceso(monkeypatch):
    conf.scrivi({"WORKOS_CLIENT_ID": "client_123", "WORKOS_API_KEY": "sk_prova",
                 "BACHECA_URL": "https://esempio.sprites.app/"})


def con_stick(k):
    return {**bacheca.vuota(),
            "gruppi": [{"id": "g1", "name": "G"}],
            "miei": [{"id": "m1", "grp": "g1", "cat": "mio", "k": k, "t": "", "secs": []}],
            "viste": [{"id": "v1", "name": "", "sel": "g1",
                       "lay": {"manual": False, "order": [], "size": {}, "open": []}}]}


# ---------- andare da WorkOS ----------

def test_senza_workos_non_si_entra(c):
    assert c.get("/api/entra", follow_redirects=False).status_code == 503


def test_si_viene_portati_da_workos(c, monkeypatch):
    acceso(monkeypatch)
    r = c.get("/api/entra", follow_redirects=False)
    assert r.status_code == 302
    dove = r.headers["location"]
    assert dove.startswith("https://api.workos.com/user_management/authorize")
    assert "client_id=client_123" in dove and "provider=authkit" in dove
    assert "api%2Fentra%2Ftorna" in dove


def test_la_chiave_non_finisce_nell_indirizzo(c, monkeypatch):
    acceso(monkeypatch)
    assert "sk_prova" not in c.get("/api/entra", follow_redirects=False).headers["location"]


def test_lo_stato_viaggia_in_un_cookie_che_il_javascript_non_legge(c, monkeypatch):
    acceso(monkeypatch)
    r = c.get("/api/entra", follow_redirects=False)
    assert "httponly" in r.headers["set-cookie"].lower()


# ---------- tornare indietro ----------

def test_senza_stato_non_si_entra(c, monkeypatch):
    """Il codice non lo usiamo: si ricomincia il giro, e non si entra.

    Prima qui tornava un 400 in JSON. Lo stato manca anche per motivi
    onesti - una scheda rimasta aperta, il tasto indietro, il cookie
    scaduto - e in quei casi la persona si trovava davanti un errore
    senza niente da fare. Adesso riparte da /api/entra. Quello che
    conta, e che il test guarda, e' che non entri."""
    acceso(monkeypatch)
    r = c.get("/api/entra/torna?code=x&state=y", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/api/entra"
    assert sessione.NOME not in r.headers.get("set-cookie", "")


def test_con_uno_stato_che_non_e_il_nostro_non_si_entra(c, monkeypatch):
    """Qualcuno prova a farci entrare con il suo accesso: non attacca."""
    acceso(monkeypatch)
    c.get("/api/entra", follow_redirects=False)
    r = c.get("/api/entra/torna?code=x&state=inventato", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/api/entra"
    assert sessione.NOME not in r.headers.get("set-cookie", "")


def entra_come(c, monkeypatch, chi="user_01"):
    acceso(monkeypatch)
    monkeypatch.setattr(workos, "chi_e",
                        lambda codice, cliente=None: {"id": chi, "email": chi + "@x"})
    r = c.get("/api/entra", follow_redirects=False)
    stato = r.headers["set-cookie"].split("=")[1].split(";")[0]
    return c.get("/api/entra/torna?code=buono&state=" + stato, follow_redirects=False)


def test_si_entra_e_si_torna_alla_bacheca(c, monkeypatch):
    r = entra_come(c, monkeypatch)
    assert r.status_code == 302 and r.headers["location"] == "/"
    assert c.get("/api/io").json()["dentro"] is True


def test_se_workos_fa_i_capricci_non_si_entra(c, monkeypatch):
    acceso(monkeypatch)
    def male(codice, cliente=None):
        raise workos.ErroreAccesso("niente", "http")
    monkeypatch.setattr(workos, "chi_e", male)
    r = c.get("/api/entra", follow_redirects=False)
    stato = r.headers["set-cookie"].split("=")[1].split(";")[0]
    assert c.get("/api/entra/torna?code=x&state=" + stato,
                 follow_redirects=False).status_code == 502


def test_si_esce(c, monkeypatch):
    entra_come(c, monkeypatch)
    c.post("/api/esci")
    assert c.get("/api/io").json()["dentro"] is False


# ---------- la cosa che conta ----------

def test_ognuno_ha_la_sua_bacheca(c, monkeypatch):
    entra_come(c, monkeypatch, "user_01")
    c.post("/api/bacheca", json={"rev": 0, "salvataggio": con_stick("Mio")})
    c.post("/api/esci")

    entra_come(c, monkeypatch, "user_02")
    suoi = c.get("/api/bacheca").json()["salvataggio"]["miei"]
    assert suoi == [], "la bacheca di un altro non si vede"

    c.post("/api/bacheca", json={"rev": 0, "salvataggio": con_stick("Tuo")})
    c.post("/api/esci")

    entra_come(c, monkeypatch, "user_01")
    assert [m["k"] for m in c.get("/api/bacheca").json()["salvataggio"]["miei"]] == ["Mio"]


def test_entrato_si_scrive_senza_nessun_token(c, monkeypatch):
    monkeypatch.setenv("TOKEN", "unsegreto")
    entra_come(c, monkeypatch)
    assert c.post("/api/bacheca", json={"rev": 0, "salvataggio": con_stick("Mio")}
                  ).status_code == 200


def test_senza_essere_entrati_il_token_serve_ancora(c, monkeypatch):
    """La bacheca di casa e l'automation funzionano come prima."""
    monkeypatch.setenv("TOKEN", "unsegreto")
    assert c.post("/api/bacheca", json={"rev": 0, "salvataggio": con_stick("X")}
                  ).status_code == 401
    assert c.post("/api/bacheca", json={"rev": 0, "salvataggio": con_stick("X")},
                  headers={"authorization": "Bearer unsegreto"}).status_code == 200


def test_la_bacheca_di_casa_si_apre_col_suo_token(c, monkeypatch):
    """Non e' piu' una vetrina per tutti: ci vuole il token, come per scriverci."""
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "unsegreto")
    c.post("/api/bacheca", json={"rev": 0, "salvataggio": con_stick("Di casa")},
           headers={"authorization": "Bearer unsegreto"})
    con = c.get("/api/bacheca", headers={"authorization": "Bearer unsegreto"})
    assert [m["k"] for m in con.json()["salvataggio"]["miei"]] == ["Di casa"]


def test_un_cookie_ritoccato_non_apre_niente(c, monkeypatch):
    entra_come(c, monkeypatch, "user_01")
    c.post("/api/bacheca", json={"rev": 0, "salvataggio": con_stick("Mio")})
    c.cookies.clear()
    c.cookies.set(sessione.NOME, "user_01.99999999999.firmafinta")
    assert c.get("/api/bacheca").json()["salvataggio"]["miei"] == []


def test_la_ricerca_non_pesca_dalla_bacheca_di_un_altro(c, monkeypatch, tmp_path):
    conf.scrivi({"WORKOS_CLIENT_ID": "x", "WORKOS_API_KEY": "y",
                 "PINECONE_GATEWAY": "http://x"})
    s = con_stick("Bolletta")
    ricerca.indicizza(s, embed=lambda t, domanda=False, cliente=None: [[1, 0]],
                      utente="user_01")
    entra_come(c, monkeypatch, "user_02")
    assert c.get("/api/cerca?q=bolletta da pagare").json()["trovati"] == []


# ---------- una configurazione a meta' deve chiudere ----------

def test_senza_token_configurato_non_si_scrive(c, monkeypatch):
    """Prima un TOKEN vuoto apriva a tutti, e niente lo diceva."""
    monkeypatch.delenv("TOKEN", raising=False)
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    assert c.post("/api/bacheca", json={"rev": 0, "salvataggio": con_stick("X")}
                  ).status_code == 401


def test_e_nemmeno_svegliare_l_agente(c, monkeypatch):
    monkeypatch.delenv("TOKEN", raising=False)
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    assert c.post("/api/giro").status_code == 401


def test_per_provare_in_locale_lo_si_dice(c, monkeypatch):
    monkeypatch.delenv("TOKEN", raising=False)
    monkeypatch.setenv("SENZA_TOKEN", "1")
    assert c.post("/api/bacheca", json={"rev": 0, "salvataggio": con_stick("X")}
                  ).status_code == 200


def test_chi_e_entrato_scrive_lo_stesso(c, monkeypatch):
    """L'accesso non dipende dal token: sono due strade diverse."""
    monkeypatch.delenv("TOKEN", raising=False)
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    entra_come(c, monkeypatch, "user_07")
    assert c.post("/api/bacheca", json={"rev": 0, "salvataggio": con_stick("Mio")}
                  ).status_code == 200


# ---------- la porta davanti ----------

def test_chi_non_e_nessuno_trova_la_porta(c, monkeypatch):
    """Prima si trovava la bacheca di qualcun altro, piena delle sue cose."""
    acceso(monkeypatch)
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "unsegreto")
    r = c.get("/")
    assert r.status_code == 200
    assert e_la_porta(r.text) and "postit-miei" not in r.text


def test_e_nemmeno_dall_api_si_vede(c, monkeypatch):
    acceso(monkeypatch)
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "unsegreto")
    c.post("/api/bacheca", json={"rev": 0, "salvataggio": con_stick("Mia")},
           headers={"authorization": "Bearer unsegreto"})
    c.cookies.clear()
    assert c.get("/api/bacheca").json()["salvataggio"]["miei"] == []


def test_col_token_di_casa_si_entra_come_sempre(c, monkeypatch):
    """L'automation e il link di prima non devono accorgersi di niente."""
    acceso(monkeypatch)
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "unsegreto")
    c.cookies.set("stick-note-token", "unsegreto")
    assert not e_la_porta(c.get("/").text)


def test_senza_accesso_collegato_niente_cambia(c, monkeypatch):
    """Senza WorkOS la bacheca resta aperta: e' lo Sprite di uno solo."""
    monkeypatch.setenv("SENZA_TOKEN", "1")
    assert not e_la_porta(c.get("/").text)


# ---------- quanto ti resta ----------

def test_quanto_dice_le_prove_di_tutti_i_tipi(c):
    """I tipi ci sono ancora; quanto valgono dipende da QUOTA_LIBERA.

    Accesa (il default) non c'e' limite per persona e la risposta lo dice
    con -1, che e' quello che l'app legge per tacere invece di scrivere
    "prove rimaste: -1".
    """
    d = c.get("/api/quanto").json()
    assert set(d["prove"]) == {"onboarding", "ingest", "nota", "dettatura"}
    assert d["prove"]["ingest"]["in_tutto"] == -1, "senza limite"
    assert d["prove"]["ingest"]["restano"] == -1
    assert d["spesa"]["tetto"] > 0, "il tetto invece c'e' sempre"


def test_le_prove_sono_di_chi_e_entrato_non_della_rete(c, monkeypatch):
    """Prima il cliente era "browser + IP": due persone sulla stessa rete si
    rubavano le prove, e bastava svuotare il browser per rifarsele."""
    entra_come(c, monkeypatch, "user_aa")
    c.post("/api/nota", json={"testo": "x"})            # consuma, o almeno ci prova
    mie = c.get("/api/quanto").json()["prove"]["nota"]["restano"]
    c.post("/api/esci")
    entra_come(c, monkeypatch, "user_bb")
    sue = c.get("/api/quanto").json()["prove"]["nota"]["restano"]
    assert sue >= mie, "le prove di uno non si contano a un altro"


def test_un_iscritto_puo_svegliare_l_agente_senza_token(c, monkeypatch):
    """E' il senso dell'iscrizione: non solo la tua bacheca, anche il tuo agente."""
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "unsegreto")
    assert c.post("/api/giro").status_code == 401
    entra_come(c, monkeypatch, "user_cc")
    assert c.post("/api/giro").status_code != 401


def test_il_link_di_casa_col_token_nell_indirizzo_apre_la_bacheca(c, monkeypatch):
    """Il JS che raccoglieva il token sta nella pagina che ora non si vede piu'."""
    acceso(monkeypatch)
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "unsegreto")
    r = c.get("/?token=unsegreto", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/"
    assert "stick-note-token" in r.headers.get("set-cookie", "")
    assert not e_la_porta(c.get("/").text)          # il cookie basta, da qui in poi


def test_un_token_sbagliato_nell_indirizzo_non_apre_niente(c, monkeypatch):
    acceso(monkeypatch)
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "unsegreto")
    assert e_la_porta(c.get("/?token=provaci", follow_redirects=False).text)


def test_il_token_non_resta_nella_barra(c, monkeypatch):
    """Un indirizzo con dentro un segreto si copia, si manda, resta nei log."""
    acceso(monkeypatch)
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "unsegreto")
    assert "token" not in c.get("/?token=unsegreto",
                                follow_redirects=False).headers["location"]


# --- a casa propria non si chiede di entrare ---

def test_io_dice_quando_sei_a_casa_tua(c, monkeypatch):
    """Col token sei il padrone: un "Sign in" davanti alla tua bacheca piena
    e' una domanda senza senso, e la voce nel menu non deve comparire."""
    monkeypatch.setenv("TOKEN", "segreto")
    assert c.get("/api/io").json()["casa"] is False
    c.cookies.set("stick-note-token", "segreto")
    d = c.get("/api/io").json()
    assert d["casa"] is True and d["dentro"] is False


def test_la_pagina_di_accesso_non_spiega_la_schermata():
    """Una porta non ha bisogno di didascalie. Di un cartello si'.

    Questo test prima vietava per nome la riga che dice cosa fa l'app:
    "chi arriva qui vuole entrare, non leggere". Vale per chi un account
    ce l'ha. Non vale per chi arriva dal link in fondo a un post o da una
    pagina di gara, che davanti a un "Sign in" e basta se ne va - e in
    questa settimana sono quasi tutti cosi'.

    Quindi una riga sul prodotto ci sta. Quello che resta fuori sono le
    didascalie sulla schermata: le istruzioni su cosa premere e dove
    scrivere, che e' la roba che la regola voleva via. E la porta resta
    una porta: se un giorno diventa una pagina di marketing lunga il
    doppio, questo test lo dice.
    """
    from server import benvenuto
    p = benvenuto.pagina()
    assert p.count('href="/api/entra') == 2, "entrare, e farsi un account"
    for didascalia in ("Click ", "below", "Enter your", "Use the button"):
        assert didascalia not in p, "didascalia sulla schermata: " + didascalia
    assert "prefers-color-scheme" in p, "deve stare in chiaro e in scuro"
    # una riga sola, quella che dice cos'e'. (<p> veri: nell'SVG ci sono
    # dei <path> e contarli come paragrafi non vuol dire niente)
    import re as _re
    assert len(_re.findall(r"<p[ >]", p)) == 1, "la porta non si mette a raccontare"
    assert len(p) < 4200, "sta diventando una pagina di marketing"


def test_la_porta_fa_vedere_una_bacheca_senza_iscriversi():
    """Chi si iscrive trova una bacheca vuota - giusta, ma che non mostra
    niente. Chi passa di qui e non entrera' mai deve poter guardare lo
    stesso: la demo pubblica e' la stessa app con un esempio dentro."""
    from server import benvenuto
    p = benvenuto.pagina()
    assert benvenuto.GUARDA in p, "manca la via per guardare senza account"
    assert benvenuto.CODICE in p, "manca il codice"
    assert "Hack-mas" in p, "la gara va dichiarata dove la gente arriva"


def test_i_nomi_citati_portano_dove_dicono():
    """WorkOS, Fly.io e Hack-mas sono nomi di altri: chi li legge su una
    pagina che non conosce vuole poterli controllare, e un nome scritto
    e basta lo costringe a fidarsi o a cercarselo."""
    from server import benvenuto
    p = benvenuto.pagina()
    for nome, dove in (("WorkOS", "https://workos.com"),
                       ("Fly.io Sprites", "https://fly.io/sprites"),
                       ("Hack-mas", "https://fly.io/hackmas")):
        assert 'href="{}"'.format(dove) in p, nome + " e' scritto ma non linkato"


def test_il_file_di_sincronia_non_pianta_piu_un_pulsante():
    """Stava fisso nell'angolo, sopra la prima colonna di stick."""
    js = (RADICE / "web" / "sincronizza.js").read_text(encoding="utf-8")
    assert "sn-accesso" not in js
    assert "window.snAccesso" in js, "la voce la mette l'app, nel suo menu"
    assert '"/api/esci"' in js, "da qualche parte si deve poter uscire"


# --- chiudere il profilo ---

def una_bacheca():
    return {**bacheca.vuota(),
            "gruppi": [{"id": "gprova", "name": "Prova"}],
            "miei": [{"id": "m1", "grp": "gprova", "cat": "mio", "k": "Uno", "t": "", "secs": []}],
            "viste": [{"id": "vprova", "name": "", "sel": "gprova",
                       "lay": {"manual": False, "order": [], "size": {}, "open": []}}]}


def test_senza_account_il_profilo_non_si_cancella(c, pulito):
    """La bacheca di casa e' lo Sprite: non sparisce da un pulsante nel menu."""
    r = c.post("/api/cancella-profilo")
    assert r.status_code == 403


def test_cancellare_il_profilo_porta_via_tutto(c, pulito):
    utente = "user_se_ne_va"
    bacheca.scrivi(una_bacheca(), utente=utente)
    sua = bacheca.cartella_di(utente)
    (sua / "roba.bin").write_bytes(b"un'immagine")
    assert sua.exists() and bacheca.file_bacheca(utente).exists()

    c.cookies.set(sessione.NOME, sessione.fai(utente))
    r = c.post("/api/cancella-profilo")
    assert r.status_code == 200 and r.json()["cancellato"] is True
    assert r.json()["file"] >= 2, "la bacheca e quello che c'era intorno"
    assert not sua.exists(), "la cartella non resta li' vuota"
    assert 'stick-note-chi=""' in r.headers.get("set-cookie", ""), "e la sessione si chiude"


def test_cancellarsi_non_tocca_la_bacheca_degli_altri(c, pulito):
    bacheca.scrivi(una_bacheca())                       # quella di casa
    bacheca.scrivi(una_bacheca(), utente="user_resta")
    bacheca.scrivi(una_bacheca(), utente="user_va_via")

    c.cookies.set(sessione.NOME, sessione.fai("user_va_via"))
    assert c.post("/api/cancella-profilo").status_code == 200
    assert not bacheca.cartella_di("user_va_via").exists()
    assert bacheca.file_bacheca("user_resta").exists(), "l'altro utente non c'entra"
    assert bacheca.file_bacheca().exists(), "e la bacheca di casa nemmeno"


def test_un_nome_storto_non_cancella_cartelle_a_caso(pulito):
    for brutto in ("../..", "a/b", "", None):
        with pytest.raises(ValueError):
            bacheca.cancella_tutto(brutto)


def test_col_token_nel_cookie_l_agente_lavora(c, pulito, monkeypatch):
    """Chi apre la bacheca con ?token= deve poterla anche riempire.

    L'app chiama /api/ingest da se' e il token non ce l'ha: ce l'ha la
    pagina, nel cookie. Guardare solo l'intestazione voleva dire bacheca
    sola lettura per chi entra dal link.
    """
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "unsegreto")
    assert c.post("/api/ingest").status_code == 401, "senza niente non si passa"
    c.cookies.set("stick-note-token", "unsegreto")
    assert c.post("/api/ingest").status_code != 401, "col cookie si passa la porta"
    c.cookies.clear()
    r = c.post("/api/ingest", headers={"authorization": "Bearer unsegreto"})
    assert r.status_code != 401, "e con l'intestazione come prima"


def test_un_cookie_col_token_sbagliato_non_apre(c, pulito, monkeypatch):
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "unsegreto")
    c.cookies.set("stick-note-token", "quasi-unsegreto")
    assert c.post("/api/ingest").status_code == 401


def test_due_persone_sullo_stesso_computer_non_si_mescolano():
    """Il guaio: la pagina riempie il browser solo se il server ha qualcosa
    (rev > 0). Con una bacheca nuova non riempiva niente, e l'app trovava
    in localStorage quella di prima - di un altro account, o di casa."""
    from server.avvio import marchio_browser
    assert marchio_browser("user_aa", "") != marchio_browser("user_bb", "")
    assert marchio_browser("user_aa", "") != marchio_browser(None, "")


def test_la_bacheca_di_casa_resta_dove_sta():
    """Chi ha la sua bacheca nel browser da prima non deve vedersela sparire."""
    from server.avvio import marchio_browser
    assert marchio_browser(None, "") == ""
    assert marchio_browser("", "") == ""


def test_due_bacheche_della_stessa_persona_restano_separate():
    from server.avvio import marchio_browser
    assert marchio_browser("user_aa", "") != marchio_browser("user_aa", "altra")


def test_la_stessa_bacheca_ha_sempre_lo_stesso_nome():
    """Se cambiasse a ogni visita, ogni volta si ripartirebbe da vuoto."""
    from server.avvio import marchio_browser
    assert marchio_browser("user_aa", "x") == marchio_browser("user_aa", "x")


def test_il_nome_non_dice_chi_sei():
    """Finisce nell'HTML: che non ci sia scritto l'identificativo vero."""
    from server.avvio import marchio_browser
    assert "user_aa" not in marchio_browser("user_aa", "")


def test_il_nome_e_fatto_di_caratteri_buoni_per_una_chiave():
    """Diventa un prefisso di localStorage e un nome di database."""
    import re
    from server.avvio import marchio_browser
    for u, sp in (("user_aa", ""), ("user_bb", "seconda")):
        assert re.match(r"^[A-Za-z0-9-]+$", marchio_browser(u, sp))


def test_la_pagina_dice_al_browser_sotto_che_nome_salvare(c, monkeypatch, tmp_path):
    """Il giro vero: due persone chiedono la pagina, e l'HTML che ricevono
    non dice lo stesso nome. Senza questo si passavano la bacheca."""
    import re
    pagine = {}
    for chi in ("user_aa", "user_bb"):
        entra_come(c, monkeypatch, chi)
        h = c.get("/").text
        pagine[chi] = (re.search(r'<html[^>]*data-spazio="([^"]*)"', h) or [None, ""])[1]
    assert pagine["user_aa"] and pagine["user_bb"]
    assert pagine["user_aa"] != pagine["user_bb"]


def test_chi_passa_di_qua_non_vede_la_cartella_di_chi_ospita(c, pulito, monkeypatch):
    """Non costa niente, quindi non era dietro la guardia. Ma dice come si
    chiamano i file nella cartella di un altro, e a chi non puo' caricare
    niente quell'elenco non serve."""
    monkeypatch.delenv("SENZA_TOKEN", raising=False)   # la suite gira a porta aperta
    assert c.get("/api/deposito").status_code == 401


def test_chi_passa_di_qua_non_vede_quanto_si_e_speso(c, pulito, monkeypatch):
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    assert c.get("/api/consumi").status_code == 401


def test_chi_e_entrato_li_vede_eccome(c, monkeypatch, pulito):
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    entra_come(c, monkeypatch, "user_aa")
    assert c.get("/api/consumi").status_code == 200


def test_e_anche_chi_ha_il_token(c, monkeypatch, pulito):
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "abc")
    assert c.get("/api/consumi", headers={"authorization": "Bearer abc"}).status_code == 200


def test_guardare_la_bacheca_resta_libero(c, pulito, monkeypatch):
    """Quello che la guardia non deve chiudere: la pagina e i suoi dati."""
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    assert c.get("/api/bacheca").status_code == 200
    assert c.get("/api/io").status_code == 200


def test_uscire_vuol_dire_uscire_anche_dal_token(c, monkeypatch, pulito):
    """Via solo la sessione, il token riprendeva il sopravvento e si
    atterrava dentro la bacheca condivisa. "Esci" deve chiudere la porta,
    non aprirne un'altra."""
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "abc")
    entra_come(c, monkeypatch, "user_aa")
    c.cookies.set("stick-note-token", "abc")
    r = c.post("/api/esci")
    assert r.status_code == 200
    spenti = [v for v in r.headers.get_list("set-cookie")
              if "Max-Age=0" in v or "expires=Thu, 01 Jan 1970" in v.lower()]
    # Quali, non quanti: uscendo si spegne anche il cookie che dice a
    # WorkOS quale sessione chiudere, e contarli bloccava il prossimo
    # cookie che avra' senso buttare via qui.
    for ci_vuole in ("stick-note-token", "stick-note-chi"):
        assert any(ci_vuole in v for v in spenti), ci_vuole + " resta acceso"


def test_dopo_l_uscita_si_e_fuori_davvero(c, monkeypatch, pulito):
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "abc")
    entra_come(c, monkeypatch, "user_aa")
    c.cookies.set("stick-note-token", "abc")
    c.post("/api/esci")
    c.cookies.clear()                      # il browser obbedisce al set-cookie
    d = c.get("/api/io").json()
    assert not d["dentro"] and not d["casa"], d


def test_la_porta_dice_anche_come_farsi_un_account():
    """AuthKit tiene accesso e registrazione nella stessa pagina, ma chi non
    ha un account deve vedere che puo' farselo: una porta che dice solo
    "entra" e' il nome di una chiave che non hai."""
    from server import benvenuto
    h = benvenuto.pagina()
    assert "/api/entra?nuovo=1" in h
    assert "Create an account" in h


def test_entra_con_nuovo_porta_sulla_registrazione(monkeypatch):
    from server import workos
    monkeypatch.setenv("WORKOS_API_KEY", "sk_prova")
    monkeypatch.setenv("WORKOS_CLIENT_ID", "client_prova")
    monkeypatch.setenv("BACHECA_URL", "https://esempio.it")
    assert "screen_hint=sign-up" in workos.dove_entrare("s", nuovo=True)


def test_entra_normale_non_la_chiede(monkeypatch):
    from server import workos
    monkeypatch.setenv("WORKOS_API_KEY", "sk_prova")
    monkeypatch.setenv("WORKOS_CLIENT_ID", "client_prova")
    monkeypatch.setenv("BACHECA_URL", "https://esempio.it")
    assert "screen_hint" not in workos.dove_entrare("s")


def test_la_rotta_passa_la_richiesta_a_workos(c, monkeypatch, pulito):
    monkeypatch.setenv("WORKOS_API_KEY", "sk_prova")
    monkeypatch.setenv("WORKOS_CLIENT_ID", "client_prova")
    monkeypatch.setenv("BACHECA_URL", "https://esempio.it")
    r = c.get("/api/entra?nuovo=1", follow_redirects=False)
    assert "screen_hint=sign-up" in r.headers["location"]
    r = c.get("/api/entra", follow_redirects=False)
    assert "screen_hint" not in r.headers["location"]


# ---- uscire da WorkOS, non solo da qui ----
# Il bug: i nostri cookie se ne andavano, la sessione di AuthKit no. Al
# clic dopo rientrava la stessa persona senza che nessuno chiedesse
# niente, e provare con un altro account era impossibile.

def test_il_sid_si_legge_dall_access_token():
    import base64 as b64, json as js
    from server import workos
    dentro = b64.urlsafe_b64encode(js.dumps({"sid": "session_01X"}).encode()).decode()
    assert workos._sid("testa." + dentro.rstrip("=") + ".firma") == "session_01X"


def test_un_token_storto_non_fa_saltare_l_accesso():
    """Si perde l'uscita pulita, non l'ingresso."""
    from server import workos
    for brutto in ("", None, "rotto", "a.b", "a.$$$.c"):
        assert workos._sid(brutto) == ""


def test_l_indirizzo_di_uscita_dice_quale_sessione():
    from server import workos
    u = workos.dove_uscire("session_01X", "https://esempio.it")
    assert "session_id=session_01X" in u and "return_to=https%3A%2F%2Fesempio.it" in u
    assert "/user_management/sessions/logout" in u


def test_senza_dove_tornare_non_si_inventa_niente():
    from server import workos
    assert "return_to" not in workos.dove_uscire("session_01X")


def test_uscendo_il_server_dice_dove_andare(c, monkeypatch, pulito):
    monkeypatch.setenv("WORKOS_API_KEY", "sk_prova")
    monkeypatch.setenv("WORKOS_CLIENT_ID", "client_prova")
    monkeypatch.setenv("BACHECA_URL", "https://esempio.it/")
    entra_come(c, monkeypatch, "user_aa")
    c.cookies.set("stick-note-ws", "session_01X")
    d = c.post("/api/esci").json()
    assert "session_id=session_01X" in d["poi"]


def test_senza_la_sessione_di_workos_si_esce_lo_stesso(c, monkeypatch, pulito):
    """Il cookie puo' mancare: scaduto, o un accesso vecchio. Non e' un
    motivo per lasciare qualcuno dentro."""
    entra_come(c, monkeypatch, "user_aa")
    d = c.post("/api/esci").json()
    assert d["uscito"] is True and not d.get("poi")


def test_uscendo_si_butta_via_anche_quel_cookie(c, monkeypatch, pulito):
    entra_come(c, monkeypatch, "user_aa")
    c.cookies.set("stick-note-ws", "session_01X")
    spenti = [v for v in c.post("/api/esci").headers.get_list("set-cookie")
              if "Max-Age=0" in v or "1970" in v.lower()]
    assert any("stick-note-ws" in v for v in spenti), spenti


def test_il_menu_segue_dove_dice_il_server():
    from pathlib import Path
    js = (Path(__file__).resolve().parent.parent / "web" / "sincronizza.js").read_text(
        encoding="utf-8")
    assert "d.poi" in js, "il javascript ignora dove mandarlo"


# ---- un segno solo, non due ----
# La porta e' nostra, la schermata dopo la disegna WorkOS: due pagine di
# fila, e chi entra le vede una dopo l'altra. Con due simboli diversi
# sembrano due prodotti.

def test_la_porta_mostra_il_foglietto_non_un_quadrato():
    from server import benvenuto
    p = benvenuto.pagina()
    assert 'class="segno"' in p and "<svg" in p
    assert "M40 36 h176 v134 l-46 46 h-130 z" in p, "non e' il disegno del foglietto"


def test_il_foglietto_cambia_colore_con_il_tema():
    """Il giallo acceso su fondo nero abbaglia: in scuro ne serve uno spento."""
    from server import benvenuto
    p = benvenuto.pagina()
    assert "#FFE86B" in p and "#C9B23F" in p
    i = p.index("prefers-color-scheme")
    assert "#C9B23F" in p[i:], "il giallo spento non sta nel blocco del tema scuro"


def test_il_disegno_della_porta_e_quello_del_file():
    """Se qualcuno ritocca web/icona.svg e non la porta, i due segni divergono."""
    from server import benvenuto
    svg = (RADICE / "web" / "icona.svg").read_text(encoding="utf-8")
    p = benvenuto.pagina()
    for pezzo in ("M40 36 h176 v134 l-46 46 h-130 z", "M216 170 h-46 v46 z"):
        assert pezzo in svg and pezzo in p, pezzo + " non sta in tutti e due"


def test_uscendo_si_torna_alla_porta(monkeypatch):
    """Alla porta, non dritti sul modulo di WorkOS.

    Per un po' si e' tornati li', quando la porta era muta e passarci
    in mezzo era un clic in piu' verso lo stesso posto. Adesso dice
    cosa fa l'app, ha i due pulsanti e la bacheca gia' piena da
    guardare: chi esce ci atterra e sceglie lui.
    """
    from server import avvio
    monkeypatch.setenv("BACHECA_URL", "https://esempio.it")
    monkeypatch.setenv("WORKOS_API_KEY", "sk_test_finta")
    monkeypatch.setenv("WORKOS_CLIENT_ID", "client_finto")
    visto = {}

    def finta(sessione_id, torna_a=""):
        visto["torna_a"] = torna_a
        return "https://api.workos.com/user_management/sessions/logout"

    monkeypatch.setattr(workos, "dove_uscire", finta)
    c = TestClient(app)
    c.cookies.set(avvio.SESSIONE_WS, "session_01X")
    c.post("/api/esci")
    assert visto.get("torna_a") == "https://esempio.it"


def test_senza_indirizzo_di_casa_non_si_inventa_un_ritorno(monkeypatch):
    """Con BACHECA_URL vuota, "/api/entra" da solo non e' un indirizzo:
    meglio nessun return_to, che WorkOS usa il suo predefinito."""
    from server import avvio
    monkeypatch.setenv("BACHECA_URL", "")
    monkeypatch.setenv("WORKOS_API_KEY", "sk_test_finta")
    monkeypatch.setenv("WORKOS_CLIENT_ID", "client_finto")
    visto = {}

    def finta(sessione_id, torna_a=""):
        visto["torna_a"] = torna_a
        return "https://api.workos.com/user_management/sessions/logout"

    monkeypatch.setattr(workos, "dove_uscire", finta)
    c = TestClient(app)
    c.cookies.set(avvio.SESSIONE_WS, "session_01X")
    c.post("/api/esci")
    assert visto.get("torna_a") == ""


def test_al_secondo_giro_storto_si_smette_di_rimbalzare(c, monkeypatch):
    """Se anche il giro nuovo torna senza stato il problema non e' la
    scheda vecchia: meglio dirlo che palleggiare la persona a WorkOS."""
    from server import avvio
    acceso(monkeypatch)
    r = c.get("/api/entra/torna?code=x&state=y", follow_redirects=False)
    assert r.status_code == 302
    c.cookies.set(avvio.RITENTO, "1")
    r = c.get("/api/entra/torna?code=x&state=y", follow_redirects=False)
    assert r.status_code == 400
    assert "Stick Note" in r.text, "non e' una pagina leggibile"


def test_entrando_davvero_il_marcatore_se_ne_va(c, monkeypatch):
    """Se restasse, il prossimo intoppo non avrebbe il suo secondo giro."""
    from server import avvio
    c.cookies.set(avvio.RITENTO, "1", domain="testserver.local")
    entra_come(c, monkeypatch, "user_marcatore")
    assert not c.cookies.get(avvio.RITENTO)


def test_il_foglietto_del_pannello_e_quello_di_casa():
    """Il pannello di AuthKit vive nella loro console, non nel codice:
    la copia qui serve a poterlo rimettere, e se il disegno cambia da
    una parte sola non se ne accorge nessuno finche' non si guarda."""
    pannello = (RADICE / "sprite" / "pannello-authkit.html").read_text(encoding="utf-8")
    icona = (RADICE / "web" / "icona.svg").read_text(encoding="utf-8")
    for pezzo in ("M40 36 h176 v134 l-46 46 h-130 z", "M216 170 h-46 v46 z"):
        assert pezzo in pannello, "il pannello non ha il foglietto"
        assert pezzo in icona, "l'icona e' cambiata, il pannello no"
    for colore in ("#FFE86B", "#E8CE4A", "#C9B23F", "#A89230"):
        assert colore in (RADICE / "sprite" / "pannello-authkit.css").read_text(
            encoding="utf-8"), "manca un colore del foglietto: " + colore


def test_eliminare_l_account_lo_toglie_anche_da_workos(monkeypatch, c):
    """Prima finiva con le bacheche: da noi niente, da loro la persona
    restava registrata e al prossimo accesso si ritrovava dentro."""
    from server import avvio
    visto = {}
    monkeypatch.setattr(workos, "disponibile", lambda: True)
    monkeypatch.setattr(workos, "cancella_utente",
                        lambda uid, cliente=None: visto.setdefault("chi", uid))
    monkeypatch.setattr(avvio.bacheca, "cancella_tutto", lambda u: 3)
    monkeypatch.setattr(avvio, "chi_sei", lambda r: "user_sparito")
    r = c.post("/api/cancella-profilo")
    assert r.status_code == 200 and r.json()["accesso"] is True
    assert visto.get("chi") == "user_sparito", "WorkOS non l'ha saputo"


def test_se_workos_non_risponde_i_dati_sono_via_lo_stesso(monkeypatch, c):
    """Meglio un'identita' senza bacheche, che si cancella a mano, che
    delle bacheche di cui nessuno e' piu' padrone."""
    from server import avvio
    monkeypatch.setattr(workos, "disponibile", lambda: True)

    def rotto(uid, cliente=None):
        raise workos.ErroreAccesso("giu'", "rete")

    monkeypatch.setattr(workos, "cancella_utente", rotto)
    monkeypatch.setattr(avvio.bacheca, "cancella_tutto", lambda u: 3)
    monkeypatch.setattr(avvio, "chi_sei", lambda r: "user_sparito")
    r = c.post("/api/cancella-profilo")
    assert r.status_code == 200
    assert r.json()["cancellato"] is True and r.json()["accesso"] is False


def test_l_esempio_si_guarda_senza_entrare(c):
    """Le vetrine sono aperte a chiunque: sono la prima cosa che vede un giudice.

    Tre mestieri, tre pagine, tre spazi dati: una bacheca sola non dice
    se lo strumento serve anche a chi fa un altro lavoro. /esempio e' la
    prima, cosi' il link di sempre continua a funzionare.
    """
    for dove, slug in [("/esempio", "giurista"), ("/esempio/sviluppo", "sviluppo"),
                       ("/esempio/professionista", "professionista")]:
        r = c.get(dove)
        assert r.status_code == 200, dove
        assert "snEsempio" in r.text, "i dati devono viaggiare dentro la pagina"
        assert 'data-spazio="es-{}:"'.format(slug) in r.text, "ognuna il suo spazio"
        # il data-api lo mette vetrina.js, e lo mette finto: i comandi
        # dell'agente si vedono ma al clic dicono di iscriversi
        assert 'data-api=' not in r.text, "la pagina non nasce con un backend"
        assert "snEsempi" in r.text, "dal menu si passa alle altre"
    assert c.get("/esempio/inventata").status_code == 404


def test_la_porta_manda_all_esempio_nostro():
    """E non piu' alla demo di giurisprudenza, che e' in italiano
    e non fa vedere niente dell'agente."""
    assert 'href="/esempio"' in benvenuto.pagina()


# ---------- la porta dopo l'addio ----------

def test_la_porta_dice_che_l_account_e_sparito(c, monkeypatch):
    """Chi ha appena cancellato tutto deve sapere che e' successo."""
    acceso(monkeypatch)
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "unsegreto")      # senza, si e' di casa e la porta non c'e'
    r = c.get("/?addio=1")
    assert r.status_code == 200
    assert e_la_porta(r.text)
    assert benvenuto.ADDIO in r.text


def test_la_porta_normale_non_dice_niente(c, monkeypatch):
    acceso(monkeypatch)
    monkeypatch.delenv("SENZA_TOKEN", raising=False)
    monkeypatch.setenv("TOKEN", "unsegreto")
    r = c.get("/")
    assert e_la_porta(r.text)
    assert benvenuto.ADDIO not in r.text, \
        "chi passa di qua senza aver cancellato niente non e' un lutto"


# ---------- con che account sei dentro ----------
#
# L'email bastava finche' gli account erano uno. Con due - uno per
# entrare, un altro aperto su Box - una bacheca che non sa dirti chi sei
# ti lascia indovinare.

def test_da_workos_arrivano_anche_nome_e_foto(monkeypatch):
    import httpx
    from server import workos as w

    def posta(url, json=None, **k):
        return httpx.Response(200, json={
            "access_token": "a.b.c",
            "user": {"id": "user_09", "email": "tizio@x",
                     "first_name": "Tizio", "last_name": "Caio",
                     "profile_picture_url": "https://foto.test/t.jpg"}},
            request=httpx.Request("POST", url))

    acceso(monkeypatch)
    finto = type("F", (), {"post": staticmethod(posta), "close": staticmethod(lambda: None)})()
    chi = w.chi_e("codice", cliente=finto)
    assert chi["nome"] == "Tizio Caio"
    assert chi["foto"] == "https://foto.test/t.jpg"


def test_il_menu_sa_dire_con_che_account_sei(c, monkeypatch):
    from server import profilo, workos as w
    acceso(monkeypatch)
    monkeypatch.setattr(w, "chi_e", lambda codice, cliente=None: {
        "id": "user_09", "email": "tizio@x", "nome": "Tizio Caio",
        "foto": "https://foto.test/t.jpg"})
    r = c.get("/api/entra", follow_redirects=False)
    stato = r.headers["set-cookie"].split("=")[1].split(";")[0]
    c.get("/api/entra/torna?code=buono&state=" + stato, follow_redirects=False)
    io = c.get("/api/io").json()["io"]
    assert io["nome"] == "Tizio Caio"
    assert io["email"] == "tizio@x"
    assert io["foto"] == "https://foto.test/t.jpg"
    assert profilo.chi_e("user_09")["nome"] == "Tizio Caio", "e resta scritto"


def test_a_chi_non_e_entrato_non_si_racconta_niente(c, monkeypatch):
    acceso(monkeypatch)
    d = c.get("/api/io").json()
    assert d["dentro"] is False
    assert "io" not in d, "questa rotta risponde a tutti: non e' il posto per i nomi"


def test_io_dice_chi_trascrive(c, monkeypatch):
    """L'app scrive "OpenAI" nell'avviso prima di dettare, e non e' piu' vero.

    La pagina corregge quella riga col nome che arriva da qui: se un
    giorno la voce passa da un'altra parte, cambia qui e basta.
    """
    from server import deepgram
    acceso(monkeypatch)
    monkeypatch.setattr(deepgram, "disponibile", lambda: True)
    assert c.get("/api/io").json()["voce"] == "Deepgram"
    monkeypatch.setattr(deepgram, "disponibile", lambda: False)
    assert c.get("/api/io").json()["voce"] == "", "senza, non si promette niente"


def test_il_pannello_non_usa_i_dialoghi_del_browser():
    """window.prompt, confirm e alert hanno la faccia di Chrome.

    In mezzo a un'app che si e' disegnata i suoi dialoghi si vedono
    come un cerotto, e parlano la lingua del browser invece di quella
    scelta nel menu. Il pannello delle bacheche chiede le cose per
    conto suo: un campo al posto del nome, il cestino che chiede due
    volte, e una riga che dice cosa non e' riuscito.
    """
    js = (Path(__file__).resolve().parent.parent / "web" / "sincronizza.js").read_text(
        encoding="utf-8")
    for brutto in ("window.prompt(", "window.confirm(", "window.alert("):
        assert brutto not in js, brutto + " e' tornato in sincronizza.js"
    for parola in ("fatto:", "sicuro:"):
        assert js.count(parola) >= 2, "manca " + parola + " in una delle due lingue"


def test_la_pagina_dice_in_che_lingua_nasce_la_bacheca():
    """L'onboarding del server risponde in italiano anche a chi scrive
    in inglese: il prompt lo dice, ma sta in mezzo a pagine italiane.

    Il prompt e' nel sottomodulo e non si tocca. La lingua scelta nel
    menu la sa solo la pagina, quindi e' la pagina a scriverla in
    fondo alla descrizione, in tutte e due le lingue.
    """
    js = (Path(__file__).resolve().parent.parent / "web" / "sincronizza.js").read_text(
        encoding="utf-8")
    assert "/api/onboarding" in js
    assert "Write the board in English." in js
    assert "Scrivi la bacheca in italiano." in js
    # L'appunto ha lo stesso guaio e la stessa cura, con le parole
    # buttate li' in fondo perche' quel testo finisce dentro lo stick.
    assert "/api/nota" in js
    assert "(write the sticker in English)" in js
    assert "(scrivi lo stick in italiano)" in js
