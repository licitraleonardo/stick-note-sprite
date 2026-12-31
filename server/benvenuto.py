"""La porta d'ingresso, per chi arriva e non e' nessuno.

Prima qui si vedeva la bacheca di casa: un muro di post-it di qualcun
altro, con dentro le sue cose, che non si poteva nemmeno toccare. Non
serviva a niente e si capiva male.

Adesso chi arriva trova una porta, e dietro la porta una bacheca sua,
vuota, che riempie come gli pare. In inglese, perche' questa e' la
prima cosa che vede chi non ci conosce.

Nuda, ma non muta. La versione con il finto post-it pieno di spiegazioni
era troppo: due modi diversi di raccontare una schermata con un pulsante
solo. Quella completamente spoglia, pero', era troppo poco, e per un
motivo che si e' visto dopo: chi arriva qui non e' sempre uno che vuole
entrare.

Chi arriva dal link in fondo a un post, o da una pagina di gara, non ha
un account e non ne vuole uno: vuole capire in dieci secondi se la cosa
gli interessa. Davanti a un "Sign in" e basta, se ne va. E chi se lo
facesse, l'account, si ritroverebbe una bacheca vuota - giusta, ma che
non mostra niente di quello che questa roba sa fare.

Quindi una riga che dice cosa succede davvero (un file in Box, una nota
a voce, i post-it che compaiono) e, in fondo, la via per guardare una
bacheca gia' piena senza iscriversi a niente: e' la demo pubblica, la
stessa app con un esempio dentro. Per molti di quelli che passano di qui
quello e' il prodotto - entrare non lo faranno mai.

Il quadratino giallo non dice niente: e' li' perche' questa e' un'app di
post-it, e si vede.

Sotto al pulsante c'e' una riga sola: chi tiene la password. Non spiega
la schermata - dice a chi stai per darla, che e' l'unica cosa che uno
vuole sapere prima di premere, e qui la risposta non siamo noi.

E sotto, piu' piccolo, come si fa un account. Per un po' qui c'e' stato
solo "Sign in", perche' AuthKit tiene accesso e registrazione nella
stessa pagina e di la' si passa dall'uno all'altro. Ma chi non ha un
account si trovava davanti una porta che diceva "entra" e nessun segno
che ci fosse un modo di farselo dare, il nome di una chiave. Non e' un
testo che spiega la schermata: e' la seconda cosa che si puo' fare.

La pagina e' scritta qui e non costruita da costruisci.py: non e'
l'app, e' il cartello davanti.
"""

import html

TITOLO = "Stick Note"
# Una riga sola, e dice cos'e'. Le due che raccontavano a cosa serve una
# bacheca ("lavoro, studio o vita di tutti i giorni...") sono via: quelle
# erano una didascalia. Questa no, e' la frase che chi arriva da un post o
# da una pagina di gara legge prima di decidere se entrare.
RIGA = "Your board, managed by your agent."
# Chi elimina l'account finisce qui, e senza una riga non saprebbe se e'
# successo: la porta e' identica a quella di chi ha solo fatto uscita.
# Non e' un testo che spiega la schermata, e' l'esito di quello che hai
# appena premuto - l'unico momento in cui questa pagina ha qualcosa da
# dirti.
ADDIO = "Your account is gone, and your boards with it."
GUARDA = "/esempio"   # la bacheca che ha riempito l'agente, non la demo vecchia
CODICE = "https://github.com/licitraleonardo/stick-note-sprite"

PAGINA = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{titolo}</title>
<style>
  :root{{color-scheme:light dark}}
  *{{box-sizing:border-box}}
  body{{margin:0;min-height:100svh;display:grid;place-items:center;padding:24px;
       background:#F4F2EC;color:#23211C;
       font:16px/1.55 "Segoe UI",system-ui,-apple-system,sans-serif}}
  main{{width:100%;max-width:368px;text-align:center}}
  .testa{{display:flex;align-items:center;justify-content:center;gap:12px}}
  .segno{{width:32px;height:32px;flex:none;
         filter:drop-shadow(0 2px 8px rgba(0,0,0,.12))}}
  .carta{{fill:#FFE86B}} .piega{{fill:#E8CE4A}} .riga{{fill:#23211C}}
  h1{{font-size:27px;margin:0;letter-spacing:-.4px;font-weight:650}}
  p{{margin:8px 0 30px;color:#6B675D;font-size:15px}}
  .detto{{margin:0 0 26px;padding:11px 15px;border-radius:11px;font-size:14px;
         background:#E6E2D6;color:#23211C;font-weight:600}}
  a{{display:block;text-decoration:none;padding:13px 20px;border-radius:12px;
    background:#23211C;color:#F4F2EC;font-weight:600;font-size:15px}}
  a:hover{{filter:brightness(1.2)}}
  a:focus-visible{{outline:2px solid #23211C;outline-offset:3px}}
  a.nuovo{{background:none;color:#23211C;font-weight:500;padding:11px 20px;
          margin-top:8px;text-decoration:underline;text-underline-offset:3px}}
  a.nuovo:hover{{filter:none;opacity:.7}}
  .chi{{margin-top:14px;font-size:12.5px;color:#6B675D}}
  .chi a.chiaro{{display:inline;background:none;color:inherit;padding:0;
                font-weight:600;font-size:inherit;text-decoration:underline;
                text-underline-offset:3px}}
  .chi a.chiaro:hover{{filter:none;opacity:.65}}
  footer{{margin-top:34px;padding-top:16px;border-top:1px solid #DDD8CC;
         font-size:12.5px;color:#6B675D;line-height:2}}
  footer a{{display:inline;background:none;color:inherit;padding:0;font-weight:500;
           font-size:inherit;text-decoration:underline;text-underline-offset:3px}}
  footer a:hover{{filter:none;opacity:.65}}
  footer .sep{{opacity:.45;margin:0 7px}}
  @media (prefers-color-scheme: dark){{
    body{{background:#17181B;color:#ECEAE4}}
    p{{color:#A19D93}}
    .detto{{background:#272A32;color:#ECEAE4}}
    .segno{{filter:drop-shadow(0 2px 10px rgba(0,0,0,.5))}}
    .carta{{fill:#C9B23F}} .piega{{fill:#A89230}} .riga{{fill:#17181B}}
    a{{background:#ECEAE4;color:#17181B}}
    a.nuovo{{background:none;color:#ECEAE4}}
    .chi{{color:#A19D93}}
    footer{{border-top-color:#33343A;color:#A19D93}}
    a:focus-visible{{outline-color:#ECEAE4}}
  }}
</style>
</head>
<body>
<main>
  {detto}
  <div class="testa">
    <h1>{titolo}</h1>
    <svg class="segno" viewBox="0 0 256 256" aria-hidden="true">
      <g transform="rotate(-4 128 128)">
        <path class="carta" d="M40 36 h176 v134 l-46 46 h-130 z"/>
        <path class="piega" d="M216 170 h-46 v46 z"/>
        <rect class="riga" x="68" y="78"  width="120" height="13" rx="6.5"/>
        <rect class="riga" x="68" y="110" width="150" height="13" rx="6.5" opacity=".5"/>
        <rect class="riga" x="68" y="142" width="96"  height="13" rx="6.5" opacity=".5"/>
      </g>
    </svg>
  </div>
  <p>{riga}</p>
  <a href="/api/entra">Sign in</a>
  <a class="nuovo" href="/api/entra?nuovo=1">Create an account</a>
  <div class="chi">Sign-in handled by <a class="chiaro"
       href="https://workos.com">WorkOS</a></div>
  <footer>
    <a href="{guarda}">See a board already filled</a><span class="sep">·</span><a
       href="{codice}">Code</a><br>
    Built on <a href="https://fly.io/sprites">Fly.io Sprites</a> for <a
       href="https://fly.io/hackmas">Hack-mas</a>
  </footer>
</main>
</body>
</html>
"""


def pagina(detto=""):
    """La porta. Con `detto` dice anche com'e' finita la cosa di prima."""
    riquadro = ('<p class="detto">' + html.escape(detto) + "</p>") if detto else ""
    return PAGINA.format(titolo=TITOLO, riga=RIGA, detto=riquadro,
                         guarda=GUARDA, codice=CODICE)
