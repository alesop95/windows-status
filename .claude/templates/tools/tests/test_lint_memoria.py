"""lint-memoria del pacchetto memoria-di-progetto: quando un commit senza voce è un difetto.

Dalla revisione del 2026-12-22 un oggetto di manutenzione scusa il commit solo se tocca soltanto
il sistema di progetto: con «Strumenti di progetto aggiornati» su src/ il commit resta codice senza
voce. Nessuna prova lo eseguiva; le date dei commit sono fissate perché il controllo lavora per data.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
LINT = TOOLS.parent / "memoria-di-progetto" / "tools" / "lint-memoria.py"


def repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".claude" / "memory").mkdir(parents=True)
    (tmp_path / ".claude" / "memory" / "progress.md").write_text(
        "# Work-log\n\n## 2026-12-01 - Inizio\n\nFile toccati: niente.\n", encoding="utf-8")
    (tmp_path / ".claude" / "templates" / "tools").mkdir(parents=True)
    shutil.copy(TOOLS / "manutenzione.py", tmp_path / ".claude" / "templates" / "tools" / "manutenzione.py")
    commit(tmp_path, "Base", "2026-11-30")


def commit(root, oggetto, data):
    env = dict(os.environ, GIT_AUTHOR_DATE=data + "T12:00:00", GIT_COMMITTER_DATE=data + "T12:00:00")
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.name=x", "-c", "user.email=prova@example.invalid",
                    "commit", "-qm", oggetto], check=True, env=env)


def lint(root):
    return subprocess.run([sys.executable, str(LINT)], cwd=str(root), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def test_manutenzione_del_solo_sistema_non_e_un_difetto(tmp_path):
    repo(tmp_path)
    (tmp_path / ".claude" / "rules").mkdir()
    (tmp_path / ".claude" / "rules" / "r.md").write_text("regola\n", encoding="utf-8")
    commit(tmp_path, "Strumenti di progetto aggiornati", "2026-12-10")
    r = lint(tmp_path)
    assert r.returncode == 0 and "DIFETTO" not in r.stdout and "manutenzione" in r.stdout, r.stdout


def test_oggetto_di_manutenzione_su_codice_resta_un_difetto(tmp_path):
    repo(tmp_path)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
    commit(tmp_path, "Strumenti di progetto aggiornati", "2026-12-10")
    r = lint(tmp_path)
    assert r.returncode == 1 and "commit su CODICE senza voce" in r.stdout, r.stdout


def test_commit_coperto_da_una_voce_piu_recente(tmp_path):
    repo(tmp_path)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
    commit(tmp_path, "Nuova funzione", "2026-12-10")
    wl = tmp_path / ".claude" / "memory" / "progress.md"
    wl.write_text(wl.read_text(encoding="utf-8") + "\n## 2026-12-10 - Funzione\n\nFile toccati: `src/app.py`.\n", encoding="utf-8")
    assert lint(tmp_path).returncode == 0


def test_commit_del_giorno_dopo_suggerisce_la_voce_con_la_data_nuova(tmp_path):
    # Dal 2026-12-23 (L-099): la sessione che passa la mezzanotte.
    repo(tmp_path)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
    commit(tmp_path, "Lavoro notturno", "2026-12-02")
    r = lint(tmp_path)
    assert "nota" in r.stdout and "voce breve datata 2026-12-02" in r.stdout, r.stdout


def test_il_campo_file_vale_in_entrambe_le_forme(tmp_path):
    # Dal 2026-12-23: **File:** del template e File toccati dei progetti.
    repo(tmp_path)
    log = tmp_path / ".claude" / "memory" / "progress.md"
    log.write_text("# Work-log\n\n## 2026-12-01 - Uno\n\n**File:** `a.py`.\n\n## 2026-12-01 - Due\n\nFile toccati: b.py.\n\n"
                   "## 2026-12-01 - Tre\n\nniente.\n", encoding="utf-8")
    r = lint(tmp_path)
    assert r.stdout.count("voce senza l'elenco dei file toccati") == 1 and "Tre" in r.stdout, r.stdout
