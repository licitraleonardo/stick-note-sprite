# Stick Note Sprite

An agent that lives on a [Fly.io Sprite](https://docs.fly.io/sprites/), reads the
files you drop in a Box folder, and fills a sticky-note board with what it found —
while you are not there. Then it emails you when something is due, and lets you
search the board by meaning instead of by spelling.

Built for **Hack-mas 2026** (26 December – 1 January).

Live at **<https://sticknote.fyi>**, which forwards to the Sprite's own address
below — Sprites have no custom domains, so the short name is a redirect and the
bar then shows where you really are.

**See it without signing up** — three boards, three jobs, no account and nothing
to spend:

- <https://sticknote.fyi/esempio> — a US law student in exam week
- <https://sticknote.fyi/esempio/sviluppo> — a developer mid-release
- <https://sticknote.fyi/esempio/professionista> — someone working for themselves

Each one opens on a hand-arranged view: the note you are working on large and
open, the rest small around it. Everything that works without a server works
there - write a note, change it, drag it, make a view. The agent does not: that
part runs on your own board, and the button says so.

## What is new here, and what is not

Everything in this repository was written during Hack-mas: the agent, the Sprite
setup, the connectors, the board-on-the-server, the sync, the reminder emails and
the semantic search.

The board itself is **not** new. It is my own earlier project,
[stick-note](https://github.com/licitraleonardo/stick-note) (MIT), a sticky-note
board in a single HTML file, included here as a git submodule.

**Where the line is.** Commit
[`1566683`](https://github.com/licitraleonardo/stick-note/commit/1566683) of
24 December 2026 is the last one written before Hack-mas started. Everything in
that repository up to that commit is pre-existing work of mine; everything after
it was written during the week and carries Hack-mas dates — you can read the
whole history, both repositories are public.

The submodule is pinned to a commit *after* that line, because two of this
week's features needed the board to grow a little: a bell on each note (set a
date, repeat it or not) and a link back to the file a note came from. Those
commits are small, dated during the hackathon, and sit in the public history of
the other repository where anyone can check them.

`costruisci.py` takes that single HTML file and injects `web/sincronizza.js`
into it. Think of the board as the UI dependency of this project, like any other
library — one I happen to have written first.

## How it works

```
Box folder  ──connector──┐
Deepgram    ──connector──┤
Anthropic   ──connector──┤      no API key ever reaches the Sprite:
Resend      ──connector──┤      the gateway attaches the credentials
Pinecone    ──connector──┘

        ┌──────────── Sprite ────────────┐
        │ FastAPI on a public URL        │
        │   GET  /api/bacheca            │
        │   POST /api/bacheca            │
        │   POST /api/giro               │
        │ durable disk: the board itself │
        └────────────────────────────────┘
                     ▲
        the board, served from GitHub Pages
```

1. You drop a PDF, a photo or a voice note in a Box folder.
2. On the board you open **Upload and summarize → From Box**: the folder, one
   file per row, with the ones already read marked as such.
3. You tick what you want. Only the identifiers travel from your browser — the
   bytes go from Box to the Sprite, which has them closer anyway.
4. Those files go through an LLM graph that turns documents into grouped sticky
   notes, and land on your board.
5. If a note has a date on it, you get one email when that moment arrives — once,
   not every quarter of an hour.
6. You can search the board for "money to pay" and find the note that only says
   "deadline".

**The agent that reads instead of writing.** Everything above makes notes. One
does the opposite: in the views panel, next to **+ New view**, *Ask the agent*
takes a sentence - "everything for Thursday's exam" - and sets up a view out of
the notes you already have. Eight out of ninety, two of them open and large, the
rest arranged around them, under a name it picks. It can only name notes that
exist; the sizes and the places are computed on the server, the same way every
time, so nothing ever lands on top of anything else. If the result is wrong you
have an ugly view, not damaged data, and the bin is one click away.

**Why you pick, and the agent does not.** It used to read the whole folder on a
schedule and write the notes by itself. It worked. But a work folder holds files
you want on your board and files you do not, and an agent that takes all of them
has decided for you — and undoing that is your afternoon, not its. The agent is
good at reading a folder and at turning a messy PDF into five notes you would
have written yourself. Choosing which files deserve that is not a step worth
automating away.

Everything is in the language of the files, not of the interface: drop English
notes in the folder and you get English sticky notes, groups and view names. A
small deterministic detector decides, before the model is asked — guessing it was
the kind of thing the model got right four times out of five.

## Accounts

Sign-in is WorkOS. One account can hold **several boards** — work, home, a
course — kept properly apart: separate files, separate revisions, separate keys
in the browser. The first one never moves, so nobody who already had a board
gets migrated anywhere.

You can sign out from the menu, and close the account from the same place: that
takes everything away — boards, images, session — and says so before it does it.

**Your Box, or the demo's.** A Sprites connector belongs to the Fly
organization, not to whoever signed in — the CLI says so plainly: connectors
are set up "from the dashboard", with a `setup_url` "for a person". So the
connector alone would have everyone reading the same folder: the owner's.

So there are two roads to Box, and `box.Via` says which one a call is taking:

- **the connector**, for the demo folder of invented documents. No credential
  on the Sprite, nothing to steal, nothing to rotate — and it is the Sprites
  connector this entry is built on.
- **your own Box**, through *Connect your Box* in the menu: plain OAuth 2.0,
  done by the app. From then on *From Box* shows **your** folder, and the
  "already read" marks are yours.

Tokens live next to your board, encrypted. That is not a vault — anyone inside
the Sprite finds the key too — but they do not sit in the clear in a backup or
a disk image. Box rotates the refresh token on every renewal, so it gets
rewritten; otherwise you would find yourself disconnected without having done
anything.

**Reminders go to whoever wrote them.** The email address comes from WorkOS at
sign-in and is kept beside the board, so closing the account takes it along.
One caveat that is configuration, not code: with Resend's shared
`onboarding@resend.dev` sender, mail only reaches the Resend account owner. A
verified domain is what makes reminders actually reach other people.

**The board mails itself a copy.** One attachment a day, at 04:00 UTC, through
the same Resend connector the reminders use. The Sprite's disk survives sleep
and wake, but it is one disk with no snapshot — and until now the only other
copy was whatever sat in a browser. Only the home board: the boards of people
who sign up are theirs, and mailing them to whoever hosts is not something
anyone asked for. If a day's copy does not arrive, that is the signal.

**Usage, not tries.** There used to be a per-person allowance — three files,
ten notes a day. It was the brake of a demo with no sign-in. Now the brake is a
spending cap, one, and *Usage* in the menu shows it coming: what today cost,
how much of it is yours, and the last two weeks as bars.

## Connectors, and one thing worth knowing

Five connectors are wired: **Box** (the folder it reads), **Deepgram** (voice
notes), **Anthropic** (the model), **Resend** (the reminder emails) and
**Pinecone** (the search).

Pinecone is used for *inference*, not as a vector database, and not by choice:
the Sprites connector forwards `api.pinecone.io` only. Embeddings (`/embed`) and
reranking (`/rerank`) go through; every data-plane call — `/vectors/upsert`,
`/query`, `/records/.../upsert`, even `DELETE /indexes/{name}` — comes back
`403 endpoint is not supported by the Pinecone connector`, because the vectors
of an index live on a per-index host the connector does not reach.

**Box comes in two ways, and both of them work.** The connector above is the
Sprite's own: it reads the host's folder, needs nothing from the visitor, and is
what the example board was built from. The other one is *your* Box — sign in with
Box, and the agent reads your folder instead, the tokens kept encrypted beside
your board.

That second one spent a day switched off, and the reason is worth writing down.
Box's developer console refuses to save a redirect URI on an account without a
developer plan, and refuses it *in silence*: the field accepts the address, Save
lights up, Save succeeds, and after a reload the address is gone. So the round
trip ended on `redirect_uri_mismatch` after the visitor had pressed a button of
ours. The fix costs nothing — a Box *developer account* is free, which the word
"plan" hides well. Register the address there, turn `BOX_PER_UTENTE` on, and the
menu entry appears. The consent screen asks to read and download; the app is
registered as a *User* app, so, in Box's own words, data stays in each user's Box
account.

Turning it on changed who sees what, and that part matters more than the switch.
The connector's folder is not a demo folder: it is the host's own folder, on the
host's own Box. While there was no way to connect your own, showing it to whoever
signed up was the least bad option. Now there is one, so the folder is closed:
sign in, open *Upload and summarize*, and where the *From Box* chip used to sit
you get **Connect your Box** instead. The id of a file you were never shown
doesn't help either — the download refuses the same way the listing does.

There is a second Sprite, and it only points here. This one is called
`sticknote` because the first one was called `bacheca` — Italian for board —
from before the project had an English name, and a Sprite's name is its
address: no rename, only `fly sprites fork --name`. The old address was a 301,
which browsers keep, so anyone who had been there still arrives at the old
Sprite without asking the registrar again. Switching it off would hand them an
error; leaving it running would hand them a second live copy whose data drifts
from this one, which is worse because nobody notices. So it stays up with
`TRASLOCATO_A` set and does nothing but 307 everything here — path and query
intact, and not a 301, since one of those is what caused this.

One thing OAuth cannot do, and a smaller thing that stands in for it: there is
no way to point Box at an account. The consent is given by whoever the browser
happens to be signed in as — which, the first time I tried it here, was the
developer account rather than mine. Three parameters that work elsewhere —
`prompt=login`, `max_age=0`, `prompt=select_account` — are all ignored while a
Box session is open. `prompt=login` looked like it worked once; the login screen
had appeared because at that moment there was no Box session at all, which is
when Box asks anyway. To change account you sign out of Box and press again.

So the check happens after instead. The server asks `/2.0/users/me` who
authorised. When it is the address you signed in with, the menu still reads
*Box connected* and says nothing; when it is not, it reads *Box: <that
address>*. And the menu's first entry is your own name, which opens a card with
your picture and address, because the question "which account am I even in as?"
turned out to have no answer anywhere on screen.

So the vectors sit on the Sprite's own disk, and search runs in two stages:
cosine picks a wide shortlist locally, then Pinecone's reranker reads query and
note together and puts them in order. That second stage is the one that finds
"deadline" when you asked for "money to pay" — and it is a better ranking than
plain vector distance would give, so the constraint cost less than it first
looked.

## What the demo counts

While the demo is public it helps to know whether anyone is actually using it,
and which parts. One line per request goes to a file on the Sprite's disk: the
route with identifiers stripped out, the method, the status, how long it took,
and the WorkOS user id, which is already a pseudonym and is there so that three
requests from one person count as one person. `GET /api/metriche`, behind the
house token, adds it up per day.

What stays out is not what was hard to collect: no note text, no agent prompts,
no file names, no email addresses, no query strings (board ids live there), no
request bodies, no IP addresses. `server/conta.py` says so in its own words, and
it is in this repo like everything else — counting that has to hide is counting
that shouldn't happen. The numbers themselves never leave the Sprite, and a day
older than two weeks deletes itself.

## Status

Work in progress — the hackathon is still running.

## Licence

MIT, like the board it builds on.
