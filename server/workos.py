"""L'accesso con WorkOS: Google, email e password, tutto da loro.

WorkOS non ha un connettore Sprites - e' l'unico pezzo di questo
progetto la cui chiave sta sullo Sprite invece che nel gateway. E'
scritto nel README perche' e' un compromesso, non una svista.

Il giro e' quello di sempre:
  1. mandiamo la persona su AuthKit con uno stato che ci siamo inventati
  2. lei fa quello che deve fare (Google, password, codice via email)
  3. torna da noi con un codice, e lo stato di prima
  4. scambiamo il codice con chi e'

Lo stato serve a non farsi portare a casa un accesso altrui: se quello
che torna non e' quello che avevamo mandato, non se ne fa niente.
"""

import base64
import json
import os
from urllib.parse import urlencode

import httpx

from . import conf

CASA = "https://api.workos.com"


class ErroreAccesso(Exception):
    def __init__(self, messaggio, codice="rete"):
        super().__init__(messaggio)
        self.codice = codice


def cliente_id():
    return conf.valore("WORKOS_CLIENT_ID")


def chiave():
    return conf.valore("WORKOS_API_KEY")


def disponibile():
    return bool(cliente_id() and chiave())


def dove_torna():
    """L'indirizzo a cui WorkOS ci rimanda. Deve combaciare col dashboard."""
    casa = conf.valore("BACHECA_URL", "").rstrip("/")
    return casa + "/api/entra/torna" if casa else ""


def dove_entrare(stato, nuovo=False):
    """L'indirizzo a cui mandare la persona.

    `nuovo` apre la schermata di registrazione invece di quella di
    accesso. Le due stanno nella stessa pagina di AuthKit, con un link
    per passare dall'una all'altra, ma chi non ha un account deve
    trovarsi davanti la sua: arrivare su "accedi" e dover capire che si
    puo' anche creare qualcosa e' un passaggio in piu' per chi ha meno
    voglia di farlo.
    """
    if not disponibile():
        raise ErroreAccesso("manca la configurazione di WorkOS", "senza-chiave")
    dati = {
        "client_id": cliente_id(),
        "redirect_uri": dove_torna(),
        "response_type": "code",
        "provider": "authkit",
        "state": stato,
    }
    if nuovo:
        dati["screen_hint"] = "sign-up"
    return CASA + "/user_management/authorize?" + urlencode(dati)


def _sid(access_token):
    """Il session_id, che WorkOS mette nel claim "sid" dell'access token.

    Si legge senza verificare la firma, e va bene: il token arriva da
    WorkOS su https, in risposta a una chiamata nostra con la nostra
    chiave. Non e' una credenziale che qualcuno ci ha passato, e il sid
    serve solo a dire a WorkOS quale sessione chiudere. Se il formato
    non e' quello che ci aspettiamo si torna stringa vuota: si perde
    l'uscita pulita, non l'accesso.
    """
    try:
        pezzo = str(access_token or "").split(".")[1]
        pezzo += "=" * (-len(pezzo) % 4)
        return str(json.loads(base64.urlsafe_b64decode(pezzo)).get("sid") or "")
    except Exception:
        return ""


def dove_uscire(sessione_id, torna_a=""):
    """L'indirizzo che chiude la sessione DI WORKOS.

    Senza questo passaggio uscire non serve a niente: noi cancelliamo i
    nostri cookie, ma AuthKit la sua sessione ce l'ha ancora, e al clic
    dopo rifa' entrare la stessa persona senza chiedere niente. Chi
    voleva provare con un altro account non ci riusciva.
    """
    dati = {"session_id": str(sessione_id)}
    if torna_a:
        dati["return_to"] = torna_a
    return CASA + "/user_management/sessions/logout?" + urlencode(dati)


def chi_e(codice, cliente=None):
    """Scambia il codice con la persona: {"id", "email", "sessione"}.

    La chiave non finisce mai in un indirizzo: va nel corpo, che non si
    scrive nei log di nessuno.
    """
    if not disponibile():
        raise ErroreAccesso("manca la configurazione di WorkOS", "senza-chiave")
    if not str(codice or "").strip():
        raise ErroreAccesso("senza codice non si entra", "senza-codice")
    mio = cliente or httpx.Client(timeout=20.0)
    try:
        r = mio.post(CASA + "/user_management/authenticate", json={
            "client_id": cliente_id(),
            "client_secret": chiave(),
            "grant_type": "authorization_code",
            "code": str(codice),
        })
        if r.status_code >= 400:
            raise ErroreAccesso("WorkOS dice {}".format(r.status_code), "http")
        try:
            d = r.json()
        except ValueError:
            raise ErroreAccesso("WorkOS ha risposto una cosa che non e' JSON", "json")
    except httpx.HTTPError as e:
        raise ErroreAccesso("non arrivo a WorkOS: {}".format(e), "rete")
    finally:
        if cliente is None:
            mio.close()

    chi = d.get("user") or {}
    if not chi.get("id"):
        raise ErroreAccesso("WorkOS non ha detto chi e'", "json")
    nome = " ".join(x for x in (chi.get("first_name"), chi.get("last_name")) if x)
    return {"id": str(chi["id"]), "email": str(chi.get("email") or ""),
            # Nome e foto arrivano gia' qui dentro: li chiede Google quando
            # si entra di la', e noi li ributtavamo via. Servono a una cosa
            # sola, dire con che account sei dentro - che sembra ovvio
            # finche' non ne hai due.
            "nome": nome.strip(), "foto": str(chi.get("profile_picture_url") or ""),
            "sessione": _sid(d.get("access_token"))}


def cancella_utente(utente_id, cliente=None):
    """Toglie la persona da WorkOS. Non "chiude", cancella.

    Senza questa, "elimina l'account" eliminava la bacheca e basta: da
    noi non c'era piu' niente, ma l'email restava registrata da loro e
    il prossimo accesso ritrovava la stessa persona, con lo stesso id.
    Chi preme quel pulsante vuole sparire, e sparire vuol dire anche da
    dove e' tenuta la sua identita'.

    Qui la chiave va nell'intestazione, non nel corpo: questa e' una API
    del pannello, non il giro di accesso, e vuole il Bearer.
    """
    if not disponibile():
        raise ErroreAccesso("manca la configurazione di WorkOS", "senza-chiave")
    if not str(utente_id or "").strip():
        raise ErroreAccesso("senza id non si cancella nessuno", "senza-id")
    mio = cliente or httpx.Client(timeout=20.0)
    try:
        r = mio.delete(
            CASA + "/user_management/users/" + str(utente_id),
            headers={"authorization": "Bearer " + chiave()})
        # 404 vuol dire che da loro non c'e' gia' piu': per chi se ne va
        # e' il risultato voluto, non un errore.
        if r.status_code >= 400 and r.status_code != 404:
            raise ErroreAccesso("WorkOS dice {}".format(r.status_code), "http")
    except httpx.HTTPError as e:
        raise ErroreAccesso("non arrivo a WorkOS: {}".format(e), "rete")
    finally:
        if cliente is None:
            mio.close()
    return True
