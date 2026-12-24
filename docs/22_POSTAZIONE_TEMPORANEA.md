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

Per portare anche gli altri progetti serve lo snapshot di `sync-dev` sullo stesso disco. Se si vuole il rientro guidato lo si prenota con `Rientro-Sviluppo.ps1 -Azione Prenota` e si aspetta il messaggio «Base di rientro pronta». Vanno poi verificati due accessi che da fuori possono mancare: le caselle che ricevono i codici di login degli account e il secondo fattore di GitHub.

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

Il comando installa ciò che manca e poi procede in sei passi, ciascuno con conferma: progetto e template, programmi npm con Claude Code e Codex, account e comandi brevi, VS Code, chiave SSH, altri progetti. Rilanciarlo non sovrascrive un progetto già presente, e di ogni file di configurazione esistente conserva una copia con suffisso `.prima-della-postazione`.

I progetti finiscono in `C:\sviluppo` oppure in `~/sviluppo`. Utente e percorsi si ricavano dalla macchina di arrivo. Se sulla macchina di partenza i progetti stavano in radice a un disco, per esempio `E:`, su Windows quella lettera viene fatta puntare alla cartella locale, anche dopo un riavvio, così i percorsi scritti nei progetti restano validi. Se la lettera è già un altro disco non viene toccata: la configurazione degli agenti viene riscritta con i percorsi locali, mentre quelli scritti dentro i singoli progetti restano da correggere.

A mano restano tre cose: aggiungere a GitHub la chiave pubblica che il comando stampa, fare un login per ciascun comando `claude-accountN` e `codex-accountN`, ogni volta in una finestra privata del browser perché altrimenti il login riusa l'account già aperto, controllando con `/status` di essere sull'account giusto, e approvare gli hook di Codex con `/hooks`. Alla fine `avvia.ps1 verifica` oppure `avvia.sh verifica` stampa un esito per riga.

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

I progetti vanno in `rientro-casa` sul disco, mai sopra lo snapshot: la copia di partenza serve intatta per il confronto a tre versioni. Sul PC di partenza si esegue il comando `Rientro-Sviluppo.ps1 -Azione Anteprima` che viene stampato, poi lo stesso con `Importa`. Nel frattempo gli stessi progetti non si toccano sul PC di partenza, nemmeno con un commit: due storie git divergenti fermano l'importazione. Se il lavoro è stato pubblicato su GitHub e non ci sono file privati cambiati, basta un `git pull`.

Finito il periodo, sulla macchina temporanea si esce da ogni account e su GitHub si toglie la sua chiave.

## Differenze su Linux, dichiarate

Gli account e i comandi sono gli stessi. Non c'è la pulizia automatica delle conversazioni a fine sessione, che per Codex esiste solo in PowerShell e per Claude va compilata a mano, né la cassetta dei messaggi fra sessioni. I percorsi `E:` nei file `.mcp.json` di alcuni progetti non valgono. Gli script `.ps1` di questo progetto restano per Windows.
