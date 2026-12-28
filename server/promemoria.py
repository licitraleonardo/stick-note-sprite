"""Anche un promemoria e' uno stick.

Il prompt del sottomodulo chiede "gli appunti utili da tenere a portata di
mano: termini, sigle, regole, passaggi, numeri, modelli, comandi". Una nota
vocale che dice "pagare la bolletta entro venerdi" non ha niente di tutto
cio', e infatti il modello la scartava: "nei file non c'era niente da tenere".
Ma su un post-it una cosa del genere ci sta benissimo: uno stick e' anche un
promemoria.

Il sottomodulo e' fissato al suo commit e non si tocca, quindi la sezione del
prompt si allunga da qui, in memoria, mettendosi davanti a prompt.sezioni.
Quando la gara e' finita, questa aggiunta va portata in prompts/ingest.md,
dove sta il suo posto.
"""

AGGIUNTA = """\
Vale come appunto da tenere anche un promemoria: una cosa da fare, una scadenza,
un impegno preso, qualcosa da ricordare. Su un post-it ci sta.
- Le cose da fare dello stesso ambito stanno in un appunto solo, una per punto,
  col verbo all'infinito.
- La data, se c'e', va nella descrizione con le parole del file ("entro
  venerdi", "il 15 gennaio"). Non calcolarla e non inventarla.
- Chi deve fare una cosa si scrive solo se sta nel file, con iniziali o ruolo.
- Un elenco di commissioni e' materiale buono: non scartarlo perche' non
  contiene termini, definizioni o comandi."""


def estendi(sez):
    """Le sezioni del prompt, con l'aggiunta in coda a 'estrai'."""
    fuori = dict(sez)
    testo = str(fuori.get("estrai") or "")
    if AGGIUNTA.split("\n")[0] in testo:
        return fuori                                   # gia' allungata
    fuori["estrai"] = (testo.rstrip() + "\n\n" + AGGIUNTA).strip()
    return fuori


def applica():
    """Mette l'aggiunta davanti a prompt.sezioni. Torna False se c'era gia'."""
    from app import prompt

    if getattr(prompt.sezioni, "_promemoria", False):
        return False
    originale = prompt.sezioni

    def sezioni(nome):
        s = originale(nome)
        return estendi(s) if nome == "ingest" else s

    sezioni._promemoria = True
    sezioni._originale = originale
    prompt.sezioni = sezioni
    return True


def togli():
    """Rimette il prompt com'era. Serve ai test."""
    from app import prompt

    vecchia = getattr(prompt.sezioni, "_originale", None)
    if vecchia is not None:
        prompt.sezioni = vecchia
        return True
    return False
