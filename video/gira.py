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
import io
import json
import os
import sys
import time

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


def prepara():
    """Mette nella bacheca della demo una delle vetrine, e guarda in Box.

    La bacheca di un account nuovo e' vuota, e la prima scena dice "una
    bacheca di post-it": venti stick di uno studente di legge, che sono
    gia' scritti, gia' in inglese e gia' inventati. Da li' in poi il
    video aggiunge solo roba vera - quella che l'agente tira fuori dal
    PDF e dal vocale.
    """
    import json
    from playwright.sync_api import sync_playwright
    dentro = os.path.join(os.path.dirname(QUI), "esempio", "giurista.json")
    with io.open(dentro, encoding="utf-8") as f:
        salvataggio = json.load(f)
    with sync_playwright() as p:
        ctx = _chromium(p)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        pg.goto(SITO, wait_until="domcontentloaded")
        pg.wait_for_timeout(2500)
        d = pg.evaluate("() => fetch('/api/bacheca').then(r => r.json())")
        if not (d or {}).get("rev") and d.get("rev") != 0:
            print("non sono dentro: rifai 'entra'")
            ctx.close()
            return 1
        fuori = pg.evaluate(
            """([rev, s]) => fetch('/api/bacheca', {method: 'POST',
                 headers: {'content-type': 'application/json'},
                 body: JSON.stringify({rev: rev, salvataggio: s})})
                 .then(r => r.json())""", [d["rev"], salvataggio])
        print("bacheca: {} stick, rev {}".format(
            len(salvataggio.get("miei") or []), (fuori or {}).get("rev")))
        box = pg.evaluate("() => fetch('/api/deposito').then(r => r.json())")
        roba = (box or {}).get("file") or (box or {}).get("files") or []
        print("in Box: {} file".format(len(roba)))
        for f in roba[:10]:
            print("   ", (f.get("nome") or f.get("name") or "?")[:60])
        if not roba:
            print("   (chiavi della risposta: {})".format(sorted(box or {})))
        ctx.close()
    return 0


# ---------------------------------------------------------------- le scene
#
# Ogni scena gira nel suo browser, che si registra da solo. Il video che
# ne esce comincia pero' dall'apertura della finestra, con il
# caricamento e l'attesa: quello non si vede nel film. Per questo la
# scena segna i pezzi da tenere - via() e stop() - e il montaggio taglia
# il resto, comprese le attese dell'agente, che nel copione sono la cosa
# che non si deve mai vedere.


class Ciak(object):
    def __init__(self):
        self.t0 = time.time()
        self.pezzi = []
        self._da = None

    def ora(self):
        return round(time.time() - self.t0, 2)

    def via(self):
        self._da = self.ora()

    def stop(self):
        if self._da is not None:
            self.pezzi.append([self._da, self.ora()])
            self._da = None


def dentro_lo_schermo(pg, sel):
    """Il primo elemento che si vede davvero.

    La vista dispone gli stick a mano: il primo del DOM puo' stare in
    basso, fuori dalla finestra, e cliccarlo vorrebbe dire scrollare -
    cioe' una scrollata dentro il video che non c'entra niente.
    """
    for e in pg.locator(sel).all():
        b = e.bounding_box()
        if b and b["y"] > 60 and b["y"] + b["height"] < A - 10 \
                and b["x"] + b["width"] < L - 10:
            return e
    return pg.locator(sel).first


def s1_cose(pg, c):
    """Cos'e': una bacheca piena, uno stick che si apre, e i due temi."""
    c.via()
    pg.wait_for_timeout(1600)
    dentro_lo_schermo(pg, "#grid article.card:not(.open)").click()
    pg.wait_for_timeout(2400)
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(900)
    # Il tema sta nel menu, non nella barra: #themeBtn esiste nel DOM ma
    # e' dentro il menu chiuso, e Playwright aspettava un elemento che
    # non si sarebbe mai visto.
    pg.click("#menuBtn")
    pg.wait_for_timeout(900)
    pg.click("#menu [data-m='tema']")
    pg.wait_for_timeout(700)
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(2600)
    c.stop()


def s5_ricerca(pg, c):
    """Cercare per senso: esce lo stick che quelle parole non le ha."""
    c.via()
    pg.click("#q")
    pg.wait_for_timeout(500)
    pg.type("#q", "money to pay", delay=150)
    pg.wait_for_timeout(3200)
    c.stop()


def s8_chiusura(pg, c):
    """La bacheca intera, ferma."""
    c.via()
    pg.wait_for_timeout(1200)
    pg.keyboard.press("Control+0")
    pg.wait_for_timeout(2600)
    c.stop()


SCENE = {"1": ("1-cose", s1_cose, None),
         "5": ("5-ricerca", s5_ricerca, None),
         "8": ("8-chiusura", s8_chiusura, None)}


def _tempi():
    f = os.path.join(GIRATO, "tempi.json")
    if os.path.exists(f):
        with io.open(f, encoding="utf-8") as fp:
            return json.load(fp)
    return {}


def gira(quale):
    """Una scena: apre, registra, segna i pezzi buoni, chiude."""
    from playwright.sync_api import sync_playwright
    nome, fai, audio = SCENE[quale]
    with sync_playwright() as p:
        ctx = _chromium(p, registra=GIRATO, audio=audio)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        c = Ciak()
        pg.goto(SITO + "/?lingua=en", wait_until="networkidle")
        pg.wait_for_timeout(2500)
        try:
            fai(pg, c)
        finally:
            c.stop()
            video = pg.video.path() if pg.video else ""
            ctx.close()            # il file si chiude solo adesso
    buono = os.path.join(GIRATO, nome + ".webm")
    if video and os.path.exists(video):
        if os.path.exists(buono):
            os.remove(buono)
        os.rename(video, buono)
    t = _tempi()
    t[nome] = {"file": os.path.basename(buono), "pezzi": c.pezzi}
    with io.open(os.path.join(GIRATO, "tempi.json"), "w", encoding="utf-8") as fp:
        fp.write(json.dumps(t, indent=1, ensure_ascii=False))
    print("{:12} {:5.1f} s buoni  ({})".format(
        nome, sum(b - a for a, b in c.pezzi), c.pezzi))
    return 0


def main(argv):
    if not argv or argv[0] == "entra":
        return entra()
    if argv[0] == "prepara":
        return prepara()
    if argv[0] == "tutte":
        for q in sorted(SCENE):
            gira(q)
        return 0
    if argv[0] in SCENE:
        return gira(argv[0])
    print("non la conosco. ci sono: entra, prepara, tutte, " +
          ", ".join(sorted(SCENE)))
    return 1


if __name__ == "__main__":
    os.makedirs(GIRATO, exist_ok=True)
    sys.exit(main(sys.argv[1:]))
