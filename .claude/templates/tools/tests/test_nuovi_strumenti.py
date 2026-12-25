"""Prove di nuovi-strumenti.py: l'autotest con le mutazioni e la riga di comando su un repository costruito.

L'autotest esercita le quattro richieste e le lezioni su due repository costruiti, un template
e un progetto, togliendo un raccordo alla volta. Qui si aggiunge ciò che l'autotest non vede:
i codici di uscita della riga di comando, l'idempotenza, cioè che una seconda corsa dia lo
stesso esito e non scriva niente, e il modo --stage letto dalla riga di comando.
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

STRUMENTO = Path(__file__).resolve().parents[1] / "nuovi-strumenti.py"
# Uno strumento che accetta davvero --autotest: un commento non basterebbe.
AUTOTEST = "import sys\nif sys.argv[1:] == [\"--autotest\"]:\n    pass\n"


def carica():
    spec = importlib.util.spec_from_file_location("nuovi_strumenti", STRUMENTO)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def lancia(*args, cwd=None):
    return subprocess.run([sys.executable, str(STRUMENTO), *args], capture_output=True, text=True,
                          encoding="utf-8", cwd=cwd)


class NuoviStrumenti(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="nuovi-strumenti-")
        self.addCleanup(self.tmp.cleanup)
        self.r = Path(self.tmp.name) / "template"
        self.r.mkdir()
        senza_hook = Path(self.tmp.name) / "senza-hook"
        senza_hook.mkdir()
        for a in (("init", "-q"), ("config", "user.name", "prova"), ("config", "user.email", "prova@example.invalid"),
                  ("config", "core.hooksPath", str(senza_hook)), ("config", "core.autocrlf", "false")):
            self.git(*a)
        self.scrivi(".claude/PROMPT-nuovo-progetto.md", "x\n")
        self.scrivi(".claude/memory/progress.md", "# Work-log\n")
        self.scrivi(".claude/templates/parita-client.json", json.dumps(
            {"funzionalita": [], "copertura_speciale": {}, "strumenti_condivisi": [".claude/templates/tools/a.py"]}))
        self.scrivi("docs/RIFERIMENTO.md", "| `a.py` | prova |\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")

    def git(self, *a):
        subprocess.run(["git", "-C", str(self.r), *a], check=True, capture_output=True)

    def scrivi(self, rel, testo):
        f = self.r / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(testo, encoding="utf-8", newline="\n")

    def test_autotest_verde(self):
        r = lancia("--autotest")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("tutto verde", r.stdout)
        self.assertNotIn("FALLITO", r.stdout)

    def test_albero_pulito_esce_zero(self):
        r = lancia("--radice", str(self.r))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("0 unità", r.stdout)

    def test_lacuna_esce_uno_e_seconda_corsa_identica(self):
        self.scrivi(".claude/templates/tools/a.py", AUTOTEST)
        prima = lancia("--radice", str(self.r))
        stato_prima = subprocess.run(["git", "-C", str(self.r), "status", "--porcelain"], capture_output=True, text=True).stdout
        seconda = lancia("--radice", str(self.r))
        stato_dopo = subprocess.run(["git", "-C", str(self.r), "status", "--porcelain"], capture_output=True, text=True).stdout
        self.assertEqual(prima.returncode, 1, prima.stdout)
        self.assertIn("work-log", prima.stdout)
        self.assertEqual(prima.stdout, seconda.stdout)
        self.assertEqual(stato_prima, stato_dopo)

    def test_stage_dalla_riga_di_comando(self):
        self.scrivi(".claude/templates/tools/a.py", AUTOTEST)
        self.scrivi(".claude/memory/progress.md", "# Work-log\n\n## 2026-12-22 - a\n\nCambiato a.py.\n")
        self.assertEqual(lancia("--radice", str(self.r)).returncode, 0)
        self.git("add", ".claude/templates/tools/a.py")
        r = lancia("--radice", str(self.r), "--stage")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.git("add", "-A")
        self.assertEqual(lancia("--radice", str(self.r), "--stage").returncode, 0)

    def test_fuori_da_git_esce_due(self):
        fuori = Path(self.tmp.name) / "vuota"
        fuori.mkdir()
        self.assertEqual(lancia("--radice", str(fuori)).returncode, 2)

    def test_classifica_esclude_prove_e_generati(self):
        m = carica()
        self.assertIsNone(m.classifica(".claude/templates/tools/tests/test_x.py", True, set(), set()))
        self.assertIsNone(m.classifica(".agents/skills/x/SKILL.md", True, set(), set()))
        self.assertIsNone(m.classifica(".claude/templates/llm-local/x.valori.esempio.sh", True, set(), set()))
        self.assertIsNone(m.classifica("tools/fix-dashes.py", True, set(), {"fix-dashes.py"}))
        self.assertEqual(m.classifica(".claude/templates/pkg/skills/s/SKILL.md", True, set(), set())["nome"], "s")
        # Un controllo test-*.py fuori da tests/ è uno strumento, non una prova.
        self.assertEqual(m.classifica(".claude/templates/tools/test-parita.py", True, set(), set())["tipo"], "strumento")

    def test_cambio_di_indentazione_entra_nel_perimetro(self):
        self.scrivi(".claude/templates/tools/a.py", "if 1:\n    pass\n    b = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a")
        self.scrivi(".claude/templates/tools/a.py", "if 1:\n    pass\nb = 1\n")
        r = lancia("--radice", str(self.r))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("1 unità", r.stdout)


if __name__ == "__main__":
    unittest.main()
