#!/usr/bin/env python3
"""Porta la postazione su un'altra macchina Windows o Linux. Vedi docs/22.

  esporta   sulla macchina di partenza: scrive il kit in una cartella
  piano     (default) dice che cosa farebbe l'installazione, senza modificare
  installa  sulla macchina nuova: progetti, agenti, comandi, VS Code, chiave SSH
  pacchetti installa i pacchetti Python dei controlli; anche dal repository
  gancio    controllo delle identita' su ogni commit del PC; anche dal repository
  documenti design predefinito, caratteri e applicazioni Craft; anche dal repository
  copia     porta altri progetti dallo snapshot del disco alla cartella locale
  verifica  un esito per riga, sola lettura; funziona anche dal repository, senza kit
  riporta   ricopia i progetti lavorati in una cartella nuova del disco

Le credenziali non si esportano mai: ogni account rifa' il proprio login.
"""
import argparse
import datetime
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import site
import struct
import subprocess
import sys
import tempfile
import zipfile

WIN = os.name == 'nt'
CASA = Path.home()
QUI = Path(__file__).resolve().parent
BASE = ('windows-status', 'template-claude-developing')
LOGIN_GH = 'gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web'
DESTINAZIONE = Path(os.environ.get('SystemDrive', 'C:') + '/sviluppo') if WIN else CASA / 'sviluppo'
CHIAVI = ('model', 'theme', 'effortLevel', 'enabledPlugins', 'extraKnownMarketplaces',
          'autoMemoryEnabled', 'skipWorkflowUsageWarning')
NON_VSCODE = ('kilo-code.', 'security.allowedUNCHosts', 'remote.SSH.remotePlatform',
              'python.defaultInterpreterPath')
RIGENERABILI = {'node_modules', '.pnpm-store', '__pycache__', '.venv', 'venv', '.pytest_cache',
                '.next', '.turbo', '.cache'}
CREDENZIALI = re.compile(r'^(\.credentials\.json|auth\.json|\.claude\.json|\.env(?!.*example)(\..+)?'
                         r'|id_(rsa|ecdsa|ed25519)\w*|.*\.(pem|pfx|key))$', re.I)
SEGRETO = re.compile(r'sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}'
                     r'|-----BEGIN [A-Z ]*PRIVATE KEY|"(?:access|refresh)_?token"\s*:\s*"[^"]+"', re.I)
REGISTRO_CARATTERI = r'Software\Microsoft\Windows NT\CurrentVersion\Fonts'
STILI = (r'(\s+(Thin|Hairline|Extra\s?Light|Light|Regular|Book|Medium|Semi\s?Bold|Extra\s?Bold|Bold|Black|Heavy'
         r'|Italic|Oblique))*')
INIZIO, FINE = '# >>> postazione agenti >>>', '# <<< postazione agenti <<<'


def leggi(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def scrivi(p, testo):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(testo, encoding='utf-8', newline='\n')


def scrivi_json(p, dati):
    scrivi(p, json.dumps(dati, ensure_ascii=False, indent=2) + '\n')


def copia_di_riserva(p):
    p = Path(p)
    riserva = p.with_name(p.name + '.prima-della-postazione')
    if p.exists() and not riserva.exists():
        shutil.copy2(p, riserva)


def esegui(*comando, cattura=False, **kw):
    """Risolve anche i .cmd di Windows; un programma assente e' un esito 127, come nella shell."""
    exe = shutil.which(comando[0])
    if not exe:
        return subprocess.CompletedProcess(comando, 127, '', f'{comando[0]} assente')
    return subprocess.run([exe, *map(str, comando[1:])], capture_output=cattura, text=True,
                          encoding='utf-8', errors='replace', **kw)


def conferma(domanda):
    return input(f'\n{domanda}\n  Digita SI per procedere, altro per saltare: ').strip() == 'SI'


def vscode_utente():
    return (Path(os.environ['APPDATA']) if WIN else CASA / '.config') / 'Code' / 'User'


def senza_commenti(testo):
    """settings.json di VS Code ammette commenti e virgole finali."""
    testo = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', lambda m: m[1] or '', testo, flags=re.S)
    return re.sub(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])', lambda m: m[1] or '', testo)


# --- esportazione -----------------------------------------------------------

def comprimi(progetto, archivio, salta):
    esclusi, illeggibili = [], []
    with zipfile.ZipFile(archivio, 'w', zipfile.ZIP_DEFLATED, compresslevel=1, strict_timestamps=False) as z:
        for cartella, nomi, file in os.walk(progetto, onerror=lambda e: illeggibili.append(e.filename)):
            rel = Path(cartella).relative_to(progetto)
            nomi[:] = [n for n in nomi if n not in RIGENERABILI and not salta((rel / n).as_posix())
                       and not os.path.islink(os.path.join(cartella, n))]
            # Anche le cartelle vuote: git non riconosce un repository senza refs/.
            z.writestr((Path(progetto.name) / rel).as_posix() + '/', '')
            for nome in file:
                r = (rel / nome).as_posix()
                if salta(r):
                    continue
                if CREDENZIALI.match(nome):
                    esclusi.append(r)
                    continue
                try:
                    z.write(Path(cartella) / nome, f'{progetto.name}/{r}')
                except OSError as e:
                    illeggibili.append(f'{r}: {e.strerror}')
    return esclusi, illeggibili


def salta_stato(r):
    return r.startswith('snapshots/') and r != 'snapshots/LEGGIMI.txt' and not (r + '/').startswith('snapshots/exports/')


def salta_template(r):
    if r == '_vault':
        return True
    ammesso = ((r + '/').startswith('_notes/design-systems/') or (r.endswith('.md') and r.count('/') == 1)
               or r in ('_notes/identita-macchina.txt', '_notes/allineamento', '_notes/allineamento/identita-personali.txt'))
    return r.startswith('_notes/') and not ammesso


SALTA = dict(zip(BASE, (salta_stato, salta_template)))


def esporta(a):
    kit, conf = a.kit, a.kit / 'conf'
    if kit.exists() and any(kit.iterdir()) and not (kit / 'postazione.py').exists():
        raise SystemExit(f'{kit} esiste e non e\' un kit: scegli un\'altra cartella.')
    if conf.exists():
        shutil.rmtree(conf)
    conf.mkdir(parents=True)
    for nome in ('postazione.py', 'avvia.ps1', 'avvia.sh', 'INSTALLA.cmd', 'installa-msi.ps1', 'LEGGIMI.txt', 'programmi.json'):
        shutil.copy2(QUI / nome, kit / nome)

    grezze = vscode_utente() / 'settings.json'
    if grezze.exists():
        tutte = json.loads(senza_commenti(grezze.read_text(encoding='utf-8-sig')))
        scrivi_json(conf / 'vscode/settings.json',
                    {k: v for k, v in tutte.items() if not k.startswith(NON_VSCODE)})
    for nome in ('keybindings.json', 'snippets'):
        p = vscode_utente() / nome
        if p.is_dir() and any(p.iterdir()):
            shutil.copytree(p, conf / 'vscode' / nome)
        elif p.is_file():
            shutil.copy2(p, conf / 'vscode' / nome)
    r = esegui('code', '--list-extensions', cattura=True)
    estensioni = sorted(x for x in (r.stdout.split() if r else []) if re.fullmatch(r'[\w-]+\.[\w.-]+', x))
    scrivi(conf / 'vscode/estensioni.txt', '\n'.join(estensioni) + '\n')

    account = {'claude': [], 'codex': []}
    for tipo in account:
        for radice in sorted(CASA.glob(f'.{tipo}-account*')):
            n = radice.name.rpartition('account')[2]
            if n.isdigit() and radice.is_dir():
                account[tipo].append(int(n))
    for n in account['claude']:
        radice, dst = CASA / f'.claude-account{n}', conf / f'claude{n}'
        dst.mkdir()
        for nome in ('CLAUDE.md', 'instradamento-modelli.json'):
            if (radice / nome).exists():
                shutil.copy2(radice / nome, dst / nome)
        if (radice / 'rules').is_dir():
            shutil.copytree(radice / 'rules', dst / 'rules')
        if (radice / 'skills/graphify').is_dir():
            shutil.copytree(radice / 'skills/graphify', dst / 'skills/graphify',
                            ignore=shutil.ignore_patterns('__pycache__'))
        s = leggi(radice / 'settings.json')
        scelte = {k: s[k] for k in CHIAVI if k in s}
        noti = radice / 'plugins/known_marketplaces.json'
        usati = {x.rpartition('@')[2] for x in s.get('enabledPlugins', {})}
        if usati and noti.exists():
            fonti = {k: {'source': v['source']} for k, v in leggi(noti).items() if k in usati}
            scelte['extraKnownMarketplaces'] = {**fonti, **s.get('extraKnownMarketplaces', {})}
        scrivi_json(dst / 'settings.json', scelte)
    if (CASA / '.craft-apps').is_dir():
        shutil.copytree(CASA / '.craft-apps', conf / 'craft-apps')
    if (magazzino() / 'predefinito.txt').is_file():
        shutil.copy2(magazzino() / 'predefinito.txt', conf / 'design-predefinito.txt')
    r = esegui('npm', 'ls', '-g', '--depth=0', '--json', cattura=True)
    npm = sorted(json.loads(r.stdout or '{}').get('dependencies', {})) if r else []

    repo = {}
    for p in sorted(a.radice.iterdir()):
        if not (p / '.git').is_dir():
            continue
        url, nome, email = (esegui('git', '-C', p, *x, cattura=True).stdout.strip() for x in (
            ('remote', 'get-url', 'origin'), ('config', '--local', 'user.name'), ('config', '--local', 'user.email')))
        if url:
            repo[p.name] = {'url': url, 'nome': nome, 'email': email}
    scrivi_json(conf / 'macchina.json', {'casa': str(CASA), 'radice': str(a.radice), 'account': account,
                                        'npm': npm, 'repo': repo})

    trovati = [p.relative_to(kit).as_posix() for p in conf.rglob('*') if p.is_file() and (
        CREDENZIALI.match(p.name) or SEGRETO.search(p.read_text(encoding='utf-8', errors='ignore')))]
    if trovati:
        shutil.rmtree(conf)
        raise SystemExit('FERMO, possibili segreti: configurazione rimossa dal kit. ' + ', '.join(trovati))

    (kit / 'progetti').mkdir(exist_ok=True)
    for nome, salta in SALTA.items():
        archivio = kit / 'progetti' / f'{nome}.zip'
        parziale = archivio.with_suffix('.parziale')
        esclusi, illeggibili = comprimi(a.radice / nome, parziale, salta)
        with zipfile.ZipFile(parziale) as z:
            rotto = z.testzip()
        if rotto:
            raise SystemExit(f'Archivio non integro: {archivio} ({rotto})')
        os.replace(parziale, archivio)
        print(f'  {nome}: {archivio.stat().st_size / 1e6:.0f} MB, archivio riletto e integro')
        for titolo, voci in (('credenziali escluse', esclusi), ('non leggibili', illeggibili)):
            if voci:
                print(f'    {titolo}: {len(voci)} - ' + '; '.join(map(str, voci[:5])))
    print(f'  VS Code: {len(estensioni)} estensioni; Claude {account["claude"]}, Codex {account["codex"]}; {len(repo)} repo')
    print(f'Kit pronto in {kit}\nSe dopo questo kit fai un altro backup, ricrealo: per il ritorno deve essere il piu\' recente dei due.')


# --- installazione ----------------------------------------------------------

def adatta(testo, m, dest):
    """Riscrive i percorsi della macchina di partenza con quelli di questa."""
    coppie = [(m['casa'], str(CASA))]
    if not lettera_locale(dest, m):
        coppie.append((m['radice'].rstrip('\\/') + '\\', str(dest) + '/'))
    nuovi = {}
    for prima, dopo in coppie:
        for forma in (prima.replace('\\', '\\\\'), prima, prima.replace('\\', '/')):
            nuovi[forma] = dopo.replace('\\', '/')
    # Un passaggio solo: la destinazione puo' stare sulla stessa lettera di partenza.
    forme = sorted(nuovi, key=len, reverse=True)
    return re.sub('|'.join(map(re.escape, forme)), lambda t: nuovi[t[0]], testo)


def snapshot(indicato):
    if indicato:
        return indicato
    trovati = sorted(p for p in (QUI.parent / 'backup-sviluppo').glob('????-??-??/??-??-??') if p.is_dir())
    return trovati[-1] if trovati else None


def togli_sola_lettura(funzione, percorso, _):
    os.chmod(percorso, 0o700)
    funzione(percorso)


def lungo(p):
    """Su Windows, di serie, un percorso oltre 260 caratteri si apre solo con questo prefisso."""
    p = os.path.abspath(p)
    return Path('\\\\?\\' + p if WIN and not p.startswith('\\\\') else p)


def copia_albero(src, dst, completa=None):
    """Copia intera o niente: una copia interrotta non lascia una cartella che sembra buona."""
    src, dst = lungo(src), lungo(dst)
    parziale = dst.with_name(dst.name + '.parziale')
    if parziale.exists():
        shutil.rmtree(parziale, onerror=togli_sola_lettura)
    shutil.copytree(src, parziale, ignore=shutil.ignore_patterns(*RIGENERABILI), symlinks=True)
    if completa:
        completa(parziale)
    parziale.rename(dst)


def nome_valido(nome):
    if nome in ('', '.', '..') or re.search(r'[/\\:]', nome):
        raise SystemExit(f'Usa il nome della cartella del progetto: {nome}')
    return nome


def copia(a, m):
    origine = snapshot(a.snapshot)
    nomi = a.progetti
    if a.tutti:
        nomi = sorted(p.name for p in origine.iterdir() if p.is_dir()) if origine else sorted(m['repo'])
    for nome in map(nome_valido, nomi or []):
        dst = a.destinazione / nome
        a.destinazione.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            print(f'  {nome}: gia\' presente, non toccato')
        elif origine and (origine / nome).is_dir():
            print(f'  {nome}: copio da {origine}')
            try:
                copia_albero(origine / nome, dst)
            except OSError as e:
                print(f'  {nome}: copia NON riuscita, proseguo con gli altri. {str(e)[:300]}')
        elif nome in m['repo']:
            r = m['repo'][nome]
            print(f'  {nome}: clono da GitHub (senza i file privati)')
            if esegui('git', 'clone', '-c', 'core.longpaths=true', r['url'], dst).returncode:
                print(f'  {nome}: clone NON riuscito')
                continue
            for chiave, valore in (('user.name', r['nome']), ('user.email', r['email'])):
                if valore:
                    esegui('git', '-C', dst, 'config', '--local', chiave, valore)
        else:
            print(f'  {nome}: non trovato ne\' sul disco ne\' fra i repo')


def estrai_base(dest):
    for nome in BASE:
        if (dest / nome).exists():
            print(f'  {nome}: gia\' presente, non toccato')
            continue
        dest.mkdir(parents=True, exist_ok=True)
        attesa = lungo(dest / f'.{nome}.parziale')
        if attesa.exists():
            shutil.rmtree(attesa, onerror=togli_sola_lettura)
        with zipfile.ZipFile(QUI / 'progetti' / f'{nome}.zip') as z:
            z.extractall(attesa)
        if not WIN:  # lo zip nasce su Windows e non registra il permesso: git salterebbe questi controlli
            for g in (attesa / nome / '.githooks').glob('*'):
                g.chmod(0o755)
        (attesa / nome).rename(lungo(dest / nome))
        attesa.rmdir()
        # La data del kit d'origine: se poi viene ricreato qui, quella del suo archivio non dice piu' niente.
        segno, quando = dest / f'.{nome}.kit', (QUI / 'progetti' / f'{nome}.zip').stat().st_mtime
        segno.touch()
        os.utime(segno, (quando, quando))
        print(f'  {nome}: estratto')


def lettera(m):
    """Lettera da riprodurre: solo se sulla macchina di partenza i progetti stavano in radice a un disco."""
    trovata = re.fullmatch(r'([A-Za-z]:)[\\/]*', m['radice'])
    return trovata[1].upper() if trovata else None


def assegna_lettera(dest, m):
    """La lettera di partenza verso la cartella locale: i percorsi dei progetti restano validi."""
    x = lettera(m)
    if not x:
        print('  Nessuna lettera da assegnare: la configurazione usera\' i percorsi di questa macchina.')
        return
    if Path(x + '/').exists():
        if lettera_locale(dest, m):
            print(f'  {x} punta gia\' alla cartella locale')
        else:
            print(f'  {x} e\' occupata da un altro disco: non la tocco. La configurazione degli agenti usera\'')
            print(f'  {dest}; restano da correggere i percorsi {x} scritti dentro i singoli progetti.')
        return
    subprocess.run(['subst', x, str(dest)], check=True)
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run') as k:
        winreg.SetValueEx(k, f'Postazione{x[0]}', 0, winreg.REG_SZ, f'subst {x} "{dest}"')
    print(f'  {x} assegnata, e riassegnata a ogni accesso')


def lettera_locale(dest, m):
    """Vero se la lettera di partenza porta alla cartella locale."""
    if not WIN or not lettera(m):
        return False
    qui, la = Path(lettera(m) + '/') / BASE[0], dest / BASE[0]
    return qui.exists() and la.exists() and os.path.samefile(qui, la)


def blocco_shell(m):
    righe = [INIZIO, 'export PATH="$HOME/.local/bin:$PATH"',
             '# I repo puntano al client ssh di Windows: qui vale quello di sistema.',
             'export GIT_SSH_COMMAND=ssh']
    righe += [f'claude-account{n}() {{ CLAUDE_CONFIG_DIR="$HOME/.claude-account{n}" claude "$@"; }}'
              for n in m['account']['claude']]
    righe += [f'codex-account{n}() {{ CODEX_HOME="$HOME/.codex-account{n}" codex "$@"; }}'
              for n in m['account']['codex']]
    return '\n'.join(righe + [FINE]) + '\n'


def scrivi_blocco(profilo, blocco):
    vecchio = profilo.read_text(encoding='utf-8') if profilo.exists() else ''
    copia_di_riserva(profilo)
    senza = re.sub(re.escape(INIZIO) + r'.*?' + re.escape(FINE) + r'\n?', '', vecchio, flags=re.S)
    scrivi(profilo, (senza.rstrip('\n') + '\n\n' if senza.strip() else '') + blocco)


def agenti_linux(m, dest):
    tpl = dest / BASE[1] / '.claude/templates'
    pacchetto = tpl / 'agenti-terminale'
    for n in m['account']['claude']:
        (CASA / f'.claude-account{n}').mkdir(mode=0o700, exist_ok=True)
    for n in m['account']['codex']:
        radice = CASA / f'.codex-account{n}'
        radice.mkdir(mode=0o700, exist_ok=True)
        if not (radice / 'config.toml').exists():
            testo = (pacchetto / 'codex-config.riferimento.toml').read_text(encoding='utf-8')
            scrivi(radice / 'config.toml', re.sub(r'(?ms)^\[windows\]\n.*?(?=^\[|\Z)', '', testo))
        if not (radice / 'AGENTS.md').exists():
            shutil.copy2(pacchetto / 'codex-agents.riferimento.md', radice / 'AGENTS.md')
    for sistema in (dest / BASE[1] / '_notes/design-systems').glob('*/SKILL.md'):
        deposito = CASA / '.design-systems' / sistema.parent.name
        if not deposito.exists():
            shutil.copytree(sistema.parent, deposito)
        for tipo in ('claude', 'codex'):
            for n in m['account'][tipo]:
                link = CASA / f'.{tipo}-account{n}/skills' / deposito.name
                link.parent.mkdir(parents=True, exist_ok=True)
                if not link.exists():
                    link.symlink_to(deposito)
    for profilo in (CASA / '.bashrc', CASA / '.zshrc'):
        if profilo.name == '.bashrc' or profilo.exists():
            scrivi_blocco(profilo, blocco_shell(m))
    esegui('bash', tpl / 'tools/installa-chiudi.sh', '--shell',
           'zsh' if os.environ.get('SHELL', '').endswith('zsh') else 'bash')


def agenti_windows(m, dest):
    radice = Path(lettera(m) + '/') if lettera_locale(dest, m) else dest
    ps = ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass']
    script, template = radice / BASE[0] / 'scripts', radice / BASE[1]
    numeri = {t: '@(' + ','.join(map(str, m['account'][t])) + ')' for t in m['account']}
    r = esegui(*ps, '-Command', f"& '{script / 'Agenti.ps1'}' installa -Template '{template}' "
               f"-Claude {numeri['claude']} -Codex {numeri['codex']}", cwd=radice / BASE[0])
    if r.returncode:
        print(f'  ATTENZIONE: installatore degli agenti uscito con {r.returncode}, leggi sopra')
    r = esegui(*ps, '-File', script / 'Installa-DesignSystem.ps1', '-Template', template, '-Applica')
    if r.returncode:
        print(f'  ATTENZIONE: design system non installati (codice {r.returncode}), leggi sopra')


def configura_account(m, dest):
    for n in m['account']['claude']:
        src, radice = QUI / f'conf/claude{n}', CASA / f'.claude-account{n}'
        radice.mkdir(exist_ok=True)
        for p in src.rglob('*'):
            if not p.is_file() or p.name == 'settings.json':
                continue
            dst = radice / p.relative_to(src)
            copia_di_riserva(dst)
            if p.suffix in ('.md', '.json'):
                scrivi(dst, adatta(p.read_text(encoding='utf-8-sig'), m, dest))
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dst)
        file = radice / 'settings.json'
        attuali = leggi(file) if file.exists() else {}
        copia_di_riserva(file)
        attuali.update(leggi(src / 'settings.json'))
        attuali.setdefault('env', {})['CLAUDE_CODE_PLUGIN_DIRS'] = str(
            dest / BASE[1] / '.claude/templates/instradamento-modelli/mod')
        scrivi_json(file, attuali)
        ambiente = {**os.environ, 'CLAUDE_CONFIG_DIR': str(radice)}
        accesi = [x for x, acceso in attuali.get('enabledPlugins', {}).items() if acceso]
        for mercato in attuali.get('extraKnownMarketplaces', {}).values():
            if mercato['source'].get('repo'):
                esegui('claude', 'plugin', 'marketplace', 'add', mercato['source']['repo'],
                       env=ambiente, cattura=True)
        for plugin in accesi:
            r = esegui('claude', 'plugin', 'install', plugin, env=ambiente, cattura=True)
            if r.returncode:
                print(f'  claude-account{n}: dopo il login lancia /plugin install {plugin}')
        print(f'  claude-account{n}: istruzioni, skill e preferenze ripristinate')
    if (QUI / 'conf/craft-apps').is_dir() and not (CASA / '.craft-apps').exists():
        shutil.copytree(QUI / 'conf/craft-apps', CASA / '.craft-apps')
        for p in (CASA / '.craft-apps').rglob('*.json'):
            scrivi(p, adatta(p.read_text(encoding='utf-8-sig'), m, dest))


RIGHE_ELENCO = {'ambito:': r'ambito:\s*\S', 'lavoro:': r'lavoro:\s*\S', 'voce personale': r'(?!#|ambito:|lavoro:)\S'}
INDIRIZZO, ELENCO = '.config/template-claude-path.txt', '.config/identita-personali.txt'


def righe_elenco(testo, che):
    return [r.strip() for r in testo.splitlines() if re.match(r'\s*' + RIGHE_ELENCO[che], r, re.I)]


def template_in_uso():
    """Il template da cui il gancio del PC prende i controlli, o None se il percorso scritto non esiste."""
    # utf-8 e non utf-8-sig, qui e per l'elenco: l'hook non toglie il BOM, e chi lo togliesse direbbe a posto cio' che lui non vede.
    file = CASA / INDIRIZZO
    scritto = file.read_text(encoding='utf-8').strip() if file.is_file() else ''
    return Path(scritto) if scritto and (Path(scritto) / '.claude/templates').is_dir() else None


def gitleaks_adatto():
    """Prima della 8.19 il comando `git` non c'e': il gancio fermerebbe ogni commit."""
    return esegui('gitleaks', 'git', '--help', cattura=True).returncode == 0


def difetti_gancio(dest):
    """Perche' i commit di questo PC non sono controllati come vuole il template; vuoto se lo sono."""
    modelli = dest / BASE[1] / '.claude/templates/gancio-globale/hooks'
    if not modelli.is_dir():
        return [f'template assente in {dest / BASE[1]}']
    # Dalla cartella dell'utente: dentro un progetto risponderebbe il suo hook, non quello del PC.
    r = esegui('git', '-C', CASA, 'config', '--get', 'core.hooksPath', cattura=True)
    cartella = Path(r.stdout.strip()).expanduser() if r.returncode == 0 and r.stdout.strip() else None
    if not cartella or not (cartella / 'pre-commit').is_file():
        return ['non attivo']
    difetti = [f'{m.name} di una versione diversa dal template' for m in sorted(modelli.glob('*'))
               if not (cartella / m.name).is_file() or (cartella / m.name).read_bytes() != m.read_bytes()]
    elenco = CASA / ELENCO
    testo = elenco.read_text(encoding='utf-8') if elenco.is_file() else ''
    difetti += [f'manca «{che}» in {elenco}' for che in RIGHE_ELENCO if not righe_elenco(testo, che)]
    tpl = template_in_uso()
    if not tpl:
        difetti.append(f'il percorso del template in {CASA / INDIRIZZO} non esiste')
    elif not os.path.samefile(tpl, dest / BASE[1]):
        difetti.append(f'usa un altro template, {tpl}')
    if not gitleaks_adatto():
        difetti.append('serve gitleaks 8.19 o successivo')
    return difetti


def gancio(dest):
    """Il pre-commit globale e' un'impostazione del PC: non viaggia con le cartelle dei progetti."""
    tpl = dest / BASE[1]
    modelli = tpl / '.claude/templates/gancio-globale/hooks'
    elenco, sorgente = CASA / ELENCO, tpl / '_notes/allineamento/identita-personali.txt'
    macchina = dest / BASE[0] / '_notes/identita-macchina.txt'
    if not (modelli / 'pre-commit').is_file():
        print(f'  gancio non trovato nel template: {modelli}')
        return 1
    # Senza elenco il gancio rifiuterebbe ogni commit del PC. Senza le righe `ambito:` cercherebbe
    # l'identita' personale anche nei progetti personali, e li rifiuterebbe tutti lo stesso. Senza voci
    # personali direbbe pulito nei progetti di lavoro. A un elenco gia' presente si aggiunge cio' che manca.
    m, s = (f.read_text(encoding='utf-8-sig') if f.is_file() else '' for f in (macchina, sorgente))
    attuale_elenco = elenco.read_text(encoding='utf-8') if elenco.is_file() else ''
    testo = attuale_elenco.lstrip('\ufeff') or f'{m}\n{s}'
    for che in RIGHE_ELENCO:
        if not righe_elenco(testo, che):
            nuove = righe_elenco(s if che == 'voce personale' else m, che)
            if not nuove:
                print(f'  manca «{che}» in: {elenco if attuale_elenco else ""} {macchina} {sorgente}.\n'
                      '  Il controllo non e\' stato attivato: le righe da scrivere sono in docs/22, Kg le unisce da se\'')
                return 1
            testo = '\n'.join([testo.rstrip('\n'), *nuove, ''])
    if not gitleaks_adatto():
        print('  serve gitleaks 8.19 o successivo, altrimenti ogni commit si ferma: voce Kp, poi un terminale nuovo.'
              ' Il controllo di prima non e\' cambiato')
        return 1
    r = esegui('git', 'config', '--global', '--get', 'core.hooksPath', cattura=True)
    attuale, voluto = r.stdout.strip(), CASA / '.githooks'
    if attuale and Path(attuale).expanduser() != voluto:
        print(f'  core.hooksPath globale vale gia\' {attuale}: non lo cambio')
        return 1
    usato = template_in_uso()
    if usato and not os.path.samefile(usato, tpl) and not conferma(
            f'I commit di questo PC sono controllati con il template in {usato}. Passo a {tpl}?\n'
            '  Se quella cartella sta su un disco che si stacca, senza il disco nessun commit passa'):
        return 1
    if testo != attuale_elenco:
        copia_di_riserva(elenco)
        scrivi(elenco, testo)
    voluto.mkdir(exist_ok=True)
    for da in modelli.iterdir():
        a = voluto / da.name
        if not a.exists() or a.read_bytes() != da.read_bytes():
            copia_di_riserva(a)
            shutil.copyfile(da, a)
        a.chmod(0o755)
    scrivi(CASA / INDIRIZZO, f'{tpl.as_posix()}\n')
    if not attuale and esegui('git', 'config', '--global', 'core.hooksPath', voluto.as_posix()).returncode:
        print('  git non ha accettato l\'impostazione')
        return 1
    print('  controlli attivi su ogni commit di questo PC: identita\', e i passi .githooks di ogni progetto allineato')
    print(f'  li prende da {tpl}: se la cartella si sposta o il disco cambia lettera, si rilancia questa voce')
    print('  si annulla con: git config --global --unset core.hooksPath')
    return 0


def magazzino():
    return Path(os.environ.get('DESIGN_SYSTEMS_DEPOSITO') or CASA / '.design-systems')


def design_predefinito():
    """Il design system con cui escono i documenti di un progetto che non ne dichiara uno, o None."""
    file = magazzino() / 'predefinito.txt'
    nome = file.read_text(encoding='utf-8-sig').strip() if file.is_file() else ''
    return nome if nome and (magazzino() / nome).is_dir() else None


def nome_carattere(file):
    """Il nome completo scritto nel carattere (tabella name, voce 4), con cui Windows lo registra."""
    dati = file.read_bytes()
    for i in range(struct.unpack_from('>H', dati, 4)[0]):
        tabella, _, inizio, _ = struct.unpack_from('>4sIII', dati, 12 + 16 * i)
        if tabella == b'name':
            _, voci, testi = struct.unpack_from('>3H', dati, inizio)
            for j in range(voci):
                sistema, _, _, voce, lungo_, da = struct.unpack_from('>6H', dati, inizio + 6 + 12 * j)
                if (sistema, voce) == (3, 4):
                    da += inizio + testi
                    return dati[da:da + lungo_].decode('utf-16-be')
    raise ValueError(f'{file.name}: carattere senza nome')


def caratteri_presenti():
    if not WIN:
        return re.split(r'[,\n]\s*', esegui('fc-list', ':', 'family', cattura=True).stdout)
    import winreg
    nomi = []
    for radice in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(radice, REGISTRO_CARATTERI) as k:
                for i in range(winreg.QueryInfoKey(k)[1]):
                    nome, file, _ = winreg.EnumValue(k, i)
                    # Quelli dell'utente portano il percorso completo: senza il file la voce non vale.
                    if not os.path.isabs(str(file)) or os.path.exists(file):
                        nomi += re.sub(r'\s*\((True|Open)Type\)$', '', nome).split(' & ')
        except FileNotFoundError:
            pass
    return nomi


def della_famiglia(famiglia, nomi):
    """«Roboto Slab» non vale per «Roboto»: dopo la famiglia si ammettono solo parole di stile."""
    forma = re.compile(re.escape(famiglia) + STILI, re.I)
    return [n for n in nomi if forma.fullmatch(n.strip())]


def caratteri_mancanti(dest):
    """{famiglia: file del pacchetto da installare} per i caratteri che i design system nominano e il PC non ha."""
    chiesti = {v for f in sorted(magazzino().glob('*/craft-stile.json'))
               for k, v in leggi(f).items() if k.startswith('font_') and v}
    if not chiesti:
        return {}
    presenti = caratteri_presenti()
    file = {}
    for radice in (dest / BASE[1] / '_notes/design-systems', magazzino()):
        for f in radice.glob('*/fonts/*'):
            if f.suffix.lower() in ('.ttf', '.otf'):
                try:
                    file[nome_carattere(f)] = f
                except (ValueError, struct.error):
                    print(f'  carattere illeggibile, lo salto: {f}')
    mancanti = {}
    for c in sorted(chiesti):
        # Su Linux fc-list da' le famiglie e non gli stili: li' basta la famiglia.
        nuovi = [file[n] for n in della_famiglia(c, file) if n not in presenti] if WIN or not della_famiglia(c, presenti) else []
        if nuovi or not della_famiglia(c, presenti):
            mancanti[c] = nuovi
    return mancanti


def installa_carattere(file):
    """Per il solo utente, senza privilegi di amministratore."""
    if not WIN:
        cartella = CASA / '.local/share/fonts'
        cartella.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, cartella / file.name)
        return
    import ctypes
    import winreg
    cartella = Path(os.environ['LOCALAPPDATA']) / 'Microsoft/Windows/Fonts'
    cartella.mkdir(parents=True, exist_ok=True)
    dst = cartella / file.name
    shutil.copyfile(file, dst)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REGISTRO_CARATTERI) as k:
        winreg.SetValueEx(k, f'{nome_carattere(file)} (TrueType)', 0, winreg.REG_SZ, str(dst))
    # Senza questa chiamata il carattere si vedrebbe solo dal prossimo accesso a Windows.
    ctypes.windll.gdi32.AddFontResourceW(str(dst))


def dentro_un_app():
    """Un'app dello Store scrive AppData e registro in una copia sua, che il terminale non vede."""
    if not WIN:
        return False
    with tempfile.TemporaryDirectory(dir=os.environ['LOCALAPPDATA']) as t:
        return 'LocalCache' in Path(t).resolve().parts


def strumento_craft(dest):
    """craft-apps.py del template: e' lui a sapere dove stanno le applicazioni e qual e' l'ultimo rilascio."""
    file = dest / BASE[1] / '.claude/templates/craft-apps/tools/craft-apps.py'
    if not file.is_file():
        return None
    spec = importlib.util.spec_from_file_location('craft_apps_template', file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    # Cosi' il suo rilascio() accetta anche i repository di altri autori.
    mod.API = mod.API.replace('{org}/', '')
    return mod


def fonte_craft(mod, app):
    """(repository, prefisso dei file di rilascio)."""
    return (mod.DI_TERZI[app][0], app) if app in mod.DI_TERZI else (f'{mod.ORG}/{mod.APPS[app][0]}', mod.APPS[app][1])


def ultimo_craft(mod, app):
    """(versione, peso) dell'ultimo rilascio su GitHub; (None, None) senza rete o a quota esaurita."""
    repo, prefisso = fonte_craft(mod, app)
    try:
        r = mod.rilascio(repo)
    except (SystemExit, OSError, ValueError):
        return None, None
    v, s = r.get('tag_name', '').lstrip('v'), mod.sistema()
    return v, mod.peso_asset(r, prefisso, v, s, mod.architettura(s), 'msi' if WIN else mod.canale_predefinito(s))


def programma_registrato(nome):
    """C'e' fra i programmi installati di Windows, per tutti o per il solo utente?"""
    import winreg
    for radice in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for vista in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                k = winreg.OpenKey(radice, r'Software\Microsoft\Windows\CurrentVersion\Uninstall', 0, winreg.KEY_READ | vista)
            except OSError:
                continue
            with k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    try:
                        with winreg.OpenKey(k, winreg.EnumKey(k, i)) as voce:
                            if winreg.QueryValueEx(voce, 'DisplayName')[0] == nome:
                                return True
                    except OSError:
                        pass
    return False


def suite_craft(mod):
    """(tutte, mancanti, portabili) delle applicazioni che il launcher ArtCraft dava sul PC di partenza."""
    tutte = [a for a in (*mod.APPS, *mod.DI_TERZI) if a != 'launcher']
    dove = {a: mod.trova_cli(a, mod.sistema()) for a in tutte}
    return (tutte, [a for a in tutte if not dove[a]],
            [a for a in tutte if dove[a] and mod.cartella_portatile() in Path(dove[a]).parents])


def scarica_msi(mod, app, cartella):
    """L'installatore, con l'impronta pubblicata nel rilascio gia' verificata; None se non arriva."""
    repo, prefisso = fonte_craft(mod, app)
    s = mod.sistema()
    print(f'  scarico {app}')
    try:
        r = mod.rilascio(repo)
        nome = mod.nome_asset(prefisso, r['tag_name'].lstrip('v'), s, mod.architettura(s), 'msi')
        url = next(x['browser_download_url'] for x in r['assets'] if x['name'] == nome)
        return mod.scarica(url, cartella / nome, mod.somme(r)[nome])
    except (SystemExit, OSError, KeyError, StopIteration) as e:
        print(f'  {app}: non scaricata, {e!r}')
        return None


def suite_windows(mod):
    """Il launcher e tutte le applicazioni con i loro installatori, come sul PC di partenza. Poi le aggiorna il launcher."""
    tutte, mancanti, portabili = suite_craft(mod)
    esito, domande = 0, {False: [], True: []}
    for app in ([] if programma_registrato('ArtCraft Launcher') else ['launcher']) + [a for a in tutte if a in mancanti + portabili]:
        ultima, peso = ultimo_craft(mod, app)
        if not ultima:
            print(f'  {app}: GitHub non ha dato la versione piu\' recente, riprova piu\' tardi')
            esito = 1
        elif peso == '-':
            print(f'  {app}: nessun installatore per questo PC')
        else:
            domande[app in mod.DI_TERZI].append((app, ultima, peso))
    scelte = []
    for terzi, voci in domande.items():
        if not voci:
            continue
        righe = ''.join(f'\n    {a} {v}, {peso}, github.com/{fonte_craft(mod, a)[0]}' for a, v, peso in voci)
        totale = sum(int(peso.split()[0]) for _, _, peso in voci)
        if conferma(('Applicazioni di altri autori, che il launcher offre insieme alle sue' if terzi else 'Suite ArtCraft')
                    + f': scarico e installo in Windows, {totale} MB in tutto?{righe}\n  Le applicazioni si installano senza mostrare '
                      'la licenza, che sta nel repository; il launcher la mostra.'):
            scelte += [a for a, _, _ in voci]
        else:
            esito = 1
            if voci[0][0] == 'launcher':
                break
    if not scelte:
        if not esito and not any(domande.values()):
            print(f'  suite ArtCraft a posto: launcher e {len(tutte)} applicazioni')
        return esito
    # Non TemporaryDirectory: i suoi permessi nascondono all'utente cio' che scrive il processo con i privilegi.
    t = Path(tempfile.gettempdir()) / f'craft-{os.getpid()}'
    t.mkdir()
    try:
        if 'launcher' in scelte:
            scelte.remove('launcher')
            file = scarica_msi(mod, 'launcher', t)
            # Senza /qn: la licenza la legge e la accetta chi usa il PC.
            if not file or esegui('msiexec', '/i', file).returncode not in (0, 3010):
                print('  ArtCraft Launcher non installato: mi fermo qui, le applicazioni vengono dopo di lui.')
                return 1
        file = {a: f for a in scelte if (f := scarica_msi(mod, a, t))}
        esito = esito or int(len(file) < len(scelte))
        return installa_msi(mod, file, t) or esito
    finally:
        shutil.rmtree(t, ignore_errors=True)


def installa_msi(mod, file, cartella):
    """{applicazione: installatore}: controlla le firme e installa con una sola richiesta di Windows."""
    # Una volta sola, prima delle firme: un file scambiato dopo non deve portarsi dietro un'impronta nuova.
    impronte = {}
    for f in file.values():
        with open(f, 'rb') as dati:
            impronte[f.name] = hashlib.file_digest(dati, 'sha256').hexdigest()

    def script(*opzioni):
        scrivi_json(cartella / 'elenco.json', [{'nome': f.name, 'sha256': impronte[f.name]} for f in file.values()])
        # Lanciato da PowerShell 7, quello di Windows ne erediterebbe i moduli e non saprebbe leggere le firme.
        pulito = {k: v for k, v in os.environ.items() if k.upper() != 'PSMODULEPATH'}
        return esegui('powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', QUI / 'installa-msi.ps1',
                      '-Cartella', cartella, *opzioni, env=pulito).returncode
    esito = 0
    if file:
        script('-Firme')
    firme = leggi(cartella / 'firme.json') if (cartella / 'firme.json').is_file() else {}
    dubbie = {a: firme.get(f.name, 'non letta') for a, f in file.items() if firme.get(f.name) != 'Valid'}
    for a in [a for a in dubbie if a not in mod.DI_TERZI]:
        print(f'  {file.pop(a).name}: firma non valida ({dubbie.pop(a)}), non la installo')
        esito = 1
    if dubbie and not conferma('Senza una firma valida, quindi Windows non sa dire chi le ha fatte: '
                               + ', '.join(f'{file[a].name} ({s})' for a, s in dubbie.items()) + '. Le installo lo stesso?'):
        for a in dubbie:
            del file[a]
        esito = 1
    if not file:
        return esito
    print('  Adesso Windows chiede una conferma sola per tutte.')
    while script() == 5:
        if not conferma('Windows non ha dato l\'autorizzazione. I file sono gia\' scaricati: riprovo?'):
            return 1
    fatti = leggi(cartella / 'esito.json') if (cartella / 'esito.json').is_file() else {}
    for f in file.values():
        r = fatti.get(f.name, 'nessun esito')
        if r in (0, 3010):
            print(f'  ok      {f.name}')
            continue
        esito = 1
        print(f'  FALLITA {f.name}: ' + (f'Windows Installer ha restituito {r}' if isinstance(r, int) else r))
        registro = f.with_name(f.name + '.log')
        if registro.is_file():
            print(f'          registro: {shutil.copy(registro, tempfile.gettempdir())}')
    print('  Se ArtCraft Launcher e\' aperto chiudilo e riaprilo: solo allora vede le applicazioni nuove.')
    if mod.cartella_portatile().is_dir():
        print(f'  Le copie portabili in {mod.cartella_portatile()} non servono piu\': puoi cancellarle.')
    return esito


def documenti(dest, tutte=False):
    """Cio' che serve a produrre documenti con il design system. Su Linux rilanciarlo aggiorna le applicazioni."""
    if dentro_un_app():
        print('  Da qui finirebbe nella copia privata di un\'app: lancia lo stesso comando da un terminale.')
        return 1
    esito = 0
    sistemi = sorted(p.parent.name for p in magazzino().glob('*/SKILL.md'))
    if not design_predefinito():
        dal_kit = QUI / 'conf/design-predefinito.txt'
        nome = dal_kit.read_text(encoding='utf-8-sig').strip() if dal_kit.is_file() else ''
        nome = nome if nome in sistemi else sistemi[0] if len(sistemi) == 1 else ''
        if nome:
            scrivi(magazzino() / 'predefinito.txt', nome + '\n')
            print(f'  design predefinito: {nome}')
        else:
            print(f'  design predefinito non deciso: scrivi in {magazzino() / "predefinito.txt"} uno fra: '
                  + (', '.join(sistemi) or 'nessun design system presente, arrivano con il kit'))
            esito = 1
    for famiglia, file in caratteri_mancanti(dest).items():
        for f in file:
            installa_carattere(f)
        print(f'  carattere {famiglia}: ' + (f'installati {len(file)} file' if file else 'manca, e il design system non lo contiene'))
        # Un carattere di Windows su Linux non si puo' portare: il documento usa il ripiego.
        esito = esito or int(WIN and not file)
    if not WIN:
        esegui('fc-cache', cattura=True)
    mod = strumento_craft(dest)
    if not mod:
        print('  strumento delle applicazioni Craft assente nel template')
        return 1
    if WIN:
        return suite_windows(mod) or esito
    da_fare = {}
    for app in [a for a in mod.APPS if a != 'launcher'] if tutte else [p['app'] for p in leggi(QUI / 'programmi.json')['craft']]:
        loc, dove = mod.versione_installata(app, mod.sistema())
        if dove and mod.cartella_portatile() not in Path(dove).parents:
            print(f'  {app} {loc}: non e\' fra le copie portabili, si aggiorna da dove e\' stata installata')
            continue
        ultima, peso = ultimo_craft(mod, app)
        if not ultima:
            print(f'  {app}: GitHub non ha dato la versione piu\' recente, riprova piu\' tardi')
            esito = 1
        elif loc != ultima:
            da_fare[app] = f'{app} {ultima} ({peso})'
    if da_fare:
        if not conferma('Scarico da GitHub, con impronta verificata: ' + ', '.join(da_fare.values()) + '?'):
            return 1
        # Accanto alle applicazioni: su Linux /tmp sta spesso in memoria, e qui si arriva a 2 GB.
        mod.cartella_portatile().mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=mod.cartella_portatile()) as t:
            # installa e non aggiorna: se GitHub ne rifiuta una, le altre si installano lo stesso.
            r = esegui(sys.executable, mod.__file__, 'installa', '--cartella', t, *da_fare)
        esito = esito or r.returncode
    return esito


def configura_vscode():
    if not shutil.which('code'):
        print('  comando code assente: installa VS Code e ripeti questo passo')
        return
    for nome in (QUI / 'conf/vscode/estensioni.txt').read_text(encoding='utf-8').split():
        r = esegui('code', '--install-extension', nome, cattura=True)
        print(f'  {"ok     " if r.returncode == 0 else "FALLITA"} {nome}')
    for p in (QUI / 'conf/vscode').rglob('*'):
        if not p.is_file() or p.name == 'estensioni.txt':
            continue
        dst = vscode_utente() / p.relative_to(QUI / 'conf/vscode')
        copia_di_riserva(dst)
        if p.name == 'settings.json':
            vecchie = json.loads(senza_commenti(dst.read_text(encoding='utf-8-sig')) or '{}') if dst.exists() else {}
            scrivi_json(dst, {**vecchie, **leggi(p)})
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)


def configura_ssh():
    ssh = CASA / '.ssh'
    ssh.mkdir(mode=0o700, exist_ok=True)
    chiave, config = ssh / 'id_ed25519_personal', ssh / 'config'
    if not chiave.exists():
        print('\n  Alla domanda sulla passphrase puoi premere Invio due volte. Se ne scegli una, verra\' chiesta\n'
              '  a ogni push e la verifica finale non potra\' controllare GitHub.')
        esegui('ssh-keygen', '-t', 'ed25519', '-f', chiave, '-C', 'postazione')
    testo = config.read_text(encoding='utf-8') if config.exists() else ''
    if not re.search(r'(?mi)^\s*Host\s+.*\bgithub-personal\b', testo):
        copia_di_riserva(config)
        scrivi(config, testo.rstrip('\n') + ('\n\n' if testo.strip() else '') +
               'Host github-personal\n    HostName github.com\n    User git\n'
               '    IdentityFile ~/.ssh/id_ed25519_personal\n    IdentitiesOnly yes\n')
        if not WIN:
            config.chmod(0o600)
    pubblica = chiave.with_name(chiave.name + '.pub')
    if pubblica.exists():
        print('\n  Aggiungi questa chiave PUBBLICA al tuo GitHub personale (Settings, SSH keys):\n')
        print('  ' + pubblica.read_text(encoding='utf-8').strip())
        input('\n  Premi Invio quando l\'hai aggiunta: ')
        # Alla prima connessione ssh mostra l'impronta di GitHub e chiede conferma.
        esegui('ssh', '-T', 'git@github-personal')


def installa(a, m):
    dest = a.destinazione
    if WIN:
        import ctypes
        if ctypes.windll.shell32.IsUserAnAdmin():
            raise SystemExit('Usa un terminale NORMALE, non amministratore: la lettera dei progetti non sarebbe visibile agli altri.')
    if not (shutil.which('git') and shutil.which('npm')):
        raise SystemExit('Mancano git o npm: lancia avvia.ps1 (Windows) o avvia.sh (Linux), che li installano.')
    print(f'Destinazione: {dest}')
    if conferma('1/7 Estraggo progetto e template' + (f' e assegno la lettera {lettera(m)}?' if WIN and lettera(m) else '?')):
        estrai_base(dest)
        if WIN:
            assegna_lettera(dest, m)
    if not all((dest / n).is_dir() for n in BASE):
        raise SystemExit('Progetto o template assenti: senza il passo 1 non si prosegue.')
    npm = [x for x in m['npm'] if x not in ('npm', 'corepack', '@openai/codex', '@anthropic-ai/claude-code')]
    npm = [p for c, p in (('claude', '@anthropic-ai/claude-code'), ('codex', '@openai/codex'))
           if not shutil.which(c)] + npm
    if conferma('2/7 Installo con npm: ' + ', '.join(npm) + '?'):
        prefisso = [] if WIN else ['--prefix', CASA / '.local']
        if esegui('npm', 'install', '-g', *prefisso, *npm).returncode:
            print('  ATTENZIONE: npm ha segnalato un errore, leggi sopra')
        if WIN:
            os.environ['PATH'] += ';' + str(Path(os.environ['APPDATA']) / 'npm')
        else:
            os.environ['PATH'] = f'{CASA / ".local/bin"}:{os.environ["PATH"]}'
    if conferma('3/7 Creo le radici degli account, i comandi brevi, le preferenze e il controllo dei commit?'):
        (agenti_windows if WIN else agenti_linux)(m, dest)
        configura_account(m, dest)
        scrivi(CASA / INDIRIZZO, f'{(dest / BASE[1]).as_posix()}\n')
        if gancio(dest):
            print('  ATTENZIONE: il controllo delle identita\' sui commit non e\' attivo, leggi sopra')
    if conferma('4/7 Preparo i documenti: design predefinito, caratteri e applicazioni Craft?'):
        if documenti(dest):
            print('  ATTENZIONE: qualcosa per i documenti manca ancora, leggi sopra')
    if conferma('5/7 Installo estensioni e impostazioni di VS Code?'):
        configura_vscode()
    if conferma('6/7 Preparo chiave SSH nuova e alias github-personal?'):
        configura_ssh()
    if not a.progetti and not a.tutti:
        a.progetti = input('\n7/7 Altri progetti da portare qui (nomi separati da virgola, vuoto = nessuno): ').split(',')
    a.progetti = [x.strip() for x in a.progetti or [] if x.strip()]
    copia(a, m)
    print(f'\nPer le richieste di unione, con l\'account GitHub giusto aperto nel browser:\n  {LOGIN_GH}')
    print('\nApri un terminale NUOVO e fai un login per comando, controllando ogni volta con /status:')
    for tipo in m['account']:
        for n in m['account'][tipo]:
            print(f'  {tipo}-account{n}')
    print('In Codex approva gli hook con /hooks. Poi rilancia: verifica\n\nStato adesso:')
    verifica(a, m)


def macchina_senza_kit():
    """Dal repository non c'e' macchina.json: gli account si leggono da questo PC."""
    return {'account': {t: sorted(int(p.name.rpartition('account')[2]) for p in CASA.glob(f'.{t}-account*')
                                  if p.is_dir() and p.name.rpartition('account')[2].isdigit())
                        for t in ('claude', 'codex')}}


def come_installare(p):
    return f'winget install -e --id {p["winget"]}' if WIN else p.get('linux', 'si installa dal gestore di pacchetti')


def pacchetti_python():
    """(voce, stato): '' presente, 'assente', oppure 'app' se si vede la copia privata di un'app di Windows.

    Un'app dello Store scrive AppData in una copia sua: da dentro non si sa che cosa trova il terminale.
    """
    importlib.invalidate_caches()
    for p in leggi(QUI / 'programmi.json')['python']:
        s = importlib.util.find_spec(p['modulo'])
        vero = Path(s.origin).resolve() if s and s.origin else None
        yield p, 'assente' if not s else 'app' if vero and 'LocalCache' in vero.parts else ''


def installa_pacchetti():
    mancano = [p['pacchetto'] for p, stato in pacchetti_python() if stato]
    if not mancano or not conferma(f'Installo i pacchetti Python {", ".join(mancano)}?'):
        return 0
    r = esegui(sys.executable, '-m', 'pip', 'install', '--user', *mancano)
    # Alla prima installazione la cartella non esisteva all'avvio, quindi Python non la cerca ancora.
    sys.path.append(site.getusersitepackages())
    restano = [p['pacchetto'] for p, stato in pacchetti_python() if stato]
    if r.returncode or restano:
        print('NON INSTALLATI: ' + ', '.join(restano or mancano) + '. Si ripete da un terminale aperto fuori dalle app.')
        return 1
    return 0


RIFIUTO = 'safe.directory'
ALTRUI = ('git rifiuta le cartelle perche\' risultano di un altro utente, come su un disco esterno o exFAT. '
          'I progetti non sono rotti: si copiano sul disco interno e si rilancia')


def avvisi_progetti(radice):
    """Cio' che un progetto copiato si aspetta e qui non c'e': sono avvisi, si correggono nel progetto."""
    if not radice.is_dir():
        return [f'la cartella dei progetti non esiste ancora: {radice}']
    avvisi, senza_presidio = [], []
    for p in sorted(x for x in radice.iterdir() if (x / '.git').exists()):
        dove = esegui('git', '-C', p, 'rev-parse', '--absolute-git-dir', cattura=True)
        if dove.returncode == 127:
            return ['git manca: i progetti non si possono controllare']
        if RIFIUTO in dove.stderr:
            return [ALTRUI]
        if dove.returncode:
            avvisi.append(f'{p.name}: git non riconosce la cartella (.git rotto, o collegato a un percorso assente qui)')
            continue
        # Un ramo appena creato non ha ancora commit ne' registro: non e' un guasto. Con il registro, il ramo e' andato perso.
        testa = esegui('git', '-C', p, 'rev-parse', '-q', '--verify', 'HEAD', cattura=True)
        ramo = esegui('git', '-C', p, 'symbolic-ref', '-q', 'HEAD', cattura=True).stdout.strip()
        registro = esegui('git', '-C', p, 'rev-parse', '--git-path', f'logs/{ramo}', cattura=True).stdout.strip()
        usato = testa.returncode == 0 or bool(ramo) and (p / registro).is_file()
        if usato and esegui('git', '-C', p, 'rev-list', '--count', 'HEAD', cattura=True).returncode:
            avvisi.append(f'{p.name}: storia git incompleta, la copia del disco non e\' buona. Si recupera da GitHub')
        r = esegui('git', '-C', p, 'config', '--local', '--get', 'core.hooksPath', cattura=True)
        hook = r.stdout.strip() if r else ''
        if hook and not (p / hook).is_dir():
            avvisi.append(f'{p.name}: i controlli di git puntano a {hook}, che qui non esiste e quindi non girano')
        mcp = p / '.mcp.json'
        if WIN and mcp.is_file():
            testo = mcp.read_text(encoding='utf-8', errors='replace').replace('\\\\', '/').replace('\\', '/')
            persi = sorted({x for x in re.findall(r'"([A-Za-z]:/[^"]+)"', testo) if not Path(x).exists()})
            if '"<' in testo:
                avvisi.append(f'{p.name}: .mcp.json contiene un server mai compilato, che fallisce a ogni avvio')
            if persi:
                avvisi.append(f'{p.name}: .mcp.json cita percorsi assenti qui: ' + ', '.join(persi))
        # chiudi cerca solo in tools/, il passo del pre-commit anche fra i modelli. Chi non ha chiudi conta lo stesso;
        # nella sorgente dei modelli chiudi li cerca anche li'.
        if p.name != BASE[1] and not ((p / 'tools/presidio-segreti.py').is_file()
                or (p / (hook or '.githooks') / 'pre-commit.d/segreti').is_file()
                and (p / '.claude/templates/tools/presidio-segreti.py').is_file()):
            senza_presidio.append(p.name)
    if senza_presidio:
        avvisi.append('nessun controllo di password e chiavi prima del commit, si risolve allineando al template: '
                      + ', '.join(senza_presidio))
    return avvisi


def verifica(a, m):
    esiti = []

    def riga(ok, testo):
        esiti.append(ok)
        print(f'  [{"x" if ok else " "}] {testo}')
    programmi = leggi(QUI / 'programmi.json')
    for p in programmi['base']:
        # Lo script gira gia' in Python, che su Linux si chiama python3.
        if (WIN or not p.get('solo_windows')) and p['comando'] != 'python':
            c = bool(shutil.which(p['comando']))
            riga(c, f'programma {p["comando"]}' + ('' if c else f': {p["serve"]}. {come_installare(p)}'))
    for c in ('npm', 'claude', 'codex', 'ssh'):
        riga(bool(shutil.which(c)), f'programma {c}')
    for p, stato in pacchetti_python():
        if stato == 'app':
            print(f'  [?] pacchetto Python {p["pacchetto"]}: qui si vede la copia privata dell\'app; lancia Kv da un terminale')
        else:
            riga(not stato, f'pacchetto Python {p["pacchetto"]}' + (stato and f': {p["serve"]}. Da un terminale, voce Kp'))
    for nome in BASE:
        r = esegui('git', '-C', a.destinazione / nome, 'log', '-1', '--format=%h %s', cattura=True)
        riga(r.returncode == 0, f'{nome}: ' + (r.stdout.strip() or (ALTRUI if RIFIUTO in r.stderr else 'assente, o git manca')))
    riga(bool(design_predefinito()), 'design system predefinito dei documenti' + ('' if design_predefinito() else ': voce Kd'))
    for famiglia, file in caratteri_mancanti(a.destinazione).items():
        if WIN or file:
            riga(False, f'carattere {famiglia}: ' + ('voce Kd' if file else 'il design system lo chiede e non lo contiene'))
        else:
            print(f'  [?] carattere {famiglia}: non c\'e\' su Linux, i documenti usano un ripiego')
    craft = strumento_craft(a.destinazione)
    if not craft:
        riga(False, 'applicazioni Craft: strumento assente nel template')
    for p in programmi['craft'] if craft else ():
        loc, dove = craft.versione_installata(p['app'], craft.sistema())
        ultima = ultimo_craft(craft, p['app'])[0]
        if dove and 'LocalCache' in Path(dove).resolve().parts:
            print(f'  [?] applicazione {p["app"]}: qui si vede la copia privata dell\'app; lancia Kv da un terminale')
        else:
            come = 'voce Kd' if not dove or craft.cartella_portatile() in Path(dove).parents else 'dal launcher ArtCraft'
            riga(bool(loc), f'applicazione {p["app"]}' + (f' {loc}' if loc else f': {p["serve"]}. Voce Kd') + (
                '' if not loc or loc == ultima else f': c\'e\' la {ultima}, {come}' if ultima else ': ultima versione non letta'))
    if craft and WIN:
        launcher = programma_registrato('ArtCraft Launcher')
        riga(launcher, 'ArtCraft Launcher, che aggiorna le applicazioni Craft' + ('' if launcher else ': voce Kd'))
        tutte, mancanti, portabili = suite_craft(craft)
        difetti = (['mancano ' + ', '.join(mancanti)] if mancanti else []) + (
            ['copie portabili invece di quelle di Windows: ' + ', '.join(portabili)] if portabili else [])
        riga(not difetti, 'applicazioni della suite ArtCraft: ' + ('; '.join(difetti) + '. Voce Kd' if difetti else f'{len(tutte)} su {len(tutte)}'))
    presidio = a.destinazione / BASE[0] / 'tools/presidio-segreti.py'
    r = esegui(sys.executable, presidio, '--programma', cattura=True) if presidio.is_file() else None
    riga(bool(r) and r.returncode == 0, 'chiudi cerca password e chiavi prima del commit')
    riga(bool(template_in_uso()), f'gli strumenti degli account trovano il template (~/{INDIRIZZO})')
    difetti = difetti_gancio(a.destinazione)
    riga(not difetti, 'controllo delle identita\' su ogni commit del PC' + (': ' + '; '.join(difetti) + '. Si corregge con la voce Kg' if difetti else ''))
    for tipo, file in (('claude', '.credentials.json'), ('codex', 'auth.json')):
        if not m['account'][tipo]:
            riga(False, f'nessun account {tipo} su questo PC')
        for n in m['account'][tipo]:
            radice = CASA / f'.{tipo}-account{n}'
            riga(radice.is_dir(), f'{tipo}-account{n}: configurato')
            riga((radice / file).exists(), f'{tipo}-account{n}: login fatto')
    nomi = [f'{t}-account{n}' for t in m['account'] for n in m['account'][t]]
    if WIN:
        # avvia.ps1 gira con -ExecutionPolicy Bypass e la passa ai figli: un terminale vero non ce l'ha.
        pulito = {k: v for k, v in os.environ.items() if k.upper() != 'PSEXECUTIONPOLICYPREFERENCE'}
        r = esegui('powershell', '-Command', f'Get-Command {",".join(nomi)} -ErrorAction Stop', cattura=True, env=pulito)
    else:
        r = esegui('bash', '-ic', 'type ' + ' '.join(nomi), cattura=True)
    riga(bool(nomi) and r.returncode == 0, 'comandi brevi in un terminale nuovo')
    elenco = QUI / 'conf/vscode/estensioni.txt'
    if elenco.exists():
        r = esegui('code', '--list-extensions', cattura=True)
        mancano = set(elenco.read_text(encoding='utf-8').lower().split()) - set((r.stdout if r else '').lower().split())
        riga(not mancano, 'estensioni VS Code' + (': mancano ' + ', '.join(sorted(mancano)) if mancano else ''))
    else:
        print('  [?] estensioni VS Code: si confrontano solo dal kit')
    r = esegui('ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10', 'git@github-personal', cattura=True)
    riga(bool(r) and 'successfully authenticated' in r.stderr, 'GitHub risponde con la chiave personale')
    # La chiave SSH vale per push e pull; richieste di unione e issue passano da gh, che ha un accesso suo.
    atteso = re.search(r'Hi ([\w-]+)!', r.stderr)
    r = esegui('gh', 'auth', 'status', '--active', '--hostname', 'github.com', cattura=True)
    trovato = re.search(r'account ([\w-]+)', r.stdout + r.stderr) if r.returncode == 0 else None
    giusto = bool(trovato) and (not atteso or trovato[1].lower() == atteso[1].lower())
    riga(giusto, 'gh: accesso a GitHub per le richieste di unione' + ('' if giusto else
         f': è {trovato[1]}, la chiave SSH è di {atteso[1]}' if trovato else f': {LOGIN_GH}'))
    assenti = [p for p in programmi['facoltativi'] if not shutil.which(p['comando'])]
    if assenti:
        print('\nFacoltativi assenti, si installano solo se servono:')
        for p in assenti:
            print(f'  {p["comando"]}: {p["serve"]}. {come_installare(p)}')
    altre = [x for x in craft.APPS if x != 'launcher' and x not in {p['app'] for p in programmi['craft']}
             and not craft.trova_cli(x, craft.sistema())] if craft and not WIN else []
    if altre:
        print('\nAltre applicazioni Craft assenti (tutte insieme con: avvia documenti --tutti):\n  ' + ', '.join(altre))
    if not (CASA / '.craft-apps/stili-per-identita.json').is_file():
        print('\nNessuno stile per i progetti di lavoro (~/.craft-apps): arriva con un kit creato sul PC che lo ha.')
    avvisi = avvisi_progetti(a.destinazione)
    if avvisi:
        print('\nDa guardare nei progetti:')
        for x in avvisi:
            print('  ' + x)
    print(f'\n{sum(esiti)} su {len(esiti)} a posto.')
    return 0 if all(esiti) else 1


def rimetti_esclusi(origine, salta):
    """I file che il kit non porta: senza, il rientro li leggerebbe come cancellati e li toglierebbe."""
    origine = lungo(origine)

    def completa(copia):
        for cartella, nomi, file in os.walk(origine):
            nomi[:] = [n for n in nomi if n not in RIGENERABILI]
            rel = Path(cartella).relative_to(origine)
            fuori = rel != Path('.') and any(salta(p.as_posix()) for p in (rel, *rel.parents) if p != Path('.'))
            for nome in file:
                dst = copia / rel / nome
                if (fuori or salta((rel / nome).as_posix()) or CREDENZIALI.match(nome)) and not dst.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(Path(cartella) / nome, dst)
    return completa


def kit_piu_vecchio(destinazione, nome, origine):
    """Un kit precedente allo snapshot riporterebbe indietro cio' che e' cambiato fra i due."""
    segno = destinazione / f'.{nome}.kit'
    archivio = segno if segno.exists() else QUI / 'progetti' / f'{nome}.zip'
    try:
        quando = datetime.datetime.strptime(f'{origine.parent.name} {origine.name}', '%Y-%m-%d %H-%M-%S')
    except ValueError:
        return False
    return archivio.exists() and datetime.datetime.fromtimestamp(archivio.stat().st_mtime) < quando


def riporta(a, m=None):
    if not a.progetti:
        raise SystemExit('Indica --progetti')
    # Windows accetta il nome con altre maiuscole, i confronti qui sotto no: si usa quello vero.
    presenti = [p.name for p in a.destinazione.iterdir() if p.is_dir()] if a.destinazione.is_dir() else []
    veri = {p.casefold(): p for p in presenti}
    a.progetti = list(dict.fromkeys(n if n in presenti else veri.get(n.casefold(), n) for n in a.progetti))
    uscita, origine = QUI.parent / 'rientro-casa', snapshot(a.snapshot)
    # Si controllano tutti i nomi prima di copiarne uno: un errore a meta' lascerebbe il lavoro in sospeso.
    problemi = []
    for nome in map(nome_valido, a.progetti):
        if not (a.destinazione / nome).is_dir():
            problemi.append(f'Non trovato: {a.destinazione / nome}')
        if (uscita / nome).exists():
            problemi.append(f'{uscita / nome} esiste gia\': rinominala, non la sovrascrivo.')
        if nome in SALTA and not (origine and (origine / nome).is_dir()):
            problemi.append(f'{nome}: il kit ne porta solo una parte e qui manca lo snapshot per completarlo. '
                            'Riportalo con git push da qui e git pull di la\'.')
        elif nome in SALTA and kit_piu_vecchio(a.destinazione, nome, origine):
            problemi.append(f'{nome}: il kit e\' piu\' vecchio dello snapshot e il rientro annullerebbe le modifiche '
                            'fatte fra i due. Riportalo con git push da qui e git pull di la\'.')
    if problemi:
        raise SystemExit('Non ho copiato niente.\n  ' + '\n  '.join(problemi))
    uscita.mkdir(exist_ok=True)
    for nome in a.progetti:
        copia_albero(a.destinazione / nome, uscita / nome,
                     rimetti_esclusi(origine / nome, SALTA[nome]) if nome in SALTA else None)
        print(f'  {nome}: copiato in {uscita / nome}')
    # Di la' il disco ha un'altra lettera: il comando cerca la cartella su tutti i dischi.
    disco = uscita.resolve()
    while not os.path.ismount(disco):
        disco = disco.parent
    dentro = uscita.resolve().relative_to(disco).as_posix().replace('/', '\\').replace("'", "''")
    # Tutti i progetti gia' riportati, non solo questi: dopo Importa quelli rimasti fuori non rientrano piu'.
    tutti = sorted(p.name for p in uscita.iterdir() if p.is_dir() and p.name in presenti)
    # Senza la cartella il comando si ferma: un valore vuoto farebbe confrontare lo snapshot con se stesso.
    comando = ('$c = Get-PSDrive -PSProvider FileSystem | '
               f"ForEach-Object {{ $_.Root + '{dentro}' }} | Where-Object {{ Test-Path -LiteralPath $_ }} | "
               "Select-Object -First 1; if (-not $c) { throw 'rientro-casa non trovata: collega il disco' }; "
               '.\\Rientro-Sviluppo.ps1 -Azione Anteprima -CartellaLavoro $c -Progetti '
               + ', '.join("'" + p.replace("'", "''") + "'" for p in tutti))
    scrivi(uscita / 'COMANDO-RIENTRO.txt', comando + '\n')
    print(f'Sul PC di partenza, da sync-dev, lancia questo comando. E\' salvato in {uscita / "COMANDO-RIENTRO.txt"}\n  {comando}\n'
          'Mostra soltanto che cosa cambierebbe: i file arrivano rilanciandolo con Importa al posto di Anteprima.')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('azione', nargs='?', default='piano',
                   choices=['esporta', 'piano', 'installa', 'copia', 'pacchetti', 'gancio', 'documenti', 'verifica', 'riporta'])
    p.add_argument('--kit', type=Path, help='esporta: cartella del kit')
    p.add_argument('--radice', type=Path, help='esporta: cartella dei progetti')
    p.add_argument('--destinazione', type=Path, help='cartella dei progetti su questo PC')
    p.add_argument('--snapshot', type=Path, help='cartella da cui copiare i progetti')
    p.add_argument('--progetti', nargs='+')
    p.add_argument('--tutti', action='store_true', help='copia: tutti i progetti; documenti: su Linux tutte le applicazioni Craft, su Windows lo sono sempre')
    a = p.parse_args()
    kit = (QUI / 'conf/macchina.json').exists()
    # Dal repository i progetti sono quelli accanto a lui, dal kit quelli della cartella locale.
    a.destinazione = a.destinazione or (
        DESTINAZIONE if kit or a.azione not in ('verifica', 'gancio', 'documenti') else QUI.parents[2])
    if a.azione == 'esporta':
        if not a.kit:
            p.error('esporta richiede --kit')
        a.radice = a.radice or QUI.parents[2]
        return esporta(a)
    if a.azione == 'pacchetti':
        return installa_pacchetti()
    if a.azione == 'gancio':
        return gancio(a.destinazione)
    if a.azione == 'documenti':
        return documenti(a.destinazione, a.tutti)
    if a.azione == 'verifica' and not kit:
        return verifica(a, macchina_senza_kit())
    if not kit:
        raise SystemExit('Questo comando si lancia dalla cartella del kit, non dal repository.')
    m = leggi(QUI / 'conf/macchina.json')
    if a.azione == 'piano':
        print(f'Destinazione {a.destinazione}\nSnapshot     {snapshot(a.snapshot) or "nessuno: si clona da GitHub"}')
        print(f'Account      Claude {m["account"]["claude"]}, Codex {m["account"]["codex"]}\nRepo noti    {len(m["repo"])}')
        print('Nessuna modifica. Per procedere: installa')
        return 0
    return {'installa': installa, 'copia': copia, 'verifica': verifica, 'riporta': riporta}[a.azione](a, m)


if __name__ == '__main__':
    for flusso in (sys.stdout, sys.stderr):
        flusso.reconfigure(encoding='utf-8', errors='replace')
    sys.exit(main())
