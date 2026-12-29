"""Prove del kit di postazione: nessun segreto esce, niente viene sovrascritto."""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

FILE = Path(__file__).resolve().parents[1] / 'scripts/postazione/postazione.py'
spec = importlib.util.spec_from_file_location('postazione', FILE)
pos = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pos)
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
        ambiente = mock.patch.dict(os.environ)
        ambiente.start()
        self.addCleanup(ambiente.stop)
        os.environ.pop('DESIGN_SYSTEMS_DEPOSITO', None)

    def esporta(self):
        pos.esporta(argparse.Namespace(kit=self.t / 'disco/kit', radice=self.radice))
        return self.t / 'disco/kit'

    def test_il_kit_non_porta_credenziali_ne_hook(self):
        kit = self.esporta()
        self.assertEqual(json.loads((kit / 'conf/claude1/settings.json').read_text()), {'model': 'opus'})
        self.assertTrue((kit / 'installa-msi.ps1').is_file())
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

    def prepara_snapshot(self):
        """Lo snapshot completo sul disco, con quello che il kit lascia fuori."""
        s = self.t / 'disco/backup-sviluppo/2026-01-01/10-00-00'
        for nome, extra in (('windows-status', 'snapshots/pc/software.json'),
                            ('template-claude-developing', '_notes/archivio/x.md')):
            for r in ('a.txt', '.env', 'cancellato.txt', extra):
                (s / nome / r).parent.mkdir(parents=True, exist_ok=True)
                (s / nome / r).write_text('base', encoding='utf-8')
        return s

    def test_il_rientro_non_cancella_cio_che_il_kit_non_porta(self):
        kit, s = self.esporta(), self.prepara_snapshot()
        with mock.patch.object(pos, 'QUI', kit), contextlib.redirect_stdout(io.StringIO()):
            pos.estrai_base(self.t / 'casa-nuova')
            pos.riporta(argparse.Namespace(destinazione=self.t / 'casa-nuova', progetti=list(pos.BASE), snapshot=None))
        for nome in pos.BASE:
            tornati = {p.relative_to(self.t / 'disco/rientro-casa' / nome).as_posix()
                       for p in (self.t / 'disco/rientro-casa' / nome).rglob('*') if p.is_file()}
            base = {p.relative_to(s / nome).as_posix() for p in (s / nome).rglob('*') if p.is_file()}
            # Cio' che manca perche' tolto davvero resta tolto; tutto il resto torna.
            self.assertEqual(base - tornati, {'cancellato.txt'})
            self.assertEqual((self.t / 'disco/rientro-casa' / nome / 'a.txt').read_text(), 'ciao')

    def test_riporta_controlla_tutto_prima_di_copiare(self):
        (self.radice / 'uno').mkdir()
        with mock.patch.object(pos, 'QUI', self.t / 'disco/kit'):
            with self.assertRaises(SystemExit) as e:
                pos.riporta(argparse.Namespace(destinazione=self.radice, progetti=['uno', 'duee', 'windows-status'], snapshot=None))
        self.assertIn('duee', str(e.exception))
        self.assertIn('git push', str(e.exception))
        self.assertFalse((self.t / 'disco/rientro-casa').exists())

    @unittest.skipUnless(pos.WIN, 'il comando e\' per PowerShell')
    def test_il_comando_del_rientro_trova_il_disco_da_solo(self):
        (self.radice / 'uno').mkdir()
        (self.t / 'disco').mkdir()
        with mock.patch.object(pos, 'QUI', self.t / 'disco/kit'), contextlib.redirect_stdout(io.StringIO()):
            pos.riporta(argparse.Namespace(destinazione=self.radice, progetti=['uno'], snapshot=None))
        comando = (self.t / 'disco/rientro-casa/COMANDO-RIENTRO.txt').read_text(encoding='utf-8')
        (self.t / 'Rientro-Sviluppo.ps1').write_text(
            'param($Azione, $CartellaLavoro, [string[]]$Progetti) "$Azione|$(Test-Path -LiteralPath $CartellaLavoro\\uno)|$Progetti"')
        def lancia():
            return subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', comando],
                                  cwd=self.t, capture_output=True, text=True)
        r = lancia()
        self.assertEqual(r.stdout.strip(), 'Anteprima|True|uno', r.stderr)
        (self.t / 'disco/rientro-casa').rename(self.t / 'disco/altrove')
        r = lancia()
        self.assertEqual(r.stdout.strip(), '')
        self.assertNotEqual(r.returncode, 0)

    def test_il_comando_elenca_anche_i_progetti_riportati_prima(self):
        for n in ('uno', 'due'):
            (self.radice / n).mkdir()
        (self.t / 'disco/rientro-casa/vecchio.copia').mkdir(parents=True)
        with mock.patch.object(pos, 'QUI', self.t / 'disco/kit'), contextlib.redirect_stdout(io.StringIO()):
            for n in ('uno', 'due'):
                pos.riporta(argparse.Namespace(destinazione=self.radice, progetti=[n], snapshot=None))
        self.assertTrue((self.t / 'disco/rientro-casa/COMANDO-RIENTRO.txt').read_text().rstrip().endswith("-Progetti 'due', 'uno'"))

    def test_il_nome_con_altre_maiuscole_resta_protetto(self):
        kit = self.esporta()
        self.prepara_snapshot()
        with mock.patch.object(pos, 'QUI', kit), contextlib.redirect_stdout(io.StringIO()):
            pos.riporta(argparse.Namespace(destinazione=self.radice, progetti=['Windows-Status'], snapshot=None))
        self.assertTrue((self.t / 'disco/rientro-casa/windows-status/snapshots/pc/software.json').is_file())

    def test_un_kit_piu_vecchio_dello_snapshot_non_rientra(self):
        kit, s = self.esporta(), self.prepara_snapshot()
        s.parent.rename(s.parents[1] / '2999-01-01')
        with mock.patch.object(pos, 'QUI', kit), self.assertRaises(SystemExit) as e:
            pos.riporta(argparse.Namespace(destinazione=self.radice, progetti=['windows-status'], snapshot=None))
        self.assertIn('vecchio', str(e.exception))

    def test_ricreare_il_kit_non_ne_ringiovanisce_la_data(self):
        kit, dest, s = self.esporta(), self.t / 'casa-nuova', self.prepara_snapshot()
        archivio = kit / 'progetti/windows-status.zip'
        pos.os.utime(archivio, (0, 0))
        with mock.patch.object(pos, 'QUI', kit), contextlib.redirect_stdout(io.StringIO()):
            pos.estrai_base(dest)
            pos.os.utime(archivio)
            self.assertTrue(pos.kit_piu_vecchio(dest, 'windows-status', s))
            self.assertFalse(pos.kit_piu_vecchio(self.radice, 'windows-status', s))

    @unittest.skipUnless((FILE.parents[3] / 'sync-dev/Config-sync-dev.ps1').is_file(), 'serve sync-dev accanto')
    def test_cio_che_il_kit_scarta_lo_scarta_anche_il_backup(self):
        """Una cartella esclusa solo di qui risulterebbe cancellata al ritorno."""
        testo = (FILE.parents[3] / 'sync-dev/Config-sync-dev.ps1').read_text(encoding='utf-8-sig')
        esclusi = set(re.findall(r"'([^']+)'", re.search(r'\$ExcludeDirs\s*=\s*@\((.*?)\n\)', testo, re.S)[1]))
        self.assertEqual(pos.RIGENERABILI - esclusi, set())

    def test_percorsi_lunghi_e_copia_che_fallisce(self):
        s = self.t / 'disco/backup-sviluppo/2026-01-01/10-00-00'
        fondo = pos.lungo(s / 'lungo' / ('a' * 120) / ('b' * 120))
        fondo.mkdir(parents=True)
        (fondo / 'c.txt').write_text('x')
        for nome in ('altro', 'rotto'):
            (s / nome).mkdir()
        vero = pos.copia_albero
        a = argparse.Namespace(destinazione=self.t / 'dest', progetti=['rotto', 'lungo', 'altro'], tutti=False, snapshot=s)

        def cade(src, dst):
            if src.name == 'rotto':
                raise OSError('guasto di prova')
            vero(src, dst)
        self.addCleanup(lambda: pos.shutil.rmtree(pos.lungo(self.t / 'dest'), ignore_errors=True))
        self.addCleanup(lambda: pos.shutil.rmtree(pos.lungo(s), ignore_errors=True))
        uscita = io.StringIO()
        with mock.patch.object(pos, 'copia_albero', cade), contextlib.redirect_stdout(uscita):
            pos.copia(a, {'repo': {}})
        self.assertIn('rotto: copia NON riuscita', uscita.getvalue())
        self.assertTrue(pos.lungo(self.t / 'dest/lungo' / ('a' * 120) / ('b' * 120) / 'c.txt').is_file())
        self.assertTrue((self.t / 'dest/altro').is_dir())

    def test_riporta_non_sovrascrive(self):
        kit = self.esporta()
        self.prepara_snapshot()
        a = argparse.Namespace(destinazione=self.radice, progetti=['windows-status'], snapshot=None)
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

    def test_verifica_distingue_la_chiave_ssh_dall_accesso_di_gh(self):
        for codice, conto, atteso in ((0, 'io', '[x] gh: accesso'), (1, 'io', '[ ] gh: accesso'), (0, 'altro', 'è altro, la chiave SSH è di io')):
            finto = lambda *a, **k: mock.Mock(returncode=codice if a[0] == 'gh' else 0, stdout='',
                                              stderr=f'Logged in to github.com account {conto} (keyring)' if a[0] == 'gh'
                                              else "Hi io! You've successfully authenticated")
            with mock.patch.object(pos, 'esegui', finto):
                testo = self.verifica_dal_repository()[1]
            self.assertIn('[x] GitHub risponde', testo)
            self.assertIn(atteso, testo)
            self.assertEqual('gh auth login' in testo, codice == 1)

    def test_pacchetti_python_assenti_o_visti_solo_da_un_app(self):
        vero = self.t / 'Roaming/x/__init__.py'
        app = self.t / 'Packages/App/LocalCache/Roaming/x/__init__.py'
        for origine, stato, atteso in ((vero, '', '[x] pacchetto Python ruff'), (None, 'assente', '[ ] pacchetto Python ruff'),
                                       (app, 'app', '[?] pacchetto Python ruff')):
            spec = origine and mock.Mock(origin=str(origine))
            with mock.patch.object(pos.importlib.util, 'find_spec', lambda m: spec):
                self.assertEqual({s for _, s in pos.pacchetti_python()}, {stato})
                self.assertIn(atteso, self.verifica_dal_repository()[1])
                # Un'installazione che lascia il pacchetto dov'era non e' riuscita, anche se pip dice 0.
                finto = mock.Mock(return_value=mock.Mock(returncode=0))
                with mock.patch.object(pos, 'esegui', finto), mock.patch.object(pos, 'conferma', lambda d: True), \
                        contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(pos.installa_pacchetti(), 1 if stato else 0)
                self.assertEqual(finto.called, bool(stato))

    def test_primo_pacchetto_su_un_pc_vergine(self):
        """La cartella dei pacchetti dell'utente nasce con l'installazione: va trovata senza riaprire Python."""
        nuova = self.t / 'utente'
        modulo = [{'modulo': 'pacchetto_di_prova_xyz', 'pacchetto': 'xyz', 'serve': 'prova'}]

        def pip(*a, **k):
            nuova.mkdir()
            (nuova / 'pacchetto_di_prova_xyz.py').write_text('')
            return mock.Mock(returncode=0)
        with mock.patch.object(pos, 'esegui', pip), mock.patch.object(pos, 'conferma', lambda d: True), \
                mock.patch.object(pos, 'leggi', lambda p: {'python': modulo}), mock.patch.object(sys, 'path', list(sys.path)), \
                mock.patch.object(pos.site, 'getusersitepackages', lambda: str(nuova)):
            self.assertEqual(pos.installa_pacchetti(), 0)

    def test_verifica_su_linux_e_su_cartella_assente(self):
        self.assertNotIn('winget', self.verifica_dal_repository(assenti=('gitleaks', 'ffmpeg'), win=False)[1])
        self.radice = self.t / 'non-ancora'
        codice, testo = self.verifica_dal_repository()
        self.assertEqual(codice, 1)
        self.assertIn('non esiste ancora', testo)

    def prepara_documenti(self, installate, ultima='2.0.0'):
        """Magazzino con un design inventato, un carattere finto nel pacchetto e uno strumento Craft finto."""
        design = self.casa / '.design-systems/uno'
        design.mkdir(parents=True)
        (design / 'SKILL.md').write_text('')
        (design / 'craft-stile.json').write_text('{"font_titoli": "Prova Slab", "font_testo": "Assente", "nome": "uno"}')
        fonti = self.radice / 'template-claude-developing/_notes/design-systems/uno/fonts'
        fonti.mkdir(parents=True)
        nome = 'Prova Slab Bold'.encode('utf-16-be')
        (fonti / 'prova.ttf').write_bytes(
            struct.pack('>IHHHH', 0x10000, 1, 0, 0, 0) + struct.pack('>4sIII', b'name', 0, 28, 0)
            + struct.pack('>3H', 0, 1, 18) + struct.pack('>6H', 3, 1, 0x409, 4, len(nome), 0) + nome)
        tool = self.radice / 'template-claude-developing/.claude/templates/craft-apps/tools/craft-apps.py'
        tool.parent.mkdir(parents=True)
        tool.write_text(f"""
from pathlib import Path
APPS = {{a: (a, a, a) for a in ('wordcraft', 'deckcraft', 'pdfcraft', 'altra', 'launcher')}}
DI_TERZI = {{'terza': ('altri/terza', 'Terza')}}
ORG, API = 'org', 'https://api.github.com/repos/{{org}}/{{repo}}/releases/latest'
INSTALLATE, ULTIMA = {installate!r}, {ultima!r}
def sistema(): return 'windows'
def architettura(s): return 'x64'
def canale_predefinito(s): return 'portable'
def cartella_portatile(): return Path({str(self.t / 'CraftApps')!r})
def versione_installata(a, s): return INSTALLATE.get(a, (None, None))
def trova_cli(a, s): return INSTALLATE.get(a, (None, None))[1]
def nome_asset(prefisso, versione, sistema, arch, canale): return f'{{prefisso}}-{{versione}}.{{canale}}'
def rilascio(repo):
    if not ULTIMA: raise SystemExit('quota')
    nome = f'{{repo.split("/")[-1]}}-{{ULTIMA}}.msi'
    return {{'tag_name': 'v' + ULTIMA, 'assets': [{{'name': nome, 'browser_download_url': API.format(org=ORG, repo=repo) + '#' + nome}}]}}
def peso_asset(r, prefisso, *a): return '-' if prefisso == SENZA_FILE else '9 MB'
SENZA_FILE = None
def somme(r): return {{a['name']: 'impronta di ' + a['name'] for a in r['assets']}}
def scarica(url, file, atteso):
    file.write_text(url + ' ' + atteso)
    return file
""", encoding='utf-8')
        return tool

    def test_la_verifica_segnala_cio_che_serve_ai_documenti(self):
        """Il 29/12 mancavano applicazioni, caratteri e design predefinito, e Kv non ne diceva niente."""
        portatile = str(self.t / 'CraftApps/a/a-cli.exe')
        self.prepara_documenti({'wordcraft': ('2.0.0', portatile), 'deckcraft': ('1.0.0', portatile)})
        with mock.patch.object(pos, 'caratteri_presenti', lambda: ['Prova', 'Prova Slabby']):
            codice, testo = self.verifica_dal_repository()
        self.assertEqual(codice, 1)
        self.assertIn('[ ] design system predefinito dei documenti: voce Kd', testo)
        self.assertIn('[ ] carattere Prova Slab: voce Kd', testo)
        self.assertIn('[ ] carattere Assente: il design system lo chiede e non lo contiene', testo)
        self.assertIn('[x] applicazione wordcraft 2.0.0\n', testo)
        self.assertIn("[x] applicazione deckcraft 1.0.0: c'e' la 2.0.0, voce Kd", testo)
        self.assertIn('[ ] applicazione pdfcraft', testo)
        self.assertIn('[ ] applicazioni della suite ArtCraft: mancano pdfcraft, altra, terza; copie portabili', testo)
        (self.casa / '.design-systems/predefinito.txt').write_text('uno\n')
        with mock.patch.object(pos, 'caratteri_presenti', lambda: ['Prova Slab Bold', 'Assente']):
            testo = self.verifica_dal_repository()[1]
        self.assertIn('[x] design system predefinito', testo)
        self.assertNotIn('] carattere', testo)

    def test_verifica_senza_rete_e_con_la_copia_privata_di_un_app(self):
        app = self.t / 'Packages/App/LocalCache/Local/CraftApps/a-cli.exe'
        self.prepara_documenti({'wordcraft': ('1.0.0', str(app)), 'deckcraft': ('1.0.0', 'C:/x/a.exe')}, ultima=None)
        with mock.patch.object(pos, 'caratteri_presenti', lambda: []):
            testo = self.verifica_dal_repository()[1]
        self.assertIn('[?] applicazione wordcraft', testo)
        self.assertIn('[x] applicazione deckcraft 1.0.0: ultima versione non letta', testo)

    def test_la_verifica_pretende_la_suite_come_sul_pc_di_partenza(self):
        """Il 29/12 le applicazioni erano copie portabili, senza launcher, e Kv dava tutto a posto."""
        tutte = ('wordcraft', 'deckcraft', 'pdfcraft', 'altra', 'terza')
        portatile, vera = str(self.t / 'CraftApps/a/a-cli.exe'), 'C:/Program Files/a/a-cli.exe'
        for dove, launcher, atteso in (
                (portatile, True, '[ ] applicazioni della suite ArtCraft: copie portabili invece di quelle di Windows: ' + ', '.join(tutte)),
                (vera, False, '[ ] ArtCraft Launcher'),
                (vera, True, '[x] applicazioni della suite ArtCraft: 5 su 5')):
            shutil.rmtree(self.casa / '.design-systems', ignore_errors=True)
            shutil.rmtree(self.radice / pos.BASE[1], ignore_errors=True)
            self.prepara_documenti({a: ('2.0.0', dove) for a in tutte})
            with mock.patch.object(pos, 'programma_registrato', lambda n: launcher), \
                    mock.patch.object(pos, 'caratteri_presenti', lambda: []):
                testo = self.verifica_dal_repository()[1]
            self.assertIn(atteso, testo)
            self.assertIn(f'[{"x" if launcher else " "}] ArtCraft Launcher', testo)

    def test_un_carattere_rovinato_o_un_solo_stile_non_ingannano(self):
        self.prepara_documenti({'wordcraft': ('1.0.0', 'C:/Program Files/w/w.exe')})
        (self.radice / 'template-claude-developing/_notes/design-systems/uno/fonts/rotto.ttf').write_bytes(b'\0' * 9)
        with mock.patch.object(pos, 'caratteri_presenti', lambda: ['Prova Slab Light', 'Assente']):
            testo = self.verifica_dal_repository()[1]
        self.assertIn('illeggibile', testo)
        self.assertIn('[ ] carattere Prova Slab: voce Kd', testo)
        self.assertIn("wordcraft 1.0.0: c'e' la 2.0.0, dal launcher ArtCraft", testo)

    def documenti(self, tutte=False, si=True, app=False, win=False, launcher=True, firme='Valid', codice_msi=0, uac=(0,), domanda=None, parziale=None):
        """Restituisce esito, comandi lanciati, caratteri messi e testo; `si` puo' essere una risposta per domanda."""
        self.installati = []
        lanci, messi, uscita, risposte, uac = [], [], io.StringIO(), iter(si if isinstance(si, tuple) else ()), list(uac)

        def esegui(*a, **k):
            lanci.append(a)
            if a[0] != 'powershell':
                return mock.Mock(returncode=0)
            cartella = Path(a[a.index('-Cartella') + 1])
            voci = json.loads((cartella / 'elenco.json').read_text(encoding='utf-8'))
            if '-Firme' in a:
                pos.scrivi_json(cartella / 'firme.json', {v['nome']: 'Valid' if 'terza' not in v['nome'] else firme for v in voci}
                                if isinstance(firme, str) else firme)
                return mock.Mock(returncode=0)
            esito = uac.pop(0)
            if parziale:
                pos.scrivi_json(cartella / 'esito.json', {parziale: 0})
            if not esito:
                self.installati = voci
                pos.scrivi_json(cartella / 'esito.json', {v['nome']: codice_msi for v in voci})
            return mock.Mock(returncode=esito)
        with mock.patch.object(pos, 'dentro_un_app', lambda: app), mock.patch.object(pos, 'WIN', win), \
                mock.patch.object(pos, 'programma_registrato', lambda n: launcher), \
                mock.patch.object(pos, 'caratteri_presenti', lambda: ['Assente']), \
                mock.patch.object(pos, 'installa_carattere', messi.append), \
                mock.patch.object(pos, 'conferma', domanda or (lambda d: uscita.write(d + '\n') and (next(risposte) if isinstance(si, tuple) else si))), \
                mock.patch.object(pos, 'esegui', esegui), contextlib.redirect_stdout(uscita):
            codice = pos.documenti(self.radice, tutte)
        return codice, [x for x in lanci if x[0] != 'fc-cache'], [f.name for f in messi], uscita.getvalue()

    def test_documenti_su_linux_installa_i_mancanti_e_aggiorna_i_vecchi(self):
        self.prepara_documenti({'wordcraft': ('2.0.0', str(self.t / 'CraftApps/w/w.exe')), 'deckcraft': ('1.0.0', str(self.t / 'CraftApps/d/d.exe'))})
        codice, lanci, messi, testo = self.documenti()
        self.assertEqual((codice, messi), (0, ['prova.ttf']))
        self.assertEqual(pos.design_predefinito(), 'uno')
        self.assertEqual(lanci[0][2:4], ('installa', '--cartella'))
        self.assertEqual(lanci[0][5:], ('deckcraft', 'pdfcraft'))
        self.assertIn('deckcraft 2.0.0 (9 MB)', testo)
        self.assertEqual(self.documenti(tutte=True)[1][0][5:], ('deckcraft', 'pdfcraft', 'altra'))

    def test_documenti_su_windows_rifa_la_suite_del_pc_di_partenza(self):
        """Launcher, poi tutte le applicazioni con i loro installatori: una copia portabile non basta."""
        self.prepara_documenti({'wordcraft': ('2.0.0', str(self.t / 'CraftApps/w/w.exe')), 'deckcraft': ('1.0.0', 'C:/Program Files/d/d.exe')})
        codice, lanci, _, testo = self.documenti(win=True, launcher=False)
        self.assertEqual(codice, 0)
        self.assertEqual(lanci[0][:2], ('msiexec', '/i'))
        self.assertIn('launcher-2.0.0.msi', str(lanci[0][2]))
        self.assertEqual([v['nome'] for v in self.installati], [a + '-2.0.0.msi' for a in ('wordcraft', 'pdfcraft', 'altra', 'terza')])
        self.assertNotIn('/qn', lanci[0])
        impronta = hashlib.sha256(b'https://api.github.com/repos/altri/terza/releases/latest#terza-2.0.0.msi impronta di terza-2.0.0.msi').hexdigest()
        self.assertEqual(self.installati[-1]['sha256'], impronta)
        self.assertIn('wordcraft 2.0.0, 9 MB, github.com/org/wordcraft', testo)
        self.assertIn('terza 2.0.0, 9 MB, github.com/altri/terza', testo)
        self.assertIn('36 MB in tutto', testo)
        self.assertNotIn(sys.executable, [x[0] for x in lanci])

    def test_documenti_su_windows_chiede_prima_di_ogni_cosa(self):
        self.prepara_documenti({})
        codice, lanci, _, _ = self.documenti(win=True, launcher=False, si=False)
        self.assertEqual((codice, lanci), (1, []))
        # Si' alle ufficiali, no a quelle di altri autori.
        self.documenti(win=True, si=(True, False))
        self.assertNotIn('terza-2.0.0.msi', [v['nome'] for v in self.installati])
        # Senza firma valida si chiede ancora; un'applicazione ufficiale senza firma non si installa affatto.
        testo = self.documenti(win=True, si=(True, True, False), firme='NotSigned')[3]
        self.assertIn('terza-2.0.0.msi (NotSigned)', testo)
        self.assertNotIn('terza-2.0.0.msi', [v['nome'] for v in self.installati])
        codice, _, _, testo = self.documenti(win=True, si=(True, False), firme={})
        self.assertEqual((codice, self.installati), (1, []))
        self.assertIn('wordcraft-2.0.0.msi: firma non valida', testo)

    def test_documenti_su_windows_non_segue_un_file_cambiato_dopo_la_firma(self):
        self.prepara_documenti({})
        def scambia(d):
            if 'Senza una firma valida' in d:
                next(Path(tempfile.gettempdir()).glob(f'craft-{os.getpid()}/terza*.msi')).write_text('scambiato')
            return True
        self.documenti(win=True, firme='NotSigned', domanda=scambia)
        self.assertEqual(len(self.installati), 5)
        self.assertNotEqual(self.installati[-1]['sha256'], hashlib.sha256(b'scambiato').hexdigest())

    def test_documenti_su_windows_senza_launcher_non_offre_quelle_di_altri(self):
        self.prepara_documenti({})
        codice, lanci, _, testo = self.documenti(win=True, launcher=False, si=(False, True))
        self.assertEqual((codice, lanci), (1, []))
        self.assertNotIn('altri autori', testo)

    @unittest.skipUnless(os.name == 'nt', 'permessi di Windows')
    def test_la_cartella_degli_installatori_resta_leggibile_all_utente(self):
        """I file scritti con i privilegi sono di Administrators: con i permessi di TemporaryDirectory l'utente non li legge."""
        self.prepara_documenti({})
        permessi = []
        vera = pos.installa_msi
        with mock.patch.object(pos, 'installa_msi', lambda m, f, c: permessi.append(
                ESEGUI('icacls', c, cattura=True).stdout) or vera(m, f, c)):
            self.documenti(win=True)
        self.assertNotIn('OWNER RIGHTS', permessi[0])
        self.assertIn('(I)', permessi[0])
        self.assertFalse(list(Path(tempfile.gettempdir()).glob(f'craft-{os.getpid()}')))

    def test_documenti_su_windows_non_perde_i_file_se_l_autorizzazione_scade(self):
        self.prepara_documenti({})
        codice, lanci, _, _ = self.documenti(win=True, uac=(5, 0))
        self.assertEqual((codice, len(self.installati)), (0, 5))
        self.assertEqual(self.documenti(win=True, uac=(5,), si=(True, True, False))[0], 1)
        self.assertEqual(self.installati, [])

    def test_documenti_su_windows_legge_gli_esiti_di_un_installazione_interrotta(self):
        self.prepara_documenti({})
        testo = self.documenti(win=True, uac=(1,), parziale='wordcraft-2.0.0.msi')[3]
        self.assertIn('ok      wordcraft-2.0.0.msi', testo)
        self.assertIn('FALLITA pdfcraft-2.0.0.msi: nessun esito', testo)

    def test_documenti_su_windows_dice_che_cosa_non_si_e_installato(self):
        tool = self.prepara_documenti({})
        codice, _, _, testo = self.documenti(win=True, codice_msi=1603)
        self.assertEqual(codice, 1)
        self.assertIn('wordcraft-2.0.0.msi: Windows Installer ha restituito 1603', testo)
        self.assertEqual(self.documenti(win=True, codice_msi=3010)[0], 0)
        tool.write_text(tool.read_text(encoding='utf-8').replace('SENZA_FILE = None', "SENZA_FILE = 'altra'"), encoding='utf-8')
        testo = self.documenti(win=True)[3]
        self.assertIn('altra: nessun installatore per questo PC', testo)
        self.assertNotIn('altra-2.0.0.msi', [v['nome'] for v in self.installati])

    def test_documenti_non_scarica_senza_conferma_ne_da_un_app(self):
        self.prepara_documenti({})
        codice, lanci, messi, _ = self.documenti(app=True)
        self.assertEqual((codice, lanci, messi, pos.design_predefinito()), (1, [], [], None))
        self.assertEqual(self.documenti(si=False)[:2], (1, []))

    def test_documenti_lascia_al_launcher_le_sue_applicazioni(self):
        """Una copia portatile accanto non verrebbe mai usata: vince quella in Program Files."""
        self.prepara_documenti({a: ('1.0.0', 'C:/Program Files/x/x.exe') for a in ('wordcraft', 'deckcraft', 'pdfcraft', 'altra', 'terza')})
        for win in (False, True):
            self.assertEqual(self.documenti(win=win)[:2], (0, []))

    @unittest.skipUnless(os.name == 'nt', 'Windows Installer')
    def test_l_installatore_vero_rifiuta_un_impronta_diversa(self):
        """Lo script gira gia' con i privilegi: un file cambiato dopo lo scaricamento non deve arrivare a msiexec."""
        (self.t / 'con spazi').mkdir()
        file = self.t / 'con spazi/finto.msi'
        file.write_bytes(b'non un msi')
        script = FILE.with_name('installa-msi.ps1')
        for impronta, atteso in (('0' * 64, 'impronta diversa'), (hashlib.sha256(b'non un msi').hexdigest(), 1620)):
            pos.scrivi_json(file.parent / 'elenco.json', [{'nome': file.name, 'sha256': impronta}])
            r = ESEGUI('powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', script, '-Cartella', file.parent, '-Elevato', cattura=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(pos.leggi(file.parent / 'esito.json'), {'finto.msi': atteso})
        # Un file tolto dall'antivirus non ferma gli altri e non cancella gli esiti.
        for opzione, esiti in (('-Elevato', 'esito.json'), ('-Firme', 'firme.json')):
            pos.scrivi_json(file.parent / 'elenco.json', [{'nome': 'sparito.msi', 'sha256': impronta}, {'nome': file.name, 'sha256': '0' * 64}])
            r = ESEGUI('powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', script, '-Cartella', file.parent, opzione, cattura=True)
            letti = pos.leggi(file.parent / esiti)
            self.assertEqual((r.returncode, list(letti)), (0, ['sparito.msi', file.name]), r.stderr)
            self.assertNotIn(letti['sparito.msi'], ('Valid', 0))
        r = ESEGUI('powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', script, '-Cartella', file.parent, '-Firme', cattura=True)
        self.assertNotEqual(pos.leggi(file.parent / 'firme.json').get('finto.msi', 'Valid'), 'Valid', r.stderr)

    @unittest.skipUnless(os.name == 'nt', 'registro di Windows')
    def test_i_programmi_installati_si_riconoscono_nel_registro(self):
        self.assertFalse(pos.programma_registrato('Programma che non esiste'))
        self.assertTrue(pos.programma_registrato('Git'))

    def test_con_due_design_il_predefinito_non_si_indovina(self):
        self.prepara_documenti({})
        altro = self.casa / '.design-systems/due'
        altro.mkdir()
        (altro / 'SKILL.md').write_text('')
        self.assertEqual(self.documenti()[0], 1)
        self.assertIsNone(pos.design_predefinito())
        (self.casa / '.design-systems/predefinito.txt').write_text('due')
        self.assertEqual((self.esporta() / 'conf/design-predefinito.txt').read_text(), 'due')
        self.assertEqual(self.documenti()[0], 0)

    @unittest.skipUnless(os.name == 'nt', 'registro di Windows')
    def test_i_caratteri_di_windows_si_riconoscono_nel_registro(self):
        self.assertTrue(pos.della_famiglia('Consolas', pos.caratteri_presenti()))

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
            if a[0] == 'gitleaks':
                return mock.Mock(returncode=0)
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
            (self.radice / 'windows-status/_notes/identita-macchina.txt').rename(self.t / 'altrove.txt')
            self.assertEqual(pos.gancio(self.radice), 1)
            (self.t / 'altrove.txt').rename(self.radice / 'windows-status/_notes/identita-macchina.txt')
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

    def prepara_gancio(self, base, elenco=None):
        """Un PC con template, elenchi privati e, se `elenco` c'e', un gancio di prima gia' attivo."""
        tpl = base / pos.BASE[1]
        for nome in ('pre-commit', 'commit-msg'):
            pos.scrivi(tpl / '.claude/templates/gancio-globale/hooks' / nome, f'nuovo {nome}')
        pos.scrivi(tpl / '_notes/allineamento/identita-personali.txt', '# personali\npersona.example\n')
        pos.scrivi(base / pos.BASE[0] / '_notes/identita-macchina.txt', '# lavoro\nambito: azienda\nlavoro: @azienda.example\n')
        if elenco is not None:
            pos.scrivi(self.casa / '.config/identita-personali.txt', elenco)
            pos.scrivi(self.casa / '.config/template-claude-path.txt', f'{tpl.as_posix()}\n')
            pos.scrivi(self.casa / '.githooks/pre-commit', 'vecchio')
        return tpl

    def lancia_gancio(self, base, gitleaks=0, si=True, attuale=None):
        def esegui(*a, **k):
            if a[0] == 'gitleaks':
                return mock.Mock(returncode=gitleaks)
            return mock.Mock(returncode=0, stdout=str(self.casa / '.githooks') if attuale is None else attuale)
        uscita = io.StringIO()
        with mock.patch.object(pos, 'esegui', esegui), mock.patch.object(pos, 'conferma', lambda d: uscita.write(d) and si), \
                contextlib.redirect_stdout(uscita):
            return pos.gancio(base), pos.difetti_gancio(base), uscita.getvalue()

    def test_gancio_completa_l_elenco_di_un_pc_che_lo_aveva_gia(self):
        """Il PC di partenza ha un elenco di prima di «ambito:» e «lavoro:»: si aggiungono solo le righe che mancano."""
        self.prepara_gancio(self.radice, elenco='sha256:abc')
        codice, difetti, _ = self.lancia_gancio(self.radice)
        self.assertEqual((codice, difetti), (0, []))
        elenco = self.casa / '.config/identita-personali.txt'
        self.assertEqual(elenco.read_text(), 'sha256:abc\nambito: azienda\nlavoro: @azienda.example\n')
        self.assertEqual(elenco.with_name(elenco.name + '.prima-della-postazione').read_text(), 'sha256:abc')
        self.lancia_gancio(self.radice)
        self.assertEqual(elenco.read_text().count('ambito:'), 1)

    def test_gancio_non_si_attiva_senza_un_gitleaks_che_funziona(self):
        """Il gancio nuovo ferma ogni commit se gitleaks manca o non conosce il comando `git`: quello di prima resta."""
        self.prepara_gancio(self.radice, elenco='voce')
        for codice_gitleaks in (127, 1):
            codice, difetti, testo = self.lancia_gancio(self.radice, gitleaks=codice_gitleaks)
            self.assertEqual(codice, 1)
            self.assertIn('8.19', testo)
            self.assertIn('8.19', ' '.join(difetti))
        self.assertEqual((self.casa / '.githooks/pre-commit').read_text(), 'vecchio')
        self.assertEqual((self.casa / '.config/identita-personali.txt').read_text(), 'voce')

    def test_gancio_non_cambia_template_senza_chiedere(self):
        """Lanciato dalla copia su un disco esterno, legherebbe ogni commit del PC a quel disco."""
        self.prepara_gancio(self.radice, elenco='voce')
        disco = self.t / 'disco esterno'
        self.prepara_gancio(disco)
        indirizzo = self.casa / '.config/template-claude-path.txt'
        prima = indirizzo.read_text()
        codice, difetti, testo = self.lancia_gancio(disco, si=False)
        self.assertEqual((codice, indirizzo.read_text()), (1, prima))
        self.assertIn(str(disco / pos.BASE[1]), testo)
        self.assertEqual((self.casa / '.githooks/pre-commit').read_text(), 'vecchio')
        self.assertIn('usa un altro template', ' '.join(difetti))
        self.assertEqual(self.lancia_gancio(disco)[:2], (0, []))
        # Un percorso che non esiste piu', per esempio per una lettera cambiata, si corregge senza domande.
        indirizzo.write_text('Q:/non/esiste\n')
        self.assertEqual(self.lancia_gancio(self.radice, si=False)[:2], (0, []))

    def test_gancio_legge_i_file_come_li_legge_l_hook(self):
        """L'hook non toglie il segno BOM che PowerShell 5.1 mette in testa: la prima riga dell'elenco si perde."""
        self.prepara_gancio(self.radice, elenco='\ufeffambito: azienda\nlavoro: @azienda.example\nvoce\n')
        indirizzo = self.casa / '.config/template-claude-path.txt'
        indirizzo.write_text('\ufeff' + indirizzo.read_text(), encoding='utf-8')
        with mock.patch.object(pos, 'esegui', lambda *a, **k: mock.Mock(returncode=0, stdout=str(self.casa / '.githooks'))):
            difetti = ' '.join(pos.difetti_gancio(self.radice))
        self.assertIn('«ambito:»', difetti)
        self.assertIn('percorso del template', difetti)
        self.assertEqual(self.lancia_gancio(self.radice)[:2], (0, []))
        self.assertEqual((self.casa / '.config/identita-personali.txt').read_bytes(), b'ambito: azienda\nlavoro: @azienda.example\nvoce\n')

    def test_difetti_gancio_senza_template_accanto_e_con_hook_del_progetto(self):
        """L'hook proprio di un progetto non e' quello del PC, e senza template si dice invece di cadere."""
        altrove = self.t / 'altrove'
        self.prepara_gancio(altrove, elenco='ambito: a\nlavoro: b\nvoce')
        chiesti = []
        with mock.patch.object(pos, 'esegui', lambda *a, **k: chiesti.append(a) or mock.Mock(returncode=0, stdout=str(self.casa / '.githooks'))):
            self.assertIn('template assente', ' '.join(pos.difetti_gancio(self.t / 'vuota')))
            pos.difetti_gancio(altrove)
        self.assertEqual(chiesti[0][:3], ('git', '-C', self.casa))

    def test_la_verifica_non_si_fida_di_un_gancio_vecchio(self):
        """Sul PC di partenza Kv dava [x] con un gancio di una versione precedente o con un elenco incompleto."""
        self.prepara_gancio(self.radice, elenco='voce')
        with mock.patch.object(pos, 'esegui', lambda *a, **k: mock.Mock(
                returncode=0, stderr='', stdout=str(self.casa / '.githooks') if 'core.hooksPath' in a else '')):
            testo = self.verifica_dal_repository()[1]
        self.assertRegex(testo, r"\[ \] controllo delle identita' su ogni commit del PC: .*pre-commit.*versione.*«ambito:».*voce Kg")

    def test_questo_progetto_cerca_i_segreti(self):
        """chiudi esegue solo i controlli in tools/: senza questa copia li salta senza dirlo."""
        self.assertTrue((FILE.parents[2] / 'tools/presidio-segreti.py').is_file())

    def test_un_gitleaks_che_non_controlla_ferma(self):
        """Il pacchetto di Debian e Ubuntu esce con 1 senza cercare: non deve valere come pulito."""
        s = importlib.util.spec_from_file_location('presidio', FILE.parents[2] / 'tools/presidio-segreti.py')
        presidio = importlib.util.module_from_spec(s)
        s.loader.exec_module(presidio)
        vecchio = self.t / presidio.PRIVATO / 'gitleaks-stage.json'
        vecchio.parent.mkdir(parents=True)
        vecchio.write_text('[]')
        with mock.patch.object(presidio.subprocess, 'run', lambda *a, **k: subprocess.CompletedProcess(a, 1, b'', b'')):
            with self.assertRaises(SystemExit) as e:
                presidio.gitleaks(self.t, False, 'gitleaks')
        self.assertIn('8.19', str(e.exception))
        for uscita, atteso in ((1, 2), (0, 0)):
            with mock.patch.object(presidio, 'trova_gitleaks', lambda *a: 'gitleaks'), \
                    mock.patch.object(presidio.subprocess, 'run', lambda *a, **k: subprocess.CompletedProcess(a, uscita)), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(presidio.main(['--programma']), atteso)

    def test_il_menu_passa_la_cartella_dei_progetti(self):
        """Kc e Kr lavorano dove sta questo repository, non sempre in C:/sviluppo."""
        self.assertIn("'--destinazione', (Split-Path -Parent $base)", (FILE.parents[2] / 'Avvia.ps1').read_text(encoding='utf-8-sig'))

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
