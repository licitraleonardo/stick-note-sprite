"""Il server che gira sullo Sprite.

Prende l'app del backend dal sottomodulo (crea_app, intatta: onboarding,
ingest, nota, dettatura) e le attacca accanto le rotte nuove, quelle che
servono perche' la bacheca viva sul server invece che solo nel browser.

Niente di quello che c'e' in bacheca/ viene modificato: crea_app accetta da
fuori le funzioni che parlano col mondo, e FastAPI accetta rotte aggiunte dopo.
"""

import hashlib
import os
import secrets
import json
import sys
import threading
import time
import traceback
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE / "bacheca" / "server"))   # prima dell'import qui sotto

from . import conf                                                   # noqa: E402

# Il sottomodulo legge la sua configurazione dall'ambiente e basta: non sa
# che qui c'e' un impostazioni.json. Glielo si passa adesso, prima che
# app.config venga importato e congeli i suoi valori.
conf.in_ambiente()

from app.main import crea_app                                       # noqa: E402
from fastapi import Body, Header, HTTPException, Request             # noqa: E402
from fastapi.responses import (HTMLResponse, JSONResponse,            # noqa: E402
                               RedirectResponse, Response)
from fastapi.staticfiles import StaticFiles                          # noqa: E402

from . import (agente, allarme, avvisi, bacheca, bacheche, box, consumi,  # noqa: E402
               conta, copia, deepgram, box_mio, detta, benvenuto, pinecone,
               profilo, promemoria, resend, ricerca, sessione, vista, workos)

# trascrivi= e' un parametro che crea_app ha sempre avuto, nato per i test:
# qui ci passiamo Deepgram e il sottomodulo non se ne accorge nemmeno.
def _dal_deposito(ids, request=None):
    """I file scelti, dal Box di chi chiede o da quello della demo."""
    via, suo = _la_sua_via(chi_sei(request)) if request is not None else (None, False)
    if suo and via is None:
        raise RuntimeError("il collegamento con Box e' scaduto: ricollegalo dal menu")
    if via is None and request is not None and box_mio.acceso() and not _e_casa(request):
        # l'elenco non glieli mostra, ma gli id si potrebbero indovinare
        raise RuntimeError("collega il tuo Box dal menu per leggere la tua cartella")
    if via is None and not box.gateway():
        raise RuntimeError("nessun Box collegato")
    return box.prendi(ids, via=via)


app = crea_app(
    trascrivi=deepgram.trascrivi if deepgram.disponibile() else None,
    # il microfono della pagina: il browser parla come sempre, dietro c'e' Deepgram
    detta_apri=detta.connetti if deepgram.disponibile() else None,
    # i file che uno sceglie dalla cartella invece di ripescarli dal disco
    da_deposito=_dal_deposito,
    archivio_quota=consumi.SuDisco(),
)
promemoria.applica()        # anche una cosa da fare merita il suo stick


@app.middleware("http")
async def _conta(request, call_next):
    """Una riga per richiesta: quale, com'e' andata, quanto ci ha messo.

    Serve a sapere se la demo la usa qualcuno e cosa prova. Niente
    contenuti, niente email, niente indirizzi: cosa entra e cosa no sta
    scritto in conta.py, che e' nel repo come tutto il resto. I numeri
    invece restano sullo Sprite e li legge /api/metriche, che risponde
    solo a chi ha il token di casa.

    Se contare fallisce non succede niente: la richiesta e' servita
    comunque. E' un conteggio, non un pezzo del servizio.
    """
    if conta.statico(request.url.path):
        return await call_next(request)
    partito = time.time()
    risposta = await call_next(request)
    try:
        conta.segna(conta.rotta(request.url.path), verso=request.method,
                    stato=risposta.status_code,
                    ms=int((time.time() - partito) * 1000),
                    chi=chi_sei(request) or "")
    except Exception:
        pass
    return risposta


@app.middleware("http")
async def _traslocato(request, call_next):
    """Se questo Sprite ha traslocato, manda tutto al suo posto nuovo.

    Uno Sprite non si rinomina: si fa un fork con il nome giusto e si
    sposta il dominio. Solo che l'inoltro di prima era un 301, e un 301
    i browser se lo tengono: chi era gia' passato di qua continua ad
    arrivare al vecchio indirizzo senza nemmeno chiedere al registrar.
    Spegnere il vecchio gli darebbe un errore; lasciarlo acceso gli da'
    una seconda copia viva dell'app, con i dati che da quel momento
    divergono - che e' peggio, perche' nessuno se ne accorge.

    Quindi il vecchio resta in piedi e non fa altro che indicare il
    nuovo. 307 e non 301: di 301 ne abbiamo gia' uno di troppo.
    """
    dove = conf.valore("TRASLOCATO_A")
    if dove:
        meta = dove.rstrip("/") + request.url.path
        if request.url.query:
            meta += "?" + request.url.query
        return RedirectResponse(meta, status_code=307)
    return await call_next(request)

# Il conto sta su disco (archivio_quota, qui sopra): lo Sprite si addormenta,
# e un tetto che riparte a ogni risveglio non e' un tetto. Quanto si e' gia'
# speso oggi lo si rilegge da li', per dirlo nel log all'avvio.
_gia_speso = app.state.quota.spesa_oggi()
SITO = RADICE / "sito"
# le rotte che costano soldi: con un indirizzo pubblico, senza token qui
# chiunque passi di qua puo' far spendere la chiave di qualcun altro
A_PAGAMENTO = ("/api/onboarding", "/api/ingest", "/api/nota", "/api/giro",
               "/api/dettatura", "/api/avvisi", "/api/indicizza", "/api/copia",
               "/api/vista")
# Queste non costano niente, quindi non stanno li' sopra, ma raccontano
# cose di chi ospita: come si chiamano i file nella sua cartella, quanto
# ha speso oggi. Chi non e' entrato non ha motivo di saperlo - e a chi
# non puo' caricare niente, l'elenco dei file non serve comunque.
RISERVATE = ("/api/deposito", "/api/consumi")
PAGINA = SITO / "index.html"
# Le bacheche d'esempio, nell'ordine del menu: la prima risponde anche a
# /esempio, cosi' il link di sempre continua a funzionare.
ESEMPI = ["giurista", "sviluppo", "professionista"]


def vetrina_file(slug):
    return SITO / ("esempio-" + slug + ".html")
SEGNAPOSTO = '<script type="application/json" id="bacheca-server">{"rev":0}</script>'


def _controlla(token):
    if not bacheca.token_giusto(token):
        raise HTTPException(401, "token mancante o sbagliato")


CLIENTE = b"x-stick-note-cliente"


def _dillo_alla_quota(request, utente):
    """Scrive nell'intestazione chi e', per il conto delle prove.

    La quota del sottomodulo conta gia' per cliente, e il cliente era
    "id del browser + indirizzo IP": due persone sotto la stessa rete si
    rubavano le prove a vicenda, e bastava svuotare il browser per
    rifarsele. Con l'accesso c'e' un nome vero, e si usa quello.
    """
    intestazioni = [(k, v) for k, v in request.scope["headers"] if k != CLIENTE]
    intestazioni.append((CLIENTE, ("u:" + utente).encode("ascii", "ignore")))
    request.scope["headers"] = intestazioni


@app.middleware("http")
async def chiedi_il_token(request: Request, chiama):
    """Guardia davanti a quello che spende, e a quello che racconta.

    Le rotte dell'agente stanno nel sottomodulo e non si toccano: il controllo
    si mette qui davanti, dove passa tutto. Guardare la bacheca resta libero.

    Chi e' entrato passa senza token: e' il senso dell'iscrizione, che
    ognuno abbia il suo agente e non solo la sua bacheca. Quello che
    spende lo tiene a bada la quota, non la porta.
    """
    if request.url.path in A_PAGAMENTO or request.url.path in RISERVATE:
        utente = chi_sei(request)
        if utente:
            _dillo_alla_quota(request, utente)
        elif not _ha_il_token(request):
            return JSONResponse({"detail": "token mancante o sbagliato"}, status_code=401)
    return await chiama(request)


def _ha_il_token(request):
    """Il token, nell'intestazione o nel cookie. Vanno bene tutti e due.

    L'intestazione la mette chi chiama da fuori (curl, l'automation). Il
    cookie ce l'ha la pagina, che lo scrive quando arriva da ?token=.
    Guardare solo l'intestazione voleva dire che chi apriva la bacheca
    col token la vedeva ma non poteva far lavorare l'agente: l'app chiama
    /api/ingest da se', e il token non ce l'ha. /api/bacheca li accettava
    gia' tutti e due; qui era rimasto indietro.

    Il cookie e' SameSite=Strict, quindi parte solo dai clic dentro la
    bacheca: un'altra pagina non puo' farlo spendere per conto nostro.
    """
    return (bacheca.token_giusto(request.headers.get("authorization", ""))
            or bacheca.token_giusto(request.cookies.get(COOKIE, "")))


def chi_sei(request):
    """L'utente del cookie, o None: e' il padrone di casa o un passante."""
    return sessione.chi(request.cookies.get(sessione.NOME, ""))


def _e_casa(request):
    """Chi apre con il token di casa: la cartella del connettore e' la sua.

    Vale l'intestazione come il cookie - e' lo stesso controllo delle
    altre porte di casa: chi arriva da curl e chi arriva dalla pagina
    sono la stessa persona, e una sola delle due vie vorrebbe dire
    chiudere fuori se stessi da meta' degli ingressi.
    """
    return bool(request) and _ha_il_token(request)


STATO = "stick-note-stato"
RITENTO = "stick-note-ritento"        # per non ricominciare il giro all'infinito
STATO_BOX = "stick-note-box"          # lo stesso giro, ma per il consenso di Box
SESSIONE_WS = "stick-note-ws"         # quale sessione chiudere, uscendo, da WorkOS


def _sicuro(request):
    """Il cookie viaggia solo su https, tranne quando si prova in locale."""
    return request.url.scheme == "https"


@app.get("/api/entra")
def entra(request: Request, nuovo: int = 0):
    """Porta la persona da WorkOS, con uno stato che ci inventiamo noi.

    ?nuovo=1 la porta sulla registrazione invece che sull'accesso.
    """
    if not workos.disponibile():
        raise HTTPException(503, "nessun accesso collegato")
    stato = secrets.token_urlsafe(24)
    r = RedirectResponse(workos.dove_entrare(stato, nuovo=bool(nuovo)),
                         status_code=302)
    r.set_cookie(STATO, stato, max_age=600, httponly=True, samesite="lax",
                 secure=_sicuro(request), path="/")
    return r


@app.get("/api/entra/torna")
def torna(request: Request, code: str = "", state: str = ""):
    """Il ritorno da WorkOS: controlla lo stato, scambia il codice, entra.

    Se lo stato non e' quello che avevamo mandato non se ne fa niente:
    sarebbe qualcun altro che prova a farci entrare con il suo accesso.
    """
    # Lo stato non torna in parecchi casi onesti: una scheda di accesso
    # rimasta aperta da ieri, il tasto indietro, un indirizzo di ritorno
    # riaperto dalla cronologia, il cookie scaduto dopo dieci minuti.
    # Il codice che arriva non lo usiamo lo stesso - sarebbe la porta
    # aperta a chi ci fa entrare con il suo account - ma mettere in
    # faccia un errore in JSON e lasciare li' la persona e' il modo
    # peggiore di dirlo: si ricomincia il giro da capo, e chi guarda
    # vede solo la schermata di accesso.
    #
    # Una volta sola, pero': se anche il secondo giro torna senza stato
    # il problema non e' la scheda vecchia, ed e' meglio dirlo che
    # rimbalzare la persona fra noi e WorkOS finche' non si stufa.
    atteso = request.cookies.get(STATO, "")
    if not atteso or not secrets.compare_digest(str(state or ""), atteso):
        if request.cookies.get(RITENTO):
            r = HTMLResponse(benvenuto.pagina(), status_code=400,
                             headers={"cache-control": "no-store"})
            r.delete_cookie(RITENTO, path="/")
            return r
        r = RedirectResponse("/api/entra", status_code=302)
        r.set_cookie(RITENTO, "1", max_age=120, httponly=True, samesite="lax",
                     secure=_sicuro(request), path="/")
        return r
    try:
        chi = workos.chi_e(code)
    except workos.ErroreAccesso as e:
        raise HTTPException(502, "l'accesso non e' riuscito: {}".format(e))
    # L'email serve per i promemoria: senza, gli stick con una data non
    # avvisano nessuno. Si riscrive a ogni accesso, cosi' chi la cambia su
    # WorkOS la cambia anche qui senza passare da noi.
    try:
        profilo.scrivi(chi["id"], email=chi.get("email") or "",
                       quando=avvisi.adesso().isoformat(),
                       nome=chi.get("nome") or "", foto=chi.get("foto") or "")
    except Exception:
        pass                      # il profilo e' comodo, l'accesso e' necessario
    r = RedirectResponse("/", status_code=302)
    r.delete_cookie(STATO, path="/")
    r.delete_cookie(RITENTO, path="/")
    r.set_cookie(sessione.NOME, sessione.fai(chi["id"]), max_age=sessione.DURATA,
                 httponly=True, samesite="lax", secure=_sicuro(request), path="/")
    # Quale sessione chiudere quando uscira'. Non e' una credenziale -
    # da solo non apre niente - ma non ha motivo di stare in chiaro per
    # il javascript, quindi httponly come gli altri.
    if chi.get("sessione"):
        r.set_cookie(SESSIONE_WS, chi["sessione"], max_age=sessione.DURATA,
                     httponly=True, samesite="lax", secure=_sicuro(request),
                     path="/")
    return r


@app.post("/api/esci")
def esci(request: Request):
    """Uscire vuol dire uscire: via la sessione e via anche il token.

    Prima andava via solo la sessione, e il token restava: appena
    l'account se ne andava, quello riprendeva il sopravvento e si
    atterrava dentro la bacheca condivisa, piena di roba. Tecnicamente
    corretto - sei uscito dal profilo, resta l'accesso di prima - ma
    "esci" che ti deposita in un'altra stanza non e' quello che uno si
    aspetta: si aspetta una porta chiusa.

    Per tornare alla bacheca condivisa c'e' il link col token, che e'
    il modo in cui ci si entra la prima volta.
    """
    # E poi si esce anche da WorkOS. Senza, i nostri cookie se ne vanno
    # ma la sessione di AuthKit resta in piedi: al clic dopo rifa'
    # entrare la stessa persona senza chiedere niente, e chi voleva
    # provare con un altro account non ci riusciva. Il giro giusto e'
    # questo: prima si chiude la nostra, poi si manda il browser da
    # loro, che chiudono la propria e lo rimandano qui.
    # Si torna alla porta. Per un po' si tornava dritti sul modulo di
    # WorkOS, quando la porta era una pagina muta e passarci in mezzo
    # era solo un clic in piu'. Adesso che dice cosa fa l'app, ha i due
    # pulsanti e la via per guardare una bacheca senza iscriversi, e' il
    # posto giusto dove lasciare chi esce: da li' sceglie lui.
    ws = request.cookies.get(SESSIONE_WS, "")
    dove = ""
    if ws and workos.disponibile():
        try:
            dove = workos.dove_uscire(ws, conf.valore("BACHECA_URL", "").rstrip("/"))
        except workos.ErroreAccesso:
            dove = ""
    r = JSONResponse({"uscito": True, "poi": dove})
    r.delete_cookie(sessione.NOME, path="/")
    r.delete_cookie(SESSIONE_WS, path="/")
    r.delete_cookie(COOKIE, path="/", samesite="strict", secure=_sicuro(request))
    return r


TIPI = ("onboarding", "ingest", "nota", "dettatura")


@app.post("/api/cancella-profilo")
def cancella_profilo(request: Request):
    """Via tutto: le bacheche di chi se ne va, le immagini, l'account.

    Solo per chi e' entrato con un account: la bacheca di casa e' quella
    dello Sprite, e non si cancella da un pulsante nel menu.

    Prima qui finiva con le bacheche. Da noi non restava niente, ma da
    WorkOS la persona restava registrata: stessa email, stesso id, e al
    prossimo accesso si ritrovava dentro come se non avesse premuto
    niente. Chi preme "elimina l'account" vuole sparire, e la sua
    identita' la tengono loro, non noi.

    L'ordine conta. Prima i dati, poi l'account: se WorkOS non risponde
    restano un'identita' senza bacheche - che si cancella a mano - e non
    delle bacheche di cui nessuno e' piu' padrone.
    """
    utente = chi_sei(request)
    if not utente:
        raise HTTPException(403, "questa bacheca non si cancella da qui")
    quanto = bacheca.cancella_tutto(utente)
    via = False
    if workos.disponibile():
        try:
            workos.cancella_utente(utente)
            via = True
        except workos.ErroreAccesso:
            via = False        # i dati sono gia' andati: non si torna indietro
    r = JSONResponse({"cancellato": True, "file": quanto, "accesso": via})
    r.delete_cookie(sessione.NOME, path="/")
    r.delete_cookie(SESSIONE_WS, path="/")
    return r


@app.get("/api/deposito")
def deposito(request: Request):
    """Cosa c'e' nella cartella, e cosa l'agente ha gia' letto.

    Serve a far scegliere: in una cartella di lavoro ci sono file che
    vuoi in bacheca e file che non ci vuoi, e un agente che li prende
    tutti decide al posto tuo. "letto" non nasconde niente, dice solo
    quali hanno gia' prodotto stick, cosi' non li rifai per sbaglio.
    """
    utente = chi_sei(request)
    via, suo = _la_sua_via(utente)
    # Chi non ha collegato il suo Box vede la cartella della demo, che e'
    # quella del connettore: fatta di documenti inventati, e scritto nel
    # README. Chi lo collega vede la sua, e non vede piu' quella.
    if suo and via is None:
        return {"collegato": True, "mio": True, "puoi_collegare": True,
                "scaduto": True, "errore": "il collegamento con Box e' scaduto",
                "cartella": "", "file": []}
    # La cartella del connettore non e' una demo: e' la cartella personale
    # del padrone di casa, su Box. Finche' c'e' un modo di collegare la
    # propria, chi non l'ha collegata non ha niente da vedere li' dentro -
    # e se la vedesse, non saprebbe nemmeno che sta guardando roba altrui.
    # Quindi la cartella di casa la vede solo chi e' a casa sua, e a tutti
    # gli altri si chiede di collegare il loro Box, che e' la cosa che
    # volevano fare comunque.
    if via is None and box_mio.acceso() and not _e_casa(request):
        return {"collegato": False, "mio": False, "puoi_collegare": bool(utente),
                "serve_collegare": True, "cartella": "", "file": []}
    if via is None and not box.gateway():
        return {"collegato": False, "mio": False, "puoi_collegare": bool(utente) and box_mio.acceso(),
                "cartella": "", "file": []}
    mio = via is not None
    # Di chi e' il Box collegato. Il browser puo' essere dentro Box con un
    # account diverso da quello con cui si entra qui, e il consenso lo
    # prende quello: senza dirlo, uno se ne accorge solo davanti a una
    # cartella che non riconosce. Non si blocca - avere Box su un'altra
    # email e' normale - si scrive quale.
    suoi = _di_chi_e_il_box(utente) if mio else {}
    try:
        dentro = box.da_leggere(via=via)
    except Exception as e:
        d = {"collegato": True, "mio": mio, "puoi_collegare": bool(utente) and box_mio.acceso(),
             "errore": str(e), "cartella": box.CARTELLA, "file": []}
        d.update(suoi)
        return d
    gia = agente.visti(utente if mio else None)
    return dict(suoi, **{"collegato": True, "mio": mio,
            "puoi_collegare": bool(utente) and box_mio.acceso(),
            "cartella": box.CARTELLA,
            "file": [{"id": f["id"], "nome": f["nome"], "byte": f.get("byte") or 0,
                      "letto": f["id"] in gia,
                      "quando": (gia.get(f["id"]) or {}).get("quando", "")}
                     for f in dentro]})


def _di_chi_e_il_box(utente):
    """L'account Box collegato, e se e' lo stesso con cui si entra qui."""
    email = box_mio.email_del_box(utente)
    if not email:
        return {}
    mia = (profilo.email_di(utente) or "").strip().lower()
    if not mia:
        # con che email sia entrato non lo sappiamo sempre: dire "e' un
        # altro account" senza saperlo e' peggio che non dire niente
        return {"box_email": email}
    return {"box_email": email, "stesso_account": email.strip().lower() == mia}


def _la_sua_via(utente):
    """La strada per il Box di questa persona: (via, suo).

    `suo` dice che questa persona HA collegato Box, anche quando la via
    non si e' potuta aprire. Serve a non farla ricadere sulla cartella
    della demo - che e' di un altro - solo perche' un token e' scaduto:
    meglio dirle di ricollegarlo che mostrarle la roba di qualcun altro
    senza che se ne accorga.
    """
    if not utente or not box_mio.acceso():
        return None, False
    suo = box_mio.collegato(utente)
    if not suo:
        return None, False
    try:
        return box_mio.via_di(utente), True
    except Exception:
        return None, True           # collegato ma il token non va piu'


@app.get("/api/box/collega")
def box_collega(request: Request):
    """Manda la persona da Box a dire di si'."""
    if not chi_sei(request):
        raise HTTPException(401, "prima entra")
    if not box_mio.acceso():
        raise HTTPException(503, "questo server non sa fare l'accesso a Box")
    stato = secrets.token_urlsafe(24)
    r = RedirectResponse(box_mio.dove_mandarlo(stato), status_code=302)
    r.set_cookie(STATO_BOX, stato, max_age=600, httponly=True,
                 samesite="lax", secure=_sicuro(request), path="/")
    return r


@app.get("/api/box/torna")
def box_torna(request: Request, code: str = "", state: str = "", error: str = ""):
    """Il ritorno da Box. Lo stato dev'essere quello che avevamo mandato."""
    utente = chi_sei(request)
    if not utente:
        raise HTTPException(401, "prima entra")
    atteso = request.cookies.get(STATO_BOX, "")
    if error or not atteso or not secrets.compare_digest(str(state or ""), atteso):
        r = RedirectResponse("/?box=no", status_code=302)
        r.delete_cookie(STATO_BOX, path="/")
        return r
    try:
        box_mio.entra_con(utente, code)
    except box_mio.ErroreBox:
        r = RedirectResponse("/?box=no", status_code=302)
        r.delete_cookie(STATO_BOX, path="/")
        return r
    r = RedirectResponse("/?box=si", status_code=302)
    r.delete_cookie(STATO_BOX, path="/")
    return r


@app.post("/api/box/stacca")
def box_stacca(request: Request):
    utente = chi_sei(request)
    if not utente:
        raise HTTPException(401, "prima entra")
    return {"staccato": box_mio.stacca(utente)}


@app.post("/api/copia")
def copia_per_email(request: Request):
    """Si manda la bacheca di casa per email. La chiama l'automation.

    Dietro il token: manda una email, quindi costa - poco, ma costa - e
    soprattutto non la deve poter far partire chi passa di qua.
    """
    if not _ha_il_token(request):
        raise HTTPException(401, "questa la fa solo chi ha il token")
    try:
        return copia.manda()
    except resend.ErroreEmail as e:
        raise HTTPException(502, "la copia non e' partita: {}".format(e))


@app.post("/api/vista")
async def prepara_vista(request: Request):
    """L'agente apparecchia una vista con gli stick che hai gia'.

    Gli altri agenti scrivono: leggono un file, una voce, una cartella, e
    la bacheca cresce. Questo guarda la bacheca che c'e' e decide cosa
    metterti davanti - "la vista per l'esame di giovedi'" e sceglie otto
    stick fra novanta, ne tiene due grandi e apparecchia gli altri
    intorno.

    Non puo' inventare niente: risponde con id che gia' esistono, e uno
    che non esiste lo buttiamo via noi. Quindi il danno peggiore che puo'
    fare e' una vista brutta, che si cancella con un clic.

    La spesa la controlla il tetto del giorno. Di prove non ne consuma:
    sono contate per tipo, e i tipi li tiene il sottomodulo - fargliene
    consumare una di un altro agente sarebbe peggio che non contarle.
    """
    from app import claude

    corpo = await request.json()
    utente = chi_sei(request)
    rev, salvataggio = bacheca.leggi(utente, _quale(request, utente))
    q = app.state.quota
    if q.spesa_finita():
        raise HTTPException(429, detail={"rimaste": 0, "motivo": "tetto giornaliero"})
    try:
        fatta, costo = vista.prepara(salvataggio, corpo.get("richiesta"), claude.chiedi)
    except vista.NonSiPuo as e:
        raise HTTPException(422, str(e))
    except claude.ErroreModello as e:
        segna_spesa(q, getattr(e, "costo", 0.0) or 0.0)
        raise HTTPException(502, "l'agente non ce l'ha fatta: {}".format(e))
    segna_spesa(q, costo)
    return {"vista": fatta, "costo": costo, "rev": rev}


@app.get("/api/quanto")
def quanto(request: Request):
    """Quante volte puoi ancora far lavorare l'agente, oggi.

    Il sottomodulo ha gia' /api/quota, ma una chiamata per tipo: questa
    li mette insieme, perche' l'app lo chiede a ogni apertura e non ha
    senso svegliare il server quattro volte per una scritta.
    """
    from app.main import chi as chi_per_quota

    q = app.state.quota
    utente = chi_sei(request)
    cliente = ("u:" + utente) if utente else chi_per_quota(request, "")
    finita = q.spesa_finita()
    return {
        "dentro": bool(utente),
        "prove": {t: {"restano": 0 if finita else q.rimaste(cliente, t),
                      "in_tutto": q.totale(t)} for t in TIPI},
        "spesa": {"oggi": q.spesa_oggi(), "tetto": config_tetto(), "finita": finita},
    }


def segna_spesa(q, costo):
    """Segna quanto e' costata una chiamata, e se serve suona la campanella.

    Le tre chiamate a segna_spesa passano tutte di qui: un avviso che
    qualcuno si dimentica di chiamare non avvisa. L'email non puo' far
    cadere la richiesta che l'ha svegliata, quindi qui non esce niente.
    """
    q.segna_spesa(costo or 0.0)
    try:
        allarme.controlla(q.spesa_oggi(), config_tetto())
    except Exception:
        traceback.print_exc()


def config_tetto():
    try:
        from app import config
        return config.DAILY_BUDGET_EUR
    except Exception:
        return 0.0


@app.get("/api/io")
def io_chi_sono(request: Request):
    """Chi sono, per l'app: serve a sapere se mostrare "Entra" o "Esci".

    "casa" vuol dire che stai guardando la bacheca col token di chi la
    possiede, non con un account. A quello non si offre di entrare: e'
    gia' dentro, piu' dentro di chiunque, e vedersi davanti un "Sign in"
    sulla propria bacheca piena e' solo una domanda senza senso.
    """
    utente = chi_sei(request)
    fuori = {"dentro": bool(utente),
             "casa": bacheca.token_giusto(request.cookies.get(COOKIE, "")),
             "acceso": workos.disponibile(),
             # Chi trascrive davvero. L'app scrive "OpenAI" nell'avviso
             # prima di dettare, perche' quando e' stata scritta era
             # vero; qui la voce passa dal connettore Deepgram e quella
             # riga e' diventata falsa. Dire a una persona che la sua
             # voce va a qualcuno che non la riceve e' la cosa peggiore
             # da sbagliare in un avviso, e l'app non si tocca: glielo
             # diciamo noi, e la pagina corregge la riga.
             "voce": "Deepgram" if deepgram.disponibile() else ""}
    # Con che account sei dentro. Solo a te e solo se ci sei: a chi non
    # e' entrato questa rotta risponde comunque, e non deve raccontargli
    # niente di nessuno.
    if utente:
        fuori["io"] = profilo.chi_e(utente)
    return fuori


@app.get("/api/metriche")
def metriche(request: Request):
    """Quante visite, quante persone, cosa si e' rotto. Solo di casa.

    404 e non 403 a chi non ha il token: di una porta che risponde "non
    sei tu" si impara che c'e' una porta.
    """
    if not _ha_il_token(request):
        raise HTTPException(404)
    conta.pulisci()
    try:
        giorni = int(request.query_params.get("giorni") or 7)
    except ValueError:
        giorni = 7
    return conta.riassunto(max(1, min(giorni, conta.GIORNI)))


def _quale(request, utente):
    """Quale delle sue bacheche. Vuoto = la prima, che c'e' sempre.

    Una che non e' sua, o che non esiste, non diventa un errore: si
    torna alla prima. Un identificativo si perde cambiando dispositivo,
    e trovarsi davanti a un errore invece che alla propria bacheca
    sarebbe la cosa peggiore che possa fare questa riga.
    """
    sp = (request.query_params.get("b") or "").strip()
    if not sp or not utente:
        return ""
    return sp if bacheche.esiste(utente, sp) else ""


def marchio_browser(utente, spazio):
    """Il prefisso con cui questa bacheca tiene i suoi dati NEL BROWSER.

    Non e' lo spazio sul server: quello dice quale file leggere, questo
    dice sotto quale nome l'app salva in localStorage e come si chiama
    il database delle immagini. L'app ce l'ha da sempre (data-spazio),
    serviva a tenere separata la bacheca di giurisprudenza.

    Perche' ci va dentro l'utente. Due bacheche diverse aperte nello
    stesso browser finivano sotto le stesse chiavi: entrando con un
    account nuovo ci si ritrovava davanti la bacheca di prima - e al
    primo salvataggio gliela si spediva su come propria. Succedeva
    perche' la pagina riempie il browser solo quando il server ha
    qualcosa da dare (rev > 0): per una bacheca vuota non riempiva
    niente, e quello che c'era restava li'.

    Casa resta senza prefisso: chi ha la sua bacheca nel browser da
    prima di tutto questo non deve vedersela sparire.
    """
    if not utente:
        return spazio
    corto = hashlib.sha256(utente.encode("utf-8")).hexdigest()[:8]
    return "u" + corto + (("-" + spazio) if spazio else "") + "-"


@app.get("/api/bacheche")
def le_bacheche(request: Request):
    """Le bacheche di chi e' entrato. Senza account, una sola e basta."""
    utente = chi_sei(request)
    if not utente:
        return {"piu_di_una": False, "bacheche": []}
    return {"piu_di_una": True, "bacheche": bacheche.elenco(utente)}


@app.post("/api/bacheche")
async def bacheche_cambia(request: Request):
    """Aprirne una nuova, rinominarla, buttarla. Solo le proprie."""
    utente = chi_sei(request)
    if not utente:
        raise HTTPException(403, "serve un account per avere piu' bacheche")
    corpo = await request.json()
    fai, spazio = corpo.get("fai"), (corpo.get("id") or "").strip()
    try:
        if fai == "nuova":
            return {"fatto": bacheche.aggiungi(utente, corpo.get("nome"))}
        if fai == "rinomina":
            return {"fatto": bacheche.rinomina(utente, spazio, corpo.get("nome"))}
        if fai == "butta":
            return {"restano": bacheche.togli(utente, spazio)}
    except ValueError as e:
        raise HTTPException(400, str(e))
    raise HTTPException(400, "non so cosa vuoi che faccia")


@app.get("/api/bacheca")
def leggi_bacheca(request: Request):
    """La bacheca com'e' adesso, con la sua revisione.

    Chi e' entrato vede la sua. Chi ha il token di casa vede quella di
    casa - e' l'agente, l'automation, e il link di prima. Chi non e'
    nessuno vede una bacheca vuota: quella di un altro non lo
    riguarda, e non gli serve.
    """
    utente = chi_sei(request)
    if not utente and not bacheca.token_giusto(request.cookies.get(COOKIE, "")) \
            and not bacheca.token_giusto(request.headers.get("authorization", "")):
        return {"rev": 0, "salvataggio": bacheca.vuota()}
    rev, salvataggio = bacheca.leggi(utente, _quale(request, utente))
    return {"rev": rev, "salvataggio": salvataggio}


COOKIE = "stick-note-token"


@app.get("/api/cerca")
def cerca(request: Request, q: str = "", n: int = ricerca.QUANTI):
    """Gli stick che c'entrano con quello che hai scritto, per senso.

    Si legge senza token come la bacheca: cercare e' guardare. Senza
    Pinecone collegato torna una lista vuota, e la ricerca dell'app
    resta quella di sempre.
    """
    if not pinecone.disponibile():
        return {"trovati": [], "motivo": "nessuna ricerca collegata"}
    try:
        return {"trovati": ricerca.cerca(q, quanti=max(1, min(int(n), 20)),
                                         utente=chi_sei(request))}
    except pinecone.ErroreRicerca as e:
        raise HTTPException(502, "la ricerca non risponde: {}".format(e))


@app.post("/api/indicizza")
def indicizza(request: Request, corpo: dict = Body(default={})):
    """Mette in pari l'indice con la bacheca di chi chiama.

    Senza l'utente questa rotta metteva in pari sempre e solo la
    bacheca di casa: l'automation funzionava, e chi entrava con un
    account non aveva mai la ricerca per senso - l'indice restava vuoto
    per lui e /api/cerca non poteva che rispondere niente. Si e' visto
    girando il video, cercando una cosa che sulla bacheca c'era.
    """
    if not pinecone.disponibile():
        return {"rifatti": 0, "motivo": "nessuna ricerca collegata"}
    try:
        return ricerca.indicizza(tutto=bool(corpo.get("tutto")),
                                 utente=chi_sei(request))
    except pinecone.ErroreRicerca as e:
        raise HTTPException(502, "l'indice non si aggiorna: {}".format(e))


@app.post("/api/avvisi")
def manda_avvisi():
    """I promemoria scaduti diventano un'email.

    La chiama l'automation insieme al giro, ma si puo' anche a mano: due
    chiamate di fila non mandano due email, perche' quello che e' stato
    avvisato resta scritto.
    """
    if not resend.disponibile():
        return {"mandati": 0, "motivo": "nessuna email collegata"}
    try:
        esito = avvisi.giro_di_tutti()
    except resend.ErroreEmail as e:
        raise HTTPException(502, "l'email non parte: {}".format(e))
    # Un indirizzo rifiutato non deve far fallire il giro degli altri, ma se
    # non e' partito proprio niente e di guai ce n'e', chi chiama deve
    # saperlo: altrimenti un Resend rotto sembra una giornata senza scadenze.
    if esito.get("guai") and not esito.get("mandati"):
        raise HTTPException(502, "l'email non parte: {}".format(esito["guai"][0]["perche"]))
    return esito


@app.get("/api/fonte/{fid}")
def leggi_fonte(fid: str, request: Request, authorization: str = Header("")):
    """Il file da cui viene uno stick, ripreso da Box e servito di qui.

    Il token vale sia nell'intestazione sia nel cookie: un clic su un link non
    manda intestazioni, e i file veri non devono uscire dalla bacheca. Il nome
    lo chiediamo a Box, cosi' nessuno lo decide dal di fuori.
    """
    if not (bacheca.token_giusto(authorization)
            or bacheca.token_giusto(request.cookies.get(COOKIE, ""))):
        raise HTTPException(401, "token mancante o sbagliato")
    if not fid.isdigit() or len(fid) > 30:
        raise HTTPException(400, "non e' un file di Box")
    try:
        cliente = box.apri()
        try:
            d = box.dettagli(fid, cliente=cliente)
            dati = box.scarica(fid, cliente=cliente)
        finally:
            cliente.close()
    except Exception as e:
        raise HTTPException(502, "Box non lo da': {}".format(e))
    # il nome fra virgolette, senza quelle che potrebbero spezzare l'intestazione
    pulito = d["nome"].replace('"', "").replace("\\", "").replace("\r", "").replace("\n", "")
    return Response(content=dati, media_type=d["media"] or "application/octet-stream",
                    headers={"Content-Disposition": 'inline; filename="{}"'.format(pulito)})


@app.post("/api/bacheca")
def scrivi_bacheca(request: Request, corpo: dict = Body(...),
                   authorization: str = Header("")):
    """Rimanda su la bacheca. Serve la revisione che hai letto: se nel
    frattempo l'agente ha scritto, torna 409 con quella giusta.

    Chi e' entrato scrive sulla sua e non deve avere nessun token. Senza
    aver fatto l'accesso si scrive su quella di casa, e li' il token
    serve: e' come ha sempre funzionato, e l'automation ci conta.
    """
    utente = chi_sei(request)
    if not utente:
        _controlla(authorization)
    salvataggio = corpo.get("salvataggio")
    if not isinstance(salvataggio, dict):
        raise HTTPException(400, "manca il salvataggio")
    rev = corpo.get("rev")
    if not isinstance(rev, int) or rev < 0:
        raise HTTPException(400, "manca la revisione")
    try:
        nuova = bacheca.scrivi(salvataggio, rev_attesa=rev, utente=utente,
                               spazio=_quale(request, utente))
    except bacheca.Conflitto as e:
        raise HTTPException(409, detail={"rev": e.rev, "motivo": "revisione vecchia"})
    except bacheca.NonValido as e:
        raise HTTPException(422, "salvataggio non valido: {}".format(e))
    return {"rev": nuova}


_giro = {"in_corso": False, "ultimo": None, "errore": None}


@app.post("/api/giro")
def avvia_giro(corpo: dict = Body(default={})):
    """Sveglia l'agente: va a vedere la cartella e riempie la bacheca.

    Torna subito. Un giro dura minuti - scaricare, leggere, far scrivere il
    modello - e tenere aperta una richiesta per tutto quel tempo vuol dire
    farla morire di timeout a meta'. Il risultato si guarda con GET.
    """
    if _giro["in_corso"]:
        return {"avviato": False, "in_corso": True}
    # Il giro spende come tutto il resto, e per mesi lo faceva senza che il
    # tetto se ne accorgesse: la quota la consultavano solo le richieste
    # arrivate da una persona, e l'agente che si sveglia da solo ogni quarto
    # d'ora non e' una persona. Un tetto che il principale consumatore non
    # guarda non e' un tetto.
    q = app.state.quota
    if q.spesa_finita():
        return {"avviato": False, "in_corso": False, "spesa_finita": True}
    limite = corpo.get("limite") if isinstance(corpo, dict) else None
    cartella = corpo.get("cartella") if isinstance(corpo, dict) else None

    def lavora():
        try:
            esito = agente.giro(limite=int(limite or 6), cartella=cartella)
            # Si segna quello che il giro dice di aver speso. Se il giro muore
            # a meta', quel numero non c'e' e la spesa gia' fatta si perde:
            # meglio di adesso, che la perde sempre.
            segna_spesa(q, esito.get("costo") or 0)
            _giro["ultimo"] = esito
            _giro["errore"] = None
        except Exception as e:
            _giro["errore"] = "{}: {}".format(type(e).__name__, e)
            traceback.print_exc()
        finally:
            _giro["in_corso"] = False

    _giro["in_corso"] = True
    threading.Thread(target=lavora, daemon=True).start()
    return {"avviato": True, "in_corso": True}


@app.get("/api/giro")
def stato_giro():
    """Com'e' andato l'ultimo giro."""
    return {"in_corso": _giro["in_corso"], "ultimo": _giro["ultimo"],
            "errore": _giro["errore"], "collegato": bool(box.gateway())}


@app.get("/esempio", response_class=HTMLResponse)
def vetrina():
    """La prima bacheca d'esempio: si guarda senza entrare.

    Serve alla porta: "guarda una bacheca gia' piena" deve portare a una
    bacheca che mostra il lavoro dell'agente, non alla demo di
    giurisprudenza dell'app, che e' un'altra cosa e in un'altra lingua.
    """
    return _vetrina(ESEMPI[0])


@app.get("/esempio/{slug}", response_class=HTMLResponse)
def vetrina_una(slug: str):
    """Le altre due. Dal menu della bacheca d'esempio si passa fra loro.

    Tre mestieri - giurisprudenza, software, lavoro in proprio - perche'
    una bacheca sola non dice se lo strumento serve anche a chi fa un
    altro lavoro. Ognuna ha una vista disposta a mano, con lo stick su
    cui sta lavorando grande e gli altri piccoli intorno.
    """
    if slug not in ESEMPI:
        raise HTTPException(404, "questo esempio non c'e'")
    return _vetrina(slug)


def _vetrina(slug):
    """Una pagina d'esempio dal disco. Niente accesso, niente backend,
    niente da spendere: i dati stanno dentro la pagina, e dell'agente
    c'e' il pulsante ma non la chiamata."""
    dove = vetrina_file(slug)
    if not dove.exists():
        raise HTTPException(404, "l'esempio non e' stato costruito")
    return HTMLResponse(dove.read_text(encoding="utf-8"),
                        headers={"cache-control": "public, max-age=300"})


@app.get("/", response_class=HTMLResponse)
def pagina(request: Request, token: str = ""):
    """La bacheca, con dentro gia' i dati.

    Invece di far partire l'app vuota e poi riempirla con una richiesta, il
    salvataggio viaggia dentro la pagina: si apre piena, senza un lampo.

    Chi non e' nessuno trova la porta, non la bacheca di qualcun altro.
    Il token di casa vale come un accesso: e' cosi' che entra chi ha il
    link di prima, ed e' cosi' che si guarda la bacheca che riempie
    l'agente da Box.
    """
    utente = chi_sei(request)

    # Il link di casa porta il token nell'indirizzo. Prima lo raccoglieva il
    # JS della bacheca, ma ora quella pagina non la vede chi non e' ancora
    # nessuno: va raccolto qui, prima. Si mette nel cookie e si rimanda a
    # un indirizzo pulito, cosi' il token non resta nella barra, nella
    # cronologia e in qualsiasi log ci sia in mezzo.
    if token and bacheca.token_giusto(token):
        r = RedirectResponse("/", status_code=302)
        r.set_cookie(COOKIE, token, max_age=31536000, samesite="strict",
                     secure=_sicuro(request), path="/")
        return r

    if not utente and workos.disponibile() and not bacheca.token_giusto(
            request.cookies.get(COOKIE, "")):
        # ?addio=1: ci arriva chi ha appena eliminato l'account. Senza
        # dirgli niente vedrebbe la stessa porta di chi e' solo uscito,
        # e non saprebbe se il pulsante ha fatto qualcosa.
        addio = benvenuto.ADDIO if request.query_params.get("addio") else ""
        return HTMLResponse(benvenuto.pagina(addio),
                            headers={"cache-control": "no-store"})
    if not PAGINA.exists():
        raise HTTPException(503, "la pagina non e' stata costruita: python costruisci.py")
    testo = PAGINA.read_text(encoding="utf-8")
    spazio = _quale(request, utente)
    rev, salvataggio = bacheca.leggi(utente, spazio)
    dentro = json.dumps({"rev": rev, "salvataggio": salvataggio},
                        ensure_ascii=False, separators=(",", ":"))
    dentro = dentro.replace("</", "<\\/")          # niente </script> dentro lo script
    testo = testo.replace(
        SEGNAPOSTO,
        '<script type="application/json" id="bacheca-server">' + dentro + "</script>", 1)
    marchio = marchio_browser(utente, spazio)
    if marchio:
        # data-spazio l'app ce l'ha da sempre: prefissa le chiavi in
        # localStorage e cambia database per le immagini. Serviva a tenere
        # separata la bacheca di giurisprudenza; qui tiene separate le
        # bacheche di persone diverse sullo stesso computer, senza toccare
        # una riga dell'app.
        testo = testo.replace("<html ", '<html data-spazio="%s" ' % marchio, 1)
    return HTMLResponse(testo, headers={"cache-control": "no-store"})


# il resto della cartella (se un giorno ci sara' altro). Va montato per ultimo,
# se no si mangia le rotte qui sopra.
if SITO.is_dir():
    app.mount("/", StaticFiles(directory=str(SITO), html=True), name="sito")
