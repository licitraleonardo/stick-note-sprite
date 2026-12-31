# -*- coding: utf-8 -*-
"""La voce del video: le otto battute del copione, incise una per file.

Voce sintetica inglese (edge-tts). Non e' per bellezza: serve che la
pronuncia di Box, Deepgram, Pinecone e Sprite sia quella giusta e che
ogni battuta abbia una durata nota, perche' e' la voce a dire quanto
dura la scena, non il contrario. Le durate le stampa qui sotto.

    python video/voce.py          incide tutto in video/voce/
"""
import asyncio
import os
import subprocess
import sys

import edge_tts

QUI = os.path.dirname(os.path.abspath(__file__))
FUORI = os.path.join(QUI, "voce")
CHI = "en-US-EmmaNeural"          # femminile, giovane, parlato
RITMO = "-6%"                     # un filo piu' lento: sono termini tecnici

BATTUTE = [
    ("1-cose",
     "This is a board of sticky notes. It is one HTML file. "
     "No framework, no build, no database. Everything you see here works offline."),
    # Le sei cose che il video corto non faceva vedere: come si parte,
    # come si scrive uno stick a mano, le viste fatte da zero, la
    # grafica, una vista da una foto, e piu' bacheche sotto lo stesso
    # account. Sono le cose che uno fa il primo giorno.
    ("1b-inizio",
     "It starts empty. You say what the board is for, in your own words, "
     "and the agent lays out the first one: groups, categories, "
     "a handful of notes already in the right places. "
     "You read what it wrote before any of it lands, "
     "and none of it is a template."),
    ("1c-stick",
     "A note you write yourself takes one line. Or you say it in plain "
     "words, and it comes back as a stick that has found its own title. "
     "It lands in drafts first, so the board only gets what you let in."),
    ("2-il-buco",
     "What it could not do is read. "
     "So I gave it an agent, and the agent a Box folder."),
    # Deepgram sta qui, e non in una scena sua: la dettatura dal vivo
    # non si e' potuta girare - il microfono finto di Chromium consegna
    # l'audio a singhiozzo e il pulsante resta spento - mentre il
    # vocale lasciato in Box lo trascrive davvero, senza che nessuno
    # prema niente. Che poi e' la cosa piu' difficile da credere.
    ("3-box",
     "You pick the files. The bytes never pass through your browser: "
     "Box hands them to the Sprite. A messy PDF comes back as five notes "
     "you would have written yourself, and the voice memo lying next to it "
     "goes through Deepgram on the way in."),
    ("4b-foto",
     "The same works with a photo. A whiteboard at the end of a meeting, "
     "one line saying what you want out of it, and the board has a view "
     "of its own - the dates pulled out, and the questions nobody "
     "answered kept where you can see them."),
    ("5-ricerca",
     "Search is by meaning, not by spelling. I ask for something said "
     "in a panic, and it finds a note titled excited utterance. "
     "Not one word in common."),
    # Niente numeri: quanti stick tira su lo decide l'agente, e una
    # battuta incisa ieri non puo' sapere cosa sceglie oggi.
    ("6-vista",
     "Every other agent here writes notes. This one reads. "
     "It picks the few that matter, opens the hardest one large, "
     "and lays the others around it. It can only name notes that already "
     "exist, and the places are worked out on the server, "
     "so nothing ever lands on top of anything else."),
    ("6b-mano",
     "Views are yours too. Make an empty one and pull in the groups you "
     "want, zoom out until the whole lot fits on one screen, open the one "
     "that matters. Every view remembers its own layout, and its own zoom."),
    ("6c-bacheche",
     "And one account holds many boards. Work, a course, a case. "
     "They never see each other."),
    ("7-sprite",
     "All of it lives on one Fly Sprite. Five connectors, one disk, "
     "no servers of mine. WorkOS at the door, "
     "and an email when something is due."),
    ("8-chiusura",
     "Stick Note. sticknote dot fyi."),
]


def quanto_dura(f):
    """Quanto dura un mp3, secondo ffmpeg.

    I confini di parola che edge-tts manda insieme all'audio sarebbero
    piu' comodi, ma con questa voce non arrivano: tutte le battute
    risultavano lunghe zero. ffprobe c'e' gia' per il montaggio.
    """
    try:
        fuori = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", f], capture_output=True, text=True, check=True)
        return float(fuori.stdout.strip())
    except (OSError, ValueError, subprocess.CalledProcessError):
        return 0.0


async def incidi(nome, testo):
    f = os.path.join(FUORI, nome + ".mp3")
    parla = edge_tts.Communicate(testo, CHI, rate=RITMO)
    with open(f, "wb") as fp:
        async for pezzo in parla.stream():
            if pezzo["type"] == "audio":
                fp.write(pezzo["data"])
    return quanto_dura(f)


async def tutte():
    os.makedirs(FUORI, exist_ok=True)
    somma = 0
    for nome, testo in BATTUTE:
        try:
            s = await incidi(nome, testo)
        except Exception as e:
            print("{:14} non incisa: {}".format(nome, e))
            return 1
        somma += s
        print("{:14} {:5.1f} s   {}".format(nome, s, testo[:52] + "..."))
    print("-" * 58)
    print("{:14} {:5.1f} s in tutto, senza le pause fra una scena e l'altra"
          .format("", somma))
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(tutte()))
