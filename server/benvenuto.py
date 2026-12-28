"""La porta d'ingresso, per chi arriva e non e' nessuno.

Prima qui si vedeva la bacheca di casa: un muro di post-it di qualcun
altro, con dentro le sue cose, che non si poteva nemmeno toccare. Non
serviva a niente e si capiva male.

Adesso chi arriva trova una porta, e dietro la porta una bacheca sua,
vuota, che riempie come gli pare. In inglese, perche' questa e' la
prima cosa che vede chi non ci conosce.

La pagina e' scritta qui e non costruita da costruisci.py: non e'
l'app, e' il cartello davanti.
"""

TITOLO = "Stick Note"
RIGA = "A sticky-note board your agent fills in while you are away."

PAGINA = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{titolo}</title>
<style>
  :root{{color-scheme:light dark}}
  *{{box-sizing:border-box}}
  body{{margin:0;min-height:100vh;display:grid;place-items:center;padding:24px;
       background:#F4F2EC;color:#23211C;
       font:16px/1.6 "Segoe UI",system-ui,-apple-system,sans-serif}}
  main{{max-width:420px;width:100%;text-align:center}}
  h1{{font-size:28px;margin:0 0 6px;letter-spacing:-.4px}}
  p{{margin:0 0 28px;color:#6B675D}}
  a.entra{{display:inline-block;text-decoration:none;padding:12px 28px;border-radius:999px;
          background:#23211C;color:#F4F2EC;font-weight:600}}
  a.entra:hover{{filter:brightness(1.15)}}
  .note{{margin-top:22px;font-size:13px;color:#6B675D}}
  .carta{{background:#FFF8C4;color:#23211C;border-radius:10px;padding:14px 16px;
         margin:0 auto 30px;max-width:300px;text-align:left;
         box-shadow:0 2px 10px rgba(0,0,0,.10);transform:rotate(-1.4deg)}}
  .carta b{{display:block;font-size:14px;letter-spacing:.06em;text-transform:uppercase;
           color:#8A7B2E;margin-bottom:4px}}
  @media (prefers-color-scheme: dark){{
    body{{background:#17181B;color:#ECEAE4}}
    p,.note{{color:#A19D93}}
    a.entra{{background:#ECEAE4;color:#17181B}}
    .carta{{background:#3A3618;color:#ECEAE4;box-shadow:0 2px 12px rgba(0,0,0,.5)}}
    .carta b{{color:#D9C96A}}
  }}
</style>
</head>
<body>
<main>
  <div class="carta"><b>Reminder</b>Drop a file in Box. Close the laptop.
  Come back to a board that filled itself.</div>
  <h1>{titolo}</h1>
  <p>{riga}</p>
  <a class="entra" href="/api/entra">Sign in or create an account</a>
  <div class="note">Free, and your board starts empty.</div>
</main>
</body>
</html>
"""


def pagina():
    return PAGINA.format(titolo=TITOLO, riga=RIGA)
