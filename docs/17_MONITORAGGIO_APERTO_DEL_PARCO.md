# 17 - Monitoraggio aperto del parco

> Guardare le macchine nel tempo senza account, senza token, senza limiti di nodi e senza che un byte esca dalla rete. Tre pezzi che nascono per stare insieme: `windows_exporter` sui PC, Prometheus e Grafana OSS su una macchina sola.

## La forma, prima dei pezzi

La tentazione, installando il monitoraggio su un PC nuovo, è mettere tutto lì: l'agente, l'archivio, il cruscotto. Funziona, e si guarda da `localhost`. Ma sono seicento megabyte, due servizi e un database su una postazione di lavoro, per guardare **una** macchina; e quando le macchine diventano quindici, ci sono quindici cruscotti e nessuna vista d'insieme.

La forma giusta separa chi espone da chi guarda:

```
PC nuovo 1 ─ windows_exporter  (11 MB, un servizio, :9182)  ┐
PC nuovo 2 ─ windows_exporter                               ├─→  UNA macchina centrale
PC nuovo 3 ─ windows_exporter                               │    Prometheus + Grafana OSS
server Linux ─ node_exporter oppure Netdata                 ┘    (:9090 e :3000)
```

Sul PC resta pochissimo: un servizio che espone le metriche su `http://localhost:9182/metrics` e si ferma lì. Non ha interfaccia, non ha account, non parla con nessuno se non viene interrogato. A interrogarlo, archiviare e disegnare ci pensa la macchina centrale, che può essere un PC fisso dell'ufficio, una macchina virtuale o il server Linux che si sta già censendo.

È la stessa direzione del censimento: molte macchine, uno sguardo.

## I pezzi, e quanto costano

| Pezzo | Licenza | Versione appuntata | Peso | Dove sta |
|---|---|---|---|---|
| [windows_exporter](https://github.com/prometheus-community/windows_exporter) | MIT | v0.31.9 | MSI 11 MB | su ogni PC Windows |
| [Prometheus](https://github.com/prometheus/prometheus) | Apache-2.0 | v3.15.0 | zip 109 MB | macchina centrale |
| [Grafana OSS](https://github.com/grafana/grafana) | AGPL-3.0 | 13.2.4 | MSI 473 MB | macchina centrale |

**Costano zero, e non c'è un asterisco.** Nessun account da creare, nessun token da incollare, nessuna chiave che scade, nessun limite al numero di macchine, nessuna funzione che si sblocca pagando. Gli allarmi sono dentro Grafana OSS. Tutti e tre pubblicano il digest dei propri artefatti, quindi entrano nel manifesto di `scripts\prima-installazione\strumenti.json` come gli altri e vengono verificati prima di essere eseguiti.

Una precisazione che vale la pena fare, perché il nome confonde: **Grafana OSS non è Grafana Cloud**. Il primo è il programma che si installa e che qui si usa; il secondo è il servizio ospitato da Grafana Labs, con un piano gratuito limitato e piani a pagamento. Qui non serve e non si usa.

## Perché Netdata è uscito dalla catena Windows

Netdata era il candidato naturale: si installa in due minuti, vede tutto da solo, ha risoluzione al secondo e gli allarmi già scritti. Il suo codice è GPL-3.0.

Il problema non è la licenza, è la build per Windows. La pagina di installazione Windows di Netdata dichiara:

> *On the free Community tier, standalone Agents collect metrics but the local dashboard is locked - view your data in Netdata Cloud instead.*

Cioè: su Windows, con il piano gratuito, `http://localhost:19999` è **bloccato**. L'agente raccoglie e i dati si guardano sul loro cloud. Senza token di aggancio si installa un servizio che non mostra niente; con il token, le metriche della macchina escono verso un servizio di terzi. Licenza aperta, funzione chiusa nella build: una "versione locale e basta", su Windows, non esiste.

Siccome la regola di questo progetto è che il monitoraggio resti aperto e locale, su Windows Netdata non passa, ed è stato sostituito da `windows_exporter`, che fa meno cose ma le fa senza chiedere niente a nessuno.

**Su Linux il discorso è opposto.** Lì il cruscotto locale è aperto, la configurazione è zero e la risoluzione è al secondo: sulle macchine Linux del parco Netdata resta la scelta migliore, e può convivere con Prometheus, che sa interrogarlo nel proprio formato (`/api/v1/allmetrics?format=prometheus`). In alternativa, per restare omogenei, `node_exporter` sta a Linux come `windows_exporter` sta a Windows.

Il manifesto conserva quindi la voce Netdata, marcata `piattaforma: linux`, con il motivo scritto accanto: una decisione che non lascia traccia è una decisione che fra sei mesi qualcuno rifarà al contrario.

## Sul PC: l'agente

Fa parte della catena della prima installazione, passo `MONITORAGGIO` (vedi `docs/16`). Nel profilo:

```json
"monitoraggio": {
  "installa": true,
  "porta": 9182,
  "centrale": "192.0.2.10",
  "collettori": "cpu,cs,logical_disk,memory,net,os,service,system,process"
}
```

Il campo `centrale` è quello che conta per la sicurezza. L'MSI di `windows_exporter` offre `ADDLOCAL=FirewallException`, che apre la porta **a tutta la rete**: la catena non lo usa e crea invece una regola ristretta al solo indirizzo della macchina centrale. Lasciando `centrale` vuoto, la porta resta chiusa dall'esterno e l'agente serve solo a chi sta davanti alla macchina.

Dopo l'installazione la catena verifica da sé che l'agente risponda e conta le metriche esposte: se non risponde, lo dice subito invece di lasciarlo scoprire a Prometheus fra una settimana.

## Sulla macchina centrale

```powershell
.\scripts\Monitoraggio-Centrale.ps1                              # piano
.\scripts\Monitoraggio-Centrale.ps1 -Scarica                     # scarica e verifica
.\scripts\Monitoraggio-Centrale.ps1 -Config -Macchine pc01,pc02  # genera i file
.\scripts\Monitoraggio-Centrale.ps1 -Installa -Macchine pc01,pc02
```

`-Config` scrive due file: `prometheus.yml` con l'elenco delle macchine, l'intervallo (`-Intervallo`, 15 secondi per default) e la ritenzione (`-Ritenzione`, 90 giorni); e `regole.yml` con tre allarmi di partenza - macchina non raggiungibile, disco sotto il 10%, memoria sotto il 10% - scritti per essere ampliati.

**Una cosa onesta su Windows.** Grafana si installa come servizio dal suo MSI. Prometheus no: il suo binario non è un servizio di Windows, e per farlo partire da solo servono o un involucro di terze parti (NSSM, WinSW) o un'attività pianificata all'avvio. Lo script usa la seconda, perché non aggiunge dipendenze da verificare. Se la macchina centrale è un **Linux**, niente di tutto questo serve: lì Prometheus e Grafana sono pacchetti con il loro servizio, e la configurazione generata qui si copia tale e quale.

Finita l'installazione restano quattro cose da fare a mano, che lo script elenca invece di fingere di aver fatto: cambiare la password di Grafana al primo accesso su `http://localhost:3000`; aggiungere Prometheus come fonte dati (`http://localhost:9090`); importare il cruscotto della comunità per `windows_exporter`, che è l'ID **14694** su grafana.com; e controllare che su `http://localhost:9090/targets` le macchine risultino `UP`.

## I log: Alloy sui PC, Loki al centro

Le metriche dicono *quanto*; i log dicono *cosa è successo*. La seconda metà del monitoraggio ha la stessa forma della prima, con due pezzi in più e lo stesso principio: l'agente sta sulla macchina, l'archivio e la console stanno al centro.

| Pezzo | Licenza | Versione appuntata | Peso | Dove sta |
|---|---|---|---|---|
| [Grafana Alloy](https://github.com/grafana/alloy) | Apache-2.0 | v1.20.1 | installer 107 MB | su ogni PC Windows |
| [Loki](https://github.com/grafana/loki) | AGPL-3.0 | v3.7.8 | zip 45 MB | macchina centrale |

**Alloy** sta ad Alloy come `windows_exporter` sta alle metriche: legge il registro eventi di Windows con il componente `loki.source.windowsevent` e lo manda a Loki. La differenza che conta è la direzione: Alloy **spinge**, mentre Prometheus **interroga**. Quindi sul PC il passo `LOG` non apre nessuna porta in ingresso - è la macchina stessa a iniziare la conversazione.

Due cose che la catena fa senza chiederle, perché sono la regola di questo monitoraggio:

- installa **sempre** con `/DISABLEREPORTING=yes`. Per default Alloy invia dati d'uso anonimi a Grafana Labs, e qui non deve uscire niente dalla rete;
- scrive il file di configurazione da sé, in `C:\ProgramData\windows-status\config.alloy`, generandolo dal profilo. Rigenerarlo significa ripetere il passo.

Nel profilo:

```json
"log": {
  "installa": true,
  "loki": "192.0.2.10",
  "etichetta": "PDL-07",
  "registri": ["System", "Application"]
}
```

`System` e `Application` bastano quasi sempre. `Security` registra chi accede a cosa, è voluminoso, e la catena avvisa prima di includerlo: dev'essere una scelta, non una svista. L'etichetta è il nome con cui la macchina comparirà in Grafana, e conviene sia la stessa usata nel censimento, così che le due cose si parlino.

**Loki** sta sulla macchina centrale, accanto a Prometheus, e `Monitoraggio-Centrale.ps1` lo installa insieme a lui: scarica, verifica, genera `loki-config.yaml` a binario singolo con archivio su disco locale, e lo avvia con un'attività pianificata, esattamente come Prometheus e per lo stesso motivo. Non indicizza il contenuto dei messaggi ma solo le etichette, quindi costa poco in spazio e in memoria: è la ragione per cui sta bene sulla stessa macchina.

In Grafana diventa una **seconda fonte dati** (`http://localhost:3100`), e i log si leggono da Explore con una query come `{sistema="windows"}` oppure `{host="PDL-07", registro="System"}`.

Questa metà chiude un cerchio che il progetto aveva già aperto: `Controlla-Salute.ps1` legge il registro eventi **a campione**, quando lo si lancia, cercando OOM, crash, BSOD e WHEA. Con Alloy e Loki quello stesso registro è in continuo e ricercabile su tutte le macchine insieme, e la domanda "è successo solo a questo PC o a tutti e quattro quella notte" ha finalmente una risposta.

## Sicurezza delle porte

Tre porte nuove, e nessuna deve stare aperta più del necessario.

| Porta | Chi | Deve essere raggiungibile da |
|---|---|---|
| 9182 | `windows_exporter` sui PC | **solo** la macchina centrale |
| 9090 | Prometheus | solo la macchina centrale stessa |
| 3000 | Grafana | chi deve guardare i cruscotti, e nessun altro |

Le metriche non sono innocue: dicono quali processi girano, quando la macchina è accesa, quanto è pieno ogni disco. Compaiono nella sezione superficie d'attacco dello snapshot, ed è giusto che ci compaiano. Grafana ha utenti e password propri: la prima cosa da fare è cambiare `admin`.

## Rapporto con quello che il progetto già fa

`Controlla-Salute.ps1` e gli script di flotta sotto `scripts\rmm\` guardano **un istante**: il registro eventi fino a oggi, la freschezza dell'ultimo backup, il drift dei GUID di volume. Rispondono a "come sta adesso" e si lanciano quando serve.

Il monitoraggio risponde a un'altra domanda: "come stava martedì alle tre di notte, e da quando sta peggiorando". Serve una serie storica, e una serie storica va raccolta prima che la domanda si ponga. I due non si sostituiscono: la diagnosi della memoria vincolata di `docs/13` è nata proprio da campioni presi a mano per giorni, ed è esattamente il lavoro che un Prometheus acceso avrebbe già fatto da solo.

## Aggiornare le versioni appuntate

Come per gli altri strumenti (procedura in `docs/16`): si guarda cosa è cambiato a monte, si prende il digest **dal file che l'autore pubblica** - `sha256sums.txt` per windows_exporter e Prometheus, il file `.sha256` accanto al pacchetto per Grafana - si aggiornano versione e digest in `strumenti.json`, si prova, si annota nel changelog.

Il digest si copia da quel file e non si calcola sulla copia scaricata: un digest calcolato su ciò che si è scaricato certifica soltanto che il file non è cambiato *dopo*.
