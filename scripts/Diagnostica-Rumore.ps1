<#
================================================================================
 Diagnostica-Rumore.ps1  -  Da dove viene il rumore del PC
================================================================================
 SCOPO
   Mette insieme le quattro prove che servono a dire da dove viene il rumore
   di un PC fisso, senza aprirlo: le sorgenti meccaniche presenti (dischi a
   piatti, lettori ottici), il carico reale della CPU e chi lo produce
   (macchine virtuali comprese), lo stato dei sensori di ventole e
   temperature letto con gli strumenti di monitoraggio installati, e, se c'e',
   una registrazione del rumore fatta col telefono. Vedi
   docs\21_RUMORE_E_SENSORI.md.

 STRUMENTI DI MONITORAGGIO (istanze astratte, rilevate e non presupposte)
   - HWiNFO64 : la sorgente preferita. Si avvia elevato con -l<file.csv> e
                scrive il log dei sensori, che rumore.py legge.
   - OpenHardwareMonitor / LibreHardwareMonitor : quando sono in esecuzione
                (elevati) pubblicano i sensori in WMI, leggibile anche senza
                privilegi; le versioni vecchie non riconoscono i chip recenti.
   - HWMonitor : solo lettura a vista, non ha log da riga di comando.
   Lo script cerca gli eseguibili nelle cartelle dei programmi e nei
   collegamenti sul Desktop, quindi funziona su qualunque macchina che ne
   abbia almeno uno, e dice quale manca.

 COME DECIDE
   - Dischi con MediaType HDD: sorgente meccanica possibile (fruscio, click).
   - Picchi tonali fra 100 e 1000 Hz nella registrazione: ventole; con il log
     dei sensori, rumore.py abbina il picco a giri/60*pale.
   - Utilizzo CPU con clock effettivo basso e core tenuti al turbo dal piano
     energetico: calore senza lavoro utile, quindi ventole piu' veloci.
   - Software del produttore per le ventole fermo: valgono le curve del BIOS.

 GARANZIE
   - Sola lettura sul sistema. -AvviaHWiNFO apre HWiNFO64 elevato (richiesta
     UAC) e non cambia impostazioni; scrive in snapshots\rumore\.

 USO
   .\Diagnostica-Rumore.ps1                                   # carico, dischi, piano, strumenti
   .\Diagnostica-Rumore.ps1 -Registrazione video.mp4          # + analisi audio
   .\Diagnostica-Rumore.ps1 -AvviaHWiNFO -Secondi 90          # + log sensori
   .\Diagnostica-Rumore.ps1 -Registrazione v.mp4 -LogSensori hw.csv

 CODICI DI USCITA
   0 = analisi completa   1 = analisi senza sensori   2 = prerequisito mancante
================================================================================
#>
param(
    [string]$Registrazione = '',
    [string]$LogSensori = '',
    [switch]$AvviaHWiNFO,
    [int]$Secondi = 30,
    [string]$Cartella = ''
)

$ErrorActionPreference = 'Continue'
$base  = Split-Path -Parent $MyInvocation.MyCommand.Path
$proj  = Split-Path -Parent $base
if(-not $Cartella){ $Cartella = Join-Path $proj 'snapshots\rumore' }
New-Item -ItemType Directory -Force $Cartella | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$py    = Join-Path $base 'rumore\rumore.py'
$out   = New-Object System.Collections.Generic.List[string]
$indizi = New-Object System.Collections.Generic.List[string]
function Add-Riga([string]$l){ $out.Add($l); Write-Host $l }
function Sezione([string]$t){ Add-Riga ''; Add-Riga ('=' * 72); Add-Riga $t; Add-Riga ('=' * 72) }

# ---------------------------------------------------------------- 1. hardware
Sezione '1. Sorgenti meccaniche e piattaforma'
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$mb  = Get-CimInstance Win32_BaseBoard
Add-Riga ("CPU: {0} ({1} core, {2} thread)" -f $cpu.Name.Trim(), $cpu.NumberOfCores, $cpu.NumberOfLogicalProcessors)
Add-Riga ("Scheda madre: {0} {1}" -f $mb.Manufacturer, $mb.Product)
$dischi = Get-PhysicalDisk | Sort-Object BusType
foreach($d in $dischi){ Add-Riga ("Disco: {0,-28} {1,-12} {2,-6} {3}" -f $d.FriendlyName, $d.MediaType, $d.BusType, $d.HealthStatus) }
$hdd = @($dischi | Where-Object MediaType -eq 'HDD')
if($hdd.Count){ $indizi.Add("Ci sono $($hdd.Count) dischi a piatti: fruscio e click di testine sono possibili; ascoltare se il rumore segue gli accessi al disco.") }
else { Add-Riga 'Nessun disco a piatti: il rumore non viene da testine o motori dei dischi.' }
$ott = @(Get-CimInstance Win32_CDROMDrive -ErrorAction SilentlyContinue)
foreach($o in $ott){ Add-Riga ("Lettore ottico: {0} (rumoroso solo con un disco inserito)" -f $o.Name) }

# ---------------------------------------------------------------- 2. energia
Sezione '2. Piano energetico'
$schema = (powercfg /getactivescheme) -join ' '
Add-Riga $schema.Trim()
function Get-PowerAc([string]$sub, [string]$set){
    $hex = @(powercfg /query SCHEME_CURRENT $sub $set | Select-String '0x[0-9a-fA-F]{8}\s*$' | ForEach-Object { ($_.Line -split ':')[-1].Trim() })
    if($hex.Count -ge 2){ return [Convert]::ToInt32($hex[-2], 16) }  # penultimo = CA, ultimo = CC
    return $null
}
$minAc = Get-PowerAc 'SUB_PROCESSOR' 'PROCTHROTTLEMIN'
$maxAc = Get-PowerAc 'SUB_PROCESSOR' 'PROCTHROTTLEMAX'
Add-Riga ("Stato minimo processore (CA): {0}%   massimo: {1}%" -f $minAc, $maxAc)
if($minAc -ge 90){ $indizi.Add("Il piano energetico tiene la CPU al $minAc% minimo: i core restano alla frequenza massima anche a riposo, scaldano di piu' e le ventole girano piu' veloci. Il piano Bilanciato (minimo 5%) e' la prova piu' economica.") }

# ---------------------------------------------------------------- 3. carico
Sezione "3. Carico CPU per $Secondi secondi (contatori indipendenti dalla lingua)"
$n = [Environment]::ProcessorCount
$camp = @()
$cons = @{}
$t1 = (Get-Date).AddSeconds($Secondi)
while((Get-Date) -lt $t1){
    $p = Get-CimInstance Win32_PerfFormattedData_Counters_ProcessorInformation -Filter "Name='_Total'"
    $camp += [pscustomobject]@{ Util=[double]$p.PercentProcessorUtility; Perf=[double]$p.PercentProcessorPerformance }
    Get-CimInstance Win32_PerfFormattedData_PerfProc_Process | Where-Object { $_.Name -notin '_Total','Idle' -and $_.PercentProcessorTime -gt 0 } | ForEach-Object {
        $k = $_.Name -replace '#\d+$',''
        $cons[$k] = [double]$cons[$k] + $_.PercentProcessorTime / $n
    }
    Start-Sleep -Milliseconds 1500
}
$u = $camp.Util | Measure-Object -Average -Maximum -Minimum
$f = $camp.Perf | Measure-Object -Average
Add-Riga ("Utilizzo: medio {0:N0}%  min {1:N0}%  max {2:N0}%   prestazioni medie {3:N0}% della frequenza base" -f $u.Average, $u.Minimum, $u.Maximum, $f.Average)
Add-Riga 'Maggiori consumatori (media sul periodo, % della CPU intera):'
$cons.GetEnumerator() | Sort-Object Value -Descending | Select-Object -First 10 | ForEach-Object {
    Add-Riga ("  {0,-30} {1,5:N1}%" -f $_.Key, ($_.Value / [math]::Max(1,$camp.Count)))
}
try {
    $hv = Get-CimInstance Win32_PerfFormattedData_HvStats_HyperVHypervisorLogicalProcessor -Filter "Name='_Total'" -ErrorAction Stop
    Add-Riga ("Hyper-V attivo: tempo ospite {0}% dei processori logici (comprende la partizione di Windows stessa)" -f $hv.PercentGuestRunTime)
    $vm = @(Get-Process vmmem*, vmwp -ErrorAction SilentlyContinue)
    if($vm.Count){ Add-Riga ("Processi di macchine virtuali: {0}" -f (($vm | Group-Object Name | ForEach-Object { "$($_.Name) x$($_.Count)" }) -join ', ')) }
} catch { }
if($u.Average -ge 25){ $indizi.Add(("Carico medio {0:N0}% con picchi a {1:N0}%: abbastanza per far salire le ventole a ondate; i consumatori principali sono elencati nella sezione 3." -f $u.Average, $u.Maximum)) }

# ---------------------------------------------------------------- 4. software ventole
Sezione '4. Controllo software delle ventole'
$svc = @(Get-Service | Where-Object { $_.Name -match 'asus|armoury|fancontrol|gigabyte|corsair|nzxt|icue|aura|^MSI\.' -or $_.DisplayName -match 'Armoury|Fan Control|Corsair|NZXT|iCUE|MSI Center|Gigabyte' })
if($svc.Count){ foreach($s in $svc){ Add-Riga ("  {0,-26} {1,-8} {2}" -f $s.Name, $s.Status, $s.StartType) } }
else { Add-Riga '  Nessun servizio di controllo ventole del produttore.' }
if(-not @($svc | Where-Object Status -eq 'Running').Count){ Add-Riga '  Nessuno in esecuzione: le ventole seguono le curve impostate nel BIOS.' }

# ---------------------------------------------------------------- 5. strumenti
Sezione '5. Strumenti di monitoraggio dei sensori'
$cerca = @{ 'HWiNFO64'='HWiNFO64.exe'; 'HWMonitor'='HWMonitor_x64.exe'; 'OpenHardwareMonitor'='OpenHardwareMonitor.exe'; 'LibreHardwareMonitor'='LibreHardwareMonitor.exe' }
$trovati = @{}
$radici = @($env:ProgramFiles, ${env:ProgramFiles(x86)}, (Join-Path $env:LOCALAPPDATA 'Programs')) | Where-Object { $_ -and (Test-Path $_) }
$sh = New-Object -ComObject WScript.Shell
$lnk = @(Get-ChildItem ([Environment]::GetFolderPath('Desktop')), ([Environment]::GetFolderPath('CommonDesktopDirectory')) -Filter *.lnk -ErrorAction SilentlyContinue | ForEach-Object { $sh.CreateShortcut($_.FullName).TargetPath })
foreach($k in $cerca.Keys){
    $exe = $lnk | Where-Object { $_ -and (Split-Path $_ -Leaf) -eq $cerca[$k] -and (Test-Path $_) } | Select-Object -First 1
    if(-not $exe){ $exe = Get-ChildItem $radici -Recurse -Depth 2 -Filter $cerca[$k] -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName }
    if($exe){ $trovati[$k] = $exe; Add-Riga ("  {0,-22} {1} (versione {2})" -f $k, $exe, (Get-Item $exe).VersionInfo.FileVersion) }
    else { Add-Riga ("  {0,-22} non installato" -f $k) }
}
foreach($ns in 'root/LibreHardwareMonitor','root/OpenHardwareMonitor'){
    try {
        $tutti = @(Get-CimInstance -Namespace $ns -ClassName Sensor -ErrorAction Stop)
        if(-not $tutti.Count){ Add-Riga ("  {0}: registrato ma vuoto, lo strumento non e' in esecuzione (va avviato elevato)" -f $ns); continue }
        $sens = @($tutti | Where-Object SensorType -in 'Fan','Temperature','Control')
        Add-Riga ("  Sensori pubblicati in WMI da {0}: {1}" -f $ns, $sens.Count)
        foreach($s in ($sens | Sort-Object SensorType, Name)){ Add-Riga ("    {0,-12} {1,-28} {2,8:N1}" -f $s.SensorType, $s.Name, $s.Value) }
        if(-not @($sens | Where-Object SensorType -eq 'Fan').Count){ Add-Riga '    Nessuna ventola letta: la versione non riconosce il chip delle ventole della scheda.' }
    } catch { }
}

if($AvviaHWiNFO){
    if(-not $trovati['HWiNFO64']){ Add-Riga 'HWiNFO64 non trovato: -AvviaHWiNFO non applicabile.'; exit 2 }
    $LogSensori = Join-Path $Cartella "hwinfo_$stamp.csv"
    Add-Riga "Avvio HWiNFO64 elevato con log su $LogSensori (accettare la richiesta UAC; in modalita' completa aprire la finestra Sensori)."
    try { Start-Process $trovati['HWiNFO64'] -ArgumentList "-l`"$LogSensori`"" -Verb RunAs | Out-Null }
    catch { Add-Riga "Avvio annullato: $($_.Exception.Message)"; $LogSensori = '' }
    if($LogSensori){
        $lim = (Get-Date).AddSeconds(180)
        while((Get-Date) -lt $lim -and -not (Test-Path $LogSensori)){ Start-Sleep 3 }
        if(Test-Path $LogSensori){ Add-Riga "Log avviato; raccolgo per $Secondi secondi."; Start-Sleep $Secondi }
        else { Add-Riga 'Il log non e'' comparso entro 3 minuti: avviarlo dalla finestra Sensori (Start Logging) e rilanciare con -LogSensori.'; $LogSensori = '' }
    }
}

# ---------------------------------------------------------------- 6. audio e sensori
$python = (Get-Command python -ErrorAction SilentlyContinue).Source
$ffmpeg = (Get-Command ffmpeg -ErrorAction SilentlyContinue).Source
if(($Registrazione -or $LogSensori) -and -not $python){ Add-Riga 'Python non trovato: analisi audio e sensori saltate.'; exit 2 }
if($Registrazione -and -not $ffmpeg){ Add-Riga 'ffmpeg non trovato: analisi audio saltata.'; $Registrazione = '' }
if($Registrazione -and -not (Test-Path -LiteralPath $Registrazione)){ Add-Riga "Registrazione non trovata: $Registrazione"; $Registrazione = '' }
if($LogSensori -and -not (Test-Path -LiteralPath $LogSensori)){
    Add-Riga "Log dei sensori non trovato: $LogSensori"
    Add-Riga '  In HWiNFO: finestra Sensori, pulsante Start Logging, salvare con questo nome; poi rilanciare.'
    $LogSensori = ''
}
$cmd = $null
if($Registrazione -and $LogSensori){ $cmd = @('incrocio', $Registrazione, $LogSensori) }
elseif($Registrazione){ $cmd = @('audio', $Registrazione) }
elseif($LogSensori){ $cmd = @('sensori', $LogSensori) }
if($cmd){
    Sezione '6. Registrazione e sensori'
    $extra = @(); if($ffmpeg -and $Registrazione){ $extra = @('--ffmpeg', $ffmpeg) }
    $res = & $python -I $py @cmd @extra 2>&1
    foreach($l in $res){ Add-Riga "$l" }
    $j = $null
    if($LASTEXITCODE -eq 0){ try { $j = (& $python -I $py @cmd @extra --json 2>$null) -join "`n" | ConvertFrom-Json } catch { } }
    else { Add-Riga "rumore.py e' uscito con codice $LASTEXITCODE." }
    if($j.audio -and @($j.audio.picchi | Where-Object { $_.hz -ge 100 -and $_.hz -le 1000 }).Count){
        $indizi.Add(("La registrazione ha toni netti a {0} Hz: firma di ventole (frequenza di passaggio delle pale), non di dischi o bobine." -f ((@($j.audio.picchi | Where-Object { $_.hz -ge 100 -and $_.hz -le 1000 }) | Select-Object -First 3 | ForEach-Object { $_.hz }) -join ', ')))
    }
    if($j.abbinamenti){ foreach($m in $j.abbinamenti){ $indizi.Add(("Il tono a {0} Hz corrisponde a '{1}' con {2} pale." -f $m.picco_hz, $m.ventola, $m.pale)) } }
    elseif($j.sensori -and $j.audio -and @($j.audio.picchi).Count){
        $indizi.Add(("Nessun tono corrisponde alle ventole misurate ({0}): la sorgente e' probabilmente una ventola che i sensori non vedono (alimentatore, ventole del case alimentate direttamente). Registrare a pochi centimetri da ciascuna griglia." -f @($j.sensori.ventole).Count))
    }
    if($j.sensori){
        $pkg = @($j.sensori.temperature | Where-Object { $_.nome -match 'Package|CPU' }) | Select-Object -First 1
        if($pkg -and $pkg.max -lt 85){ $indizi.Add(("Temperatura CPU massima {0} C: nessun problema termico, il rumore non e' una ventola che insegue il calore." -f $pkg.max)) }
    }
}

# ---------------------------------------------------------------- verdetto
Sezione 'Indizi'
if($indizi.Count){ foreach($i in $indizi){ Add-Riga "- $i" } } else { Add-Riga '- Nessun indizio forte: ripetere con una registrazione e con il log dei sensori.' }
$report = Join-Path $Cartella "rumore_$stamp.txt"
$out | Set-Content -Path $report -Encoding UTF8
Write-Host "`nResoconto: $report"
if($LogSensori){ exit 0 } else { exit 1 }
