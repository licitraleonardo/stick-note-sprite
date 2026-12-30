/* La bacheca d'esempio: quella che i giudici aprono senza iscriversi.
 *
 * Non e' una demo finta. Gli stick qui dentro li ha scritti l'agente
 * davvero, leggendo una cartella Box: un PDF di noleggio, due note
 * vocali di un sopralluogo, gli appunti di un avvio di progetto. Il
 * salvataggio e' stato ripulito - cinque gruppi invece di undici, tre
 * viste con un nome invece di tredici senza - e congelato in un file.
 *
 * Due cose la distinguono dalla bacheca vera:
 *   - i dati stanno nel suo spazio (data-spazio="esempio"), quindi non
 *     toccano la bacheca di nessuno;
 *   - si guarda e basta. Niente "+", niente matita, niente cestino.
 *     Non per difendere i dati - sono una copia nel browser di chi
 *     guarda - ma perche' una bacheca d'esempio con i comandi accesi
 *     invita a provarli, e chi prova finisce per chiedersi se ha rotto
 *     qualcosa invece di leggere quello che l'agente ha scritto.
 *
 * Gira prima dell'IIFE dell'app, come sincronizza.js: riempie
 * localStorage mentre l'app non e' ancora partita, cosi' lei trova
 * tutto gia' al suo posto e non deve sapere niente di noi.
 */
(function () {
  "use strict";

  var DATI = window.snEsempio;                 /* lo mette costruisci.py */
  if (!DATI) return;

  /* Lo spazio sta DAVANTI al nome, non in mezzo: l'app fa NS + chiave,
     e la copia di giurisprudenza usa data-spazio="giurisprudenza:".
     Scritto al contrario, i dati finiscono in chiavi che l'app non
     guarda mai - e la pagina si apre sui suoi esempi come se noi non
     avessimo scritto niente. */
  var SPAZIO = document.documentElement.getAttribute("data-spazio") || "";
  var P = SPAZIO + "postit-";

  function metti(k, v) {
    try { localStorage.setItem(P + k, v); } catch (e) { /* sandbox: pazienza */ }
  }
  function c_e(k) {
    try { return localStorage.getItem(P + k) !== null; } catch (e) { return false; }
  }

  /* Si scrive una volta sola. Se uno torna dopo aver aperto uno stick o
     cambiato vista, trova la bacheca come l'aveva lasciata invece di
     vedersela rifare sotto. */
  if (!c_e("miei")) {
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

  /* Si guarda e basta. Lo facciamo da qui e non dentro l'app: l'app non
     ha una modalita' "sola lettura" e non deve averla per colpa nostra. */
  var stile = document.createElement("style");
  stile.textContent = [
    "#fab,#creaBtn{display:none !important}",
    ".card .acts,.card .piu,.card .nasc,.card .fix{display:none !important}",
    ".vtas,.gx,.cx{display:none !important}",
    "#menu [data-m=\"onboarding\"],#menu [data-m=\"chiave\"]{display:none !important}",
    ".vnew{display:none !important}"
  ].join("\n");
  (document.head || document.documentElement).appendChild(stile);

  /* Il CSS nasconde i pulsanti; la tastiera no. Senza questo, Invio su
     uno stick lo apre in scrittura e la vetrina diventa un editor. */
  document.addEventListener("keydown", function (e) {
    var t = e.target || {};
    var scrive = t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable;
    if (scrive) return;
    var k = e.key;
    if (k === "n" || k === "N" || k === "e" || k === "E" ||
        k === "Delete" || k === "Backspace") {
      e.stopPropagation();
    }
  }, true);
}());
