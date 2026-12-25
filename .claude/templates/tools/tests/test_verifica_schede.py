"""verifica-schede.py: i controlli che prima tacevano diventano difetti, con Git reale (M7 dell'audit 2026-12-22).

Ogni prova costruisce il caso difettoso e controlla che l'uscita sia 1, poi lo corregge e
controlla che torni 0: una prova che vedesse solo il caso verde non misurerebbe il controllo.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
TOOL = TOOLS / "verifica-schede.py"
MODELLO = ("# Snapshot\n\n## Stato\n\n```\nCommit di riferimento: abc\n```\n\n"
           "## Stato di verifica delle schede\n\n| Scheda | last-verified | Stato |\n|---|---|---|\n"
           "| STACK.md | vecchio | nota scritta a mano |\n\n## Punto di ripresa\n\nRiprendere da qui.\n")


def run(*args, cwd=None):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8")


def git(root, *args):
    result = run("git", "-C", str(root), *args)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def schede(root, *args):
    return run(sys.executable, str(TOOL), "--radice", str(root), *args)


def scrivi(root, rel, testo):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(testo, encoding="utf-8", newline="\n")
    return path


@pytest.fixture
def repo(tmp_path):
    # Il nome con una lettera accentata riproduce i progetti su cui lo strumento cadeva.
    root = tmp_path / "progetto-è"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "Fixture")
    git(root, "config", "user.email", "prova@example.invalid")
    scrivi(root, "src/app.py", "print(1)\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "Base della prova")
    return root


def stack(root, ancora):
    return scrivi(root, ".claude/context/STACK.md",
                  f"---\ncovers-paths:\n  - src/**\nlast-verified-commit: {ancora}\n---\n\n# Stack\n")


def test_accented_root_is_measured_not_a_traceback(repo):
    stack(repo, git(repo, "rev-parse", "HEAD"))
    result = schede(repo)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Traceback" not in result.stderr


def test_structural_card_without_frontmatter_fails(repo):
    stack(repo, git(repo, "rev-parse", "HEAD"))
    scrivi(repo, ".claude/context/roadmap.md", "# Roadmap\n")
    result = schede(repo)
    assert result.returncode == 1, result.stdout
    assert "roadmap.md: scheda strutturale senza frontmatter" in result.stdout


def test_zero_covers_paths_fails_and_narrative_list_exempts(repo):
    scrivi(repo, ".claude/context/refactor-01.md", "---\ntitolo: x\n---\n# Refactor\n")
    result = schede(repo)
    assert result.returncode == 1, result.stdout
    assert "nessuna con `covers-paths` non vuoto" in result.stdout
    scrivi(repo, "tools/schede-narrative.txt", "# documenti narrativi\nrefactor-*.md\n")
    result = schede(repo)
    assert result.returncode == 0, result.stdout
    assert "narrative esenti: 1" in result.stdout


def test_diary_index_fails_and_model_index_passes(repo):
    stack(repo, git(repo, "rev-parse", "HEAD"))
    diario = "".join(f"## 1{i}/12/2026 - voce\n\ntesto\n\n" for i in range(5)) + MODELLO
    scrivi(repo, ".claude/memory/index.md", diario)
    result = schede(repo)
    assert result.returncode == 1, result.stdout
    assert "index.md comincia con" in result.stdout
    assert "intestazioni datate" in result.stdout
    scrivi(repo, ".claude/memory/index.md", MODELLO)
    assert schede(repo).returncode == 0


def test_table_first_generation_stops_on_handwritten_rows_then_is_idempotent(repo):
    ancora = git(repo, "rev-parse", "HEAD")
    stack(repo, ancora)
    indice = scrivi(repo, ".claude/memory/index.md", MODELLO)
    result = schede(repo, "--tabella")
    assert result.returncode == 1, result.stdout
    assert "FERMO" in result.stdout and indice.read_text(encoding="utf-8") == MODELLO
    result = schede(repo, "--tabella", "--forza")
    assert result.returncode == 0, result.stdout
    generato = indice.read_bytes()
    assert f"| STACK.md | {ancora} | 1 |".encode() in generato
    assert b"Riprendere da qui." in generato
    assert list((repo / "_notes/archivio/rigenerazioni").iterdir()), "la versione scritta a mano va archiviata"
    assert schede(repo, "--tabella").returncode == 0
    assert indice.read_bytes() == generato
    # Mutazione: il frontmatter cambia e la tabella non più; il controllo deve accorgersene.
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Schede")
    stack(repo, git(repo, "rev-parse", "HEAD"))
    result = schede(repo)
    assert result.returncode == 1, result.stdout
    assert "non corrisponde ai frontmatter" in result.stdout


def test_stage_rigor_requires_card_or_worklog_line(repo):
    stack(repo, git(repo, "rev-parse", "HEAD"))
    scrivi(repo, ".claude/memory/progress.md", "# Work-log\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Scheda")
    assert schede(repo, "--stage").returncode == 0
    scrivi(repo, "src/app.py", "print(2)\n")
    git(repo, "add", "src/app.py")
    result = schede(repo, "--stage")
    assert result.returncode == 1, result.stdout
    assert "src/app.py: in stage e coperto da .claude/context/STACK.md" in result.stdout
    scrivi(repo, ".claude/memory/progress.md", "# Work-log\n\nSTACK.md: verificata, nessun cambio.\n")
    git(repo, "add", ".claude/memory/progress.md")
    assert schede(repo, "--stage").returncode == 0


def test_diagram_index_covers_sources(repo):
    ancora = git(repo, "rev-parse", "HEAD")
    stack(repo, ancora)
    scrivi(repo, ".claude/context/diagrams/flusso.mmd", "graph TD\n  a-->b\n")
    result = schede(repo)
    assert result.returncode == 0 and "1 diagrammi senza indice" in result.stdout, result.stdout
    scrivi(repo, ".claude/context/diagrams/indice.json", json.dumps({"diagrammi": []}))
    result = schede(repo)
    assert result.returncode == 1 and "diagramma assente da" in result.stdout, result.stdout
    scrivi(repo, ".claude/context/diagrams/indice.json", json.dumps(
        {"diagrammi": [{"sorgente": "flusso.mmd", "covers-paths": ["src/**"], "last-verified-commit": ancora}]}))
    assert schede(repo).returncode == 0


def test_backlog_delivery_is_deposited_once(repo):
    stack(repo, git(repo, "rev-parse", "HEAD"))
    scrivi(repo, ".claude/memory/progress.md", "# Work-log\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Scheda")
    scrivi(repo, "src/app.py", "print(3)\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Codice")
    payload = repo.parent / "consegna.json"
    result = schede(repo, "--consegna", str(payload))
    assert result.returncode == 0, result.stdout
    dati = json.loads(payload.read_text(encoding="utf-8"))
    assert dati["chiave"] == "verifica-schede:arretrato" and ".claude/context/STACK.md" in dati["file"]
    consegne = TOOLS / "consegne-progetto.py"
    primo = json.loads(run(sys.executable, str(consegne), "--radice", str(repo), "deposita", "--file", str(payload)).stdout)
    secondo = json.loads(run(sys.executable, str(consegne), "--radice", str(repo), "deposita", "--file", str(payload)).stdout)
    assert secondo["id"] == primo["id"] and secondo["gia_presente"]


# Rilievi della revisione di M7.

def test_stage_sees_staged_paths_with_accented_letters(repo):
    # Con core.quotepath acceso git stampa "src/pok\303\250.py" e il file sfuggiva al rigore.
    scrivi(repo, "src/pokè.py", "print(1)\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "File accentato")
    stack(repo, git(repo, "rev-parse", "HEAD"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Scheda")
    scrivi(repo, "src/pokè.py", "print(2)\n")
    git(repo, "add", "src/pokè.py")
    result = schede(repo, "--stage")
    assert result.returncode == 1, result.stdout
    assert "src/pokè.py: in stage e coperto da .claude/context/STACK.md" in result.stdout


def test_delivery_is_written_when_only_the_aggregate_defect_fires(repo):
    scrivi(repo, ".claude/context/note.md", "# Note senza frontmatter\n")
    payload = repo.parent / "consegna.json"
    result = schede(repo, "--consegna", str(payload))
    assert result.returncode == 1, result.stdout
    dati = json.loads(payload.read_text(encoding="utf-8"))
    assert dati["file"] == [".claude/context/note.md"]


def test_delivery_is_written_when_only_the_table_disagrees(repo):
    ancora = git(repo, "rev-parse", "HEAD")
    stack(repo, ancora)
    scrivi(repo, ".claude/memory/index.md", MODELLO)
    assert schede(repo, "--tabella", "--forza").returncode == 0
    scrivi(repo, ".claude/context/STACK.md", "---\ncovers-paths:\n  - src/**\n  - src/app.py\n"
           f"last-verified-commit: {ancora}\n---\n\n# Stack\n")
    payload = repo.parent / "consegna.json"
    result = schede(repo, "--consegna", str(payload))
    assert result.returncode == 1 and "non corrisponde ai frontmatter" in result.stdout, result.stdout
    assert ".claude/memory/index.md" in json.loads(payload.read_text(encoding="utf-8"))["file"]


def test_migration_skips_digit_dates_and_non_utf8_cards(repo):
    scrivi(repo, ".claude/context/STACK.md", "---\ncovers-paths: [src/**]\nlast-verified: 20261222\n---\n# Stack\n")
    ancora = git(repo, "rev-parse", "--short", "HEAD")
    (repo / ".claude/context/deployment.md").write_bytes(
        f"---\ncovers-paths: [src/**]\nlast-verified: {ancora}\n---\n# Caff\xe8\n".encode("cp1252"))
    result = schede(repo, "--migra")
    assert "Traceback" not in result.stderr, result.stderr
    assert "non è UTF-8 valido" in result.stdout
    assert "last-verified: 20261222" in (repo / ".claude/context/STACK.md").read_text(encoding="utf-8")
    assert "il valore non è un commit del repository" in result.stdout


def test_diagram_index_rejects_string_paths_and_counts_in_stage(repo):
    ancora = git(repo, "rev-parse", "HEAD")
    scrivi(repo, ".claude/context/diagrams/flusso.mmd", "graph TD\n  a-->b\n")
    indice = repo / ".claude/context/diagrams/indice.json"
    scrivi(repo, ".claude/context/diagrams/indice.json", json.dumps(
        {"diagrammi": [{"sorgente": "flusso.mmd", "covers-paths": "src/**", "last-verified-commit": ancora}]}))
    result = schede(repo)
    assert result.returncode == 1 and "non si legge come" in result.stdout, result.stdout
    assert "percorso coperto `s`" not in result.stdout
    indice.write_text(json.dumps({"diagrammi": [{"sorgente": "flusso.mmd", "covers-paths": ["src/**"],
                                                 "last-verified-commit": ancora}]}), encoding="utf-8")
    scrivi(repo, ".claude/context/note.md", "# Note\n")
    # Il diagramma guarda il codice: l'aggregato «nessuna con covers-paths» non scatta.
    assert "nessuna con `covers-paths`" not in schede(repo).stdout
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Diagramma")
    scrivi(repo, "src/app.py", "print(4)\n")
    git(repo, "add", "src/app.py")
    result = schede(repo, "--stage")
    assert result.returncode == 1 and "coperto da .claude/context/diagrams/flusso.mmd" in result.stdout, result.stdout


def test_narrative_glob_does_not_silence_a_card_with_covers_paths(repo):
    scrivi(repo, "tools/schede-narrative.txt", "refactor-*.md\n")
    scrivi(repo, ".claude/context/refactor-api.md", "---\ncovers-paths: [src/**]\nlast-verified-commit: 0000000\n---\n# Api\n")
    result = schede(repo)
    assert result.returncode == 1, result.stdout
    assert "refactor-api.md: dichiarata in tools/schede-narrative.txt ma con `covers-paths`" in result.stdout
    assert "refactor-api.md: l'ancora `0000000`" in result.stdout
