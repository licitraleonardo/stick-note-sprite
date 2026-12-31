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
                 "--use-file-for-fake-audio-capture=" + audio]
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


def collega_box():
    """Apre la finestra e aspetta che una persona colleghi Box.

    Come "entra": il consenso lo da' chi possiede l'account, non un
    programma. Qui si guarda solo /api/deposito finche' non dice di si'.
    """
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ctx = _chromium(p)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        pg.goto(SITO + "/?lingua=en", wait_until="domcontentloaded")
        print("Nella finestra: menu in alto a destra -> Connect your Box.")
        for _ in range(300):
            pg.wait_for_timeout(2000)
            try:
                d = pg.evaluate("() => fetch('/api/deposito').then(r => r.json())")
            except Exception:
                continue
            if d and d.get("collegato"):
                roba = d.get("file") or []
                print("Box collegato. Cartella: {!r}, {} file dentro."
                      .format(d.get("cartella") or "?", len(roba)))
                for f in roba[:10]:
                    print("   ", (f.get("nome") or f.get("name") or "?")[:60])
                ctx.close()
                return 0
        print("dieci minuti e Box non risulta collegato: chiudo.")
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
    # "money to pay" era la frase di un'altra bacheca d'esempio: su
    # questa non trova niente, e una ricerca che non trova niente e' la
    # scena peggiore che si possa mettere in un video. Questa invece
    # con lo stick che tira su non ha una parola in comune.
    pg.type("#q", "something said in a panic", delay=110)
    pg.wait_for_timeout(3600)
    c.stop()


def s8_chiusura(pg, c):
    """La bacheca intera, ferma."""
    c.via()
    pg.wait_for_timeout(1200)
    pg.keyboard.press("Control+0")
    pg.wait_for_timeout(2600)
    c.stop()


def s6_vista(pg, c):
    """L'agente che apparecchia la vista. La scena migliore del copione.

    L'attesa non si vede: si segna stop() prima di premere invio e
    via() quando la vista e' li'. Fra i due ci sono i secondi in cui
    l'agente legge la bacheca, che nel video non esistono.
    """
    c.via()
    pg.wait_for_timeout(1000)
    pg.click("#viewBtn")
    pg.wait_for_timeout(1000)
    pg.click(".vnew.vmag")
    pg.wait_for_timeout(1100)
    prima = (pg.locator("#viewBtn").inner_text() or "").strip()
    pg.click("#vagVal")
    pg.type("#vagVal", "thursday's exam, the two hardest ones big", delay=85)
    pg.wait_for_timeout(900)
    c.stop()                                   # qui si taglia

    pg.keyboard.press("Enter")
    try:
        pg.wait_for_function(
            """prima => {
                 const b = document.getElementById('viewBtn');
                 return b && b.innerText.trim() && b.innerText.trim() !== prima;
               }""", arg=prima, timeout=120000)
    except Exception:
        print("   (l'agente non ha risposto in due minuti)")
    pg.wait_for_timeout(2500)                  # che si posi tutto

    c.via()
    pg.wait_for_timeout(5000)
    c.stop()
    print("   vista:", (pg.locator("#viewBtn").inner_text() or "").strip()[:40])


def s4_voce(pg, c):
    """La dettatura. Chromium parla al posto nostro: il microfono e' un wav.

    L'attesa dopo "Make it" si taglia come quella dell'agente: lo stick
    si scrive in qualche secondo e nel video quei secondi non ci sono.
    """
    c.via()
    pg.wait_for_timeout(1200)
    # Il microfono e' #voceBtn, in basso a destra. Prima di registrare
    # l'app chiede il permesso e dice dove va la voce: quell'avviso si
    # lascia vedere, e' il momento in cui la demo dice la verita' su
    # cosa succede a quello che dici.
    pg.click("#voceBtn")
    pg.wait_for_timeout(2300)                  # l'avviso: dice dove va la voce
    # Esatto, non "contiene": il microfono si chiama "Dictate a note" e
    # il filtro per testo prendeva quello invece del pulsante del
    # dialogo, riaprendo l'avviso invece di accettarlo.
    pg.get_by_role("button", name="Dictate", exact=True).click()
    pg.wait_for_timeout(8000)                  # il wav dura 4,6 secondi
    fai = pg.get_by_role("button", name="Make it", exact=True)
    c.stop()

    fai.click()
    pg.wait_for_timeout(11000)
    c.via()
    pg.wait_for_timeout(4000)
    c.stop()


DETTATO = os.path.join(QUI, "demo", "dettatura.wav")

# La scena 4 (la dettatura) non c'e': s4_voce resta scritta perche' a
# mano quel giro funziona, ma Chromium col microfono finto non lo fa
# due volte di fila, e un video non si gira su una cosa che a volte
# parte. Deepgram si vede nella 3, col vocale che arriva da Box.
def s2_il_buco(pg, c):
    """Il pannello che si apre: "Drag your files here", e accanto Box."""
    c.via()
    pg.wait_for_timeout(1100)
    pg.click("#sumBtn")
    pg.wait_for_timeout(2600)
    c.stop()


def s3_box(pg, c):
    """Il giro vero: due file da Box, e quello che ne esce.

    L'attesa non si vede - fra stop() e via() ci sono i secondi in cui
    il PDF viene letto e il vocale trascritto - ma il resto si': le
    caselle che si spuntano, la riga che dice chi legge i dati, e
    l'anteprima che chiede il permesso prima di toccare la bacheca.
    """
    pg.click("#sumBtn")
    pg.wait_for_timeout(900)
    pg.get_by_role("button", name="From Box", exact=True).click()
    pg.wait_for_timeout(2500)
    c.via()                                  # da qui si vede la cartella
    pg.wait_for_timeout(1400)
    for nome in ("equipment-rental.pdf", "voice-note.wav"):
        pg.locator("#boxm label", has_text=nome).locator("input").check()
        pg.wait_for_timeout(700)
    pg.wait_for_timeout(600)
    pg.click("#bVai")
    pg.wait_for_timeout(1300)
    pg.locator("#sOk").check()               # "read by Anthropic and Deepgram"
    pg.wait_for_timeout(1200)
    pg.get_by_role("button", name="Summarize", exact=True).click()
    pg.wait_for_timeout(1500)
    c.stop()                                 # l'attesa fuori dal video

    pg.get_by_role("button", name="Add to what I have", exact=True).wait_for(
        timeout=180000)
    pg.wait_for_timeout(800)
    c.via()
    pg.wait_for_timeout(2600)                # l'anteprima si legge
    pg.get_by_role("button", name="Add to what I have", exact=True).click()
    pg.wait_for_timeout(3500)                # gli stick nella bacheca
    c.stop()


def s1b_inizio(pg, c):
    """Il primo avvio: una bacheca nuova si presenta da sola.

    L'onboarding non e' un comando del menu - a bacheca vuota l'agente
    si fa avanti e chiede a cosa serve. Qui si vede nascere: nome,
    "Study", due righe, e la bacheca c'e'.
    """
    c.via()
    pg.wait_for_timeout(900)
    pg.click("#menuBtn")
    pg.wait_for_timeout(900)
    pg.get_by_role("button", name="My boards", exact=False).first.click()
    pg.wait_for_timeout(1300)
    pg.get_by_role("button", name="New board", exact=True).click()
    pg.wait_for_timeout(900)
    pg.locator("#sn-bacheche input.cmp").type("Moot court", delay=70)
    pg.wait_for_timeout(600)
    pg.keyboard.press("Enter")
    c.stop()                                  # la bacheca si crea

    pg.get_by_role("button", name="Make my board", exact=True).wait_for(timeout=60000)
    pg.wait_for_timeout(900)
    c.via()
    pg.wait_for_timeout(1200)
    pg.get_by_role("button", name="Study", exact=True).click()
    pg.wait_for_timeout(900)
    pg.locator("#ob textarea, textarea:visible").first.type(
        "Second year law. Moot court in three weeks, and classes on top.",
        delay=26)
    pg.wait_for_timeout(1000)
    pg.get_by_role("button", name="Make my board", exact=True).click()
    pg.wait_for_timeout(1500)
    c.stop()                                  # l'agente lavora

    # Il segno che la bozza e' arrivata e' l'onboarding che si toglie
    # di mezzo: l'app nasconde #ob e apre l'anteprima. Cercare il
    # bottone per nome non serve - quello dell'anteprima si chiama
    # come quello di prima, e intanto l'attesa scade.
    pg.wait_for_selector("#prev:not([hidden])", timeout=300000)
    pg.wait_for_timeout(900)
    c.via()
    pg.wait_for_timeout(2800)                 # l'anteprima si legge
    pg.locator("#pBtns button").last.click()
    pg.wait_for_timeout(4000)                 # la bacheca c'e'
    c.stop()


def s1c_stick(pg, c):
    """Uno stick scritto a mano, e uno detto in parole."""
    c.via()
    pg.wait_for_timeout(800)
    pg.click("button.add")
    pg.wait_for_timeout(1100)
    pg.locator("#fk").type("Book a room with a projector", delay=36)
    pg.wait_for_timeout(500)
    pg.locator("#ft").type("For the oral run on Friday.", delay=30)
    pg.wait_for_timeout(700)
    pg.locator("#fwrap button.primary").click()
    pg.wait_for_timeout(2200)

    pg.click("#notaBtn")
    pg.wait_for_timeout(1100)
    pg.locator("#nota textarea").type(
        "ask the tutor whether we can swap the oral run to thursday",
        delay=30)
    pg.wait_for_timeout(800)
    c.stop()                                  # l'agente scrive lo stick

    pg.get_by_role("button", name="Make it", exact=True).click()
    pg.wait_for_timeout(1000)
    pg.wait_for_timeout(12000)
    c.via()
    pg.wait_for_timeout(3000)
    c.stop()


def s4b_foto(pg, c):
    """Una foto di lavagna e una riga: esce una vista."""
    foto = os.path.join(QUI, "demo", "lavagna.jpg")
    c.via()
    pg.wait_for_timeout(800)
    pg.click("#sumBtn")
    pg.wait_for_timeout(1300)
    pg.locator("#fwrap input[type=file], input[type=file]").first.set_input_files(foto)
    pg.wait_for_timeout(2200)
    pg.locator("textarea:visible").first.type(
        "make me a view for the moot court run-up", delay=32)
    pg.wait_for_timeout(900)
    pg.locator("#sOk").check()
    pg.wait_for_timeout(700)
    pg.get_by_role("button", name="Summarize", exact=True).click()
    pg.wait_for_timeout(1200)
    c.stop()                                  # legge la foto

    pg.get_by_role("button", name="Add to what I have", exact=True).wait_for(
        timeout=240000)
    pg.wait_for_timeout(700)
    c.via()
    pg.wait_for_timeout(2400)
    pg.get_by_role("button", name="Add to what I have", exact=True).click()
    pg.wait_for_timeout(3500)
    c.stop()


def s6b_mano(pg, c):
    """Le viste fatte a mano: una vuota, i gruppi che si scelgono,
    lo zoom, e lo stick che conta aperto grande.

    Il menu dei gruppi di una vista vuota dice la cosa giusta da solo
    - "aggiungi un gruppo da una vista" - quindi si fa vedere e basta:
    cliccarci dentro a colpo sicuro, in una vista appena nata, non
    riesce sempre, e una scena che a volte non parte non si gira.
    """
    c.via()
    pg.wait_for_timeout(800)
    pg.click("#viewBtn")
    pg.wait_for_timeout(1100)
    pg.locator("button.vnew:not(.vmag)").first.click()
    pg.wait_for_timeout(1900)
    pg.get_by_role("button", name="Groups", exact=False).first.click()
    pg.wait_for_timeout(2300)                 # "add a group from a view"
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(900)

    pg.click("#viewBtn")
    pg.wait_for_timeout(1000)
    pg.get_by_role("button", name="Everything", exact=True).first.click()
    pg.wait_for_timeout(1800)
    pg.click("#zoomOut")
    pg.wait_for_timeout(1000)
    pg.click("#zoomOut")
    pg.wait_for_timeout(1700)
    if pg.locator("#grid article.card").count():
        dentro_lo_schermo(pg, "#grid article.card:not(.open)").click()
        pg.wait_for_timeout(2600)
    c.stop()


def s6c_bacheche(pg, c):
    """Due bacheche sotto lo stesso account, e il passaggio."""
    c.via()
    pg.wait_for_timeout(800)
    pg.click("#menuBtn")
    pg.wait_for_timeout(900)
    pg.get_by_role("button", name="My boards", exact=False).first.click()
    pg.wait_for_timeout(1800)
    altra = pg.locator("#sn-bacheche .r:not(.qui) button.nm").first
    altra.click()
    pg.wait_for_timeout(1500)
    c.stop()
    pg.wait_for_selector("#grid", timeout=60000)
    pg.wait_for_timeout(2500)
    c.via()
    pg.wait_for_timeout(2600)
    c.stop()


def s7_sprite(pg, c):
    """Dove gira, detto a voce sopra la bacheca.

    Qui c'era il terminale dello Sprite: i connettori, il comando che
    pubblica, e i numeri di chi stava usando la demo. Quei numeri in un
    video pubblico non ci vanno, e il resto e' roba di dietro le quinte
    che in un video dell'app non interessa a nessuno. Resta la frase,
    sopra la bacheca che si allarga e torna.
    """
    c.via()
    pg.wait_for_timeout(900)
    pg.click("#zoomOut")
    pg.wait_for_timeout(1200)
    pg.click("#zoomOut")
    pg.wait_for_timeout(2300)
    pg.click("#zoomIn")
    pg.wait_for_timeout(1300)
    pg.click("#zoomIn")
    pg.wait_for_timeout(1100)
    c.stop()


# Chi non guarda l'app guarda una pagina sua.
NUOVA = "?b=be54be1c1&lingua=en"      # la bacheca nata nella scena 1b
PAGINA = {# Le due scene dopo l'onboarding stanno sulla bacheca appena
          # nata: e' la stessa storia, e la lavagna parla di quella.
          "1c-stick": SITO + "/" + NUOVA,
          "4b-foto": SITO + "/" + NUOVA}

SCENE = {"1": ("1-cose", s1_cose, None),
         "1b": ("1b-inizio", s1b_inizio, None),
         "1c": ("1c-stick", s1c_stick, None),
         "4b": ("4b-foto", s4b_foto, None),
         "6b": ("6b-mano", s6b_mano, None),
         "6c": ("6c-bacheche", s6c_bacheche, None),
         "2": ("2-il-buco", s2_il_buco, None),
         "3": ("3-box", s3_box, None),
         "7": ("7-sprite", s7_sprite, None),
         "6": ("6-vista", s6_vista, None),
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
        pg.goto(PAGINA.get(nome) or (SITO + "/?lingua=en"),
                wait_until="networkidle")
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
    if argv[0] == "box":
        return collega_box()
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
