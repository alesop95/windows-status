"""Il controllo dei valori privati nei file distribuiti: magazzino dei design system e nomi dei progetti.

I casi stanno nell'autotest dello strumento; qui si eseguono anche nella CI, su Linux e su Windows, e si
prova la riga di comando come la lanciano chiudi e allinea-tutti, qualunque client abbia scritto il file."""

import os
import subprocess
import sys
from pathlib import Path

STRUMENTO = Path(__file__).resolve().parents[1] / "test-identita-personali.py"


def lancia(*argomenti, **ambiente):
    return subprocess.run([sys.executable, "-B", str(STRUMENTO), *argomenti], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8", **ambiente})


def test_autotest_dello_strumento():
    esito = lancia("--autotest")
    assert esito.returncode == 0, "\n".join(r for r in esito.stdout.splitlines() if r.startswith("ROSSO")) + esito.stderr


def test_la_riga_di_comando_ferma_e_non_stampa_il_valore(tmp_path):
    radice, magazzino, casa = tmp_path / "modello", tmp_path / "magazzino", tmp_path / "casa"
    for cartella in (radice / ".claude/rules", radice / "_notes/allineamento", magazzino, casa,
                     tmp_path / "progetto-vicino/.claude"):
        cartella.mkdir(parents=True)
    (tmp_path / "progetto-vicino/.claude/PROJECT-SYSTEM.md").write_text("x\n", encoding="utf-8")
    (radice / "_notes/allineamento/identita-personali.txt").write_text("voce-inesistente-di-prova\n", encoding="utf-8")
    (magazzino / "styles.css").write_text(":root{--x-ink:#1A2B3C}\n", encoding="utf-8")
    regola = radice / ".claude/rules/regola.md"
    ambiente = {"DESIGN_SYSTEMS_DEPOSITO": str(magazzino), "HOME": str(casa), "USERPROFILE": str(casa)}
    regola.write_text("testo pulito\n", encoding="utf-8")
    pulito = lancia("--radice", str(radice), **ambiente)
    assert pulito.returncode == 0, pulito.stdout + pulito.stderr
    regola.write_text("inchiostro #1a2b3c\nvisto in progetto-vicino\n", encoding="utf-8")
    sporco = lancia("--radice", str(radice), **ambiente)
    assert sporco.returncode == 1
    assert "regola.md:1 contiene un colore" in sporco.stdout and "regola.md:2 contiene un nome di progetto" in sporco.stdout
    assert "1a2b3c" not in sporco.stdout.lower() and "progetto-vicino" not in sporco.stdout
