---
name: gate-pacchetti
description: >
  Attraversa il catalogo dei pacchetti opzionali per settore, spiegando ciascun pacchetto
  nel terminale e chiedendone l'attivazione una voce per volta. Riconosce dai fatti del
  progetto quali settori lo riguardano, dichiara il riconoscimento e lo fa correggere, poi
  propone i soli pacchetti dei settori riconosciuti, ognuno con che cosa fa, perché a questo
  progetto potrebbe servire e che cosa costa. Si esegue in inizializzazione, a ogni tornata
  di allineamento, e ogni volta che l'obiettivo del progetto cambia. Non installa nulla
  senza una risposta esplicita e non esegue mai git add, commit o push. La avvia da sé /riprendi
  quando `verifica-pacchetti.py --gate` dice «Gate dovuto». Il riconoscimento parte dalle misure
  di `verifica-pacchetti.py --settori` e le decisioni sui settori si registrano nel registro.
---

## Contesto del progetto (best-effort, pre-iniettato)

!`git log -1 --format="%h %ad %s" --date=short`

## Che cosa fa questa skill, e perché non è un elenco

Il catalogo `.claude/templates/PACKAGES.md` contiene più di ottanta voci opzionali. Un gate che le proponga tutte in fila è un gate che nessuno legge fino in fondo, e un gate che ne scelga tre a occhio nasconde le altre senza dirlo. Questa skill risolve il problema cambiando l'unità della domanda: si riconosce prima a quali settori il progetto appartiene, e si attraversano i soli settori riconosciuti. Un progetto appartiene tipicamente a due o tre settori su undici, quindi le domande restano pertinenti.

La fonte di verità di che cosa esista resta il catalogo, che va letto e non ricordato. Questa skill è la procedura, non il contenuto: se le due divergono, ha ragione il catalogo.

## Passo 1 - Raccogliere i fatti prima di ipotizzare

Il riconoscimento dei settori poggia su fatti del progetto, non su una impressione. Prima di qualunque domanda si guarda, in sola lettura, che cosa il progetto è già.

Il primo fatto è una misura, e la prende lo strumento:

```
python .claude/templates/tools/verifica-pacchetti.py --progetto . --template . --settori
```

Per ogni settore del catalogo stampa i segnali dichiarati in `.claude/templates/settori.json` con il valore misurato e la soglia, cioè file di codice tracciati, diagrammi `.mmd` e `.drawio` ovunque, file sotto `docs/` e `fonti/`, manifest di un progetto software, commit della storia e parole chiave della dichiarazione in testa a `CLAUDE.md`; poi la proposta, la decisione già registrata e quante voci del settore sono ancora senza decisione. Seguono la riga del trigger di `anonymization`, che non dipende dal settore, e le righe «Rifiuto da rivedere» per i pacchetti rifiutati il cui artefatto nel frattempo esiste. Prima del 2026-12-22 il riconoscimento era solo un giudizio dell'agente e non lasciava traccia, e ogni tornata ripartiva dall'impressione (audit del template, M4). I segnali sono euristiche dichiarate: la proposta si corregge con i fatti che seguono, non si accetta come verdetto.

Si legge `CLAUDE.md` se c'è, perché la sezione che dice che cosa sia il progetto è la dichiarazione più diretta dell'obiettivo. Si legge `.claude/memory/index.md` se c'è, per sapere a che punto è. Si guarda la forma della radice: quali linguaggi, se esista una cartella di documenti, se esista una cartella di fonti, se esistano già `tools/` e che cosa contenga. Si guarda se il repository abbia una storia lunga o sia appena nato, perché un progetto ereditato e uno greenfield hanno bisogni opposti. Si guarda se esista già un `.mcp.json` e quanti server dichiari, perché quel numero è il vincolo del settore delle integrazioni. E si guarda quali pacchetti siano già istanziati, cercando i loro file nella posizione che il catalogo dichiara.

Se il progetto è nuovo e questi fatti non esistono ancora, il fatto da usare è l'obiettivo dichiarato dall'utente, e in quel caso lo si chiede esplicitamente prima di proseguire, in una domanda sola: che cosa questo progetto deve fare, e che cosa produrrà.

## Passo 2 - Dichiarare i settori riconosciuti, e farsi correggere

Si presentano all'utente i settori riconosciuti, ciascuno con la misura o il fatto da cui lo si è riconosciuto, e i settori esclusi con la ragione dell'esclusione. Un settore già confermato o escluso in una tornata precedente si mostra con la sua decisione e non si richiede. La forma è breve e va scritta come una ipotesi, perché è una ipotesi: chi conosce il progetto è l'utente.

```
Settori riconosciuti per questo progetto

  Fondamenta e igiene          la storia git ha 180 commit e piu' di un autore
  Fonti e corpus documentali   esiste docs/fonti/ con 40 file, e SOURCES.md
  Scrittura e documentazione   il progetto produce prosa, 60 file .md tracciati

Settori esclusi

  Domini scientifici           il dominio non e' scientifico
  Apprendimento guidato        l'obiettivo dichiarato non e' imparare
  Voce e audio                 nessuna fonte parlata e nessuna produzione audio
  ...

Ne aggiungo o ne tolgo qualcuno?
```

Un settore che l'utente aggiunge si attraversa come gli altri. Un settore che l'utente toglie si salta, e l'esclusione si registra con la sua ragione: senza quella riga la tornata successiva riproporrà lo stesso settore alla stessa persona, e un gate che ripete diventa un gate che si impara a scorrere senza leggere. Ogni settore confermato o escluso si scrive nel registro, chiave `settori`, con la data di sistema e il motivo:

```
python .claude/templates/tools/verifica-pacchetti.py --progetto . --template . --conferma-settore sviluppo --motivo "57 file di codice e un pyproject.toml"
python .claude/templates/tools/verifica-pacchetti.py --progetto . --template . --escludi-settore voce --motivo "nessuna fonte parlata e nessuna produzione audio"
```

Gli identificativi sono le chiavi di `settori.json`. Lo strumento non riscrive una decisione identica, e risponde con la vista aggiornata e con la riga del gate. Da quella registrazione dipende il debito: un settore confermato, oppure proposto dalle misure e non escluso, è pertinente, e le sue voci senza decisione restano debito finché non vengono decise.

## Un rifiuto in blocco non copre i pacchetti il cui trigger non dipende dal settore

Il gate si attraversa per settore, ma il trigger di alcuni pacchetti non dipende dal settore del progetto: quello dell'anonimizzazione dipende da chi può leggere il repository e da chi appartengono i dati documentati, due condizioni che valgono insieme e che nessuna valutazione sulla dimensione della base di codice tocca. Un rifiuto in blocco al gate copre quindi in silenzio anche i pacchetti il cui trigger è soddisfatto, e dopo non se ne accorge nessun controllo. Misurato il 2026-10-28: un repository pubblico che documentava centoundici caselle di colleghi aveva liquidato l'intero catalogo con un giudizio sulla dimensione del codice. Ne segue che un rifiuto in blocco si registra pacchetto per pacchetto per quelli a trigger indipendente, e che quei pacchetti si riesaminano ogni volta che cambia la visibilità del repository o la natura dei dati documentati, non una volta sola all'inizializzazione. Quando la visibilità dichiarata in `CLAUDE.md` è pubblica o condivisa e la dichiarazione nomina materia di terzi, `--riepilogo` mette la riga «Priorità anonymization» subito dopo quella del template finché il pacchetto non è adottato, e la tornata comincia da lì.

## Passo 3 - Attraversare un settore per volta

Per ciascun settore riconosciuto si apre la sezione corrispondente del catalogo, si legge la frase che spiega a chi quel settore serve, e la si riporta all'utente prima delle righe: è quella frase a dire perché le domande che seguono hanno senso.

Poi, per ogni pacchetto del settore che il trigger della colonna "quando offrirlo" rende pertinente a questo progetto, si presenta la voce in tre frasi e nessuna di meno.

La prima dice che cosa fa il pacchetto, in linguaggio di chi lo userà e non in quello di chi lo ha scritto. La seconda dice perché a questo progetto potrebbe servire, e va legata a un fatto raccolto al Passo 1 invece che al trigger generico: non "utile ai progetti con molti documenti" ma "qui ci sono quaranta file sotto `docs/fonti/`". La terza dice che cosa costa, e il costo comprende le dipendenze esterne da installare, i token che un server MCP occupa a ogni turno anche quando non viene usato, il lavoro di istanziazione dove ci sono tabelle da sostituire, e soprattutto le capacità che il pacchetto duplicherebbe.

Quest'ultimo punto è quello che si dimentica e che fa danni. Dove il progetto abbia già quella capacità, in proprio o tramite un altro pacchetto, il pacchetto non si propone come aggiunta: si dice che il terreno è già coperto e si propone semmai di allineare ciò che c'è. Dove due pacchetti del catalogo coprano lo stesso terreno, si presentano insieme come una scelta fra due, mai come due domande separate, perché due sì consecutivi producono una duplicazione che nessuno ha deciso.

Le voci il cui campo «Quando offrirlo» inizia con «Non passa dal gate» seguono il canale indicato nel catalogo. Per esempio la skill di sistema `analisi-codice` arriva con l’allineamento e `separazione-ambienti` ha un suo gate. Il riepilogo le elenca nella riga «Sempre disponibili», insieme alle voci registrate `di-sistema`, e non vanno registrate come rifiutate. Le voci `di-account` non stanno in quella riga ma fra i «Non portabili».

Una riga «Rifiuto da rivedere» di `--settori` dice che un pacchetto rifiutato tratta un artefatto che il progetto ora ha, per esempio `diagrams` con file `.mmd`: la voce si ripropone al proprietario con quel fatto. Se il motivo del rifiuto già nomina l'artefatto, la decisione è stata presa sapendolo e la riga non compare.

Prima di chiedere si separano le voci in due gruppi, perché non tutte sono domande. Sono decise dai fatti le voci la cui risposta discende da come il progetto è fatto: un pacchetto già presente, uno che duplicherebbe una capacità che il progetto ha, uno il cui trigger manca. Queste l'agente le registra da sé con il fatto che le decide, e le mostra insieme in un riepilogo che il proprietario può correggere con una riga. Sono del proprietario le voci che dipendono da costo, gusto, dati privati, visibilità del repository o da un obiettivo che solo lui conosce, ed è solo su queste che ci si ferma a chiedere. La distinzione nasce da un gate di quindici domande numerate, ciascuna con la raccomandazione accanto, a cui il proprietario ha risposto che dove la scelta migliore discende dal progetto l'agente la deve prendere e basta (L-059 di un progetto istanziato, 2026-11-23).

Sulle voci del proprietario si chiede, e si aspetta una risposta esplicita. Un silenzio non è un sì, e nemmeno la pertinenza evidente lo è.

Quando il progetto richiede stato dell'arte, bibliografia scientifica, lettura di paper, confronto paper/codice o benchmark R&D, considera esplicitamente `academic-researcher` e presenta tre decisioni separabili: `openalex` per scoperta e metadati bibliografici, `paperqa2` per interrogare un corpus locale e `feynman` per ricerca e audit tramite CLI autonoma. Chiedi per ciascuno «sì», «no» o «non ora», sia in inizializzazione sia in allineamento quando la scelta non è già registrata. Spiega il costo concreto: OpenAlex richiede connessione MCP e accesso/budget OpenAlex; PaperQA2 richiede Python, modello e indice locale; Feynman richiede runtime, provider e controllo dei risultati. Non far sparire OpenAlex perché è stato scelto `academic-researcher`; se `academix` o `semantic-scholar-mcp` coprono già la scoperta, chiedi se mantenere, sostituire o affiancare il server esistente, mostrando duplicazione e costo. Le tre voci svolgono ruoli diversi e possono essere scelte indipendentemente. Il runbook di configurazione è in `.claude/templates/academic-researcher/INTEGRAZIONI-TOOL.md`.

## Passo 4 - Che cosa fare della risposta

Su un sì si istanzia seguendo il `README.md` del pacchetto quando è a cartella, mai ricostruendo il contenuto a memoria. Se un file di destinazione esiste già, si mostra la differenza invece di sovrascrivere. Se il pacchetto aggiunge o modifica una skill sotto `.claude/skills/` e il progetto ha `tools/sync-codex-skills.py`, si rigenerano i wrapper Codex e si verifica l'allineamento con `python tools/sync-codex-skills.py --check`; il wrapper non si scrive a mano. Subito dopo si mostra il recap d'uso, cioè i comandi e il flusso essenziali presi da quel README: un pacchetto installato di cui non si conoscono i comandi è un pacchetto che non verrà usato, e il recap costa tre righe.

Per `openalex`, `paperqa2` e `feynman`, un sì attiva il percorso pertinente del runbook: prepara la configurazione nel progetto, verifica la disponibilità del tool e annota versione, ambito del corpus e scelte di modello/provider nella memoria del progetto. Le credenziali e i token OAuth restano nel livello privato o nello store del client. Un sì a `academic-researcher` non vale come sì implicito a nessuno dei tre tool.

Su un no si registra il no. È l'altra metà della regola e vale quanto la prima: un promemoria esplicito che il pacchetto resta istanziabile in seguito, con la data e, se l'utente l'ha data, la ragione. Il posto dove registrarlo è il work log del progetto, oppure il registro delle decisioni se la scelta è architetturale, e vale qui la regola generale per cui l'agente aggiorna la memoria nello stesso giro, senza attendere una richiesta.

Su un "non ora" si registra allo stesso modo, distinguendolo da un no: sono due cose diverse alla tornata successiva.

## Passo 5 - Il vincolo sugli MCP, che attraversa i settori

I pacchetti di tipo MCP server compaiono in più settori, ma il loro vincolo è unico e si conta sul totale: non più di tre o quattro server nuovi per sessione, e non più di sei connessi in tutto. La ragione è che ogni server espone tool che occupano token nel contesto a ogni turno, anche se in quella sessione nessuno li usa, quindi il costo è fisso e si paga sempre.

Ne segue una conseguenza operativa per questa skill: il conteggio si tiene attraverso i settori e non dentro ciascuno, e quando il tetto è raggiunto lo si dice, invece di proporre il settimo server e lasciare che sia l'utente ad accorgersene. Si preferisce sempre l'implementazione ufficiale del vendor rispetto a un fork community non verificato, e i server che recuperano contenuto web o documenti esterni si esaminano prima di concedere loro permessi di scrittura, perché sono vettori di prompt injection.

## Passo 6 - Chiudere dichiarando che cosa è cambiato

Ogni scelta si registra anche in `.claude/pacchetti.json`, con `versione: 1` e una mappa `pacchetti`: per ciascun nome si scrivono `stato` (`adottato`, `rifiutato`, `rimandato`, `di-sistema` o `di-account`), data e motivo. `di-sistema` vale per una skill che arriva con l'allineamento in ogni progetto, `di-account` per uno strumento installato sull'account e non nel progetto: nessuno dei due è un rifiuto, e il secondo il riepilogo lo segnala come non portabile, perché un clone su un'altra macchina o un altro account non lo ritrova. Un'adozione registrata come «già in uso a livello di account» finisce nella stessa riga. I registri scritti prima del 2026-12-22 usano ancora `rifiutato` per questi casi: `--migra-stati` stampa la proposta di conversione e non scrive niente, e propone `di-account` per una voce adottata solo quando il motivo registrato dice che vive sull'account, e la conversione si fa a mano dopo che il proprietario l'ha letta. Per un pacchetto adottato si conserva l'elenco `file`, con coppie `origine` relativa al template e `destinazione` relativa al progetto; una destinazione sotto `.claude/templates/` è soltanto un modello e non conta come istanza. Il registro non contiene valori privati, credenziali o percorsi di altre macchine. Le ricette comuni pubblicate in `.claude/templates/pacchetti-istanza.json` evitano di ripetere l'elenco, ma non sostituiscono la decisione del proprietario.

I pacchetti che `verifica-pacchetti.py --riepilogo` dà come presenti ma mai registrati, cioè installati prima che il registro esistesse o a mano, non si ripropongono come nuovi: si mostrano tutti insieme e si chiede soltanto se registrarli come adottati, con la data di oggi e il motivo «già in uso».

Prima di dichiarare concluso il gate eseguire `python .claude/templates/tools/verifica-pacchetti.py --progetto . --template .`: distingue adozione, presenza dei file, configurazione privata e richiamo ai controlli. Una configurazione presente non equivale a un controllo collaudato. Registri assenti restano scelte non censite; non si trasformano in rifiuti o autorizzazioni dedotte. `allinea` ripristina i file mancanti dei pacchetti dichiarati adottati usando lo stesso confronto e gli stessi conflitti degli altri file, e riporta il lavoro di istanziazione ancora aperto oltre al risultato della propagazione.

Per ultimo si registra la tornata con `python .claude/templates/tools/verifica-pacchetti.py --progetto . --template . --registra-tornata --viste "nome-uno,nome-due"`, dove `--viste` elenca le sole voci davvero presentate al proprietario, cioè quelle dei settori attraversati; lo strumento scrive in `tornate` la data di sistema, la fotografia del catalogo di quel momento, che serve a riconoscere le voci nuove della tornata successiva, e accanto l'elenco delle voci viste, e risponde con la riga del gate. La riga del gate usa poi `--viste` per dire quante voci pertinenti senza decisione nessuna tornata ha mai presentato, e una tornata rifatta nello stesso giorno sulla stessa fotografia si fonde con la precedente invece di accodarsi. Senza `--viste` registra la sola fotografia come prima, ma dal 2026-12-22 nessuna delle due forme basta più a mettere in pari il gate: il debito comprende le voci dei settori pertinenti senza decisione, e la riga dice anche quante voci del catalogo non sono mai state decise. Prima una tornata segnava come viste anche le voci dei settori mai attraversati, e un progetto con 94 voci mai decise risultava in pari (audit del template, M4). Senza questo passo la tornata non lascia traccia leggibile da una macchina: il gate propone solo i settori riconosciuti, quindi i pacchetti degli altri settori restano senza decisione, e la sessione successiva direbbe di nuovo dovuta una tornata appena fatta. La registrazione è ciò che rende possibile l'opposto, cioè che l'apertura di una sessione, e la ricevuta di ogni allineamento anche in blocco, dicano dovuta una tornata quando il catalogo ha voci nuove dopo l'ultima (L-002 di un progetto istanziato, 2026-11-20: un progetto di novanta commit allineato in blocco non aveva mai fatto una tornata, e niente lo diceva).

Alla fine si consegna un riepilogo in quattro righe: quali settori sono stati attraversati, quali pacchetti sono stati attivati con che cosa hanno istanziato, quali sono stati rifiutati o rimandati, e quali file il gate ha scritto. L'ultima riga è il presidio della regola per cui ciò che si dice in sessione si scrive anche su disco, e se manca vuol dire che il gate è rimasto in chat.

I comandi git restano manuali dell'utente: il gate prepara i file e non committa.

## Riesecuzione, che è il caso normale e non l'eccezione

Questa skill non è un passo dell'inizializzazione soltanto. Si riesegue a ogni tornata di allineamento, e la ragione è che entrambe le cose che la governano cambiano nel tempo: il catalogo cresce, e il progetto diventa qualcosa che all'inizio non era. Un progetto che a gennaio non raccoglieva fonti e a marzo ne raccoglie ha cambiato settore senza che nessuno lo abbia dichiarato, e un gate eseguito una volta sola non se ne accorgerà mai.

Alla riesecuzione si riparte dai settori e si dichiara che cosa è cambiato rispetto alla volta precedente: quali settori sono nuovi, quali pacchetti sono comparsi nel catalogo da allora, e quali decisioni prese l'altra volta restano valide. Le voci già decise non si ripropongono come domande nuove: se ne mostra la decisione, e si chiede soltanto per quelle il cui presupposto è cambiato. Un pacchetto rifiutato quando il progetto non aveva ancora una certa caratteristica torna proponibile quando quella caratteristica compare, e dirlo esplicitamente è il modo in cui il gate resta utile alla terza tornata invece di diventare rumore.
