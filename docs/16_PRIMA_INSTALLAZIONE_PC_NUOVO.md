# 16 - Prima installazione di un PC nuovo

> Cosa si fa a un PC Windows appena acceso, prima che diventi la macchina di qualcuno. Due strumenti di terze parti fanno il lavoro sporco; questo progetto ci mette attorno la catena di custodia che a loro non compete: versioni appuntate e verificate, paracadute, conferma a ogni passo, e una fotografia prima e una dopo, confrontate.

## Il problema, e perché non basta lanciare gli strumenti

Un PC nuovo arriva con Copilot, Recall, Click to Do, le app preinstallate, i contenuti suggeriti e la telemetria accesa. E arriva anche senza nessuno che guardi come sta. Esistono progetti aperti che risolvono bene le due cose, e non ha senso riscriverli:

| Strumento | Autore | Licenza | Cosa fa |
|---|---|---|---|
| [RemoveWindowsAI](https://github.com/zoicware/RemoveWindowsAI) | zoicware | MIT | rimuove Copilot, Recall, Click to Do e i pacchetti AI anche quando Windows li marca come non rimovibili |
| [Win11Debloat](https://github.com/Raphire/Win11Debloat) | Raphire | MIT | app preinstallate, telemetria, contenuti suggeriti, barra applicazioni, menu Start, Esplora file |
| [Netdata](https://github.com/netdata/netdata) | netdata | GPL-3.0 | agente di monitoraggio: metriche al secondo, allarmi, storico. A differenza degli altri due non toglie, **mette** |

Il problema non è quello che fanno: è come si usano. I primi due si presentano con un comando che scarica ed esegue codice remoto in un colpo solo, `irm <url> | iex`. Quella forma è comoda e ha tre difetti che questo progetto non può accettare: esegue codice che nessuno ha guardato, prende *qualunque cosa* ci sia a quell'indirizzo nel momento in cui si preme invio, e non è ripetibile, perché domani quell'indirizzo servirà un file diverso. Inoltre nessuno di loro lascia un verbale di cosa ha cambiato davvero sulla macchina.

Il progetto ha già la risposta a quest'ultimo punto - la fotografia e il confronto - e ha dei paletti che valgono anche qui. Da cui `scripts\Prima-Installazione.ps1`: non un terzo strumento di pulizia, ma la **catena di custodia** attorno ai tre.

## Cosa aggiunge la catena

**Versioni appuntate.** `scripts\prima-installazione\strumenti.json` fissa per ogni strumento un commit immutabile e il digest SHA-256 del suo file di ingresso. Lo script prende il codice a quel commit - con `git checkout` se git c'è, altrimenti dallo zip di quel commit - e poi **verifica il digest**. Se non corrisponde, si ferma e non esegue niente. Un commento aggiunto a una riga basta a farlo scattare: è stato provato di proposito.

**Paracadute prima, non dopo.** Punto di ripristino creato sul momento, e una domanda esplicita sull'immagine di sistema a cui bisogna rispondere `SI` per proseguire. Lo script non sa creare un'immagine e non finge di saperlo: su una macchina nuova sono pochi minuti con Veeam Agent, e la procedura sta in `docs/02`.

**Conferma a ogni passo.** Niente scorre da solo: ogni passo che modifica chiede di digitare `SI`, e qualunque altra risposta lo salta invece di interrompere la catena.

**Fotografia prima e dopo.** `Snapshot-Stato.ps1` gira sulla macchina vergine, poi di nuovo alla fine, e `Compare-Snapshot.ps1` dice cosa è cambiato. È la regola del progetto - prima la mappatura, poi la pulizia - applicata al caso in cui la pulizia la fa qualcun altro. Senza, "cosa ha tolto quello strumento" resta una domanda senza risposta.

**Niente riavvii automatici.** Dove serve un riavvio, lo script lo dice e si ferma, e spiega con quale comando riprendere. Il riavvio lo decide chi sta davanti alla macchina.

## La cosa più importante: gli strumenti non sono reversibili allo stesso modo

Questa asimmetria decide tutto il resto, e va capita prima di premere invio.

**Win11Debloat è reversibile.** L'autore lo dichiara e documenta come tornare indietro; quasi tutte le app si reinstallano dallo Store. Agisce su chiavi di registro e pacchetti ordinari. Se una scelta non piace, si rifà.

**RemoveWindowsAI lo è solo in parte**, e vale la pena dire esattamente quanto, perché leggendo il suo codice si scopre che fa più di quanto prometta il titolo. Ha due interruttori che contano:

- `-backupMode` esporta, nella cartella `RemoveWindowsAI\Backup` del profilo utente, le chiavi di registro dei servizi che sta per cancellare (`WSAIFabricSvc`, `AarSvc` e gli altri), e in modo non interattivo crea anche un punto di ripristino.
- `-revertMode` rilegge quei file e rimette i valori di registro sullo stato acceso.

Quindi la parte *di registro* del lavoro si disfa. Quello che **non** torna sono i pacchetti rimossi: appx, voci del CBS store e file cancellati non vengono salvati da nessuna parte, e il pacchetto di aggiornamento fittizio che impedisce la reinstallazione resta. Per quella metà del lavoro **il ritorno indietro è l'immagine di sistema**, o la reinstallazione.

Per questo la catena gli passa **sempre** `-backupMode`, senza chiederlo: costa pochi secondi, e senza di esso anche la parte reversibile smetterebbe di esserlo.

Da cui la regola operativa: RemoveWindowsAI si esegue **su una macchina nuova, prima che contenga dati di qualcuno**, e con un'immagine già fatta. Su una macchina in servizio non si esegue, e questo script fa di tutto per renderlo difficile.

Due altre cose dichiarate dal suo autore: va eseguito con **Windows PowerShell 5.1** e non con PowerShell 7 (lo script lo invoca sempre con l'eseguibile 5.1, quindi il problema non si pone), e alcuni antivirus di terze parti lo segnalano come **falso positivo**, cosa normale per gli strumenti che fanno modifiche profonde.

## Il vincolo aziendale

Su una macchina unita a un dominio, registrata a un tenant o gestita via MDM, lo script **si ferma**. Non è prudenza generica: il paletto 4 del progetto vieta di toccare senza ordine esplicito Windows Update, Defender, attivazione Office, Edge/WebView2, OneDrive e la telemetria, e fra le opzioni di Win11Debloat ci sono proprio la telemetria, le politiche di Windows Update e la disattivazione della cifratura automatica BitLocker.

Se l'ordine c'è, si ripete con `-ForzaAziendale`, che esiste apposta per rendere la decisione una cosa presa e non una cosa dimenticata. Lo stato della macchina viene letto da `dsregcmd /status` e dalle registrazioni MDM, e il piano lo stampa prima di qualunque cosa.

## Snellire un PC con poca memoria

Finita la catena, il PC si controlla con la voce `Kv` del menu (`docs/22`): la catena pulisce Windows, ma non sa se gli strumenti di lavoro ci sono tutti.

Il passo `SNELLIMENTO` spegne gli avvii automatici, le attività pianificate e i servizi elencati nella sezione `snellimento` del profilo. Cambia solo il modo di avvio, scrive prima lo stato in `C:\ProgramData\WindowsStatus\snellimento` e non disinstalla niente. Rifiuta Defender, Windows Update, Edge, OneDrive, Office, telemetria e audio di Windows anche quando il profilo li elenca, sia come servizi sia come attività pianificate, avvii o app: il filtro riconosce i nomi noti e, per le attività, la cartella.

L'elenco si scrive dopo aver misurato, e la misura ha una trappola. La colonna che conta non è una sola: la *memoria privata* dice quanta ne è stata prenotata, il *working set* quanta sta davvero in RAM. Su un portatile da 8 GB il servizio degli effetti audio DTS aveva 3,8 GB di privata e 3 MB di working set: spegnerlo restituisce margine al limite di memoria impegnata, non RAM. La RAM la occupavano le applicazioni aperte, e nessun servizio spento la compensa.

I servizi del produttore non sono tutti superflui. Sui portatili ASUS le fonti trovate legano `ASUSOptimization` ai tasti funzione e `AsusPTPService` al tastierino sul touchpad: restano accesi. `ASUSSoftwareManager`, `ASUSSystemAnalysis` e `ASUSSystemDiagnosis` riguardano aggiornamenti e diagnostica. I servizi dell'audio integrato, cioè quelli di Realtek e DTS, restano accesi anche su un PC che usa una scheda audio esterna: quella esterna si stacca, e l'audio del portatile deve continuare a funzionare. La catena li rifiuta anche se il profilo li elenca.

Una regolazione resta a mano, perché dipende dal PC. Sul portatile il piano energetico spegneva i dischi dopo 30 secondi, con attese alla riaccensione. Si legge con `powercfg /query SCHEME_CURRENT SUB_DISK DISKIDLE` e si corregge con `powercfg /change disk-timeout-ac 0` e `powercfg /change disk-timeout-dc 10`. L'effetto sui blocchi non è stato misurato.

Il menu a caselle di Win11Debloat compare solo senza opzioni. Selezionare tutte le app toglie anche Strumento di cattura, Paint, Note adesive, Registratore, Teams e Spotify: si reinstallano dallo Store, ma i dati locali di un'app rimossa possono andare persi.

## Uso

```powershell
cd <cartella del progetto>
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

.\scripts\Prima-Installazione.ps1              # piano e prerequisiti, SOLA LETTURA
.\scripts\Prima-Installazione.ps1 -Scarica     # scarica e verifica i digest, non esegue
.\scripts\Prima-Installazione.ps1 -Applica     # catena completa, conferma per passo
.\scripts\Prima-Installazione.ps1 -Controlla   # cosa e' rimasto, sola lettura
```

Senza parametri non tocca niente: stampa chi è la macchina, se è aziendale, se c'è un punto di ripristino, quale edizione di Windows è (su Home l'autore di RemoveWindowsAI non garantisce la rimozione completa), e l'ordine della catena.

| Parametro | A cosa serve |
|---|---|
| `-Scarica` | prende e verifica gli strumenti senza eseguirli; si può fare prima, anche altrove |
| `-Applica` | esegue la catena |
| `-Controlla` | verifica dopo: pacchetti AI, servizio `WSAIFabricSvc`, attività pianificate, funzionalità Recall, più il confronto fra le due fotografie |
| `-Passi <elenco>` | `SNAPSHOT`, `PARACADUTE`, `APPLICATIVI`, `AI`, `DEBLOAT`, `SNELLIMENTO`, `MONITORAGGIO`, `LOG`, `SUPPORTI`, `CONTROLLO` |
| `-AnnullaSnellimento <file>` | con `-Applica`, rimette servizi, attività e avvii com'erano, dal file di stato scritto dal passo |
| `-Profilo <percorso>` | le scelte già prese per i tre strumenti; senza, usa `prima-installazione\profilo.json` se esiste |
| `-OpzioniAI <...>` | argomenti passati tali e quali a RemoveWindowsAi.ps1; senza, parte la sua interfaccia |
| `-OpzioniDebloat <...>` | argomenti passati tali e quali a Win11Debloat.ps1; senza, parte il suo menu |
| `-ForzaAziendale` | procede su macchina a dominio, tenant o MDM |
| `-Cartella <percorso>` | dove mettere il codice di terze parti; per default `strumenti\` accanto al progetto se c'è, altrimenti una cartella temporanea; sempre **fuori dal repository** |
| `-SenzaSnapshot` | salta le fotografie, se sono già state fatte a mano |

L'ordine è `SNAPSHOT`, `PARACADUTE`, `APPLICATIVI`, `AI`, riavvio, `DEBLOAT`, `SNELLIMENTO`, `MONITORAGGIO`, `LOG`, `SUPPORTI`, `CONTROLLO`, riavvio. Dopo il primo riavvio si riprende con la voce `9b`, che esegue solo i passi rimasti: rifare tutta la catena scatterebbe una nuova fotografia iniziale e il confronto finale non mostrerebbe più che cosa ha tolto `AI`. Se uno strumento esce con errore, o Windows ha aggiornamenti in sospeso, la catena si ferma e stampa il comando per riprendere da quel passo. Prima il passo senza ritorno, su un sistema ancora intatto, perché cerca pacchetti e voci che un debloating precedente potrebbe avere già spostato; poi quello reversibile, che è anche quello che si rifà volentieri una seconda volta quando si cambia idea su un dettaglio dell'interfaccia.

Il codice di terze parti viene scaricato in una cartella temporanea e non dentro il progetto: codice altrui non vive accanto agli script del progetto, e non finisce per sbaglio in un commit.

## Il profilo: togliere i menu, non le conferme

Senza profilo i tre strumenti aprono ciascuno la propria interfaccia, e su ogni PC nuovo si rifanno le stesse scelte a mano, con il rischio che la decima macchina non sia configurata come la prima. Il profilo le scrive una volta.

```powershell
copy .\scripts\prima-installazione\profilo.esempio.json .\scripts\prima-installazione\profilo.json
# si adatta, poi la catena lo trova da sola
```

Il profilo contiene i blocchi `ai.opzioni` e `debloat.opzioni`, cioè gli argomenti passati tali e quali ai due script, `applicativi`, `monitoraggio` e `log`, che decidono il software di base e gli agenti di osservazione, e `supporti`, che fissa la lettera dei dischi esterni. I nomi dei parametri nell'esempio sono quelli **veri**, letti dal codice degli strumenti alla versione appuntata: se si aggiorna una versione si ricontrollano.

Quello che il profilo toglie sono le interfacce. **Non toglie le conferme**: ogni passo che modifica continua a chiedere `SI`, perché quello è il paletto 1 e non è una scomodità da aggirare. Un parametro passato a mano sulla riga di comando vince sempre sul profilo.

`profilo.json` è **ignorato da git** perché può contenere il token di Netdata, che è un segreto: si versiona solo `profilo.esempio.json`, esattamente come per `baseline-eccezioni.json`.

L'esempio è tarato su un PC **non** aziendale e lascia fuori di proposito quattro opzioni di Win11Debloat - `-DisableTelemetry`, `-DisableUpdateASAP`, `-DisableDeliveryOptimization`, `-DisableBitlockerAutoEncryption` - e la voce `DisableDefenderAI` di RemoveWindowsAI: sono esattamente ciò che il paletto 4 vieta di toccare su una macchina del tenant.

Dal rilascio `2026.10.30` di Win11Debloat l'esempio aggiunge sei opzioni reversibili e fuori dal paletto 4: `-DisableChromeAI`, nuova in quel rilascio, `-DisableStartRecommended`, `-DisableStartPhoneLink`, `-DisableStoreSearchSuggestions`, `-EnableEndTask` e `-HideDupliDrive`, che toglie dal riquadro di Esplora la seconda voce con cui compaiono i dischi esterni. Restano fuori `-DisableEdgeAds` e `-ForceRemoveEdge`, perché Edge sta nel paletto 4, e la nuova `-DisableDriverUpdates`, che agisce su Windows Update. Lo stesso rilascio toglie `-DisableSearchHistory`, `-DisableSearchHighlights` e `-DisableDragTray`: un profilo locale che le usa va ripulito.

## I dischi esterni: la lettera fissa

Gli script di backup cercano il loro disco per lettera prima ancora che per modello e numero di serie; quello dei progetti, per esempio, lo vuole su `J:`. Su un PC nuovo Windows gli darebbe la prima lettera libera e il backup non lo troverebbe. Il passo `SUPPORTI` legge dal profilo il blocco `supporti`, un elenco di voci con `nome`, `modello`, `seriale` e `lettera`, e per ogni disco collegato assegna la lettera attesa dopo conferma. Lo fa una volta: Windows ricorda la lettera per quel volume in `HKLM\SYSTEM\MountedDevices` e la riassegna da sola ai collegamenti successivi, finché resta libera.

Il numero di serie è facoltativo ma distingue due dischi dello stesso modello, ed è un identificativo reale: sta solo in `profilo.json`, mai nell'esempio. Lo script non toglie mai la lettera a un altro disco: se è occupata si ferma e lo dice. Un disco non collegato durante la catena si sistema dopo, con `.\scripts\Prima-Installazione.ps1 -Applica -Passi SUPPORTI -SenzaSnapshot`, oppure direttamente con `.\scripts\Imposta-LetteraSupporto.ps1`, che senza `-Applica` dice soltanto cosa farebbe.

## Gli applicativi: Ninite o winget

Il passo `APPLICATIVI` mette il software di base sulla macchina vergine, subito dopo il paracadute e prima della pulizia: è il momento in cui non c'è ancora niente da rompere e la fotografia iniziale è già stata presa. Si sceglie nel profilo fra due vie che **non sono equivalenti**, e vale la pena sapere in cosa differiscono.

**winget** è la via che si accorda con il resto della catena. Verifica l'hash di ogni pacchetto dal manifesto del suo repository, è già dentro Windows, e il progetto lo usa già in `Reinstall-Software.ps1`. Gli identificativi si trovano con `winget search`.

**Ninite** è comodo: una pagina, si spuntano i programmi, esce un installatore che li mette tutti senza chiedere niente e senza barre degli strumenti. Ma ha due proprietà che lo mettono fuori dalle regole di questa catena, e il progetto non fa finta che le segua.

*Non è appuntabile.* Ninite costruisce l'eseguibile a ogni richiesta. Lo abbiamo misurato: due scaricamenti della stessa identica selezione, a pochi secondi di distanza, hanno la stessa dimensione (433.816 byte) e **digest SHA-256 diversi**. Non esiste quindi un digest da mettere nel manifesto, e non è un difetto di Ninite: è come funziona, e per giunta installa sempre le *ultime* versioni, quindi la stessa selezione oggi e fra un mese non produce lo stesso PC. Tutta la catena esiste per rendere ripetibile una prima installazione; questo passo, con Ninite, ripetibile non è.

*Non è open source.* È un servizio chiuso, gratuito per uso personale, mentre l'uso in azienda ricade sotto Ninite Pro, che si paga.

Se lo si usa lo stesso - ed è una scelta legittima su un PC personale - la catena fa le due cose che restano possibili: verifica la **firma Authenticode** dell'eseguibile e si ferma se non è valida, e stampa il **digest della copia effettivamente eseguita**, da annotare nel changelog. Non è un digest atteso, è un digest testimoniato: dice almeno *cosa* è stato eseguito quel giorno.

Le voci di Ninite nel profilo sono i nomi che compaiono nel suo indirizzo: `ninite.com/7zip-vlc-firefox/ninite.exe` diventa `["7zip", "vlc", "firefox"]`.

## Netdata: perché non si installa da solo

Netdata è il terzo strumento, e ha una natura diversa dagli altri due: non toglie, installa un servizio che resta acceso e raccoglie metriche al secondo. Si disinstalla come un normale MSI, quindi è reversibile.

La catena Windows non lo installa più, e al suo posto ci sono windows_exporter e Alloy, descritti in `docs/17`. Resta nel manifesto per Linux. Il motivo è una scelta, non un limite tecnico. Dalla documentazione di Netdata: **su Windows, con il piano gratuito Community, il cruscotto locale `http://localhost:19999` è bloccato**. L'agente raccoglie, ma i dati si guardano su Netdata Cloud. Le conseguenze sono due, e sono entrambe importanti qui:

- **senza token** di aggancio l'agente gira e non mostra niente, né in locale né altrove: si installa un servizio inutile;
- **con il token** le metriche della macchina escono verso un servizio di terze parti, cosa che su una macchina aziendale è una decisione di chi governa i dati, non di chi installa il PC.

Chi lo installa a mano tenga presente che l'agente apre la **porta 19999 in ascolto**, visibile nella sezione superficie d'attacco dello snapshot.

Il digest di Netdata nel manifesto non è calcolato da noi su una copia scaricata una volta: è quello pubblicato dall'autore nel file `sha256sums.txt` della release. È una differenza che conta, perché un digest calcolato su ciò che si è scaricato certifica solo che il file non è cambiato *dopo*.

## Portare tutto su un PC senza rete

`scripts\Prepara-Chiavetta.ps1`, da lanciare **sulla macchina vecchia**, mette in una cartella sola le tre cose che al PC nuovo servono e che non si trovano là:

```powershell
.\scripts\Prepara-Chiavetta.ps1 -Destinazione E:\
```

Dentro ci finiscono il progetto senza cronologia git, senza `snapshots\` e senza `_notes\`; gli strumenti alle versioni appuntate, **già verificati**; e `software_winget.json`, cioè l'elenco dei programmi della macchina vecchia, che nasce da uno snapshot e non può stare nel repository. Più un `LEGGIMI.txt` con la sequenza.

Il profilo viene copiato solo con `-ConProfilo`, e se contiene un token lo script avvisa che da quel momento la chiavetta è essa stessa un segreto.

Sul PC nuovo si copia tutta la cartella, non solo `windows-status\`: finché gli strumenti e l'elenco dei programmi le restano accanto, le voci di menu li trovano da sole. Senza rete la catena funziona, tranne winget che scarica i programmi. Se stanno altrove si passa `-Cartella` a `Prima-Installazione.ps1` e `-Json` a `Reinstall-Software.ps1`.

## Dove sono arrivato

Su una macchina nuova si perde facilmente il conto, soprattutto fra i due riavvii. La voce `P` di `Avvia.ps1` - *PC NUOVO: percorso guidato* - stampa la sequenza con lo stato di ogni passo e la voce di menu che lo esegue.

Distingue tre cose e non ne confonde nessuna: `[x]` fatto, `[ ]` da fare, `[?]` **non verificabile da qui**. L'immagine Veeam, per esempio, resta `[?]`: nessuno script può sapere se è stata fatta, e fingere di saperlo sarebbe peggio che ammetterlo.

## Aggiornare le versioni appuntate

I tre progetti sono vivi e cambiano spesso. Appuntare una versione significa che la catena resta ripetibile, non che si resta indietro per sempre: l'aggiornamento è un atto deliberato.

1. Si guarda cosa è cambiato a monte, dal commit appuntato a quello nuovo.
2. Si calcola il digest del nuovo file di ingresso: `(Get-FileHash .\Win11Debloat.ps1 -Algorithm SHA256).Hash`.
3. Si aggiornano `commit`, `commit_data` e `sha256` in `scripts\prima-installazione\strumenti.json`.
4. Si prova su una macchina di prova o in una macchina virtuale.
5. Si annota nel changelog della mappa.

Per Win11Debloat il manifesto punta al **tag di rilascio** e non alla punta del ramo: un rilascio è un artefatto che l'autore ha dichiarato stabile. RemoveWindowsAI non pubblica rilasci, quindi lì si appunta un commit.

Se un giorno il digest non corrisponde senza che nessuno abbia aggiornato il manifesto, la risposta giusta non è aggiornare il manifesto: è guardare perché. Il primo caso reale, il 24/12/2026, non era un file alterato: Git per Windows converte i fine riga in CRLF durante lo scaricamento, e il digest si calcola sui byte originali. Lo script clona ora con `core.autocrlf=false`; una copia scaricata prima della correzione resta convertita e va eliminata dalla cartella di lavoro.

## Dopo: cosa resta

`-Controlla` cerca i residui noti - pacchetti il cui nome contiene Copilot, Recall, AIX, AppChat, WindowsWorkload, ClickToDo; il servizio `WSAIFabricSvc`; le attività pianificate con AI, Recall o Copilot nel nome; lo stato della funzionalità opzionale Recall - e poi esegue il confronto fra le due fotografie.

Qualche residuo è normale e non significa che lo strumento abbia fallito: una parte delle funzioni AI non si tocca da script, e l'autore tiene una pagina apposta, `OtherAIFeatures.md`, con quello che va spento a mano. Un aggiornamento di Windows può inoltre rimettere qualcosa: RemoveWindowsAI installa per questo un'attività pianificata che ricontrolla dopo gli aggiornamenti, ed è il motivo per cui conviene rifare `-Controlla` dopo il primo Patch Tuesday della macchina.

## Rapporto con gli altri documenti

`docs/00_GUIDA_OTTIMIZZAZIONE.md` resta il documento del debloating **manuale e ragionato** su una macchina già in servizio, dove ogni categoria si valuta e si verifica. Questo documento copre il caso opposto: una macchina nuova, dove si può essere molto più decisi perché non c'è niente da rompere e l'immagine è appena stata fatta.

`docs/02` ha la procedura dell'immagine Veeam, che qui è il paracadute. `docs/05` è la guida rapida d'uso del progetto. Il changelog degli interventi, come sempre, sta nella mappa: lo script stampa a fine corsa la riga già pronta da incollare.
