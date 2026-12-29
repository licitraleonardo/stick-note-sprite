/* La bacheca non vive piu' solo in questo browser: vive sul disco dello Sprite,
   dove anche l'agente puo' scriverci.

   Questo file sta davanti all'app e non la tocca: l'app continua a leggere e
   scrivere in localStorage come ha sempre fatto. Qui si fa tre cose:

   1. prima che l'app parta, si versano in localStorage i dati che il server ha
      gia' messo nella pagina (lo <script id="bacheca-server">): cosi' la
      bacheca si apre piena, senza aspettare una richiesta e senza ricaricare;
   2. si guarda passare ogni setItem: quando l'app salva qualcosa, due secondi
      dopo il salvataggio intero riparte verso il server;
   3. ogni mezzo minuto si chiede al server se c'e' di nuovo. Se l'agente ha
      scritto mentre guardavi, la pagina si ricarica da sola.

   Chi scrive per ultimo vince. Con una bacheca di post-it, una persona sola e
   un agente che aggiunge gruppi nuovi in fondo, e' il compromesso giusto:
   fondere due versioni costerebbe piu' di quanto vale.

   Stile ES5 in una IIFE, come l'app: stesso file, stesse regole. */
(function () {
  "use strict";

  var NS = document.documentElement.getAttribute("data-spazio") || "";
  var API = (document.documentElement.getAttribute("data-api") || "").replace(/\/+$/, "");
  var CHIAVI = ["postit-gruppi", "postit-categorie", "postit-miei", "postit-viste"];
  var ATTESA = 2000;          /* quanto si aspetta dopo l'ultimo tasto */
  var GIRO = 30000;           /* ogni quanto si chiede al server */
  var TOKEN = "stick-note-token";

  var rev = 0, applicando = false, inArrivo = null, inVolo = false;

  function leggi(k) { try { return localStorage.getItem(NS + k); } catch (e) { return null; } }
  function scrivi(k, v) { try { localStorage.setItem(NS + k, v); } catch (e) {} }

  /* ---- il token: arriva nell'indirizzo una volta e resta qui ---- */
  var token = (function () {
    var m = /[?&]token=([^&#]+)/.exec(location.search);
    if (m) {
      var t = decodeURIComponent(m[1]);
      try { localStorage.setItem(TOKEN, t); } catch (e) {}
      history.replaceState(null, "", location.pathname + location.hash);  /* via dalla barra */
      return t;
    }
    try { return localStorage.getItem(TOKEN) || ""; } catch (e) { return ""; }
  })();

  /* Il token anche in un cookie: un clic su un link alla fonte non manda
     intestazioni, e il file vero non deve essere alla portata di chiunque
     conosca l'indirizzo della bacheca. SameSite=Strict: il cookie parte solo
     dai clic dentro la bacheca, non da un'altra pagina che ci punta. */
  if (token) {
    try {
      document.cookie = TOKEN + "=" + encodeURIComponent(token) +
        "; path=/; max-age=31536000; samesite=strict" +
        (location.protocol === "https:" ? "; secure" : "");
    } catch (e) {}
  }

  function intestazioni() {
    var h = { "content-type": "application/json" };
    if (token) h.authorization = "Bearer " + token;
    return h;
  }

  /* ---- da salvataggio v7 a localStorage ---- */
  function applica(salvataggio) {
    if (!salvataggio || typeof salvataggio !== "object") return;
    applicando = true;
    try {
      scrivi("postit-gruppi", JSON.stringify(salvataggio.gruppi || []));
      scrivi("postit-categorie", JSON.stringify(salvataggio.categorie || []));
      scrivi("postit-miei", JSON.stringify(salvataggio.miei || []));
      scrivi("postit-viste", JSON.stringify(salvataggio.viste || []));
      if (salvataggio.vista) scrivi("postit-vista", salvataggio.vista);
      scrivi("postit-versione", "4");   /* niente migrazione dei salvataggi vecchi */
      scrivi("postit-esempi", "4");     /* i dati ci sono: non offrire l'onboarding */
    } finally {
      applicando = false;
    }
  }

  /* ---- da localStorage a salvataggio v7 ---- */
  function salvataggio() {
    function arr(k) {
      try { var v = JSON.parse(leggi(k) || "[]"); return Array.isArray(v) ? v : []; } catch (e) { return []; }
    }
    return {
      app: "stick-note", versione: 7,
      gruppi: arr("postit-gruppi"), categorie: arr("postit-categorie"),
      miei: arr("postit-miei"), immagini: {},
      viste: arr("postit-viste"), vista: leggi("postit-vista") || ""
    };
    /* le immagini restano in IndexedDB, e restano qui: l'agente non ne fa, e
       spedire avanti e indietro mezzo megabyte di base64 a ogni tasto no. */
  }

  /* ---- i dati che il server ha gia' messo nella pagina ---- */
  (function () {
    var el = document.getElementById("bacheca-server");
    if (!el) return;
    var dentro;
    try { dentro = JSON.parse(el.textContent || "{}"); } catch (e) { return; }
    if (typeof dentro.rev !== "number") return;
    rev = dentro.rev;
    if (rev > 0) applica(dentro.salvataggio);
  })();

  /* Con data-api vuoto si parla con il server che ha servito questa pagina:
     e' il caso normale, perche' la bacheca e il backend stanno sullo stesso
     indirizzo e gli URL relativi bastano. Si smette solo quando un server non
     c'e' proprio - la pagina aperta da un file - e li' l'app resta quella di
     sempre, che e' il punto di Stick Note. */
  if (!API && location.protocol.indexOf("http") !== 0) return;

  /* ---- si guarda passare ogni salvataggio dell'app ---- */
  var setItemVero = Storage.prototype.setItem;
  Storage.prototype.setItem = function (k, v) {
    setItemVero.call(this, k, v);
    if (applicando || this !== localStorage) return;
    if (String(k).indexOf(NS + "postit-") !== 0) return;
    var nuda = String(k).slice(NS.length);
    if (CHIAVI.indexOf(nuda) < 0 && nuda !== "postit-vista") return;
    clearTimeout(inArrivo);
    inArrivo = setTimeout(manda, ATTESA);
  };

  function manda(altroGiro) {
    inArrivo = null;        /* il timer e' scattato: da qui in poi non c'e' piu' nulla in attesa */
    if (inVolo) { inArrivo = setTimeout(manda, ATTESA); return; }
    inVolo = true;
    fetch(API + "/api/bacheca", {
      method: "POST", headers: intestazioni(),
      body: JSON.stringify({ rev: rev, salvataggio: salvataggio() })
    }).then(function (r) {
      if (r.status === 409) {
        return r.json().then(function (d) {
          rev = (d && d.detail && d.detail.rev) || rev;   /* l'agente ha scritto: riprovo da li' */
          inVolo = false;
          if (!altroGiro) manda(true);
        });
      }
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json().then(function (d) { rev = d.rev; inVolo = false; });
    }).catch(function () {
      inVolo = false;        /* niente rete: il prossimo salvataggio riprova */
    });
  }

  /* ---- e ogni tanto si guarda se e' arrivato qualcosa ---- */
  function sta_scrivendo() {
    var a = document.activeElement;
    if (!a) return false;
    var t = (a.tagName || "").toLowerCase();
    return t === "input" || t === "textarea" || a.isContentEditable;
  }

  function controlla() {
    if (document.hidden || inVolo || inArrivo) return;
    fetch(API + "/api/bacheca", { headers: intestazioni() }).then(function (r) {
      return r.ok ? r.json() : null;
    }).then(function (d) {
      if (!d || typeof d.rev !== "number" || d.rev <= rev) return;
      if (sta_scrivendo()) return;          /* non si ricarica sotto le dita di nessuno */
      rev = d.rev;
      applica(d.salvataggio);
      location.reload();                    /* l'app rilegge tutto all'avvio */
    }).catch(function () {});
  }

  setInterval(controlla, GIRO);
  document.addEventListener("visibilitychange", function () {
    if (!document.hidden) controlla();      /* torni sulla scheda: guarda subito */
  });

  /* ============ ENTRA / ESCI ============
     Il pulsante sta qui e non nell'app: la bacheca non sa cosa sia un
     utente, e deve restare una pagina che funziona da sola aperta da un
     file. Chi non ha un accesso collegato non vede niente di tutto
     questo. */
  /* Entrare e uscire: una voce nel menu dell'app, non un pulsante nostro.

     Prima questo file si piantava un bottone fisso nell'angolo in basso a
     sinistra, sopra la colonna di stick. Due cose non andavano: stava
     addosso al contenuto a schermo stretto, e a chi apre la bacheca col
     proprio token offriva "Sign in" - a casa sua, davanti alla sua
     bacheca piena. Adesso l'app chiede a window.snAccesso se c'e' una
     voce da mettere nel suo menu, e noi gliela diamo solo quando ha senso.
  */
  function accesso() {
    fetch("/api/io").then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d || !d.acceso) return;           /* nessun accesso collegato */
        if (d.casa && !d.dentro) return;       /* e' la sua bacheca: niente da chiedere */
        window.snAccesso = {
          voce: parole()[d.dentro ? "esci" : "entra"],
          fai: function () {
            if (!d.dentro) { location.href = "/api/entra"; return; }
            fetch("/api/esci", {method: "POST"})
              .then(function () { location.href = "/"; })
              .catch(function () {});
          }
        };
      }).catch(function () {});
  }

  /* Le quattro parole che mette questo file - il pulsante e la riga delle
     prove - non stanno nel dizionario dell'app, che e' dentro la pagina e
     noi non la tocchiamo. Quindi stanno qui, nelle stesse due lingue, e
     seguono quella che l'app ha scritto sull'<html>. */
  var DETTO = {
    it: {entra: "Entra", esci: "Esci",
         prove: {ingest: "letture", nota: "appunti", dettatura: "dettature",
                 onboarding: "bacheche"},
         resta: "Quello che resta oggi. Si ricarica a mezzanotte.",
         finita: "Il tetto di spesa di oggi e' stato raggiunto"},
    en: {entra: "Sign in", esci: "Sign out",
         prove: {ingest: "files", nota: "notes", dettatura: "dictations",
                 onboarding: "boards"},
         resta: "What is left today. It fills back up at midnight.",
         finita: "Today's spending cap has been reached"}
  };
  /* Si guarda al momento di scrivere, non adesso: questo file gira prima
     dell'app, e la lingua sull'<html> la scrive l'app. Letta troppo presto
     sarebbe sempre quella scritta a mano nella pagina. */
  function parole(){
    return DETTO[document.documentElement.getAttribute("lang") === "it" ? "it" : "en"];
  }

  /* ---- quanto puoi ancora far lavorare l'agente, oggi ----
     Le cose che costano hanno un tetto per persona. Dirlo dopo, quando
     non parte piu' niente, sarebbe scortese: si dice prima, piccolo, e
     la voce finita diventa rossa. */

  function quanto() {
    fetch("/api/quanto").then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d || !d.prove) return;
        var P = parole(), NOMI = P.prove;
        /* Il pulsante dell'accesso stava qui sotto e la riga gli faceva
           posto. Adesso che e' finito nel menu, la riga scende e smette
           di stare addosso alla prima colonna di stick. */
        var stile = document.createElement("style");
        stile.textContent =
          "#sn-quanto{position:fixed;left:12px;bottom:14px;z-index:60;font:inherit;" +
          "font-size:11.5px;letter-spacing:.02em;color:var(--muted,#6B675D);" +
          "background:var(--chip,#fff);border:1px solid var(--line,#ddd);" +
          "padding:2px 9px;border-radius:999px;pointer-events:none;opacity:.95}" +
          "#sn-quanto .finita{color:#C4452F;font-weight:600}" +
          "@media(max-width:420px){#sn-quanto{bottom:74px}}";
        document.head.appendChild(stile);
        var riga = document.createElement("div");
        riga.id = "sn-quanto";
        var pezzi = [];
        Object.keys(NOMI).forEach(function (t) {
          var p = d.prove[t];
          if (!p) return;
          pezzi.push('<span class="' + (p.restano ? "" : "finita") + '">' +
                     p.restano + " " + NOMI[t] + "</span>");
        });
        riga.innerHTML = pezzi.join(" · ");
        riga.title = d.spesa.finita ? P.finita : P.resta;
        document.body.appendChild(riga);
      }).catch(function () {});
  }

  function avvia() { accesso(); quanto(); }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", avvia);
  } else {
    avvia();
  }
})();
