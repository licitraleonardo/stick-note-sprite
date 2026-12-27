# Stick Note Sprite

An agent that lives on a [Fly.io Sprite](https://docs.fly.io/sprites/), reads the
files you drop in a Box folder, and fills a sticky-note board with what it found —
while you are not there.

Built for **Hack-mas 2026** (26 December – 1 January).

## What is new here, and what is not

Everything in this repository was written during Hack-mas: the agent, the Sprite
setup, the connectors, the board-on-the-server and the sync.

The board itself is **not** new. It is my own earlier project,
[stick-note](https://github.com/licitraleonardo/stick-note) (MIT), a sticky-note
board in a single HTML file. It is included here as a git submodule **pinned to
the commit of 24 December 2026**, before the hackathon started — the pin is the
disclosure: nothing in it was touched during the week. `costruisci.py` takes that
file as it is and injects `web/sincronizza.js` into it.

Think of it as the UI dependency of this project, like any other library.

## How it works

```
Box folder  ──connector──┐
Deepgram    ──connector──┤      no API key ever reaches the Sprite:
Anthropic   ──connector──┘      the gateway attaches the credentials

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
2. The agent wakes on a schedule, picks up what it has not seen yet, and runs it
   through an LLM graph that turns documents into grouped sticky notes.
3. It writes them into the board stored on the Sprite's durable disk.
4. Next time you open the board, they are there.

## Status

Work in progress — the hackathon is still running.

## Licence

MIT, like the board it builds on.
