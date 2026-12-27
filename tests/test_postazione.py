"""Prove del kit di postazione: nessun segreto esce, niente viene sovrascritto."""
import argparse
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest import mock
import zipfile

FILE = Path(__file__).resolve().parents[1] / 'scripts/postazione/postazione.py'
spec = importlib.util.spec_from_file_location('postazione', FILE)
pos = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pos)
ESEGUI = pos.esegui
ESEGUI = pos.esegui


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
                             ('esegui', lambda *a, **k: subprocess.CompletedProcess(a, 127, '', ''))):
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
        fisso = re.compile(r"[A-Z]:[\\/]+Users[\\/]+(?!\$)\w|[\"'][D-W]:[\\/]", re.I)
        for errore in ("$T = 'E:\\p'", '$T = "E:\\p"', "Join-Path 'E:\\p' 'x'", "@('E:\\a')", "Path('E:/')", 'C:\\Users\\nome'):
            self.assertTrue(fisso.search(errore), errore)
        progetto = FILE.parents[2]
        file = [progetto / 'Avvia.ps1', *(p for d in ('scripts', 'tools') for p in (progetto / d).rglob('*'))]
        # Il profilo compilato e' ignorato da git e i valori di questo PC ci stanno apposta.
        trovati = [f'{p.name}:{n}' for p in file
                   if p.suffix in ('.ps1', '.py', '.txt', '.cmd', '.sh', '.json') and p.name != 'profilo.json'
                   for n, riga in enumerate(p.read_text(encoding='utf-8-sig', errors='replace').splitlines(), 1)
                   if fisso.search(riga)]
        self.assertEqual(trovati, [])

    def test_script_powershell_leggibili_da_windows(self):
        """PowerShell 5.1 legge come ANSI un file senza BOM: gli accenti a video diventano altri segni."""
        progetto = FILE.parents[2]
        muti = [p.name for p in (progetto / 'Avvia.ps1', *(progetto / 'scripts').rglob('*.ps1'))
                if not p.read_bytes().isascii() and not p.read_bytes().startswith(b'\xef\xbb\xbf')]
        self.assertEqual(muti, [])

    def test_programmi_da_un_elenco_solo(self):
        """Installazione, verifica e kit leggono lo stesso file: un programma non si dimentica in uno dei tre."""
        base = json.loads((FILE.parent / 'programmi.json').read_text(encoding='utf-8'))['base']
        self.assertIn('Gitleaks.Gitleaks', [p['winget'] for p in base])
        self.assertTrue(all(p['comando'] and p['winget'] and p['serve'] for p in base))
        avvia = (FILE.parent / 'avvia.ps1').read_text(encoding='utf-8')
        self.assertIn('programmi.json', avvia)
        self.assertFalse([p['winget'] for p in base if p['winget'] in avvia])
        self.assertTrue((self.esporta() / 'programmi.json').exists())

    def verifica_dal_repository(self, assenti=(), win=True):
        uscita = io.StringIO()
        a = argparse.Namespace(destinazione=self.radice)
        with mock.patch.object(pos.shutil, 'which', lambda c: None if c in assenti else c), \
                mock.patch.object(pos, 'WIN', win), contextlib.redirect_stdout(uscita):
            codice = pos.verifica(a, pos.macchina_senza_kit())
        return codice, uscita.getvalue()

    def test_verifica_senza_kit_dice_che_cosa_manca(self):
        codice, testo = self.verifica_dal_repository(assenti=('gitleaks', 'ffmpeg'))
        self.assertEqual(codice, 1)
        self.assertRegex(testo, r'\[ \] programma gitleaks: .*--id Gitleaks\.Gitleaks')
        self.assertIn('[x] programma git\n', testo)
        self.assertIn('[ ] chiudi cerca password e chiavi', testo)
        self.assertIn('[x] claude-account1: login fatto', testo)
        self.assertIn('[ ] nessun account codex su questo PC', testo)
        self.assertRegex(testo, r'  ffmpeg: .*--id Gyan\.FFmpeg')

    def test_verifica_su_linux_e_su_cartella_assente(self):
        self.assertNotIn('winget', self.verifica_dal_repository(assenti=('gitleaks', 'ffmpeg'), win=False)[1])
        self.radice = self.t / 'non-ancora'
        codice, testo = self.verifica_dal_repository()
        self.assertEqual(codice, 1)
        self.assertIn('non esiste ancora', testo)

    def test_programma_assente_e_un_esito(self):
        self.assertEqual(ESEGUI('programma-che-non-esiste', cattura=True).returncode, 127)

    def test_avvisi_su_controlli_che_non_girano(self):
        p = self.radice / 'windows-status'
        (p / '.git').mkdir()
        (p / 'tools').mkdir()
        (p / 'tools/chiudi-sessione.ps1').write_text('')
        (p / '.mcp.json').write_text(json.dumps({'<nome-server>': 'Q:\\manca\\x.exe', 'b': 'https://esempio.it'}))
        hook = mock.Mock(stdout='Q:\\altro\\.githooks\n', stderr='', returncode=0)
        with mock.patch.object(pos, 'esegui', lambda *a, **k: hook), mock.patch.object(pos, 'WIN', True):
            testo = '\n'.join(pos.avvisi_progetti(self.radice))
            self.assertIn('Q:\\altro\\.githooks, che qui non esiste', testo)
            self.assertIn('assenti qui: Q:/manca/x.exe', testo)
            self.assertIn('server mai compilato', testo)
            self.assertIn('allineando al template: windows-status', testo)
            (p / 'tools/presidio-segreti.py').write_text('')
            self.assertNotIn('nessun controllo di password', '\n'.join(pos.avvisi_progetti(self.radice)))
            # Un progetto mai allineato non ha chiudi: resta scoperto e va nominato. La sola copia fra i modelli non gira.
            q = self.radice / 'mai-allineato'
            (q / '.git').mkdir(parents=True)
            (q / '.claude/templates/tools').mkdir(parents=True)
            (q / '.claude/templates/tools/presidio-segreti.py').write_text('')
            self.assertIn('allineando al template: mai-allineato', '\n'.join(pos.avvisi_progetti(self.radice)))

    def test_avvisi_su_copie_git_rotte(self):
        def git(p, *a):
            subprocess.run(['git', '-C', str(p), '-c', 'user.name=prova', '-c', 'user.email=prova', '-c', 'commit.gpgsign=false',
                            '-c', 'core.hooksPath=', *a], check=True, capture_output=True)
        base = self.radice / 'copie'
        for nome in ('nuovo', 'sano', 'ref-persa', 'oggetti-persi', 'collegato', 'orfano'):
            p = base / nome
            p.mkdir(parents=True)
            git(p, 'init', '-q', '-b', 'main')
            if nome != 'nuovo':
                git(p, 'commit', '-q', '--allow-empty', '-m', 'uno')
                primo = subprocess.run(['git', '-C', str(p), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
                git(p, 'commit', '-q', '--allow-empty', '-m', 'due')
            if nome == 'ref-persa':
                (p / '.git/refs/heads/main').unlink()
            if nome == 'oggetti-persi':
                oggetto = p / '.git/objects' / primo[:2] / primo[2:]
                oggetto.chmod(0o600)
                oggetto.unlink()
            if nome == 'orfano':
                git(p, 'checkout', '-q', '--orphan', 'pagine')
            if nome == 'collegato':
                (p / '.git').rename(p / 'via')
                (p / '.git').write_text('gitdir: Q:/assente\n')
        with mock.patch.object(pos, 'esegui', ESEGUI):
            testo = '\n'.join(pos.avvisi_progetti(base))
            with mock.patch.dict('os.environ', GIT_TEST_ASSUME_DIFFERENT_OWNER='1', GIT_CONFIG_GLOBAL=str(self.t / 'assente')):
                self.assertEqual(pos.avvisi_progetti(base), [pos.ALTRUI])
        self.assertIn('ref-persa: storia git incompleta', testo)
        self.assertIn('oggetti-persi: storia git incompleta', testo)
        self.assertIn('collegato: git non riconosce', testo)
        self.assertNotIn('nuovo:', testo)
        self.assertNotIn('sano:', testo)
        self.assertNotIn('orfano:', testo)

    def test_gancio(self):
        """Senza elenco non si attiva, perche' bloccherebbe ogni commit; un gancio altrui non si tocca."""
        tpl = self.radice / 'template-claude-developing'
        modello = tpl / '.claude/templates/gancio-globale/hooks/pre-commit'
        modello.parent.mkdir(parents=True)
        modello.write_text('#!/bin/sh\n')
        (modello.parent / 'commit-msg').write_text('nuovo')
        comandi = []

        def git(*a, **k):
            comandi.append(a)
            return mock.Mock(stdout=self.attuale, returncode=0)
        self.attuale = ''
        with mock.patch.object(pos, 'esegui', git), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(pos.gancio(self.radice), 1)
            self.assertEqual(comandi, [])
            (tpl / '_notes/allineamento').mkdir(parents=True)
            (tpl / '_notes/allineamento/identita-personali.txt').write_text('voce')
            # Il solo elenco del template fermerebbe ogni commit dei progetti personali.
            self.assertEqual(pos.gancio(self.radice), 1)
            self.assertEqual(comandi, [])
            (self.radice / 'windows-status/_notes').mkdir()
            (self.radice / 'windows-status/_notes/identita-macchina.txt').write_text('ambito: azienda\nlavoro: @azienda.example\n')
            # Senza voci personali direbbe pulito nei progetti di lavoro; un elenco gia' presente si guarda lo stesso.
            (tpl / '_notes/allineamento/identita-personali.txt').write_text('# vuoto')
            self.assertEqual(pos.gancio(self.radice), 1)
            (tpl / '_notes/allineamento/identita-personali.txt').write_text('voce')
            (self.casa / '.config').mkdir(exist_ok=True)
            (self.casa / '.config/identita-personali.txt').write_text('voce')
            self.assertEqual(pos.gancio(self.radice), 1)
            (self.casa / '.config/identita-personali.txt').unlink()
            self.assertEqual(comandi, [])
            self.attuale = 'C:/altro'
            self.assertEqual(pos.gancio(self.radice), 1)
            self.assertFalse((self.casa / '.githooks').exists())
            self.attuale = ''
            (self.casa / '.githooks').mkdir()
            (self.casa / '.githooks/commit-msg').write_text('vecchio')
            self.assertEqual(pos.gancio(self.radice), 0)
        self.assertEqual((self.casa / '.githooks/commit-msg').read_text(), 'nuovo')
        self.assertEqual([p.read_text() for p in (self.casa / '.githooks').glob('commit-msg?*')], ['vecchio'])
        self.assertEqual(comandi[-1][-1], (self.casa / '.githooks').as_posix())
        self.assertEqual((self.casa / '.config/identita-personali.txt').read_text(), 'ambito: azienda\nlavoro: @azienda.example\n\nvoce')

    def test_questo_progetto_cerca_i_segreti(self):
        """chiudi esegue solo i controlli in tools/: senza questa copia li salta senza dirlo."""
        self.assertTrue((FILE.parents[2] / 'tools/presidio-segreti.py').is_file())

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
