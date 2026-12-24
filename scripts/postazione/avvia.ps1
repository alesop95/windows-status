# avvia.ps1 - prepara un PC Windows e avvia postazione.py. Vedi docs\22.
#   powershell -ExecutionPolicy Bypass -File .\avvia.ps1            installa
#   powershell -ExecutionPolicy Bypass -File .\avvia.ps1 verifica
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
if ($Argomenti[0] -eq 'installa') {
    $mancano = @()
    if (-not (Test-Python)) { $mancano += 'Python.Python.3.13' }
    foreach ($c in @(@('git.exe', 'Git.Git'), @('node.exe', 'OpenJS.NodeJS.LTS'),
                     @('code.cmd', 'Microsoft.VisualStudioCode'), @('gh.exe', 'GitHub.cli'),
                     @('wt.exe', 'Microsoft.WindowsTerminal'))) {
        if (-not (Get-Command $c[0] -ErrorAction SilentlyContinue)) { $mancano += $c[1] }
    }
    if ($mancano.Count -gt 0) {
        Write-Host "Mancano: $($mancano -join ', ')"
        if ((Read-Host 'Digita SI per installarli con winget') -ne 'SI') { throw 'Fermato: servono per proseguire.' }
        foreach ($id in $mancano) {
            & winget install --id $id --exact --source winget --accept-package-agreements --accept-source-agreements
            if ($LASTEXITCODE -ne 0) { Write-Host "ATTENZIONE: $id, winget ha restituito $LASTEXITCODE" -ForegroundColor Yellow }
        }
        Update-Percorso
    }
    # Il profilo di PowerShell contiene i comandi brevi: senza questa politica non si carica.
    if ("$(Get-ExecutionPolicy -Scope CurrentUser)" -in @('Undefined', 'Restricted', 'AllSigned')) {
        if ((Read-Host 'Digita SI per consentire gli script locali al tuo utente (RemoteSigned)') -eq 'SI') {
            try { Set-ExecutionPolicy -Scope CurrentUser RemoteSigned -Force } catch { Write-Host $_.Exception.Message }
        }
    }
}
if (-not (Test-Python)) { throw 'Python 3.11 o successivo non trovato: chiudi il terminale, riaprilo e rilancia.' }
$ErrorActionPreference = 'Continue'
& python.exe -X utf8 -B (Join-Path $PSScriptRoot 'postazione.py') @Argomenti
exit $LASTEXITCODE
