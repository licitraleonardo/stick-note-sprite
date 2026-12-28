"""Le email passano da Resend, attraverso il gateway dei connettori.

Una riga sola di API: POST /emails con mittente, destinatario, oggetto e
corpo. La chiave non sta qui e non sta sullo Sprite: la mette il gateway.

Senza RESEND_GATEWAY il modulo dice di no e chi chiama tira dritto: la
bacheca deve funzionare anche quando nessuno ha collegato niente.
"""

import os

import httpx

GATEWAY = os.environ.get("RESEND_GATEWAY", "").rstrip("/")
DA = os.environ.get("AVVISI_DA", "Stick Note <onboarding@resend.dev>")
A = os.environ.get("AVVISI_A", "").strip()
TIMEOUT = float(os.environ.get("RESEND_TIMEOUT", "30"))


class ErroreEmail(Exception):
    def __init__(self, messaggio, codice="rete"):
        super().__init__(messaggio)
        self.codice = codice


def disponibile():
    """C'e' il gateway e c'e' qualcuno a cui scrivere."""
    return bool(GATEWAY and A)


def manda(oggetto, testo, a=None, html=None, cliente=None):
    """Manda un'email e torna l'id che Resend le da'.

    `a` puo' essere una stringa o una lista: Resend vuole una lista.
    """
    if not GATEWAY:
        raise ErroreEmail("manca RESEND_GATEWAY", "senza-chiave")
    chi = a or A
    if not chi:
        raise ErroreEmail("manca AVVISI_A: non so a chi scrivere", "senza-destinatario")
    corpo = {"from": DA, "to": [chi] if isinstance(chi, str) else list(chi),
             "subject": oggetto, "text": testo}
    if html:
        corpo["html"] = html
    mio = cliente or httpx.Client(timeout=TIMEOUT)
    try:
        r = mio.post(GATEWAY + "/emails", json=corpo)
        if r.status_code >= 400:
            raise ErroreEmail("Resend dice {}: {}".format(r.status_code, r.text[:200]), "http")
        try:
            return str(r.json().get("id") or "")
        except ValueError:
            raise ErroreEmail("Resend ha risposto una cosa che non e' JSON", "json")
    except httpx.HTTPError as e:
        raise ErroreEmail("non arrivo a Resend: {}".format(e), "rete")
    finally:
        if cliente is None:
            mio.close()
