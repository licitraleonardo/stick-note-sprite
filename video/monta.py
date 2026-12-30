# -*- coding: utf-8 -*-
"""L'anteprima del video: le scene vere, ferme, col loro tempo.

Non e' il video - il video si gira sullo schermo, con l'agente che lavora
davvero. Questa serve a guardare il ritmo prima di registrare: quanto dura
ogni scena, in che ordine stanno, cosa si dice sopra. Si fa con ffmpeg da
immagini che abbiamo gia', quindi costa niente e si rifa' in un minuto.
"""
import os
import subprocess

QUI = os.path.dirname(os.path.abspath(__file__))
FONT = "C\\:/Windows/Fonts/arial.ttf"
FONTB = "C\\:/Windows/Fonts/seguisb.ttf"
W, H = 1280, 720

# (immagine, secondi, titolo, sottotitolo)
SCENE = [
    ("scene/1-bacheca-chiara.jpg", 10, "1 - Cos'e'",
     "One HTML file. No framework, no build, no database."),
    ("scene/1-bacheca-chiara.jpg", 8, "2 - Il buco (da girare: la cartella Box)",
     "So I gave it an agent, and the agent a Box folder."),
    ("scene/4-bacheca-sviluppo.jpg", 14, "3 - Box diventa stick (da girare)",
     "A messy PDF comes back as five notes."),
    ("scene/4-bacheca-sviluppo.jpg", 12, "4 - La voce, Deepgram (da girare)",
     "Or you just talk. The note titles itself."),
    ("scene/2-tema-scuro.jpg", 10, "5 - Cercare per senso, Pinecone",
     "I ask for money to pay; it finds the note that says deadline."),
    ("scene/3-chiedila-all-agente.jpg", 16, "6 - La vista che apparecchia l'agente",
     "Every other agent writes notes. This one reads."),
    ("scene/5-la-porta.jpg", 10, "7 - Dove gira: uno Sprite, WorkOS alla porta",
     "Five connectors, one disk, no servers of mine."),
    ("scene/5-la-porta.jpg", 5, "8 - Chiusura", "Stick Note. sticknote dot fyi."),
]


def pulisci(t):
    """ffmpeg legge il testo del filtro: due punti e apostrofi vanno protetti."""
    return t.replace("\\", "").replace(":", "\\:").replace("'", "\u2019").replace(",", "\\,")


def spezzoni():
    fuori = []
    for i, (img, sec, tit, sub) in enumerate(SCENE):
        out = os.path.join(QUI, "_p%02d.mp4" % i)
        # la scena sta in alto, la fascia col testo sotto: cosi' non copre niente
        # l'immagine sta in alto e la fascia del testo sotto, senza coprirla:
        # 1040 di larghezza fanno 586 di altezza, e sotto restano 120 px liberi
        vf = (
            "scale=1040:-2:flags=lanczos,pad={w}:{h}:(ow-iw)/2:8:color=0x14110f,"
            "drawbox=x=0:y=600:w={w}:h=120:color=0x14110f@1:t=fill,"
            "drawtext=fontfile='{fb}':text='{tit}':x=60:y=622:fontsize=30:fontcolor=0xF5C542,"
            "drawtext=fontfile='{f}':text='{sub}':x=60:y=666:fontsize=24:fontcolor=0xE8E3DC,"
            "drawtext=fontfile='{f}':text='{sec}s':x={w}-130:y=622:fontsize=28:fontcolor=0x8A8178"
        ).format(w=W, h=H, f=FONT, fb=FONTB, tit=pulisci(tit), sub=pulisci(sub), sec=sec)
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", str(sec),
            "-i", os.path.join(QUI, img), "-vf", vf,
            "-r", "25", "-pix_fmt", "yuv420p", "-c:v", "libx264", out], check=True)
        fuori.append(out)
    return fuori


def main():
    pezzi = spezzoni()
    lista = os.path.join(QUI, "_lista.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for p in pezzi:
            f.write("file '%s'\n" % p.replace("\\", "/"))
    finale = os.path.join(QUI, "anteprima.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", lista, "-c", "copy", finale], check=True)
    for p in pezzi + [lista]:
        os.remove(p)
    print("fatto:", finale)


if __name__ == "__main__":
    main()
