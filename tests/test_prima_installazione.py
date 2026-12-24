"""Funzioni della catena di prima installazione, provate senza toccare il sistema."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/Prima-Installazione.ps1'
FUNZIONI = ('Test-RegistrazioneMdm', 'Test-EdizioneHome', 'Get-UltimoPunto', 'New-PuntoRipristino')

# Si caricano le sole funzioni dall'albero sintattico: lo script intero non parte mai.
PROVA = r"""
$ErrorActionPreference = 'Stop'
$errori = $null
$albero = [Management.Automation.Language.Parser]::ParseFile('@SCRIPT@', [ref]$null, [ref]$errori)
if ($errori) { throw "sintassi: $($errori[0].Message)" }
foreach ($n in @(@NOMI@)) {
    $f = $albero.Find({ param($x) $x -is [Management.Automation.Language.FunctionDefinitionAst] -and $x.Name -eq $n }, $true)
    if (-not $f) { throw "manca $n" }
    . ([scriptblock]::Create($f.Extent.Text))
}
$script:punti = @()
$script:salta = $false
function Get-ComputerRestorePoint { param($ErrorAction) $script:punti }
function Checkpoint-Computer {
    [CmdletBinding()] param($Description, $RestorePointType)
    if ($script:salta) { Write-Warning 'limite di 24 ore'; return }
    $script:punti += [pscustomobject]@{ SequenceNumber = $script:punti.Count + 1 }
}
function Mdm($h) { Test-RegistrazioneMdm ([pscustomobject]$h) }
$r = [ordered]@{
    interna = Mdm @{ EnrollmentState = 1; EnrollmentType = 1 }
    autorita = Mdm @{ EnrollmentState = 1; ProviderID = 'Local Authority' }
    vuota = Mdm @{ EnrollmentType = 1 }
    intune = Mdm @{ EnrollmentState = 1; ProviderID = 'MS DM Server'; UPN = 'utente-di-prova' }
    fornitore = Mdm @{ EnrollmentState = 1; ProviderID = 'Altro MDM' }
    indirizzo = Mdm @{ EnrollmentState = 1; DiscoveryServiceFullURL = 'https://example.invalid' }
    spenta = Mdm @{ EnrollmentState = 0; ProviderID = 'MS DM Server' }
    core = Test-EdizioneHome 'Core'
    coreLingua = Test-EdizioneHome 'CoreSingleLanguage'
    pro = Test-EdizioneHome 'Professional'
    ltsc = Test-EdizioneHome 'EnterpriseS'
    creato = New-PuntoRipristino
}
$script:salta = $true
$r.saltato = New-PuntoRipristino
$r | ConvertTo-Json -Compress
"""


@unittest.skipUnless(sys.platform == 'win32', 'richiede Windows PowerShell')
class CatenaTests(unittest.TestCase):
    def test_funzioni(self):
        codice = PROVA.replace('@SCRIPT@', str(SCRIPT).replace("'", "''")).replace(
            '@NOMI@', ','.join(f"'{n}'" for n in FUNZIONI))
        r = subprocess.run(['powershell', '-NoProfile', '-Command', '-'], input=codice + '\n',
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertTrue(r.stdout.strip().startswith('{'), r.stdout + r.stderr)
        esito = json.loads(r.stdout.strip().splitlines()[-1])
        veri = {k for k, v in esito.items() if v is True}
        self.assertEqual(veri, {'intune', 'fornitore', 'indirizzo', 'core', 'coreLingua', 'creato'}, esito)


if __name__ == '__main__':
    unittest.main()
