# Stick Note Sprite

An agent that lives on a [Fly.io Sprite](https://docs.fly.io/sprites/), reads the
files you drop in a Box folder, and fills a sticky-note board with what it found —
while you are not there. Then it emails you when something is due, and lets you
search the board by meaning instead of by spelling.

Built for **Hack-mas 2026** (26 December – 1 January).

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

**Boards are per account; the Box folder is not.** The connector belongs to the
Sprite, not to whoever signed in, so everyone who opens this deployment reads
the *same* folder — the owner's. That is fine for a demo built on a folder of
invented documents, and it is how you can try "From Box" without plugging in a
Box account of your own. It is not how you would run this for real: there, each
account would bring its own connector. Worth knowing before you drop anything
private in that folder.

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

So the vectors sit on the Sprite's own disk, and search runs in two stages:
cosine picks a wide shortlist locally, then Pinecone's reranker reads query and
note together and puts them in order. That second stage is the one that finds
"deadline" when you asked for "money to pay" — and it is a better ranking than
plain vector distance would give, so the constraint cost less than it first
looked.

## Status

Work in progress — the hackathon is still running.

## Licence

MIT, like the board it builds on.
