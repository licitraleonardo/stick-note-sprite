# -*- coding: utf-8 -*-
"""Il Box di chi entra, non quello di chi ospita.

Un connettore Sprites appartiene all'organizzazione Fly, non alla persona
che si iscrive: con quello solo, chiunque apra questa bacheca leggerebbe
la cartella del padrone di casa. Va bene per una demo, non va bene per
un'app dove ognuno ha il suo account.

Quindi qui c'e' l'altra strada: OAuth 2.0 con Box, fatto dall'app. La
persona clicca "Collega Box", torna con un codice, noi lo scambiamo con
una coppia di token e li teniamo accanto alla sua bacheca - cifrati, che
sono le chiavi di casa sua.

Il connettore resta: e' quello che legge la cartella della demo per chi
non ha collegato niente. Le due strade convivono (box.Via).
"""
import base64
import hashlib
import hmac
import json
import os
import time

import httpx

from . import bacheca, conf, sessione

AUTORIZZA = "https://account.box.com/api/oauth2/authorize"
GETTONI = "https://api.box.com/oauth2/token"
REVOCA = "https://api.box.com/oauth2/revoke"
NOME = "box.json"
MARGINE = 300            # rinnova cinque minuti prima della scadenza


class ErroreBox(Exception):
    pass


def acceso():
    """Ci vogliono le chiavi, e che qualcuno abbia acceso l'interruttore.

    Le chiavi da sole non bastano: l'OAuth di Box vuole anche che
    l'indirizzo di ritorno sia registrato nella console di Box, e
    quella pagina si salva solo con un account developer - su un
    account normale il salvataggio viene rifiutato senza dire
    perche': il campo accetta l'indirizzo, Save si accende, Save
    riesce, e dopo un ricaricamento l'indirizzo non c'e' piu'.
    L'account developer non si paga, che la parola "plan" nasconde
    bene: account.box.com/signup/developer. Finche' non lo e', il giro finisce su
    "redirect_uri_mismatch" e la persona vede una pagina di errore
    di Box dopo aver premuto un pulsante nostro.
    Quindi un interruttore a parte, spento di suo: chi monta questa
    bacheca e ha registrato l'indirizzo scrive BOX_PER_UTENTE=1 e la
    voce torna. Senza, la voce non compare proprio - che e' la
    stessa regola del chip "Da Box": un pulsante che non puo'
    funzionare e' peggio di nessun pulsante.
    Niente di tutto questo tocca il connettore Box dello Sprite, che
    e' un'altra strada e funziona: quello legge la cartella del
    padrone di casa e non chiede niente a nessuno."""
    if conf.valore("BOX_PER_UTENTE", "").strip().lower() in ("", "0", "no", "false"):
        return False
    return bool(conf.valore("BOX_CLIENT_ID") and conf.valore("BOX_CLIENT_SECRET"))


def _dove(utente):
    return os.path.join(bacheca.cartella_di(utente), NOME)


# ---- i token, cifrati ----
#
# Non e' una cassaforte: chi entra nello Sprite trova anche il segreto.
# Serve a un'altra cosa: che i token non si leggano in chiaro in un backup,
# in un log di un `cat` sbagliato, o nella copia di un disco. XOR con una
# chiave derivata e un pezzo di firma, che per questo basta e non porta
# dentro una libreria nuova.

def _chiave(sale):
    return hashlib.pbkdf2_hmac("sha256", sessione.segreto(), sale, 20000, dklen=32)


def _maschera(chiave, dati):
    fuori, blocco, n = bytearray(), b"", 0
    while len(fuori) < len(dati):
        blocco = hashlib.sha256(chiave + n.to_bytes(4, "big")).digest()
        fuori.extend(blocco)
        n += 1
    return bytes(a ^ b for a, b in zip(dati, bytes(fuori[:len(dati)])))


def chiudi_a_chiave(roba):
    testo = json.dumps(roba, ensure_ascii=False).encode("utf-8")
    sale = os.urandom(16)
    k = _chiave(sale)
    corpo = _maschera(k, testo)
    firma = hmac.new(k, corpo, hashlib.sha256).digest()[:16]
    return base64.urlsafe_b64encode(sale + firma + corpo).decode("ascii")


def apri_a_chiave(testo):
    try:
        tutto = base64.urlsafe_b64decode(testo.encode("ascii"))
        sale, firma, corpo = tutto[:16], tutto[16:32], tutto[32:]
        k = _chiave(sale)
        if not hmac.compare_digest(firma, hmac.new(k, corpo, hashlib.sha256).digest()[:16]):
            return {}
        return json.loads(_maschera(k, corpo).decode("utf-8"))
    except Exception:
        return {}


# ---- quello che sappiamo del suo Box ----

def leggi(utente):
    try:
        with open(_dove(utente), encoding="utf-8") as f:
            d = json.load(f)
    except (IOError, OSError, ValueError):
        return {}
    if not isinstance(d, dict) or not d.get("chiuso"):
        return {}
    return apri_a_chiave(d["chiuso"])


def scrivi(utente, roba):
    f = _dove(utente)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    tmp = f + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fp:
        json.dump({"chiuso": chiudi_a_chiave(roba)}, fp)
    os.replace(tmp, f)
    try:
        os.chmod(f, 0o600)
    except OSError:
        pass


def stacca(utente):
    """Scollega Box. Prova anche a dire a Box di buttare il token."""
    d = leggi(utente)
    try:
        os.unlink(_dove(utente))
    except OSError:
        pass
    if not d.get("refresh"):
        return False
    try:
        httpx.post(REVOCA, timeout=20, data={
            "client_id": conf.valore("BOX_CLIENT_ID"),
            "client_secret": conf.valore("BOX_CLIENT_SECRET"),
            "token": d["refresh"]})
    except Exception:
        pass                  # il nostro l'abbiamo buttato: il resto e' cortesia
    return True


def collegato(utente):
    return bool(leggi(utente).get("refresh"))


def email_del_box(utente):
    """L'email dell'account Box collegato, se l'abbiamo saputa."""
    return (leggi(utente) or {}).get("email") or ""


ME = "https://api.box.com/2.0/users/me"


def chi_e(token):
    """Chi ha autorizzato, secondo Box: (email, nome).

    Serve a dire quale account hai collegato, invece di un generico
    "Box collegato". Non e' un vezzo: il browser puo' essere dentro
    Box con un account diverso da quello con cui entri qui, e il
    consenso lo prende quello - te ne accorgeresti solo trovando una
    cartella che non riconosci. Se Box non risponde non e' un guaio:
    il token vale lo stesso, si resta senza il nome.
    """
    try:
        r = httpx.get(ME, params={"fields": "login,name"},
                      headers={"Authorization": "Bearer " + token}, timeout=15)
        r.raise_for_status()
        d = r.json()
    except Exception:
        return "", ""
    return str(d.get("login") or "")[:200], str(d.get("name") or "")[:100]


# ---- il giro dell'OAuth ----

def dove_mandarlo(stato):
    """Dove mandare il browser perche' Box chieda il permesso.

    Quale account autorizza non lo decidiamo noi: Box prende quello
    con cui il browser e' gia' dentro. Provati tutti e tre i modi che
    di solito funzionano altrove, con l'account sbagliato in sessione:

      prompt=login       chiede le credenziali solo se la sessione di
                         Box e' vecchia. Appena fresca lo ignora e va
                         dritto al consenso. E la schermata che mostra
                         ha email, password e SSO: chi su Box entra
                         con Google resterebbe fuori.
      max_age=0          ignorato.
      prompt=select_account   ignorato.

    Quindi niente: si manda il giro pulito e si guarda dopo chi ha
    autorizzato (chi_e), che e' il solo controllo che tiene. Per
    cambiare account si esce da Box nel browser e si ripreme.
    """
    if not acceso():
        raise ErroreBox("manca BOX_CLIENT_ID o BOX_CLIENT_SECRET")
    from urllib.parse import urlencode
    return AUTORIZZA + "?" + urlencode({
        "client_id": conf.valore("BOX_CLIENT_ID"),
        "response_type": "code",
        "redirect_uri": _ritorno(),
        "state": stato})


def _ritorno():
    base = (conf.valore("BACHECA_URL") or "").rstrip("/")
    return base + "/api/box/torna"


def _scambia(dati):
    dati = dict(dati, client_id=conf.valore("BOX_CLIENT_ID"),
                client_secret=conf.valore("BOX_CLIENT_SECRET"))
    try:
        r = httpx.post(GETTONI, data=dati, timeout=30)
        r.raise_for_status()
        d = r.json()
    except httpx.HTTPStatusError as e:
        raise ErroreBox("Box ha detto di no: {}".format(e.response.status_code))
    except Exception as e:
        raise ErroreBox("Box non risponde: {}".format(e))
    if not d.get("access_token"):
        raise ErroreBox("Box non ha dato un token")
    return {"access": d["access_token"], "refresh": d.get("refresh_token") or "",
            "scade": int(time.time()) + int(d.get("expires_in") or 3600)}


def entra_con(utente, codice):
    """Il ritorno da Box: codice -> token, salvati, e di chi sono."""
    roba = _scambia({"grant_type": "authorization_code", "code": codice,
                     "redirect_uri": _ritorno()})
    roba["email"], roba["nome"] = chi_e(roba["access"])
    scrivi(utente, roba)
    return True


def token_di(utente):
    """Un access token buono, rinnovandolo se e' quasi scaduto.

    Box ruota anche il refresh token a ogni rinnovo: va riscritto, se no al
    giro dopo la persona si ritrova scollegata senza aver fatto niente.
    """
    d = leggi(utente)
    if not d:
        return ""
    if d.get("access") and int(d.get("scade") or 0) - MARGINE > time.time():
        return d["access"]
    if not d.get("refresh"):
        return ""
    nuovo = _scambia({"grant_type": "refresh_token", "refresh_token": d["refresh"]})
    if not nuovo.get("refresh"):
        nuovo["refresh"] = d["refresh"]
    scrivi(utente, nuovo)
    return nuovo["access"]


def via_di(utente):
    """La strada per leggere il Box di questa persona, o None."""
    from . import box
    t = token_di(utente) if utente else ""
    return box.via_token(t) if t else None
