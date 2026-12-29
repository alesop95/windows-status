# Lezioni per il template

> Le lezioni nate in questo progetto che valgono oltre il progetto, cioè che passano le due domande della sezione 16 di `.claude/PROJECT-SYSTEM.md`: restano vere tolti i nomi propri, e non sono già nella testa di chi lavora bene. Una voce per lezione, creata con `python .claude/templates/tools/lezioni-template.py nuova` nel giro di lavoro in cui la lezione nasce. Lo stato non si scrive qui: una lezione è recepita quando il template la elenca in `.claude/templates/lezioni-recepite.json`, che arriva con l'allineamento.

Adottato il: 2026-10-26

## L-001 - 2026-10-26 - Una chiamata di sistema senza timeout proprio va messa dietro un tetto di tempo

Get-Volume, Get-Partition e Get-Disk non hanno un timeout: passano da un provider che per rispondere enumera tutti i dischi, quindi un solo dispositivo guasto le blocca per sempre, anche se con la domanda non c'entra niente. Uno script che le usa in una guardia non fallisce, si ferma: 42 minuti con zero CPU, zero I/O, nessun log e nessun codice di uscita, e l'unico modo di accorgersene è guardare l'elenco dei processi. La chiamata si esegue in un runspace o in un processo separato con un tetto di tempo, e la scadenza si tratta come esito a sé stante: non lo so non è assente e non è pieno, e confonderli manda a cercare il guasto nel posto sbagliato. Vale per ogni operazione di inventario che dovrebbe essere istantanea: se si appende, il guasto sta in ciò che sta enumerando, non nel soggetto dell'indagine.

## L-002 - 2026-10-26 - Uno stub sul confine che si vuole provare rende i test ciechi proprio lì

Per isolare una chiamata lenta si introduce un punto di aggancio che i test sostituiscono. Se quel punto coincide con il confine tecnico da verificare, per esempio fra due runspace o fra due processi, gli stub restituiscono valori già pronti e il confine non viene mai percorso: i test restano verdi ed esattamente ciechi dove serviva vedere. Il punto di aggancio va messo a monte del confine, e almeno una verifica deve attraversarlo per davvero contro il sistema reale, anche solo in sola lettura.

## L-003 - 2026-10-26 - Una prova dal vivo fatta a sistema guasto non esercita il caso in cui funziona

Una correzione è stata verificata contro il sistema reale mentre il guasto era ancora presente: il codice usciva per timeout e la prova è passata. Il percorso in cui la chiamata riesce non era mai stato eseguito, e conteneva un difetto che ha bloccato la prima esecuzione vera. Una verifica fatta nella condizione anomala copre solo quel ramo. Prima di dichiarare chiuso un intervento si esercita anche il ramo normale, e se la condizione anomala non si riproduce a comando è il ramo normale ad avere la precedenza.

## L-004 - 2026-10-26 - Un oggetto che attraversa un confine perde le proprietà calcolate da un adattatore

Le parole Healthy, OK ed exFAT non stanno nell'oggetto restituito da Get-Volume: le produce l'adattatore di tipi del modulo Storage, che vive nel runspace in cui il modulo è caricato. Spostando la chiamata in un runspace separato, l'oggetto torna a un chiamante che quel modulo non lo ha importato e restano i codici grezzi 0, 2 e 16, così un confronto con le stringhe boccia un volume sano. Quando un valore attraversa un confine di runspace, di processo o di serializzazione, si proietta in un tipo semplice dalla parte in cui l'adattatore esiste, invece di passare l'oggetto vivo e sperare che le proprietà calcolate sopravvivano.

## L-005 - 2026-10-26 - Un log tace anche su ciò che non si impegna a registrare

setupapi.dev.log registra installazioni e rimozioni di dispositivo, ma non lo scollegamento fisico di un dispositivo già installato, che è una surprise removal gestita dal PnP e non lascia righe. Chi lo interroga per datare una rimozione trova silenzio e lo legge come assenza del fatto. Prima di concludere qualcosa da un'assenza in un log si stabilisce a che cosa quel log si impegna: un log è una promessa su cosa registra, e la promessa va letta prima dei dati.

## L-006 - 2026-10-26 - Un identificativo che sembra unico può essere un segnaposto di fabbrica

Il numero di serie di una chiavetta può non identificare nulla: molti controller flash anonimi espongono di fabbrica un segnaposto, una sequenza ordinata di caratteri uguale su tutti gli esemplari, e il sistema operativo non distingue quel supporto da qualunque altro dello stesso lotto. Ogni regola che lega configurazione a identità di dispositivo, cioè riservazioni di lettera, liste di consenso, criteri e licenze, appoggiata a un identificativo del genere non è sbagliata: è mal definita, perché un altro dispositivo eredita il posto. L'unicità si verifica prima di costruirci sopra, non dopo il primo comportamento strano.

## L-007 - 2026-10-26 - Chi è escluso da una risorsa non sa niente, chi la tiene sa tutto

Per mezza giornata l'indagine ha chiesto perché un programma non ottenesse la lettera che chiedeva, e la risposta stava in chi la teneva e non la rilasciava. Davanti a una contesa la domanda produttiva non è perché il richiedente fallisce, ma chi detiene la risorsa e perché non la molla. Vale per lettere di unità, porte, lock, mutex e nomi di file: il richiedente vede solo il proprio fallimento, il detentore ha tutto il contesto.

## L-008 - 2026-10-26 - Due cause che competono per lo stesso effetto si ordinano con un testimone, non con un argomento

Due sessioni hanno agito sullo stesso guasto nello stesso minuto, un distacco fisico di un dispositivo e una modifica al registro, ed entrambe si attribuivano lo sblocco. A ordinarle non è stato un ragionamento di plausibilità ma un terzo evento indipendente datato al millisecondo, che cadeva fra le due e ne escludeva una. Quando due interventi ravvicinati rivendicano lo stesso effetto si cerca un evento che non sia nessuno dei due e lo si data alla risoluzione più fine disponibile.

## L-009 - 2026-10-26 - Un dato ambiguo letto dentro l'ipotesi corrente è l'errore più frequente di un'indagine

Su nove errori dichiarati da due sessioni indipendenti, la maggioranza ha la stessa forma: un dato ambiguo interpretato dentro l'ipotesi già in testa, invece che confrontato con le altre ipotesi che lo spiegherebbero altrettanto bene. Un volume a zero byte letto come mount fantasma del programma sotto indagine era il supporto guasto; un errore attribuito a un dispositivo per il suo numero di disco era di un altro, perché quel numero si riusa quando un supporto viene staccato. Non si corregge con più prudenza: davanti a ogni dato ambiguo si chiede che cos'altro produrrebbe esattamente questa osservazione.

## L-010 - 2026-10-26 - Il blocco non lo produce il dispositivo guasto, lo producono i componenti che gli si buttano addosso

Un supporto di archiviazione che non risponde non congela da solo il sistema operativo. Nell'istante in cui compare una lettera di unità, quattro componenti gli vanno addosso senza che nessuno clicchi niente: AutoPlay che apre il volume per decidere cosa proporre, la shell che genera le anteprime, l'indicizzatore e l'antivirus. Su un supporto sano finiscono in millisecondi; su uno che non risponde restano tutti in attesa, e poiché sono componenti di sistema si portano via la sessione interattiva. Togliendoli di mezzo, lo stesso supporto che mezz'ora prima aveva congelato la macchina si è montato in 6 secondi e ha consegnato tutti i suoi file. Davanti a un dispositivo che fa cadere il sistema, la domanda non è solo cosa ha il dispositivo ma chi lo sta interrogando a nostra insaputa.

## L-011 - 2026-10-26 - Su un supporto che cede, zero tentativi di ripetizione è la differenza fra saltare e appendersi

Gli strumenti di copia ripetono per default le letture fallite, con attese fra un tentativo e l'altro: è giusto su un supporto sano, dove un errore è transitorio. Su un supporto che sta cedendo è la rovina, perché ogni settore illeggibile costa minuti di attesa invece di essere saltato, e il recupero non arriva mai in fondo nella finestra in cui il dispositivo regge ancora. Si copia con zero tentativi e zero attesa, in robocopy /R:0 /W:0, e senza letture parallele, perché su un controller in difficoltà peggiorano le cose. Si prende tutto ciò che il supporto riesce a dare e si lascia che il log elenchi il resto.

## L-012 - 2026-10-26 - Una premessa riferita a voce e mai verificata può reggere un'indagine intera

Un'indagine di tre giorni, condotta da due agenti che si correggevano a vicenda, è stata costruita sopra una frase dell'utente mai messa in discussione, cioè che un certo materiale stesse su un certo supporto. Era sbagliata, e il sistema operativo aveva registrato il dato giusto fin dall'inizio: l'etichetta di ogni supporto mai montato sta in HKLM\SOFTWARE\Microsoft\Windows Portable Devices\Devices, leggibile in sola lettura anche a dispositivo scollegato. La verifica costava una query. Una premessa ricevuta e non verificata non diventa più solida perché tutto il resto le si è appoggiato sopra: le premesse di partenza si verificano per prime, soprattutto quando esiste una fonte autoritativa a costo quasi nullo.

## L-013 - 2026-10-26 - Il messaggio che spiega una bonifica è il punto in cui la bonifica si annulla

Dopo aver tolto da un repository pubblico dei dati che non dovevano starci, il commit si chiamava 'Anonimizza quanto restava di aziendale' e il corpo elencava per categoria tutto ciò che era stato rimosso. Il dato era sparito dai file, ma il messaggio era un cartello che indicava i commit precedenti e diceva dove guardare e che cosa cercare: in un caso il messaggio conteneva ancora in chiaro proprio l'etichetta appena tolta dai file. Un messaggio di commit è contenuto pubblico quanto il codice. Si descrive che cosa fa la modifica, non che cosa si stava nascondendo: 'aggiunge lo strumento e allinea la documentazione' dice il vero senza indicare dove scavare.

## L-014 - 2026-10-26 - Una ricerca nel contenuto non è una ricerca nei messaggi

La verifica che una stringa fosse sparita dalla storia è stata fatta con git log --all -S, che cerca nelle differenze dei FILE e non nei messaggi di commit. Diciassette stringhe hanno dato zero occorrenze e la bonifica è stata dichiarata riuscita, mentre una di quelle stringhe stava ancora in chiaro nel messaggio di un commit. Una verifica copre solo la superficie che interroga: per i messaggi serve git log --all --format=%B passato al filtro, per i nomi dei file git log --all --name-only, per i tag git tag -l -n99. Dichiarare pulito un repository sulla base di una sola di queste tre è un errore di metodo, non una svista.

## L-015 - 2026-10-26 - La visibilità di un repository si verifica prima di scriverci, non dopo

Un percorso aziendale completo è finito come valore predefinito di un parametro in uno script, ed è stato pubblicato su un repository pubblico. L'errore non è stato scrivere il percorso, che in locale sarebbe stato comodo e innocuo: è stato non aver mai chiesto dove sarebbe finito. Un comando, gh repo view --json visibility, risponde in un secondo, e la convenzione del progetto su cosa non deve entrare nei file tracciati sta scritta nelle sue regole. Entrambi i controlli costano dieci secondi e vanno fatti prima della prima riga, non dopo il push: dopo il push nessuna correzione è più completa, perché la storia resta e ciò che è stato pubblico non torna privato.

## L-016 - 2026-10-27 - Una protezione che fallisce in assenza di un valore la disarma chiunque riempia quel posto

Una norma di progetto imponeva di dichiarare l'identità di git in ogni repository e si appoggiava a user.useConfigOnly, l'impostazione che vieta a git di inventare l'identità da sola. La norma descriveva l'effetto così: senza identità locale il commit viene rifiutato. Non è vero, e sulla macchina in questione non lo era: useConfigOnly impedisce a git di DEDURRE un'identità da utente e nome host, non di leggerne una configurata, quindi un blocco [user] rimasto nel file globale la soddisfa e il commit passa, firmato con quell'identità. Verificato in una sandbox: con il blocco globale presente il commit riesce con l'indirizzo di lavoro, con il blocco svuotato git risponde "Author identity unknown" e rifiuta.

La forma generale è che una protezione il cui meccanismo è fallire in assenza di un valore viene disarmata da chiunque riempia quel posto altrove, spesso per una ragione legittima e in un file diverso da quello dove la protezione è scritta. Il disarmo è silenzioso e va nella direzione comoda, perché i commit continuano a funzionare: nessun sintomo lo annuncia. Una protezione del genere non si dichiara attiva perché l'impostazione è presente, si prova nella condizione che dovrebbe bloccare, e la prova va rifatta sulla macchina, perché ciò che la disarma è configurazione locale e non codice.

## L-017 - 2026-10-27 - Si riscrive una storia per un dato pubblicato dove non doveva stare, non per uniformare un'attribuzione

Due progetti della stessa macchina erano arrivati a due regole opposte sulla riscrittura della storia. Uno aveva riscritto undici repository aziendali per togliere dai commit l'indirizzo personale di chi li aveva firmati; l'altro stava per riscriverne quaranta personali per uniformare lo stesso indirizzo, e si è fermato davanti al costo, cioè una richiesta di assistenza per repository e nessuna presa sui fork e sui cloni già esistenti. Il criterio che li concilia non è la distinzione fra segreto e attribuzione, che li lascerebbe in contraddizione, ma il luogo: si riscrive quando un dato è finito dove il suo proprietario non ha scelto di pubblicarlo, e un indirizzo personale dentro i repository di un'organizzazione è esattamente quel caso. Non si riscrive per rendere uniforme a posteriori un'attribuzione legittima là dove sta.

La lezione sotto la lezione è che un criterio implicito produce una risposta diversa a ogni sessione e a ogni progetto, e la divergenza si scopre solo quando qualcuno confronta i due. Finché la regola resta nella testa di chi decide, la coerenza è un caso fortunato: una decisione che si ripresenterà su altri repository si scrive dove la rileggerà chi non era presente, e si scrive includendo il caso in cui la risposta è no.

## L-018 - 2026-12-24 - Un controllo che non ha letto niente non può dichiarare pulito

Il controllo di anonimizzazione chiedeva a git l'elenco dei file e non ne guardava il codice di uscita. Su un disco esterno exFAT git rifiuta la cartella per proprietà dubbia e risponde con un elenco vuoto: il controllo ha esaminato zero file e ha concluso «pulito», con uscita 0. Un controllo che si fida di un elenco altrui verifica che il comando sia riuscito e che l'elenco non sia vuoto, e altrimenti esce con un codice di errore distinto da quello dei riscontri. Secondo caso dello stesso difetto: git restituisce i nomi accentati fra virgolette se non si passa core.quotepath=false, e il controllo saltava in silenzio i file che non riusciva ad aprire. Corretto qui in tools/Test-Anonymization.py con tests/test_anonimizzazione_perimetro.py; il modello del template in anonymization/tools ha lo stesso difetto e un allineamento riporterebbe la versione vecchia.

## L-019 - 2026-12-24 - Uno strumento che istanzia non porta con sé la macchina su cui è nato

Tre script di un progetto nato per ricreare una postazione avevano come valore predefinito un percorso della prima macchina, e un file tracciato ne ricordava la cartella utente. Sulla macchina d'origine funzionava tutto, quindi nessuna prova lo mostrava. Utente, lettera del disco e cartella dei progetti si ricavano dalla macchina di destinazione, cioè dal profilo corrente e dalla posizione dello script; ciò che la macchina deve ricordare sta in una variabile utente e non in un file tracciato. La prova che lo copre cerca i percorsi fissi nei sorgenti, perché l'esecuzione sulla macchina d'origine non può fallire.

## L-020 - 2026-12-24 - Un'istruzione stampata da uno strumento si prova dalla cartella di chi la legge

L'installatore degli agenti chiude suggerendo per il login .\scripts\Avvia-Codex.ps1, un percorso che nel progetto da cui lo si lancia non esiste: lo script vive nel template. Il comando corretto era quello breve appena installato nel profilo, codex-account1 login. Il testo che uno strumento stampa come passo successivo è interfaccia: si scrive con percorsi assoluti ricavati a esecuzione o con i comandi che lo strumento stesso ha installato, e si prova dalla cartella del chiamante. Da correggere nel template in Installa-Codex.ps1 e negli esempi di Avvia-Codex.ps1.

## L-021 - 2026-12-24 - Un esito si legge dallo stato del sistema, non dall'assenza di un errore

La catena di prima installazione scriveva «punto di ripristino creato» anche quando Windows lo aveva saltato per il limite di uno ogni 24 ore: il comando avvisa e non fallisce, quindi il blocco che intercetta gli errori non scatta. Lo stesso script scambiava un PC personale per aziendale, perché contava come gestione remota le registrazioni che Windows crea da sé, e non riconosceva l'edizione Home, che il registro chiama Core. Dopo un'operazione si confronta lo stato prima e dopo, e un riconoscimento si prova almeno su una macchina per ciascuna delle classi che deve distinguere: provato solo sulla macchina aziendale d'origine, il riconoscimento sbagliato dava sempre la risposta giusta.

## L-022 - 2026-12-24 - Un digest si confronta su byte che nessuno strumento ha convertito

La catena di prima installazione ha rifiutato un file autentico: Git per Windows imposta core.autocrlf=true a livello di sistema e il clone riscrive i fine riga, quindi il digest calcolato sul disco non è quello del contenuto pubblicato. Chi verifica un digest dopo un clone disattiva la conversione nel clone stesso, perché l'impostazione della macchina non è sotto il suo controllo. Un digest diverso non si risolve aggiornando il valore atteso: si confronta prima il contenuto del commit con il file su disco, che in questo caso ha dato la causa in un passaggio. La prova imposta la conversione allo stesso livello in cui la mette Git per Windows, perché dalle variabili di ambiente avrebbe priorità sulla correzione e la farebbe sembrare inefficace.

## L-023 - 2026-12-25 - La memoria privata di un processo non dice quanta RAM occupa

Un servizio con quasi quattro gigabyte di memoria privata sembrava la causa di un PC da otto gigabyte che si blocca, ma il suo working set era di tre megabyte: consumava il limite di memoria impegnata, non la RAM. Chi cerca il responsabile di una carenza legge insieme memoria privata, working set, memoria impegnata sul limite, file di paging e memoria compressa, e scrive quale delle risorse il rimedio libera davvero. Finché il difetto non è stato osservato mentre accade, la causa resta un'ipotesi e l'effetto del rimedio si misura prima e dopo.

## L-024 - 2026-12-25 - Uno strumento che agisce in silenzio dice prima che cosa ha scelto e da dove

Il debloat eseguito con le opzioni del profilo non ha mostrato il menu che il proprietario si aspettava, e il proprietario lo ha riaperto a mano selezionando 146 voci, fra cui applicazioni di uso quotidiano. L'esito era corretto e la comunicazione no. Quando una scelta è già scritta altrove, lo strumento elenca in parole comuni che cosa farà e in quale file si cambia, prima di chiedere conferma; e chi consegna un menu largo nomina le voci che tolgono qualcosa di uso comune, non solo quelle pericolose per il sistema.

## L-025 - 2026-12-25 - Avere un'alternativa a un componente non autorizza a spegnerlo

Il proprietario aveva detto di non avere bisogno di niente per l'audio perché usa una scheda esterna, e l'agente ne ha dedotto che i servizi dell'audio integrato fossero superflui. Li ha messi fra le voci da spegnere, e il proprietario ha fermato la catena alla conferma: l'audio del portatile serve quando il dispositivo esterno non è collegato. Una frase generica su un componente si traduce in una domanda sulla singola voce, non in una disattivazione. La conferma che elenca ogni modifica con il motivo è ciò che ha permesso di accorgersene prima di applicare.

## L-026 - 2026-12-25 - Un controllo saltato non è un controllo superato

`chiudi` cerca gli strumenti di controllo in due cartelle e salta quelli che non trova. Il presidio dei segreti stava altrove, fra i modelli, e per giorni la riga finale ha detto che i controlli erano verdi senza che nessuno cercasse password e chiavi. Se ne è accorta un'altra sessione, da un programma mancante. Un controllo che non parte va nominato nell'esito, e quello sulla sicurezza ferma la chiusura quando manca il file, non solo quando manca il programma che usa. Chi riferisce un verde legge prima l'elenco dei controlli eseguiti. Sullo stesso disco altri 23 progetti con `chiudi` erano nella stessa condizione, senza nessun rapporto del presidio nemmeno dalla macchina di partenza, quindi la correzione definitiva sta nel template e nel suo allineamento: dal 23/12 il gancio globale esegue i passi `.githooks` di ogni progetto allineato, e servono entrambe le cose, il gancio sul PC e il progetto allineato.

## L-027 - 2026-12-25 - Una preparazione si dichiara finita solo dopo una verifica che gira sulla macchina di arrivo

Il documento degli strumenti raccontava una macchina e veniva letto come se valesse per tutte, l'elenco dei programmi era scritto in tre posti diversi, e la verifica esisteva ma pretendeva un kit che su quel PC non c'era. Ogni pezzo sembrava a posto, e un programma necessario mancava. L'elenco di ciò che serve sta in un file solo, letto da chi installa e da chi verifica; la verifica gira da qualunque strada si sia arrivati; un inventario dichiara in testa a quale macchina si riferisce. Un progetto copiato porta con sé percorsi assoluti e cartelle di hook che sulla nuova macchina possono non esistere: git in quel caso non segnala niente e i controlli smettono di girare, perciò la verifica li cerca. Un controllo attivato come impostazione della macchina, per esempio un hook globale, non viaggia con le cartelle: l'installatore lo riattiva e la verifica lo pretende.

## L-028 - 2026-12-25 - Un presidio si prova con i dati veri prima di accenderlo, non solo con quelli finti

`gancio` installava come elenco della macchina quello del template. Quell'elenco non ha righe `ambito:`, quindi il controllo avrebbe trattato ogni repository come di lavoro e rifiutato ogni commit dei progetti personali. Le prove erano verdi, perché usavano un elenco finto di una riga. L'ha scoperto una corsa a secco del controllo vero, su una copia dell'indice, leggendone soltanto l'esito. Prima di accendere un controllo che ferma il lavoro si lancia a secco sul lavoro in corso, e chi lo installa pretende le righe da cui dipende il verso della ricerca. Nel template conviene che `gancio-globale` rifiuti un elenco senza ambito su una macchina che ospita anche progetti personali.

## L-029 - 2026-12-25 - Un elenco copiato in un messaggio o in un menu invecchia quando l'originale cresce

La catena del PC nuovo aveva acquistato quattro passi, e il messaggio che spiega come riprendere dopo il riavvio ne nominava ancora due: chi lo copiava finiva con «FATTO» senza averli eseguiti. Dove un comando ripete un elenco che il codice possiede già, lo si ricava dal codice; dove non si può, una prova confronta i due.

## L-030 - 2026-12-25 - Tre difetti da correggere nella sorgente dei modelli

Primo: `verifica-milestone.py` ricava l'inventario da `git status`, che elenca anche un file riscritto con gli stessi contenuti e fine riga diversi; `git add` per quel file non produce niente e la chiusura si ferma con «stage diverso dal perimetro», dopo le conferme e senza che `-SoloControlli` lo preveda. Vanno scartate le voci assenti da `git diff --name-only HEAD`. Secondo: gli hook generati per Codex chiamano il ponte con un percorso relativo, quindi da una sottocartella non lo trovano e i divieti non si applicano; il percorso si ricava dalla radice del repository. Terzo: `Test-Anonymization.py` non riconosce più `/c/Users/<nome>` e `/mnt/c/Users/<nome>`, le forme di Git Bash e di WSL; qui l'espressione è già corretta. Inoltre i divieti del modello di `settings.json` nominano solo lo strumento Bash, e su Windows lo strumento PowerShell non ne è coperto; e uno schema `*token*` in `.gitignore` esclude in silenzio la regola `token-economy.md`.

## L-031 - 2026-12-25 - Una correzione si prova nel modo in cui la lancia l'utente

Un parametro con un valore predefinito ricavato da `$PSScriptRoot` funzionava dal menu e nelle prove, che chiamano lo script con `&` o ne estraggono le funzioni, e fermava lo script lanciato con `-File`, che è la forma scritta nella documentazione. In Windows PowerShell 5.1 quella variabile è vuota mentre si valutano i parametri: il valore si calcola nel corpo. Per ogni script una prova lancia il comando esatto che il documento consegna, almeno nel modo che non modifica niente. Le correzioni si revisionano come il codice che correggono: qui la seconda revisione ha trovato una regressione introdotta dalla prima.

## L-032 - 2026-12-25 - Il controllo di password e chiavi arriva nei progetti ma non viene eseguito

**Priorità alta.** `presidio-segreti.py` esiste dal 2026-12-09 (a66e7d8): prima di quella data nessun commit di nessun progetto è stato guardato per password e chiavi. Dopo, è rimasto spento quasi ovunque per quattro ragioni che si sommano, tutte lette nel codice a 11ebe94 e le ultime due riprodotte su repository finti. La passata lo consegna in `.claude/templates/tools`, mentre `chiudi` in un progetto istanziato cerca solo in `tools` e `scripts`, quindi lo salta e chiude con «Controlli verdi». `allinea-dal-template.py` aggiorna in `tools/` soltanto ciò che c'è già e non lo istanzia mai. Il passo `.githooks/pre-commit.d/segreti` esce con 0 se manca il file o Python. Il gancio globale esegue con la copia del template il controllo delle identità ma non quello dei segreti: con una chiave GitHub finta in stage, in un progetto senza `.githooks`, esce con 0. Censimento del 2026-12-25 su una copia dei progetti: 32 su 38 leggibili non hanno nessuna via per cui il controllo parta.

Correzione provata, da applicare in `gancio-globale/hooks/pre-commit` subito dopo la riga `[ "$esito" = "0" ] || exit $esito`; copre anche i repository mai allineati:

```sh
segreti="$(dirname "$strumento")/presidio-segreti.py"
[ -f "$segreti" ] || { echo "pre-commit: controllo di password e chiavi assente ($segreti). Commit fermato."; exit 1; }
"$py" "$segreti" --radice "$root" --stage || exit 1
```

Nello stesso file il ciclo dei passi salta anche `*/segreti`, già fatto. Esiti sui repository finti: chiave in stage, uscita 1; stage pulito, uscita 0; strumento assente, uscita 1 con il motivo. Restano da fare nel template: in `chiudi-sessione.ps1` e `.sh` un elenco chiuso di controlli di sicurezza, segreti e identità, cercati anche in `.claude/templates/tools` e che fermano la chiusura se assenti; il passo `segreti` che esce con 1 invece che con 0 quando non può guardare; il rapporto di gitleaks scritto fuori dal repository quando `_notes` non è ignorata da git, perché oggi lo strumento crea quella cartella come file nuovo. Prima di accenderlo ovunque vanno riscritti due esempi dei modelli che il controllo prende per segreti, `llm-local/tools/rileva-endpoint.py` riga 276 e `prove-che-misurano/tools/verifica-ambiente-test.py` riga 90, impronte `db7c7befdb62755a` e `4592569d06612256`: altrimenti il primo commit di ogni progetto allineato si ferma lì. Prova di accettazione: un progetto finto appena allineato e uno mai allineato, ciascuno con una chiave generata sul momento, devono rifiutare il commit. La norma è che un controllo di sicurezza si dichiara attivo solo dopo averlo visto rifiutare, in un progetto istanziato e non nel template, dove le cartelle di ricerca sono altre.

## L-033 - 2026-12-25 - La raccolta delle lezioni non trova i progetti su una macchina diversa

`lezioni-template.py raccogli` legge i progetti dai percorsi assoluti di `_notes/allineamento/registro.json`. Sul portatile quei percorsi non esistono: 45 progetti locali su 45 non letti e «lezioni aperte verso il template: 0», mentre le stesse cartelle stanno accanto al template con le loro lezioni aperte. Un progetto che manca al percorso registrato va cercato per nome accanto al template e sotto le radici di `radici.txt`, verificando che sia un progetto istanziato, e l'avviso di apertura non presenta uno zero quando non ha letto nessuno. Finché non è corretto, da una macchina diversa le lezioni si leggono aprendo a mano `.claude/memory/lezioni-template.md` del progetto.

## L-034 - 2026-12-27 - Un gitleaks troppo vecchio vale come pulito

Il presidio usa il sottocomando `git` di gitleaks, nato nella 8.19. I pacchetti di Debian e Ubuntu portano la 8.16, che risponde con uscita 1 senza cercare niente, e 1 è anche l'uscita normale con riscontri: senza rapporto il controllo diceva «nessun segreto». La correzione in corso nel template, che si ferma con uscita 1 e nessun dato, copre il caso, ma va tolto anche il rapporto precedente prima della corsa, e il messaggio deve dire che serve la 8.19. Restano due punti: `--programma` guarda solo la presenza e non la versione, e il messaggio di programma assente consiglia su Linux il pacchetto della distribuzione, cioè proprio quello che non funziona. Copia corretta in `tools/presidio-segreti.py` di questo progetto, con una prova in `tests/test_postazione.py`.

## L-035 - 2026-12-27 - Una copia ridotta che torna indietro sembra una cancellazione

Un kit che esclude file privati, archivi e credenziali produce una copia di lavoro incompleta. Se al ritorno quella copia si confronta con la base completa, ogni file escluso risulta cancellato a casa e l'importazione lo toglierebbe dalla macchina di partenza: 943 file nel solo progetto misurato, con zero conflitti segnalati. Chi esclude all'andata deve usare lo stesso elenco al ritorno, per rimettere ciò che non ha portato oppure per rifiutarsi. La prova confronta i due elenchi dopo un giro completo, non le due metà separate. Conta anche l'ordine: una copia di lavoro presa prima della base del confronto riporta indietro ciò che è cambiato fra le due, quindi si controllano le date.

## L-036 - 2026-12-27 - Un passo eseguito si dichiara dal codice di uscita, non dal fatto di averlo lanciato

Due passi della catena lanciavano uno strumento esterno, ne stampavano il codice di uscita e dichiaravano comunque il passo eseguito. Con il profilo d'esempio uno dei due non era mai partito: `powershell -File` consegna un elenco separato da virgole come una parola sola, e il parametro la rifiuta; da una cartella con spazi non partiva nessuno dei due. Si prova con uno strumento finto che ha gli stessi parametri di quello vero, in una cartella con spazi e apostrofo, e con un caso che deve fallire.

## L-037 - 2026-12-27 - Gli strumenti su Windows si fermano sui percorsi oltre 260 caratteri

Di serie Windows non apre un percorso oltre 260 caratteri, ma lo elenca: `shutil.copytree` e `shutil.rmtree` partono, lavorano a lungo e cadono a metà. È successo alla copia dei progetti del kit e a `pulisci-scratchpad.py`, che ha lasciato sul disco cartelle di prova con dentro copie di archivi e si è potuto usare solo accorciando prima i percorsi a mano. Chi percorre cartelle altrui aggiunge su Windows il prefisso esteso (`\\?\` più percorso assoluto, esclusi i percorsi di rete) dopo la validazione del percorso, e lo prova con un file oltre il limite. Funzione pronta: `lungo` in `scripts/postazione/postazione.py` di questo progetto.

## L-038 - 2026-12-27 - Una cartella temporanea di Python cambia i permessi dei file che ne escono

Da Python 3.12.4 tempfile.mkdtemp crea su Windows una cartella accessibile solo al proprietario. Un file preparato lì e poi spostato o collegato nella destinazione si tiene quei permessi invece di prendere quelli della cartella di arrivo. Chi scrive in modo atomico prepara il file in una cartella creata con mkdir accanto alla destinazione, e la prova confronta i permessi del file nuovo con quelli di un file vicino. Da cercare: mkdtemp o TemporaryDirectory seguiti da replace, link o move verso il progetto.

## L-039 - 2026-12-29 - Un pacchetto installato da dentro un'app dello Store non esiste per il terminale

Un'app di Windows impacchettata scrive AppData in una copia sua. I pacchetti Python installati con pip da una sessione dentro l'app risultavano presenti, i controlli erano verdi, e il terminale del proprietario si fermava per la loro assenza. Dall'app lo stato del terminale non si può sapere: lo strumento che verifica un pacchetto confronta il percorso dichiarato con quello reale (`Path(origine).resolve()` passa da `LocalCache`), e in quel caso dice di non sapere invece di dire presente. L'installazione si fa da un terminale aperto fuori dall'app, e un verde si dichiara dal terminale in cui il proprietario lavora. Da valutare nel template: `chiudi` lanciato dall'agente e ogni strumento che chiede un pacchetto. Funzione pronta: `pacchetti_python` in `scripts/postazione/postazione.py` di questo progetto.

## L-040 - 2026-12-29 - Un design system che nomina caratteri deve contenerne i file

Il pacchetto di un design system nominava due caratteri e non li conteneva: sulla macchina di partenza arrivavano da un altro programma, su quella nuova mancavano, e nessuno strumento falliva perché il documento esce con un carattere di ripiego. Un pacchetto che nomina una risorsa esterna la porta con sé, in una cartella fonts con la licenza, oppure dichiara da dove si prende; chi verifica la macchina legge i nomi dal pacchetto e li confronta con i caratteri installati. Vale anche per il design predefinito: tema_progetto.py legge predefinito.txt dal magazzino, ma nessuno strumento lo scriveva, e i documenti uscivano neutri.

## L-041 - 2026-12-29 - Le diapositive dal Markdown perdono tabelle, enfasi e codice

Con craft-documento.py slide e DeckCraft 0.21.0, un Markdown con una tabella, parole in grassetto e un blocco di codice produce diapositive in cui la tabella diventa un elenco di righe con le barre verticali e gli asterischi e gli apici inversi restano visibili. Lo strumento esce con 0. Lo stesso file in Word e PDF è corretto. Trovato guardando l'immagine resa, non dall'esito. Lo strumento passa il testo intero a slide.fromOutline: serve tradurre tabelle, enfasi e codice, oppure rifiutare questi elementi con un messaggio che li nomina.

## L-042 - 2026-12-29 - Un file tolto dal template perché privato resta nei progetti, segnato LOCALE

Il template ha tolto da craft-apps/stili i due file con i colori del design system privato, ma la passata non li ha tolti dai progetti: li ha classificati LOCALE, cioè come file propri del progetto, e il controllo dei valori privati gira solo sui file del template. Riscontro del 2026-12-29: qui i due file erano ancora tracciati in un repository pubblico, e la stessa copia si trova in altre 25 cartelle di progetto sullo stesso disco. Un file che la storia del template conosce e la testa non ha più va dichiarato rimosso anche quando il contenuto locale non coincide con nessuna versione storica, almeno come avviso; un file tolto perché privato va elencato, e la passata lo segnala per nome. Prima di toglierlo si confronta con il magazzino privato, perché la copia del progetto può essere l'unica.

## L-043 - 2026-12-29 - Un porting si confronta con la macchina di partenza anche nella forma

Le applicazioni Craft del PC nuovo erano state installate con il canale predefinito di craft-apps.py, gli zip portabili, mentre sul PC di partenza c'erano il launcher e gli installatori MSI: mancavano registrazione in Windows, menu Start, aggiornamento dal launcher e tre applicazioni di altri autori. Il controllo era verde perché guardava solo se i programmi rispondono, e la differenza non era stata detta al proprietario prima del suo sì. Una postazione si confronta quindi per presenza e per forma, cioè canale, percorsi e chi aggiorna, e ogni differenza si dichiara nella domanda. Per craft-apps.py: su Windows il canale msi scarica e stampa il comando ma non installa, le applicazioni in DI_TERZI non si scaricano affatto, e agli MSI serve ALLUSERS=1, senza cui, secondo le loro tabelle, 14 su 21 andrebbero nella cartella dell'utente. Il file installed.json del launcher non nasce quando gli MSI arrivano da fuori, quindi la sua assenza non prova niente. L'attuazione, con una sola richiesta di privilegi e le firme controllate, sta in scripts/postazione di questo progetto.

## L-044 - 2026-12-29 - Un hook globale si verifica per contenuto e dipende dal PC su cui si sviluppa

Il gancio globale dei commit non viaggia con i progetti: su ogni PC contano la versione copiata in ~/.githooks, l'elenco delle identità, il percorso del template e gitleaks. La verifica della postazione guardava solo che il file esistesse, e dava per buono un gancio vuoto o di una versione precedente con un elenco senza le righe ambito: e lavoro:. Sul PC di partenza, dove il gancio è più vecchio del modello, avrebbe detto tutto a posto. Tre conseguenze. La verifica confronta byte per byte il gancio con il modello del template e controlla elenco, percorso e gitleaks. L'attivazione prova gitleaks prima di sostituire il gancio, perché quello nuovo ferma ogni commit se il programma manca o è anteriore alla 8.19. Il percorso del template non si cambia senza chiedere: lanciata dalla copia su un disco esterno, l'attivazione legherebbe ogni commit del PC a quel disco. Il pacchetto gancio-globale descrive l'installazione a mano e non offre né l'attivazione né la verifica: l'attuazione sta in scripts/postazione di questo progetto, funzioni gancio e difetti_gancio.
