# 09 - Toolchain aggiunta dagli altri progetti della macchina

> Questo censimento descrive la postazione principale, non ogni PC su cui il progetto viene copiato. Che cosa c'è sul PC in uso lo dice la verifica di `docs/22`, voce `Kv` del menu. Sul portatile personale gitleaks è stato installato il 25/12/2026.

## 29/12/2026 - Applicazioni Craft: tutte sul PC di partenza, nessuna su quello nuovo

La fotografia del 23/12 del PC di partenza elenca 21 applicazioni della suite ArtCraft, contro le tre registrate nella tabella della sezione 2, che è ferma a ottobre. Sul portatile personale il 29/12 erano zero, e nessun controllo lo diceva. Nella stessa condizione erano i caratteri nominati dal design system, che sul PC di partenza arrivano da TinyTeX, e il design predefinito dei documenti. Dal 29/12 le voci `Kv` e `Kd` li controllano e li installano su qualunque PC, e le applicazioni si prendono sempre all'ultimo rilascio: il numero di versione non si scrive in nessun elenco. Nella prima stesura erano copie portabili; dallo stesso giorno su Windows si installano launcher e MSI, come sul PC di partenza. Procedura in `docs/22`, sezione sui documenti. **Template:** L-040, L-043.

## 04/12/2026 - gitleaks: installato, una configurazione per progetto e nessuna globale

Un progetto della macchina ha chiesto uno scanner di segreti da eseguire prima di ogni commit e sull'intera storia dei repository, dopo che una credenziale era finita in un repository pubblico. gitleaks legge i file e la storia git in locale e scrive un rapporto: non ha account, non contatta servizi e non manda dati, e la CLI ha licenza MIT. La sola parte con un account è la GitHub Action ufficiale, che dalla versione 2 chiede una chiave di licenza per i repository di un'organizzazione e nessuna per quelli di un account personale; se un progetto di lavoro la adotta, la chiave sta come segreto di quell'organizzazione e mai su questa macchina né in un repository personale.

Il punto debole su una macchina con progetti di lavoro e personali non è una connessione da commutare ma la configurazione. gitleaks la cerca in quest'ordine: l'opzione `--config`, la variabile `GITLEAKS_CONFIG`, la variabile `GITLEAKS_CONFIG_TOML` con il contenuto del file, il file `.gitleaks.toml` nella cartella scansionata, e infine le regole predefinite. Una variabile impostata a livello di utente o di macchina, o un file nel profilo utente, farebbe leggere a ogni progetto le regole e le eccezioni di un altro, e le eccezioni di un progetto di lavoro contengono valori di lavoro. La ricetta è quindi un solo programma e nessuna configurazione globale: ogni progetto passa sempre `--config` con il proprio file e `--report-path` dentro il proprio livello privato, produce i rapporti con `--redact`, e tiene le eccezioni con valori fuori dai file tracciati. Lo strumento che lo esegue nei progetti arriva dal template.

Installazione per l'utente corrente, senza privilegi di amministratore: `winget install --id Gitleaks.Gitleaks -e`. Il pacchetto è di tipo portable, uno zip; il manifesto winget del 04/12 dà la versione 8.30.1, rilasciata il 21/03/2026, con SHA256 `d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e`. Il primo comando dopo l'installazione si dà in un terminale riaperto, oppure per percorso completo `%LOCALAPPDATA%\Microsoft\WinGet\Links\gitleaks.exe`. Aggiornamento: `winget upgrade --id Gitleaks.Gitleaks -e`, poi `gitleaks version`. Nel ripristino si reinstalla con la stessa riga; configurazioni, eccezioni e rapporti stanno nei progetti e non si copiano. Annullamento: `winget uninstall --id Gitleaks.Gitleaks`.

Il presidio è la sezione 8 di `scripts/Controlla-Salute.ps1`, in sola lettura: avvisa se gitleaks manca, e dà allarme se `GITLEAKS_CONFIG` o `GITLEAKS_CONFIG_TOML` sono impostate a livello di utente, macchina o processo, o se nel profilo utente esistono `.gitleaks.toml`, `.gitleaksignore` o `.config\gitleaks`. Provata il 04/12 in entrambi i versi: senza configurazione globale riporta la versione e nessun allarme, con `GITLEAKS_CONFIG` impostata per il solo processo dà l'allarme. Stato al 04/12: installato per l'utente corrente, gitleaks 8.30.1 letto con `gitleaks version` dal percorso dell'alias winget, senza richiesta di elevazione; nessuna variabile `GITLEAKS_*` a nessun livello e nessun file di configurazione nel profilo. **Template:** nessuna.

Fonti: `gitleaks help` della versione installata, per l'ordine di precedenza della configurazione; manifesto winget letto con `winget show --id Gitleaks.Gitleaks -e`; [licenza della CLI](https://github.com/gitleaks/gitleaks/blob/master/LICENSE); [README della GitHub Action v2.3.9](https://raw.githubusercontent.com/gitleaks/gitleaks-action/v2.3.9/README.md) per la chiave di licenza.

## 04/12/2026 - Terraform: installazione possibile, con le credenziali dell'account del progetto

Un progetto della macchina descrive in un file l'impostazione dei propri servizi Google (domini dell'hosting, domini autorizzati, chiavi, App Check, regole di scadenza e copie del database, budget), così che su un progetto nuovo la stessa impostazione si rifaccia cambiando i parametri invece di ripetere i clic in console. Terraform legge il file, confronta con lo stato reale, mostra il piano dei cambiamenti e li applica solo quando lo si lancia per applicare; nel progetto l'applicazione avviene dopo il sì del proprietario al piano. È gratuito: la CLI ha licenza BUSL-1.1, che vieta soltanto di offrirla come servizio concorrente, e il servizio a pagamento HCP Terraform non si usa. Lo stato che Terraform tiene dei servizi resta nel progetto, in una cartella esclusa dal repository, perché contiene valori sensibili; OpenTofu è l'alternativa con licenza aperta che legge gli stessi file.

Terraform non ha un login proprio e qui non deve averne uno. La ricetta prevista riusa la cartella `gcloud` del progetto descritta nella sezione del 03/12: lo strumento del progetto chiede a `gcloud`, con quella cartella, un token di accesso dell'account del progetto, quello personale su questa macchina, e lo passa a Terraform per la sola chiamata. Così non nascono credenziali `application-default` condivise da tutti i programmi, e un comando di un progetto non può girare con l'account dell'altro. Non verificato il 04/12, da confermare sulla documentazione del provider Google all'installazione: il nome della variabile che riceve il token (`GOOGLE_OAUTH_ACCESS_TOKEN`), la durata del token (attesa un'ora) e la precedenza rispetto alle altre credenziali.

Installazione per l'utente corrente, senza privilegi di amministratore: `winget install --id Hashicorp.Terraform -e`. Il pacchetto è di tipo portable, uno zip; il manifesto winget del 04/12 dà la versione 1.17.2, rilasciata l'11/11/2026, con SHA256 `2244b7a379ea8c4b224a2eab411b7288f41ef36316fca27ae4b51b1cf2a53024`. Il primo comando dopo l'installazione si dà in un terminale riaperto, perché il percorso nuovo non arriva a quelli già aperti; verifica con `terraform version`. Nel ripristino si reinstalla con la stessa riga; stato e credenziali non si copiano da una macchina all'altra. Annullamento: `winget uninstall --id Hashicorp.Terraform`. Stato al 04/12: installato per l'utente corrente, Terraform v1.17.2 su windows_amd64, letto con `terraform version` dal percorso `%LOCALAPPDATA%/Microsoft/WinGet/Links/terraform.exe`; winget ha verificato l'hash e aggiunto l'alias `terraform` senza chiedere l'elevazione. Credenziali non ancora provate. **Template:** nessuna.

Fonti, non rilette il 04/12: [installazione di Terraform](https://developer.hashicorp.com/terraform/install), [credenziali del provider Google](https://registry.terraform.io/providers/hashicorp/google/latest/docs/guides/provider_reference), [licenza](https://github.com/hashicorp/terraform/blob/main/LICENSE). Il manifesto winget è stato letto con `winget show --id Hashicorp.Terraform -e`.

## 03/12/2026 - Google Cloud CLI: installazione possibile, con un account per progetto

Un progetto della macchina chiede Google Cloud CLI per leggere da riga di comando ciò che altrimenti si guarda nella console web: attività pianificate, registri, database. La CLI tiene account, progetto attivo e credenziali in una sola cartella di configurazione, `%APPDATA%\gcloud`, e usa l'ultimo account con cui qualcuno ha fatto login. Su una macchina con un account di lavoro e uno personale è il punto debole: un comando di un progetto gira con l'account dell'altro e nessun errore lo dice.

La ricetta tiene vuota la cartella predefinita, di proposito, e dà a ogni progetto una cartella propria fuori dal suo repository, `%USERPROFILE%\.config\gcloud-progetti\<progetto>`, selezionata con la variabile `CLOUDSDK_CONFIG`. La variabile non si imposta a livello di utente: la imposta lo strumento del progetto per la sola chiamata, dopo aver tolto dall'ambiente le altre variabili `CLOUDSDK_*` e `GOOGLE_APPLICATION_CREDENTIALS`, e controlla che l'account attivo sia quello registrato nel profilo locale del progetto, che non è versionato. Il limite a progetti e verbi di lettura sta nello strumento, non in Google: il consenso dato al login vale per tutti i progetti cloud dell'account.

Installazione per l'utente corrente, senza privilegi di amministratore: `winget install --id Google.CloudSDK -e --interactive`, e nella finestra si sceglie l'installazione per il solo utente, che va in `%LOCALAPPDATA%\Google\Cloud SDK`. `--scope user` non funziona: il pacchetto è un installatore NSIS che non dichiara un ambito, e il 03/12 winget ha risposto «Nessun programma di installazione applicabile trovato». L'ultima pagina dell'installatore lancia `gcloud init` d'obbligo, con la spunta grigia: alla domanda di login si risponde no, poi si controlla che la configurazione predefinita sia vuota e senza file di credenziali. La scelta dell'account si conferma dopo il login e non si deduce: un browser già collegato all'account di lavoro lo propone per primo. Il login si fa senza l'interruttore `--update-adc`, così non nascono credenziali `application-default` condivise da tutti i programmi; l'interruttore non prende valori, e `--update-adc=false` fa fallire il login. Verifica: con la cartella del progetto, `gcloud auth list` mostra un solo account; senza, nessuno. Annullamento: revoca di «Google Cloud SDK» fra le app con accesso all'account Google, cancellazione della cartella del progetto, `winget uninstall --id Google.CloudSDK`.

Nel ripristino si reinstalla la CLI con la riga sopra e ogni progetto rifà il proprio login: le cartelle di configurazione contengono credenziali e non si copiano da una macchina all'altra, né entrano negli snapshot. Stato al 03/12: installata per l'utente corrente, Google Cloud SDK 594.0.1, core 2026.11.21, letta con `gcloud --version`; winget ha chiesto comunque l'elevazione. Configurazione predefinita creata da `gcloud init` e rimasta senza account. Il login per progetto si aggiorna qui quando è fatto, senza dire quale account. Nessun servizio, registro o profilo modificato da questo aggiornamento. **Template:** nessuna.

Fonti: [installazione di Google Cloud CLI](https://cloud.google.com/sdk/docs/install), [configurazioni e `CLOUDSDK_CONFIG`](https://cloud.google.com/sdk/docs/configurations).

## 19/11/2026 - Visualizzazione del promemoria locale confermata

L’attività singola con utente interattivo e privilegi limitati ha richiesto una notifica Windows all’ora prevista; l’utente conferma di averla vista. Il diario tecnico prova la richiesta, la risposta dell’utente ne conferma la visualizzazione: sono evidenze distinte. La scomparsa del pop-up non annulla il lavoro remoto e non richiede di ricreare l’attività. Il promemoria resta separato dall’esecuzione e dalle notifiche del servizio ricordato. Nessun dettaglio di progetto, account remoto o credenziale trasferito qui. **Template:** nessuna.

## 18/11/2026 - Promemoria temporanei legati all’utente Windows

Per un promemoria esplicitamente richiesto è stata usata un’attività Windows singola, Interactive e Limited, senza password, con StartWhenAvailable e senza WakeToRun. L’azione mostra una notifica locale; dipende dalla disponibilità del PC e della sessione dell’utente, distinta da un promemoria cloud. Non esegue connessioni o controlli sul servizio remoto.

Il codice e i dettagli della singola attività appartengono al progetto che la richiede; qui resta soltanto la ricetta. La creazione di un nuovo account Claude/Codex non duplica queste attività: le radici agente dello stesso utente Windows condividono la sessione, mentre un altro utente Windows richiede una propria configurazione autorizzata. Nel ripristino non ricreare scadenze già passate. Annullamento: eliminare soltanto l’attività nominata nel registro privato del progetto proprietario, mai usare cancellazioni per prefisso. Nessun pacchetto, credenziale cloud o profilo agente installati.

Riferimento: [impostazioni delle attività pianificate Microsoft](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/new-scheduledtasksettingsset?view=windowsserver2025-ps). La registrazione è stata riletta; l’avviso è futuro e la visualizzazione non è ancora confermata.

## 17/11/2026 - Microsoft 365 da PowerShell: amministrazione e identità di servizio

Un PC Windows può preparare un’applicazione Microsoft 365 per un servizio che gira anche su un altro sistema operativo. Sono identità distinte: utente Windows, radice di account dell’agente, client amministrativo Microsoft Graph PowerShell e app del servizio. Il login interattivo del client serve a configurare il tenant; il servizio si autentica con la propria chiave e il certificato. Il consenso concesso per conto dell’organizzazione resta in Entra dopo la chiusura della console; ContextScope Process limita la cache locale e Disconnect non revoca il consenso. I permessi del client non sono quelli dell’app creata.

Il 17/11 sono stati rilevati nel profilo corrente Microsoft.Graph.Authentication 2.39.0, Microsoft.Graph.Applications 2.39.0 ed ExchangeOnlineManagement 3.9.2; presenti anche versioni precedenti. È una lettura dei moduli già disponibili, non una nuova installazione né una verifica su tutti gli utenti Windows. Gli script di preparazione possono usare il solo modulo Authentication e richieste Graph esplicite; ExchangeOnlineManagement serve per l’autorizzazione della posta. Una nuova macchina o un altro utente Windows deve verificare i moduli nel proprio profilo e autenticarsi quando necessario.

Per una notifica automatica: app e certificato propri del servizio, permesso Exchange Application Mail.Send limitato alla casella prevista, prova su casella consentita e su una esclusa, quindi ricezione effettiva. Un grant Mail.Send non limitato in Entra si somma ai ruoli Exchange e può superarne il limite. App registrata, invio autorizzato e messaggio ricevuto sono tre stati da verificare separatamente. Il certificato pubblico può essere usato dalla postazione di amministrazione; la chiave privata resta sull’host del servizio. Registrare scadenza e rinnovo nel progetto proprietario.

Nel ripristino si recuperano toolchain e documentazione generiche; riferimenti del tenant, ID delle app, caselle, certificati operativi, report e autorizzazioni appartengono al progetto del servizio. Non distribuirli nelle radici di ogni agente né registrarli nel repository di macchina. La creazione di un nuovo account Claude o Codex non deve creare app cloud, copiare la chiave del servizio o ereditare automaticamente privilegi Microsoft 365. Una definizione MCP condivisa nel progetto non equivale a queste autorizzazioni. Questo aggiornamento aggiunge soltanto documentazione: nessun servizio, registro, pacchetto o profilo modificato.

Fonti: [autenticazione Graph PowerShell](https://learn.microsoft.com/en-us/powershell/microsoftgraph/authentication-commands?view=graph-powershell-1.0), [RBAC applicativo Exchange](https://learn.microsoft.com/en-us/exchange/permissions-exo/application-rbac), [consenso amministrativo](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/grant-admin-consent).

Questa macchina ospita molti progetti su `X:\` ed `E:\`, e ciascuno installa ciò che gli serve. Il rischio, per un progetto che esiste per **ristabilire la stessa configurazione altrove**, è che quelle aggiunte non siano registrate da nessuna parte: al momento del ripristino mancherebbero componenti che nessun manifesto di pacchetti conosce, e che si riscoprono rompendosi.

Questo documento è il censimento anonimo di quelle aggiunte, ricavato il **2026-08-26** dai progetti citati e **verificato sulla macchina**, non dedotto dalle loro schede. Le versioni della toolchain dell'account corrente sono state ricontrollate il **2026-10-05** con uno snapshot `-Scope User`; non rappresentano automaticamente gli altri account.

> Regola di perimetro rispettata: i progetti censiti **non sono stati modificati in alcun modo**, nemmeno nei file di memoria. Sono stati aperti in sola lettura. L'unico progetto aggiornato è questo.

---

## 1. Cosa è stato censito

Sono stati esaminati `X:\cartella-lavoro-1` in profondità, gli altri progetti di `X:\` con una passata mirata alle modifiche di sistema, e su `E:\` i tre progetti indicati: `retrogame-mod-pok-dev`, `home-lab-cybersec-networking`, `my-wedding-day`.

---

## 2. Componenti presenti sulla macchina (verificati)

Tutti i valori sotto sono stati letti dalla macchina il 2026-08-26, non dalle schede dei progetti.

| Componente | Versione | Canale / posizione | Progetto che lo richiede |
|---|---|---|---|
| Node.js | 22.23.3 (05/10) | installer, `Node.js` nel registro | `my-wedding-day` (vincolato da `.node-version`) |
| npm | 10.9.9 (05/10) | con Node | `my-wedding-day` |
| yarn | 1.22.22 | globale | `my-wedding-day` (script `prebuild`, `prestart`) |
| firebase-tools | 15.25.0 | npm globale, `%APPDATA%\npm` | `my-wedding-day` (emulatori, `test:rules`) |
| Codex CLI | 0.160.0 (05/10) | npm globale `@openai/codex`; tre radici `CODEX_HOME` e la radice predefinita si ricostruiscono dal pacchetto `agenti-terminale`, vedi `docs/10` | trasversale |
| pnpm | 9.12.3 (05/10) | npm globale, `%APPDATA%\npm` | trasversale |
| Eclipse Temurin **JRE** | 21.0.11+10 (x64) | `C:\Program Files\Eclipse Adoptium\jre-21.0.11.10-hotspot` | `my-wedding-day`: **gli emulatori Firebase non partono senza una JVM** |
| Browser Playwright | chromium 1223 e 1228, headless shell, ffmpeg, winldd | cache in `%LOCALAPPDATA%\ms-playwright` | `my-wedding-day` (suite `e2e`) |
| Python | 3.13.14 e 3.12.10 | installer, **due interpreti** | trasversale |
| Python (gestito da uv) | CPython 3.12.13 | `Astral/CPython3.12.13`, visibile solo con `py -0` | trasversale |
| `yt-dlp` | 2026.8.19 | `pip install --user`, `%APPDATA%\Python\Python313\Scripts` | `retrogame-mod-pok-dev` (sottotitoli come fonti citabili) |
| Deno | 2.9.5 | **WinGet**, shim in `%LOCALAPPDATA%\Microsoft\WinGet\Links` | `retrogame-mod-pok-dev` (runtime JS per yt-dlp) |
| ffmpeg | 9.0.1 full build (gyan.dev), compilato con `--enable-whisper` | **WinGet**, shim in `%LOCALAPPDATA%\Microsoft\WinGet\Links` | pipeline di trascrizione |
| .NET runtime | Desktop 8.0.31 e 10.0.12, NETCore 6.0.36 / 8.0.31 / 10.0.12, ASP.NET Core 8.0.29 / 8.0.31 / 10.0.12 (riletti il 2026-09-23 con `dotnet --list-runtimes`) | installer | `retrogame-mod-pok-dev` (applicazioni .NET Windows Forms) |
| .NET SDK | 10.0.401, confermato il 2026-10-05 | **WinGet**, pacchetto `Microsoft.DotNet.SDK.10`, in `C:\Program Files\dotnet\sdk` accanto ai runtime; verificato con `dotnet --list-sdks` | `retrogame-mod-pok-dev`: compila la libreria del verificatore di salvataggi dal clone del suo sorgente, che richiede `net10.0` e C# 14. Prima del 2026-09-23 la macchina non aveva SDK |
| git | 2.55.0.windows.3 | installer | trasversale |
| Veeam Agent for Microsoft Windows | 13.0.3.1220 | installer | vedi `08_MONITORAGGIO_BACKUP_VEEAM.md` |
| Driver CH340/CH341 (wch.cn - Ports) | 3.9.2024.9 | consegnato da Windows Update come driver di dispositivo, non da installer manuale; servizio kernel `CH341SER_A64` (`CH341S64.SYS`) | `retrogame-mod-pok-dev` (GBxCart RW v1.4 Pro, lettore di cartucce Game Boy/GBA) |
| FlashGBX | 5.1 | installer ufficiale (`FlashGBX-5.1_Windows-x64_Setup.exe`, da `github.com/Lesserkuma/FlashGBX`, digest SHA-256 verificato contro l'API di GitHub prima dell'esecuzione), in `C:\Users\Utente\AppData\Local\Programs\FlashGBX`; componente driver del setup deliberatamente escluso perché ridondante col driver già fornito da Windows Update | `retrogame-mod-pok-dev` (lettura/scrittura cartucce e salvataggi tramite il GBxCart RW) |
| PKHeX | 26.8.26.0 | eseguibile portable in `E:\tools\pkhex\PKHeX.exe` (56,5 MB), da `github.com/kwsch/PKHeX`; pubblicazione self-contained, nessun `PKHeX.exe.config` o `runtimeconfig.json` a fianco: porta il proprio runtime .NET incorporato nel file singolo e non dipende dalle versioni di `Microsoft.WindowsDesktop.App` installate sulla macchina | `retrogame-mod-pok-dev` (editing e verifica di legalità dei salvataggi Pokemon, in uso da circa un mese) |
| EffectCraft | 0.8.0 | MSI ufficiale da `github.com/storytold/effectcraft/releases`, in `C:\Program Files\EffectCraft`; accanto all'applicazione il binario `effectcraft-cli.exe`, che è il modo in cui l'agente la usa | `my-wedding-day` (animazione Lottie della lista nozze, vista fotogramma per fotogramma; collegata in `.mcp.json` con le radici di scrittura confinate a due cartelle del progetto) |
| PhotoCraft | 0.7.0 | MSI ufficiale da `github.com/storytold/photocraft/releases`, in `C:\Program Files\PhotoCraft`, con `photocraft-cli.exe` a fianco | trasversale, non ancora collegata a un progetto |
| PdfCraft | 0.6.0 | MSI ufficiale da `github.com/storytold/pdfcraft/releases`, in `C:\Program Files\PdfCraft`, con `pdfcraft-cli.exe` e una cartella `models` per il riconoscimento ottico | trasversale, non ancora collegata a un progetto |
| ArtCraft Launcher | 0.3.2 | MSI ufficiale, eseguibile per utente in `%LOCALAPPDATA%\Programs\ArtCraft Launcher`, dati in `%LOCALAPPDATA%\ArtCraft Launcher` | nessuno: installa e aggiorna le applicazioni Craft, ed è sostituibile dallo strumento del pacchetto `craft-apps` |

Una terza osservazione, aggiunta il 2026-10-12 con l'arrivo delle applicazioni Craft. Le quattro voci nuove sono installate da MSI e compaiono quindi nel registro di Windows, dove lo snapshot le legge, ma **non appartengono a WinGet**: `winget import` non le rimette, e il piano di reinstallazione deve passare dalla pagina dei rilasci di GitHub o dallo strumento `craft-apps.py` del template, che scarica dal rilascio e verifica l'impronta SHA-256 pubblicata. Vanno nello stesso cassetto di FlashGBX e PKHeX, cioè il software preso direttamente da GitHub. Due dettagli contano per chi confronta due fotografie: queste quattro non compaiono nello snapshot del 2026-10-11, perché sono state installate dopo, e il launcher si aggiorna da sé contattando `api.storyteller.ai`, quindi la sua versione può cambiare senza che nessuno abbia lanciato un installatore. Le applicazioni pubblicano un rilascio ogni uno o due giorni, e un diff fra due snapshot le mostrerà quasi sempre cambiate: è rumore atteso, non una modifica di sistema.

Due osservazioni che contano per il ripristino. La prima è che **WinGet è diventato un canale di installazione attivo** su questa macchina, con shim in `%LOCALAPPDATA%`: lo snapshot lo esportava già in `software_winget.json`, quindi Deno e ffmpeg sono riproducibili con `winget import`. La seconda è che i pacchetti installati con `pip install --user` e la cache dei browser di Playwright **non appartengono a nessun manifesto**: la prima non compare né nel registro di Windows né in WinGet, la seconda è pesante e va riscaricata a comando esplicito. Entrambe erano invisibili allo snapshot prima di questa tornata.

---

## 3. Divergenze fra le schede dei progetti e lo stato reale

Registrate qui perché sono verificate, e **non** propagate ai progetti di origine, che per vincolo non sono stati toccati. Chi lavora su quei progetti le può recepire quando vuole.

**Il runtime .NET è la versione 8, non la 9 - CHIUSA il 2026-09-15, non era un blocco.** La scheda di `retrogame-mod-pok-dev` dichiarava ".NET 9 Desktop" fra i componenti sul PC per l'editor di salvataggi, e questo censimento aveva segnalato il rischio che PKHeX non partisse senza quella versione esatta. Verificato ora che PKHeX è installato e in uso da circa un mese (versione 26.8.26.0): è una pubblicazione self-contained, che porta il proprio runtime .NET incorporato nell'eseguibile da 56,5 MB, quindi non dipende in alcun modo dalle versioni di `Microsoft.WindowsDesktop.App` presenti sulla macchina, oggi 8.0.31 e 10.0.12. Il presunto blocco non esisteva: la scheda del progetto dichiarava una dipendenza che l'eseguibile reale non ha.

**Deno è già installato.** La stessa scheda lo presenta come una decisione ancora da prendere, perché "aggiunge un componente alla macchina". Il componente c'è: Deno 2.9.5, installato via WinGet. La decisione risulta quindi già presa, o presa altrove senza aggiornare la scheda.

**La catena del lettore di cartucce non è sulla macchina - CHIUSA il 2026-09-15.** Al censimento del 2026-08-26 non risultavano installati i driver seriali CH340 e CH341, né gli eseguibili del software di lettura o dell'editor di salvataggi: coerente con lo stato del sottoprogetto, allora non ancora operativo. Il 2026-09-15 il lettore GBxCart RW è stato collegato: Windows Update ha fornito da sé il driver CH340/CH341 (pacchetto del produttore "wch.cn - Ports" 3.9.2024.9) senza alcun installer manuale, e FlashGBX 5.1 è stato installato con il suo setup ufficiale. La catena è ora sulla macchina per intero, con le versioni esatte in tabella nella sezione 2.

---

## 4. Dipendenze non locali, da non confondere con software installato

Due dipendenze dei progetti censiti **non sono componenti di questa macchina** e non vanno nel piano di reinstallazione, ma vanno sapute perché il progetto che le usa si rompe senza di esse.

La prima è un **secondo computer con GPU** raggiungibile in rete locale, che espone un servizio di inferenza su HTTP e serve a condensare fonti lunghe prima che entrino in conversazione. È una dipendenza di rete: sopravvive a una re-immagine di questa macchina, ma non a un cambio di rete o di indirizzo. Indirizzo reale in `CLAUDE.local.md`.

La seconda è la **gestione degli endpoint via RMM**, già nota a questo progetto. Da `X:\cartella-lavoro-1` arriva la conferma che l'RMM applica policy e automazioni e **ruota la password locale ogni trenta giorni**. La conseguenza rilevante qui è che qualunque credenziale di questa postazione memorizzata in un apparato di rete o in un job dura al massimo trenta giorni, il che è anche il motivo per cui gli script del documento 08 non si appoggiano a credenziali di rete.

---

## 5. Esito della passata su `X:\`

`X:\cartella-lavoro-1` è un progetto di documentazione e progettazione di rete: agisce su apparati, non sulla configurazione di Windows di questa macchina. Non introduce componenti locali oltre a Python, già presente. Ne emergono però tre fatti pertinenti a questo progetto, tutti già coerenti con quanto la mappa registra.

Il primo è la conferma della gestione via RMM con rotazione della password locale, trattata nella sezione 4. Il secondo è che la pratica aziendale consolidata prevede la **modifica del file `hosts` per endpoint**, che è una modifica di sistema locale e come tale merita di stare nella mappa: il file locale ha precedenza sul DNS, quindi una voce dimenticata sopravvive a qualunque correzione lato server ed è esattamente il tipo di residuo che uno snapshot deve fotografare. Il terzo riguarda l'identità di dispositivo: un intervento del 20/07/2026 su una postazione ha risolto un fallimento di autenticazione delle applicazioni Microsoft causato da una **registrazione workplace join orfana** con keyset software corrotto, rimossa e ricreata. Tocca direttamente il tema di `CLAUDE.md`, dove la registrazione al tenant in modalità workplace join è un fatto centrale, e conferma che quello stato va fotografato e non dato per stabile.

Gli altri progetti di `X:\` sono stati passati in cerca di modifiche al registro di sistema, alla configurazione di rete, al firewall, alle attività pianificate, alle funzionalità opzionali di Windows e alle variabili d'ambiente. **Nessuno ne introduce.** Sono progetti applicativi e di automazione che girano dentro il proprio perimetro.

---

## 6. Raccordo

Le voci di questo documento vanno riportate nella sezione software di `01_MAPPA_CONFIGURAZIONE.md` e considerate in `02_VEEAM_BACKUP_PORTABILITA.md` al momento di ricostruire la macchina, dove la sezione sul software per il nuovo hardware è il posto in cui la toolchain qui sopra diventa una lista di reinstallazione. La cattura automatica di queste informazioni è stata aggiunta alla sezione 13 di `scripts\Snapshot-Stato.ps1`, quindi da qui in avanti il censimento si aggiorna da sé a ogni snapshot.

La sezione 7, aggiunta il 2026-10-20, registra un componente che nessuna di queste vie vede, perché non vive in Windows ma dentro una distribuzione WSL: va letta insieme a questa, perché è la voce che il piano di reinstallazione rischia di più di dimenticare.

Il confronto degli snapshot macchina del 28/09 e del 04/10/2026 non trova nuovi programmi nel registro, ma trova il ritorno di Spotify fra le app Windows e nuove regole firewall inbound associate. Spotify era stato rimosso in una precedente pulizia: prima di includerlo in un nuovo setup va chiarito se il ritorno sia voluto. Il confronto contiene anche aggiornamenti di Edge, OneDrive e Teams; le rispettive variazioni di percorso e task vanno verificate nel loro contesto, senza copiarle come configurazione di base.

---

## 7. colibri dentro WSL: un motore di inferenza che nessun manifesto conosce

Verificato sulla macchina il 2026-10-20 leggendo la distribuzione WSL, non dedotto da una scheda di progetto. La macchina ospita due distribuzioni WSL2, `Ubuntu` e `docker-desktop`, e dentro `Ubuntu` vive un'installazione completa di colibri, il motore che serve su CPU i modelli linguistici a esperti: il clone del repository sta nella home della distribuzione, il lanciatore `coli` risponde `colibri 2.0.0`, e il file dei valori `llm-local.valori.sh` fissa la cartella del motore, il magazzino dei modelli e la porta 8000 del servizio. I modelli scaricati occupano 47 GB nel filesystem ext4 della distribuzione, ripartiti fra OLMoE (7,0 GB), Qwen3-Coder-30B-A3B (19 GB) e Qwen3.6-35B-A3B (22 GB); DeepSeek V4 Flash, previsto dal piano di misura, non è stato scaricato. La cartella `C:\colibri-models`, nata come magazzino stabile fuori da WSL, contiene oggi il solo `LEGGIMI.md`, quindi i modelli vivono soltanto dentro il disco virtuale della distribuzione. Le misure di velocità e di correttezza di quei modelli non sono state riprese qui: stanno nel pacchetto `llm-local` del template, che le ha registrate il 2026-10-19, e questa voce ne riporta soltanto l'esistenza e la collocazione.

Il motivo per cui la voce sta qui e non nella tabella della sezione 2 è che colibri non è un componente di Windows: non compare nel registro, non appartiene a WinGet, `winget import` non lo rimette, e lo snapshot della macchina non guarda dentro le distribuzioni WSL. È quindi la forma più pura del rischio che questo documento esiste per coprire, cioè una dipendenza reale e pesante che nessun manifesto conosce. Non entra nemmeno in `scripts\prima-installazione\strumenti.json`, che appunta gli strumenti di terze parti della catena di pulizia e di monitoraggio a una versione immutabile e al digest del file di ingresso: colibri non appartiene a quella catena e si compila dal sorgente, quindi un digest di ingresso non avrebbe nulla da certificare.

Ne discende la procedura di ripristino, che è manuale e lunga. Su una macchina nuova si installa WSL2 con una distribuzione Ubuntu, si clona il repository di colibri, lo si compila con `gcc`, `make`, OpenMP e `git`, si ricopia il file dei valori con i percorsi di quella macchina, e si riscaricano i modelli dalla loro fonte, che è l'unico passo che costa ore. I modelli non arrivano da nessun manifesto perché nessun manifesto li elenca, e la cartella `C:\colibri-models` svolge il ruolo di magazzino stabile soltanto quando vi si tiene davvero una copia, cosa che oggi non avviene.

Resta aperta una verifica che questa voce non chiude: se il backup Veeam in modalità "Intero computer" catturi davvero il disco virtuale della distribuzione, che è un file in uso dentro il profilo utente, e in quale stato lo restituisca. Finché non è misurata, il ripristino dei 47 GB di modelli si considera a carico del riscaricamento e non del backup, ed è così che va pianificato il tempo di una re-immagine.

Una conseguenza riguarda la regola enunciata in `docs/11`, secondo cui su questa macchina si adottano soltanto strumenti che girano nativi, senza WSL. La regola resta valida nel suo perimetro, che è l'orchestrazione di agenti sui progetti di `X:\` ed `E:\`, dove WSL trasformerebbe i percorsi reali in mount `/mnt/d` e `/mnt/e` e farebbe divergere sandbox e prefissi dai percorsi veri. colibri non vi ricade, perché non apre i progetti: riceve lotti di lavoro e risponde su HTTP, e i suoi modelli stanno apposta fuori da `/mnt/c` per non pagare il livello di traduzione del disco. La macchina ha quindi oggi un componente che vive in WSL, e il censimento deve dirlo invece di lasciarlo dedurre.

---

## 8. Il ripristino degli strumenti di un progetto, a partire da `retrogame-mod-pok-dev`

Aggiunta il 2026-11-03, su richiesta del proprietario, che vuole ogni strumento di quel progetto ripristinabile su questa macchina e su qualunque macchina Windows su cui il progetto si sposti. Fino a quel giorno non lo era. I venti strumenti `tools\pkhex-*` puntano a una libreria compilata dentro `_notes\` del progetto, che Git esclude. Le dipendenze Python non erano scritte da nessuna parte. E l'hook di apertura della sessione porta il percorso assoluto della radice.

Il progetto ha ora `tools\ripristina-ambiente.ps1`, con le versioni fissate in due file tracciati: `tools\requirements.txt` per Python e `tools\pkhex-versione.txt` per la libreria, oggi la release 26.10.18 al commit `bfe89c7`. Lo script controlla git, Python 3.11 o più, l'SDK .NET 10, e come facoltativi `gh` e `ffmpeg`. Installa le dipendenze Python, ricrea il clone della libreria alla versione fissata e la compila, poi compila gli strumenti. Riporta il percorso dell'hook alla radice corrente ed esegue le prove interne. Con `-SoloVerifica` controlla senza installare né compilare. Il 2026-11-03 è stato provato su una copia dei soli file tracciati, senza `_notes\`: ha clonato e compilato tutto, 11 passi su 11. Le dipendenze Python erano però già installate, quindi la loro installazione da zero resta da provare su una macchina che non le ha.

La copia di riferimento dello script resta nel progetto, e qui si registra soltanto come chiamarlo, perché due copie dello stesso script prima o poi divergono. Il passo si fa dopo il passo 13 di `LEGGIMI-PC-NUOVO.md`, cioè con l'identità git e le chiavi già al loro posto e il progetto clonato:

```powershell
cd "E:/retrogame-mod-pok-dev"
powershell -NoProfile -ExecutionPolicy Bypass -File tools/ripristina-ambiente.ps1
```

Lo script non ripristina i dati privati del progetto in `_notes\`, cioè salvataggi, lotti, copie per HOME e fonti scaricate, che per decisione non sono in Git e tornano dall'immagine Veeam o dal backup. I programmi di sistema che richiede sono quelli già censiti nella sezione 2 di questo documento.
