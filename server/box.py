"""La cartella su Box, letta dallo Sprite senza mai vedere una credenziale.

Le chiamate non vanno su api.box.com: vanno al gateway dei connettori, che
gira dentro lo Sprite (http://sprite.internal/v1/gateway/box/<id>/...). Il
token di Box ce l'ha Fly e lo attacca lui al volo. Qui dentro non c'e' niente
da rubare, e non c'e' niente da ruotare.

L'indirizzo del gateway si trova con `sprite-env connectors find box --json` e
arriva da BOX_GATEWAY. BOX_CARTELLA e' il nome della cartella da guardare.
"""

import os

import httpx

# Letto a ogni giro, non una volta sola all'avvio, e anche dalle
# impostazioni e non solo dall'ambiente: gli altri connettori -
# Pinecone, Resend - stanno nel file delle impostazioni, e Box era
# l'unico a pretendere la variabile nel servizio. Risultato: bastava
# un riavvio con l'ambiente diverso perche' la cartella sparisse
# senza che niente lo dicesse, e il connettore sembrava scollegato
# mentre era li'.
def gateway():
    from server import conf
    return conf.valore("BOX_GATEWAY", "").rstrip("/")
CARTELLA = os.environ.get("BOX_CARTELLA", "Stick Note")
RADICE = "0"                       # su Box la cartella di partenza si chiama cosi'

# estensione -> tipo, per i file che il grafo "carica e riassumi" sa leggere
MEDIA = {
    ".pdf": "application/pdf",
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".gif": "image/gif", ".webp": "image/webp",
    ".mp3": "audio/mpeg", ".m4a": "audio/x-m4a", ".wav": "audio/wav",
    ".ogg": "audio/ogg", ".webm": "audio/webm", ".flac": "audio/flac",
    ".mp4": "video/mp4",
    ".txt": "text/plain", ".md": "text/markdown",
    ".vtt": "text/vtt", ".srt": "text/plain",
}

_prefisso = None                   # "2.0/" oppure "", deciso alla prima chiamata


class NonCollegato(Exception):
    """Manca BOX_GATEWAY: il connettore non e' stato collegato."""


class Via(object):
    """Come si arriva a Box.

    Due strade. Il **gateway** dei connettori, dove la credenziale ce l'ha
    Fly: e' il modo in cui questo Sprite legge la cartella della demo, e
    qui dentro non c'e' niente da rubare. Oppure il **token di una
    persona**, per chi ha collegato il suo Box dal menu: allora si parla
    con api.box.com e il token lo mettiamo noi nell'intestazione.

    La seconda strada esiste perche' un connettore e' dell'organizzazione
    Fly, non di chi entra: senza questa, tutti leggerebbero la stessa
    cartella - quella del padrone di casa.
    """

    def __init__(self, base, prefisso=None, intestazioni=None):
        self.base = (base or "").rstrip("/")
        self.prefisso = prefisso          # None = da scoprire (solo il gateway)
        self.intestazioni = intestazioni or {}

    def url(self, pezzo, prefisso=None):
        p = self.prefisso if prefisso is None else prefisso
        return "{}/{}{}".format(self.base, p or "", pezzo.lstrip("/"))

    @property
    def di_una_persona(self):
        return bool(self.intestazioni)


def via_gateway():
    g = gateway()
    if not g:
        raise NonCollegato("BOX_GATEWAY non c'e': collega il connettore Box")
    return Via(g, _prefisso)


def via_token(token):
    """api.box.com con il token di chi ha collegato il suo Box."""
    if not token:
        raise NonCollegato("questa persona non ha collegato Box")
    return Via("https://api.box.com", "2.0/", {"Authorization": "Bearer " + token})


def apri(timeout=90):
    if not gateway():
        raise NonCollegato("BOX_GATEWAY non c'e': collega il connettore Box")
    return httpx.Client(timeout=timeout, follow_redirects=True)


def apri_comunque(timeout=90):
    """Un client senza pretendere il gateway: serve a chi porta il suo token."""
    return httpx.Client(timeout=timeout, follow_redirects=True)


def media_di(nome):
    """Che tipo di file e', a giudicare dal nome."""
    punto = nome.rfind(".")
    return MEDIA.get(nome[punto:].lower(), "application/octet-stream") if punto > -1 else \
        "application/octet-stream"


def _indirizzo(pezzo, prefisso=None):
    p = _prefisso if prefisso is None else prefisso
    return "{}/{}{}".format(gateway(), p or "", pezzo.lstrip("/"))


def _chiedi(cliente, pezzo, via=None, **kw):
    """Una GET a Box, dal gateway o con il token di qualcuno.

    Col token non c'e' niente da scoprire: api.box.com vuole 2.0/ e basta.
    Col gateway sì: alcuni inoltrano il percorso cosi' com'e' (e allora ci
    vuole 2.0/), altri hanno gia' la base dell'API dentro. Invece di
    indovinare, al primo giro si prova e ci si ricorda la risposta.
    """
    global _prefisso
    if via is not None and via.di_una_persona:
        r = cliente.get(via.url(pezzo), headers=via.intestazioni, **kw)
        r.raise_for_status()
        return r
    if _prefisso is not None:
        r = cliente.get(_indirizzo(pezzo), **kw)
        r.raise_for_status()
        return r
    ultimo = None
    for prova in ("2.0/", ""):
        r = cliente.get(_indirizzo(pezzo, prova), **kw)
        if r.status_code < 400:
            _prefisso = prova
            return r
        ultimo = r
    ultimo.raise_for_status()


def elenca(cartella=RADICE, cliente=None, via=None):
    """I file dentro una cartella: [{id, nome, media, byte}]. Niente sottocartelle."""
    mio = cliente or (apri_comunque() if via is not None and via.di_una_persona else apri())
    try:
        r = _chiedi(mio, "folders/{}/items".format(cartella), via=via,
                    params={"fields": "id,name,size,type", "limit": 200})
        fuori = []
        for v in (r.json().get("entries") or []):
            if v.get("type") != "file" or not v.get("id"):
                continue
            nome = v.get("name") or v["id"]
            fuori.append({"id": str(v["id"]), "nome": nome, "media": media_di(nome),
                          "byte": int(v.get("size") or 0)})
        return fuori
    finally:
        if cliente is None:
            mio.close()


def cartella_per_nome(nome, cliente=None, via=None):
    """L'id della cartella che si chiama cosi', o None. Si guarda solo il primo livello."""
    mio = cliente or (apri_comunque() if via is not None and via.di_una_persona else apri())
    try:
        r = _chiedi(mio, "folders/{}/items".format(RADICE), via=via,
                    params={"fields": "id,name,type", "limit": 200})
        atteso = (nome or "").strip().lower()
        for v in (r.json().get("entries") or []):
            if v.get("type") == "folder" and (v.get("name") or "").strip().lower() == atteso:
                return str(v["id"])
        return None
    finally:
        if cliente is None:
            mio.close()


def dettagli(file_id, cliente=None, via=None):
    """Nome e tipo di un file, chiesti a Box.

    Serve a servire la fonte di uno stick: il nome lo dice Box, non il
    browser, cosi' nessuno puo' far scrivere quello che vuole nell'header.
    """
    mio = cliente or (apri_comunque() if via is not None and via.di_una_persona else apri())
    try:
        r = _chiedi(mio, "files/{}?fields=name,size".format(file_id), via=via)
        d = r.json()
        nome = str(d.get("name") or file_id)
        return {"nome": nome, "media": media_di(nome), "byte": d.get("size")}
    finally:
        if cliente is None:
            mio.close()


def scarica(file_id, cliente=None, massimo=25 * 1024 * 1024, via=None):
    """I byte di un file. Oltre `massimo` si alza ValueError: il modello non
    se li mangia comunque, e un video da mezzo giga non deve fermare il giro."""
    mio = cliente or (apri_comunque() if via is not None and via.di_una_persona else apri())
    try:
        r = _chiedi(mio, "files/{}/content".format(file_id), via=via)
        dati = r.content
        if len(dati) > massimo:
            raise ValueError("{} e' troppo grosso ({} byte)".format(file_id, len(dati)))
        return dati
    finally:
        if cliente is None:
            mio.close()


# L'id della cartella, una volta trovato, resta qui. Trovarlo vuol dire
# elencare la radice: una chiamata in piu' a ogni elenco, e chiesto troppo
# spesso Box risponde 403 e sembra che la cartella sia sparita. La cartella
# non cambia id mentre il servizio e' in piedi; se la rinomini si riparte col
# riavvio, che e' un prezzo onesto per dimezzare le chiamate.
_dove_sta = {}


def da_leggere(cartella=None, cliente=None, via=None):
    """I file della cartella di lavoro, pronti per il grafo: [{id, nome, media, byte}].

    Senza una cartella con quel nome si guarda la radice: chi prova il progetto
    butta il PDF dove capita, e la demo deve funzionare lo stesso.
    """
    mio = cliente or (apri_comunque() if via is not None and via.di_una_persona else apri())
    try:
        nome = cartella or CARTELLA
        # La memoria e' per strada: la cartella "Stick Note" di una persona
        # non ha lo stesso id di quella di un'altra.
        chiave = (nome, via.base if via is not None else "gateway",
                  (via.intestazioni.get("Authorization", "")[-12:] if via is not None else ""))
        dove = _dove_sta.get(chiave)
        if not dove:
            dove = cartella_per_nome(nome, cliente=mio, via=via) or RADICE
            _dove_sta[chiave] = dove
        try:
            return elenca(dove, cliente=mio, via=via)
        except Exception:
            # la cartella puo' essere stata spostata o buttata: si riprova a
            # cercarla una volta, invece di restare fermi su un id morto
            _dove_sta.pop(chiave, None)
            dove = cartella_per_nome(nome, cliente=mio, via=via) or RADICE
            _dove_sta[chiave] = dove
            return elenca(dove, cliente=mio, via=via)
    finally:
        if cliente is None:
            mio.close()


def prendi(ids, cliente=None, via=None):
    """I file che ha scelto chi guarda: [{nome, media, dati}].

    Questo e' il "deposito" che il sottomodulo si aspetta. I byte vanno
    dal gateway al server e da li' al modello: sul computer di chi
    sceglie non passano, e non devono.

    Un file che non si riesce a scaricare si salta invece di far fallire
    tutto: chi ne ha scelti cinque preferisce quattro stick a un errore.
    """
    mio = cliente or (apri_comunque() if via is not None and via.di_una_persona else apri())
    try:
        fuori = []
        for fid in ids:
            try:
                d = dettagli(fid, cliente=mio, via=via)
                dati = scarica(fid, cliente=mio, via=via)
            except Exception:
                continue
            if not dati:
                continue
            nome = (d or {}).get("nome") or str(fid)
            fuori.append({"nome": nome, "media": media_di(nome), "dati": dati})
        return fuori
    finally:
        if cliente is None:
            mio.close()
