# 01 -  Mappa configurazione (documento vivo)

> Questo è il documento che **tieni sempre aggiornato**. Le sezioni 🔄 si popolano dai file prodotti da `scripts\Snapshot-Stato.ps1` (cartella `snapshots\snapshot_*`): a fianco di ogni sezione trovi il file sorgente. Le sezioni ✍️ sono decisioni umane da compilare autonomamente.
> 
> **Segreti = mai qui.** Si indica solo *dove* sono custoditi (password manager, Entra ID, ecc.). Se si versione una copia *compilata* con dati reali, chiamala `01_MAPPA_CONFIGURAZIONE.compilata.md` (è già in `.gitignore`) e valuta bene prima di un push pubblico.

Ultimo aggiornamento: `____-__-__`  •  Aggiornato da: `__________`

---

## 1. 🔄 Identità e hardware macchina -  *da `SUMMARY.txt`, `join_dsregcmd.txt`, `hardware_*.csv`*

| Campo                    | Valore                                 |
| ------------------------ | -------------------------------------- |
| Hostname                 | `__________`                           |
| Marca / Modello / Serial | `__________`                           |
| CPU / RAM                | `__________`                           |
| Edizione / Build Windows | `__________`                           |
| Licenza Windows          | `edizione / canale (Retail/OEM/Volume) / stato / tipo` (da `licenza_windows.txt`) |
| Licenza - dove/come gestita | `__________` ✍️ (digitale legata ad account MS? chiave retail nel password manager? OEM in firmware?) |
| Stato join               | `Entra ID joined` (AzureAdJoined: YES) |
| Tenant (nome / ID)       | `__________`                           |
| Gestita da Intune/MDM    | `Sì / No` (riga MDMUrl in dsregcmd)    |
| Scheda madre / BIOS      | `__________` (da `hardware_inventario.txt`) |
| RAM (banchi / totale)    | `__________` (da `hardware_ram.csv`)   |
| Dischi (tipo/bus/salute) | `__________` (da `hardware_dischi.csv`) |
| Tabella partizioni (stile GPT/MBR, per disco) | `__________` (da `hardware_dischi_tabella.csv`, `hardware_partizioni.csv`; include le partizioni senza lettera come EFI/Recovery/MSR) |
| USB (controller / dispositivi / dischi di massa) | `__________` (da `hardware_usb_*.csv`) |
| Rete (adattatori / link) | `__________` (da `hardware_rete_adattatori.csv`) |
| Monitor collegati        | `__________` (da `hardware_monitor.csv`) |

---

## 2. 🔄 Account e sessioni -  *da `account_locali.csv`, `sessioni_quser.txt`*

### Amministratori locali

| Account      | Tipo (locale / Entra / Microsoft) | Note         |
| ------------ | --------------------------------- | ------------ |
| `__________` | `__________`                      | `__________` |

### Tutti gli account / profili (multi-account)

| Account (profilo C:\Users) | Uso          | Può accedere? |
| -------------------------- | ------------ | ------------- |
| `__________`               | `__________` | `Sì / No`     |

### Sessioni all'ultimo snapshot

| Utente       | Stato         | Ora accesso  |
| ------------ | ------------- | ------------ |
| `__________` | `Active/Disc` | `__________` |

> ✍️ Account non riconosciuti → indagare. Questo è lo "stato sempre monitorabile" che volevi.

---

## 3. 🔄 Software installato -  *da `software_winget.*`, `software_registro.csv`, `app_appx_*`*

| Software critico                  | Versione     | Origine (WinGet id / Store / installer) |
| --------------------------------- | ------------ | --------------------------------------- |
| Veeam Agent for Microsoft Windows | `__________` | installer Veeam                         |
| Microsoft 365 / Office            | `__________` | `__________`                            |
| `__________`                      | `__________` | `__________`                            |

> Reinstallazione su PC nuovo: `scripts\Reinstall-Software.ps1` (usa `software_winget.json`, reinstalla all'ultima versione). Software non-WinGet: reinstallo manuale da `software_registro.csv`. Driver di terze parti necessari su nuovo hardware: `driver_terze_parti.csv` (+ `Export-WindowsDriver` per i file; vedi `docs/02`, "Software e driver per il nuovo hardware").

---

## 4. 🔄 Configurazioni di Claude -  per ogni account- - *da `utenti\<acct>_claude.txt`*

> Multi-account: una riga per profilo. Lo snapshot salva inventario + `.claude.json`/`settings.json`/ `CLAUDE.md` **oscurati** (mai `.credentials.json`).

| Account      | Claude configurato? | Server MCP impostati | CLAUDE.md utente | Note (modello, alias, ecc.) |
| ------------ | ------------------- | -------------------- | ---------------- | --------------------------- |
| `__________` | `Sì/No`             | `__________`         | `Sì/No`          | `__________`                |

> ✍️ Login Claude (account/API key): **dove** è custodito → `__________` (non la credenziale).

---

## 5. 🔄 Configurazioni di sviluppo -  per account- - *da `utenti\<acct>_gitconfig.txt`, `utenti\<acct>_ssh.txt`, `utenti\_dev_<acct>.txt`*

### git

| Account      | user.name / user.email | Credential helper | Default branch | Note         |
| ------------ | ---------------------- | ----------------- | -------------- | ------------ |
| `__________` | `__________`           | `__________`      | `__________`   | `__________` |

### Chiavi SSH (solo riferimento; chiavi private MAI qui)

| Account      | Chiavi presenti (nomi) | Chiave pubblica registrata su | Note         |
| ------------ | ---------------------- | ----------------------------- | ------------ |
| `__________` | `__________`           | `GitHub / NAS / ___`          | `__________` |

### Toolchain (Node/Python/.NET/VS Code/WSL…)

| Account      | Strumenti principali e versioni | Estensioni VS Code chiave | WSL distro   |
| ------------ | ------------------------------- | ------------------------- | ------------ |
| `__________` | `__________`                    | `__________`              | `__________` |

> ✍️ Per avere i dati *live* di sviluppo di ogni account, esegui `Snapshot-Stato.ps1 -Scope User` loggato con quell'account (i file su disco si leggono comunque tutti con lo snapshot admin).

> 🔄 La toolchain aggiunta dagli **altri progetti** della macchina (`X:\`, `E:\`) è censita a parte in `09_TOOLCHAIN_DA_ALTRI_PROGETTI.md`. La sezione 13 dello snapshot riporta anche `yarn`, tutti gli interpreti Python (`py -0`), i pacchetti `pip --user`, gli SDK e i runtime .NET, `deno`, `ffmpeg` e la cache Playwright. Lo SDK .NET 10 è presente dal 2026-09-23; non dedurre l'assenza di SDK da un censimento precedente.

---

## 6. 🔄 Servizi modificati rispetto al default -  *confronto via `Compare-Snapshot.ps1`*

| Servizio     | Default      | Impostato    | Data         | Motivo       | Come annullare |
| ------------ | ------------ | ------------ | ------------ | ------------ | -------------- |
| `__________` | `__________` | `__________` | `____-__-__` | `__________` | `__________`   |

---

## 7. 🔄 Avvio e attività pianificate -  *da `avvio.csv`, `attivita_pianificate.csv`*

| Voce         | Tipo           | Stato              | Note         |
| ------------ | -------------- | ------------------ | ------------ |
| `__________` | `Avvio / Task` | `Attivo/Disattivo` | `__________` |

---

## 8. 🔄 Rete -  *da `rete_ipconfig.txt`, `rete_dns.csv`, `unita_di_rete.csv`, `condivisioni.csv`, `firewall_profili.csv`*

| Campo                                 | Valore            |
| ------------------------------------- | ----------------- |
| IP / DHCP / DNS                       | `__________`      |
| VPN aziendale                         | `__________`      |
| NAS (percorso backup)                 | `\\______\______` |
| Unità di rete mappate                 | `__________`      |
| Condivisioni / regole firewall custom | `__________`      |

---

## 9. 🔄✍️ Sicurezza -  *da `SUMMARY.txt`, `sicurezza_postura.txt`, `hotfix.csv`*

| Campo                                      | Valore                                                 |
| ------------------------------------------ | ------------------------------------------------------ |
| Microsoft Defender                         | `Attivo / ___`                                         |
| Firewall                                   | `__________`                                           |
| BitLocker (per volume)                     | `Attivo/Disattivo` + % cifratura + tipo protezione (da `sicurezza_bitlocker.csv`) |
| **Chiave di ripristino BitLocker -  dove** | `__________` ✍️ (NON la chiave; su macchina solo *workplace join*, non Entra ID joined, la chiave NON è in Entra ID di default - verificare escrow reale: console MDM/RMM, USB offline, cartaceo) |
| BitLocker - rilevamento rigenerazione chiave | Il Compare segnala da solo se il `KeyProtectorId` (un GUID, mai la password) cambia tra due snapshot: succede quando si disattiva/riattiva BitLocker, cambia il TPM, o un aggiornamento Windows rompe la protezione. Ogni alert `[BITLOCKER]` di rigenerazione è il segnale per aggiornare l'escrow con la chiave nuova. |
| Secure Boot / TPM                          | `__________` (serve snapshot da admin)                 |
| VBS / Credential Guard / HVCI              | `__________`                                           |
| LSA RunAsPPL / UAC                         | `__________`                                           |
| SMBv1 / firma SMB richiesta                | `__________`                                           |
| RDP (+NLA) / WinRM                         | `__________`                                           |
| RDP cache bitmap persistente (client)      | `Attiva / Disattivata` (sicuro se disattivata; da `sicurezza_postura.txt`) |
| Build completa / ultimo hotfix             | `__________`                                           |
| Readiness (riavvio in sospeso / uptime)    | `__________` (da `readiness.txt`)                      |
| Ultimo update / ultima scansione AV        | `__________` (da `readiness.txt`)                      |
| Esclusioni AV / regole ASR                 | `__________` (da `defender_esclusioni.csv` / `defender_asr.csv`) |
| Logging PowerShell / audit policy          | `__________` (ScriptBlock logging consigliato ON; da `powershell_logging.txt` / `auditpol.txt`) |
| Regole firewall inbound consentite         | `___` regole (da `firewall_regole_inbound_allow.csv`)  |
| ACL cartelle sensibili / PATH              | `___ voci, ___ gravi` (da `acl_cartelle_sensibili.csv`; gravi = privilege escalation) |
| Root CA macchina / Trusted Publishers      | `___ / ___` (da `cert_root_ca.csv`, `cert_trusted_publishers.csv`) |
| File hosts / proxy / DoH                   | `__________` (da `hosts.txt`, `proxy_doh.txt`)         |

---

## 10. 🔄 Superficie d'attacco e persistenza -  *da `porte_in_ascolto.csv`, `autoruns_registro.csv`, `wmi_sottoscrizioni.txt`, `attivita_pianificate_azioni.csv`, `driver_non_firmati.csv`, `servizi_percorsi_non_quotati.csv`*

| Controllo                                | Stato all'ultimo snapshot | Note (legittimo? perché)     |
| ---------------------------------------- | ------------------------- | ---------------------------- |
| Porte in ascolto (TCP/UDP)               | `___ TCP / ___ UDP`       | `__________`                 |
| Autoruns registro (Run/Winlogon/IFEO)    | `___ voci -  IFEO: ___`   | `__________`                 |
| Sottoscrizioni WMI                       | `___ binding`             | `SCM Event Log = di serie`   |
| Task non Microsoft (con azioni complete) | `___ task`                | `__________`                 |
| Driver non firmati                       | `___`                     | `__________`                 |
| Servizi con percorso non quotato         | `___`                     | `__________`                 |

> ✍️ Ogni voce che `Compare-Snapshot.ps1` segnala nella sezione **ALERT DI SICUREZZA** (nuovi admin, account, autorun, task, porte, cambi StartMode, driver non firmati) va spiegata qui o indagata.

---

## 11. ✍️ Veeam -  riepilogo (dettaglio in `02_VEEAM_BACKUP_PORTABILITA.md`)

| Campo                                  | Valore                                                   |
| -------------------------------------- | -------------------------------------------------------- |
| Prodotto / versione                    | `Veeam Agent for Microsoft Windows ___`                  |
| Tipo di backup                         | `Intero computer` (richiesto per ripristino su altro PC) |
| Destinazione                           | `NAS: \\______\______`                                   |
| Pianificazione / Retention             | `__________`                                             |
| Cifratura                              | `Sì/No` -  password in: `__________` (password manager)  |
| Credenziali NAS -  dove                | `__________` (non le credenziali)                        |
| **Supporto di ripristino creato il**   | `____-__-__` -  conservato in: `__________`              |
| **Ultimo test di ripristino riuscito** | `____-__-__`                                             |
| Monitoraggio della freschezza          | vedi `08_MONITORAGGIO_BACKUP_VEEAM.md`                   |
| **Ultimo restore point visto**         | `____-__-__ __:__` -  verificato con `scripts\rmm\Veeam-BackupFreshness.ps1` |

> ⚠️ Il modo tipico in cui questo job muore è **silenzioso**: nessun errore visibile, il job semplicemente non produce più restore point. Un caso reale è rimasto invisibile 15 giorni. La causa accertata è la rigenerazione della partizione di ripristino durante un ciclo di servicing, che cambia il GUID di volume memorizzato nel job a **numero di partizioni invariato**. Dettaglio, script di rilevamento e procedura di riallineamento in `08_MONITORAGGIO_BACKUP_VEEAM.md`.

---

## 12. ✍️ Registro modifiche (changelog)

> Ogni intervento qui. È ciò che rende tutto reversibile e auditabile.

| Data         | Area        | Cosa ho cambiato             | Strumento | Perché          | Come si annulla          |
| ------------ | ----------- | ---------------------------- | --------- | --------------- | ------------------------ |
| `____-__-__` | Esempio: AI | Disattivati Recall e Copilot | Winslop   | privacy/risorse | toggle inverso / restore |
| `2026-07-06` | Claude Code (config account, non Windows) | Aggiunto un terzo percorso (`E:\spanish-learning\vault-spagnolo`, nuovo vault Obsidian personale) all'array `args` del server MCP `obsidian-vaults` in `mcp.json` di tutti e tre i profili account (`.claude-account1`, `.claude-account2`, `.claude-account3`) | Modifica manuale file JSON | Attivare il pacchetto learning-agent nel progetto `spanish-learning`: serve un vault dedicato raggiungibile dagli MCP tool in ogni sessione | Rimuovere la terza riga dell'array `args` in ciascuno dei tre `mcp.json` |
| `2026-07-30` | Claude Code (config account, non Windows) | Wipe di fine sessione esteso in tutti i profili: aggiunti agli store effimeri `cache/`, `jobs/`, `ide/`, `todos/`, `statsig/`, `telemetry/` e `mcp-needs-auth-cache.json`, aggiunta la pulizia degli scratchpad in `%LOCALAPPDATA%\Temp\claude\<slug>` e la rimozione delle voci `projects` non preservate da `.claude.json` (e dal suo `.backup`) tramite il nuovo companion `hooks\scrub-claude-json.js`. Installato in `.claude-account1/2/3` e, prima sprovvisto di qualunque wipe, anche nella home di default `C:\Users\Utente\.claude`, per la quale è stato creato un `settings.json` col solo hook `SessionEnd` e `autoMemoryEnabled: false` | Script PowerShell + companion Node, installati da `E:\template-claude-developing` | Il wipe automatico lasciava indietro cache di stato, scratchpad temporanei e l'elenco dei percorsi aperti in `.claude.json`; la home di default non era coperta affatto | Ripristinare i due file in `<home-account>\hooks\` dalla versione precedente in git del template, e rimuovere `C:\Users\Utente\.claude\settings.json`. Nota: al primo avvio su un percorso ripulito Claude Code richiede di fidarsi della cartella, perché sparisce `hasTrustDialogAccepted` |
| `2026-09-15` | Software (progetto `retrogame-mod-pok-dev`) | Installato FlashGBX 5.1 (setup ufficiale, componente driver escluso) in `C:\Users\Utente\AppData\Local\Programs\FlashGBX`; driver CH340/CH341 arrivato da sé via Windows Update al collegamento del GBxCart RW, senza intervento manuale | Setup ufficiale `github.com/Lesserkuma/FlashGBX`, digest SHA-256 verificato prima dell'esecuzione | Serve la catena hardware-driver-software del sottoprogetto `gba-save-extraction-smeraldo`, oggi in convalida su una cartuccia di prova prima della cartuccia bersaglio | Disinstallare FlashGBX da "App installate"; il driver CH340/CH341 si rimuove da Gestione Dispositivi, ma è inoffensivo lasciarlo |
| `2026-09-23` | Software (progetto `retrogame-mod-pok-dev`) | Installato il .NET SDK 10.0.401 in `C:\Program Files\dotnet\sdk`; i runtime già presenti non cambiano | WinGet, `winget install Microsoft.DotNet.SDK.10`, lanciato dall'utente | compilare dal sorgente la libreria del verificatore di salvataggi Pokémon, che richiede `net10.0` | `winget uninstall Microsoft.DotNet.SDK.10` |
| `2026-10-12` | Claude Code (config account, non Windows) | Attivato l'instradamento dei modelli in tutti e tre i profili: `instradamento-modelli.json` portato da modo `osserva` a `instrada` e tabella estesa, con `Explore`, `statusline-setup` e `lettore-documentazione` su Haiku a ragionamento basso, `claude-code-guide` su Sonnet basso e `general-purpose` su Sonnet medio; `code-reviewer` e `security-auditor` lasciati fuori perché richiedono giudizio. Aggiunta ai tre `CLAUDE.md` di profilo la sezione «Delega del lavoro meccanico ai subagent», che autorizza l'agente ad aprire subagent da sé sul lavoro meccanico e glielo vieta su quello che decide. La mod resta caricata da `E:\template-claude-developing`, non copiata nei profili. Dettaglio in `docs\03_HANDOFF_CLAUDE_CODE.md` sezione H | Modifica manuale dei file JSON e Markdown nelle tre radici di account | L'instradamento tocca solo i subagent e l'agente non ne apre di propria iniziativa senza un permesso scritto: con il solo modo `instrada` la tabella non instradava niente. Il lavoro meccanico (ricerca in un repository, mappatura di documenti) costa fino a cinquanta volte meno su Haiku a parità di token | Rimettere `"modo": "osserva"` nei tre `instradamento-modelli.json` (misura senza instradare) oppure `"spento"`; togliere dai tre `CLAUDE.md` la sezione «Delega del lavoro meccanico ai subagent» |
| `2026-10-12` | Claude Code e app desktop (config account, non Windows) | Server MCP `obsidian-vaults` portato da `cmd /c npx -y @modelcontextprotocol/server-filesystem` a `node.exe` sul file d'ingresso di un'installazione globale fissata alla 1.0.0, nei `mcp.json` dei tre profili e in `claude_desktop_config.json` (voce `obsidian-vault`). Cartelle servite invariate. Dettaglio in `docs\03_HANDOFF_CLAUDE_CODE.md` sezione G | `npm install -g @modelcontextprotocol/server-filesystem@1.0.0`, poi modifica manuale dei file JSON | All'uscita della 1.0.0, tre npx partiti insieme hanno reinstallato in parallelo nella stessa cache `_npx` condivisa da app e profili: EBUSY/ENOTEMPTY/EPERM/ENOENT, e il server non è ripartito né per l'app né per Claude Code | Rimettere in ciascun file `"command": "cmd"` e `"args": ["/c", "npx", "-y", "@modelcontextprotocol/server-filesystem", <cartelle>]` (copie `mcp.json.bak-2026-10-12` per account2 e account3); `npm uninstall -g @modelcontextprotocol/server-filesystem` |
| `2026-11-16` | Claude Code e Codex (config account, non Windows) | Attivata la riserva dei subagent all'80% del limite settimanale nelle sei radici di account e installato il plugin `superpowers` in tutte; valori in `scripts/agenti-macchina.json`, riapplicabili con `Agenti.ps1 installa`. Sanato il catalogo dei plugin di `claude-account3`, che puntava alla cartella del profilo 2. Dettaglio in `docs/03_HANDOFF_CLAUDE_CODE.md`, sezione I | | | |
| `2026-11-24` | Interfaccia (scorciatoie) | Collegamento «Terminale (Admin)» nel menu Start dell'utente, verso Windows Terminal, con tasto Ctrl+Alt+Q ed esecuzione come amministratore: la voce Terminale (Admin) del menu Win+X a un tasto. Ctrl+Q da solo avrebbe richiesto PowerToys o AutoHotkey e lo avrebbe tolto a tutte le applicazioni | `scripts/Scorciatoia-TerminaleAdmin.ps1 -Applica` | richiesta del proprietario | `scripts/Scorciatoia-TerminaleAdmin.ps1 -Rimuovi` |
| `2026-11-24` | Interfaccia (scorciatoie), Controllo dell'account utente | Ctrl+Alt+Q apre PowerShell da amministratore in Windows Terminal senza conferma, per ogni utente amministratore del PC: un'attività pianificata con i privilegi più alti per ciascuno (`\windows-status\TerminaleAdmin-<utente>`, lanciabile solo da quell'utente) e un collegamento nel menu Start comune che lancia quella dell'utente collegato in una console invisibile. Un'attività unica intestata al gruppo Amministratori non funziona: il tasto parte dal token non elevato, che riceve «Accesso negato». Prezzo accettato dal proprietario: qualunque programma di un utente amministratore può aprire un terminale elevato senza conferma, ma non scriverci dentro | `scripts/Scorciatoia-TerminaleAdmin.ps1 -Applica`, da terminale amministratore | richiesta del proprietario: un tasto, niente conferma | `scripts/Scorciatoia-TerminaleAdmin.ps1 -Rimuovi` da terminale amministratore |
| `2026-11-30` | Claude Code e claude.ai (config account, non Windows) | Server MCP di account allineati alla separazione del 2026-11-10 in tutti e tre i profili: `mcp.json` di `claude-account3` svuotato come gli altri due (copia in `mcp.json.prima-della-separazione`), perché il server `obsidian-vaults` vive nel `.mcp.json` dei progetti privati; sezione MCP dei tre `CLAUDE.md` di account riscritta uguale, con i connettori di claude.ai e, in account1, le condizioni del plugin Telegram. Connettore Asana di claude.ai scollegato dal proprietario: il suo indirizzo SSE rispondeva 410 e compariva come fallito in `/mcp` in ogni progetto | Modifica dei file JSON e Markdown dei profili, con copia di riserva; connettore scollegato da claude.ai, Impostazioni, Connettori | un server di account parte in ogni sessione, anche nei progetti aziendali; Asana era ritirato | ripristinare `mcp.json.prima-della-separazione` di account3; ricollegare il connettore da claude.ai |
| `2026-11-30` | Claude Code (plugin, account1) | Nessun cambiamento: diagnosi del plugin `telegram`, che si chiude all'avvio perché `C:\Users\Utente\.claude-account1\channels\telegram\.env` non esiste e nessuna cartella di stato della macchina ha il token; lo stato del plugin segue `CLAUDE_CONFIG_DIR`, quindi un token scritto nella cartella predefinita `.claude` o in un altro profilo non vale per account1 | avvio a mano del server del plugin con `bun run`, che stampa la richiesta del token | il proprietario lo vuole usare da chat | si configura con `/telegram:configure` e `/telegram:access` |
| `2026-11-30` | Claude Code (plugin, account1) | Plugin `telegram` disinstallato da account1 (`claude plugin uninstall telegram@claude-plugins-official` con `CLAUDE_CONFIG_DIR` di account1), cartella di stato `C:\Users\Utente\.claude-account1\channels\telegram` cancellata con il suo `.env`; paragrafo Telegram del `CLAUDE.md` di account1 riscritto | disinstallazione dalla riga di comando di Claude Code, cancellazione dei file | il canale non si collegava nemmeno dopo `/telegram:configure` e l'avvio con `--channels`; il proprietario ha deciso di lasciarlo | reinstallare il plugin e rifare `/telegram:configure` con un token nuovo da BotFather; copia di `settings.json` e `installed_plugins.json` di prima nello scratchpad della sessione |
| `2026-12-14` | Energia | Piano energetico da «Prestazioni elevate» (stato minimo del processore 100%) a «Bilanciato» (minimo 5%). Misura su 15 s prima e dopo: prestazioni medie dal 219% al 133% della frequenza base a parità di lavoro | `powercfg /setactive SCHEME_BALANCED` | rumore del PC: la CPU assorbiva 62 W di media al 20% di utilizzo, docs/21 | `powercfg /setactive 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c` |
|              |             |                              |           |                 |                          |
