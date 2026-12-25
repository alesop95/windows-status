"""lint-md-tables guarda solo i Markdown che git vede (L-125, 2026-12-23)."""

import subprocess
import sys
from pathlib import Path

STRUMENTO = Path(__file__).resolve().parents[1] / "lint-md-tables.py"
ROTTA = "| a | b |\n|---|---|\n| uno | due\n"


def test_una_cartella_ignorata_non_si_esamina(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text("clone/\n", encoding="utf-8")
    (tmp_path / "clone").mkdir()
    (tmp_path / "clone" / "terzi.md").write_text(ROTTA, encoding="utf-8")
    (tmp_path / "mio.md").write_text(ROTTA, encoding="utf-8")
    r = subprocess.run([sys.executable, str(STRUMENTO), str(tmp_path)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    assert "mio.md" in r.stdout and "terzi.md" not in r.stdout, r.stdout
    assert "1 file esaminati" in r.stdout
