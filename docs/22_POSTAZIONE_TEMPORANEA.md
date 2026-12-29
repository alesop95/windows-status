# 22 - La stessa postazione su un'altra macchina, Windows o Linux

> Un kit su disco esterno e un comando solo. Dopo, su quella macchina si apre un terminale, si scrive `claude-account1` o `codex-account1` e si lavora come qui, con questo progetto presente e completo.

## Che cosa c'è nel kit

Il kit lo scrive `scripts/postazione/postazione.py esporta` e pesa circa 70 MB. Contiene questo progetto e il template degli agenti con storia git, note private e design system; per ogni account Claude le istruzioni globali, le regole, l'instradamento dei modelli, la skill `graphify` e le preferenze; le estensioni e le impostazioni di VS Code; l'elenco dei pacchetti npm globali e dei repository con la loro identità git.

Non contiene credenziali. Login, token, chiavi SSH e file `.env` restano fuori per costruzione, e l'esportazione si ferma se ne trova uno nella configurazione. Il kit porta comunque note private: si tratta come un documento riservato e non si carica in rete.

## Prima di partire

Dal menu del progetto è la voce `K` di `Avvia.ps1`, che chiede la cartella e scrive il kit. Il comando equivalente:

```powershell
cd "E:/windows-status"
python scripts/postazione/postazione.py esporta --kit J:/kit-postazione
```

Per portare anche gli altri progetti serve lo snapshot di `sync-dev` sullo stesso disco. Se si vuole il rientro guidato lo si prenota da `sync-dev` con `Rientro-Sviluppo.ps1 -Azione Prenota` prima di lanciare il backup, e si aspetta il messaggio «Base di rientro pronta»: senza prenotazione quel messaggio non compare. La conferma è `Rientro-Sviluppo.ps1 -Azione Stato`, che deve dire `Base pronta: True`. Il kit si crea dopo il backup: se fosse più vecchio, al ritorno questo progetto e il template annullerebbero le modifiche fatte fra i due, e `riporta` in quel caso si rifiuta. Vanno poi verificati due accessi che da fuori possono mancare: le caselle che ricevono i codici di login degli account e il secondo fattore di GitHub.

## Prima di tutto: Claude e Claude Code

Con Claude già attivo il resto dell'allestimento si fa conversando, senza conoscere gli script. Su Windows si installa l'app desktop, si accede e si apre il progetto nella scheda Code: da lì l'agente legge questo repository e guida i passi. Per lavorare non serve passare al terminale, che resta necessario per i comandi che l'agente lascia al proprietario.

```powershell
winget install --id Anthropic.Claude --exact --source winget
```

I comandi `claude-accountN` usano invece Claude Code da riga di comando, che si installa a parte e si verifica in un terminale nuovo con `claude --version`.

```powershell
irm https://claude.ai/install.ps1 | iex
```

## Sulla macchina nuova

Su Windows basta il doppio clic su `INSTALLA.cmd` nella cartella del kit, dove `LEGGIMI.txt` riassume i passi. Il comando equivalente, da un terminale normale e non amministratore:

```powershell
powershell -ExecutionPolicy Bypass -File J:\kit-postazione\avvia.ps1
```

Su Linux, dalla cartella in cui il disco è montato:

```bash
bash kit-postazione/avvia.sh
```

Il comando installa ciò che manca e poi procede in sette passi, ciascuno con conferma: progetto e template, programmi npm con Claude Code e Codex, account e comandi brevi, strumenti dei documenti, VS Code, chiave SSH, altri progetti. Rilanciarlo non sovrascrive un progetto già presente, e di ogni file di configurazione esistente conserva una copia con suffisso `.prima-della-postazione`.

I progetti finiscono in `C:\sviluppo` oppure in `~/sviluppo`. Utente e percorsi si ricavano dalla macchina di arrivo. Se sulla macchina di partenza i progetti stavano in radice a un disco, per esempio `E:`, su Windows quella lettera viene fatta puntare alla cartella locale, anche dopo un riavvio, così i percorsi scritti nei progetti restano validi. Se la lettera è già un altro disco non viene toccata: la configurazione degli agenti viene riscritta con i percorsi locali, mentre quelli scritti dentro i singoli progetti restano da correggere.

A mano restano quattro cose: aggiungere a GitHub la chiave pubblica che il comando stampa, che vale per push e pull, fare l'accesso di `gh` con `gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web`, che serve all'agente per le richieste di unione e segue l'account aperto nel browser, fare un login per ciascun comando `claude-accountN` e `codex-accountN`, ogni volta in una finestra privata del browser perché altrimenti il login riusa l'account già aperto, controllando con `/status` di essere sull'account giusto, e approvare gli hook di Codex con `/hooks`. Alla fine `avvia.ps1 verifica` oppure `avvia.sh verifica` stampa un esito per riga.

Altri progetti si aggiungono quando servono. Si copiano dallo snapshot, con le note private, se il disco è collegato; altrimenti si clonano da GitHub.

```powershell
powershell -ExecutionPolicy Bypass -File J:\kit-postazione\avvia.ps1 copia --progetti my-cv harmony-book
```

Le dipendenze escluse dal backup, come `node_modules`, si reinstallano in ciascun progetto.

## Che cosa ha insegnato la prima macchina nuova

Prova reale del 24/12/2026 su un portatile con Windows 11 Home, a partire dal disco esterno e senza il kit.

Git rifiuta un repository su un disco exFAT, che non registra il proprietario dei file. Si copia il progetto sul disco interno e si lavora da lì, invece di aggiungere eccezioni globali. Un controllo lanciato sul disco esterno può non aver letto niente: dal 24/12 quello di anonimizzazione in quel caso si ferma con uscita 2.

`Agenti.ps1 installa` crea le radici e i comandi, ma non esegue login. In un terminale nuovo si usa `claude-account1`, oppure `codex-account1 login`, un account alla volta e con una finestra privata del browser. Il percorso `scripts/Avvia-Codex.ps1` che l'installatore suggerisce non esiste in questo progetto.

Tre avvisi dell'installatore non bloccano l'uso: le copie protette del controllo Craft e della memoria di sessione per Codex richiedono un terminale amministratore, la configurazione di `instradamento-modelli` si crea con il suo installatore, e lo stato del plugin di Codex si verifica solo dopo il login.

## La verifica, con o senza kit

Il PC del 24/12 era stato preparato con la catena di `docs/16` e senza kit, e la verifica girava soltanto dal kit: nessuno ha quindi controllato il risultato, e gitleaks mancava senza che niente lo dicesse. Dal 25/12 la verifica parte anche dal repository, con la voce `Kv` del menu oppure così:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/postazione/avvia.ps1 verifica
```

Con `programmi` al posto di `verifica`, voce `Kp`, installa prima i programmi di base mancanti, dopo un `SI`. L'elenco è uno solo, `scripts/postazione/programmi.json`: lo leggono l'installazione, la verifica e il kit. Un programma nuovo si aggiunge lì, fra i `base` se senza di lui la postazione non funziona, fra i `facoltativi` se serve a un progetto solo.

La stessa voce installa i pacchetti Python che i controlli richiedono, elencati sotto `python` nello stesso file. Va lanciata da un terminale aperto fuori dalle app: un'app dello Store, come quella di Claude, tiene una copia sua di AppData, quindi un pacchetto installato da lì risulta presente nell'app e assente nel terminale. Lanciata dall'app, la verifica riconosce la copia privata dal percorso reale del file, segna `[?]` e chiede di ripeterla da un terminale.

La verifica dà tre livelli. Le righe `[x]` e `[ ]` decidono se il PC è pronto. I facoltativi assenti si elencano con lo scopo e il comando, e non contano come difetto. Gli avvisi sui progetti dicono che cosa un progetto copiato si aspetta e qui non c'è: controlli di git che puntano a una cartella inesistente, percorsi assenti in `.mcp.json`, progetti in cui `chiudi` non cerca password e chiavi. Si correggono nel progetto interessato. Dal repository non si confrontano le estensioni di VS Code, perché il loro elenco sta nel kit, e si vedono solo gli account già presenti sul PC.

I controlli su ogni commit, cioè le identità e i passi `.githooks` di ogni progetto allineato, password e chiavi comprese, dipendono da un'impostazione del PC, cioè un hook globale di git: non sta nelle cartelle dei progetti e quindi non viaggia con loro. La attiva il passo 3 del kit, oppure la voce `Kg` senza kit. L'elenco del PC, `~/.config/identita-personali.txt`, nasce da due file privati che il kit porta con sé e che `git pull` non porta. `_notes/identita-macchina.txt` di questo progetto dice quali repository sono di lavoro, con le righe `ambito:`, e quali identificativi di lavoro non devono finire negli altri, con le righe `lavoro:`. `_notes/allineamento/identita-personali.txt` del template elenca quelli personali, cercati nei soli repository di lavoro. Un PC che ha già un elenco lo conserva: la voce aggiunge soltanto le righe che mancano, dopo averne salvato una copia. Se non le trova da nessuna parte non attiva niente, perché il controllo rifiuterebbe ogni commit dei progetti personali. Un hook globale diverso già presente non viene toccato.

`_notes/identita-macchina.txt` si scrive così, con i valori veri al posto di quelli fra parentesi angolari. Un `ambito:` è un frammento del remoto o dell'indirizzo git che si trova solo nei repository di lavoro.

```text
ambito: <parte del remoto o della posta di lavoro>
lavoro: @<dominio di lavoro>
lavoro: <organizzazione GitHub di lavoro>
```

Il controllo dipende dal PC su cui si sviluppa, per tre ragioni che la voce `Kg` e la verifica `Kv` guardano da sole. L'hook è una copia, che invecchia quando il template cambia: `Kv` la confronta con il modello byte per byte. I controlli si leggono dalla cartella del template scritta in `~/.config/template-claude-path.txt`: se sta su un disco esterno e il disco è staccato o ha cambiato lettera, ogni commit si ferma, quindi `Kg` chiede prima di sostituire un percorso ancora valido. E senza gitleaks 8.19 o successivo l'hook ferma ogni commit: `Kg` lo prova prima e, se manca, lascia l'hook di prima. `Kg` si lancia quindi dalla copia del progetto su cui si lavora in quel PC, e si rilancia dopo ogni aggiornamento del template che tocca l'hook.

## Gli strumenti dei documenti

Per produrre un documento con il design system servono tre cose oltre al design system stesso: il nome di quello predefinito, i caratteri che nomina e le applicazioni Craft che lo applicano. La voce `Kd` le mette tutte, con o senza kit, e il kit la esegue al passo 4.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/postazione/avvia.ps1 documenti
```

Su Windows la voce rifà la suite com'era sul PC di partenza: prima ArtCraft Launcher, poi tutte le applicazioni che il launcher offre, con i loro installatori e mai con le copie portabili. Prima di scaricare mostra nome, versione, peso e indirizzo di ognuna e aspetta un `SI`; quelle di altri autori hanno una domanda a parte. Il 29/12/2026 erano 21 applicazioni per circa 2,2 GB. L'impronta pubblicata di ogni file si verifica dopo lo scaricamento e di nuovo prima di installare. Un'applicazione ufficiale senza firma valida non si installa; per una di altri autori la voce lo dice e chiede ancora, e il 29/12 erano due, SolidCraft e NoteCraft.

Il launcher apre la sua finestra, dove si legge e si accetta la licenza. Le applicazioni si installano senza finestre e quindi senza mostrare la licenza, che sta nel repository di ognuna: Windows chiede l'autorizzazione una volta per tutte. Alla fine il launcher, se è aperto, va chiuso e riaperto, perché tiene l'elenco vecchio. Da lì in poi gli aggiornamenti li fa lui, e la voce rilanciata installa soltanto ciò che manca. `Kv` segnala il launcher assente, le applicazioni mancanti e le copie portabili al posto di quelle di Windows.

Il 29/12, sul portatile personale, i 21 installatori sono andati a buon fine con lo stesso comando, `msiexec` con `ALLUSERS=1` da un solo processo con privilegi: 14 applicazioni in `C:/Program Files/ArtCraft`, 7 in una cartella propria di `C:/Program Files`, con i nomi registrati del PC di partenza. Quella prova ha usato uno script a parte; la voce `Kd` è stata provata su scaricamento, impronte e firme, non ancora su un'installazione intera da un PC vuoto.

Su Linux restano le copie portabili dell'ultima versione, scaricate da `craft-apps.py` del template: quelle elencate sotto `craft` in `programmi.json`, o tutte le ufficiali con `--tutti` in fondo al comando. Lì rilanciare la voce aggiorna quelle vecchie.

I caratteri si leggono dal file di stile di ogni design system presente e non sono scritti qui. I file stanno nella cartella `fonts` del pacchetto, fra le note private del template, quindi viaggiano con il kit; si installano per il solo utente, senza amministratore. Se un design system nomina un carattere che il pacchetto non contiene, `Kv` lo dice: si aggiunge il file a quella cartella e si rilancia `Kd`.

Il design predefinito è il nome scritto in `predefinito.txt` nel magazzino. Se ce n'è uno solo lo scrive `Kd`; se sono più di uno vale quello portato dal kit, altrimenti lo sceglie il proprietario. Gli stili dei progetti di lavoro stanno in `~/.craft-apps`, e arrivano soltanto con un kit creato su un PC che li ha.

La voce si lancia da un terminale: dentro un'app dello Store i file finirebbero in una copia che il terminale non vede, e il comando si ferma prima di scrivere.

## Gli errori della prima macchina, e che cosa li impedisce adesso

| Che cosa è successo | Che cosa lo impedisce |
|---|---|
| gitleaks mancava e nessun installatore lo conteneva | elenco unico `programmi.json`; verifica `Kv` |
| `chiudi` non cercava password e chiavi e diceva «Controlli verdi» | copia dello strumento in `tools/`, una prova che la pretende, avviso di `Kv` su ogni altro progetto scoperto, anche se non ha `chiudi`; la causa sta nel template, lezione L-032 |
| i pacchetti Python installati dall'app non esistevano per il terminale, e `chiudi` si fermava | elenco `python` in `programmi.json`; `Kv` distingue la copia privata dell'app |
| applicazioni Craft, caratteri e design predefinito mancavano, e `Kv` non lo diceva | passo 4 del kit, voce `Kd`, righe di `Kv`; prove |
| le applicazioni Craft erano copie portabili, senza launcher, diverse dal PC di partenza, e `Kv` dava tutto a posto | `Kd` usa launcher e installatori; `Kv` pretende la stessa forma; prove; lezione L-043 |
| `.mcp.json` conteneva ancora il server segnaposto, che falliva a ogni avvio | avviso di `Kv` |
| un programma assente faceva cadere lo script a metà | l'assenza è un esito, con una prova |
| il controllo delle identità non era stato portato | passo 3 del kit, voce `Kg`, riga di `Kv` |
| `Kv` dava `[x]` con un hook vecchio o un elenco incompleto, e `Kg` avrebbe spostato i controlli sul disco esterno senza chiedere | `Kv` confronta hook, elenco, percorso e gitleaks; `Kg` completa l'elenco e chiede; prove; lezione L-044 |
| `Kg` avrebbe installato il solo elenco del template, e ogni commit dei progetti personali sarebbe stato rifiutato | pretende `_notes/identita-macchina.txt` con le righe `ambito:` e `lavoro:`, una prova |
| la ripresa della catena dopo il riavvio saltava quattro passi, oppure rifaceva la fotografia iniziale | voce `9b`, una prova che confronta i passi |
| le voci protette coprivano i servizi e non le attività, gli avvii e le app | nomi e cartelle nel filtro, una prova |
| `Kv` dava per buoni comandi brevi che un terminale vero avrebbe rifiutato | la verifica usa la politica di esecuzione dell'utente e pretende almeno un account |
| la verifica pretendeva il kit | `Kv` funziona dal repository |
| hook e `.mcp.json` puntavano a cartelle della macchina di partenza | avvisi di `Kv`, progetto per progetto |
| un progetto è arrivato con la storia git incompleta | avviso di `Kv`, provato su ramo perso, oggetti persi e `.git` che punta altrove |
| il digest di Win11Debloat non tornava, per i fine riga convertiti da Git | clone senza conversione, `.gitattributes`, una prova |
| lo snellimento proponeva di spegnere l'audio del portatile | voci audio protette nella catena, una prova |
| il controllo di anonimizzazione dichiarava pulito senza aver letto file | esce con 2 se non legge niente, una prova |
| un solo file con percorso oltre 260 caratteri fermava la copia dei progetti e tutto ciò che segue | percorsi estesi, e un progetto che fallisce non ferma gli altri; una prova |
| al ritorno i file che il kit non porta sarebbero risultati cancellati | `riporta` li riprende dallo snapshot e rifiuta un kit più vecchio dello snapshot; prove su elenchi, maiuscole e date |
| `riporta` si fermava a metà su un nome sbagliato, e il comando aveva la lettera del disco di qui | controllo di tutti i nomi prima di copiare; comando che trova il disco, provato in PowerShell |
| `Kc` e `Kr` guardavano `C:\sviluppo` anche con i progetti altrove | il menu passa la cartella accanto al repository, una prova |
| RemoveWindowsAI non partiva con il profilo d'esempio o con aggiornamenti in sospeso, e nessuno strumento partiva da una cartella con spazi: risultavano eseguiti | opzioni e percorso passati in modo corretto, un codice di uscita di errore o un aggiornamento in sospeso fermano la catena e danno il comando di ripresa; una prova con uno strumento finto |
| il gitleaks di Debian e Ubuntu esce senza controllare e valeva come pulito | il controllo si ferma e chiede la 8.19, una prova |
| gli script portavano percorsi e utente della prima macchina | una prova che cerca valori fissi negli script |

Un errore nuovo si chiude nello stesso modo: una riga qui, e un controllo che lo fa emergere da solo.

Il file `.gitattributes` tiene a LF i fine riga di questo repository, qualunque sia l'impostazione del PC. Git per Windows la applica a ogni clone, e un file convertito cambia digest e produce differenze che nessuno ha scritto.

## Pulizia di Windows

È la catena di `docs/16`, con il profilo per PC personale già dentro il kit. Si lancia da un terminale amministratore, usando il percorso reale perché quel terminale non vede `E:`.

```powershell
cd C:\sviluppo\windows-status
powershell -ExecutionPolicy Bypass -File .\scripts\Prima-Installazione.ps1 -Applica
```

Su un PC che contiene già dati si aggiunge `-Passi SNAPSHOT,PARACADUTE,DEBLOAT,CONTROLLO`, che salta la rimozione dei componenti AI, reversibile solo in parte.

## Il ritorno

```powershell
powershell -ExecutionPolicy Bypass -File J:\kit-postazione\avvia.ps1 riporta --progetti my-cv
```

I progetti vanno in `rientro-casa` sul disco, mai sopra lo snapshot: la copia di partenza serve intatta per il confronto a tre versioni. Sul PC di partenza, da `sync-dev`, si esegue il comando `Rientro-Sviluppo.ps1 -Azione Anteprima` che viene stampato e salvato in `rientro-casa/COMANDO-RIENTRO.txt`, poi lo stesso con `Importa`; il comando cerca la cartella su tutti i dischi, perché la lettera cambia da un PC all'altro. Prima di tutto si aggiorna `sync-dev` sul PC di partenza alla versione dal 27/12/2026 in poi: quelle precedenti si fermano se un progetto contiene un percorso oltre 260 caratteri, e dove Windows non li ha attivati non conclude nemmeno il backup. Nel frattempo gli stessi progetti non si toccano sul PC di partenza, nemmeno con un commit: due storie git divergenti fermano l'importazione. Se il lavoro è stato pubblicato su GitHub e non ci sono file privati cambiati, basta un `git pull`.

Questo progetto e il template viaggiano nel kit senza snapshot, archivi privati e credenziali. Al ritorno `riporta` li riprende dallo snapshot sul disco, altrimenti il rientro li leggerebbe come cancellati e li toglierebbe dal PC di partenza; senza snapshot si rifiuta e indica git.

Se il kit è stato cancellato, la voce `K` lo ricrea sullo stesso disco; la data che conta per il controllo resta quella del kit da cui il PC è stato installato, conservata accanto ai progetti. Se invece i progetti si trovano già sul disco, perché si è lavorato lì sopra, il kit non serve: si passa la loro cartella a `-CartellaLavoro`.

Il controllo globale dei commit vale su ogni PC, anche su quello di partenza, e si aggiorna a mano perché non viaggia con i progetti. Al ritorno, in quest'ordine: `git pull` del template e di questo progetto; gitleaks 8.19 o successivo, altrimenti ogni commit si ferma; `_notes/identita-macchina.txt` ripreso dal disco, perché git non lo porta; poi la voce `Kg`, lanciata dalla copia del progetto sul PC e non da quella sul disco. `Kv` conferma che l'hook è uguale al modello del template e che non manca niente.

Finito il periodo, sulla macchina temporanea si esce da ogni account, compreso `gh auth logout`, e su GitHub si toglie la sua chiave.

## Differenze su Linux, dichiarate

Gli account e i comandi sono gli stessi. Non c'è la pulizia automatica delle conversazioni a fine sessione, che per Codex esiste solo in PowerShell e per Claude va compilata a mano, né la cassetta dei messaggi fra sessioni. I percorsi `E:` nei file `.mcp.json` di alcuni progetti non valgono. Gli script `.ps1` di questo progetto restano per Windows.
