# La consegna: tutto il testo, pronto da incollare

Il modulo è un Google Form, linkato da <https://fly.io/hackmas> sotto «How to
submit»:

<https://docs.google.com/forms/d/e/1FAIpQLSfyfa0GMCBakU0rt54H54aFKYaVroS7R0yL96fNtbItREuRxg/viewform>

**Mandato il 31 dicembre 2026.** Il modulo ha risposto «la tua risposta è
stata registrata»; la scadenza era le 23:59 PST del 1 gennaio, cioè le 9:00
italiane del 2. I vincitori li annunciano per email fra il 4 e il 7 gennaio:
**fino ad allora lo Sprite resta acceso e sticknote.fyi non si tocca**, perché
la demo è uno dei tre link che i giudici hanno in mano.

---

## I link

| Cosa | Dove |
|---|---|
| Demo | <https://sticknote.fyi> |
| Da guardare senza iscriversi | <https://sticknote.fyi/esempio> |
| Codice | <https://github.com/licitraleonardo/stick-note-sprite> |
| La bacheca che riusa (MIT, mia, di prima) | <https://github.com/licitraleonardo/stick-note> |
| Il post, col video dentro | <https://www.linkedin.com/feed/update/urn:li:activity:7544445032855162880/> |

---

## Il modulo, campo per campo

**Your name** → Leonardo Licitra

**Email address** → quella con cui vuoi essere contattato

**The email on your Fly.io account, if it's different** → compila solo se è
un'altra

**What is your agent called?**

> Stick Note

**What does your agent do? A sentence or two is perfect.**

> Stick Note is a sticky-note board in a single HTML file. During Hack-mas I
> gave it an agent that lives on a Fly Sprite: it reads the files you drop in
> Box, writes down what you say through Deepgram, searches the board by meaning
> with Pinecone, mails you when something is due, and lays out a view from the
> notes you already have. Five Sprites connectors, one disk, no servers of my
> own.

**Which Sprites connector (or connectors) did you use?**

> Five: Box (the folder it reads), Deepgram (voice to text), Anthropic (the
> model, through a Custom API connector), Pinecone (search by meaning) and
> Resend (the reminder emails). None of those keys is on the Sprite — the
> connectors hold them and the gateway attaches them on the way out. WorkOS is
> at the door, as the sign-in.

**Link to your code (public github repo)**

> https://github.com/licitraleonardo/stick-note-sprite

**Link to your demo (tell your agent to make the url public)**

> https://sticknote.fyi

**Link to your post** → https://www.linkedin.com/feed/update/urn:li:activity:7544445032855162880/

(pubblicato il 31 dicembre, Fly.io taggata e invitata come collaboratrice; il
video si apre e parte anche senza account LinkedIn, provato)

**Is there anything else you'd like the judges to know?**

> Two things. First, you can see it without signing up: sticknote.fyi/esempio,
> /esempio/sviluppo and /esempio/professionista are three boards someone has
> already arranged, no account and nothing to spend. Signing in with Google
> gives you a board of your own, and the first thing it does is ask what you
> will use it for and lay out the first one for you.
>
> Second, the reuse is declared, not hidden. The board itself is my own earlier
> project — MIT, public, and included here as a git submodule rather than
> copied. Commit `1566683` of 24 December 2026 is the last one written before
> Hack-mas: everything up to there is pre-existing work, and everything in this
> repository, plus every commit in the submodule after that line, was written
> during the event.

---

## Se chiedono "cosa fa di diverso"

> The board is old work of mine and stayed a single HTML file: no framework, no
> build, no database, and it still works offline. What Hack-mas added is
> everything it could not do by itself — read, listen, remember and arrange.
>
> The agent I like best is the one that writes nothing. Ask it for "everything
> for Thursday's exam" and it picks the few notes that matter out of the ones
> you have, opens the hardest one large and arranges the rest around it. It can
> only name notes that already exist, and the sizes and places are computed on
> the server — so the worst it can do is an ugly view, one click from the bin.

---

## Il post, per LinkedIn e X

> For #Hackmas I gave my sticky-note board an agent that lives on a @flydotio
> Sprite.
>
> It starts empty: you say what the board is for, and it lays out the first one.
> Then drop a PDF in Box or say a sentence out loud, and the board fills up
> while you are somewhere else. Ask it for "everything for Thursday's exam" and
> it sets up the view for you — out of the notes you already have.
>
> Five connectors, one disk, no servers of mine.
>
> sticknote.fyi

Su LinkedIn in italiano, se preferisci, ma **@flydotio deve esserci**: lo chiede
il regolamento, e il modulo vuole il link a quel post.

---

## Prima di premere invio (fatto)

- [x] Il video è caricato e si apre **senza fare l'accesso**: sta dentro il
      post di LinkedIn, provato da un browser senza sessione.
- [ ] <https://sticknote.fyi> risponde, e anche le tre bacheche d'esempio.
- [ ] Il repo è pubblico e il README si legge dalla prima riga.
- [ ] Nessuna chiave, nessun token, nessuna email nei file del repo.
- [x] Il post è pubblicato e taggato @flydotio.
- [ ] Hai sotto mano l'email dell'account Fly, se è diversa dalla tua solita.
