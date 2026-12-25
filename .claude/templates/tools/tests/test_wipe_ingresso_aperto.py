"""Il wipe di fine sessione non resta fermo su un ingresso rediretto e mai chiuso.

Dal 2026-12-23, L-072 di un progetto istanziato: in Windows PowerShell 5.1 un limite di attesa
su [Console]::In non scatta, perché il lettore è sincronizzato, e chiudi -SoloControlli lanciato
da Bash è rimasto fermo oltre venti minuti. La correzione legge dallo stream grezzo e si arrende
dopo due secondi; questa prova cade se il difetto torna.
"""
import os
import subprocess
import time
from pathlib import Path

import pytest

WIPE = Path(__file__).resolve().parents[1] / "session-end-wipe.ps1"


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell 5.1")
def test_ingresso_aperto_non_ferma_il_wipe(tmp_path):
    cartelle = {n: tmp_path / n for n in ("account", "temp", "mcp", "quarantena")}
    for c in cartelle.values():
        c.mkdir()
    inizio = time.monotonic()
    p = subprocess.Popen(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(WIPE), "-DryRun",
         "-BaseProva", str(cartelle["account"]), "-TempProva", str(cartelle["temp"]),
         "-McpProva", str(cartelle["mcp"]), "-QuarantenaProva", str(cartelle["quarantena"])],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        p.wait(timeout=45)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        pytest.fail("il wipe aspetta ancora l'ingresso dopo 45 secondi")
    finally:
        p.stdin.close()
    durata = time.monotonic() - inizio
    assert durata < 40, durata
