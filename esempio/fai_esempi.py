#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Scrive le tre bacheche d'esempio che vedono i giudici.

Tre mestieri diversi, perche' una bacheca sola non dice se lo strumento
serve solo a chi fa quel mestiere li': una studentessa di giurisprudenza
americana, chi scrive software, chi lavora in proprio.

Ognuna ha una vista "curata": non la griglia tutta uguale, ma uno o due
stick aperti e grandi - quello su cui stai lavorando adesso - e intorno
gli altri piccoli. E' la cosa che in una schermata sola spiega a cosa
serve una vista, e nelle bacheche di prima non si vedeva: erano tutte
lay.manual = false, cioe' tutti gli stick della stessa misura.

Niente nomi di persone, aziende, clienti o progetti veri: sono concetti
e mestieri, non casi reali.
"""
import io
import json
import pathlib

QUI = pathlib.Path(__file__).resolve().parent


def ids(prefisso, quanti):
    return [prefisso + str(i) for i in range(quanti)]


def stick(sid, grp, cat, titolo, testo, sezioni=None):
    # secs lo vuole lo schema anche vuoto: uno stick senza sezioni e' solo
    # titolo e testo, ma la chiave c'e' lo stesso.
    return {"id": sid, "grp": grp, "cat": cat, "k": titolo, "t": testo,
            "secs": sezioni or []}


def sez(titolo, corpo, stile=None):
    s = {"type": "text", "title": titolo, "body": corpo}
    if stile:
        s["stile"] = stile
    return s


def vista(vid, nome, gruppi, aperti=None, misure=None, posti=None, fissati=None):
    """Una vista. Con aperti/misure/posti diventa una vista disposta a mano."""
    # order non e' decorazione: con "mio" e order vuoto l'app torna
    # all'ordine alfabetico e le posizioni non le guarda nemmeno.
    lay = {"manual": bool(posti), "order": list(posti or []),
           "size": misure or {}, "open": aperti or []}
    if posti:
        lay["pos"] = posti
        lay["ord"] = "mio"
    if fissati:
        lay["pin"] = fissati
    return {"id": vid, "name": nome, "sel": ",".join(gruppi), "lay": lay,
            "flt": {"g": [], "c": [], "s": []}}


def bacheca(gruppi, categorie, miei, viste, attiva):
    return {"app": "stick-note", "versione": 7, "gruppi": gruppi,
            "categorie": categorie, "miei": miei, "immagini": {},
            "viste": viste, "vista": attiva}


# --------------------------------------------------------------- giurista
def giurista():
    """Secondo anno di legge negli Stati Uniti, in mezzo agli esami.

    I gruppi sono i corsi, le categorie il tipo di cosa (una regola, una
    scadenza, un dubbio da chiedere a ricevimento). La vista "Exam week"
    tiene aperto il ripasso grande e intorno le regole piccole.
    """
    g = {"civ": "gj1civpro", "tor": "gj1torts", "con": "gj1contracts",
         "evi": "gj1evidence", "adm": "gj1admin"}
    gruppi = [{"id": g["civ"], "name": "Civil Procedure"},
              {"id": g["tor"], "name": "Torts"},
              {"id": g["con"], "name": "Contracts"},
              {"id": g["evi"], "name": "Evidence"},
              {"id": g["adm"], "name": "Semester admin"}]
    c = {}
    categorie = []
    for grp, nome, colore, chiave in [
            (g["civ"], "Black letter", "#BFD8FF", "civ_rule"),
            (g["civ"], "Ask in office hours", "#FFE7A8", "civ_ask"),
            (g["tor"], "Elements", "#C9E9C2", "tor_el"),
            (g["tor"], "Hypos", "#FFD9BF", "tor_hyp"),
            (g["con"], "Rules", "#BFD8FF", "con_rule"),
            (g["con"], "Exceptions", "#E7CDF5", "con_exc"),
            (g["evi"], "Rules", "#BFD8FF", "evi_rule"),
            (g["evi"], "Exam notes", "#FFC4C4", "evi_ex"),
            (g["adm"], "Deadlines", "#FFC4C4", "adm_dl"),
            (g["adm"], "Reading", "#D9D9D9", "adm_read")]:
        cid = "uj1" + chiave
        c[chiave] = cid
        categorie.append({"id": cid, "grp": grp, "name": nome, "color": colore})

    m = []
    m.append(stick("mj1pjur", g["civ"], c["civ_rule"], "Personal jurisdiction",
                   "Minimum contacts, then fairness. Purposeful availment is the hinge.",
                   [sez("Two steps", "1. Contacts with the forum, purposefully made.\n"
                                     "2. Fair play and substantial justice.", "lista"),
                    sez("Watch for", "A single contact can be enough if the claim arises from it.")]))
    m.append(stick("mj1erie", g["civ"], c["civ_rule"], "Federal court, state law",
                   "Substance from the state, procedure from the federal rules. The hard part is telling which is which."))
    m.append(stick("mj1smj", g["civ"], c["civ_rule"], "Subject matter jurisdiction",
                   "Federal question or complete diversity over the amount. It cannot be waived - raise it any time.",
                   [sez("Diversity", "Complete: no plaintiff shares a state with any defendant.")]))
    m.append(stick("mj1join", g["civ"], c["civ_ask"], "Permissive joinder, same transaction?",
                   "Two accidents a week apart, same intersection. Same transaction or occurrence, or not? Ask."))
    m.append(stick("mj1negl", g["tor"], c["tor_el"], "Negligence: the four",
                   "Duty, breach, causation, damages. Miss one and there is no claim.",
                   [sez("Each one", "Duty: a standard of care owed.\n"
                                    "Breach: falling below it.\n"
                                    "Causation: actual and proximate.\n"
                                    "Damages: real harm, not just fright.", "lista")]))
    m.append(stick("mj1proxc", g["tor"], c["tor_el"], "Proximate cause",
                   "Foreseeability of the kind of harm, not of its extent. The thin skull rule lives here."))
    m.append(stick("mj1reasp", g["tor"], c["tor_el"], "The reasonable person",
                   "Objective. Physical disabilities count, a bad temper does not. Children get their own standard."))
    m.append(stick("mj1hypo1", g["tor"], c["tor_hyp"], "Hypo: the icy step",
                   "Shop owner salts at 7, it freezes again by 9, customer falls at 10. Breach? Depends on what a reasonable owner does about refreezing."))
    m.append(stick("mj1consid", g["con"], c["con_rule"], "Consideration",
                   "A bargained-for exchange. Past consideration is not consideration, and neither is a gift dressed as a deal."))
    m.append(stick("mj1sof", g["con"], c["con_rule"], "Statute of frauds",
                   "Land, a year, goods over the threshold, surety, marriage. In writing, signed by the one you are suing.",
                   [sez("The list", "Marriage\nYear\nLand\nExecutor\nGoods over the line\nSurety", "lista")]))
    m.append(stick("mj1promis", g["con"], c["con_exc"], "Promissory estoppel",
                   "No consideration, but reliance that was reasonable and foreseeable, and injustice otherwise. The fallback when the bargain fails."))
    m.append(stick("mj1parol", g["con"], c["con_exc"], "Parol evidence",
                   "A fully integrated writing shuts out earlier talk. It does not shut out fraud, or a condition precedent."))
    m.append(stick("mj1hears", g["evi"], c["evi_rule"], "Hearsay",
                   "An out-of-court statement offered for its truth. If it is offered for something else, it is not hearsay at all.",
                   [sez("Not for its truth", "Effect on the listener\nNotice\nVerbal acts\nState of mind", "lista")]))
    m.append(stick("mj1excit", g["evi"], c["evi_rule"], "Excited utterance",
                   "Startling event, statement made while still under the stress of it. The gap in time is where the fight is."))
    m.append(stick("mj1char", g["evi"], c["evi_rule"], "Character evidence",
                   "Not to show someone acted in character. Allowed for motive, intent, absence of mistake - and the defendant can open the door."))
    m.append(stick("mj1exam", g["evi"], c["evi_ex"], "Exam pass: the order",
                   "Relevance, then hearsay, then character, then privilege. Going in order is worth more than knowing one rule well.",
                   [sez("On the page", "Say the rule. Apply it to these facts. Say what the other side argues. Pick one.", "lista"),
                    sez("Timing", "Fifteen minutes an essay. Leave the last five to write the conclusion you already decided.")]))
    m.append(stick("mj1memo", g["adm"], c["adm_dl"], "Legal writing memo",
                   "Draft to the writing centre by Thursday, final the week after. The draft is the part that gets graded in the end."))
    m.append(stick("mj1outl", g["adm"], c["adm_dl"], "Outlines done by reading week",
                   "One per course, built from the syllabus and not from the casebook. The casebook is for the gaps."))
    m.append(stick("mj1read", g["adm"], c["adm_read"], "Reading this week",
                   "Civ pro to the end of joinder, torts the duty chapter, contracts the parol evidence cases."))
    m.append(stick("mj1office", g["adm"], c["adm_read"], "Office hours",
                   "Tuesday afternoon for civ pro, Friday morning for torts. Bring the joinder question written down."))

    tutte = vista("vj1all", "Everything", list(g.values()))
    esame = vista("vj1exam", "Exam week", [g["evi"], g["tor"]],
                  aperti=["mj1exam", "mj1negl"],
                  misure={"mj1exam": {"w": 0.5, "h": 420}, "mj1negl": {"w": 0.33, "h": 300}},
                  posti={"mj1exam": {"c": 0, "r": 0}, "mj1negl": {"c": 3, "r": 0},
                         "mj1hears": {"c": 5, "r": 0}, "mj1excit": {"c": 5, "r": 20},
                         "mj1char": {"c": 3, "r": 50}, "mj1proxc": {"c": 4, "r": 50},
                         "mj1reasp": {"c": 5, "r": 50}, "mj1hypo1": {"c": 0, "r": 70}},
                  fissati=["mj1exam"])
    scad = vista("vj1due", "Due soon", [g["adm"], g["con"]])
    return bacheca(gruppi, categorie, m, [tutte, esame, scad], "vj1exam")


# -------------------------------------------------------------- sviluppo
def sviluppo():
    """Chi scrive software, in mezzo a un rilascio.

    La vista "Shipping today" tiene aperto il giro del rilascio e intorno
    le cose che si controllano mentre esce: i numeri, il rollback, il
    debito che si e' deciso di tenere.
    """
    g = {"rel": "gd1release", "bug": "gd1bugs", "arc": "gd1arch",
         "deb": "gd1debt", "imp": "gd1learn"}
    gruppi = [{"id": g["rel"], "name": "This release"},
              {"id": g["bug"], "name": "Bugs"},
              {"id": g["arc"], "name": "Decisions"},
              {"id": g["deb"], "name": "Debt we chose"},
              {"id": g["imp"], "name": "Things I learned"}]
    c = {}
    categorie = []
    for grp, nome, colore, chiave in [
            (g["rel"], "Checklist", "#C9E9C2", "rel_ck"),
            (g["rel"], "Numbers to watch", "#BFD8FF", "rel_num"),
            (g["bug"], "Open", "#FFC4C4", "bug_open"),
            (g["bug"], "Cannot reproduce", "#D9D9D9", "bug_nr"),
            (g["arc"], "Decided", "#E7CDF5", "arc_yes"),
            (g["arc"], "Still open", "#FFE7A8", "arc_open"),
            (g["deb"], "On purpose", "#FFD9BF", "deb_ok"),
            (g["imp"], "Notes", "#BFD8FF", "imp_note")]:
        cid = "ud1" + chiave
        c[chiave] = cid
        categorie.append({"id": cid, "grp": grp, "name": nome, "color": colore})

    m = []
    m.append(stick("md1ship", g["rel"], c["rel_ck"], "Shipping checklist",
                   "The order matters: migration first and reversible, then the code, then the flag.",
                   [sez("In order", "1. Migration, additive only.\n"
                                    "2. Deploy the code that reads both shapes.\n"
                                    "3. Turn the flag on for a tenth of traffic.\n"
                                    "4. Watch the error rate for ten minutes.\n"
                                    "5. All of it, or roll the flag back.", "lista"),
                    sez("Rollback", "The flag, not the deploy. The deploy is safe because the code reads both shapes.")]))
    m.append(stick("md1numbers", g["rel"], c["rel_num"], "What to watch",
                   "Error rate, p95 on the two endpoints that changed, and the queue depth. Everything else can wait until tomorrow.",
                   [sez("Thresholds", "Errors above a tenth of a percent: stop.\n"
                                      "p95 over 400 ms on the write path: stop.\n"
                                      "Queue growing for five minutes straight: stop.", "lista")]))
    m.append(stick("md1flag", g["rel"], c["rel_ck"], "The flag outlives the release",
                   "Delete it in the next cycle, with a note of the date. A flag nobody removes becomes a branch nobody tests."))
    m.append(stick("md1notes", g["rel"], c["rel_ck"], "Release notes",
                   "Two lines for the users, one for us: what changed, what to do if it looks wrong."))
    m.append(stick("md1race", g["bug"], c["bug_open"], "Double write on retry",
                   "The client retries and the handler is not idempotent, so a slow network makes two rows.",
                   [sez("Fix", "An idempotency key from the client, kept for a day."),
                    sez("Until then", "A unique index on the natural key: it turns a duplicate into an error we can see.")]))
    m.append(stick("md1leak", g["bug"], c["bug_open"], "Memory climbs over a week",
                   "Flat for a day, then up. Something holds a reference per request - probably the cache without a bound."))
    m.append(stick("md1nr", g["bug"], c["bug_nr"], "Timeout nobody can reproduce",
                   "Three reports, all on the same old client version, none reproducible here. Waiting for one with the request id."))
    m.append(stick("md1queue", g["arc"], c["arc_yes"], "A queue, not a cron",
                   "The job needs to survive a restart and run once. A cron re-runs on overlap, a queue does not.",
                   [sez("Why", "Retries with a dead letter beat a cron that silently skipped a night.")]))
    m.append(stick("md1state", g["arc"], c["arc_yes"], "State on disk, not in memory",
                   "The process restarts whenever the platform wants. Anything in memory is a bug that waits for a bad day."))
    m.append(stick("md1open", g["arc"], c["arc_open"], "One service or two?",
                   "Splitting the reader from the writer buys a cheap scale-out and costs a deploy to keep in step. Not yet."))
    m.append(stick("md1debt1", g["deb"], c["deb_ok"], "No pagination on the admin list",
                   "Fine while there are a few hundred rows. The day it is slow, that is the signal, not a surprise."))
    m.append(stick("md1debt2", g["deb"], c["deb_ok"], "Tests hit the real database",
                   "Slower, but they catch the migrations. Keep it until the suite goes over two minutes."))
    m.append(stick("md1learn1", g["imp"], c["imp_note"], "Reversible beats careful",
                   "The additive migration shipped on a Friday and nobody held their breath. The careful one did not ship at all."))
    m.append(stick("md1learn2", g["imp"], c["imp_note"], "The log that says what, not that",
                   "\"Saving\" tells me nothing at three in the morning. The id, the shape, the branch taken - that tells me where to look."))
    m.append(stick("md1learn3", g["imp"], c["imp_note"], "Read the thing before mocking it",
                   "Two days on a mocked client that behaved nothing like the real one. The real one answered in twenty minutes."))
    m.append(stick("md1learn4", g["imp"], c["imp_note"], "A green test that checks nothing",
                   "It looked for a string that is always in the page. It passed for weeks and covered nothing."))

    tutte = vista("vd1all", "Everything", list(g.values()))
    oggi = vista("vd1ship", "Shipping today", [g["rel"], g["bug"]],
                 aperti=["md1ship", "md1numbers"],
                 misure={"md1ship": {"w": 0.5, "h": 460}, "md1numbers": {"w": 0.33, "h": 340}},
                 posti={"md1ship": {"c": 0, "r": 0}, "md1numbers": {"c": 3, "r": 0},
                        "md1race": {"c": 5, "r": 0}, "md1flag": {"c": 5, "r": 20},
                        "md1leak": {"c": 3, "r": 58}, "md1notes": {"c": 4, "r": 58},
                        "md1nr": {"c": 5, "r": 58}},
                 fissati=["md1ship"])
    teste = vista("vd1think", "Decisions and debt", [g["arc"], g["deb"], g["imp"]])
    return bacheca(gruppi, categorie, m, [tutte, oggi, teste], "vd1ship")


# ---------------------------------------------------------- professionista
def professionista():
    """Chi lavora in proprio: i clienti, i soldi, le scadenze che non aspettano.

    La vista "This week" tiene aperto il preventivo su cui sta lavorando e
    intorno le scadenze piccole, cosi' si vede in una schermata cosa
    succede e cosa scade.
    """
    g = {"job": "gf1jobs", "mon": "gf1money", "adm": "gf1admin",
         "tem": "gf1templates", "lea": "gf1leads"}
    gruppi = [{"id": g["job"], "name": "Work in progress"},
              {"id": g["mon"], "name": "Money"},
              {"id": g["adm"], "name": "Paperwork"},
              {"id": g["tem"], "name": "Reusable"},
              {"id": g["lea"], "name": "Enquiries"}]
    c = {}
    categorie = []
    for grp, nome, colore, chiave in [
            (g["job"], "Doing", "#C9E9C2", "job_do"),
            (g["job"], "Waiting on them", "#FFE7A8", "job_wait"),
            (g["mon"], "Sent", "#BFD8FF", "mon_sent"),
            (g["mon"], "Chase", "#FFC4C4", "mon_chase"),
            (g["adm"], "Deadlines", "#FFC4C4", "adm_dl"),
            (g["adm"], "Yearly", "#D9D9D9", "adm_year"),
            (g["tem"], "Text I reuse", "#E7CDF5", "tem_txt"),
            (g["lea"], "To answer", "#FFD9BF", "lea_ans")]:
        cid = "uf1" + chiave
        c[chiave] = cid
        categorie.append({"id": cid, "grp": grp, "name": nome, "color": colore})

    m = []
    m.append(stick("mf1quote", g["job"], c["job_do"], "Quote for the shop refit",
                   "Three rooms, two weeks of work, materials on them. Send it before Friday or they go to someone else.",
                   [sez("Lines", "Survey and drawings: a day.\n"
                                 "The work itself: eight days.\n"
                                 "Making good and cleaning: a day.\n"
                                 "Their materials, my tools.", "lista"),
                    sez("Terms", "A third up front, a third at the halfway point, the rest on handover. Thirty days to pay."),
                    sez("What is not in it", "Anything behind the walls. If it is rotten, it is a new quote.")]))
    m.append(stick("mf1onsite", g["job"], c["job_do"], "On site Tuesday and Wednesday",
                   "Two days, no calls. Take the measurements for the next quote while there."))
    m.append(stick("mf1wait1", g["job"], c["job_wait"], "Waiting on the floor plan",
                   "Asked twice. One more reminder, then the start date moves and I say so in writing."))
    m.append(stick("mf1wait2", g["job"], c["job_wait"], "Waiting on the deposit",
                   "Nothing starts before it lands. Said once, kindly, in the quote."))
    m.append(stick("mf1inv1", g["mon"], c["mon_sent"], "Invoice sent, 30 days",
                   "Goes overdue in the middle of next month. Diary it the day it does, not the week after."))
    m.append(stick("mf1chase", g["mon"], c["mon_chase"], "Overdue by three weeks",
                   "Second reminder sent. The third one says interest and a stop on new work, and it has to be true.",
                   [sez("The line", "A short message, the invoice number, the date it was due, and what happens next. No apology.")]))
    m.append(stick("mf1vat", g["mon"], c["mon_sent"], "Put the tax aside the same day",
                   "A share of every payment into the other account, the day it arrives. The quarter stops being a surprise."))
    m.append(stick("mf1rate", g["mon"], c["mon_sent"], "The day rate, and when it changes",
                   "Written down so I stop recalculating it in my head. Review it in January, not in the middle of a job."))
    m.append(stick("mf1dl1", g["adm"], c["adm_dl"], "Quarterly return",
                   "Due the end of next month. The numbers come from the account, not from memory."))
    m.append(stick("mf1dl2", g["adm"], c["adm_dl"], "Insurance renewal",
                   "Renews automatically. Check the cover still matches the work I actually do now."))
    m.append(stick("mf1year", g["adm"], c["adm_year"], "Yearly, in one place",
                   "The annual return, the insurance, the two certificates that expire. Same month every year.",
                   [sez("Order", "Certificates first: without them the insurance questions change.", "lista")]))
    m.append(stick("mf1tem1", g["tem"], c["tem_txt"], "The quote email",
                   "Three lines: what is in it, what is not, and when it expires. Fourteen days, or prices move."))
    m.append(stick("mf1tem2", g["tem"], c["tem_txt"], "The no, politely",
                   "Not for me, here is why in one line, and here is someone it might suit. Keeps the next enquiry coming."))
    m.append(stick("mf1tem3", g["tem"], c["tem_txt"], "Handover note",
                   "What was done, what to watch in the first month, who to call. One page, left on the table."))
    m.append(stick("mf1lead1", g["lea"], c["lea_ans"], "Enquiry from the second floor job",
                   "Sounds small and urgent, which usually means neither. Ask for photos before quoting."))
    m.append(stick("mf1lead2", g["lea"], c["lea_ans"], "Repeat client, bigger job",
                   "Worth saying yes to. Needs the month after next, which means the quote has to say so."))

    tutte = vista("vf1all", "Everything", list(g.values()))
    sett = vista("vf1week", "This week", [g["job"], g["mon"], g["adm"]],
                 aperti=["mf1quote"],
                 misure={"mf1quote": {"w": 0.5, "h": 500}},
                 posti={"mf1quote": {"c": 0, "r": 0}, "mf1chase": {"c": 3, "r": 0},
                        "mf1dl1": {"c": 4, "r": 0}, "mf1dl2": {"c": 5, "r": 0},
                        "mf1wait1": {"c": 3, "r": 20}, "mf1wait2": {"c": 4, "r": 20},
                        "mf1onsite": {"c": 5, "r": 20}, "mf1inv1": {"c": 3, "r": 40},
                        "mf1vat": {"c": 4, "r": 40}},
                 fissati=["mf1quote"])
    riuso = vista("vf1reuse", "Reusable", [g["tem"], g["lea"]])
    return bacheca(gruppi, categorie, m, [tutte, sett, riuso], "vf1week")


TUTTE = [("giurista", giurista), ("sviluppo", sviluppo), ("professionista", professionista)]


def main():
    for nome, fai in TUTTE:
        dove = QUI / (nome + ".json")
        io.open(dove, "w", encoding="utf-8", newline="\n").write(
            json.dumps(fai(), ensure_ascii=False, indent=1) + "\n")
        d = fai()
        print("{}: {} stick, {} gruppi, viste {}".format(
            nome, len(d["miei"]), len(d["gruppi"]),
            [v["name"] for v in d["viste"]]))


if __name__ == "__main__":
    main()
