"""verifica-ripresa: un'ancora assente nello snapshot o inesistente nella storia e' una divergenza.

M6f dell'audit del 2026-12-22: 9 progetti su 11 non dichiaravano l'ancora in index.md e il controllo
taceva, e un'ancora che non esiste nella storia passava come se fosse confrontabile.
"""

import subprocess
import sys
from pathlib import Path

STRUMENTO = Path(__file__).resolve().parents[1] / "verifica-ripresa.py"


def repo(tmp_path, intestazione):
    (tmp_path / ".claude/memory").mkdir(parents=True)
    (tmp_path / ".claude/memory/index.md").write_text("# Snapshot\n\n" + intestazione + "\n", encoding="utf-8")
    (tmp_path / ".claude/memory/progress.md").write_text("# Work-log\n", encoding="utf-8")
    (tmp_path / "_notes").mkdir()
    (tmp_path / "_notes/RESUME-PROMPT.md").write_text("# Stato\n\nProva.\n", encoding="utf-8")
    for args in (["init", "-q"], ["add", "-A"],
                 ["-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-qm", "base"]):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)


def esegui(tmp_path):
    return subprocess.run([sys.executable, str(STRUMENTO)], cwd=tmp_path, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def test_ancora_assente_e_divergenza(tmp_path):
    repo(tmp_path, "Nessuna ancora qui.")
    assert "non dichiara nessun commit di riferimento" in esegui(tmp_path)


def test_ancora_inesistente_e_divergenza(tmp_path):
    repo(tmp_path, "Commit di riferimento: deadbeef")
    assert "non esiste" in esegui(tmp_path)


def test_ancora_scritta_in_markdown_si_legge(tmp_path):
    """/code-review del 2026-12-23: «Commit di riferimento: `a159fef`» tornava assente."""
    repo(tmp_path, "Commit di riferimento: `deadbeef`")
    uscita = esegui(tmp_path)
    assert "non dichiara nessun commit" not in uscita and "non esiste" in uscita


def test_ripresa_datata_dalla_testa_e_non_dal_file(tmp_path):
    """/code-review del 2026-12-23: la data di modifica la rinnova --registra; conta la data scritta
    nella testa, sopra la prima linea."""
    repo(tmp_path, "Nessuna ancora qui.")
    (tmp_path / ".claude/memory/progress.md").write_text("# Work-log\n\n## 2026-12-20 - voce\n", encoding="utf-8")
    (tmp_path / "_notes/RESUME-PROMPT.md").write_text("# Stato 2026-12-18\n\nProva.\n\n---\n\n2026-12-21 cronologia\n",
                                                      encoding="utf-8")
    assert "e il work-log ha voci fino al 2026-12-20" in esegui(tmp_path)
    (tmp_path / "_notes/RESUME-PROMPT.md").write_text("# Stato 2026-12-20\n\nProva.\n", encoding="utf-8")
    assert "work-log ha voci fino" not in esegui(tmp_path)


def test_la_data_dell_impronta_non_rinnova_la_ripresa(tmp_path):
    """/code-review del 2026-12-23: l'impronta di --registra porta la data di oggi e stava nella testa."""
    repo(tmp_path, "Nessuna ancora qui.")
    (tmp_path / ".claude/memory/progress.md").write_text("# Work-log\n\n## 2026-12-20 - voce\n", encoding="utf-8")
    (tmp_path / "_notes/RESUME-PROMPT.md").write_text(
        "---\ntipo: ripresa\n---\n# Stato 2026-12-10\n\nProva.\n\n<!-- impronta-ripresa\nscritto: 2026-12-23 06:00\n-->\n",
        encoding="utf-8")
    assert "e il work-log ha voci fino al 2026-12-20" in esegui(tmp_path)


def test_ripresa_con_bom_e_front_matter_si_giudica(tmp_path):
    """/code-review del 2026-12-23: con il BOM il front matter restava e la testa risultava vuota."""
    repo(tmp_path, "Nessuna ancora qui.")
    (tmp_path / ".claude/memory/progress.md").write_text("# Work-log\n\n## 2026-12-20 - voce\n", encoding="utf-8")
    (tmp_path / "_notes/RESUME-PROMPT.md").write_bytes(
        b"\xef\xbb\xbf---\ntipo: ripresa\n---\n# Stato 2026-12-10\n\nProva.\n")
    assert "e il work-log ha voci fino al 2026-12-20" in esegui(tmp_path)


def test_date_future_e_orari_nella_testa(tmp_path):
    """/code-review del 2026-12-23: una scadenza futura nascondeva un file vecchio, e una data con
    l'orario attaccato non si leggeva."""
    repo(tmp_path, "Nessuna ancora qui.")
    (tmp_path / ".claude/memory/progress.md").write_text("# Work-log\n\n## 2026-12-20 - voce\n", encoding="utf-8")
    (tmp_path / "_notes/RESUME-PROMPT.md").write_text(
        "# Stato\n\nData: 2026-12-10\nScadenza consegna 2099-01-15.\n", encoding="utf-8")
    assert "e il work-log ha voci fino al 2026-12-20" in esegui(tmp_path)
    (tmp_path / "_notes/RESUME-PROMPT.md").write_text("# Stato\n\nScritto 2026-12-21T10:00.\n", encoding="utf-8")
    assert "work-log ha voci fino" not in esegui(tmp_path)


def test_voce_futura_del_work_log_non_fa_divergenza(tmp_path):
    """/code-review del 2026-12-23: il filtro delle date future valeva solo per la ripresa."""
    repo(tmp_path, "Nessuna ancora qui.")
    (tmp_path / ".claude/memory/progress.md").write_text("# Work-log\n\n## 2026-12-20 - voce\n\n## 2099-01-15 - Piano\n",
                                                          encoding="utf-8")
    (tmp_path / "_notes/RESUME-PROMPT.md").write_text("# Stato 2026-12-20\n\nPiano al 2099-01-15.\n", encoding="utf-8")
    assert "work-log ha voci fino" not in esegui(tmp_path)
