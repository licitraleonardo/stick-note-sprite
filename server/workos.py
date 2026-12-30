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


def chi_e(codice, cliente=None):
    """Scambia il codice con la persona: {"id", "email"}.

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
    return {"id": str(chi["id"]), "email": str(chi.get("email") or "")}
