"""Prove del kit di postazione: nessun segreto esce, niente viene sovrascritto."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock
import zipfile

FILE = Path(__file__).resolve().parents[1] / 'scripts/postazione/postazione.py'
spec = importlib.util.spec_from_file_location('postazione', FILE)
pos = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pos)


class PostazioneTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)
        self.casa = self.t / 'casa'
        self.radice = self.t / 'progetti'
        conto = self.casa / '.claude-account1'
        conto.mkdir(parents=True)
        (conto / 'CLAUDE.md').write_text('istruzioni', encoding='utf-8')
        (conto / '.credentials.json').write_text('{"accessToken": "x"}', encoding='utf-8')
        (conto / 'settings.json').write_text('{"model": "opus", "hooks": {"a": 1}, "permissions": {}}', encoding='utf-8')
        for nome in pos.BASE:
            (self.radice / nome / 'vuota').mkdir(parents=True)
            (self.radice / nome / 'a.txt').write_text('ciao', encoding='utf-8')
            (self.radice / nome / '.env').write_text('SEGRETO=1', encoding='utf-8')
        for nome, valore in (('CASA', self.casa), ('vscode_utente', lambda: self.t / 'code'),
                             ('esegui', lambda *a, **k: None)):
            p = mock.patch.object(pos, nome, valore)
            p.start()
            self.addCleanup(p.stop)

    def esporta(self):
        pos.esporta(argparse.Namespace(kit=self.t / 'disco/kit', radice=self.radice))
        return self.t / 'disco/kit'

    def test_il_kit_non_porta_credenziali_ne_hook(self):
        kit = self.esporta()
        self.assertEqual(json.loads((kit / 'conf/claude1/settings.json').read_text()), {'model': 'opus'})
        nomi = {p.name for p in kit.rglob('*')}
        self.assertNotIn('.credentials.json', nomi)
        with zipfile.ZipFile(kit / 'progetti/windows-status.zip') as z:
            self.assertIn('windows-status/a.txt', z.namelist())
            self.assertIn('windows-status/vuota/', z.namelist())
            self.assertNotIn('windows-status/.env', z.namelist())

    def test_un_segreto_nella_configurazione_ferma_tutto(self):
        (self.casa / '.claude-account1/CLAUDE.md').write_text('ghp_' + 'a' * 36, encoding='utf-8')
        with self.assertRaises(SystemExit):
            self.esporta()
        self.assertFalse((self.t / 'disco/kit/conf').exists())

    def test_non_scrive_in_una_cartella_altrui(self):
        (self.t / 'disco/kit').mkdir(parents=True)
        (self.t / 'disco/kit/foto.jpg').write_text('x')
        with self.assertRaises(SystemExit):
            self.esporta()

    def test_estrazione_e_seconda_esecuzione(self):
        kit, dest = self.esporta(), self.t / 'dest'
        with mock.patch.object(pos, 'QUI', kit):
            pos.estrai_base(dest)
            (dest / 'windows-status/a.txt').write_text('lavoro')
            pos.estrai_base(dest)
        self.assertEqual((dest / 'windows-status/a.txt').read_text(), 'lavoro')
        self.assertTrue((dest / 'windows-status/vuota').is_dir())

    def test_riporta_non_sovrascrive(self):
        kit = self.esporta()
        a = argparse.Namespace(destinazione=self.radice, progetti=['windows-status'])
        with mock.patch.object(pos, 'QUI', kit):
            pos.riporta(a)
            self.assertTrue((self.t / 'disco/rientro-casa/windows-status/a.txt').exists())
            with self.assertRaises(SystemExit):
                pos.riporta(a)

    def test_percorsi_riscritti(self):
        m = {'casa': 'C:\\Users\\Prova', 'radice': 'E:\\'}
        with mock.patch.object(pos, 'WIN', False):
            esito = pos.adatta('C:/Users/Prova/x "C:\\\\Users\\\\Prova\\\\y" E:\\p E:/q', m, Path('/s'))
        self.assertNotIn('Prova', esito)
        self.assertNotIn('E:', esito)

    def test_windows_con_lettera_occupata_usa_i_percorsi_locali(self):
        m = {'casa': 'C:\\Users\\Prova', 'radice': 'E:\\'}
        with mock.patch.object(pos, 'WIN', True), mock.patch.object(pos, 'lettera_locale', lambda d, m: False):
            esito = pos.adatta('C:/Users/Prova/x E:\\\\p E:\\q E:/r', m, Path('E:/altra'))
        self.assertEqual(esito, f'{self.casa.as_posix()}/x E:/altra/p E:/altra/q E:/altra/r')

    def test_windows_con_lettera_assegnata_la_conserva(self):
        m = {'casa': 'C:\\Users\\Prova', 'radice': 'E:\\'}
        with mock.patch.object(pos, 'lettera_locale', lambda d, m: True):
            self.assertEqual(pos.adatta('E:/r', m, Path('C:/sviluppo')), 'E:/r')

    def test_lettera_solo_da_una_radice_di_disco(self):
        for radice, attesa in (('E:\\', 'E:'), ('d:/', 'D:'), ('E:\\lavoro', None), ('/home/prova', None)):
            self.assertEqual(pos.lettera({'radice': radice}), attesa)

    def test_nessun_valore_di_macchina_negli_script(self):
        """Il profilo e il disco di chi ha scritto gli script non valgono sul PC di arrivo."""
        fisso = re.compile(r"[A-Z]:[\\/]+Users[\\/]+(?!\$)\w|=\s*'[D-Z]:[\\/]", re.I)
        scripts = FILE.parents[1]
        trovati = [f'{p.name}:{n}' for p in scripts.rglob('*') if p.suffix in ('.ps1', '.py', '.txt', '.cmd', '.sh')
                   for n, riga in enumerate(p.read_text(encoding='utf-8-sig', errors='replace').splitlines(), 1)
                   if fisso.search(riga)]
        self.assertEqual(trovati, [])

    def test_settings_con_commenti(self):
        testo = '{\n // nota\n "a": "http://x", /* b */ "c": [1, 2,],\n}'
        self.assertEqual(json.loads(pos.senza_commenti(testo)), {'a': 'http://x', 'c': [1, 2]})

    def test_blocco_nel_profilo_idempotente(self):
        profilo = self.t / '.bashrc'
        profilo.write_text('mio\n')
        blocco = pos.blocco_shell({'account': {'claude': [1], 'codex': [2]}})
        for _ in range(2):
            pos.scrivi_blocco(profilo, blocco)
        testo = profilo.read_text()
        self.assertTrue(testo.startswith('mio\n'))
        self.assertEqual(testo.count('claude-account1()'), 1)
        self.assertIn('codex-account2()', testo)


if __name__ == '__main__':
    unittest.main()
