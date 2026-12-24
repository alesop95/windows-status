"""Il controllo di anonimizzazione non deve dichiarare pulito ciò che non ha letto."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

RADICE = Path(__file__).resolve().parents[1]
STRUMENTO = RADICE / 'tools/Test-Anonymization.py'
PATTERN = RADICE / '.claude/templates/anonymization/patterns.example.json'


class PerimetroTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.cartella = Path(t.name)

    def controlla(self):
        ambiente = {k: v for k, v in os.environ.items() if k not in ('PYTHONUTF8', 'PYTHONIOENCODING')}
        return subprocess.run([sys.executable, '-B', str(STRUMENTO), '--radice', str(self.cartella),
                               '--patterns', str(PATTERN)], capture_output=True, text=True,
                              encoding='utf-8', errors='replace', env=ambiente)

    def git_init(self):
        subprocess.run(['git', 'init', '-q', str(self.cartella)], check=True)

    def test_git_che_rifiuta_la_cartella(self):
        (self.cartella / 'a.txt').write_text('testo')
        r = self.controlla()
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('git non elenca i file', r.stderr)

    def test_perimetro_vuoto(self):
        self.git_init()
        r = self.controlla()
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('nessun file nel perimetro', r.stderr)

    def test_file_letto_e_caratteri_fuori_dalla_console(self):
        self.git_init()
        (self.cartella / 'a.txt').write_text('indirizzo 8.8.8.8 \u2192 fuori', encoding='utf-8')
        r = self.controlla()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('1 file esaminati', r.stdout)
        self.assertIn('\u2192', r.stdout)

    def test_nome_accentato_viene_letto(self):
        self.git_init()
        (self.cartella / 'citt\u00e0.txt').write_text('indirizzo 8.8.8.8', encoding='utf-8')
        r = self.controlla()
        self.assertIn('8.8.8.8', r.stdout, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
