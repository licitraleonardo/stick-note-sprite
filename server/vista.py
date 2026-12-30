# -*- coding: utf-8 -*-
"""L'agente che prepara una vista.

Gli altri agenti scrivono stick: leggono un file, una voce, una
cartella, e la bacheca cresce. Questo fa il contrario - guarda la
bacheca che c'e' gia' e decide cosa metterti davanti. "Preparami la
vista per l'esame di giovedi'" e sceglie otto stick fra novanta, ne
tiene due grandi e apparecchia gli altri intorno.

Il modello fa solo la parte che sa fare: quali stick, e quanto conta
ognuno. Le misure e le posizioni le calcola questo file, con un
impacchettamento che non lascia buchi e non sovrappone niente. Se le
chiedessimo a lui tornerebbero coordinate plausibili e sbagliate, e una
vista con due stick uno sopra l'altro sembra un difetto dell'app.

Non inventa niente: puo' solo nominare id che esistono. Un id che non
c'e' si butta via, e se non ne resta nessuno la richiesta fallisce
invece di consegnare una vista vuota.
"""

import json
import re
import time

MODELLO = "claude-haiku-5-5"

# Il modello sceglie fra questi tre, e non da' numeri: i numeri sono qui.
#   col = quante colonne occupa, alt = quanto e' alto in unita' da 6px,
#   apri = se va aperto (lo stick grande, con dentro le sue sezioni)
PESI = {
    "grande":  {"col": 3, "alt": 72, "apri": True,  "w": 0.5},
    "medio":   {"col": 2, "alt": 48, "apri": True,  "w": 0.33},
    "piccolo": {"col": 1, "alt": 20, "apri": False, "w": None},
}
COLONNE = 6          # lo schermo largo che vedono quasi tutti
QUANTI = 14          # oltre, non e' piu' una vista: e' la bacheca
APERTI = 3           # piu' di tre stick grandi e non guardi piu' nessuno

# L'output strutturato non accetta i vincoli di quantita' - niente
# maxItems, minItems, minLength, maxLength: l'API risponde 400 e la
# richiesta non parte nemmeno. Quanti stick e quanto lungo il nome si
# chiedono a parole nel prompt e si fanno rispettare in componi(), che
# taglia a QUANTI e accorcia il nome. Era gia' giusto cosi': di quello
# che torna da un modello non ci si fida comunque.
SCHEMA = {
    "type": "object",
    "required": ["nome", "stick"],
    "additionalProperties": False,
    "properties": {
        "nome": {"type": "string",
                 "description": "come si chiama la vista, 1-3 parole"},
        "stick": {
            "type": "array",
            "description": "da 4 a 10 stick da mettere, dal piu' importante al meno",
            "items": {
                "type": "object",
                "required": ["id", "peso"],
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "peso": {"enum": ["grande", "medio", "piccolo"]},
                },
            },
        },
    },
}

SYSTEM = """Prepari una vista di Stick Note: scegli quali stick di una bacheca
mettere davanti a chi te lo chiede, e quanto conta ognuno.

Ricevi la bacheca (gruppi, categorie, stick con il loro id e il loro titolo) e
una richiesta in parole. Rispondi solo con il JSON dello schema.

Come si sceglie:
- da 4 a 10 stick. Una vista e' quello che guardi adesso, non l'archivio.
- al massimo tre "grande": sono quelli su cui si lavora, e si aprono con dentro
  tutto il testo. Uno o due "medio". Il resto "piccolo": si leggono di sfuggita.
- l'ordine conta: primo il piu' importante.
- il nome e' corto, 1-3 parole, e dice il momento, non il contenuto
  ("Exam week", "Shipping today"), nella lingua della richiesta.

Regole:
- usa solo gli id che ti sono stati dati, copiati esatti. Non inventare stick,
  non inventare id, non scrivere testo degli stick.
- se la richiesta non c'entra con niente di quello che c'e', scegli comunque
  quello che le somiglia di piu': una vista con pochi stick e' meglio di
  nessuna risposta.
"""


class NonSiPuo(Exception):
    """La richiesta non si puo' soddisfare con questa bacheca."""


def _corta(t, quanto=140):
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    return t[:quanto]


def contesto(salvataggio, massimo=400):
    """La bacheca come la legge il modello: id, nomi, titoli. Niente di piu'.

    Il testo degli stick entra tagliato: per scegliere basta sapere di cosa
    parlano, e mandare tutto costerebbe senza cambiare la scelta.
    """
    gruppi = {g["id"]: g.get("name", "") for g in salvataggio.get("gruppi", [])
              if isinstance(g, dict) and g.get("id")}
    cat = {c["id"]: c.get("name", "") for c in salvataggio.get("categorie", [])
           if isinstance(c, dict) and c.get("id")}
    fuori = []
    for m in salvataggio.get("miei", [])[:massimo]:
        if not isinstance(m, dict) or not m.get("id"):
            continue
        fuori.append({
            "id": m["id"],
            "gruppo": gruppi.get(m.get("grp"), ""),
            "categoria": cat.get(m.get("cat"), ""),
            "titolo": _corta(m.get("k"), 60),
            "testo": _corta(m.get("t")),
        })
    return {"gruppi": list(gruppi.values()), "stick": fuori}


def _posiziona(scelti):
    """Dove va ognuno. Torna (order, size, pos, open).

    Un impacchettamento a scaffale: ogni colonna sa fin dove e' piena, e
    ogni stick va nel posto piu' in alto dove ci sta tutto intero. Niente
    buchi grandi, niente sovrapposizioni, e lo stesso elenco da' sempre la
    stessa disposizione - che per una vista preparata da un agente conta:
    la rifai e non ti si sposta tutto.
    """
    alto = [0] * COLONNE
    order, size, pos, aperti = [], {}, {}, []
    for s in scelti:
        p = PESI[s["peso"]]
        larghe = min(p["col"], COLONNE)
        # la colonna da cui parte: quella dove il gruppo di colonne che
        # serve e' libero piu' in alto; a pari merito, la piu' a sinistra
        dove, quando = 0, None
        for c in range(0, COLONNE - larghe + 1):
            r = max(alto[c:c + larghe])
            if quando is None or r < quando:
                dove, quando = c, r
        order.append(s["id"])
        pos[s["id"]] = {"c": dove, "r": quando}
        if p["apri"]:
            aperti.append(s["id"])
            size[s["id"]] = {"w": p["w"], "h": p["alt"] * 6}
        for c in range(dove, dove + larghe):
            alto[c] = quando + p["alt"]
    return order, size, pos, aperti


def componi(salvataggio, scelta):
    """Dalla scelta del modello alla vista vera, buttando via quello che non torna."""
    miei = {m["id"]: m for m in salvataggio.get("miei", [])
            if isinstance(m, dict) and m.get("id")}
    buoni, visti, grandi = [], set(), 0
    for s in scelta.get("stick", []):
        if not isinstance(s, dict):
            continue
        sid, peso = s.get("id"), s.get("peso")
        if sid not in miei or sid in visti or peso not in PESI:
            continue
        if peso == "grande":
            grandi += 1
            if grandi > APERTI:
                peso = "medio"
        visti.add(sid)
        buoni.append({"id": sid, "peso": peso})
        if len(buoni) >= QUANTI:
            break
    if not buoni:
        raise NonSiPuo("nessuno degli stick scelti esiste in questa bacheca")

    # i gruppi della vista sono quelli degli stick scelti, nell'ordine in
    # cui compaiono: una vista che non mostra i suoi stick non serve
    sel, gia = [], set()
    for s in buoni:
        g = miei[s["id"]].get("grp")
        if g and g not in gia:
            gia.add(g)
            sel.append(g)

    # Una vista sceglie gruppi, non stick: senza altro, mostrerebbe tutti
    # gli stick dei gruppi toccati - scegline otto fra novanta e te ne
    # ritrovi sessanta. In "flt.s" stanno quelli nascosti in questa vista:
    # ci mettiamo tutti gli altri, e resta davanti solo quello che l'agente
    # ha scelto. Uno stick scritto dopo non c'e' in quella lista, quindi
    # comparira': una vista non e' una fotografia.
    presi = set(s["id"] for s in buoni)
    nascosti = [m["id"] for m in salvataggio.get("miei", [])
                if isinstance(m, dict) and m.get("id")
                and m.get("grp") in gia and m["id"] not in presi]

    order, size, pos, aperti = _posiziona(buoni)
    nome = _corta(scelta.get("nome"), 30) or "Vista"
    return {
        "id": "v" + hex(int(time.time() * 1000))[2:],
        "name": nome,
        "sel": ",".join(sel),
        "lay": {"manual": True, "order": order, "size": size, "open": aperti,
                "pos": pos, "ord": "mio"},
        "flt": {"g": [], "c": [], "s": nascosti, "v": 2},
    }


def prepara(salvataggio, richiesta, chiedi, modello=None):
    """Torna (vista, costo). Alza NonSiPuo se non c'e' niente da mostrare."""
    testo = _corta(richiesta, 400)
    if not testo:
        raise NonSiPuo("senza una richiesta non c'e' niente da preparare")
    ctx = contesto(salvataggio)
    if not ctx["stick"]:
        raise NonSiPuo("la bacheca e' vuota")
    scelta, costo = chiedi(
        modello or MODELLO, SYSTEM,
        [{"role": "user", "content": json.dumps(
            {"richiesta": testo, "bacheca": ctx}, ensure_ascii=False)}],
        SCHEMA, max_tokens=2000)
    return componi(salvataggio, scelta), costo
