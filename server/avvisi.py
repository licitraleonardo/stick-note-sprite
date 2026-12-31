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


def _segno(utente=None, spazio=""):
    """Dove sta scritto chi e' gia' stato avvisato, per questa bacheca.

    Una bacheca, un file, accanto a lei: due bacheche della stessa persona
    hanno stick diversi, e un file solo le farebbe avvisare a vicenda.
    """
    return os.path.join(str(bacheca.cartella_di(utente, spazio)), "avvisati.json")


def avvisati(utente=None, spazio=""):
    try:
        with open(_segno(utente, spazio), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def segna(d, utente=None, spazio=""):
    p = _segno(utente, spazio)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(tmp, p)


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
    """"2027-01-15T09:00" -> "15/01 at 09:00", per leggerlo in un'email.

    L'email e' in inglese, quindi anche l'ora: giorno e mese restano
    nell'ordine europeo perche' l'orario che la persona ha scritto nella
    bacheca e' quello, e riordinarlo per il lettore sbagliato confonde
    piu' di quanto aiuti.
    """
    t = quando(segno)
    return t.strftime("%d/%m at %H:%M") if t else segno


def messaggio(voci, dove=""):
    """Oggetto e corpo. Un'email sola anche se i promemoria sono tanti.

    In inglese, come l'app quando la apri la prima volta. Qui dentro non
    arriva la lingua di chi legge - il salvataggio non la porta - e
    un'email italiana a chi usa l'app in inglese e' peggio di una
    inglese a chi la usa in italiano, visto che l'inglese e' la lingua
    di partenza. L'avviso di spesa, che arriva a chi tiene la bacheca,
    resta in italiano: vedi allarme.py.
    """
    uno = len(voci) == 1
    oggetto = ("Reminder: " + voci[0][0].get("k", "")) if uno \
        else "{} reminders".format(len(voci))
    righe = []
    for m, segno in voci:
        righe.append("- {} ({})".format(m.get("k", ""), scritto(segno)))
        if m.get("t"):
            righe.append("  {}".format(m["t"]))
    corpo = ("This one was due:" if uno else "These were due:")
    testo = corpo + "\n\n" + "\n".join(righe)
    if dove:
        testo += "\n\nYour board: " + dove
    return oggetto, testo


def giro(manda=None, ora=None, dove=None, utente=None, spazio="", a=None):
    """Guarda una bacheca, manda un'email se c'e' da mandarla, segna.

    `utente` e `spazio` dicono quale bacheca; `a` a chi scrivere. Senza
    utente e' la bacheca di casa e l'email va dove dicono le impostazioni,
    che e' come questa funzione ha sempre lavorato.

    Torna sempre un riassunto, anche quando non fa niente: e' quello che
    l'automation si trova nei log.
    """
    manda = manda or resend.manda
    ora = ora or adesso()
    dove = dove if dove is not None else conf.valore("BACHECA_URL")
    _, salvataggio = bacheca.leggi(utente, spazio)
    gia = avvisati(utente, spazio)

    vivi = {m.get("id") for m in salvataggio.get("miei") or []}
    gia = {k: v for k, v in gia.items() if k in vivi}      # gli stick spariti escono

    voci = da_avvisare(salvataggio, gia, ora)
    if not voci:
        segna(gia, utente, spazio)
        return {"mandati": 0, "motivo": "niente da avvisare"}

    voci.sort(key=lambda v: v[1])
    quanti = len(voci)
    voci = voci[:QUANTI]
    oggetto, testo = messaggio(voci, dove)
    idm = manda(oggetto, testo, a=a) if a else manda(oggetto, testo)
    for m, segno in voci:
        gia[m["id"]] = segno
    segna(gia, utente, spazio)
    return {"mandati": len(voci), "in_coda": quanti - len(voci),
            "email": idm, "stick": [m.get("k") for m, _ in voci]}


def giro_di_tutti(manda=None, ora=None, dove=None):
    """Il giro su ogni bacheca: quella di casa, e quelle di chi si e' iscritto.

    Ognuno riceve i promemoria dei propri stick al proprio indirizzo. Chi
    non ha un'email - puo' capitare, WorkOS non la chiede sempre - viene
    saltato: meglio nessun avviso che l'avviso di uno mandato a un altro.

    Una bacheca che da' errore non ferma le altre: se Resend rifiuta un
    indirizzo, gli altri hanno diritto al loro promemoria lo stesso.
    """
    from . import bacheche, profilo

    fatti, saltati, guai = [], 0, []

    def prova(etichetta, **come):
        try:
            r = giro(manda=manda, ora=ora, dove=dove, **come)
            if r.get("mandati"):
                fatti.append({"chi": etichetta, "mandati": r["mandati"]})
        except Exception as e:                      # un indirizzo rifiutato, un disco pieno
            guai.append({"chi": etichetta, "perche": str(e)[:120]})

    prova("casa")                                   # l'email va dove dicono le impostazioni

    for utente, email in profilo.tutti():
        if not email:
            saltati += 1
            continue
        for b in bacheche.elenco(utente):
            prova(utente[:12], utente=utente, spazio=b.get("id") or "", a=email)

    return {"mandati": sum(f["mandati"] for f in fatti), "bacheche": fatti,
            "senza_email": saltati, "guai": guai}
