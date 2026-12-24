# 21 - Perché il PC fa rumore: registrazione, carico e sensori

Un PC fisso che «fa rumore» ha poche sorgenti possibili, e ognuna ha una firma che si riconosce senza aprire il case: le ventole producono toni netti fra 100 e 1000 Hz che salgono e scendono con il carico, i dischi a piatti producono fruscio e click legati agli accessi, le bobine degli alimentatori e dei regolatori fischiano sopra i 5 kHz, un lettore ottico fa rumore solo con un disco dentro. Questa scheda descrive come mettere insieme le quattro prove che bastano a distinguerle: le sorgenti meccaniche presenti, il carico reale della CPU, i sensori di ventole e temperature, e una registrazione fatta col telefono. Lo strumento è `scripts/Diagnostica-Rumore.ps1`, con l'analizzatore `scripts/rumore/rumore.py`.

> Stato al 2026-12-14: strumento scritto e provato sulla macchina di riferimento. Il caso del paragrafo 5 ha audio, carico e sensori; resta da localizzare fisicamente la ventola a velocità fissa con le registrazioni ravvicinate del punto 1.

---

## 1. Le quattro prove

| Prova | Che cosa esclude o conferma | Da dove |
|---|---|---|
| Sorgenti meccaniche | Senza dischi `HDD` il rumore non viene da testine o motori; un lettore ottico conta solo con un disco inserito | `Get-PhysicalDisk`, `Win32_CDROMDrive` |
| Carico reale | Utilizzo e prestazioni della CPU, consumatori principali, macchine virtuali | contatori `Win32_PerfFormattedData_*`, che a differenza di `Get-Counter` non dipendono dalla lingua del sistema |
| Sensori | Giri di ogni ventola e temperature, nel tempo | log CSV di HWiNFO, oppure WMI di LibreHardwareMonitor e OpenHardwareMonitor |
| Registrazione | Toni netti (ventole), fruscio largo (flusso d'aria), sibili acuti (bobine) | file audio o video del telefono, analizzato con `rumore.py` |

`Win32_Processor.LoadPercentage` non è una misura affidabile del carico: su questa classe di macchine riporta valori bassi anche quando l'utilizzo reale supera il 30%. `Get-Process` non mostra il tempo CPU delle macchine virtuali, perché `vmmem` è un processo protetto. Per entrambe le cose si usano i contatori formattati e quelli di Hyper-V.

## 2. Gli strumenti di monitoraggio come istanze astratte

Lo script non presuppone quale strumento ci sia: cerca gli eseguibili nelle cartelle dei programmi e nei collegamenti sul Desktop, ne stampa versione e percorso, e usa il migliore disponibile. Tutti e tre chiedono l'elevazione, perché leggono il chip dei sensori attraverso un driver.

| Strumento | Come lo usa lo script | Limiti |
|---|---|---|
| HWiNFO64 | `-AvviaHWiNFO` lo apre elevato con `-l<file.csv>`; `rumore.py sensori` legge il log | Il parametro `-l` agisce solo all'avvio in modalità «solo sensori»; in modalità completa il log si avvia dalla finestra Sensori, pulsante «Start Logging», e si passa poi con `-LogSensori` |
| OpenHardwareMonitor, LibreHardwareMonitor | In esecuzione pubblicano i sensori in `root/OpenHardwareMonitor` o `root/LibreHardwareMonitor`, leggibili anche senza privilegi | Lo spazio dei nomi resta registrato anche a strumento chiuso, e allora è vuoto; OpenHardwareMonitor 0.9.x è del 2020 e non riconosce i chip delle ventole delle schede recenti |
| HWMonitor | Solo lettura a vista | Nessun log da riga di comando |

Se nessuno è installato, la diagnosi si ferma alle prove senza sensori ed esce con codice 1.

## 3. Leggere la registrazione

Bastano cinque secondi col telefono vicino al case, senza parlare. `rumore.py audio` estrae la traccia con ffmpeg, calcola lo spettro medio e cerca i picchi che sporgono di almeno 8 dB dal fondo locale.

- Un tono fra 100 e 1000 Hz è quasi sempre la frequenza di passaggio delle pale di una ventola: `f = giri / 60 × pale`. Una ventola da 120 mm con 7 pale a 2.700 giri dà 315 Hz. Due toni vicini e non armonici sono due ventole a giri diversi.
- Energia larga fra 300 e 3000 Hz senza toni è il flusso d'aria: dipende dai giri, non da un difetto.
- Un sibilo sopra i 5 kHz che cambia con il carico grafico o della CPU è rumore delle bobine.
- La stabilità del picco principale nel tempo distingue una ventola a giri fissi da una che rincorre il carico.

Con il log dei sensori, `rumore.py incrocio` abbina ogni picco alla ventola i cui giri, per 5, 7, 9 o 11 pale, lo spiegano entro il 4%, armonica seconda compresa.

## 4. Uso

```powershell
.\scripts\Diagnostica-Rumore.ps1                                    # dischi, piano energetico, carico, strumenti
.\scripts\Diagnostica-Rumore.ps1 -Registrazione <video.mp4>         # + analisi audio
.\scripts\Diagnostica-Rumore.ps1 -AvviaHWiNFO -Secondi 90           # + log dei sensori (UAC)
.\scripts\Diagnostica-Rumore.ps1 -Registrazione <video.mp4> -LogSensori <hwinfo.csv>
python -I scripts\rumore\rumore.py incrocio <video.mp4> <hwinfo.csv>
```

Il resoconto va in `snapshots\rumore\`, che non è versionato. La registrazione resta dove l'ha messa l'utente: lo script non la copia.

## 5. Il caso del 2026-12-14

Desktop con CPU a 28 thread su scheda madre del 2024, quattro unità a stato solido, un masterizzatore vuoto, Hyper-V con due macchine virtuali e il backend di Docker. Il software del produttore per le ventole è stato tolto il 13/10 (scheda 13, paragrafo 8), quindi le ventole seguono le curve del BIOS.

- Nessun disco a piatti: esclusi testine e motori.
- La registrazione (5 s, -43 dBFS) ha due toni netti, stabili per tutta la durata, a 316 e 381 Hz, più uno a 252 Hz e uno a 703 Hz, sopra un flusso d'aria largo fra 300 e 3000 Hz. Nessuna energia rilevante sopra gli 8 kHz: niente bobine. Firma di due o tre ventole a giri costanti diversi.
- Carico reale, misurato per 40 s: utilizzo fra 21% e 55%, a ondate, con le prestazioni al 180-225% della frequenza base, mentre `LoadPercentage` diceva 5%. Consumatori: il motore antivirus a punte del 19%, OneDrive costante al 3%, processi brevi delle sessioni degli agenti, le macchine virtuali al 12-13% dei processori logici.
- Piano energetico «Prestazioni elevate» con stato minimo del processore al 100%: HWiNFO mostra tutti i core tenuti al turbo (P-core 4,29 GHz, E-core 3,49 GHz) con un clock medio effettivo di 1,37 GHz. I core non lavorano ma restano alla tensione più alta, e il calore che ne viene tiene alte le ventole.

I sensori sono stati letti da HWiNFO in una serie di schermate della finestra Sensori, perché il log CSV non è partito: la lettura a vista vale quanto il log per minimo, massimo e media, che HWiNFO accumula da quando la finestra è aperta.

- Temperature: CPU (package) 55-57 °C, massimo 78 °C, media 58-59 °C; nessuna limitazione termica, scheda madre 36 °C, chipset 62 °C, regolatori 47-53 °C, SSD fra 30 e 45 °C. Nessun componente caldo.
- Potenza della CPU: 65 W in quel momento, media 62 W, massimo 98 W, con un utilizzo del 20%. Per il 23% del tempo il processore tocca il limite di potenza del pacchetto (65 W, il TDP). È l'effetto misurato del piano energetico: a riposo un processore di questa classe consuma 10-20 W.
- Ventole: il chip dei sensori della scheda (Nuvoton) ne legge **una sola**, quella della CPU, fra 763 e 1.237 giri, media 920. Le ventole del case, se ci sono, e quella dell'alimentatore non sono collegate a connettori che la scheda controlla.

Questo sposta la conclusione. La ventola della CPU gira piano, e le sue frequenze di passaggio delle pale (fra 90 e 230 Hz per 7-11 pale e 763-1.237 giri) non spiegano i toni a 316 e 381 Hz, che per giunta restano fermi per tutta la registrazione. Toni stabili, non abbinabili all'unica ventola misurata, indicano ventole a velocità fissa che nessun programma vede: quella dell'alimentatore o ventole del case alimentate direttamente dall'alimentatore, che girano al massimo sempre, indipendentemente dal carico.

Conclusione: il rumore è di ventole, non di dischi né di bobine, e la parte tonale viene con buona probabilità da ventole non controllate dalla scheda. Il piano energetico fa consumare alla CPU circa 40 W più del necessario, calore che l'alimentatore e il case devono smaltire, ma da solo non spiega i due toni. Le prove, in ordine di costo e reversibili:

1. Registrare 5 secondi col telefono a pochi centimetri da ciascun punto: griglia dell'alimentatore sul retro, frontale, fianco all'altezza del dissipatore. Il punto in cui 316 e 381 Hz sono più forti indica la ventola; `rumore.py audio` su ciascun file lo dice in numeri.
2. Piano Bilanciato (`powercfg /setactive SCHEME_BALANCED`; si torna indietro con lo GUID del piano attuale), poi rileggere in HWiNFO la potenza della CPU: deve scendere sotto i 30 W a carico normale.
3. A macchina spenta, guardare dove sono collegate le ventole del case: spostarle sui connettori `CHA_FAN` della scheda le rende visibili e regolabili dalla curva del BIOS; un alimentatore rumoroso a 60 W di carico ha la ventola consumata o è di bassa qualità.

Applicato il 2026-12-14 il punto 2, a macchina accesa e senza riavvio: piano Bilanciato, prestazioni medie della CPU scese dal 219% al 133% della frequenza base a parità di lavoro (changelog della scheda 01). I punti 1 e 3 restano da fare.

Lezione per lo strumento: se i sensori ci sono e nessun tono della registrazione corrisponde a una ventola misurata, la sorgente è una ventola che i sensori non vedono. `Diagnostica-Rumore.ps1` lo dice negli indizi.
