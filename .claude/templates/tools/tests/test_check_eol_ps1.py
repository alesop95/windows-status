"""check-eol avvisa, senza fermare, per uno script PowerShell non ASCII senza BOM (L-089, 2026-12-23)."""

import subprocess
import sys
from pathlib import Path

STRUMENTO = Path(__file__).resolve().parents[1] / "check-eol.py"


def esegui(cartella):
    return subprocess.run([sys.executable, str(STRUMENTO), str(cartella)], capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def test_solo_il_ps1_non_ascii_senza_bom_riceve_l_avviso(tmp_path):
    (tmp_path / "senza.ps1").write_bytes("# caffè\n".encode("utf-8"))
    (tmp_path / "con.ps1").write_bytes(b"\xef\xbb\xbf" + "# caffè\n".encode("utf-8"))
    (tmp_path / "ascii.ps1").write_bytes(b"# solo ascii\n")
    (tmp_path / "nota.md").write_bytes("caffè\n".encode("utf-8"))
    r = esegui(tmp_path)
    assert r.returncode == 0, r.stdout
    assert r.stdout.count("PS1 SENZA BOM") == 1
    assert "senza.ps1" in r.stdout and "con.ps1" not in r.stdout.split("PS1 SENZA BOM")[1].split("\n")[0]


def test_codifica_persa_solo_sulle_righe_nuove(tmp_path):
    # Dal 2026-12-23 (L-069): avviso, non blocco, e solo sulle righe aggiunte rispetto a HEAD.
    def git(*a):
        subprocess.run(["git", "-C", str(tmp_path), *a], check=True, capture_output=True)
    git("init", "-q")
    (tmp_path / "dati.csv").write_text("vecchio \ufffd dalla fonte\n", encoding="utf-8")
    (tmp_path / "nota.md").write_text("riga buona\n", encoding="utf-8")
    git("add", "-A")
    git("-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-qm", "base")
    r = esegui(tmp_path)
    assert "CODIFICA PERSA" not in r.stdout, r.stdout
    (tmp_path / "nota.md").write_text("riga buona\nc?era una volta\nFunziona? Sì.\nvedi https://x.org/a?b=c\n", encoding="utf-8")
    (tmp_path / "nuovo.md").write_text("testo \ufffd nuovo\n", encoding="utf-8")
    r = esegui(tmp_path)
    assert r.returncode == 0, r.stdout
    assert r.stdout.count("AVVISO CODIFICA PERSA") == 2, r.stdout
    assert "https" not in r.stdout and "dati.csv" not in r.stdout
