# Laboratorio Hyper-V su una postazione Windows

Si può riprodurre un servizio Linux su Windows 11 con una VM Hyper-V locale. Una VM ospita il servizio, le altre possono simulare client con indirizzi distinti o il destinatario dei log. Per provare servizi applicativi basta affiancare le VM sullo stesso host. Servono estensioni di virtualizzazione annidata quando un ospite deve a sua volta avviare VM.

## Verificare la postazione

- Leggere `(Get-CimInstance Win32_ComputerSystem).HypervisorPresent` e verificare poi `Get-VM` e `Get-VMSwitch`. Il primo indica la presenza di un hypervisor, gli altri verificano che il modulo Hyper-V e l'inventario locale siano accessibili. Un errore di accesso resta un rilevamento incompleto. Ripetere la stessa lettura con i diritti necessari.
- Controllare RAM disponibile e spazio del volume destinato a configurazione e VHDX. Un VHDX dinamico cresce con le scritture fino al limite configurato. Pianificare spazio anche per la crescita e per eventuali checkpoint.
- Eseguire i comandi Hyper-V da PowerShell nativa. `powershell.exe -NoProfile` usa Windows PowerShell 5.1 senza caricare i profili utente e riproduce l'ambiente in cui verrà lanciato il comando consegnato. Gli oggetti dei cmdlet permettono di verificare proprietà e percorsi direttamente.

## Creare e rileggere una VM spenta

1. Verificare la firma del manifesto di checksum dell'ISO con le chiavi del distributore e confrontare il digest dell'immagine. Ricalcolarlo immediatamente prima di collegarla. La firma del manifesto autentica il checksum atteso, Secure Boot controlla il caricatore ammesso dal firmware virtuale. [Verifica delle immagini Debian](https://www.debian.org/CD/verify)
2. Creare una VM di **generazione 2** con `New-VM`, memoria dimensionata e un VHDX dedicato. Impostare `AutomaticStartAction Nothing`. Collegare l'ISO con `Add-VMDvdDrive` e usare `Set-VMFirmware` per il DVD come primo dispositivo e il modello **Microsoft UEFI Certificate Authority** per le distribuzioni Linux compatibili. Tenere Secure Boot attivo. [Microsoft Learn, sicurezza delle VM di generazione 2](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/generation-2-virtual-machine-security-features)
3. Lasciare la scheda scollegata durante la creazione. Quando servono più nodi, uno switch **privato** consente la comunicazione tra le VM collegate sullo stesso host. Uno switch **interno** include anche l'host. Uno **esterno** usa una scheda fisica. Definire esplicitamente come vengono portati dentro i pacchetti e conservare l'isolamento previsto quando si avvia il laboratorio. [Microsoft Learn, switch virtuali Hyper-V](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/get-started/create-a-virtual-switch-for-hyper-v-virtual-machines)
4. Rileggere stato, memoria, configurazione dei dischi, DVD, firmware e switch con i cmdlet `Get-VM*` e `Get-VHD`. Confermare che la VM sia spenta prima di passare all'installazione. Avvio, installazione e prova funzionale producono riscontri distinti.

## Anteprima affidabile

Mettere le scritture dietro `ShouldProcess` e provare `-WhatIf` con `powershell.exe -NoProfile -File <script> -WhatIf`. In una prova su Windows PowerShell 5.1 l'anteprima ha soppresso la risoluzione di `ProviderPath` all'interno di `Get-FileHash -LiteralPath`. Aprire il file con `[System.IO.File]::OpenRead()`, calcolare l'hash con `Get-FileHash -InputStream` e chiudere lo stream in `finally` ha permesso di completare il controllo in sola lettura. Verificare sia il piano restituito sia l'assenza delle risorse che l'esecuzione creerebbe. [Microsoft Learn, Get-FileHash per PowerShell 5.1](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/get-filehash?view=powershell-5.1)
