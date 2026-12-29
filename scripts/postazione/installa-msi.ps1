# installa-msi.ps1 - lo lancia postazione.py, non si usa a mano. Vedi docs\22.
# Legge elenco.json in -Cartella. Con -Firme scrive firme.json; altrimenti chiede i privilegi
# una volta sola per tutti gli installatori e scrive esito.json. Esce 5 se i privilegi mancano.
param([Parameter(Mandatory = $true)][string]$Cartella, [switch]$Firme, [switch]$Elevato)
$ErrorActionPreference = 'Stop'
if (-not $Firme -and -not $Elevato) {
    $argomenti = '-NoProfile -ExecutionPolicy Bypass -File "{0}" -Cartella "{1}" -Elevato' -f $PSCommandPath, $Cartella
    try { $p = Start-Process powershell.exe -Verb RunAs -Wait -PassThru -ArgumentList $argomenti } catch { exit 5 }
    exit $p.ExitCode
}
$voci = Get-Content -LiteralPath (Join-Path $Cartella 'elenco.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$esito = [ordered]@{}
$nome = if ($Firme) { 'firme.json' } else { 'esito.json' }
foreach ($m in $voci) {
    $file = Join-Path $Cartella $m.nome
    # Un file sparito, per esempio tolto dall'antivirus, non ferma gli altri.
    try {
        if ($Firme) { $esito[$m.nome] = "$((Get-AuthenticodeSignature -LiteralPath $file).Status)" }
        # Qui si gira con i privilegi: un file cambiato dopo il controllo di postazione.py non passa.
        elseif ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $m.sha256) { $esito[$m.nome] = 'impronta diversa' }
        else {
            Write-Host "Installo $($m.nome)"
            # ALLUSERS=1: senza, gli MSI recenti vanno nella cartella dell'utente e non in Program Files.
            $p = Start-Process msiexec.exe -Wait -PassThru -ArgumentList ('/i "{0}" ALLUSERS=1 /qn /norestart /l*v "{0}.log"' -f $file)
            $esito[$m.nome] = $p.ExitCode
        }
    } catch { $esito[$m.nome] = "errore: $($_.Exception.Message)" }
    # A ogni giro: se la finestra si chiude a meta', gli esiti gia' avuti restano.
    $esito | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $Cartella $nome) -Encoding UTF8
}
exit 0
