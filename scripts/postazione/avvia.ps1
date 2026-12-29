# avvia.ps1 - prepara un PC Windows e avvia postazione.py. Vedi docs\22.
#   powershell -ExecutionPolicy Bypass -File .\avvia.ps1            installa
#   powershell -ExecutionPolicy Bypass -File .\avvia.ps1 programmi  solo i programmi, anche senza kit
#   powershell -ExecutionPolicy Bypass -File .\avvia.ps1 documenti  caratteri e applicazioni Craft, anche senza kit
#   powershell -ExecutionPolicy Bypass -File .\avvia.ps1 verifica   anche senza kit
# Si lancia da un terminale NORMALE: winget chiede l'elevazione quando serve.
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Argomenti)
$ErrorActionPreference = 'Stop'
if (-not $Argomenti) { $Argomenti = @('installa') }

function Update-Percorso {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
                [Environment]::GetEnvironmentVariable('Path', 'User')
}
function Test-Python {
    # Lo stub dello Store si chiama python.exe ma non e' Python: si prova a eseguirlo.
    if (-not (Get-Command python.exe -ErrorAction SilentlyContinue)) { return $false }
    $ErrorActionPreference = 'Continue'
    & python.exe -c 'import sys; sys.exit(sys.version_info < (3, 11))' | Out-Null
    return ($LASTEXITCODE -eq 0)
}
function Get-Mancanti {
    $elenco = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'programmi.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($p in $elenco.base) {
        $presente = if ($p.comando -eq 'python') { Test-Python } else { [bool](Get-Command $p.comando -CommandType Application -ErrorAction SilentlyContinue) }
        if (-not $presente) { $p.winget }
    }
}
if ($Argomenti[0] -in 'installa', 'programmi') {
    Update-Percorso
    $mancano = @(Get-Mancanti)
    if ($mancano.Count -gt 0) {
        Write-Host "Mancano: $($mancano -join ', ')"
        if ((Read-Host 'Digita SI per installarli con winget') -ne 'SI') { throw 'Fermato: servono per proseguire.' }
        foreach ($id in $mancano) {
            & winget install --id $id --exact --source winget --accept-package-agreements --accept-source-agreements
            if ($LASTEXITCODE -ne 0) { Write-Host "ATTENZIONE: $id, winget ha restituito $LASTEXITCODE" -ForegroundColor Yellow }
        }
        Update-Percorso
        $restano = @(Get-Mancanti)
        if ($restano.Count -gt 0) { Write-Host "NON INSTALLATI: $($restano -join ', ')" -ForegroundColor Red }
    }
    $pacchetti = $true
    if ($Argomenti[0] -eq 'programmi') { $Argomenti = @('verifica') }
    # Il profilo di PowerShell contiene i comandi brevi: senza questa politica non si carica.
    if ("$(Get-ExecutionPolicy -Scope CurrentUser)" -in @('Undefined', 'Restricted', 'AllSigned')) {
        if ((Read-Host 'Digita SI per consentire gli script locali al tuo utente (RemoteSigned)') -eq 'SI') {
            try { Set-ExecutionPolicy -Scope CurrentUser RemoteSigned -Force } catch { Write-Host $_.Exception.Message }
        }
    }
}
if (-not (Test-Python)) {
    throw "Python 3.11 o successivo non trovato. Mancano: $(@(Get-Mancanti) -join ', '). Si installano con: avvia.ps1 programmi. Se li hai appena installati, riapri il terminale."
}
$ErrorActionPreference = 'Continue'
if ($pacchetti) { & python.exe -X utf8 -B (Join-Path $PSScriptRoot 'postazione.py') pacchetti }
& python.exe -X utf8 -B (Join-Path $PSScriptRoot 'postazione.py') @Argomenti
exit $LASTEXITCODE
