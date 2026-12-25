"""I file del solo bundle trovati in un progetto si tolgono (L-006 di un progetto istanziato).

Con PROMPT-nuovo-progetto.md presente, chiudi-sessione prende il progetto per il template e lancia
controlli che li' falliscono sempre. Una copia intatta esce come RIMOSSO e con --rimuovi sparisce;
una copia cambiata resta e si segnala.
"""

import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
TEMPLATE = TOOLS.parents[2]
STRUMENTO = TOOLS / "allinea-dal-template.py"
PROMPT = ".claude/PROMPT-nuovo-progetto.md"


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def progetto(tmp_path, testo: bytes):
    (tmp_path / ".claude").mkdir()
    (tmp_path / PROMPT).write_bytes(testo)
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-qm", "base")


def allinea(tmp_path):
    return subprocess.run([sys.executable, str(STRUMENTO), "--template", str(TEMPLATE), "--progetto", str(tmp_path),
                           "--applica", "--rimuovi"], capture_output=True, text=True, encoding="utf-8",
                          errors="replace")


def test_copia_intatta_si_toglie(tmp_path):
    progetto(tmp_path, git(TEMPLATE, "show", "HEAD:" + PROMPT).stdout)
    allinea(tmp_path)
    assert not (tmp_path / PROMPT).exists()


def test_copia_cambiata_resta_e_si_segnala(tmp_path):
    progetto(tmp_path, b"# scritto a mano nel progetto\n")
    uscita = allinea(tmp_path).stdout
    assert (tmp_path / PROMPT).exists()
    assert "PROMPT-nuovo-progetto.md" in uscita
