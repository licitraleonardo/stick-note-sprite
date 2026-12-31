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

  /* Quale delle sue bacheche: sta nell'indirizzo, e ci resta. Nell'indirizzo
     e non in localStorage perche' il server deve saperlo prima di servire la
     pagina - ci mette dentro la bacheca giusta e il data-spazio che tiene
     separate le chiavi - e perche' cosi' due finestre possono stare aperte
     su due bacheche diverse senza darsi fastidio. */
  var SPAZIO = (function () {
    var m = /[?&]b=([A-Za-z0-9_-]{1,64})(?:&|$)/.exec(location.search);
    return m ? m[1] : "";
  })();
  function con(url) {
    if (!SPAZIO) return url;
    return url + (url.indexOf("?") < 0 ? "?" : "&") + "b=" + SPAZIO;
  }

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
    fetch(con(API + "/api/bacheca"), {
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
    fetch(con(API + "/api/bacheca"), { headers: intestazioni() }).then(function (r) {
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
     proprio token offriva di entrare - a casa sua, davanti alla sua
     bacheca piena. Adesso l'app chiede a window.snAccesso se c'e' una
     voce da mettere nel suo menu, e noi gliela diamo solo quando ha senso.
  */
  /* Le voci che l'app non puo' avere da sola, perche' riguardano il server:
     entrare, uscire, sincronizzare la cartella, chiudere il profilo. L'app
     tiene window.snVoci e le disegna nel suo menu, in quest'ordine. */
  /* Le voci arrivano da richieste diverse, che rispondono in ordine sparso:
     se le mettessimo in fila come arrivano, il menu cambierebbe ordine a
     ogni ricarica. Quindi ognuna ha il suo posto, e si mostra quello che
     c'e'. */
  /* L'ordine e' quello: prima le sue cose (le bacheche, il Box), poi i
     consumi che l'app mette in mezzo, poi le due uscite - quella di
     tutti i giorni e quella definitiva, ultima perche' non si preme per
     sbaglio quella sotto il dito. */
  var POSTI = {io: 0, bacheche: 1, box: 2, accesso: 3, chiudi: 4};
  var mie = [];
  /* "dove" viaggia con la voce: l'app raggruppa il menu per mucchietti
     separati da una riga, e senza sapere di quale faccenda parla una
     voce puo' solo appenderla in fondo. L'ordine qui resta comunque,
     per quando dall'altra parte c'e' una versione che non le guarda. */
  /* Il posto nell'array decide l'ordine, la chiave decide il mucchietto:
     quasi sempre coincidono, ma "chi sono" sta nel mucchietto dell'accesso
     e deve starci sopra, non accanto. I mucchietti li conosce l'app, e una
     chiave che non e' fra i suoi non verrebbe disegnata affatto. */
  function metti(dove, voce, chiave) {
    voce.chiave = chiave || dove; mie[POSTI[dove]] = voce; rifai();
  }
  function rifai() {
    window.snVoci = mie.filter(function (v) { return !!v; });
  }

  function voci() {
    elenco();
    fetch("/api/io").then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d || !d.acceso) return;           /* nessun accesso collegato */
        chiSono(d.io);
        diciChiTrascrive(d.voce);
        /* A casa e senza account la voce che serve e' una sola: entrare.
           Prima qui si tornava indietro - "e' la sua bacheca, niente da
           chiedere" - e il risultato era che chi arriva col token non
           vede mai la porta: il server gli serve la bacheca, la pagina
           di benvenuto non la incontra, e il menu non gli offriva
           l'iscrizione. Da fuori la porta si vede; da dentro no, ed era
           l'unico posto da cui non si poteva entrare. */
        metti("accesso", {
          voce: parole()[d.dentro ? "esci" : "entra"],
          fai: function () {
            if (!d.dentro) { location.href = "/api/entra"; return; }
            /* Il server dice dove mandare il browser dopo: e' WorkOS che
               chiude la sua sessione. Senza quel passaggio si resta
               dentro da loro, e il clic dopo rifa' entrare la stessa
               persona senza chiedere niente. Se non lo dice - non c'e'
               WorkOS, o il cookie e' scaduto - si torna a casa. */
            fetch("/api/esci", {method: "POST"})
              .then(function (r) { return r.ok ? r.json() : null; })
              .then(function (d) { location.href = (d && d.poi) || "/"; })
              .catch(function () { location.href = "/"; });
          }
        });
        /* Chiudere il profilo ha senso solo per chi ne ha uno: la bacheca
           di casa e' lo Sprite, e quella non si cancella da un menu. */
        if (d.dentro) {
          metti("chiudi", {
            voce: parole().chiudi,
            fai: function () {
              chiedi(parole().chiudiQ, parole().chiudi, function () {
                /* alla porta, ma con la notizia: senza, chi ha appena
                   cancellato tutto vede la stessa schermata di chi e'
                   uscito e basta, e resta col dubbio. */
                fetch("/api/cancella-profilo", {method: "POST"})
                  .then(function () { location.href = "/?addio=1"; })
                  .catch(function () {});
              });
            }
          });
        }
      }).catch(function () {});
  }

  /* ---- le sue bacheche ----
     Un account, piu' bacheche: lavoro e casa, due clienti, un corso. Sono
     separate per davvero - file diversi sul server, chiavi diverse nel
     browser - e si cambia ricaricando, che e' l'unico modo onesto: l'app
     legge tutto all'avvio, e fingere di cambiarle sotto vorrebbe dire
     lasciarle mescolate. */

  function elenco() {
    fetch("/api/bacheche").then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d || !d.piu_di_una) return;
        metti("bacheche", {voce: parole().bacheche,
                           fai: function () { pannello(d.bacheche); }});
      }).catch(function () {});
  }

  function vai(id) {
    location.href = id ? (location.pathname + "?b=" + encodeURIComponent(id))
                       : location.pathname;
  }

  /* ---- con che account sei dentro ----
     Sembra una domanda senza risposta interessante, finche' non hai due
     account: uno con cui sei entrato qui e un altro aperto su Box, e
     nessuno dei due si vede da nessuna parte. */

  function chiSono(io) {
    if (!io) return;
    var P = parole(), come = io.nome || io.email;
    metti("io", {voce: come || P.ioTitolo,
                 fai: function () { schedaIo(io); }}, "accesso");
    decoraMenu(io, come);
  }

  /* L'avviso prima di dettare dice "la registrazione va a OpenAI": era
     vero quando l'app e' stata scritta, non lo e' piu' da quando la
     voce passa dal connettore Deepgram. Una riga che dice alla gente
     dove va la propria voce deve dire il vero, e l'app non si tocca:
     si corregge la parola dov'e' scritta, con il nome che il server
     da' - cosi' se un giorno cambia di nuovo, cambia da sola.

     Senza osservatori sul DOM: si corregge all'avvio e dopo ogni clic.
     Quei testi compaiono sempre dopo un clic (l'avviso, la casella del
     consenso, il cambio di lingua che li riscrive), e una passata di
     TreeWalker su una pagina come questa non si sente. */
  function diciChiTrascrive(chi) {
    if (!chi || chi === "OpenAI") return;
    function correggi() {
      var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT,
                                        null, false);
      var n, da = [];
      while ((n = w.nextNode())) {
        if (n.nodeValue && n.nodeValue.indexOf("OpenAI") >= 0) da.push(n);
      }
      for (var i = 0; i < da.length; i++) {
        da[i].nodeValue = da[i].nodeValue.split("OpenAI").join(chi);
      }
    }
    correggi();
    document.addEventListener("click", function () {
      window.setTimeout(correggi, 80);
    }, true);
  }

  /* La voce del menu la disegna l'app, e di quello che le diamo fa testo
     e basta - niente foto, niente seconda riga. Il menu pero' e' li' nel
     DOM: quando l'app l'ha disegnato ci infiliamo la fotina davanti al
     nome e l'indirizzo sotto. Se l'app un giorno cambia il menu sotto i
     piedi non si rompe niente: la voce resta, col nome e basta. */
  function decoraMenu(io, come) {
    var menu = document.getElementById("menu");
    if (!menu || !come) return;
    function via(e) { if (e && e.parentNode) e.parentNode.removeChild(e); }
    function addobba() {
      var righe = menu.querySelectorAll("button.it > span.nm"), i;
      for (i = 0; i < righe.length; i++) {
        var nm = righe[i];
        if (nm.textContent !== come) continue;
        var b = nm.parentNode;
        if (b.querySelector(".sn-io-c")) return;   /* gia' fatto */
        var col = document.createElement("span");
        col.className = "sn-io-c";
        b.insertBefore(col, nm);
        col.appendChild(nm);
        if (io.nome && io.email) {
          var mail = document.createElement("span");
          mail.className = "sn-io-m";
          mail.textContent = io.email;
          col.appendChild(mail);
        }
        if (io.foto) {
          var f = document.createElement("img");
          f.className = "sn-io-f"; f.alt = ""; f.referrerPolicy = "no-referrer";
          f.onerror = function () { via(f); };
          f.src = io.foto;
          b.insertBefore(f, col);
        }
        stacca(b);
        return;
      }
    }

    /* I consumi sono una faccenda, l'account un'altra, e l'app li mette
       nello stesso mucchietto perche' i mucchietti li decide lei. Qui, a
       menu gia' disegnato, si porta l'account nel suo: da te in giu' -
       nome, esci, elimina - in un .mucchio nuovo. La riga che li separa
       la disegna il foglio di stile dell'app, che fra due mucchietti ne
       mette gia' una. */
    function stacca(b) {
      var vecchio = b.parentNode;
      if (!vecchio || !vecchio.classList ||
          !vecchio.classList.contains("mucchio")) return;
      if (vecchio.firstChild === b) return;          /* gia' in cima al suo */
      var nuovo = document.createElement("div");
      nuovo.className = "mucchio";
      vecchio.parentNode.insertBefore(nuovo, vecchio.nextSibling);
      var n = b, dopo;
      while (n) { dopo = n.nextSibling; nuovo.appendChild(n); n = dopo; }
    }

    stileIo();
    if (window.MutationObserver) {
      new MutationObserver(addobba).observe(menu, {childList: true});
    }
    addobba();
  }

  function stileIo() {
    if (document.getElementById("sn-io-stile")) return;
    var st = document.createElement("style");
    st.id = "sn-io-stile";
    /* currentColor e opacita': il menu ha due temi e questa riga deve
       stare bene in tutti e due senza sapere in quale si trova. */
    st.textContent =
      ".sn-io-c{display:flex;flex-direction:column;min-width:0;line-height:1.3}" +
      ".sn-io-m{font-size:11px;opacity:.7;max-width:180px;overflow:hidden;" +
      "text-overflow:ellipsis;white-space:nowrap}" +
      ".sn-io-f{width:26px;height:26px;border-radius:50%;flex:none;object-fit:cover}";
    document.head.appendChild(st);
  }

  function schedaIo(io) {
    var P = parole();
    var fondo = document.createElement("div");
    fondo.id = "sn-io";
    fondo.innerHTML = '<div class="box"><p class="t"></p>' +
      '<div class="chi"><div class="dati"><div class="n"></div>' +
      '<div class="e"></div></div></div>' +
      '<div class="giu"><span></span><button type="button" class="via"></button></div></div>';
    fondo.querySelector(".t").textContent = P.ioTitolo;
    fondo.querySelector(".via").textContent = P.chiudiPannello;
    var n = fondo.querySelector(".n"), e = fondo.querySelector(".e");
    if (io.nome) { n.textContent = io.nome; }
    else if (n.parentNode) { n.parentNode.removeChild(n); }
    e.textContent = io.email || "";
    if (io.foto) {
      var faccia = document.createElement("img");
      faccia.className = "faccia"; faccia.alt = ""; faccia.referrerPolicy = "no-referrer";
      /* Se Google non la da' - cambiata, scaduta, bloccata - resta il
         nome, che e' quello che serve davvero. */
      faccia.onerror = function () {
        if (faccia.parentNode) faccia.parentNode.removeChild(faccia);
      };
      faccia.src = io.foto;
      fondo.querySelector(".chi").insertBefore(faccia, fondo.querySelector(".dati"));
    }
    function chiudi() { if (fondo.parentNode) fondo.parentNode.removeChild(fondo); }
    fondo.querySelector(".via").addEventListener("click", chiudi);
    fondo.addEventListener("click", function (ev) { if (ev.target === fondo) chiudi(); });
    stileBacheche();
    document.body.appendChild(fondo);
  }

  /* La domanda prima di una cosa che non si disfa. Una sola, per tutte:
     chiudere il profilo, staccare Box, buttare una bacheca. Ha la
     faccia dell'app e la lingua del menu, e soprattutto il "si'" non e'
     il bottone comodo - chi ci arriva per sbaglio esce premendo invio
     o Esc, non cancellando l'account. */
  function chiedi(testo, etichettaSi, poi) {
    var P = parole();
    var fondo = document.createElement("div");
    fondo.id = "sn-chiedi";
    fondo.innerHTML = '<div class="box"><p class="t"></p>' +
      '<div class="giu"><button type="button" class="si"></button>' +
      '<button type="button" class="no"></button></div></div>';
    fondo.querySelector(".t").textContent = testo;
    fondo.querySelector(".si").textContent = etichettaSi;
    fondo.querySelector(".no").textContent = P.annullaQ;
    function via() {
      document.removeEventListener("keydown", tasto, true);
      if (fondo.parentNode) fondo.parentNode.removeChild(fondo);
    }
    function tasto(e) {
      if (e.key === "Escape" || e.key === "Enter") { e.preventDefault(); via(); }
    }
    fondo.querySelector(".si").addEventListener("click", function () {
      via(); poi();
    });
    fondo.querySelector(".no").addEventListener("click", via);
    fondo.addEventListener("click", function (e) { if (e.target === fondo) via(); });
    document.addEventListener("keydown", tasto, true);
    stileBacheche();
    document.body.appendChild(fondo);
    fondo.querySelector(".no").focus();
  }

  function pannello(lista) {
    var P = parole();
    var fondo = document.createElement("div");
    fondo.id = "sn-bacheche";
    /* Niente window.prompt, confirm o alert: sono i dialoghi di Chrome,
       hanno un'altra faccia e un'altra lingua, e in mezzo a questa app
       si vedono come un cerotto. Il nome si scrive qui dentro, il
       cestino chiede conferma diventando se stesso due volte, e quello
       che non riesce lo dice una riga sotto la lista. */
    fondo.innerHTML = '<div class="box"><p class="t"></p><div class="lista"></div>' +
      '<p class="dice" hidden></p>' +
      '<div class="giu"><button type="button" class="nuova"></button>' +
      '<button type="button" class="via"></button></div></div>';
    fondo.querySelector(".t").textContent = P.bacheche;
    fondo.querySelector(".nuova").textContent = P.nuovaBacheca;
    fondo.querySelector(".via").textContent = P.chiudiPannello;
    var dentro = fondo.querySelector(".lista");

    lista.forEach(function (b) {
      var riga = document.createElement("div");
      riga.className = "r" + (b.id === SPAZIO ? " qui" : "");
      var apri = document.createElement("button");
      apri.type = "button"; apri.className = "nm"; apri.textContent = b.nome;
      apri.addEventListener("click", function () { if (b.id !== SPAZIO) vai(b.id); });
      riga.appendChild(apri);
      /* Anche la prima: il suo nome si cambia come quello delle altre, e
         buttarla fa salire al suo posto la bacheca che viene dopo. Prima
         era l'unica senza matita e senza cestino, e non si capiva
         perche'. L'ultima rimasta il server la rifiuta, e il messaggio
         dice di chiudere il profilo. */
      {
        var rin = document.createElement("button");
        rin.type = "button"; rin.className = "x"; rin.textContent = "\u270E";
        rin.title = P.rinomina;
        rin.addEventListener("click", function () {
          scrivi(riga, apri, b.nome, function (n) {
            if (n && n !== b.nome) cambia({fai: "rinomina", id: b.id, nome: n});
            else pannelloDaCapo();
          });
        });
        var but = document.createElement("button");
        but.type = "button"; but.className = "x"; but.textContent = "\u00d7";
        but.title = P.buttaBacheca;
        /* Il primo clic chiede, il secondo butta. Dopo quattro secondi
           senza risposta torna com'era: una domanda lasciata a meta'
           non deve restare armata sullo schermo. */
        var armato = 0;
        but.addEventListener("click", function () {
          if (armato) {
            window.clearTimeout(armato); armato = 0;
            cambia({fai: "butta", id: b.id}, b.id === SPAZIO);
            return;
          }
          but.textContent = "\u00d7?";
          but.classList.add("ar");
          dillo(P.buttaQ.replace("{}", b.nome) + " " + P.sicuro);
          armato = window.setTimeout(function () {
            armato = 0; but.textContent = "\u00d7";
            but.classList.remove("ar"); dillo("");
          }, 4000);
        });
        riga.appendChild(rin); riga.appendChild(but);
      }
      dentro.appendChild(riga);
    });

    function dillo(t) {
      var r = fondo.querySelector(".dice");
      r.textContent = t || "";
      r.hidden = !t;
    }

    function pannelloDaCapo() {
      if (fondo.parentNode) fondo.parentNode.removeChild(fondo);
      pannello(lista);
    }

    function scrivi(riga, quale, valore, poi) {
      /* Un campo al posto del nome: Invio conferma, Esc lascia stare.
         Il bottone accanto serve a chi col mouse non preme Invio. */
      if (quale) quale.hidden = true;
      var i = document.createElement("input");
      i.type = "text"; i.className = "cmp"; i.value = valore || "";
      i.placeholder = P.comeSiChiama;
      var ok = document.createElement("button");
      ok.type = "button"; ok.className = "x ok"; ok.textContent = "\u2713";
      ok.title = P.fatto;
      function chiudiCampo(v) { poi(v); }
      i.addEventListener("keydown", function (e) {
        if (e.key === "Enter") { e.preventDefault(); chiudiCampo(i.value.trim()); }
        if (e.key === "Escape") { e.preventDefault(); chiudiCampo(null); }
      });
      ok.addEventListener("click", function () { chiudiCampo(i.value.trim()); });
      riga.insertBefore(i, riga.firstChild);
      riga.insertBefore(ok, i.nextSibling);
      i.focus();
      i.select();
    }

    function cambia(corpo, tornaACasa) {
      fetch("/api/bacheche", {
        method: "POST", headers: {"content-type": "application/json"},
        body: JSON.stringify(corpo)
      }).then(function (r) { return r.json().then(function (d) { return {r: r, d: d}; }); })
        .then(function (x) {
          if (!x.r.ok) { dillo(x.d && x.d.detail || P.nonRiesco); return; }
          if (corpo.fai === "nuova" && x.d.fatto) { vai(x.d.fatto.id); return; }
          if (tornaACasa) { vai(""); return; }
          location.reload();
        }).catch(function () { dillo(P.nonRiesco); });
    }

    fondo.querySelector(".nuova").addEventListener("click", function () {
      var riga = document.createElement("div");
      riga.className = "r nuovaR";
      dentro.appendChild(riga);
      scrivi(riga, null, "", function (n) {
        if (n) cambia({fai: "nuova", nome: n});
        else pannelloDaCapo();
      });
      riga.scrollIntoView({block: "nearest"});
    });
    function chiudi() { if (fondo.parentNode) fondo.parentNode.removeChild(fondo); }
    fondo.querySelector(".via").addEventListener("click", chiudi);
    fondo.addEventListener("click", function (e) { if (e.target === fondo) chiudi(); });
    stileBacheche();
    document.body.appendChild(fondo);
  }

  function stileBacheche() {
    if (document.getElementById("sn-bacheche-stile")) return;
    var st = document.createElement("style");
    st.id = "sn-bacheche-stile";
    st.textContent =
      "#sn-bacheche,#sn-io,#sn-chiedi{position:fixed;inset:0;z-index:95;display:grid;place-items:center;" +
      "padding:20px;background:rgba(0,0,0,.4)}" +
      "#sn-io .chi{display:flex;align-items:center;gap:13px;padding:2px 0 4px}" +
      "#sn-io .faccia{width:52px;height:52px;border-radius:50%;flex:none;object-fit:cover;" +
      "border:1px solid var(--line,#DDD8CC)}" +
      "#sn-io .dati{min-width:0}" +
      "#sn-io .n{font-weight:650;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
      "#sn-io .e{opacity:.75;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
      "#sn-bacheche .box,#sn-io .box,#sn-chiedi .box{background:var(--chip,#fff);color:var(--fg,#23211C);border-radius:14px;" +
      "border:1px solid var(--line,#DDD8CC);padding:16px;width:min(92vw,380px);" +
      "box-shadow:var(--pop-shadow,0 10px 40px rgba(0,0,0,.3));font:14px/1.4 inherit}" +
      "#sn-bacheche .t,#sn-io .t{margin:0 0 10px;font-weight:600}" +
      "#sn-bacheche .lista{display:flex;flex-direction:column;gap:2px;max-height:50vh;overflow:auto}" +
      "#sn-bacheche .r{display:flex;align-items:center;gap:4px;border-radius:8px}" +
      "#sn-bacheche .r:hover{background:var(--hover,rgba(128,128,128,.12))}" +
      "#sn-bacheche .r.qui .nm{font-weight:650}" +
      "#sn-bacheche .nm{flex:1;min-width:0;text-align:left;border:0;background:transparent;" +
      "color:inherit;font:inherit;padding:8px 9px;cursor:pointer;overflow:hidden;" +
      "text-overflow:ellipsis;white-space:nowrap}" +
      "#sn-bacheche .x{border:0;background:transparent;color:inherit;cursor:pointer;" +
      "opacity:.55;padding:6px 7px;font-size:14px;line-height:1}" +
      "#sn-bacheche .x:hover{opacity:1}" +
      /* Il campo prende il posto del nome e ha la stessa riga, cosi'
         quando compare non salta niente. Il rosso e' solo sul cestino
         gia' chiesto una volta, e funziona su tutti e due i temi. */
      "#sn-bacheche .cmp{flex:1;min-width:0;border:1px solid var(--bordo,rgba(128,128,128,.45));" +
      "border-radius:8px;background:transparent;color:inherit;font:inherit;padding:7px 9px}" +
      "#sn-bacheche .cmp:focus{outline:2px solid var(--acc,#8a7fd4);outline-offset:1px}" +
      "#sn-bacheche .x.ar{opacity:1;color:#d0493b;font-weight:700}" +
      "#sn-bacheche .dice{margin:8px 2px 0;font-size:13px;opacity:.85}" +
      "#sn-chiedi .t{margin:0 0 14px;max-width:34em}" +
      "#sn-chiedi .si{opacity:.8}" +
      "#sn-bacheche .giu,#sn-io .giu,#sn-chiedi .giu{display:flex;justify-content:space-between;gap:8px;" +
      "margin-top:12px}" +
      "#sn-bacheche .nuova{border:0;border-radius:9px;padding:8px 13px;cursor:pointer;font:inherit;" +
      "font-weight:600;background:var(--fg,#23211C);color:var(--bg,#F4F2EC)}" +
      "#sn-bacheche .via,#sn-io .via{border:0;background:transparent;color:inherit;" +
      "cursor:pointer;font:inherit;padding:8px 10px;opacity:.8}";
    document.head.appendChild(st);
  }

  /* Le parole che mette questo file - le voci del menu, la riga delle prove,
     la domanda sui file nuovi - non stanno nel dizionario dell'app, che e' dentro la pagina e
     noi non la tocchiamo. Quindi stanno qui, nelle stesse due lingue, e
     seguono quella che l'app ha scritto sull'<html>. */
  var DETTO = {
    it: {entra: "Entra", esci: "Esci",
         ioTitolo: "Il tuo account",
         chiudi: "Elimina l'account",
         chiudiQ: "Via le tue bacheche, e l'account con loro. Non potrai piu' "
                  + "entrare. Non si torna indietro.",
         bacheche: "Le mie bacheche", nuovaBacheca: "Bacheca nuova",
         comeSiChiama: "Come si chiama?", rinomina: "Cambia nome",
         fatto: "Fatto", sicuro: "Sicuro? Non si torna indietro",
         annullaQ: "Lascia stare", stacca: "Stacca",
         buttaBacheca: "Butta questa bacheca",
         buttaQ: "Via «{}» e tutto quello che c'e' dentro. Non si torna indietro.",
         chiudiPannello: "Chiudi", nonRiesco: "Non ci riesco, riprova",
         unNuovo: "Un file nuovo nella cartella", tantiNuovi: "{} file nuovi nella cartella",
         scegli: "Scegli",
         collegaBox: "Collega il tuo Box", staccaBox: "Box collegato",
         boxAltro: "Box: {}",
         staccaQ: "Scollego Box? La cartella resta dov'e', questa bacheca non la legge piu'.",
         boxCollegato: "Box collegato: la tua cartella e' in «Carica e riassumi»",
         boxNo: "Box non si e' collegato",
         boxScaduto: "Ricollega Box",
         unaScaduta: "Un promemoria e' scaduto",
         tanteScadute: "%d promemoria scaduti",
         nonRiesco: "Non ci riesco"},
    en: {entra: "Sign in", esci: "Sign out",
         ioTitolo: "Your account",
         chiudi: "Delete account",
         chiudiQ: "Your boards, and your account with them. You will not be "
                  + "able to sign in again. This cannot be undone.",
         bacheche: "My boards", nuovaBacheca: "New board",
         comeSiChiama: "What is it called?", rinomina: "Rename",
         fatto: "Done", sicuro: "Sure? This cannot be undone",
         annullaQ: "Never mind", stacca: "Disconnect",
         buttaBacheca: "Delete this board",
         buttaQ: "\u00ab{}\u00bb and everything in it. This cannot be undone.",
         chiudiPannello: "Close", nonRiesco: "Cannot do that, try again",
         unNuovo: "One new file in the folder", tantiNuovi: "{} new files in the folder",
         scegli: "Pick",
         collegaBox: "Connect your Box", staccaBox: "Box connected",
         boxAltro: "Box: {}",
         staccaQ: "Disconnect Box? The folder stays where it is, this board stops reading it.",
         boxCollegato: "Box connected: your folder is in \u201cUpload and summarize\u201d",
         boxNo: "Box did not connect",
         boxScaduto: "Reconnect Box",
         unaScaduta: "One reminder is due",
         tanteScadute: "%d reminders are due",
         nonRiesco: "Cannot do it"}
  };
  /* Si guarda al momento di scrivere, non adesso: questo file gira prima
     dell'app, e la lingua sull'<html> la scrive l'app. Letta troppo presto
     sarebbe sempre quella scritta a mano nella pagina. */
  /* La lingua della bacheca che nasce.

     L'onboarding del server risponde in italiano anche a chi gli
     scrive in inglese: il prompt dice "scrivi nella lingua in cui ti
     ha scritto l'utente", ma e' una riga in mezzo a pagine di
     istruzioni italiane, e il modello segue quelle. Il prompt sta nel
     sottomodulo e non si tocca; la lingua pero' la sa la pagina, non
     il server - e' quella scelta nel menu, non quella del browser.
     Quindi la diciamo noi, in fondo alla descrizione, con le parole
     che l'utente userebbe. */
  function lingua() {
    return document.documentElement.getAttribute("lang") === "it" ? "it" : "en";
  }

  var CHIEDI_LINGUA = {
    it: "Scrivi la bacheca in italiano.",
    en: "Write the board in English."
  };

  var CHIEDI_NOTA = {
    it: "(scrivi lo stick in italiano)",
    en: "(write the sticker in English)"
  };

  (function diciLaLingua() {
    var vero = window.fetch;
    if (!vero) return;
    function copia(come) {
      var altro = {};
      for (var k in come) { if (come.hasOwnProperty(k)) altro[k] = come[k]; }
      return altro;
    }
    window.fetch = function (dove, come) {
      var u = typeof dove === "string" ? dove : (dove && dove.url) || "";
      if (u.indexOf("/api/onboarding") >= 0 && come && typeof come.body === "string") {
        try {
          var c = JSON.parse(come.body);
          if (c && typeof c.descrizione === "string") {
            c.descrizione = (c.descrizione + "\n\n" + CHIEDI_LINGUA[lingua()]).trim();
            come = copia(come);
            come.body = JSON.stringify(c);
          }
        } catch (e) {}
      }
      /* L'appunto ha lo stesso guaio, ma li' il testo e' il contenuto,
         non il contorno: la riga va in fondo, fra parentesi e in
         minuscolo, come una nota a margine di chi scrive - cosi' il
         modello la legge come istruzione e non come roba da copiare
         dentro lo stick. Solo quando c'e' davvero del testo: se stai
         dettando, nel modulo c'e' l'audio e qui non si tocca niente. */
      if (u.indexOf("/api/nota") >= 0 && come && come.body &&
          typeof FormData !== "undefined" && come.body instanceof FormData) {
        try {
          var t = come.body.get("testo");
          if (typeof t === "string" && t.trim() &&
              t.indexOf(CHIEDI_NOTA[lingua()]) < 0) {
            come.body.set("testo", t.trim() + "\n\n" + CHIEDI_NOTA[lingua()]);
          }
        } catch (e) {}
      }
      return vero.call(this, dove, come);
    };
  })();

  function parole(){
    return DETTO[document.documentElement.getAttribute("lang") === "it" ? "it" : "en"];
  }

  /* La riga "3 letture - 10 appunti - ..." stava qui: diceva quante prove
     restavano oggi. Le prove non ci sono piu' - il freno e' il tetto di
     spesa - e il consumo ha il suo pannello nel menu, che dice quanto
     costa davvero invece di contare giri. */
  /* ---- il proprio Box ----
     Un connettore Sprites e' dell'organizzazione, non di chi si iscrive:
     con quello solo, tutti leggerebbero la cartella del padrone di casa.
     Chi vuole la sua la collega da qui, e da qui la stacca. */
  function corto(testo) {
    testo = String(testo || "");
    return testo.length > 28 ? testo.slice(0, 27) + "\u2026" : testo;
  }

  function suoBox() {
    fetch(con("/api/deposito")).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d || !d.puoi_collegare) return;      /* il server non sa farlo */
        var P = parole(), mio = !!d.mio, scaduto = !!d.scaduto;
        /* Chi ha collegato il Box giusto non ha niente da leggere: "Box
           collegato" e' tutto quello che gli serve. Chi ne ha collegato
           un altro - capita, il browser era dentro con l'account
           sbagliato - vede quale, che e' l'unico modo di accorgersene
           senza aprire la cartella e non riconoscere niente. */
        var suo = (mio && d.stesso_account === false && d.box_email)
          ? P.boxAltro.replace("{}", corto(d.box_email)) : P.staccaBox;
        /* Scaduto: la voce lo dice e il clic rimanda da Box. Senza, uno
           vedrebbe "Box collegato" e una cartella vuota, e darebbe la
           colpa alla bacheca. */
        metti("box", {info: "https://www.box.com/",
          voce: scaduto ? P.boxScaduto : (mio ? suo : P.collegaBox),
          ck: (mio && !scaduto) ? true : undefined,
          fai: function () {
            if (!mio || scaduto) { location.href = "/api/box/collega"; return; }
            chiedi(P.staccaQ, P.stacca, function () {
              fetch("/api/box/stacca", {method: "POST"})
                .then(function () { location.reload(); })
                .catch(function () {});
            });
          }
        });
      }).catch(function () {});
  }

  /* Tornando da Box si atterra su /?box=si o /?box=no: lo si dice e si
     pulisce l'indirizzo, che quel pezzo non serve a nessuno dopo. */
  function dettoDiBox() {
    var m = /[?&]box=(si|no)\b/.exec(location.search);
    if (!m) return;
    var P = parole();
    try {
      history.replaceState({}, "", location.pathname +
        location.search.replace(/([?&])box=(si|no)&?/, "$1").replace(/[?&]$/, ""));
    } catch (e) { /* vecchi browser: resta nell'indirizzo, pazienza */ }
    if (m[1] === "si") avviso(P.boxCollegato); else avviso(P.boxNo);
  }

  function avviso(testo) {
    var d = document.createElement("div");
    d.id = "sn-detto";
    d.textContent = testo;
    var st = document.createElement("style");
    st.textContent = "#sn-detto{position:fixed;left:50%;transform:translateX(-50%);" +
      "bottom:18px;z-index:95;padding:9px 15px;border-radius:10px;font:500 13px/1.3 inherit;" +
      "background:var(--chip,#fff);color:var(--fg,#23211C);border:1px solid var(--line,#ddd);" +
      "box-shadow:var(--pop-shadow,0 6px 24px rgba(0,0,0,.2));max-width:min(92vw,420px)}";
    document.head.appendChild(st);
    document.body.appendChild(d);
    setTimeout(function () { if (d.parentNode) d.parentNode.removeChild(d); }, 5000);
  }

  /* ---- cosa scade, appena apri ----
     I promemoria vanno per email, e l'email per ora arriva solo a chi
     ha collegato il dominio: senza, chi si iscrive non riceve niente e
     non lo sa. Ma la scadenza e' scritta negli stick, e chi apre la
     bacheca ce l'ha davanti senza che serva nessun servizio esterno.
     Quindi si guarda qui, all'apertura, e si dice quanto c'e'.

     Non apre niente e non tocca niente: conta e lo dice. Chi vuole
     vedere quali, li ha li' - gli stick con una data si riconoscono. */

  function scadute() {
    var chiavi = NS + "postit-miei", ora = new Date(), n = 0;
    try {
      var miei = JSON.parse(localStorage.getItem(chiavi) || "[]");
    } catch (e) { return 0; }
    if (!miei || !miei.length) return 0;
    for (var i = 0; i < miei.length; i++) {
      var r = miei[i] && miei[i].rem;
      if (!r || !r.at) continue;
      var q = new Date(String(r.at).replace(" ", "T"));
      if (!isNaN(q) && q <= ora) n++;
    }
    return n;
  }

  function dilloSubito() {
    var n = scadute();
    if (!n) return;
    var P = parole();
    avviso(n === 1 ? P.unaScaduta : P.tanteScadute.replace("%d", n));
  }

  /* ---- "carica e riassumi", per chi il suo Box non l'ha collegato ----
     Il chip "Da Box" lo mostra l'app solo quando il server dice che
     c'e' una cartella da leggere. Ora che quella di casa e' chiusa a
     chi non e' di casa, al suo posto ci va l'invito: stesso punto,
     stessa forma di chip, e un clic porta al consenso di Box. Un posto
     vuoto non avrebbe detto a nessuno che la cartella si puo' avere. */

  function invitoBox() {
    var zona = document.getElementById("sZona"),
        chip = document.getElementById("sBox"),
        pannello = document.getElementById("sum");
    if (!zona || !chip || !pannello) return;
    var invito = document.createElement("button");
    invito.type = "button";
    invito.className = "chip";
    invito.id = "boxInvito";
    invito.hidden = true;
    invito.addEventListener("click", function () {
      location.href = "/api/box/collega";
    });
    chip.parentNode.insertBefore(invito, chip);
    /* Si guarda a ogni apertura, non una volta sola: uno puo' collegare
       Box in un'altra scheda e tornare qui senza ricaricare. */
    function guarda() {
      if (pannello.hidden) { invito.hidden = true; return; }
      fetch(con("/api/deposito")).then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) {
          if (!d || !d.serve_collegare || !d.puoi_collegare) { invito.hidden = true; return; }
          invito.textContent = parole().collegaBox;
          invito.hidden = false;
        }).catch(function () { invito.hidden = true; });
    }
    new MutationObserver(guarda).observe(pannello,
      {attributes: true, attributeFilter: ["hidden"]});
  }

  function avvia() { voci(); suoBox(); dettoDiBox(); invitoBox(); dilloSubito(); }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", avvia);
  } else {
    avvia();
  }
})();
