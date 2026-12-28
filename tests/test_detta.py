"""Il ponte del microfono: parla OpenAI da una parte, Deepgram dall'altra."""

import asyncio
import base64
import functools
import json
import struct
import sys
from pathlib import Path

import httpx
import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import deepgram, detta                               # noqa: E402

def asincrono(fn):
    """Niente pytest-asyncio: un test async lo facciamo girare noi."""
    @functools.wraps(fn)
    def dentro(*a, **k):
        return asyncio.run(fn(*a, **k))
    return dentro


RISPOSTA = {"metadata": {"duration": 2.0},
            "results": {"channels": [{"alternatives": [{"transcript": "ciao come stai"}]}]}}


def audio(byte=4800):
    """Un pezzo di PCM16 come quello che manda il browser."""
    return json.dumps({"type": "input_audio_buffer.append",
                       "audio": base64.b64encode(b"\x01\x02" * (byte // 2)).decode()})


COMMIT = json.dumps({"type": "input_audio_buffer.commit"})


def cliente(risposta, visti=None):
    def gestisci(req):
        if visti is not None:
            visti.append(req)
        return risposta
    return httpx.AsyncClient(transport=httpx.MockTransport(gestisci))


@pytest.fixture(autouse=True)
def collegato(monkeypatch):
    monkeypatch.setattr(deepgram, "GATEWAY", "http://sprite.internal/v1/gateway/deepgram/finta")


def test_il_wav_dice_la_verita_su_se_stesso():
    testa = detta.wav(b"\x00\x00" * 100, rate=24000)
    assert testa[:4] == b"RIFF" and testa[8:12] == b"WAVE"
    canali, rate, bit = struct.unpack("<H", testa[22:24])[0], struct.unpack("<I", testa[24:28])[0], struct.unpack("<H", testa[34:36])[0]
    assert (canali, rate, bit) == (1, 24000, 16)
    assert len(testa) == 44 + 200


@asincrono
async def test_dall_audio_esce_la_trascrizione():
    async with cliente(httpx.Response(200, json=RISPOSTA)) as c:
        p = detta.Ponte(cliente=c)
        await p.send(audio())
        await p.send(COMMIT)
        ev = json.loads(await asyncio.wait_for(p.__anext__(), 5))
        await p.close()
    assert ev["type"].endswith("transcription.completed")
    assert ev["transcript"] == "ciao come stai"
    assert ev["item_id"] == "detta-1"


@asincrono
async def test_a_deepgram_arriva_un_wav_con_tutto_l_audio():
    visti = []
    async with cliente(httpx.Response(200, json=RISPOSTA), visti) as c:
        p = detta.Ponte(cliente=c)
        await p.send(audio(1000))
        await p.send(audio(1000))          # due pezzi, un turno solo
        await p.send(COMMIT)
        await asyncio.wait_for(p.__anext__(), 5)
        await p.close()
    corpo = visti[0].read()
    assert corpo[:4] == b"RIFF"
    assert len(corpo) == 44 + 2000         # i due pezzi insieme
    assert visti[0].headers["content-type"] == "audio/wav"


@asincrono
async def test_ogni_turno_ha_il_suo_nome():
    async with cliente(httpx.Response(200, json=RISPOSTA)) as c:
        p = detta.Ponte(cliente=c)
        await p.send(audio()); await p.send(COMMIT)
        uno = json.loads(await asyncio.wait_for(p.__anext__(), 5))
        await p.send(audio()); await p.send(COMMIT)
        due = json.loads(await asyncio.wait_for(p.__anext__(), 5))
        await p.close()
    assert uno["item_id"] != due["item_id"]


@asincrono
async def test_un_commit_a_vuoto_non_chiama_nessuno():
    visti = []
    async with cliente(httpx.Response(200, json=RISPOSTA), visti) as c:
        p = detta.Ponte(cliente=c)
        await p.send(COMMIT)               # nessun audio prima
        await asyncio.sleep(0.05)
        assert p.coda.empty() and visti == []
        await p.close()


@asincrono
async def test_se_deepgram_sbaglia_lo_dice_a_modo_suo():
    """Un errore deve arrivare come evento, non come eccezione: il browser
    si aspetta sempre una risposta."""
    async with cliente(httpx.Response(500, json={})) as c:
        p = detta.Ponte(cliente=c)
        await p.send(audio()); await p.send(COMMIT)
        ev = json.loads(await asyncio.wait_for(p.__anext__(), 5))
        await p.close()
    assert ev["type"].endswith("transcription.failed")


@asincrono
async def test_chiudere_sblocca_chi_sta_aspettando():
    async with cliente(httpx.Response(200, json=RISPOSTA)) as c:
        p = detta.Ponte(cliente=c)

        async def leggi():
            return [x async for x in p]

        corsa = asyncio.ensure_future(leggi())
        await asyncio.sleep(0.05)
        await p.close()
        assert await asyncio.wait_for(corsa, 5) == []


@asincrono
async def test_il_silenzio_torna_come_testo_vuoto():
    """Deepgram su un pezzo muto risponde 200 con trascrizione vuota: deve
    arrivare lo stesso un evento, o il browser resta li' ad aspettare."""
    muto = {"metadata": {"duration": 1.0},
            "results": {"channels": [{"alternatives": [{"transcript": ""}]}]}}
    async with cliente(httpx.Response(200, json=muto)) as c:
        p = detta.Ponte(cliente=c)
        await p.send(audio()); await p.send(COMMIT)
        ev = json.loads(await asyncio.wait_for(p.__anext__(), 5))
        await p.close()
    assert ev["type"].endswith("transcription.completed") and ev["transcript"] == ""


@asincrono
async def test_senza_connettore_non_si_apre(monkeypatch):
    monkeypatch.setattr(deepgram, "GATEWAY", "")
    sys.path.insert(0, str(RADICE / "bacheca" / "server"))
    from app.dettatura import ErroreDettatura
    with pytest.raises(ErroreDettatura) as e:
        await detta.connetti()
    assert e.value.codice == "senza-chiave"
