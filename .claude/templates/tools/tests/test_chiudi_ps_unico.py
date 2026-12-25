"""In chiudi-sessione.ps1 la variabile $ps tiene il percorso di PowerShell e serve fino in fondo:
il wipe e lo stato del magazzino si lanciano con `& $ps -File ...`. Il 2026-12-23 una riga del
ramo del template la riassegnava al percorso di passata-in-sospeso.py, e da li' in avanti il wipe
apriva quel file con il programma associato invece di girare, dicendo comunque «ok»."""

import re
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "chiudi-sessione.ps1"


def test_ps_si_assegna_solo_in_testa():
    righe = SCRIPT.read_text(encoding="utf-8").splitlines()
    assegnazioni = [n for n, r in enumerate(righe, 1) if re.search(r"\$ps\s*=(?!=)", r)]
    assert assegnazioni and all(n < 200 for n in assegnazioni), assegnazioni
