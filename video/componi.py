# -*- coding: utf-8 -*-
"""Il montaggio: i pezzi girati, la voce sopra, un file solo.

Di ogni scena tiene i pezzi che gira.py ha segnato (il resto sono
caricamenti e attese dell'agente, che nel video non esistono) e ci
mette sopra la sua battuta. Se il girato e' piu' corto della voce,
l'ultimo fotogramma resta fermo finche' la frase finisce: meglio una
pausa che una frase tagliata a meta'.

    python video/componi.py            tutte le scene che ci sono
"""
import json
import os
import subprocess
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
GIRATO = os.path.join(QUI, "girato")
VOCE = os.path.join(QUI, "voce")
FUORI = os.path.join(QUI, "stick-note.mp4")
L, A = 1280, 720
PAUSA = 0.45          # un respiro fra una scena e l'altra

# L'ordine del copione. Chi non e' ancora girato si salta e si dice.
ORDINE = ["1-cose", "1b-inizio", "1c-stick", "2-il-buco", "3-box",
          "4b-foto", "5-ricerca", "6-vista", "6b-mano", "6c-bacheche",
          "7-sprite", "8-chiusura"]
SVELTO = 1.45     # quanto si puo' accelerare un pezzo prima che si veda


def dura(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of", "csv=p=0", f],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def pezzo(dentro, da, a, fuori):
    """Un ritaglio, normalizzato: stessa misura, stesso passo, niente audio."""
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-ss", str(da), "-to", str(a),
         "-i", dentro, "-an",
         "-vf", "scale={}:{}:force_original_aspect_ratio=decrease,"
                "pad={}:{}:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p"
                .format(L, A, L, A),
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", fuori],
        check=True)


def scena(nome, tempi):
    """Una scena pronta: i suoi pezzi attaccati, la voce sopra, la lunghezza
    decisa dalla voce."""
    d = tempi.get(nome)
    voce = os.path.join(VOCE, nome + ".mp3")
    if not d or not os.path.exists(voce):
        return None
    dentro = os.path.join(GIRATO, d["file"])
    if not os.path.exists(dentro):
        return None

    parti = []
    for i, (da, a) in enumerate(d["pezzi"]):
        f = os.path.join(GIRATO, "_{}-{}.mp4".format(nome, i))
        pezzo(dentro, da, a, f)
        parti.append(f)
    if not parti:
        return None

    muto = os.path.join(GIRATO, "_{}-muto.mp4".format(nome))
    if len(parti) == 1:
        os.replace(parti[0], muto)
    else:
        lista = os.path.join(GIRATO, "_{}-lista.txt".format(nome))
        with open(lista, "w", encoding="utf-8") as fp:
            for f in parti:
                fp.write("file '{}'\n".format(os.path.basename(f)))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat",
                        "-safe", "0", "-i", lista, "-c", "copy", muto],
                       check=True)
        for f in parti:
            os.remove(f)
        os.remove(lista)

    quanto = dura(voce) + PAUSA
    fatta = os.path.join(GIRATO, "_{}-pronta.mp4".format(nome))
    # Se il girato e' piu' lungo della battuta, prima si accelera un
    # po' - fino a una volta e mezza non si nota, e in una demo le
    # dita che scrivono vanno di fretta per conto loro - e solo quello
    # che avanza si taglia. Tagliare e basta mangiava i finali, che
    # sono la parte che conta: la bacheca che nasce, gli stick che
    # arrivano. tpad invece tiene fermo l'ultimo fotogramma quando il
    # girato e' piu' corto, cosi' la frase finisce di essere detta.
    lungo = dura(muto)
    passo = 1.0
    if lungo > quanto:
        passo = min(SVELTO, lungo / quanto)
    v = "[0:v]setpts=PTS/{:.4f},tpad=stop_mode=clone:stop_duration=30[v]".format(passo)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", muto, "-i", voce,
         "-filter_complex", v + ";[1:a]adelay=200|200,apad[a]",
         "-map", "[v]", "-map", "[a]", "-t", str(round(quanto, 2)),
         "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-c:a", "aac", "-b:a", "160k", fatta], check=True)
    os.remove(muto)
    return fatta


def main():
    f = os.path.join(GIRATO, "tempi.json")
    if not os.path.exists(f):
        print("non c'e' ancora niente di girato")
        return 1
    with open(f, encoding="utf-8") as fp:
        tempi = json.load(fp)

    pronte, mancano = [], []
    for nome in ORDINE:
        fatta = scena(nome, tempi)
        if fatta:
            pronte.append(fatta)
            print("{:12} {:5.1f} s".format(nome, dura(fatta)))
        else:
            mancano.append(nome)

    if not pronte:
        print("niente da montare")
        return 1
    lista = os.path.join(GIRATO, "_tutte.txt")
    with open(lista, "w", encoding="utf-8") as fp:
        for p in pronte:
            fp.write("file '{}'\n".format(os.path.basename(p)))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat",
                    "-safe", "0", "-i", lista, "-c", "copy", FUORI], check=True)
    for p in pronte:
        os.remove(p)
    os.remove(lista)
    print("-" * 34)
    print("{:12} {:5.1f} s  {}".format("in tutto", dura(FUORI),
                                       os.path.basename(FUORI)))
    if mancano:
        print("ancora da girare:", ", ".join(mancano))
    return 0


if __name__ == "__main__":
    sys.exit(main())
