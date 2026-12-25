---
name: security-review
description: Audit di sicurezza difensivo su auth, validazione input, protezione dati, dipendenze e configurazione. Attiva su richieste come "security review", "controllo sicurezza", "audit". Nota: nel progetto mette in ombra l'eventuale skill nativa omonima di Claude Code.
---

# Security review (skill di progetto)

Esegui un audit di sicurezza difensivo sul codice indicato. Questa è la variante di progetto, versionata col repository: se la CLI offre la skill nativa `/security-review` e non serve un processo personalizzato, quella resta preferibile; per l'audit in contesto isolato esiste anche l'agente `security-auditor` del pacchetto `subagent-template` (vedi README del pacchetto `dev-skills`).

## Checklist

1. Autenticazione e autorizzazione: sessioni, token e scadenze; controllo dei permessi ripetuto per ogni endpoint e ogni operazione sulle risorse, lato server.
2. Validazione degli input: sanitizzazione e whitelist su tutto ciò che arriva dall'esterno; protezione da injection SQL, command e path traversal, e da XSS[^1].
3. Protezione dei dati: nessun secret in chiaro, cifratura a riposo e in transito dove pertinente, log senza dati sensibili, messaggi di errore senza dettagli interni.
4. Dipendenze: vulnerabilità note con l'audit del gestore di pacchetti che il progetto usa davvero, riconosciuto dal lockfile presente (`yarn audit` con `yarn.lock`, `npm audit` con `package-lock.json`, `pnpm audit`, `pip-audit`), versioni obsolete o non pinnate. L'audit di un altro gestore non legge le dipendenze e risponde come se non ci fossero avvisi: in un progetto `yarn`, `npm audit` filtrato su una libreria ha dato «nessun avviso» su una versione che `yarn audit` dava affetta da una vulnerabilità alta. La forma grezza della risposta si guarda almeno una volta, e lo stesso controllo si fa prima di aggiungere una dipendenza, scegliendo la versione fra quelle senza avvisi.
5. Configurazione: CORS[^2], header di sicurezza, default pericolosi, file esposti per errore. Una Content-Security-Policy non si scrive dall'inventario delle origini letto nel sorgente, che misura che cosa chiama il codice del progetto e non che cosa chiamano a runtime gli script di terzi che carica: prima di applicarla la si pubblica in sola segnalazione e si raccolgono le violazioni aprendo davvero le pagine, anche con una sonda headless sulle pagine raggiungibili senza credenziali.

Un vincolo scritto nelle regole di accesso del database ferma il client, ma non gli script e le funzioni che scrivono con credenziali di amministrazione, che da quelle regole non passano. Quando una decisione vieta di salvare un dato in una forma, per esempio una password in chiaro, si verificano tutti i punti di scrittura, e la metà che le regole non coprono si chiude con una prova strutturale sui sorgenti: elenca i file che toccano quella raccolta, verifica di averne trovati, così da non passare a vuoto, e cade se una riga torna a scrivere il campo vietato, con un elenco chiuso di eccezioni dichiarate. Nel caso osservato quattro script di creazione continuavano a scrivere la password in chiaro e nessuna prova delle regole poteva vederlo (L-092 di un progetto istanziato, 2026-12-09).

Un filtro che toglie i dati personali dagli eventi di errore nel codice client non vede le segnalazioni che il browser compone da sé, cioè i rapporti della Content-Security-Policy, della Reporting API e di NEL, che portano l'indirizzo della pagina, il referrer e la risorsa bloccata così come sono. Se un indirizzo contiene un identificativo di persona, il filtro va anche nel punto server che riceve o inoltra quei rapporti, con una prova che lo esercita, e la lista delle rotte che il filtro tratta come pubbliche si lega con una prova alla lista delle rotte dell'app, altrimenti una rotta nuova finisce riscritta o una rotta personale finisce inviata. Il caso osservato riguardava l'inoltro dei rapporti a un servizio di raccolta errori, trovato rileggendo la scheda della privacy contro il codice (L-120 di un progetto istanziato, 2026-12-11).

## Output e vincoli

Report per severità con descrizione, impatto, file e riga, remediation proposta. Nessuna modifica automatica al codice. Solo identificazione e fix difensivi: non generare exploit funzionanti né tecniche offensive. Nessuna operazione git.

[^1]: *XSS*, Cross-Site Scripting - iniezione di script eseguiti nel browser di un altro utente attraverso input non sanificato.
[^2]: *CORS*, Cross-Origin Resource Sharing - politica del browser che governa quali origini possono chiamare le API; una configurazione troppo permissiva espone le API a siti terzi.
