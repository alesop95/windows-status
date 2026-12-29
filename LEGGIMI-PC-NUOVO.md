# Leggimi - Windows da zero

> Dalla macchina appena accesa a una macchina pulita, con il software che serve, monitorata e fotografata. Questo file sta in radice perché è il primo che deve vedere chi apre la cartella su un PC nuovo. Il perché di ogni scelta sta in `docs/16` (prima installazione) e `docs/17` (monitoraggio).

Per usare questa postazione come host di test, vedi [Laboratorio Hyper-V su Windows](docs/20_LABORATORIO_HYPERV.md).

## In due righe

Si fa l'immagine della macchina vergine, si lancia `Avvia.ps1`, si segue la voce `P`. La catena fotografa, installa il software, toglie AI e bloatware, accende gli agenti di monitoraggio e rifotografa, chiedendo conferma a ogni passo. I riavvii li decidi tu.

Tempo realistico: **un'ora e mezza**, di cui la metà è attesa.

---

## Passo 0 - Cosa ti serve prima di cominciare

Tre cose, e due non possono stare nel repository.

1. **Il progetto.** Una copia su chiavetta, oppure il clone qui sotto. Su un Windows appena acceso git non c'è: si installa, si apre un terminale nuovo e si clona. Lo ZIP scaricato dal sito non basta, perché non è un repository.
2. **Gli strumenti di terze parti**, circa 160 MB. Si scaricano al volo (serve rete) oppure si portano già verificati.
3. **`software_winget.json`**, solo se vuoi reinstallare i programmi di una macchina vecchia. Nasce da uno snapshot di *quella* macchina e `snapshots/` è ignorata da git: va copiato a mano. Mettilo accanto alla cartella `windows-status`, non dentro: dentro `snapshots/` verrebbe scelto l'elenco del PC nuovo, che è più recente. In alternativa si indica con `.\scripts\Reinstall-Software.ps1 -Json <percorso>`.

```powershell
winget install --id Git.Git --exact --source winget
```

```powershell
git clone https://github.com/alesop95/windows-status.git
```

Dalla macchina vecchia, un comando prepara tutto:

```powershell
.\scripts\Prepara-Chiavetta.ps1 -Destinazione E:\
```

Sul PC nuovo quella cartella basta per la catena, cioè fino al passo 12: gli strumenti e il `software_winget.json` che le stanno dentro si trovano da soli, e la rete serve solo a winget per scaricare i programmi. La copia però non è un repository: prima del passo 13 il progetto si clona con git, altrimenti `Kv` lascia vuota la riga `windows-status`.

**Se vuoi anche il monitoraggio**, serve una macchina che faccia da hub: un fisso dell'ufficio, una macchina virtuale o il server Linux. Si prepara una volta sola per tutto il parco (vedi il passo 9) e poi non si tocca più.

---

## La sequenza

```powershell
# PowerShell COME AMMINISTRATORE, nella cartella del progetto
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\Avvia.ps1
```

| # | Passo | Voce | Dura | Automatico? |
|---|---|---|---|---|
| 1 | Copiare il progetto sul PC | - | 2 min | no |
| 2 | **Immagine di sistema della macchina vergine** | - | 20 min | no, e non si salta |
| 3 | Preparare il profilo delle scelte | - | 5 min, una volta sola | no |
| 4 | Piano e prerequisiti | `9` | 10 sec | si, sola lettura |
| 5 | Finire Windows Update e riavviare se lo chiede: con aggiornamenti in sospeso il passo AI si ferma. Poi scaricare e verificare gli strumenti | `9s` | 3 min | si, sola lettura |
| 6 | Catena: fotografia, paracadute, software, AI | `9a` | 20 min | guidato, conferma per passo |
| 7 | **Riavvio** | - | 2 min | no, mai automatico |
| 8 | Catena, seconda metà: debloat, snellimento, metriche, log, dischi | `9b` | 10 min | guidato, conferma per passo |
| 9 | **Riavvio** | - | 2 min | no |
| 10 | Controllo residui e confronto delle due fotografie | `9c` | 5 min | si, sola lettura |
| 11 | Reinstallare i programmi della macchina vecchia | `5` | variabile | serve `software_winget.json` |
| 12 | Baseline di sicurezza: prima il report, poi applicarlo | `3` poi `4` | 15 min | guidato |
| 13 | Programmi per gli agenti (`Kp`), caratteri e suite ArtCraft per i documenti (`Kd`, circa 2,2 GB), poi identità git, chiavi SSH, accesso di `gh`, Claude e Codex, dotfiles | `Kp`, `Kd` | 20 min, più lo scaricamento | solo `Kp` e `Kd`, il resto no per scelta |
| 14 | Ripristinare gli strumenti dei progetti clonati, per ora `retrogame-mod-pok-dev` con `tools\ripristina-ambiente.ps1` | - | 10 min | si, per progetto, vedi `docs/09` sezione 8 |
| 15 | **Verifica finale**: programmi, controllo dei segreti, account, GitHub, percorsi dei progetti | `Kv`; `Kg` per il controllo dei commit | 2 min | sì; il PC non è pronto finché una riga resta `[ ]`, salvo il caso qui sotto |

La voce `P` stampa questa sequenza con lo stato di ogni passo, così non si perde il conto fra i due riavvii. Distingue tre cose: `[x]` fatto, `[ ]` da fare, `[?]` **non verificabile da qui** - l'immagine Veeam resta sempre `[?]`, perché nessuno script può sapere se l'hai fatta.

Il passo 13 non è automatizzabile **per costruzione**: il paletto 5 vieta i segreti nel repository, quindi non c'è niente da ripristinare da solo. `docs/03`, `04` e `10` dicono dove sono custoditi e in che ordine rimetterli.

**Se hai soltanto il clone da GitHub**, mancano pezzi che nel repository pubblico non ci sono, e `Kv` li segnala. Il template degli agenti va clonato accanto a `windows-status`, nella cartella `template-claude-developing`, dopo aver messo la chiave SSH, che servirà per il push; il repository è pubblico. Prima si installa Claude Code con `irm https://claude.ai/install.ps1 | iex` e in un terminale nuovo si prova `claude --version`; poi, dalla cartella `windows-status`, si lancia `.\scripts\Agenti.ps1 installa`, che installa anche Codex. Le note private e i due elenchi delle identità arrivano solo dal kit di `docs/22` (voce `K` sul PC di partenza) o copiandoli a mano. Senza template ed elenchi restano `[ ]` le righe del template, del programma `codex`, degli account, dei comandi brevi, del controllo dei commit e della risposta di GitHub: chi usa solo la catena di pulizia può ignorarle. La strada più breve per una postazione completa è il kit.

---

## Passo 3 - Il profilo, cioè le scelte prese una volta sola

Senza profilo, ogni strumento apre la propria interfaccia e su ogni PC si rifanno le stesse scelte a mano, col rischio che la decima macchina non sia come la prima.

```powershell
copy .\scripts\prima-installazione\profilo.esempio.json .\scripts\prima-installazione\profilo.json
notepad .\scripts\prima-installazione\profilo.json
```

Quattro blocchi da compilare:

```
applicativi   quali programmi installare, con winget (consigliato) o Ninite
ai            quali rimozioni AI fare
debloat       cosa togliere e cosa sistemare dell'interfaccia
monitoraggio  windows_exporter: acceso o no, e quale macchina e' l'hub
log           Grafana Alloy: acceso o no, e dove sta Loki
```

Il profilo toglie le interfacce di terze parti. **Non toglie le conferme**: ogni passo che modifica chiede `SI`, perché quello è il paletto 1. `profilo.json` è ignorato da git.

---

## Cosa fa davvero la catena (passi 6 e 8)

| Fase | Strumento | Licenza | Reversibile? |
|---|---|---|---|
| `SNAPSHOT` | `Snapshot-Stato.ps1` del progetto | - | sola lettura |
| `PARACADUTE` | punto di ripristino + conferma sull'immagine | - | - |
| `APPLICATIVI` | winget, oppure Ninite | winget: MIT | si |
| `AI` | RemoveWindowsAI | MIT | **solo in parte** |
| `DEBLOAT` | Win11Debloat | MIT | si |
| `SNELLIMENTO` | avvii, attività e servizi scritti nel profilo | - | si, con lo stato salvato |
| `MONITORAGGIO` | windows_exporter | MIT | si |
| `LOG` | Grafana Alloy | Apache-2.0 | si |
| `SUPPORTI` | lettera fissa ai dischi esterni | - | si |
| `CONTROLLO` | seconda fotografia + `Compare-Snapshot.ps1` | - | sola lettura |

Ogni strumento è appuntato a una versione precisa e **verificato per digest** prima di essere eseguito. Se un digest non corrisponde la catena si ferma, e va bene così: vuol dire che il progetto a monte è cambiato o che il file è stato alterato. La risposta non è aggiornare il manifesto, è guardare perché.

---

## Passo 9bis - L'hub del monitoraggio, una volta per tutto il parco

Sui PC stanno solo i due agenti: `windows_exporter` (11 MB) per le metriche e Alloy (107 MB) per i log. Archivio e cruscotti stanno su **una** macchina:

```powershell
# sulla macchina hub
.\scripts\Monitoraggio-Centrale.ps1                                  # piano
.\scripts\Monitoraggio-Centrale.ps1 -Scarica                         # ~630 MB
.\scripts\Monitoraggio-Centrale.ps1 -Installa -Macchine pc01,pc02
```

Monta Prometheus (metriche), Loki (log) e Grafana OSS (la console), genera le configurazioni dall'elenco delle macchine e lascia quattro cose da fare a mano in Grafana, che elenca a fine corsa. Tutto aperto, tutto locale: **nessun account, nessun token, nessun limite di nodi, niente che esca dalla rete.**

Se l'hub è un Linux, lì Prometheus, Loki e Grafana sono pacchetti con il loro servizio e si usa quella via: le configurazioni generate qui si copiano tali e quali.

---

## Le cinque cose da sapere prima di premere invio

**1. RemoveWindowsAI è reversibile solo in parte.** La catena gli passa sempre `-backupMode`, che esporta le chiavi dei servizi cancellati e crea un punto di ripristino, e il suo `-revertMode` le rimette. Ma i pacchetti rimossi - appx, CBS, file - non li salva nessuno. Per quelli il ritorno indietro è l'immagine del passo 2. **Per questo il passo 2 non si salta.**

**2. Ninite è comodo ma non è appuntabile, e non è open source.** Due download della stessa selezione hanno digest diversi (misurato), e installa sempre le ultime versioni: la stessa riga oggi e fra un mese non produce lo stesso PC. Nel profilo il predefinito è winget. Se usi Ninite lo stesso, la catena verifica la firma Authenticode e stampa il digest della copia eseguita, da annotare nel changelog.

**3. Su macchina aziendale la catena si ferma.** Dominio, tenant o MDM: serve `-ForzaAziendale`, perché le opzioni degli strumenti toccano Windows Update, telemetria e cifratura automatica, cioè ciò che il paletto 4 vieta senza un ordine esplicito.

**4. Netdata non è nella catena Windows, ed è una scelta.** Il codice è GPL-3.0, ma la sua pagina di installazione Windows dichiara che nel piano gratuito il cruscotto locale è bloccato e i dati si guardano sul loro cloud. Su Linux invece è aperto davvero e resta la scelta migliore: vedi `docs/17`.

**5. Le porte nuove vanno strette.** `windows_exporter` ascolta sulla 9182 e la catena la apre **solo** verso l'hub, non verso la rete. Alloy non apre niente, perché spinge lui. Sull'hub: Grafana 3000 a chi deve guardare, Prometheus 9090 solo locale, Loki 3100 raggiungibile dai PC.

---

## Se qualcosa non torna

| Sintomo | Cosa vuol dire |
|---|---|
| un digest non corrisponde | il progetto a monte è cambiato, o il file è stato alterato. Si guarda perché, non si aggiorna il manifesto |
| la catena rifiuta di partire | macchina a dominio, tenant o MDM; oppure non sei amministratore |
| l'antivirus segnala RemoveWindowsAI | falso positivo noto e dichiarato dall'autore |
| `9c` trova residui AI | normale: una parte non si tocca da script, e un aggiornamento di Windows può rimettere qualcosa. Rifai `9c` dopo il primo Patch Tuesday |
| in Grafana non si vede la macchina | controlla `http://hub:9090/targets`; se è `DOWN`, la regola firewall della 9182 non lascia passare l'hub |
