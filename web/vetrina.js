/* Le bacheche d'esempio: quelle che i giudici aprono senza iscriversi.
 *
 * Tre mestieri - una studentessa di giurisprudenza americana, chi scrive
 * software, chi lavora in proprio - perche' una bacheca sola non dice se
 * lo strumento serve anche a chi fa un altro lavoro. Ognuna ha una vista
 * disposta a mano: lo stick su cui sta lavorando grande e aperto, gli
 * altri piccoli intorno. E' la cosa che in una schermata spiega a cosa
 * serve una vista.
 *
 * Prima qui dentro era tutto spento: niente "+", niente matita, niente
 * cestino. L'idea era che chi prova i comandi finisce per chiedersi se
 * ha rotto qualcosa invece di leggere. Sbagliata: una bacheca che non si
 * tocca non fa capire cosa si prova a usarla, e i dati sono una copia
 * nel browser di chi guarda - rompere non si puo'.
 *
 * Adesso funziona tutto quello che funziona senza server: scrivere uno
 * stick, cambiarlo, buttarlo, aprirlo, ingrandirlo, spostarlo, fare una
 * vista, un gruppo, una categoria, cambiare tema e lingua. Quello che
 * non funziona e' l'agente: la scintilla, l'appunto, la voce, i
 * consumi. Non e' un limite tecnico, e' che l'agente lavora sulla
 * bacheca vera e costa; qui dice come si fa ad averlo.
 *
 * Gira prima dell'IIFE dell'app, come sincronizza.js: riempie
 * localStorage mentre l'app non e' ancora partita, cosi' lei trova
 * tutto gia' al suo posto e non deve sapere niente di noi.
 */
(function () {
  "use strict";

  var DATI = window.snEsempio;                 /* lo mette costruisci.py */
  if (!DATI) return;

  /* Lo spazio sta DAVANTI al nome, non in mezzo: l'app fa NS + chiave.
     Scritto al contrario, i dati finiscono in chiavi che l'app non
     guarda mai - e la pagina si apre sui suoi esempi come se noi non
     avessimo scritto niente. */
  var SPAZIO = document.documentElement.getAttribute("data-spazio") || "";
  var P = SPAZIO + "postit-";

  function metti(k, v) {
    try { localStorage.setItem(P + k, v); } catch (e) { /* sandbox: pazienza */ }
  }
  function leggi(k) {
    try { return localStorage.getItem(P + k); } catch (e) { return null; }
  }

  /* Si scrive una volta sola. Se uno torna dopo aver scritto uno stick o
     spostato una vista, trova la bacheca come l'aveva lasciata invece di
     vedersela rifare sotto. */
  if (leggi("miei") === null) {
    metti("miei", JSON.stringify(DATI.miei || []));
    metti("gruppi", JSON.stringify(DATI.gruppi || []));
    metti("categorie", JSON.stringify(DATI.categorie || []));
    metti("viste", JSON.stringify(DATI.viste || []));
    if (DATI.vista) metti("vista", DATI.vista);
    /* "gli esempi li ho gia' messi io": senza questo l'app, trovando
       uno spazio che non ha mai visto, ci appiccica sopra i suoi
       pacchetti dimostrativi - e la vetrina si apre su quelli invece
       che sul lavoro dell'agente. E' la stessa chiave che l'app si
       scrive da sola quando l'onboarding e' andato a buon fine. */
    metti("esempi", "4");
  }

  /* Le altre bacheche d'esempio, nel menu, nel mucchietto delle
     bacheche: e' li' che uno le cerca, e il segno di spunta dice quale
     sta guardando. Niente barre nostre sopra l'app: una striscia in piu'
     sposterebbe il suo layout e la bacheca non si vedrebbe piu' com'e'
     davvero. L'elenco lo scrive costruisci.py. */
  var ALTRE = window.snEsempi || [];
  var IO = document.documentElement.getAttribute("data-esempio") || "";
  window.snVoci = (window.snVoci || []).concat(ALTRE.map(function (x) {
    return {
      voce: x.nome, chiave: "bacheche", ck: x.slug === IO,
      fai: function () { location.href = x.dove; }
    };
  }));

  /* ----------------------------------------------------------------
     Il muro dell'agente.

     L'app accende la scintilla, l'appunto e la voce solo se trova un
     data-api: senza, quei pulsanti restano nascosti e qui non ci
     sarebbe niente da premere, quindi niente da spiegare. Allora un
     data-api glielo diamo, ma e' un indirizzo che non esiste: i
     comandi compaiono, e noi li fermiamo prima che partano.
     ---------------------------------------------------------------- */
  var FINTA = "https://agente.esempio.invalid";
  document.documentElement.setAttribute("data-api", FINTA);

  var TESTI = {
    en: { tit: "The agent works on your board",
          txt: "Reading your files, your voice notes and your Box folder is the part that runs on the server. Create an account and it fills your board, not this one.",
          si: "Create an account", no: "Keep looking around" },
    it: { tit: "L'agente lavora sulla tua bacheca",
          txt: "Leggere i tuoi file, le tue note vocali e la tua cartella di Box e' la parte che gira sul server. Fatti un account e riempie la tua bacheca, non questa.",
          si: "Fatti un account", no: "Continua a guardare" }
  };
  function testi() {
    return TESTI[leggi("lingua") === "it" ? "it" : "en"];
  }

  var stile = document.createElement("style");
  stile.textContent = [
    /* Niente colori nostri: le stesse variabili dell'app, cosi' il muro
       sta nel tema chiaro e in quello scuro senza saperne niente. */
    "#vetMuro{position:fixed;inset:0;z-index:9000;display:none;align-items:center;",
    "  justify-content:center;background:rgba(0,0,0,.45);padding:16px}",
    "#vetMuro.on{display:flex}",
    "#vetMuro > div{background:var(--bg);color:var(--fg);border:1px solid var(--line);",
    "  border-radius:14px;padding:20px;max-width:380px;width:100%;",
    "  box-shadow:0 10px 40px rgba(0,0,0,.3)}",
    "#vetMuro h2{margin:0 0 8px;font-size:1.05rem}",
    "#vetMuro p{margin:0 0 16px;line-height:1.45}",
    "#vetMuro .righe{display:flex;gap:8px;flex-wrap:wrap}",
    "#vetMuro a,#vetMuro button{font:inherit;border-radius:9px;padding:9px 13px;",
    "  border:1px solid var(--line);background:var(--bg);color:var(--fg);",
    "  cursor:pointer;text-decoration:none}",
    "#vetMuro a{background:var(--fg);color:var(--bg);border-color:var(--fg)}"
  ].join("\n");
  (document.head || document.documentElement).appendChild(stile);

  var muro = null;
  function fai_muro() {
    if (muro) return muro;
    var t = testi();
    muro = document.createElement("div");
    muro.id = "vetMuro";
    muro.innerHTML =
      '<div role="dialog" aria-modal="true">' +
      '<h2></h2><p></p><div class="righe">' +
      '<a href="/"></a><button type="button"></button>' +
      '</div></div>';
    muro.querySelector("h2").textContent = t.tit;
    muro.querySelector("p").textContent = t.txt;
    muro.querySelector("a").textContent = t.si;
    muro.querySelector("button").textContent = t.no;
    muro.querySelector("button").addEventListener("click", function () {
      muro.classList.remove("on");
    });
    muro.addEventListener("click", function (e) {
      if (e.target === muro) muro.classList.remove("on");
    });
    document.body.appendChild(muro);
    return muro;
  }
  function mostra_muro() {
    var m = fai_muro(), t = testi();
    /* la lingua puo' essere cambiata dopo averlo costruito */
    m.querySelector("h2").textContent = t.tit;
    m.querySelector("p").textContent = t.txt;
    m.querySelector("a").textContent = t.si;
    m.querySelector("button").textContent = t.no;
    m.classList.add("on");
    m.querySelector("button").focus();
  }

  /* I comandi dell'agente: la scintilla, l'appunto, la voce, e i consumi
     nel menu. Si fermano al clic, in fase di cattura, prima che l'app
     apra il suo pannello: cosi' non parte nessuna chiamata e non c'e'
     niente da annullare. */
  var SUOI = "#sumBtn,#notaBtn,#voceBtn,#vagBtn,#menu [data-m=\"consumi\"],#menu [data-m=\"onboarding\"]";
  document.addEventListener("click", function (e) {
    var t = e.target;
    if (!t || !t.closest) return;
    if (t.closest("#vetMuro")) return;
    if (t.closest(SUOI)) {
      e.preventDefault();
      e.stopPropagation();
      mostra_muro();
    }
  }, true);

  /* Rete di sicurezza: se un giorno un comando dell'agente parte da
     un'altra strada, la chiamata non deve uscire da qui ne' restare
     appesa in silenzio. L'indirizzo non esiste, quindi al massimo
     fallirebbe da sola - ma il muro e' una risposta migliore di un
     errore di rete. */
  var vero_fetch = window.fetch;
  window.fetch = function (r) {
    var u = typeof r === "string" ? r : (r && r.url) || "";
    if (u.indexOf(FINTA) === 0) {
      mostra_muro();
      return new Promise(function () { /* appesa: l'app non la mostra mai */ });
    }
    return vero_fetch.apply(window, arguments);
  };
  var VeroWS = window.WebSocket;
  if (VeroWS) {
    window.WebSocket = function (u) {
      if (String(u || "").indexOf("agente.esempio.invalid") > -1) {
        mostra_muro();
        throw new Error("l'agente non gira nell'esempio");
      }
      return new VeroWS(u, arguments[1]);
    };
    window.WebSocket.prototype = VeroWS.prototype;
  }
}());
