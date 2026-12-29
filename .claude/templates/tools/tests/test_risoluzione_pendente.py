"""Una passata successiva deve consegnare ancora una risoluzione firmata in attesa."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(os.environ.get(
    "DIY_ALLINEATORE", Path(__file__).resolve().parents[1] / "allinea-dal-template.py",
))
RULE = ".claude/rules/norma.md"
SIGNATURES = ".claude/allineamento-risolti.json"


class RisoluzionePendente(unittest.TestCase):
    def test_il_contenuto_restera_nella_consegna_fino_al_commit(self):
        space = tempfile.TemporaryDirectory(prefix="firma-pendente-")
        self.addCleanup(space.cleanup)
        root = Path(space.name).resolve()
        template, project = root / "template", root / "progetto"

        def git(repo, *args):
            return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)

        def write(repo, name, content):
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")

        for repo in (template, project):
            repo.mkdir()
            git(repo, "init", "-q")
            git(repo, "config", "user.name", "Fixture")
            git(repo, "config", "user.email", "fixture@example.invalid")
            git(repo, "config", "core.hooksPath", str(root / "nessun-hook"))
        write(template, RULE, "# Regola\n\nFrase del template.\n")
        git(template, "add", "--", RULE)
        git(template, "commit", "-qm", "base del template")
        write(project, RULE, "# Regola\n\nPrima risoluzione locale.\n")

        def align(*options):
            output = root / "report.json"
            subprocess.run([sys.executable, "-B", str(TOOL), "--template", str(template),
                            "--progetto", str(project), "--json", str(output), *options],
                           check=True, capture_output=True)
            rows = json.loads(output.read_bytes())
            return next(row for row in rows if row["file"] == RULE)

        self.assertEqual(align("--risolto", RULE)["esito"], "RISOLTO")
        git(project, "add", "--", RULE, SIGNATURES)
        git(project, "commit", "-qm", "prima risoluzione")
        self.assertNotIn("risoluzione_pendente", align())
        write(project, RULE, "# Regola\n\nSeconda risoluzione locale.\n")
        self.assertEqual(align("--risolto", RULE)["esito"], "RISOLTO")
        pending_row = align("--applica", "--consegna")
        self.assertEqual(pending_row["esito"], "ADATTATO")
        self.assertIs(pending_row.get("risoluzione_pendente"), True)
        pending = json.loads((project / ".git/allineamento-in-sospeso.json").read_bytes())
        self.assertIn(RULE, pending["file"])
        self.assertIn(SIGNATURES, pending["file"])
        git(project, "add", "--", RULE, SIGNATURES)
        git(project, "commit", "-qm", "seconda risoluzione")
        committed = align()
        self.assertEqual(committed["esito"], "ADATTATO")
        self.assertNotIn("risoluzione_pendente", committed)


if __name__ == "__main__":
    unittest.main()
