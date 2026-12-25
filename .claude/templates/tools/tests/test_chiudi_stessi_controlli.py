"""chiudi esegue gli stessi controlli su Windows e su Linux (M9a dell'audit del 2026-12-22).

Le due tabelle, in chiudi-sessione.ps1 e chiudi-sessione.sh, si scrivevano a mano e si erano
separate: lint-strumenti.py e check-visibilita.py giravano solo su Windows. Questa prova confronta
i nomi degli strumenti nelle due tabelle e fallisce alla prima differenza.
"""

import re
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]


def tabella_ps1():
    testo = (TOOLS / "chiudi-sessione.ps1").read_text(encoding="utf-8")
    return {m.group(1) for m in re.finditer(r'@\{\s*n\s*=\s*"([^"]+\.py)"', testo)}


def tabella_sh():
    testo = (TOOLS / "chiudi-sessione.sh").read_text(encoding="utf-8")
    blocco = testo.split('controlli="', 1)[1].split('"', 1)[0]
    return {r.split("|", 1)[0].strip() for r in blocco.splitlines() if r.strip()}


def test_stessi_strumenti_nelle_due_tabelle():
    ps1, sh = tabella_ps1(), tabella_sh()
    assert ps1 and sh
    assert sorted(ps1 - sh) == [] and sorted(sh - ps1) == [], (sorted(ps1 - sh), sorted(sh - ps1))


def test_stessi_controlli_sullo_stage():
    """Gli strumenti cercati prima del commit, cioe' quelli che girano sullo stage, sono gli stessi."""
    def prima_del_commit(nome):
        testo = (TOOLS / nome).read_text(encoding="utf-8")
        return set(re.findall(r'[Tt]rova "?([\w-]+\.py)', testo[:testo.rfind("git commit -m")]))
    ps1, sh = prima_del_commit("chiudi-sessione.ps1"), prima_del_commit("chiudi-sessione.sh")
    assert "verifica-schede.py" in ps1 and ps1 == sh, (sorted(ps1), sorted(sh))
