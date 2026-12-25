# Profilo di stack: React (frontend, dashboard)

> Regola modulare istanziata dal pacchetto `stack-profiles` come `stack-profile.md`. Prescrive le convenzioni con cui si scrive il codice di questo stack; la descrizione dello stack reale del progetto resta nella scheda `context/STACK.md`. Adattare i comandi agli strumenti reali del progetto alla prima istanziazione.

## Componenti e stato

Componenti funzionali con hooks. Lo stato locale vive in `useState` o `useReducer`; quando il passaggio di prop attraversa più di due livelli si valuta un contesto o uno store, invece di accettare il prop drilling. Negli artifact destinati a claude.ai non si usano `localStorage` né `sessionStorage`, che lì non sono disponibili: lo stato resta in memoria.

## Data fetching e stati dell'interfaccia

Ogni fetch gestisce esplicitamente i tre stati loading, error ed empty, senza lasciare che l'interfaccia li confonda con lo stato pieno. Gli errori mostrati all'utente sono utili e non tecnici; il dettaglio tecnico va nel log.

## Accessibilità

Le label sono associate ai controlli, i ruoli ARIA[^1] si usano dove la semantica nativa non basta, e il focus si gestisce esplicitamente nelle interazioni che spostano il contesto (dialoghi, navigazioni, notifiche). L'accessibilità si verifica durante lo sviluppo, non a posteriori.

## Test

Con Testing Library si testa il comportamento visibile all'utente, non l'implementazione: si interroga il DOM per ruolo e testo, non per classi o struttura interna, così i test sopravvivono ai refactor.

La query per ruolo ha però un costo che cresce con l'albero: `getByRole` calcola ruoli e nomi accessibili di tutto il DOM a ogni chiamata, e su un componente con molte righe di una libreria di interfaccia una sola query può costare secondi. Il ruolo resta la query giusta quando ciò che la prova misura è proprio l'accessibilità; altrove si sceglie la query per ciò che la prova misura, cioè testo o etichetta, e si cronometra la suite prima e dopo il cambio. Caso: una suite su un elenco modificabile è scesa da 112 a 52 secondi cercando per testo e per etichetta i campi che non andavano provati per ruolo (L-076 di un progetto istanziato, 2026-12-05).

Con Jest e jsdom, senza la condizione `browser` nella risoluzione dei pacchetti, un SDK che pubblica una build per Node e una per il browser viene caricato nella build per Node, che può chiedere globali di Node assenti in jsdom come `TextEncoder` o `ReadableStream`. Aggiungerle una alla volta in un file di avvio fa passare la suite eseguendo nel browser finto codice scritto per il server; la correzione è mappare con `moduleNameMapper` i pacchetti dell'SDK sulla loro build per il browser, che è quella che l'applicazione spedisce. Lo stesso aggiornamento di versione maggiore si misura anche sul peso del pacchetto servito, non solo sulle prove verdi. Caso: un SDK portato alla versione maggiore successiva lasciava otto suite che non partivano, risolte con tre righe di mappa dopo aver tolto un primo polyfill, e la versione maggiore ancora dopo aggiungeva il 16 per cento al pacchetto servito senza togliere avvisi dal browser (L-079 di un progetto istanziato, 2026-12-07).

## Prima di committare

Lint, typecheck (se TypeScript) e test verdi, diff rivisto, nessun secret in stage. Il commit resta manuale dell'utente, secondo la regola generale del sistema.

[^1]: *ARIA*, Accessible Rich Internet Applications - insieme di attributi HTML che comunicano semantica e stato dei componenti alle tecnologie assistive.
