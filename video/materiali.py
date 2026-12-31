# -*- coding: utf-8 -*-
"""Quello che si vede dentro la demo: il PDF, il vocale, la dettatura.

Tutto inventato e generato qui. Niente nomi di persone, aziende o
progetti veri, e niente di suo: nel video si vede una cartella di Box
con due file nati per il video, non la roba di qualcuno.

    python video/materiali.py

  appunti.pdf      appunti di un seminario presi male, da leggere
  nota-vocale.mp3  il vocale che si lascia cadere in Box, altra voce
  dettatura.wav    quello che "si dice" al microfono nella scena 4
                   (Chromium la suona come se fosse un microfono vero)
"""
import asyncio
import os
import subprocess
import sys

import edge_tts

QUI = os.path.dirname(os.path.abspath(__file__))
FUORI = os.path.join(QUI, "demo")

# Voci diverse dalla narratrice: nel video sono altre due persone, e
# devono sentirsi come tali al primo ascolto.
VOCALE = ("en-US-BrianNeural",
          "Note to self, after the seminar. We still have no case study for "
          "the group work, and the deadline for choosing one is friday. "
          "I need to book a room for the rehearsal, the essay is due on the "
          "nineteenth, and I should bring the charger next time.")
DETTATO = ("en-GB-RyanNeural",
           "Book the study room for thursday afternoon, "
           "before someone else takes it.")


def lavagna():
    """La "foto" della lavagna, per la vista fatta da un'immagine.

    Stesso mestiere del PDF: non ho una lavagna vera da fotografare,
    quindi la disegno e la stampo. Esce un JPEG, non un PNG: quello
    che si carica li' dentro e' una foto, e deve pesare come una foto.
    """
    from playwright.sync_api import sync_playwright
    dentro = "file:///" + os.path.join(QUI, "demo", "lavagna.html").replace("\\", "/")
    fuori = os.path.join(FUORI, "lavagna.jpg")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1400, "height": 1000})
        pg.goto(dentro, wait_until="networkidle")
        pg.wait_for_timeout(500)
        pg.screenshot(path=fuori, type="jpeg", quality=86)
        b.close()
    return fuori


def pdf():
    """L'HTML stampato da Chromium: Playwright ce l'ha gia' dentro."""
    from playwright.sync_api import sync_playwright
    dentro = os.path.join(FUORI, "appunti.html")
    fuori = os.path.join(FUORI, "appunti.pdf")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.goto("file:///" + dentro.replace("\\", "/"))
        pg.pdf(path=fuori, format="A4", print_background=True)
        b.close()
    return fuori


async def _incidi(voce, testo, f):
    parla = edge_tts.Communicate(testo, voce)
    with open(f, "wb") as fp:
        async for pezzo in parla.stream():
            if pezzo["type"] == "audio":
                fp.write(pezzo["data"])
    return f


def dura(f):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                            "format=duration", "-of", "csv=p=0", f],
                           capture_output=True, text=True, check=True)
        return float(r.stdout.strip())
    except (OSError, ValueError, subprocess.CalledProcessError):
        return 0.0


def main():
    os.makedirs(FUORI, exist_ok=True)
    f = pdf()
    print("{:18} {:5.0f} KB".format(os.path.basename(f),
                                    os.path.getsize(f) / 1024.0))

    f = lavagna()
    print("{:18} {:5.0f} KB".format(os.path.basename(f),
                                    os.path.getsize(f) / 1024.0))

    voce, testo = VOCALE
    mp3 = asyncio.run(_incidi(voce, testo, os.path.join(FUORI, "nota-vocale.mp3")))
    print("{:18} {:5.1f} s".format(os.path.basename(mp3), dura(mp3)))

    voce, testo = DETTATO
    tmp = os.path.join(FUORI, "_dettatura.mp3")
    asyncio.run(_incidi(voce, testo, tmp))
    # Il microfono finto di Chromium vuole un WAV: 16 bit, mono, 48 kHz.
    # E in coda otto secondi di silenzio: Chromium quel file lo suona in
    # giro, e senza la pausa la frase ricomincerebbe sotto la prima -
    # mentre dirgli di non ripetere lo lascia muto, perche' a volte lo
    # stream si apre quando il file e' gia' finito.
    wav = os.path.join(FUORI, "dettatura.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp,
                    "-af", "apad=pad_dur=8", "-ac", "1", "-ar", "48000",
                    "-sample_fmt", "s16", wav], check=True)
    os.remove(tmp)
    print("{:18} {:5.1f} s".format(os.path.basename(wav), dura(wav)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
