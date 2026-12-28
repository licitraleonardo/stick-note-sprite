"""Chi sei, scritto in un cookie che non si puo' falsificare.

Nessun elenco di sessioni aperte da tenere: il cookie dice chi sei e
fino a quando, e una firma dice che quelle due cose le abbiamo scritte
noi. Lo Sprite puo' riavviarsi e dormire senza buttare fuori nessuno.

Il segreto nasce da solo al primo avvio e sta sul disco durevole. Se lo
si cancella tutti i cookie in giro diventano carta straccia e si rientra:
e' il modo di buttare fuori tutti, se mai servisse.
"""

import base64
import hashlib
import hmac
import os
import secrets
import time

from . import bacheca

NOME = "stick-note-chi"
DURATA = 30 * 24 * 3600
_segreto = None


def segreto():
    global _segreto
    if _segreto:
        return _segreto
    p = bacheca.CARTELLA / "segreto"
    try:
        _segreto = p.read_bytes().strip()
        if _segreto:
            return _segreto
    except OSError:
        pass
    _segreto = base64.urlsafe_b64encode(secrets.token_bytes(32)).strip()
    try:
        bacheca.CARTELLA.mkdir(parents=True, exist_ok=True)
        p.write_bytes(_segreto)
        os.chmod(str(p), 0o600)
    except OSError:
        pass                      # in memoria si lavora lo stesso, fino al riavvio
    return _segreto


def _firma(testo):
    return base64.urlsafe_b64encode(
        hmac.new(segreto(), testo.encode("utf-8"), hashlib.sha256).digest()
    ).decode("ascii").rstrip("=")


def fai(utente, durata=DURATA, adesso=None):
    """Il valore da mettere nel cookie."""
    fino = int((adesso or time.time()) + durata)
    corpo = "{}.{}".format(utente, fino)
    return "{}.{}".format(corpo, _firma(corpo))


def chi(valore, adesso=None):
    """Chi e', o None se il cookie non torna, e' scaduto o e' stato ritoccato."""
    pezzi = str(valore or "").split(".")
    if len(pezzi) != 3:
        return None
    utente, fino, firma = pezzi
    if not hmac.compare_digest(firma, _firma("{}.{}".format(utente, fino))):
        return None
    try:
        if int(fino) < (adesso or time.time()):
            return None
    except ValueError:
        return None
    return utente or None
