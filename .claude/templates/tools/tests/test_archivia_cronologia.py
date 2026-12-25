"""archivia-cronologia conserva l'impronta di verifica-ripresa nel file di ripresa (revisione del 2026-12-22).

L'impronta che `verifica-ripresa.py --registra` scrive in fondo al file sta sotto la prima linea:
se finisse nell'archivio, la ripresa successiva non vedrebbe piu' i commit arrivati dopo.
"""

import subprocess
import sys
from pathlib import Path

STRUMENTO = Path(__file__).resolve().parents[1] / "memoria-sessione.py"
IMPRONTA = "<!-- impronta-ripresa\ncommit: abc123\n-->"


def test_impronta_resta_e_cronologia_va_in_archivio(tmp_path):
    (tmp_path / "_notes").mkdir()
    rp = tmp_path / "_notes/RESUME-PROMPT.md"
    rp.write_text("# Stato\n\nTesta corrente.\n\n---\n\n## Ieri\n\nUna nota di cronaca.\n\n" + IMPRONTA + "\n",
                  encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    p = subprocess.run([sys.executable, str(STRUMENTO), "archivia-cronologia", "--radice", str(tmp_path)],
                       capture_output=True, text=True, encoding="utf-8")
    testo = rp.read_text(encoding="utf-8")
    archivi = list((tmp_path / "_notes/ripresa-archivio").glob("*.md"))
    assert IMPRONTA in testo, (p.stdout, p.stderr, testo)
    assert "Una nota di cronaca" not in testo
    assert len(archivi) == 1 and "Una nota di cronaca" in archivi[0].read_text(encoding="utf-8")
    assert "impronta-ripresa" not in archivi[0].read_text(encoding="utf-8")
