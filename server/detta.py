"""Il microfono della bacheca, con Deepgram dietro.

Il browser apre un WebSocket verso /api/dettatura e manda pezzi di audio;
dall'altra parte il backend si aspetta la trascrizione dal vivo di OpenAI.
Il gateway dei connettori pero' i WebSocket non li inoltra (provato:
403 "endpoint is not supported"), quindi dal vivo non si puo' fare.

Qui c'e' un ponte che si fa passare per quella connessione: prende i
messaggi nel dialetto di OpenAI, accumula l'audio, e quando arriva il
commit manda il pezzo intero a Deepgram e rimette in coda la trascrizione
come se fosse arrivata da la'. Il browser non cambia di una riga, il
backend nemmeno: cambia solo che il testo arriva tutto insieme alla fine
della frase invece che parola per parola.

Entra da crea_app(detta_apri=...), che e' un parametro nato per i test.
"""

import asyncio
import base64
import json
import struct

import httpx

from . import deepgram

# Il browser manda PCM16 mono a questa frequenza (config.DETTATURA_RATE del
# sottomodulo). Se la' cambia, cambiala anche qui.
RATE = 24000

FINE = object()                       # sentinella: sveglia chi aspetta sulla coda

# I nomi degli eventi sono quelli che dettatura.traduci sa leggere.
FATTA = "conversation.item.input_audio_transcription.completed"
FALLITA = "conversation.item.input_audio_transcription.failed"


def wav(pcm, rate=RATE):
    """PCM16 mono grezzo -> un WAV, cosi' Deepgram sa cosa sta ascoltando."""
    blocco = rate * 2                                   # byte al secondo: 16 bit mono
    return (b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " +
            struct.pack("<IHHIIHH", 16, 1, 1, rate, blocco, 2, 16) +
            b"data" + struct.pack("<I", len(pcm)) + pcm)


class Ponte:
    """Si comporta come il WebSocket verso OpenAI, ma dietro c'e' Deepgram."""

    def __init__(self, cliente=None, rate=RATE, trascrivi=None):
        self.coda = asyncio.Queue()
        self.pezzi = []
        self.lavori = set()
        self.rate = rate
        self.chiuso = False
        self.quanti = 0
        self.mio = cliente is None
        self.cliente = cliente if cliente is not None else httpx.AsyncClient(timeout=deepgram.TIMEOUT)
        self._trascrivi = trascrivi or self._deepgram

    async def send(self, grezzo):
        """Riceve i messaggi che il backend scriverebbe a OpenAI."""
        try:
            m = json.loads(grezzo)
        except ValueError:
            return
        tipo = m.get("type")
        if tipo == "input_audio_buffer.append":
            self.pezzi.append(base64.b64decode(m.get("audio") or ""))
        elif tipo == "input_audio_buffer.commit":
            self._parti()

    def _parti(self):
        """Chiude il turno: l'audio di questo pezzo va a Deepgram."""
        pcm = b"".join(self.pezzi)
        self.pezzi = []
        if not pcm:
            return                                      # commit a vuoto: niente da mandare
        self.quanti += 1
        nome = "detta-%d" % self.quanti
        lavoro = asyncio.ensure_future(self._lavora(nome, pcm))
        self.lavori.add(lavoro)
        lavoro.add_done_callback(self.lavori.discard)

    async def _lavora(self, nome, pcm):
        try:
            testo = await self._trascrivi(wav(pcm, self.rate))
        except asyncio.CancelledError:
            raise
        except Exception:
            await self.coda.put(json.dumps({"type": FALLITA, "item_id": nome}))
            return
        await self.coda.put(json.dumps(
            {"type": FATTA, "item_id": nome, "transcript": testo}))

    async def _deepgram(self, dati):
        if not deepgram.GATEWAY:
            raise deepgram.ErroreAudio("manca il connettore per la trascrizione", "senza-chiave")
        r = await self.cliente.post(
            deepgram.GATEWAY + "/v1/listen",
            params={"model": deepgram.MODELLO, "language": deepgram.LINGUA,
                    "smart_format": "true", "punctuate": "true"},
            headers={"content-type": "audio/wav"}, content=dati)
        if r.status_code != 200:
            raise deepgram.ErroreAudio("dettatura: HTTP " + str(r.status_code), "http")
        return deepgram._testo(r.json())

    def __aiter__(self):
        return self

    async def __anext__(self):
        roba = await self.coda.get()
        if roba is FINE:
            raise StopAsyncIteration
        return roba

    async def close(self):
        if self.chiuso:
            return
        self.chiuso = True
        for l in list(self.lavori):
            l.cancel()
        await self.coda.put(FINE)
        if self.mio:
            try:
                await self.cliente.aclose()
            except Exception:
                pass


async def connetti():
    """Quello che crea_app(detta_apri=...) si aspetta: apre il ponte."""
    if not deepgram.disponibile():
        from app.dettatura import ErroreDettatura
        raise ErroreDettatura("manca il connettore per la dettatura", "senza-chiave")
    return Ponte()
