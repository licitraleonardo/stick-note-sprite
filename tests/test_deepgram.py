"""La trascrizione via Deepgram, con Deepgram finto."""

import sys
from pathlib import Path

import httpx
import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from server import deepgram                                    # noqa: E402

RISPOSTA = {
    "metadata": {"duration": 12.5},
    "results": {"channels": [{"alternatives": [
        {"transcript": "Comprare il pane e chiamare l'idraulico.", "confidence": 0.99}]}]},
}


@pytest.fixture(autouse=True)
def collegato(monkeypatch):
    monkeypatch.setattr(deepgram, "GATEWAY", "http://sprite.internal/v1/gateway/deepgram/finta")


def finto(risposta, visti=None):
    def gestisci(req):
        if visti is not None:
            visti.append(req)
        return risposta
    return httpx.Client(transport=httpx.MockTransport(gestisci))


def test_torna_testo_e_secondi():
    with finto(httpx.Response(200, json=RISPOSTA)) as c:
        testo, secondi = deepgram.trascrivi("nota.m4a", "audio/x-m4a", b"xxx", cliente=c)
    assert testo == "Comprare il pane e chiamare l'idraulico."
    assert secondi == 12.5


def test_manda_i_byte_e_il_tipo_giusto():
    visti = []
    with finto(httpx.Response(200, json=RISPOSTA), visti) as c:
        deepgram.trascrivi("nota.m4a", "audio/x-m4a", b"byte-veri", cliente=c)
    req = visti[0]
    assert req.headers["content-type"] == "audio/x-m4a"
    assert req.read() == b"byte-veri"
    # "multi": la lingua la riconosce il modello, non la configurazione
    assert "model=nova-3" in str(req.url) and "language=multi" in str(req.url)


def test_il_silenzio_e_un_errore_che_si_capisce():
    muto = {"metadata": {"duration": 1.0},
            "results": {"channels": [{"alternatives": [{"transcript": ""}]}]}}
    with finto(httpx.Response(200, json=muto)) as c:
        with pytest.raises(deepgram.ErroreAudio) as e:
            deepgram.trascrivi("muto.wav", "audio/wav", b"xxx", cliente=c)
    assert e.value.codice == "vuoto"


def test_gli_errori_hanno_gli_stessi_codici_di_prima():
    with finto(httpx.Response(500, json={})) as c:
        with pytest.raises(deepgram.ErroreAudio) as e:
            deepgram.trascrivi("n.wav", "audio/wav", b"x", cliente=c)
    assert e.value.codice == "http"

    with finto(httpx.Response(200, content=b"non e' json")) as c:
        with pytest.raises(deepgram.ErroreAudio) as e:
            deepgram.trascrivi("n.wav", "audio/wav", b"x", cliente=c)
    assert e.value.codice == "json"


def test_senza_connettore_lo_dice(monkeypatch):
    monkeypatch.setattr(deepgram, "GATEWAY", "")
    assert deepgram.disponibile() is False
    with pytest.raises(deepgram.ErroreAudio) as e:
        deepgram.trascrivi("n.wav", "audio/wav", b"x")
    assert e.value.codice == "senza-chiave"


def test_un_audio_vuoto_non_si_manda_nemmeno():
    with pytest.raises(deepgram.ErroreAudio) as e:
        deepgram.trascrivi("n.wav", "audio/wav", b"")
    assert e.value.codice == "vuoto"
