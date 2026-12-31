# -*- coding: utf-8 -*-
"""La telecamera: Chromium guidato da Playwright, che registra se stesso.

Gira a 1280x720 dentro un profilo che resta (video/profilo/), cosi'
l'accesso si fa una volta sola e tutte le scene lo trovano gia' fatto.

    python video/gira.py entra     apre il browser e aspetta che entri tu
    python video/gira.py 3         gira la scena 3
    python video/gira.py tutte     gira tutte le scene

L'accesso lo fa una persona, non questo script: le password non si
scrivono in un file e non le digita un programma. "entra" apre la
finestra, aspetta fino a dieci minuti, e appena il server dice che sei
dentro si chiude da solo lasciando la sessione nel profilo.
"""
import os
import shutil
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
PROFILO = os.path.join(QUI, "profilo")
GIRATO = os.path.join(QUI, "girato")
SITO = os.environ.get("SITO", "https://sticknote-b3jwt.sprites.app")
L, A = 1280, 720


def _chromium(p, registra=None, audio=None):
    """Il browser delle riprese. Niente barre, niente estensioni, niente ombre.

    --hide-scrollbars perche' una barra di scorrimento in un video si
    vede solo come sporco; le altre due servono alla scena 4, dove il
    microfono deve esserci anche se qui nessuno parla davvero.
    """
    args = ["--hide-scrollbars", "--force-device-scale-factor=1",
            "--disable-features=Translate,MediaRouter"]
    if audio:
        args += ["--use-fake-ui-for-media-stream",
                 "--use-fake-device-for-media-stream",
                 "--use-file-for-fake-audio-capture=" + audio + "%noloop"]
    roba = {"headless": False, "args": args, "viewport": {"width": L, "height": A},
            "device_scale_factor": 2, "permissions": ["microphone"]}
    if registra:
        roba["record_video_dir"] = registra
        roba["record_video_size"] = {"width": L, "height": A}
    return p.chromium.launch_persistent_context(PROFILO, **roba)


def entra():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ctx = _chromium(p)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        pg.goto(SITO, wait_until="domcontentloaded")
        print("Entra nella finestra che si e' aperta. Aspetto.")
        for _ in range(300):
            pg.wait_for_timeout(2000)
            try:
                d = pg.evaluate("() => fetch('/api/io').then(r => r.json())")
            except Exception:
                continue                    # sta cambiando pagina: riprovo
            if d and d.get("dentro"):
                chi = (d.get("io") or {}).get("email") or "?"
                print("dentro come {}. Il profilo resta in video/profilo/."
                      .format(chi))
                ctx.close()
                return 0
        print("dieci minuti e nessun accesso: chiudo senza fare niente.")
        ctx.close()
        return 1


def main(argv):
    if not argv or argv[0] == "entra":
        return entra()
    print("scene ancora da scrivere: per ora c'e' solo 'entra'")
    return 1


if __name__ == "__main__":
    os.makedirs(GIRATO, exist_ok=True)
    sys.exit(main(sys.argv[1:]))
