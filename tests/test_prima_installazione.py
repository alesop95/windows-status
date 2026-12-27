"""Funzioni della catena di prima installazione, provate senza toccare il sistema."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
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


SCARICO = r"""
$ErrorActionPreference = 'Stop'
$albero = [Management.Automation.Language.Parser]::ParseFile('@SCRIPT@', [ref]$null, [ref]$null)
$f = $albero.Find({ param($x) $x -is [Management.Automation.Language.FunctionDefinitionAst] -and $x.Name -eq 'Scarica-Strumento' }, $true)
. ([scriptblock]::Create($f.Extent.Text))
function Info($m) { }
function Ok($m) { }
function Stop_($m) { }
$Cartella = '@CARTELLA@'
$T = [pscustomobject]@{ nome = 'Finto'; tipo = 'git'; repo = '@REPO@'; commit = '@COMMIT@'; ingresso = 'a.ps1'; sha256 = '@SHA@' }
try { $null = Scarica-Strumento $T; 'accettato' } catch { "rifiutato: $($_.Exception.Message)" }
"""


SNELLO = r"""
$ErrorActionPreference = 'Stop'
$albero = [Management.Automation.Language.Parser]::ParseFile('@SCRIPT@', [ref]$null, [ref]$null)
foreach ($n in 'Test-VoceProtetta', 'Get-StatoServizio', 'Set-AvvioServizio', 'Passo-Snellimento', 'Annulla-Snellimento') {
    $f = $albero.Find({ param($x) $x -is [Management.Automation.Language.FunctionDefinitionAst] -and $x.Name -eq $n }, $true)
    . ([scriptblock]::Create($f.Extent.Text))
}
$env:ProgramData = '@CARTELLA@'
$script:si = $true
$script:sistema = @{ Superfluo = 'delayed-auto'; WinDefend = 'auto'; Audiosrv = 'auto'; DtsApo4Service = 'auto'; Fermo = 'disabled'; Ostinato = 'auto' }
$script:registro = @()
function Titolo($m) { }
function Info($m) { }
function Ok($m) { }
function Avviso($m) { $script:registro += $m }
function Conferma($m) { $script:si }
function Get-Consumo { [pscustomobject]@{ processi = 1; ramLiberaMB = 1; impegnataMB = 1 } }
$modi = @{ auto = 'Auto'; 'delayed-auto' = 'Auto'; demand = 'Manual'; disabled = 'Disabled' }
function Get-CimInstance($Classe, $Filter) {
    $n = $Filter -replace "^Name='(.*)'$", '$1'; $a = $script:sistema[$n]
    if ($a) { [pscustomobject]@{ StartMode = $modi[$a]; DelayedAutoStart = ($a -eq 'delayed-auto'); State = 'Running' } }
}
function sc.exe($verbo, $n, $campo, $a) { if ($n -ne 'Ostinato') { $script:sistema[$n] = $a } }
$AVVII = 'Software\windows-status-prova\Run'
$APPAVVII = 'HKCU:\Software\windows-status-prova\App'
function Stop-Service { }
function Start-Service { }
$conf = [pscustomobject]@{ servizi = @('Superfluo', 'WinDefend', 'Audiosrv', 'DtsApo4Service', 'Fermo', 'Assente', 'Ostinato' | ForEach-Object {
    [pscustomobject]@{ nome = $_; avvio = 'disabled'; motivo = 'prova' } }) }
$conf.servizi += [pscustomobject]@{ nome = 'Avviabile'; avvio = 'boot'; motivo = 'prova' }
$conf.servizi += [pscustomobject]@{ nome = "Nome'rotto"; avvio = 'disabled'; motivo = 'prova' }
$script:sistema.Avviabile = 'auto'
$r = [ordered]@{}
$script:si = $false
$r.rifiutato = Passo-Snellimento $conf
$r.dopoRifiuto = $script:sistema.Superfluo
$script:si = $true
$r.fatto = Passo-Snellimento $conf
$r.dopo = $script:sistema.Superfluo
$r.difeso = $script:sistema.WinDefend
$r.audio = $script:sistema.Audiosrv
$r.integrato = $script:sistema.DtsApo4Service
$r.avvisoFallito = [bool]($script:registro -match 'non riuscite: Ostinato')
$file = @(Get-ChildItem (Join-Path $env:ProgramData 'WindowsStatus/snellimento') -Filter *.json)
$r.file = $file.Count
Annulla-Snellimento $file[0].FullName
$r.annullato = $script:sistema.Superfluo
$r.scoperti = @('MicrosoftEdgeUpdateTaskMachineCore', 'MicrosoftEdgeAutoLaunch_X', 'MicrosoftEdgeElevationService',
    'Windows Defender Scheduled Scan', 'Office Automatic Updates 2.0', 'Microsoft Compatibility Appraiser', 'OneDrive',
    'Microsoft.MicrosoftEdge.Stable_x', 'Microsoft.SecHealthUI_x' | Where-Object { -not (Test-VoceProtetta $_) }) -join ' '
$r.cartella = (Test-VoceProtetta 'Qualunque' '\Microsoft\Windows\WindowsUpdate\') -and (Test-VoceProtetta 'Qualunque' '\Microsoft\Office\')
$r.liberi = @('ASUSSystemAnalysis', 'MapsBroker', 'XblGameSaveTask', 'Proton Drive' | Where-Object { Test-VoceProtetta $_ '\Microsoft\XblGameSave\' }) -join ' '
$r.avvioNonAmmesso = $script:sistema.Avviabile
$finto = Join-Path $env:ProgramData 'manomesso.json'
$script:sistema.DtsApo4Service = 'disabled'
$riaccendi = Join-Path $env:ProgramData 'riaccendi.json'
@{ servizi = @(@{ nome = 'DtsApo4Service'; avvio = 'auto' }); attivita = @(); avvii = @(); app = @() } | ConvertTo-Json -Depth 5 | Set-Content $riaccendi
Annulla-Snellimento $riaccendi
$r.riacceso = $script:sistema.DtsApo4Service
@{ servizi = @(@{ nome = 'WinDefend'; avvio = 'disabled' }, @{ nome = 'Superfluo'; avvio = 'boot' }); attivita = @()
   avvii = @(@{ chiave = 'HKCU:\Software\windows-status-prova\Altrove'; nome = 'x'; byte = @(2) })
   app = @(@{ chiave = 'HKCU:\Software\windows-status-prova\Altrove'; valore = 2 }) } | ConvertTo-Json -Depth 5 | Set-Content $finto
Annulla-Snellimento $finto
$r.manomesso = "$($script:sistema.WinDefend) $($script:sistema.Superfluo) $(Test-Path 'HKCU:\Software\windows-status-prova')"
$r.manomessoAvviso = $script:registro[-1]
$r | ConvertTo-Json -Compress
"""


# Lo strumento finto ha i parametri di quello vero; Start-Process e' quello vero, senza la richiesta di amministratore.
STRUMENTI = r"""
$ErrorActionPreference = 'Stop'
$albero = [Management.Automation.Language.Parser]::ParseFile('@SCRIPT@', [ref]$null, [ref]$null)
foreach ($n in 'Passo-AI', 'Passo-Debloat', 'Get-Ripresa') {
    $f = $albero.Find({ param($x) $x -is [Management.Automation.Language.FunctionDefinitionAst] -and $x.Name -eq $n }, $true)
    . ([scriptblock]::Create($f.Extent.Text))
}
function Titolo($m) { }
function Info($m) { }
function Avviso($m) { }
function Conferma($m) { $true }
function Start-Process { param($FilePath, $ArgumentList, [switch]$Wait, [switch]$PassThru, $Verb)
    Microsoft.PowerShell.Management\Start-Process -FilePath $FilePath -ArgumentList $ArgumentList -Wait -PassThru -WindowStyle Hidden }
$PS51 = 'powershell.exe'
$TUTTI = @('SNAPSHOT', 'AI', 'DEBLOAT', 'CONTROLLO'); $Passi = @('snapshot', 'ai', 'debloat', 'controllo')
$script:occupato = $false
function Test-AggiornamentiInCorso { $script:occupato }
$strumento = '@CARTELLA@\strumento.ps1'
$OpzioniAI = @('-nonInteractive', '-Options', 'Uno,Due')
$OpzioniDebloat = @('-Silent')
$r = [ordered]@{ ai = Passo-AI $strumento; debloat = Passo-Debloat $strumento }
$r.visto = (Get-Content '@CARTELLA@\visto.txt') -join ' '
$OpzioniAI = @('-Options', 'Inesistente'); $OpzioniDebloat = @('-NonEsiste')
$r.aiRotto = try { Passo-AI $strumento } catch { 'ferma' }
$r.debloatRotto = try { Passo-Debloat $strumento } catch { 'ferma' }
$script:occupato = $true
$r.inSospeso = try { Passo-AI $strumento } catch { $_.Exception.Message -replace '^.+-Passi ' }
$r | ConvertTo-Json -Compress
"""
FINTO = r"""[CmdletBinding()]
param([switch]$nonInteractive, [switch]$backupMode, [switch]$Silent, [ValidateSet('Uno', 'Due')][array]$Options)
Add-Content (Join-Path $PSScriptRoot 'visto.txt') "$backupMode/$Silent/$($Options.Count)"
cmd /c exit 5
"""


@unittest.skipUnless(sys.platform == 'win32', 'richiede Windows PowerShell')
class CatenaTests(unittest.TestCase):
    def test_strumenti_esterni_partono_davvero(self):
        """Percorso con spazi e apice, elenco di opzioni, e un errore che non passa per riuscito."""
        with tempfile.TemporaryDirectory() as radice:
            cartella = Path(radice, "l'utente nuovo")
            cartella.mkdir()
            Path(cartella, 'strumento.ps1').write_text(FINTO, encoding='utf-8')
            codice = STRUMENTI
            for chiave, valore in (('@SCRIPT@', SCRIPT), ('@CARTELLA@', cartella)):
                codice = codice.replace(chiave, str(valore).replace("'", "''"))
            r = subprocess.run(['powershell', '-NoProfile', '-Command', '-'], input=codice + '\n',
                               capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertTrue(r.stdout.strip().startswith('{'), r.stdout + r.stderr)
        self.assertEqual(json.loads(r.stdout.strip().splitlines()[-1]), {
            'ai': True, 'debloat': True, 'visto': 'True/False/2 False/True/0', 'aiRotto': 'ferma', 'debloatRotto': 'ferma',
            'inSospeso': 'ai,debloat,controllo'})

    def test_funzioni(self):
        codice = PROVA.replace('@SCRIPT@', str(SCRIPT).replace("'", "''")).replace(
            '@NOMI@', ','.join(f"'{n}'" for n in FUNZIONI))
        r = subprocess.run(['powershell', '-NoProfile', '-Command', '-'], input=codice + '\n',
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertTrue(r.stdout.strip().startswith('{'), r.stdout + r.stderr)
        esito = json.loads(r.stdout.strip().splitlines()[-1])
        veri = {k for k, v in esito.items() if v is True}
        self.assertEqual(veri, {'intune', 'fornitore', 'indirizzo', 'core', 'coreLingua', 'creato'}, esito)

    def test_snellimento(self):
        """Spegne il superfluo, rifiuta le voci protette, dichiara i fallimenti e torna indietro."""
        with tempfile.TemporaryDirectory() as radice:
            codice = SNELLO.replace('@SCRIPT@', str(SCRIPT).replace("'", "''")).replace('@CARTELLA@', radice.replace("'", "''"))
            r = subprocess.run(['powershell', '-NoProfile', '-Command', '-'], input=codice + '\n',
                               capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertTrue(r.stdout.strip().startswith('{'), r.stdout + r.stderr)
        self.assertEqual(json.loads(r.stdout.strip().splitlines()[-1]), {
            'rifiutato': False, 'dopoRifiuto': 'delayed-auto', 'fatto': True, 'dopo': 'disabled', 'difeso': 'auto',
            'audio': 'auto', 'integrato': 'auto', 'avvisoFallito': True, 'file': 1, 'annullato': 'delayed-auto',
            'riacceso': 'auto', 'scoperti': '', 'cartella': True, 'liberi': '',
            'avvioNonAmmesso': 'auto', 'manomesso': 'auto delayed-auto False',
            'manomessoAvviso': r'non riuscite: WinDefend, Superfluo, x, HKCU:\Software\windows-status-prova\Altrove'})

    def test_piano_lanciato_con_file(self):
        """Con -File i valori predefiniti dei parametri non conoscono la cartella dello script."""
        r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(SCRIPT)],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('cartella lavoro', r.stdout)

    def test_ripresa_dopo_il_riavvio(self):
        """La voce 9b esegue tutti i passi che seguono AI: uno nuovo non resta fuori in silenzio."""
        passi = re.findall(r"'(\w+)'", re.search(r'\$TUTTI\s*=\s*@\((.+?)\)', SCRIPT.read_text(encoding='utf-8-sig')).group(1))
        menu = (SCRIPT.parents[1] / 'Avvia.ps1').read_text(encoding='utf-8-sig')
        self.assertEqual(re.search(r"N='9b'.+?-Passi ([\w,]+)", menu).group(1).split(','), passi[passi.index('AI') + 1:])

    def test_digest_con_conversione_dei_fine_riga(self):
        """Con core.autocrlf=true il file autentico passa e quello diverso resta fermo."""
        contenuto = b"Write-Host 'uno'\nWrite-Host 'due'\n"
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as radice:
            # Stesso livello in cui Git per Windows scrive la propria impostazione.
            sistema = Path(radice, 'gitconfig')
            sistema.write_text('[core]\n\tautocrlf = true\n', encoding='utf-8')
            ambiente = dict(os.environ, GIT_CONFIG_SYSTEM=str(sistema), GIT_CONFIG_GLOBAL=os.devnull)
            repo = Path(radice, 'origine')
            repo.mkdir()

            def git(*a):
                return subprocess.run(['git', '-C', str(repo), *a], check=True, capture_output=True, text=True).stdout.strip()

            git('init', '-q')
            Path(repo, 'a.ps1').write_bytes(contenuto)
            git('-c', 'core.autocrlf=false', 'add', 'a.ps1')
            git('-c', 'user.name=prova', '-c', 'user.email=prova', '-c', 'commit.gpgsign=false',
                '-c', 'core.hooksPath=', 'commit', '-q', '-m', 'prova')
            commit = git('rev-parse', 'HEAD')
            for sha, atteso in ((hashlib.sha256(contenuto).hexdigest(), 'accettato'), ('0' * 64, 'rifiutato: Digest')):
                codice = SCARICO
                for chiave, valore in (('@SCRIPT@', SCRIPT), ('@CARTELLA@', Path(radice, sha[:6])),
                                       ('@REPO@', repo), ('@COMMIT@', commit), ('@SHA@', sha)):
                    codice = codice.replace(chiave, str(valore).replace("'", "''"))
                r = subprocess.run(['powershell', '-NoProfile', '-Command', '-'], input=codice + '\n', env=ambiente,
                                   capture_output=True, text=True, encoding='utf-8', errors='replace')
                self.assertTrue(r.stdout.strip().startswith(atteso), r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
