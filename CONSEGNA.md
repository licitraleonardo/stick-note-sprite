# La consegna: tutto il testo, pronto da incollare

Il modulo sta su <https://fly.io/hackmas>. **Una sola iscrizione**, entro la
mezzanotte PST del 1 gennaio — in Italia, **le 9:00 del 2 gennaio**. Qui sotto
c'è tutto quello che chiede, scritto. Da aggiungere a mano solo il link al
video, quando c'è.

---

## I link

| Cosa | Dove |
|---|---|
| Demo | <https://sticknote.fyi> |
| Da guardare senza iscriversi | <https://sticknote.fyi/esempio> |
| Codice | <https://github.com/licitraleonardo/stick-note-sprite> |
| La bacheca che riusa (MIT, mia, di prima) | <https://github.com/licitraleonardo/stick-note> |
| Video | *(da mettere)* |

## Una riga

> A sticky-note board with an agent that reads your Box folder, your voice and
> your files, and fills the board while you are away.

## Due righe (per il modulo)

> Stick Note is a sticky-note board in a single HTML file. During Hack-mas I gave
> it an agent that lives on a Fly Sprite: it reads the files you drop in Box,
> writes down what you say through Deepgram, searches the board by meaning with
> Pinecone, mails you when something is due, and sets up a view out of the notes
> you already have. Five Sprites connectors, one disk, no servers of my own.

## Se c'è spazio per di più

> The board itself is old work of mine and stayed a single HTML file: no
> framework, no build, no database, and it still works offline. What Hack-mas
> added is everything it could not do by itself — read, listen, remember and
> arrange.
>
> Five connectors do the reading: **Box** for the folder, **Deepgram** for the
> voice, **Anthropic** for the model, **Resend** for the reminders, **Pinecone**
> for search by meaning. **WorkOS** is at the door. None of their keys is on the
> Sprite: the connectors hold them and the gateway attaches them on the way out.
>
> The agent I like best is the one that writes nothing. Ask it for "everything
> for Thursday's exam" and it picks eight notes out of ninety, opens two of them
> large and arranges the rest around them. It can only name notes that already
> exist, and the sizes and places are computed on the server — so the worst it
> can do is an ugly view, one click from the bin.

## Il riuso, detto chiaro (va scritto, non nascosto)

> The board is my own earlier project, MIT, public, and included here as a git
> submodule rather than copied. Commit `1566683` of 24 December 2026 is the last
> one written before Hack-mas: everything up to there is pre-existing work.
> Everything in this repository, and every commit in the submodule after that
> line, was written during the event.

---

## Il post, per LinkedIn e X

> For #Hackmas I gave my sticky-note board an agent that lives on a @flydotio
> Sprite.
>
> Drop a PDF in Box, say a sentence out loud, and the board fills up while you
> are somewhere else. Ask it for "everything for Thursday's exam" and it sets up
> the view for you — out of the notes you already have.
>
> Five connectors, one disk, no servers of mine.
>
> sticknote.fyi

Su LinkedIn, in italiano, la stessa cosa ma senza inglese forzato. Su X va come
sta: @flydotio deve esserci, lo chiede il regolamento.

## Prima di premere invio

- [ ] Il video è caricato e il link è pubblico (non "solo chi ha il link" su un
      Drive privato).
- [ ] `https://sticknote.fyi` risponde, e le tre bacheche d'esempio pure.
- [ ] Il repo è pubblico e il README si legge dalla prima riga.
- [ ] Nessuna chiave, nessun token, nessuna email nei file.
- [ ] Il post è pubblicato e taggato @flydotio: nel modulo va il link al post.
