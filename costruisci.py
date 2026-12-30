"""Costruisce sito/index.html: la bacheca del sottomodulo piu' la sincronizzazione.

La bacheca non si tocca. Si prende quella gia' costruita dentro il sottomodulo
(bacheca/dist/stick-note.html, con il suo esempio incorporato) e le si mettono
davanti due cose:

  - uno <script type="application/json" id="bacheca-server">, che il server
    riempie con la bacheca vera quando serve la pagina: cosi' si apre gia'
    piena, senza aspettare nessuna richiesta;
  - web/sincronizza.js, che versa quei dati in localStorage prima che l'app
    parta, e da li' in poi tiene insieme pagina e server.

Si aggiunge anche data-api sull'<html>, che e' il modo che l'app ha sempre
avuto per sapere dov'e' il backend.

    python costruisci.py                      (prende API dall'ambiente)
    python costruisci.py --api https://...
"""

import argparse
import html as _html
import json
import os
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent
SORGENTE = RADICE / "bacheca" / "dist" / "stick-note.html"
SINCRONIZZA = RADICE / "web" / "sincronizza.js"
VETRINA = RADICE / "web" / "vetrina.js"
ESEMPI_QUI = RADICE / "esempio"
FUORI = RADICE / "sito" / "index.html"

# Le bacheche d'esempio, nell'ordine in cui compaiono nel menu. Tre
# mestieri diversi: una sola non dice se lo strumento serve anche a chi
# fa un altro lavoro. La prima e' quella che risponde a /esempio.
ESEMPI = [
    ("giurista", "Law student"),
    ("sviluppo", "Developer"),
    ("professionista", "Freelance"),
]

SEGNAPOSTO = '<script type="application/json" id="bacheca-server">{"rev":0}</script>'


def api_di_casa():
    """L'indirizzo dello Sprite, se stiamo costruendo la' sopra.

    Senza data-api l'app si comporta come se il backend non ci fosse, e
    nasconde "riassumi", "appunto" e il microfono: sono funzioni che
    senza server non hanno dove andare. Sullo Sprite il server c'e', e
    l'indirizzo e' gia' scritto nelle impostazioni - leggerlo di qui
    evita di doverselo ricordare a ogni ricostruzione.
    """
    try:
        from server import conf
    except Exception as e:
        # Capitava col python di sistema, che non ha le dipendenze del
        # server: l'errore spariva e usciva una pagina senza backend.
        print("non riesco a leggere le impostazioni ({}): la pagina uscira' "
              "senza backend".format(e), file=sys.stderr)
        return ""
    return conf.valore("BACHECA_URL", "").rstrip("/")


def costruisci(api=None, cerca="/api/cerca"):
    if not SORGENTE.exists():
        raise SystemExit("manca {}: il sottomodulo non c'e' o non e' stato costruito\n"
                         "prova: git submodule update --init --recursive".format(SORGENTE))
    api = api_di_casa() if api is None else api
    pagina = SORGENTE.read_text(encoding="utf-8")
    js = SINCRONIZZA.read_text(encoding="utf-8")

    if "data-api=" in pagina.split(">", 1)[0] + pagina.split("<html", 1)[-1].split(">", 1)[0]:
        raise SystemExit("la pagina ha gia' un data-api: non la tocco")
    if "<html" not in pagina:
        raise SystemExit("questa non sembra una pagina HTML")

    # data-api sull'<html>, come l'app se l'aspetta. E data-cerca, che dice
    # dove chiedere la ricerca per senso: la pagina sta sullo stesso server,
    # quindi un percorso relativo basta e vale anche da un altro dominio.
    testa = pagina.index("<html")
    fine = pagina.index(">", testa)
    pagina = (pagina[:fine] + ' data-api="{}" data-cerca="{}"'.format(
                  _html.escape(api, quote=True), _html.escape(cerca, quote=True))
              + pagina[fine:])

    # i due script, subito dopo il primo (quello del tema): prima che l'app parta
    taglio = pagina.index("</script>") + len("</script>")
    pagina = (pagina[:taglio] + "\n" + SEGNAPOSTO + "\n<script>\n" + js + "\n</script>"
              + pagina[taglio:])

    FUORI.parent.mkdir(parents=True, exist_ok=True)
    FUORI.write_text(pagina, encoding="utf-8")
    return FUORI


def costruisci_esempio(slug, nome):
    """Una bacheca d'esempio: stessa app, dati congelati, spazio suo.

    Gira con lo stesso trucco della sincronizzazione - uno script prima
    dell'IIFE - ma al posto del backend ci mette un salvataggio dentro
    la pagina, e in uno spazio dati suo (data-spazio="es-<slug>:"),
    cosi' le tre non si mescolano fra loro ne' con la bacheca di chi
    e' entrato.

    Niente data-api qui: lo mette vetrina.js, e lo mette finto. I
    comandi dell'agente devono comparire - se no non c'e' niente da
    premere e niente da spiegare - ma non devono partire.
    """
    if not SORGENTE.exists():
        raise SystemExit("manca {}: costruisci prima il sottomodulo".format(SORGENTE))
    dati_qui = ESEMPI_QUI / (slug + ".json")
    if not dati_qui.exists():
        raise SystemExit("manca {}".format(dati_qui))
    pagina = SORGENTE.read_text(encoding="utf-8")
    js = VETRINA.read_text(encoding="utf-8")
    dati = dati_qui.read_text(encoding="utf-8")

    testa = pagina.index("<html")
    fine = pagina.index(">", testa)
    pagina = (pagina[:fine]
              + ' data-spazio="es-{}:" data-esempio="{}"'.format(slug, slug)
              + pagina[fine:])

    # dove sta ognuna delle altre: il menu ci porta con un link normale
    elenco = json.dumps([{"slug": s, "nome": n, "dove": "/esempio/" + s}
                         for s, n in ESEMPI], ensure_ascii=False)

    # </script> dentro i dati spezzerebbe il blocco: non c'e' modo di
    # sfuggirlo dentro un <script>, quindi si taglia la sequenza in due.
    dati = dati.replace("</", "<\\/")
    taglio = pagina.index("</script>") + len("</script>")
    pagina = (pagina[:taglio]
              + '\n<script>window.snEsempio = ' + dati + ';'
              + 'window.snEsempi = ' + elenco + ';</script>\n'
              + "<script>\n" + js + "\n</script>"
              + pagina[taglio:])

    dove = RADICE / "sito" / ("esempio-" + slug + ".html")
    dove.parent.mkdir(parents=True, exist_ok=True)
    dove.write_text(pagina, encoding="utf-8")
    return dove


def costruisci_esempi():
    """Tutte e tre, e torna i file scritti."""
    return [costruisci_esempio(slug, nome) for slug, nome in ESEMPI]


def main():
    p = argparse.ArgumentParser(description="costruisce sito/index.html")
    p.add_argument("--api", default=os.environ.get("API"),
                   help="dov'e' il backend; se non lo dici si guarda BACHECA_URL, "
                        "e senza quello la pagina resta senza backend")
    p.add_argument("--cerca", default=os.environ.get("CERCA", "/api/cerca"),
                   help="dove chiedere la ricerca per senso; vuoto = solo per lettere")
    a = p.parse_args()
    api = api_di_casa() if a.api is None else a.api
    fuori = costruisci(api, a.cerca)
    for vetrina in costruisci_esempi():
        print("scritto {} ({:.0f} kB), esempio".format(
            vetrina, vetrina.stat().st_size / 1024))
    print("scritto {} ({:.0f} kB){}".format(
        fuori, fuori.stat().st_size / 1024,
        ", API " + api if api else ", senza backend")
        + (", ricerca per senso" if a.cerca else ""))


if __name__ == "__main__":
    sys.exit(main())
