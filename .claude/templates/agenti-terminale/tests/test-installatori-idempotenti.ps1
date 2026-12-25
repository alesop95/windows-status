# Prova di doppia esecuzione degli installatori di account, dal 2026-11-30.
#
# Ogni installatore del template deve essere idempotente: rilanciato porta allo stesso stato,
# quello del template corrente, senza duplicare e senza lasciare copie vecchie. La prova gira su
# un profilo finto in una cartella temporanea, in un processo figlio con USERPROFILE e
# LOCALAPPDATA spostati, quindi non tocca gli account veri. Per ciascun installatore:
#   1. prima corsa: installa;
#   2. seconda corsa, senza opzioni: nessun file cambia e la riga dell'account dice gia a posto;
#   3. una copia resa vecchia a mano si riallinea con una corsa senza -Forza.
#   powershell -NoProfile -ExecutionPolicy Bypass -File test-installatori-idempotenti.ps1 [-Solo Claude|Codex]
param([ValidateSet('', 'Claude', 'Codex')][string]$Solo = '')
$ErrorActionPreference = 'Stop'
$script:rossi = 0
function Caso([string]$nome, [bool]$ok, $dettaglio = '') { if ($ok) { Write-Host "ok    $nome" } else { $script:rossi++; Write-Host "ROSSO $nome  $dettaglio" } }

$tools = Join-Path $PSScriptRoot '..\tools'
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('installatori-prova-' + [guid]::NewGuid().ToString('N'))
$profilo = Join-Path $tmp 'profilo'
$locale = Join-Path $tmp 'locale'
New-Item -ItemType Directory -Force -Path $profilo, $locale | Out-Null

function Lancia([string]$script, [string]$argomenti) {
  $riga = "`$env:USERPROFILE = '$profilo'; `$env:LOCALAPPDATA = '$locale'; & '$(Join-Path $tools $script)' $argomenti *>&1 | Out-String"
  return (& powershell -NoProfile -ExecutionPolicy Bypass -Command $riga | Out-String)
}

function Fotografia([string]$radice) {
  $f = @{}
  if (Test-Path -LiteralPath $radice) {
    foreach ($x in Get-ChildItem -LiteralPath $radice -Recurse -File -Force) {
      if ($x.Name -like '*.log') { continue }
      $f[$x.FullName.Substring($radice.Length)] = (Get-FileHash -LiteralPath $x.FullName).Hash
    }
  }
  return $f
}

function Uguali($a, $b) {
  if ($a.Count -ne $b.Count) { return $false }
  foreach ($k in $a.Keys) { if (-not $b.ContainsKey($k) -or $b[$k] -ne $a[$k]) { return $false } }
  return $true
}

try {
  # --- Claude Code ---------------------------------------------------------
  if ($Solo -ne 'Codex') {
  $claude = Join-Path $profilo '.claude-account7'
  $uno = Lancia 'Installa-Claude.ps1' '-Account 7 -NienteDaPreservare'
  $f1 = Fotografia $claude
  Caso 'Claude: la prima corsa installa wipe, resoconto e hook' ((Test-Path (Join-Path $claude 'hooks\session-end-wipe.ps1')) -and (Test-Path (Join-Path $claude 'hooks\stato-magazzino.ps1')) -and ((Get-Content (Join-Path $claude 'settings.json') -Raw) -match 'SessionEnd')) $uno
  $due = Lancia 'Installa-Claude.ps1' '-Account 7'
  $f2 = Fotografia $claude
  Caso 'Claude: la seconda corsa, senza opzioni, non cambia nessun file' (Uguali $f1 $f2) $due
  Caso 'Claude: la seconda corsa eredita la scelta di non preservare niente' ($due -match 'ereditati')
  Caso 'Claude: la seconda corsa dice gia a posto' ($due -match 'gia a posto')
  Add-Content -LiteralPath (Join-Path $claude 'hooks\stato-magazzino.ps1') -Value '# copia vecchia'
  $tre = Lancia 'Installa-Claude.ps1' '-Account 7'
  Caso 'Claude: una copia vecchia si riallinea senza -Forza' (Uguali $f1 (Fotografia $claude)) $tre

  }

  # --- Codex ---------------------------------------------------------------
  if ($Solo -ne 'Claude') {
  $codex = Join-Path $profilo '.codex-account7'
  $uno = Lancia 'Installa-Codex.ps1' '-Account 7'
  $f1 = Fotografia $codex
  $hooks = if (Test-Path (Join-Path $codex 'hooks.json')) { Get-Content (Join-Path $codex 'hooks.json') -Raw } else { '' }
  Caso 'Codex: la prima corsa installa config, AGENTS.md, wipe, hook SessionEnd e permesso' ((Test-Path (Join-Path $codex 'config.toml')) -and (Test-Path (Join-Path $codex 'hooks\codex-fine-sessione.ps1')) -and (Test-Path (Join-Path $codex 'hooks\Pulisci-Codex.ps1')) -and (Test-Path (Join-Path $codex 'hooks\wipe-temporanei-perimetro.ps1')) -and ($hooks -match 'SessionEnd') -and (Test-Path (Join-Path $codex 'rules\template.rules'))) $uno
  $due = Lancia 'Installa-Codex.ps1' '-Account 7'
  Caso 'Codex: la seconda corsa non cambia nessun file' (Uguali $f1 (Fotografia $codex)) $due
  Caso 'Codex: la seconda corsa dice gia a posto' ($due -match 'gia a posto') $due
  Add-Content -LiteralPath (Join-Path $codex 'hooks\Pulisci-Codex.ps1') -Value '# copia vecchia'
  Set-Content -LiteralPath (Join-Path $codex 'AGENTS.md') -Value 'puntatore vecchio'
  $tre = Lancia 'Installa-Codex.ps1' '-Account 7'
  Caso 'Codex: copie vecchie di wipe e AGENTS.md si riallineano senza -Forza' (Uguali $f1 (Fotografia $codex)) $tre
  Add-Content -LiteralPath (Join-Path $codex 'config.toml') -Value '[tui]'
  $quattro = Lancia 'Installa-Codex.ps1' '-Account 7'
  Caso 'Codex: config.toml, dove Codex tiene anche il proprio stato, non si riscrive senza -Forza' ((Get-Content (Join-Path $codex 'config.toml') -Raw) -match '\[tui\]') $quattro
  }
  if ($Solo -eq '') {
    # M9d dell'audit del 2026-12-22: Installa-Comandi lasciava un .bak con l'ora a ogni corsa.
    $prof = Join-Path $tmp 'profilo-powershell.ps1'
    Set-Content -LiteralPath $prof -Value '# profilo di prova' -Encoding UTF8
    $uno = Lancia 'Installa-Comandi.ps1' "-Profilo '$prof'"
    $dopoUno = (Get-FileHash -LiteralPath $prof).Hash
    $due = Lancia 'Installa-Comandi.ps1' "-Profilo '$prof'"
    Caso 'Comandi: la seconda corsa non cambia il profilo' ($dopoUno -eq (Get-FileHash -LiteralPath $prof).Hash) $due
    Caso 'Comandi: la seconda corsa dice gia allineato' ($due -match 'gia allineato') $due
    $copie = @(Get-ChildItem -LiteralPath $tmp -Filter 'profilo-powershell.ps1.bak*' -File)
    Caso 'Comandi: dopo due corse al massimo due copie, originale e precedente' ($copie.Count -le 2) ($copie.Name -join ', ')
    # Revisione del 2026-12-22: una seconda modifica non deve perdere il profilo originale.
    # Due volte un blocco gestito reso vecchio a mano: ogni corsa deve riscrivere il profilo.
    foreach ($giro in 1, 2) {
      $t = [IO.File]::ReadAllText($prof)
      $i = $t.IndexOf([Environment]::NewLine)
      $j = $t.IndexOf('function ')
      if ($j -gt 0) { [IO.File]::WriteAllText($prof, $t.Remove($j, 9).Insert($j, 'function vecchia_')) }
      $ultimo = Lancia 'Installa-Comandi.ps1' "-Profilo '$prof'"
    }
    $tre = $ultimo; $quattro = ''
    $orig = Join-Path $tmp 'profilo-powershell.ps1.bak-originale'
    Caso 'Comandi: il profilo originale resta dopo piu scritture' (($tre -match 'Copia del profilo') -and (Test-Path -LiteralPath $orig) -and ((Get-Content -LiteralPath $orig -Raw) -match '^\W*# profilo di prova\s*$')) ($tre + $quattro)
  }

  # --- Installa-Plugin, con un gestore finto -------------------------------
  # M9d dell'audit del 2026-12-22: l'installatore dei plugin si prova come gli altri, con un comando
  # "claude" finto in testa al PATH che scrive il registro dei plugin come il vero e conta le
  # chiamate. Prima corsa: un'installazione per radice; seconda: nessuna chiamata, niente cambia.
  if ($Solo -ne 'Codex') {
    $bin = Join-Path $tmp 'bin'
    New-Item -ItemType Directory -Force -Path $bin | Out-Null
    $log = Join-Path $tmp 'chiamate-plugin.txt'
    $finto = @'
$registro = Join-Path $env:CLAUDE_CONFIG_DIR 'plugins\installed_plugins.json'
New-Item -ItemType Directory -Force -Path (Split-Path $registro) | Out-Null
$nome = $args[-1]
$dati = if (Test-Path -LiteralPath $registro) { Get-Content -LiteralPath $registro -Raw | ConvertFrom-Json } else { [pscustomobject]@{ plugins = [pscustomobject]@{} } }
$dati.plugins | Add-Member -NotePropertyName $nome -NotePropertyValue @(@{ scope = 'user' }) -Force
$dati | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $registro -Encoding UTF8
Add-Content -LiteralPath $env:PROVA_LOG -Value ($args -join ' ')
'@
    Set-Content -LiteralPath (Join-Path $bin 'claude.ps1') -Value $finto -Encoding UTF8
    $valori = Join-Path $tmp 'agenti-macchina.json'
    Set-Content -LiteralPath $valori -Encoding UTF8 -Value '{ "plugin": { "claude": ["prova@mercato-di-prova"] } }'
    New-Item -ItemType Directory -Force -Path (Join-Path $profilo '.claude-account7') | Out-Null
    $riga = "`$env:USERPROFILE = '$profilo'; `$env:LOCALAPPDATA = '$locale'; `$env:PROVA_LOG = '$log'; `$env:PATH = '$bin;' + `$env:PATH; & '$(Join-Path $tools 'Installa-Plugin.ps1')' -Valori '$valori' -Claude 7 *>&1 | Out-String"
    $uno = & powershell -NoProfile -ExecutionPolicy Bypass -Command $riga | Out-String
    $chiamate1 = @(Get-Content -LiteralPath $log -ErrorAction SilentlyContinue).Count
    $prima = Fotografia (Join-Path $profilo '.claude-account7')
    $due = & powershell -NoProfile -ExecutionPolicy Bypass -Command $riga | Out-String
    $chiamate2 = @(Get-Content -LiteralPath $log -ErrorAction SilentlyContinue).Count
    Caso 'Plugin: prima corsa installa una volta' (($chiamate1 -eq 1) -and ($uno -match 'installato')) $uno
    Caso 'Plugin: seconda corsa non chiama il gestore e non cambia niente' (($chiamate2 -eq 1) -and ($due -match 'presente') -and (Uguali $prima (Fotografia (Join-Path $profilo '.claude-account7')))) $due

    # --- Installa-Agenti, l'orchestratore, due volte ------------------------
    # M9d: la corsa completa su due radici nuove (8), con Claude e Codex finti in testa al PATH
    # e il profilo di shell nella cartella di prova. La seconda corsa non deve cambiare nessun
    # file delle due radici ne' il profilo, e il gestore dei plugin non deve essere richiamato.
    Set-Content -LiteralPath (Join-Path $bin 'codex.ps1') -Encoding UTF8 -Value 'if ($args -contains ''--version'') { ''codex-cli 0.0.0-prova'' } else { Add-Content -LiteralPath $env:PROVA_LOG -Value (''codex '' + ($args -join '' '')) }'
    $profSh = Join-Path $tmp 'profilo-agenti.ps1'
    Set-Content -LiteralPath $profSh -Value '# profilo di prova' -Encoding UTF8
    Remove-Item -LiteralPath $log -ErrorAction SilentlyContinue
    $riga = "`$env:USERPROFILE = '$profilo'; `$env:LOCALAPPDATA = '$locale'; `$env:PROVA_LOG = '$log'; `$env:PATH = '$bin;' + `$env:PATH; & '$(Join-Path $tools 'Installa-Agenti.ps1')' -Claude 8 -Codex 8 -NienteDaPreservare -Valori '$valori' -ProfiloShell '$profSh' *>&1 | Out-String"
    $uno = & powershell -NoProfile -ExecutionPolicy Bypass -Command $riga | Out-String
    $c8 = Join-Path $profilo '.claude-account8'; $x8 = Join-Path $profilo '.codex-account8'
    $f1 = Fotografia $c8; $g1 = Fotografia $x8; $p1 = (Get-FileHash -LiteralPath $profSh).Hash
    $n1 = @(Get-Content -LiteralPath $log -ErrorAction SilentlyContinue).Count
    $due = & powershell -NoProfile -ExecutionPolicy Bypass -Command $riga | Out-String
    $n2 = @(Get-Content -LiteralPath $log -ErrorAction SilentlyContinue).Count
    Caso 'Agenti: la prima corsa installa Claude, Codex, comandi e plugin' ((Test-Path (Join-Path $c8 'settings.json')) -and (Test-Path (Join-Path $x8 'config.toml')) -and ((Get-Content -LiteralPath $profSh -Raw) -match 'function') -and ($n1 -eq 1)) $uno
    Caso 'Agenti: la seconda corsa non cambia radici e profilo e non chiama il gestore' ((Uguali $f1 (Fotografia $c8)) -and (Uguali $g1 (Fotografia $x8)) -and ($p1 -eq (Get-FileHash -LiteralPath $profSh).Hash) -and ($n2 -eq $n1)) $due
  }
}
finally {
  Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Host ("installatori: {0}" -f $(if ($script:rossi) { "$script:rossi prove fallite" } else { 'tutte le prove verdi' }))
exit $(if ($script:rossi) { 1 } else { 0 })
