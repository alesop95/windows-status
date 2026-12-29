"""Il controllo di anonimizzazione che non ha letto niente non dichiara pulito (L-018 di un progetto istanziato)."""

import os
import subprocess
import sys
from pathlib import Path

STRUMENTO = Path(__file__).resolve().parents[2] / "anonymization/tools/Test-Anonymization.py"
PATTERN = STRUMENTO.parents[1] / "patterns.example.json"


def lancia(cartella, **env):
    r = subprocess.run([sys.executable, str(STRUMENTO), "--radice", str(cartella), "--patterns", str(PATTERN)],
                       capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8", **env))
    return r.returncode, r.stdout + r.stderr


def repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return tmp_path


def test_git_che_rifiuta_la_cartella_non_vale_come_pulito(tmp_path):
    r = repo(tmp_path)
    (r / "a.md").write_text("testo\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(r), "add", "a.md"], check=True)
    assert lancia(r)[0] == 0
    (r / ".git" / "config").write_text("[rotto\n", encoding="utf-8")
    rc, uscita = lancia(r)
    assert rc == 2 and "CONTROLLO NON ESEGUITO" in uscita, uscita


def test_un_perimetro_vuoto_non_vale_come_pulito(tmp_path):
    rc, uscita = lancia(repo(tmp_path))
    assert rc == 2 and "nessun file" in uscita, uscita


def test_un_nome_accentato_si_legge(tmp_path):
    r = repo(tmp_path)
    (r / "perché.md").write_text("indirizzo 8.8.8.8\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(r), "add", "-A"], check=True)
    assert "8.8.8.8" in lancia(r)[1]
