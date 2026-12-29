"""I promemoria che scadono, e l'email che te lo dice.

La bacheca non si tocca. L'ora del promemoria ("2027-01-15T09:00") e'
l'ora dell'orologio di chi l'ha messo, senza fuso: qui la si legge nel
fuso della bacheca (FUSO, di norma Europe/Rome). Chi si ripete non viene
riscritto a ogni giro - "at" resta il primo appuntamento e "ogni" dice
come va avanti la serie: l'occorrenza di adesso si calcola. Cosi' due
giri dell'agente e un browser aperto non si pestano i piedi.

Quello che ricordiamo e' solo l'ultimo avviso mandato, per stick, in un
file suo: /dati/avvisati.json.
"""

import json
import os
from calendar import monthrange
from datetime import datetime, timedelta

from . import bacheca, conf, resend

PREDEFINITO_FUSO = "Europe/Rome"
QUANTI = 20                     # in un'email non si mettono cento promemoria
FORMATO = "%Y-%m-%dT%H:%M"


def adesso():
    """Che ore sono per chi guarda la bacheca."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(conf.valore("FUSO", PREDEFINITO_FUSO))).replace(tzinfo=None)
    except Exception:                       # fuso sconosciuto: l'ora del server
        return datetime.now()


def quando(at):
    try:
        return datetime.strptime(str(at or "")[:16], FORMATO)
    except ValueError:
        return None


def piu_mesi(d, n):
    """n mesi avanti, senza uscire dal mese: il 31 gennaio + 1 e' il 28/29."""
    m = d.month - 1 + n
    anno, mese = d.year + m // 12, m % 12 + 1
    return d.replace(year=anno, month=mese,
                     day=min(d.day, monthrange(anno, mese)[1]))


def occorrenza(at, ogni, ora):
    """L'ultima volta che questo promemoria e' scattato, o None se non ancora.

    Senza "ogni" la volta e' una sola. Con "ogni" la serie parte da "at" e
    va avanti: qui si cerca l'ultima gia' passata, non la prossima.
    """
    t = quando(at)
    if t is None or t > ora:
        return None
    if not ogni:
        return t
    if ogni == "giorno":
        return t + timedelta(days=(ora - t).days)
    if ogni == "settimana":
        return t + timedelta(weeks=(ora - t).days // 7)
    if ogni == "mese":
        n = (ora.year - t.year) * 12 + ora.month - t.month
        p = piu_mesi(t, n)
        return p if p <= ora else piu_mesi(t, n - 1)
    if ogni == "anno":
        n = ora.year - t.year
        p = piu_mesi(t, n * 12)
        return p if p <= ora else piu_mesi(t, (n - 1) * 12)
    return t                                 # "ogni" che non conosciamo: una volta sola


def avvisati():
    try:
        with open(str(bacheca.CARTELLA / "avvisati.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def segna(d):
    p = bacheca.CARTELLA / "avvisati.json"
    tmp = str(p) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(tmp, str(p))


def da_avvisare(salvataggio, gia, ora):
    """[(stick, quando_e_scattato)] di chi non e' ancora stato avvisato."""
    fuori = []
    for m in salvataggio.get("miei") or []:
        rem = m.get("rem") or {}
        occ = occorrenza(rem.get("at"), rem.get("ogni"), ora)
        if occ is None:
            continue
        segno = occ.strftime(FORMATO)
        if gia.get(m.get("id")) == segno:
            continue
        fuori.append((m, segno))
    return fuori


def scritto(segno):
    """"2027-01-15T09:00" -> "15/01 alle 09:00", per leggerlo in un'email."""
    t = quando(segno)
    return t.strftime("%d/%m alle %H:%M") if t else segno


def messaggio(voci, dove=""):
    """Oggetto e corpo. Un'email sola anche se i promemoria sono tanti."""
    uno = len(voci) == 1
    oggetto = ("Promemoria: " + voci[0][0].get("k", "")) if uno \
        else "{} promemoria".format(len(voci))
    righe = []
    for m, segno in voci:
        righe.append("- {} ({})".format(m.get("k", ""), scritto(segno)))
        if m.get("t"):
            righe.append("  {}".format(m["t"]))
    corpo = ("Era l'ora di questo:" if uno else "Era l'ora di queste cose:")
    testo = corpo + "\n\n" + "\n".join(righe)
    if dove:
        testo += "\n\nLa bacheca: " + dove
    return oggetto, testo


def giro(manda=None, ora=None, dove=None):
    """Guarda la bacheca, manda un'email se c'e' da mandarla, segna.

    Torna sempre un riassunto, anche quando non fa niente: e' quello che
    l'automation si trova nei log.
    """
    manda = manda or resend.manda
    ora = ora or adesso()
    dove = dove if dove is not None else conf.valore("BACHECA_URL")
    _, salvataggio = bacheca.leggi()
    gia = avvisati()

    vivi = {m.get("id") for m in salvataggio.get("miei") or []}
    gia = {k: v for k, v in gia.items() if k in vivi}      # gli stick spariti escono

    voci = da_avvisare(salvataggio, gia, ora)
    if not voci:
        segna(gia)
        return {"mandati": 0, "motivo": "niente da avvisare"}

    voci.sort(key=lambda v: v[1])
    quanti = len(voci)
    voci = voci[:QUANTI]
    oggetto, testo = messaggio(voci, dove)
    idm = manda(oggetto, testo)
    for m, segno in voci:
        gia[m["id"]] = segno
    segna(gia)
    return {"mandati": len(voci), "in_coda": quanti - len(voci),
            "email": idm, "stick": [m.get("k") for m, _ in voci]}


# ---- l'avviso dei file nuovi in cartella ----
# Non e' un promemoria: non nasce da uno stick e non si ripete. Pero' usa la
# stessa posta, e lo stesso "una volta sola": una cartella di lavoro riceve
# file tutto il giorno, e un'email per file sarebbe peggio di nessuna email.

QUANDO_AVVISATO = "cartella-avvisata.json"


def _ultimo_avviso():
    try:
        with open(str(bacheca.CARTELLA / QUANDO_AVVISATO), encoding="utf-8") as f:
            return str(json.load(f).get("giorno") or "")
    except Exception:
        return ""


def _segna_avviso(giorno):
    p = bacheca.CARTELLA / QUANDO_AVVISATO
    tmp = str(p) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"giorno": giorno}, f)
    os.replace(tmp, str(p))


def nuovi_in_cartella(nomi, manda=None, ora=None, dove=None):
    """Un'email al giorno, se in cartella c'e' qualcosa che non hai visto.

    Dice i nomi e si ferma li': scegliere quali diventano stick e' una
    cosa che si fa guardando la bacheca, non rispondendo a un'email.
    """
    if not nomi:
        return False
    ora = ora or adesso()
    giorno = ora.strftime("%Y-%m-%d")
    if _ultimo_avviso() == giorno:
        return False                      # oggi gia' detto: basta cosi'
    manda = manda or resend.manda
    dove = dove if dove is not None else conf.valore("BACHECA_URL")
    uno = len(nomi) == 1
    oggetto = "Un file nuovo nella cartella" if uno \
        else "{} file nuovi nella cartella".format(len(nomi))
    testo = ("Questo e' arrivato:" if uno else "Questi sono arrivati:")
    testo += "\n\n" + "\n".join("- " + n for n in nomi[:QUANTI])
    if len(nomi) > QUANTI:
        testo += "\n- e altri {}".format(len(nomi) - QUANTI)
    testo += "\n\nScegli tu quali mettere in bacheca: Carica e riassumi, Da Box."
    if dove:
        testo += "\n\nLa bacheca: " + dove
    manda(oggetto, testo)
    _segna_avviso(giorno)
    return True
