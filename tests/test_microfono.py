"""Il microfono visto dal browser: WebSocket vero, Deepgram finto.

Questo e' il test che conta: parte dal protocollo che la pagina parla
davvero e arriva alla trascrizione, passando dal backend del sottomodulo
senza averne cambiato una riga.
"""

import base64
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))
sys.path.insert(0, str(RADICE / "bacheca" / "server"))

from server import bacheca, deepgram, detta                     # noqa: E402
from server.avvio import app                                    # noqa: E402

ORIGINE = "http://prova.test"


@pytest.fixture(autouse=True)
def pronto(tmp_path, monkeypatch):
    from app import config

    monkeypatch.setattr(bacheca, "CARTELLA", tmp_path)
    monkeypatch.delenv("TOKEN", raising=False)
    monkeypatch.setattr(config, "ORIGINI", [ORIGINE])
    # il sottomodulo guarda questa variabile solo per decidere se accettare
    # la dettatura: a trascrivere ci pensa il ponte
    monkeypatch.setattr(config, "OPENAI_KEY", "via-deepgram")
    monkeypatch.setattr(deepgram, "GATEWAY", "http://sprite.internal/v1/gateway/deepgram/finta")


def ponte_finto(testi):
    """Un ponte che non chiama nessuno: risponde con i testi dati, in ordine."""
    detti = list(testi)

    async def trascrivi(dati):
        assert dati[:4] == b"RIFF"                      # gli arriva un WAV vero
        return detti.pop(0) if detti else ""

    async def apri():
        return detta.Ponte(cliente=object(), trascrivi=trascrivi)

    return apri


def parla(ws, byte=4800):
    ws.send_text(json.dumps({"t": "a", "b": base64.b64encode(b"\x01\x02" * (byte // 2)).decode()}))


def test_detto_e_trascritto(monkeypatch):
    monkeypatch.setattr(app.state, "detta_apri", ponte_finto(["prendere il latte"]))
    with TestClient(app) as c:
        with c.websocket_connect("/api/dettatura?cliente=prova",
                                 headers={"origin": ORIGINE}) as ws:
            parla(ws)
            ws.send_text(json.dumps({"t": "stop"}))
            ev = ws.receive_json()
    assert ev == {"t": "f", "id": "detta-1", "testo": "prendere il latte"}


def test_in_pausa_arriva_un_pezzo_per_volta(monkeypatch):
    """Il browser manda 'taglia' quando metti in pausa: ogni pezzo torna da se'."""
    monkeypatch.setattr(app.state, "detta_apri", ponte_finto(["primo pezzo", "secondo pezzo"]))
    with TestClient(app) as c:
        with c.websocket_connect("/api/dettatura?cliente=prova",
                                 headers={"origin": ORIGINE}) as ws:
            parla(ws)
            ws.send_text(json.dumps({"t": "taglia"}))
            uno = ws.receive_json()
            parla(ws)
            ws.send_text(json.dumps({"t": "stop"}))
            due = ws.receive_json()
    assert uno["testo"] == "primo pezzo" and due["testo"] == "secondo pezzo"
    assert uno["id"] != due["id"]


def test_se_la_trascrizione_cade_il_browser_lo_sa(monkeypatch):
    async def rotta(dati):
        raise RuntimeError("Deepgram non risponde")

    async def apri():
        return detta.Ponte(cliente=object(), trascrivi=rotta)

    monkeypatch.setattr(app.state, "detta_apri", apri)
    with TestClient(app) as c:
        with c.websocket_connect("/api/dettatura?cliente=prova",
                                 headers={"origin": ORIGINE}) as ws:
            parla(ws)
            ws.send_text(json.dumps({"t": "stop"}))
            ev = ws.receive_json()
    assert ev == {"t": "err", "codice": "trascrizione"}


def test_da_un_altra_pagina_non_si_detta(monkeypatch):
    """Il CORS non vale sui WebSocket: l'origine va guardata a mano, o chiunque
    apre il microfono dalla sua pagina e ci spende i soldi."""
    monkeypatch.setattr(app.state, "detta_apri", ponte_finto(["niente"]))
    from starlette.websockets import WebSocketDisconnect

    with TestClient(app) as c:
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect("/api/dettatura?cliente=x",
                                     headers={"origin": "http://cattivo.test"}) as ws:
                ws.receive_json()
