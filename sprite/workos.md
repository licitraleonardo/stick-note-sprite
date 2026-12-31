# Quello che sta nella console di WorkOS

Non e' codice, quindi non lo tiene il repo: se l'ambiente va rifatto da
zero, queste sono le cose da rimettere a mano. Ambiente **staging**, che
e' gratis e senza limiti sul numero di utenti.

## Redirects (Applications -> Stick Note -> Redirects)

| Cosa | Valore |
|---|---|
| Redirect URI | `https://sticknote-b3jwt.sprites.app/api/entra/torna` |
| Sign-out URI | `https://sticknote-b3jwt.sprites.app/api/entra` |
| Sign-out URI | `https://sticknote-b3jwt.sprites.app` |

Il Sign-out URI che finisce in `/api/entra` e' quello che il codice passa
come `return_to` uscendo. WorkOS rimanda solo dove e' stato dichiarato
prima: se manca, l'uscita fallisce invece di tornare.

Ce ne sono altri tre con `bacheca-` al posto di `sticknote-`, e il
predefinito e' ancora uno di quelli. Sono del primo Sprite, che si
chiamava `bacheca` perche' nasceva prima del nome del progetto: lo
Sprite di oggi e' il suo fork e il vecchio resta in piedi finche' il
giro nuovo non e' provato. Quando sparisce, via anche quelli, e il
predefinito passa a `https://sticknote-b3jwt.sprites.app`.

## Branding (Branding -> AuthKit)

Il marchio vive qui perche' la schermata di accesso e' loro, non nostra.
Chi esce ci torna sopra, quindi deve avere la nostra faccia.

- **Display name**: Stick Note
- **Logo display**: None. Il foglietto non sta sopra il modulo: sta nel
  pannello, accanto al nome, dove c'e' lo spazio per vederlo.
- **Logo icon**: il post-it giallo, chiaro e scuro (`web/icona.svg` e
  `web/icona-scura.svg`). Caricato ma non mostrato, con Logo display a
  None: resta li' per i posti che lo usano lo stesso, come il portale.
- **Colori**: chiaro `#F4F2EC` / `#3D2A80`, scuro `#17181B` / `#C9B8FF`.
  Sono quelli dell'app (`--bg` e `--mio-ink` della bacheca).

### Page settings, su **Sign-in** e su **Sign-up**, uguali

Le due schermate sono gemelle apposta: chi arriva per iscriversi e chi
arriva per rientrare vedono la stessa cosa, e il link che le collega non
sembra portare altrove.

- Layout **Split**, Content panel **Right**, **Hide on mobile** acceso:
  a 375 px il pannello finiva sotto la piega e lasciava un buco.
- Su Sign-up, **Fields -> First and last name** spento. Il nome non lo
  usiamo da nessuna parte: l'email basta per i promemoria, e due campi
  in meno sono due campi in meno.
- Content panel, lo stesso HTML e CSS sulle due pagine: il nome con il
  foglietto accanto, la frase, e la riga su chi tiene la password. Il
  codice e' in `sprite/pannello-authkit.html` e `.css`, da incollare
  nella console - loro lo ripuliscono al salvataggio, e l'SVG passa.
