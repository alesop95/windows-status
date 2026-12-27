# =============================================================================
#  Prima-Installazione.ps1  -  prima installazione di un PC Windows nuovo
#  windows-status. Vedi docs\16.
# =============================================================================
#  COSA E'. Non un nuovo strumento di pulizia: una CATENA DI CUSTODIA attorno a
#  due strumenti di terze parti che la pulizia la fanno gia' bene, e che da soli
#  non lasciano traccia di cosa hanno cambiato.
#
#      zoicware/RemoveWindowsAI   rimuove Copilot, Recall, Click to Do e i
#                                 pacchetti AI anche non rimovibili  (MIT)
#      Raphire/Win11Debloat       app preinstallate, telemetria, interfaccia,
#                                 reversibile per dichiarazione dell'autore (MIT)
#
#  Quello che aggiunge questo script e' cio' che al progetto serve e che a loro
#  non compete: versioni appuntate e verificate per digest invece di codice
#  remoto eseguito al volo, paracadute prima di toccare, conferma esplicita a
#  ogni passo, e soprattutto una fotografia PRIMA e una DOPO, confrontate, cosi'
#  che "cosa ha cambiato" sia una domanda con una risposta scritta.
#
#  PALETTI DEL PROGETTO CHE QUESTO SCRIPT FA RISPETTARE
#    1  sola lettura per default: senza -Applica non tocca niente
#    2  paracadute prima di modificare: punto di ripristino e immagine
#    3  una categoria alla volta, con verifica in mezzo
#    4  macchina aziendale: si ferma, perche' i due strumenti toccano Windows
#       Update, telemetria e BitLocker, cioe' cio' che il paletto 4 vieta
#    5  prima la mappatura, poi la pulizia: snapshot prima, sempre
#    6  changelog: a fine corsa stampa la riga da incollare nella mappa
#
#  NON RIAVVIA MAI DA SE'. Dove serve un riavvio lo dice e si ferma.
#
#  USO
#    .\Prima-Installazione.ps1                  # piano e prerequisiti (sola lettura)
#    .\Prima-Installazione.ps1 -Scarica         # scarica e verifica i digest
#    .\Prima-Installazione.ps1 -Applica         # catena completa, conferma per passo
#    .\Prima-Installazione.ps1 -Applica -Passi AI
#    .\Prima-Installazione.ps1 -Applica -Passi DEBLOAT -OpzioniDebloat '-RemoveApps','-DisableTelemetry'
#    .\Prima-Installazione.ps1 -Controlla       # cosa e' rimasto, dopo
# =============================================================================

[CmdletBinding()]
param(
    # Scarica gli strumenti alle versioni appuntate e ne verifica il digest.
    # Non esegue niente: si puo' fare prima, anche su un'altra macchina.
    [switch]   $Scarica,

    # Esegue la catena. Ogni passo che modifica chiede conferma digitando SI.
    [switch]   $Applica,

    # Controllo dopo l'intervento: cosa resta dell'AI, sola lettura.
    [switch]   $Controlla,

    # Sottoinsieme di passi: SNAPSHOT, PARACADUTE, AI, DEBLOAT, SNELLIMENTO, CONTROLLO.
    [string[]] $Passi,

    # Argomenti passati tali e quali a Win11Debloat.ps1. Senza, parte il suo menu.
    [string[]] $OpzioniDebloat,

    # Rimette servizi, attivita' e avvii com'erano: vuole il file scritto dal passo SNELLIMENTO.
    [string] $AnnullaSnellimento,

    # Argomenti passati tali e quali a RemoveWindowsAi.ps1. Senza, parte la sua UI.
    [string[]] $OpzioniAI,

    # Profilo con le scelte gia' prese per i tre strumenti, cosi' che su ogni PC
    # nuovo non si navighino a mano tre interfacce diverse. Toglie le interfacce,
    # NON le conferme: il paletto 1 resta. Senza questo parametro, se esiste
    # prima-installazione\profilo.json viene usato quello.
    [string]   $Profilo,

    # Cartella di lavoro per il codice di terze parti. Fuori dal repository:
    # codice scaricato non sta accanto agli script del progetto.
    # Senza, vale strumenti\ accanto al progetto (chiavetta), altrimenti una cartella temporanea.
    [string]   $Cartella,

    # Procede anche su macchina unita a dominio o registrata a un tenant.
    # Serve una decisione umana, non un parametro dimenticato: vedi paletto 4.
    [switch]   $ForzaAziendale,

    # Salta la fotografia iniziale. Si usa solo se e' gia' stata fatta a mano.
    [switch]   $SenzaSnapshot
)

$ErrorActionPreference = 'Stop'
$VERSIONE = '1.0'

$Radice     = Split-Path $PSScriptRoot -Parent
# Qui e non nel blocco param: con -File, in PowerShell 5.1, la' $PSScriptRoot e' vuoto.
if (-not $Cartella) {
    $Cartella = Join-Path (Split-Path $Radice -Parent) 'strumenti'
    if (-not (Test-Path $Cartella)) { $Cartella = Join-Path $env:TEMP 'windows-status-prima-installazione' }
}
$Manifesto  = Join-Path $PSScriptRoot 'prima-installazione\strumenti.json'
$PS51       = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$TUTTI      = @('SNAPSHOT','PARACADUTE','APPLICATIVI','AI','DEBLOAT','SNELLIMENTO','MONITORAGGIO','LOG','SUPPORTI','CONTROLLO')

if (-not $Passi -or $Passi.Count -eq 0) { $Passi = $TUTTI }
$Passi = @($Passi | ForEach-Object { $_ -split '[,;\s]+' } |
           Where-Object { $_ } | ForEach-Object { $_.ToUpper().Trim() })
$ignoti = @($Passi | Where-Object { $TUTTI -notcontains $_ })
if ($ignoti.Count -gt 0) { throw "Passi non riconosciuti: $($ignoti -join ', '). Ammessi: $($TUTTI -join ', ')." }

function Titolo { param([string]$T)
    Write-Host ''
    Write-Host ('=' * 72) -ForegroundColor DarkGray
    Write-Host "  $T" -ForegroundColor Cyan
    Write-Host ('=' * 72) -ForegroundColor DarkGray
}
function Ok    { param([string]$T) Write-Host "  [ok]      $T" -ForegroundColor Green }
function Info  { param([string]$T) Write-Host "  [info]    $T" }
function Avviso{ param([string]$T) Write-Host "  [attenzione] $T" -ForegroundColor Yellow }
function Stop_ { param([string]$T) Write-Host "  [fermo]   $T" -ForegroundColor Red }

function Test-Amministratore {
    try {
        $id = [Security.Principal.WindowsIdentity]::GetCurrent()
        (New-Object Security.Principal.WindowsPrincipal($id)).IsInRole(
            [Security.Principal.WindowsBuiltInRole]::Administrator)
    } catch { $false }
}

function Conferma {
    param([string]$Domanda)
    Write-Host ''
    Write-Host "  $Domanda" -ForegroundColor Yellow
    $r = Read-Host '  Digita SI per procedere, qualunque altra cosa per saltare'
    return ($r -eq 'SI')
}

function Leggi-Manifesto {
    if (-not (Test-Path $Manifesto)) { throw "Manifesto non trovato: $Manifesto" }
    $j = Get-Content $Manifesto -Raw -Encoding UTF8 | ConvertFrom-Json
    return $j.strumenti
}

function Leggi-Profilo {
    $p = $Profilo
    if (-not $p) {
        $automatico = Join-Path $PSScriptRoot 'prima-installazione\profilo.json'
        if (Test-Path $automatico) { $p = $automatico }
    }
    if (-not $p) { return $null }
    if (-not (Test-Path $p)) { throw "Profilo non trovato: $p" }
    $j = Get-Content $p -Raw -Encoding UTF8 | ConvertFrom-Json
    $j | Add-Member -NotePropertyName '_percorso' -NotePropertyValue $p -Force
    return $j
}

# --- prerequisiti ------------------------------------------------------------

function Test-RegistrazioneMdm {
    # Windows crea da se' decine di registrazioni attive anche su un PC personale. Una gestione
    # vera porta un utente, un indirizzo di servizio o un fornitore che non e' Windows stesso.
    param($Voce)
    $v = @{}
    foreach ($x in $Voce.PSObject.Properties) { $v[$x.Name] = $x.Value }
    if ($v['EnrollmentState'] -ne 1) { return $false }
    $interni = 'Local Authority', 'Cloud Authority', 'Deploy Authority'
    return [bool]($v['UPN'] -or $v['DiscoveryServiceFullURL'] -or
                  ($v['ProviderID'] -and $interni -notcontains $v['ProviderID']))
}

function Test-EdizioneHome {
    # Il registro chiama Core l'edizione Home, con le varianti CoreN e CoreSingleLanguage.
    param([string]$Edizione)
    return $Edizione -match '^(Core|Home)'
}

function Get-UltimoPunto {
    $n = 0
    try { foreach ($x in @(Get-ComputerRestorePoint -ErrorAction Stop)) { if ($x.SequenceNumber -gt $n) { $n = $x.SequenceNumber } } } catch { }
    return $n
}

function New-PuntoRipristino {
    # Checkpoint-Computer non da' errore quando Windows salta il punto per il limite di uno ogni
    # 24 ore: scrive solo un avviso. L'esito si legge dall'elenco dei punti, prima e dopo.
    $prima = Get-UltimoPunto
    Checkpoint-Computer -Description 'windows-status prima installazione' -RestorePointType 'MODIFY_SETTINGS' -WarningAction SilentlyContinue
    return ((Get-UltimoPunto) -gt $prima)
}

function Stato-Macchina {
    $cs = Get-CimInstance Win32_ComputerSystem -ErrorAction SilentlyContinue
    $os = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue

    $tenant = $false
    try {
        $dsreg = & dsregcmd.exe /status 2>$null
        if ($dsreg -match 'AzureAdJoined\s*:\s*YES' -or $dsreg -match 'WorkplaceJoined\s*:\s*YES' -or
            $dsreg -match 'DomainJoined\s*:\s*YES') { $tenant = $true }
    } catch { }
    if ($cs -and $cs.PartOfDomain) { $tenant = $true }

    $mdm = $false
    try {
        $mdm = [bool](Get-ChildItem 'HKLM:\SOFTWARE\Microsoft\Enrollments' -ErrorAction SilentlyContinue |
               Where-Object { $e = Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue; $e -and (Test-RegistrazioneMdm $e) })
    } catch { }

    $sr = $null
    try { $sr = @(Get-ComputerRestorePoint -ErrorAction Stop) } catch { }

    [pscustomobject]@{
        Nome            = if ($cs) { $cs.Name } else { $env:COMPUTERNAME }
        OS              = if ($os) { "$($os.Caption) build $($os.BuildNumber)" } else { 'sconosciuto' }
        Edizione        = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -ErrorAction SilentlyContinue).EditionID
        Versione        = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -ErrorAction SilentlyContinue).DisplayVersion
        Amministratore  = Test-Amministratore
        PowerShell      = $PSVersionTable.PSVersion.ToString()
        Aziendale       = $tenant
        Mdm             = $mdm
        PuntiRipristino = if ($sr) { $sr.Count } else { 0 }
        UltimoPunto     = if ($sr -and $sr.Count -gt 0) { ($sr | Select-Object -Last 1).CreationTime } else { $null }
        LiberiGB        = [math]::Round((Get-PSDrive C -ErrorAction SilentlyContinue).Free / 1GB, 1)
        Git             = [bool](Get-Command git -ErrorAction SilentlyContinue)
    }
}

function Mostra-Piano {
    param($S, $Strumenti)
    Titolo "PIANO - prima installazione, windows-status v$VERSIONE"
    Info "macchina        : $($S.Nome)"
    Info "sistema         : $($S.OS)  $($S.Versione)  edizione $($S.Edizione)"
    Info "PowerShell      : $($S.PowerShell)"
    Info "spazio libero C : $($S.LiberiGB) GB"
    Info "cartella lavoro : $Cartella"
    Write-Host ''

    if ($S.Amministratore) { Ok 'eseguito da amministratore' }
    else { Stop_ 'NON amministratore: nessuno dei tre strumenti puo'' funzionare' }

    if (Test-EdizioneHome $S.Edizione) {
        Avviso 'edizione Home: RemoveWindowsAI non garantisce la rimozione completa'
    } else { Ok "edizione $($S.Edizione): adatta alla rimozione completa" }

    if ($S.Aziendale -or $S.Mdm) {
        Stop_ 'macchina unita a dominio, registrata a un tenant o gestita via MDM'
        Info  '  Il paletto 4 del progetto vieta di toccare Windows Update, Defender,'
        Info  '  attivazione Office, Edge/WebView2, OneDrive e telemetria senza ordine'
        Info  '  esplicito, e i due strumenti toccano esattamente quelle cose.'
        Info  '  Serve -ForzaAziendale, cioe'' una decisione presa e non dimenticata.'
    } else { Ok 'macchina non aziendale: nessun vincolo di tenant' }

    if ($S.PuntiRipristino -gt 0) { Ok "punti di ripristino presenti: $($S.PuntiRipristino), ultimo $($S.UltimoPunto)" }
    else { Avviso 'nessun punto di ripristino: il ripristino configurazione e'' probabilmente spento' }

    if ($S.Git) { Ok 'git presente: gli strumenti si prendono al commit appuntato' }
    else { Avviso 'git assente: si ripiega sullo zip del commit, verificato per digest' }

    Write-Host ''
    Write-Host '  Strumenti appuntati nel manifesto:' -ForegroundColor Cyan
    foreach ($t in $Strumenti) {
        # reversibile puo' valere true, false oppure la stringa 'parziale':
        # un controllo di verita' secco direbbe che 'parziale' e' un si.
        $rev = switch ("$($t.reversibile)") {
            'True'     { 'reversibile' }
            'parziale' { 'REVERSIBILE SOLO IN PARTE' }
            default    { 'NON REVERSIBILE' }
        }
        $ver = if ($t.commit) { "commit $($t.commit.Substring(0,10))" } else { "versione $($t.versione)" }
        Write-Host ("    {0,-18} {1,-8} {2,-22} [{3}]" -f $t.nome, $t.licenza, $ver, $rev)
    }

    Write-Host ''
    if ($Prof) {
        Ok "profilo in uso: $($Prof.nome)"
        Info "  da $($Prof._percorso)"
        Info '  toglie i menu dei tre strumenti, NON le conferme'
    } else {
        Info 'nessun profilo: i tre strumenti apriranno le loro interfacce.'
        Info '  per evitarlo: copia profilo.esempio.json in profilo.json e adattalo'
    }

    Write-Host ''
    Write-Host '  Ordine della catena:' -ForegroundColor Cyan
    Write-Host '    1 SNAPSHOT     fotografia della macchina vergine (Snapshot-Stato.ps1)'
    Write-Host '    2 PARACADUTE   punto di ripristino, e conferma che esista un''immagine'
    Write-Host '    3 APPLICATIVI  il software di base, con winget oppure con Ninite'
    Write-Host '                   (Ninite non e'' appuntabile ne'' open source: vedi docs/16)'
    Write-Host '    4 AI           RemoveWindowsAI con -backupMode, passo quasi senza ritorno'
    Write-Host '                   Poi RIAVVIO manuale'
    Write-Host '    5 DEBLOAT      Win11Debloat, reversibile. Poi RIAVVIO manuale'
    Write-Host '    6 SNELLIMENTO  avvii, attivita'' e servizi superflui del profilo, reversibile'
    Write-Host '    7 MONITORAGGIO windows_exporter, solo se il profilo lo dice: 11 MB, un'
    Write-Host '                   servizio, nessun account. I cruscotti stanno sulla'
    Write-Host '                   macchina centrale (Prometheus + Grafana OSS), vedi docs/17'
    Write-Host '    8 LOG          Grafana Alloy: registro eventi verso Loki sulla centrale.'
    Write-Host '                   Spinge lui, quindi nessuna porta in ingresso su questo PC'
    Write-Host '    9 SUPPORTI     lettera fissa ai dischi esterni del profilo (es. il disco'
    Write-Host '                   di backup sempre su J:), riconosciuti per modello e serie'
    Write-Host '   10 CONTROLLO    seconda fotografia e confronto: cosa e'' cambiato davvero'
    Write-Host ''
    Write-Host "  Passi scelti: $($Passi -join ', ')"
    Write-Host ''
    Write-Host '  Nessuna modifica e'' stata fatta. Per agire: -Applica' -ForegroundColor Green
}

# --- approvvigionamento ------------------------------------------------------

function Scarica-Strumento {
    param($T)

    # Un MSI non e' un repository: si scarica il file e basta. Il suo digest non
    # lo calcoliamo noi su una copia qualunque, lo prende il manifesto dal file
    # sha256sums.txt che l'autore pubblica con la release.
    if (@('msi','exe') -contains $T.tipo) {
        if (-not (Test-Path $Cartella)) { New-Item -ItemType Directory -Path $Cartella -Force | Out-Null }
        $file = Join-Path $Cartella $T.ingresso
        if (-not (Test-Path $file)) {
            Info "$($T.nome) $($T.versione): scarico l'installatore (circa $([math]::Round($T.byte/1MB)) MB)"
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            $vecchio = $ProgressPreference; $ProgressPreference = 'SilentlyContinue'
            try { Invoke-WebRequest -Uri $T.url -OutFile $file -UseBasicParsing }
            finally { $ProgressPreference = $vecchio }
        } else { Info "$($T.nome): gia' presente in $Cartella" }
        $h = (Get-FileHash $file -Algorithm SHA256).Hash.ToLower()
        if ($h -ne $T.sha256.ToLower()) {
            Stop_ "$($T.nome): DIGEST DIVERSO da quello pubblicato nella release"
            Info  "  atteso  : $($T.sha256)"
            Info  "  trovato : $h"
            throw "Digest non corrispondente per $($T.nome)."
        }
        Ok "$($T.nome): digest verificato ($($T.sha256.Substring(0,16))...)"
        return $file
    }

    $dest = Join-Path $Cartella ("{0}-{1}" -f $T.nome, $T.commit.Substring(0,10))
    $ingresso = Join-Path $dest $T.ingresso

    if (Test-Path $ingresso) {
        Info "$($T.nome): gia' presente in $dest"
    } else {
        if (-not (Test-Path $Cartella)) { New-Item -ItemType Directory -Path $Cartella -Force | Out-Null }
        if (Get-Command git -ErrorAction SilentlyContinue) {
            Info "$($T.nome): clone e checkout del commit appuntato"
            # core.autocrlf=false: Git per Windows convertirebbe i fine riga in
            # CRLF, e il digest di un file autentico risulterebbe diverso.
            & git clone --quiet --config core.autocrlf=false $T.repo $dest 2>&1 | Out-Null
            & git -C $dest checkout --quiet $T.commit 2>&1 | Out-Null
        } else {
            Info "$($T.nome): scarico lo zip del commit appuntato"
            $owner = ($T.repo -split '/')[-2]
            $nome  = ($T.repo -split '/')[-1]
            $zip   = Join-Path $Cartella ("{0}-{1}.zip" -f $nome, $T.commit.Substring(0,10))
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            Invoke-WebRequest -Uri "https://codeload.github.com/$owner/$nome/zip/$($T.commit)" -OutFile $zip -UseBasicParsing
            Expand-Archive -Path $zip -DestinationPath $Cartella -Force
            $estratta = Join-Path $Cartella "$nome-$($T.commit)"
            if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
            Move-Item $estratta $dest
            Remove-Item $zip -Force
        }
    }

    if (-not (Test-Path $ingresso)) { throw "$($T.nome): file di ingresso assente dopo lo scaricamento: $ingresso" }

    # Il digest e' il cancello: se non corrisponde, non si esegue niente.
    $h = (Get-FileHash $ingresso -Algorithm SHA256).Hash.ToLower()
    if ($h -ne $T.sha256.ToLower()) {
        Stop_ "$($T.nome): DIGEST DIVERSO da quello appuntato nel manifesto"
        Info  "  atteso  : $($T.sha256)"
        Info  "  trovato : $h"
        Info  '  Puo'' voler dire che il progetto a monte e'' cambiato, oppure che il'
        Info  '  file e'' stato alterato lungo la strada. In entrambi i casi la catena'
        Info  '  si ferma: si rivede il codice, si aggiorna il manifesto a mano, si'
        Info  '  annota nel changelog. Non si procede per inerzia.'
        throw "Digest non corrispondente per $($T.nome)."
    }
    Ok "$($T.nome): digest verificato ($($T.sha256.Substring(0,16))...)"
    return $ingresso
}

# --- passi -------------------------------------------------------------------

function Passo-Snapshot {
    param([string]$Momento)
    $s = Join-Path $PSScriptRoot 'Snapshot-Stato.ps1'
    if (-not (Test-Path $s)) { Avviso "Snapshot-Stato.ps1 non trovato: fotografia $Momento saltata"; return }
    Info "fotografia $Momento in corso (sola lettura, puo' durare qualche minuto)"
    & $PS51 -NoProfile -ExecutionPolicy Bypass -File $s -Scope Machine
    Ok "fotografia $Momento eseguita"
}

function Passo-Paracadute {
    Titolo 'PARACADUTE'
    Info 'Il ritorno indietro da RemoveWindowsAI non e'' un parametro: e'' un''immagine.'
    Info 'Il punto di ripristino copre il registro e i driver, non i pacchetti rimossi.'

    $sr = $null
    try { $sr = Get-ComputerRestorePoint -ErrorAction Stop } catch { }
    if (-not $sr) {
        Avviso 'Ripristino configurazione di sistema disattivato su C:'
        if (Conferma 'Attivo il ripristino configurazione su C: ? (modifica il sistema)') {
            Enable-ComputerRestore -Drive 'C:\'
            Ok 'ripristino configurazione attivato'
        } else { Avviso 'ripristino configurazione lasciato spento' }
    }

    if (Conferma 'Creo un punto di ripristino adesso?') {
        try {
            if (New-PuntoRipristino) { Ok 'punto di ripristino creato' }
            else {
                Avviso 'punto di ripristino NON creato: Windows ne consente uno ogni 24 ore'
                if (Get-UltimoPunto) { Info '  resta valido il piu'' recente gia'' presente' }
                else { Info '  e non ne risulta nessuno: il paracadute manca' }
            }
        } catch {
            Avviso "punto di ripristino non creato: $($_.Exception.Message)"
        }
    }

    Write-Host ''
    Info 'Immagine di sistema: questo script non la sa creare e non finge di saperlo.'
    Info 'Su una macchina nuova bastano pochi minuti con Veeam Agent (vedi docs/02).'
    if (-not (Conferma 'Confermi che esiste un''immagine recente, o che accetti di non averla?')) {
        throw 'Fermato: niente paracadute, niente passo senza ritorno.'
    }
    Ok 'paracadute confermato'
}

function Passo-Applicativi {
    param($Conf)
    Titolo 'APPLICATIVI - il software che serve davvero'
    Info 'Su una macchina vergine i programmi di base si mettono adesso, mentre'
    Info 'non c''e'' ancora niente da rompere e la fotografia iniziale e'' fatta.'

    if (-not $Conf -or -not $Conf.strumento -or $Conf.strumento -eq 'nessuno') {
        Info 'profilo: nessuno strumento scelto, passo saltato'
        Info '  si sceglie in profilo.json: applicativi.strumento = ninite | winget'
        return $false
    }
    $app = @($Conf.app)
    if ($app.Count -eq 0) { Avviso 'elenco applicativi vuoto, passo saltato'; return $false }

    switch ($Conf.strumento) {

        'winget' {
            Info "winget, $($app.Count) pacchetti: $($app -join ', ')"
            Info 'winget verifica l''hash di ogni pacchetto dal manifesto del suo'
            Info 'repository, quindi e'' la via che si accorda con il resto di questa'
            Info 'catena. E'' anche quella che il progetto usa gia'' in Reinstall-Software.'
            if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
                Avviso 'winget non disponibile su questa macchina (App Installer assente)'
                return $false
            }
            if (-not (Conferma 'Installo i pacchetti con winget?')) { Avviso 'passo saltato'; return $false }
            foreach ($id in $app) {
                Info "installo $id"
                & winget install --id $id --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
                if ($LASTEXITCODE -ne 0) { Avviso "$id : winget ha restituito $LASTEXITCODE" } else { Ok $id }
            }
            return $true
        }

        'ninite' {
            $url = 'https://ninite.com/' + ($app -join '-') + '/ninite.exe'
            Info "Ninite, $($app.Count) voci: $($app -join ', ')"
            Info "indirizzo: $url"
            Write-Host ''
            Avviso 'DUE COSE DA SAPERE, perche'' Ninite non segue le regole del resto'
            Avviso 'di questa catena, e il progetto non finge che le segua:'
            Avviso '  1. NON E'' APPUNTABILE. Ninite costruisce un eseguibile a ogni'
            Avviso '     richiesta: due scaricamenti della stessa identica selezione'
            Avviso '     hanno digest diversi (misurato). Non esiste un digest da'
            Avviso '     mettere nel manifesto, e installa sempre le ULTIME versioni,'
            Avviso '     quindi la stessa riga oggi e fra un mese non da'' lo stesso PC.'
            Avviso '  2. NON E'' OPEN SOURCE. E'' un servizio chiuso, gratuito per uso'
            Avviso '     personale; l''uso in azienda ricade sotto Ninite Pro, a pagamento.'
            Info   'La via equivalente che resta aperta e verificabile e'' winget:'
            Info   'si cambia applicativi.strumento in winget nel profilo.'
            if (-not (Conferma 'Scarico ed eseguo Ninite lo stesso?')) { Avviso 'passo saltato'; return $false }

            if (-not (Test-Path $Cartella)) { New-Item -ItemType Directory -Path $Cartella -Force | Out-Null }
            $exe = Join-Path $Cartella ("ninite-{0}.exe" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            $vecchio = $ProgressPreference; $ProgressPreference = 'SilentlyContinue'
            try { Invoke-WebRequest -Uri $url -OutFile $exe -UseBasicParsing }
            finally { $ProgressPreference = $vecchio }

            # Non potendo verificare un digest atteso, si registra almeno quello
            # che si e' eseguito davvero: senza, non resta traccia di niente.
            $h = (Get-FileHash $exe -Algorithm SHA256).Hash.ToLower()
            Info "scaricato: $exe"
            Info "digest di QUESTA copia (da annotare nel changelog): $h"
            $firma = Get-AuthenticodeSignature $exe
            Info "firma Authenticode: $($firma.Status) - $($firma.SignerCertificate.Subject -replace ',.*','')"
            if ($firma.Status -ne 'Valid') { Avviso 'firma non valida: non eseguire e capire perche''' ; return $false }

            $p = Start-Process -FilePath $exe -Wait -PassThru
            Info "Ninite terminato con codice $($p.ExitCode)"
            return $true
        }

        default { Avviso "strumento non riconosciuto: $($Conf.strumento)"; return $false }
    }
}

function Get-Ripresa {
    # Dal passo indicato in poi e senza SNAPSHOT: una seconda fotografia iniziale nasconderebbe l'AI tolta.
    param([string]$Da)
    '.\scripts\Prima-Installazione.ps1 -Applica -Passi ' +
        (@($Passi | Where-Object { $TUTTI.IndexOf($_.ToUpper()) -ge $TUTTI.IndexOf($Da) }) -join ',')
}

function Test-AggiornamentiInCorso {
    # Le condizioni in cui RemoveWindowsAI rinuncia uscendo con 0, cioe' come se avesse finito.
    foreach ($k in 'Component Based Servicing\RebootPending', 'WindowsUpdate\Auto Update\RebootRequired') {
        if (Test-Path "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\$k") { return $true }
    }
    try { return [bool](New-Object -ComObject Microsoft.Update.Installer).IsBusy } catch { return $false }
}

function Passo-AI {
    param([string]$Ingresso)
    Titolo 'AI - RemoveWindowsAI (passo senza ritorno)'
    Info 'Rimuove Copilot, Recall, Click to Do, i pacchetti AI anche non rimovibili,'
    Info 'le voci nel CBS store e le attivita'' pianificate; installa un pacchetto'
    Info 'fittizio perche'' Windows Update non li rimetta.'
    Avviso 'Alcuni antivirus di terze parti lo segnalano: e'' un falso positivo noto.'
    Avviso 'Si esegue con Windows PowerShell 5.1: PowerShell 7 non e'' supportato.'
    if ($OpzioniAI) { Info "opzioni: $($OpzioniAI -join ' ')" } else { Info 'nessuna opzione: parte la sua interfaccia' }

    if (Test-AggiornamentiInCorso) {
        throw "Windows Update sta lavorando o aspetta un riavvio, e RemoveWindowsAI in questo caso non fa niente. Finisci gli aggiornamenti, riavvia e riprendi con:  $(Get-Ripresa 'AI')"
    }

    if (-not (Conferma 'Eseguo RemoveWindowsAI adesso?')) { Avviso 'passo AI saltato'; return $false }

    # -backupMode lo mette sempre la catena: esporta le chiavi dei servizi che
    # cancella e crea un punto di ripristino. Costa pochi secondi, e senza di
    # esso anche la parte reversibile dello strumento non lo sarebbe piu'.
    # -Command e non -File: con -File un elenco separato da virgole arriva come una parola sola e lo strumento lo rifiuta.
    $arg = '-NoProfile -ExecutionPolicy Bypass -Command "& ''{0}'' -backupMode {1}; if ($?) {{ exit 0 }} else {{ exit 1 }}"' -f
        $Ingresso.Replace("'", "''"), ($OpzioniAI -join ' ')
    $p = Start-Process -FilePath $PS51 -ArgumentList $arg -Wait -PassThru -Verb RunAs
    Info "RemoveWindowsAI terminato con codice $($p.ExitCode)"
    if ($p.ExitCode -ne 0) {
        # Non si sa se non e' partito o se si e' fermato a meta': la catena non prosegue alla cieca.
        throw "RemoveWindowsAI uscito con codice $($p.ExitCode): puo' non essere partito, oppure aver modificato il sistema in parte. Annotalo nel changelog, riavvia e riprendi con:  $(Get-Ripresa 'AI')"
    }
    return $true
}

function Passo-Debloat {
    param([string]$Ingresso)
    Titolo 'DEBLOAT - Win11Debloat (reversibile)'
    Info 'App preinstallate, telemetria, contenuti suggeriti, barra applicazioni,'
    Info 'menu Start, Esplora file, menu contestuale.'
    Info 'L''autore documenta come tornare indietro, e quasi tutte le app si'
    Info 'reinstallano dallo Store: vedi la pagina Reverting Changes del progetto.'
    Avviso 'Alcune sue opzioni toccano Windows Update, telemetria e cifratura'
    Avviso 'automatica BitLocker: su macchina aziendale sono vietate dal paletto 4.'
    if ($OpzioniDebloat) { Info "opzioni: $($OpzioniDebloat -join ' ')" } else { Info 'nessuna opzione: parte il suo menu' }

    if (-not (Conferma 'Eseguo Win11Debloat adesso?')) { Avviso 'passo DEBLOAT saltato'; return $false }

    $arg = @('-NoProfile','-ExecutionPolicy','Bypass','-File',"`"$Ingresso`"")
    if ($OpzioniDebloat) { $arg += $OpzioniDebloat }
    $p = Start-Process -FilePath $PS51 -ArgumentList $arg -Wait -PassThru -Verb RunAs
    Info "Win11Debloat terminato con codice $($p.ExitCode)"
    if ($p.ExitCode -ne 0) {
        # Non si sa se non e' partito o se si e' fermato a meta': la catena non prosegue alla cieca.
        throw "Win11Debloat uscito con codice $($p.ExitCode): puo' non essere partito, oppure aver modificato il sistema in parte. Annotalo nel changelog, riavvia e riprendi con:  $(Get-Ripresa 'DEBLOAT')"
    }
    return $true
}

# --- snellimento -------------------------------------------------------------
# Avvii, attivita' e servizi superflui, elencati nel profilo. Si cambia solo il modo
# di avvio e si salva prima lo stato: non si disinstalla e non si cancella niente.

function Test-VoceProtetta {
    # Paletto 4: queste voci non si toccano nemmeno se il profilo le elenca. L'audio di
    # Windows serve anche a una scheda esterna, e quello integrato quando la scheda si stacca.
    # Attivita', avvii e app hanno nomi diversi dai servizi: delle attivita' conta anche la cartella.
    param([string]$Nome, [string]$Percorso)
    if ($Percorso -match ('^\\?Microsoft\\(Office|Windows\\(Windows Defender|WindowsUpdate|UpdateOrchestrator|WaaSMedic|' +
        'BitLocker|Application Experience|Customer Experience Improvement Program))(\\|$)')) { return $true }
    return $Nome -match ('^(WinDefend|WdNisSvc|MDCoreSvc|Sense|SecurityHealth.*|wscsvc|mpssvc|BFE|' +
        'wuauserv|UsoSvc|WaaSMedicSvc|BITS|DoSvc|TrustedInstaller|edgeupdate.*|MicrosoftEdge.*|OneDrive.*|ClickToRunSvc|' +
        'Windows Defender.*|(Microsoft )?Office.*|Microsoft Compatibility Appraiser.*|ProgramDataUpdater|Consolidator|UsbCeip|' +
        'Microsoft\.(MicrosoftEdge|SecHealthUI|Windows\.SecHealthUI|OneDrive|Office|MicrosoftOffice).*|' +
        'DiagTrack|BDESVC|EventLog|RpcSs|Audiosrv|AudioEndpointBuilder|DtsApo.*|RtkAud.*)$')
}

function Get-StatoServizio {
    param([string]$Nome)
    # Il nome arriva da un file e finisce in un filtro: un apice farebbe cadere la catena.
    if ($Nome -notmatch '^[\w .()$-]+$') { return $null }
    $s = Get-CimInstance Win32_Service -Filter "Name='$Nome'"
    if (-not $s) { return $null }
    $avvio = switch ($s.StartMode) { 'Auto' { 'auto' } 'Manual' { 'demand' } 'Disabled' { 'disabled' } default { $null } }
    if ($avvio -eq 'auto' -and $s.DelayedAutoStart) { $avvio = 'delayed-auto' }
    [pscustomobject]@{ avvio = $avvio; attivo = ($s.State -eq 'Running') }
}

function Set-AvvioServizio {
    # Il controllo sta qui perche' vale anche per l'annullamento, che legge un file. sc.exe
    # accetterebbe pure boot e system, con cui il PC puo' non avviarsi. Una voce protetta non si
    # spegne mai, ma si riaccende: puo' averla spenta una versione che non la conosceva.
    param([string]$Nome, [string]$Avvio)
    if (((Test-VoceProtetta $Nome) -and $Avvio -eq 'disabled') -or @('auto', 'delayed-auto', 'demand', 'disabled') -notcontains $Avvio) { return $false }
    & sc.exe config $Nome start= $Avvio | Out-Null
    return ((Get-StatoServizio $Nome).avvio -eq $Avvio)
}

function Get-Consumo {
    $o = Get-CimInstance Win32_OperatingSystem
    $p = @(Get-Process)
    [pscustomobject]@{
        quando       = (Get-Date).ToString('s')
        minutiAcceso = [int]((Get-Date) - $o.LastBootUpTime).TotalMinutes
        processi     = $p.Count
        ramLiberaMB  = [int]($o.FreePhysicalMemory / 1KB)
        impegnataMB  = [int](($o.TotalVirtualMemorySize - $o.FreeVirtualMemory) / 1KB)
        maggiori     = @($p | Group-Object Name | ForEach-Object {
            [pscustomobject]@{ nome = $_.Name; privataMB = [int](($_.Group | Measure-Object PrivateMemorySize64 -Sum).Sum / 1MB) }
        } | Sort-Object privataMB -Descending | Select-Object -First 10)
    }
}

$AVVII = 'Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run'
$APPAVVII = 'HKCU:\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData'

function Passo-Snellimento {
    param($Conf)
    Titolo 'SNELLIMENTO - avvii, attivita'' e servizi superflui (reversibile)'
    if (-not $Conf) { Avviso 'nel profilo manca la sezione snellimento: passo saltato'; return $false }

    $prima = Get-Consumo
    Info "adesso: $($prima.processi) processi, RAM libera $($prima.ramLiberaMB) MB, memoria impegnata $($prima.impegnataMB) MB"
    $stato = [ordered]@{ prima = $prima; servizi = @(); attivita = @(); avvii = @(); app = @() }

    foreach ($v in @($Conf.servizi | Where-Object { $_ })) {
        if (Test-VoceProtetta $v.nome) { Avviso "$($v.nome): voce protetta, non si tocca"; continue }
        $ora = Get-StatoServizio $v.nome
        if (-not $ora) { Info "$($v.nome): non presente"; continue }
        if (@('demand', 'disabled') -notcontains $v.avvio) { Avviso "$($v.nome): avvio '$($v.avvio)' non ammesso, saltato"; continue }
        if (-not $ora.avvio) { Avviso "$($v.nome): modo di avvio non riconosciuto, saltato"; continue }
        if ($ora.avvio -eq $v.avvio) { Info "$($v.nome): niente da cambiare"; continue }
        Info "servizio $($v.nome): $($ora.avvio) -> $($v.avvio). $($v.motivo)"
        $stato.servizi += [pscustomobject]@{ nome = $v.nome; avvio = $ora.avvio; attivo = $ora.attivo; nuovo = $v.avvio }
    }
    foreach ($v in @($Conf.attivita | Where-Object { $_ })) {
        $t = Get-ScheduledTask -TaskPath $v.percorso -TaskName $v.nome -ErrorAction SilentlyContinue
        if (Test-VoceProtetta $v.nome $v.percorso) { Avviso "$($v.nome): voce protetta, non si tocca"; continue }
        if (-not $t -or $t.State -eq 'Disabled') { continue }
        Info "attivita' $($v.percorso)$($v.nome): spenta. $($v.motivo)"
        $stato.attivita += [pscustomobject]@{ percorso = $v.percorso; nome = $v.nome }
    }
    foreach ($v in @($Conf.avvii | Where-Object { $_ })) {
        if (Test-VoceProtetta $v.nome) { Avviso "$($v.nome): voce protetta, non si tocca"; continue }
        foreach ($radice in 'HKCU:', 'HKLM:') {
            $run = Get-ItemProperty "$radice\Software\Microsoft\Windows\CurrentVersion\Run" -ErrorAction SilentlyContinue
            if (-not $run -or -not $run.PSObject.Properties[$v.nome]) { continue }
            $k = "$radice\$AVVII"
            $a = Get-ItemProperty $k -ErrorAction SilentlyContinue
            $byte = if ($a -and $a.PSObject.Properties[$v.nome]) { @($a.($v.nome)) } else { $null }
            if ($byte -and ($byte[0] % 2)) { continue }
            Info "avvio automatico $($v.nome): spento. $($v.motivo)"
            $stato.avvii += [pscustomobject]@{ chiave = $k; nome = $v.nome; byte = $byte }
        }
    }
    foreach ($v in @($Conf.app | Where-Object { $_ })) {
        if ("$($v.famiglia)$($v.attivita)" -notmatch '^[\w.-]+$') { Avviso "app '$($v.famiglia)': nome non valido, saltata"; continue }
        if (Test-VoceProtetta $v.famiglia) { Avviso "$($v.famiglia): voce protetta, non si tocca"; continue }
        $k = "$APPAVVII\$($v.famiglia)\$($v.attivita)"
        $x = Get-ItemProperty $k -ErrorAction SilentlyContinue
        if (-not $x -or $x.State -ne 2) { continue }
        Info "avvio dell'app $($v.famiglia): spento. $($v.motivo)"
        $stato.app += [pscustomobject]@{ chiave = $k; valore = 2 }
    }

    $n = $stato.servizi.Count + $stato.attivita.Count + $stato.avvii.Count + $stato.app.Count
    if ($n -eq 0) { Ok 'gia'' snello: niente da cambiare'; return $false }
    if (-not (Conferma "Applico queste $n modifiche?")) { Avviso 'passo SNELLIMENTO saltato'; return $false }

    # Lo stato si scrive prima di toccare: se la corsa cade a meta' si puo' annullare lo stesso.
    $dir = Join-Path $env:ProgramData 'WindowsStatus\snellimento'
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
    $file = Join-Path $dir ('stato-{0}.json' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    $stato | ConvertTo-Json -Depth 6 | Set-Content $file -Encoding UTF8

    $falliti = @()
    foreach ($v in $stato.servizi) {
        if (-not (Set-AvvioServizio $v.nome $v.nuovo)) { $falliti += $v.nome; continue }
        if ($v.nuovo -eq 'disabled' -and $v.attivo) {
            try { Stop-Service $v.nome -Force -ErrorAction Stop -WarningAction SilentlyContinue }
            catch { Info "$($v.nome): si fermera' al riavvio" }
        }
    }
    foreach ($v in $stato.attivita) {
        try { Disable-ScheduledTask -TaskPath $v.percorso -TaskName $v.nome -ErrorAction Stop | Out-Null } catch { $falliti += $v.nome }
    }
    foreach ($v in $stato.avvii) {
        try {
            if (-not (Test-Path $v.chiave)) { New-Item $v.chiave -Force -ErrorAction Stop | Out-Null }
            Set-ItemProperty $v.chiave -Name $v.nome -Type Binary -Value ([byte[]](3,0,0,0,0,0,0,0,0,0,0,0)) -ErrorAction Stop
        } catch { $falliti += $v.nome }
    }
    foreach ($v in $stato.app) {
        try { Set-ItemProperty $v.chiave -Name State -Type DWord -Value 1 -ErrorAction Stop } catch { $falliti += $v.chiave }
    }
    if ($falliti) { Avviso "non riuscite: $($falliti -join ', ')" }
    Ok "$($n - $falliti.Count) modifiche su $n applicate"
    Info "per tornare indietro: -Applica -AnnullaSnellimento '$file'"
    return $true
}

function Annulla-Snellimento {
    param([string]$File)
    Titolo 'ANNULLA SNELLIMENTO'
    $stato = Get-Content $File -Raw -Encoding UTF8 | ConvertFrom-Json
    if (-not (Conferma 'Rimetto servizi, attivita'' e avvii com''erano?')) { return }
    $falliti = @()
    foreach ($v in $stato.servizi) {
        if (-not (Set-AvvioServizio $v.nome $v.avvio)) { $falliti += $v.nome; continue }
        if ($v.attivo) { Start-Service $v.nome -ErrorAction SilentlyContinue }
    }
    foreach ($v in $stato.attivita) {
        try { Enable-ScheduledTask -TaskPath $v.percorso -TaskName $v.nome -ErrorAction Stop | Out-Null } catch { $falliti += $v.nome }
    }
    foreach ($v in $stato.avvii) {
        try {
            if (@("HKCU:\$AVVII", "HKLM:\$AVVII") -notcontains $v.chiave) { throw 'chiave non ammessa' }
            if ($v.byte) { Set-ItemProperty $v.chiave -Name $v.nome -Type Binary -Value ([byte[]]$v.byte) -ErrorAction Stop }
            elseif ((Get-Item $v.chiave).Property -contains $v.nome) { Remove-ItemProperty $v.chiave -Name $v.nome -ErrorAction Stop }
        } catch { $falliti += $v.nome }
    }
    foreach ($v in $stato.app) {
        try {
            if (-not $v.chiave.StartsWith("$APPAVVII\") -or $v.chiave.Contains('..')) { throw 'chiave non ammessa' }
            Set-ItemProperty $v.chiave -Name State -Type DWord -Value $v.valore -ErrorAction Stop
        } catch { $falliti += $v.chiave }
    }
    if ($falliti) { Avviso "non riuscite: $($falliti -join ', ')" } else { Ok 'tutto com''era prima' }
}

function Passo-Supporti {
    param($Conf)
    Titolo 'SUPPORTI - lettera fissa ai dischi esterni'
    Info 'Gli script di backup cercano il disco per lettera: su un PC nuovo Windows'
    Info 'gli darebbe la prima libera. Si assegna una volta, poi Windows la ricorda.'
    $voci = @($Conf)
    if ($voci.Count -eq 0 -or -not $voci[0]) {
        Info 'profilo: nessuna voce in supporti, passo saltato'
        return $false
    }
    $script = Join-Path $PSScriptRoot 'Imposta-LetteraSupporto.ps1'
    $fatti = 0
    foreach ($v in $voci) {
        Write-Host ''
        $base = @{ Modello = $v.modello; Lettera = $v.lettera; Nome = $v.nome }
        if ($v.seriale) { $base.Seriale = $v.seriale }
        $prova = & $script @base
        if ($prova.Esito -ne 'anteprima') { continue }
        if (-not (Conferma "Assegno $($v.lettera): a $($v.nome)?")) { Avviso "$($v.nome): saltato"; continue }
        $r = & $script @base -Applica
        if ($r.Esito -eq 'fatto') { $fatti++ }
    }
    if ($voci | Where-Object { $_ }) {
        Info 'Un disco non collegato adesso si sistema dopo: collegalo e rilancia'
        Info '  .\scripts\Prima-Installazione.ps1 -Applica -Passi SUPPORTI -SenzaSnapshot'
    }
    return ($fatti -gt 0)
}

function Passo-Monitoraggio {
    param($T, $Conf)
    Titolo "MONITORAGGIO - windows_exporter"
    Info "Undici megabyte, un servizio, nessuna interfaccia e nessun account:"
    Info "espone le metriche della macchina su http://localhost:9182/metrics e"
    Info "si ferma li'. A guardarle ci pensa la macchina CENTRALE, con Prometheus"
    Info "e Grafana OSS. Tutto aperto, tutto locale: niente cloud, niente token,"
    Info "nessun limite di nodi. Vedi docs/17."
    Write-Host ""

    if (-not $Conf -or -not $Conf.installa) {
        Info "profilo: monitoraggio.installa = false, passo saltato"
        Info "  si accende in profilo.json, indicando anche quale macchina"
        Info "  centrale potra' interrogare la porta"
        return $false
    }

    $ingresso = Scarica-Strumento $T
    $porta = if ($Conf.porta) { $Conf.porta } else { 9182 }
    $coll  = if ($Conf.collettori) { $Conf.collettori } else { "cpu,cs,logical_disk,memory,net,os,service,system,process" }

    Info "porta       : $porta"
    Info "collettori  : $coll"
    if ($Conf.centrale) { Info "centrale    : $($Conf.centrale) (solo questa potra' interrogare)" }
    else { Avviso "nessuna macchina centrale indicata: la porta restera' chiusa verso la rete" }

    if (-not (Conferma "Installo windows_exporter?")) { Avviso "passo saltato"; return $false }

    # Niente ADDLOCAL=FirewallException: quella apre la porta a tutta la rete.
    # La regola la scriviamo noi, stretta sulla sola macchina centrale.
    $arg = @("/qn","/i","`"$ingresso`"","ENABLED_COLLECTORS=$coll","LISTEN_PORT=$porta")
    $p = Start-Process -FilePath "msiexec.exe" -ArgumentList $arg -Wait -PassThru
    Info "msiexec terminato con codice $($p.ExitCode)"
    if ($p.ExitCode -ne 0) { Avviso "installazione non riuscita: vedi il registro eventi di Windows Installer"; return $true }

    $svc = Get-Service -Name "windows_exporter" -ErrorAction SilentlyContinue
    if ($svc) { Ok "servizio windows_exporter presente, stato $($svc.Status)" }
    else { Avviso "servizio non trovato dopo l'installazione" }

    try {
        $r = Invoke-WebRequest -Uri "http://localhost:$porta/metrics" -UseBasicParsing -TimeoutSec 10
        $n = ($r.Content -split "`n" | Where-Object { $_ -and $_[0] -ne "#" }).Count
        Ok "l'agente risponde: $n metriche esposte"
    } catch { Avviso "l'agente non risponde ancora su localhost:$porta ($($_.Exception.Message))" }

    if ($Conf.centrale) {
        if (Conferma "Apro la porta $porta SOLO verso $($Conf.centrale)?") {
            try {
                New-NetFirewallRule -DisplayName "windows-status: windows_exporter da macchina centrale" `
                    -Direction Inbound -LocalPort $porta -Protocol TCP -Action Allow `
                    -RemoteAddress $Conf.centrale -Profile Any | Out-Null
                Ok "regola firewall creata, ristretta a $($Conf.centrale)"
            } catch { Avviso "regola firewall non creata: $($_.Exception.Message)" }
        }
    }
    return $true
}

function Passo-Log {
    param($T, $Conf)
    Titolo "LOG - Grafana Alloy"
    Info "Fa con i log quello che windows_exporter fa con le metriche: legge il"
    Info "registro eventi di Windows e lo spinge a Loki sulla macchina centrale."
    Info "Spinge lui, quindi su questo PC NON si apre nessuna porta in ingresso."
    Write-Host ""

    if (-not $Conf -or -not $Conf.installa) {
        Info "profilo: log.installa = false, passo saltato"
        return $false
    }
    if (-not $Conf.loki) {
        Avviso "profilo senza indirizzo di Loki: Alloy non saprebbe dove mandare i log"
        return $false
    }

    $registri = if ($Conf.registri) { @($Conf.registri) } else { @("System","Application") }
    $etichetta = if ($Conf.etichetta) { $Conf.etichetta } else { $env:COMPUTERNAME }
    $url = "http://$($Conf.loki):3100/loki/api/v1/push"

    Info "Loki        : $url"
    Info "etichetta   : $etichetta"
    Info "registri    : $($registri -join ", ")"
    if ($registri -contains "Security") {
        Avviso "il registro Security e' voluminoso e contiene chi accede a cosa:"
        Avviso "assicurati che sia una scelta e non una svista."
    }

    if (-not (Conferma "Installo Alloy e gli faccio spingere questi registri?")) { Avviso "passo saltato"; return $false }

    $ingresso = Scarica-Strumento $T

    # Configurazione in sintassi Alloy. Le etichette stanno sulle sorgenti e non
    # su loki.write: un'etichetta per sorgente si legge meglio in Grafana.
    $blocchi = foreach ($r in $registri) {
        $id = ($r -replace "[^A-Za-z0-9]", "").ToLower()
        @"

loki.source.windowsevent "$id" {
  eventlog_name          = "$r"
  use_incoming_timestamp = true
  labels                 = { host = "$etichetta", registro = "$r", sistema = "windows" }
  forward_to             = [loki.write.centrale.receiver]
}
"@
    }

    $config = @"
// config.alloy - generato da windows-status\scripts\Prima-Installazione.ps1
// $(Get-Date -Format "yyyy-MM-dd HH:mm")
//
// Alloy legge il registro eventi e spinge a Loki. Nessuna porta in ingresso.
// Rigenerarlo: ripetere il passo LOG della catena.

loki.write "centrale" {
  endpoint {
    url = "$url"
  }
}
$($blocchi -join "")
"@

    $cartellaConf = Join-Path $env:ProgramData "windows-status"
    if (-not (Test-Path $cartellaConf)) { New-Item -ItemType Directory -Path $cartellaConf -Force | Out-Null }
    $fileConf = Join-Path $cartellaConf "config.alloy"
    $config | Set-Content $fileConf -Encoding UTF8
    Ok "configurazione scritta in $fileConf"

    # /DISABLEREPORTING=yes non e' un di piu': per default Alloy manda dati
    # d'uso a Grafana Labs, e la regola di questo monitoraggio e' che non esca
    # niente dalla rete.
    $arg = @("/S", "/CONFIG=$fileConf", "/DISABLEREPORTING=yes")
    $p = Start-Process -FilePath $ingresso -ArgumentList $arg -Wait -PassThru
    Info "installatore terminato con codice $($p.ExitCode)"

    $svc = Get-Service -Name "Alloy" -ErrorAction SilentlyContinue
    if (-not $svc) { $svc = Get-Service -ErrorAction SilentlyContinue | Where-Object { $_.Name -like "*lloy*" } | Select-Object -First 1 }
    if ($svc) { Ok "servizio $($svc.Name) presente, stato $($svc.Status)" }
    else { Avviso "servizio Alloy non trovato dopo l'installazione" }

    Info "Da verificare sulla macchina centrale: in Grafana, Explore sulla fonte"
    Info ("dati Loki, query  {host=" + [char]34 + $etichetta + [char]34 + "}  deve mostrare gli eventi.")
    return $true
}

function Passo-Controllo {
    Titolo 'CONTROLLO - cosa e'' rimasto'
    $trovati = @()

    $appx = @(Get-AppxPackage -AllUsers -ErrorAction SilentlyContinue |
              Where-Object { $_.Name -match 'Copilot|Recall|AIX|AppChat|WindowsWorkload|ClickToDo' })
    if ($appx.Count -gt 0) {
        Avviso "pacchetti AI ancora presenti: $($appx.Count)"
        $appx | Select-Object -First 10 | ForEach-Object { Info "    $($_.Name)" }
        $trovati += 'appx'
    } else { Ok 'nessun pacchetto AI fra quelli cercati' }

    $svc = Get-Service -Name 'WSAIFabricSvc' -ErrorAction SilentlyContinue
    if ($svc) {
        Avviso "servizio WSAIFabricSvc presente, stato $($svc.Status), avvio $($svc.StartType)"
        $trovati += 'servizio'
    } else { Ok 'servizio WSAIFabricSvc assente' }

    $task = @(Get-ScheduledTask -ErrorAction SilentlyContinue |
              Where-Object { $_.TaskName -match 'Recall|Copilot|AI' })
    if ($task.Count -gt 0) {
        Avviso "attivita' pianificate AI: $($task.Count)"
        $trovati += 'attivita'
    } else { Ok 'nessuna attivita'' pianificata AI fra quelle cercate' }

    $feat = Get-WindowsOptionalFeature -Online -FeatureName 'Recall' -ErrorAction SilentlyContinue
    if ($feat) { Info "funzionalita' Recall: $($feat.State)" }

    Write-Host ''
    if ($trovati.Count -eq 0) { Ok 'controllo pulito' }
    else { Avviso "resta qualcosa ($($trovati -join ', ')): vedi docs/16 sezione sui residui" }

    $c = Join-Path $PSScriptRoot 'Compare-Snapshot.ps1'
    if (Test-Path $c) {
        Info 'confronto fra le due fotografie piu'' recenti'
        & $PS51 -NoProfile -ExecutionPolicy Bypass -File $c
    } else { Avviso 'Compare-Snapshot.ps1 non trovato: confronto saltato' }
}

# --- esecuzione --------------------------------------------------------------

$S = Stato-Macchina
$Strumenti = @(Leggi-Manifesto | Where-Object {
    $_.piattaforma -eq 'windows' -and $_.ruolo -ne 'centrale'
})
$Prof = Leggi-Profilo

# Il profilo decide le opzioni solo dove non le ha gia' decise la riga di
# comando: un parametro scritto a mano vince sempre su un file.
if ($Prof) {
    if (-not $OpzioniAI      -and $Prof.ai.opzioni)      { $OpzioniAI      = @($Prof.ai.opzioni) }
    if (-not $OpzioniDebloat -and $Prof.debloat.opzioni) { $OpzioniDebloat = @($Prof.debloat.opzioni) }
}

if ($Controlla) { Passo-Controllo; return }

if (-not $Applica -and -not $Scarica) { Mostra-Piano $S $Strumenti; return }

if ($Scarica -and -not $Applica) {
    Titolo 'SCARICAMENTO E VERIFICA'
    foreach ($t in $Strumenti) { Scarica-Strumento $t | Out-Null }
    Write-Host ''
    Ok "strumenti pronti e verificati in $Cartella"
    Info 'Nessuna modifica al sistema. Per agire: -Applica'
    return
}

# --- da qui in poi si modifica il sistema ---

Mostra-Piano $S $Strumenti

if (-not $S.Amministratore) { throw 'Servono privilegi di amministratore.' }

if (($S.Aziendale -or $S.Mdm) -and -not $ForzaAziendale) {
    throw ('Macchina aziendale (dominio, tenant o MDM). Il paletto 4 del progetto ' +
           'vieta di toccare Windows Update, Defender, telemetria e affini senza ordine ' +
           'esplicito. Se l''ordine c''e'', ripeti con -ForzaAziendale.')
}
if ($S.Aziendale -or $S.Mdm) { Avviso 'macchina aziendale, si procede per decisione esplicita (-ForzaAziendale)' }

if (-not (Conferma 'Confermi di voler iniziare la catena su QUESTA macchina?')) {
    Info 'niente fatto'
    return
}

if ($AnnullaSnellimento) { Annulla-Snellimento $AnnullaSnellimento; return }

$eseguiti = @()

if ($Passi -contains 'SNAPSHOT' -and -not $SenzaSnapshot) {
    Titolo 'SNAPSHOT - fotografia prima di toccare'
    Passo-Snapshot 'iniziale'
    $eseguiti += 'snapshot iniziale'
}

if ($Passi -contains 'PARACADUTE') { Passo-Paracadute; $eseguiti += 'paracadute' }

if ($Passi -contains 'APPLICATIVI') {
    $conf = if ($Prof) { $Prof.applicativi } else { $null }
    if (Passo-Applicativi $conf) { $eseguiti += "applicativi ($($conf.strumento))" }
}

if ($Passi -contains 'AI') {
    $ing = Scarica-Strumento ($Strumenti | Where-Object { $_.nome -eq 'RemoveWindowsAI' })
    if (Passo-AI $ing) {
        $eseguiti += 'RemoveWindowsAI'
        Write-Host ''
        Avviso 'RIAVVIO NECESSARIO prima di proseguire.'
        Info   'Questo script non riavvia mai da se''. Riavvia quando ti e'' comodo e'
        # Tutto cio' che segue, e niente di gia' fatto: una seconda fotografia iniziale nasconderebbe l'AI tolta.
        $dopo  = @($Passi | Where-Object { $TUTTI.IndexOf($_.ToUpper()) -gt $TUTTI.IndexOf('AI') })
        if (-not $dopo) { Info 'poi non resta nessun passo fra quelli chiesti'; return }
        Info   "poi riprendi con:  .\scripts\Prima-Installazione.ps1 -Applica -Passi $($dopo -join ',')"
        if ($dopo.Count -eq $TUTTI.Count - $TUTTI.IndexOf('AI') - 1) { Info 'oppure con la voce 9b di Avvia.ps1, che fa lo stesso' }
        if (-not (Conferma 'Hai gia'' riavviato e vuoi proseguire adesso lo stesso?')) {
            Info 'catena sospesa al punto giusto'
            return
        }
    }
}

if ($Passi -contains 'DEBLOAT') {
    $ing = Scarica-Strumento ($Strumenti | Where-Object { $_.nome -eq 'Win11Debloat' })
    if (Passo-Debloat $ing) {
        $eseguiti += 'Win11Debloat'
        Avviso 'Un riavvio rende effettive tutte le modifiche di interfaccia.'
    }
}

if ($Passi -contains 'SNELLIMENTO') {
    $conf = if ($Prof) { $Prof.snellimento } else { $null }
    if (Passo-Snellimento $conf) {
        $eseguiti += 'snellimento'
        Avviso 'Un riavvio rende effettive tutte le modifiche.'
    }
}

if ($Passi -contains 'MONITORAGGIO') {
    $conf = if ($Prof) { $Prof.monitoraggio } else { $null }
    if (Passo-Monitoraggio ($Strumenti | Where-Object { $_.nome -eq 'windows_exporter' }) $conf) {
        $eseguiti += 'windows_exporter'
    }
}

if ($Passi -contains 'LOG') {
    $conf = if ($Prof) { $Prof.log } else { $null }
    if (Passo-Log ($Strumenti | Where-Object { $_.nome -eq 'Grafana Alloy' }) $conf) {
        $eseguiti += 'Grafana Alloy'
    }
}

if ($Passi -contains 'SUPPORTI') {
    $conf = if ($Prof) { $Prof.supporti } else { $null }
    if (Passo-Supporti $conf) { $eseguiti += 'lettere dei dischi esterni' }
}

if ($Passi -contains 'CONTROLLO') {
    if (-not $SenzaSnapshot) { Passo-Snapshot 'finale'; $eseguiti += 'snapshot finale' }
    Passo-Controllo
}

Titolo 'FATTO'
Info "passi eseguiti: $($eseguiti -join ', ')"
Write-Host ''
Write-Host '  Riga da incollare nel changelog della mappa (paletto 6):' -ForegroundColor Cyan
Write-Host ("  | {0} | Prima installazione: {1} | PC nuovo, riduzione AI e debloating | Immagine di sistema; Win11Debloat reversibile, RemoveWindowsAI no |" -f
            (Get-Date -Format 'yyyy-MM-dd'), ($eseguiti -join ' + '))
