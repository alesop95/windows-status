"""Il controllo di password e chiavi parte davvero nei progetti, non solo nel template (L-032).

Dal 2026-12-09 lo strumento arrivava nei progetti e quasi nessuno lo eseguiva: chiudi lo cercava solo
in tools/ e scripts/, il gancio globale non lo lanciava e il passo del pre-commit usciva con 0 quando
non poteva guardare. Qui il commit si fa davvero, con il gancio globale di una macchina finta, in un
progetto appena allineato e in uno mai allineato. La chiave si genera al momento e non si stampa.
"""

import importlib.util
import os
import random
import shutil
import string
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
TEMPLATE = TOOLS.parents[2]
MODELLI = TEMPLATE / ".claude/templates"
PRESIDIO = TOOLS / "presidio-segreti.py"
PASSO = MODELLI / "readme-sync/githooks/pre-commit.d/segreti"

senza_gitleaks = subprocess.run([sys.executable, str(PRESIDIO), "--programma"], capture_output=True).returncode != 0


def trova_sh():
    """Da PowerShell nel PATH c'è solo Git/cmd: senza cercarlo accanto a git le prove si saltavano tutte
    e la parità, che chiudi lancia da lì, era verde senza aver provato niente."""
    accanto = Path(shutil.which("git") or "").resolve().parent.parent / "bin/sh.exe"
    return shutil.which("sh") or (str(accanto) if accanto.is_file() else None)


SH = trova_sh()
pytestmark = pytest.mark.skipif(senza_gitleaks or SH is None, reason="servono gitleaks e sh")


def chiave():
    caso = random.SystemRandom()
    return "gh" + "p_" + "".join(caso.choice(string.ascii_letters + string.digits) for _ in range(36))


@pytest.fixture
def macchina(tmp_path):
    """Una home finta con il gancio globale attivo, il percorso del template e un elenco di identità."""
    home = tmp_path / "home"
    (home / ".config").mkdir(parents=True)
    # Senza questa cartella PowerShell scrive la propria cache in quella corrente, cioè nel template.
    (home / "AppData/Local").mkdir(parents=True)
    ganci = home / ".githooks"
    shutil.copytree(MODELLI / "gancio-globale/hooks", ganci)
    for f in ganci.iterdir():
        f.chmod(0o755)
    (home / ".config/template-claude-path.txt").write_text(TEMPLATE.as_posix() + "\n", encoding="utf-8")
    (home / ".config/identita-personali.txt").write_text("voce-inesistente-di-prova\n", encoding="utf-8")
    (home / ".gitconfig").write_text('[safe]\n\tdirectory = *\n[core]\n\thooksPath = "%s"\n' % ganci.as_posix(), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(HOME=str(home), USERPROFILE=str(home), GIT_CONFIG_GLOBAL=str(home / ".gitconfig"),
               PYTHON_CMD=sys.executable.replace("\\", "/"), PYTHONIOENCODING="utf-8")
    return env


def git(root, env, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env)


def progetto(tmp_path, env, allineato):
    r = tmp_path / "progetto"
    r.mkdir()
    git(r, env, "init", "-q", "-b", "main")
    git(r, env, "config", "user.name", "Prova")
    git(r, env, "config", "user.email", "prova@example.invalid")
    (r / "README.md").write_text("prova\n", encoding="utf-8")
    git(r, env, "add", "-A")
    assert git(r, env, "commit", "-qm", "base").returncode == 0
    if allineato:
        subprocess.run([sys.executable, str(TOOLS / "allinea-dal-template.py"), "--template", str(TEMPLATE),
                        "--progetto", str(r), "--applica"], capture_output=True, env=env)
        assert (r / ".claude/templates/tools/presidio-segreti.py").is_file()
        assert not (r / "tools/presidio-segreti.py").exists()
    return r


@pytest.mark.parametrize("allineato", [True, False], ids=["appena-allineato", "mai-allineato"])
def test_il_commit_con_una_chiave_si_rifiuta_e_quello_pulito_passa(tmp_path, macchina, allineato):
    r = progetto(tmp_path, macchina, allineato)
    segreto = chiave()
    (r / "conf.py").write_text("CHIAVE = '%s'\n" % segreto, encoding="utf-8")
    git(r, macchina, "add", "conf.py")
    prima = git(r, macchina, "rev-parse", "HEAD").stdout
    esito = git(r, macchina, "commit", "-qm", "con la chiave")
    uscita = esito.stdout + esito.stderr
    assert esito.returncode != 0 and git(r, macchina, "rev-parse", "HEAD").stdout == prima
    assert "presidio-segreti" in uscita, "rifiutato per un altro motivo"
    assert segreto not in uscita
    (r / "conf.py").write_text("CHIAVE = None\n", encoding="utf-8")
    git(r, macchina, "add", "conf.py")
    esito = git(r, macchina, "commit", "-qm", "senza la chiave")
    assert esito.returncode == 0, esito.stdout + esito.stderr


def test_i_file_del_template_non_fermano_il_primo_commit_di_un_progetto(tmp_path, macchina):
    """Niente di ciò che il template consegna si scambia per un segreto. Si legge il disco e non HEAD, da
    cui consegna la passata: così un esempio sbagliato si vede prima di essere committato."""
    r = tmp_path / "progetto"
    r.mkdir()
    git(r, macchina, "init", "-q")
    for rel in git(TEMPLATE, macchina, "ls-files", "-z", "--", ".claude").stdout.split("\0"):
        if rel and (TEMPLATE / rel).is_file():
            (r / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(TEMPLATE / rel, r / rel)
    assert git(r, macchina, "add", "-A", "-f").returncode == 0
    assert len(git(r, macchina, "diff", "--cached", "--name-only").stdout.splitlines()) > 100
    esito = subprocess.run([sys.executable, str(PRESIDIO), "--radice", str(r), "--stage"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=macchina)
    assert esito.returncode == 0, esito.stdout


def test_un_repository_che_non_ignora_le_note_non_riceve_file(tmp_path, macchina):
    r = progetto(tmp_path, macchina, False)
    (r / "a.txt").write_text("a\n", encoding="utf-8")
    git(r, macchina, "add", "a.txt")
    assert git(r, macchina, "commit", "-qm", "a").returncode == 0
    assert git(r, macchina, "status", "--porcelain").stdout == "" and not (r / "_notes").exists()


def test_il_gancio_si_ferma_se_il_controllo_manca(tmp_path, macchina):
    """Un template senza lo strumento, e una macchina che non trova nessun template."""
    r = progetto(tmp_path, macchina, False)
    (r / "a.txt").write_text("a\n", encoding="utf-8")
    git(r, macchina, "add", "a.txt")
    percorso = Path(macchina["HOME"]) / ".config/template-claude-path.txt"
    monco = tmp_path / "monco/.claude/templates/tools"
    monco.mkdir(parents=True)
    shutil.copy(TOOLS / "test-identita-personali.py", monco)
    for valore in (tmp_path / "monco", tmp_path / "assente"):
        percorso.write_text(valore.as_posix() + "\n", encoding="utf-8")
        esito = git(r, macchina, "commit", "-qm", "a")
        assert esito.returncode != 0 and "password e chiavi" in esito.stdout + esito.stderr, valore


def test_il_passo_segreti_si_ferma_se_non_puo_guardare(tmp_path, macchina):
    r = progetto(tmp_path, macchina, False)
    passo = str(PASSO).replace("\\", "/")
    senza_file = subprocess.run([SH, passo], cwd=r, env=macchina, capture_output=True)
    assert senza_file.returncode == 1
    # PATH senza Python: resta solo un git finto, che risponde con la radice.
    finto = tmp_path / "bin"
    finto.mkdir()
    (finto / "git").write_text("#!/bin/sh\npwd\n", encoding="utf-8", newline="\n")
    (finto / "git").chmod(0o755)
    env = {k: v for k, v in macchina.items() if k not in ("PYTHON_CMD", "PATH", "Path")}
    senza_python = subprocess.run([SH, passo], cwd=r, env=dict(env, PATH=str(finto)), capture_output=True)
    assert senza_python.returncode == 1 and b"Python" in senza_python.stderr, senza_python.stderr


def test_un_gitleaks_troppo_vecchio_ferma(tmp_path, monkeypatch, capsys):
    """Il pacchetto di Debian e Ubuntu esce con 1 senza cercare: non vale come pulito, nemmeno se c'è il
    rapporto di una corsa precedente, e --programma lo dice prima (L-034)."""
    spec = importlib.util.spec_from_file_location("presidio_provato", PRESIDIO)
    presidio = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(presidio)
    rapporto = tmp_path / "rapporto.json"
    rapporto.write_text('[{"RuleID": "corsa-precedente"}]', encoding="utf-8")
    monkeypatch.setattr(presidio, "trova_gitleaks", lambda *a: "gitleaks")
    monkeypatch.setattr(presidio.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, b"", b""))
    with pytest.raises(SystemExit, match="8.19"):
        presidio._gitleaks(tmp_path, False, "gitleaks", rapporto)
    assert presidio.main(["--programma"]) == 2 and "8.19" in capsys.readouterr().out


def chiudi(r, env, *extra):
    if os.name == "nt":
        comando = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOOLS / "chiudi-sessione.ps1"),
                   "-Radice", str(r), "-Messaggio", "Prova", "-Si", "-NoPush", "-NoWipe", *extra]
    else:
        comando = ["bash", str(TOOLS / "chiudi-sessione.sh"), "--radice", str(r), "--messaggio", "Prova", "--si",
                   "--no-push", "--no-wipe", *extra]
    p = subprocess.run(comando, capture_output=True, env=env, timeout=300, stdin=subprocess.DEVNULL)
    return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")


def con_i_modelli(r, env, *nomi):
    """Il progetto come lo lascia la passata: gli strumenti stanno solo nella copia dei modelli."""
    dest = r / ".claude/templates/tools"
    dest.mkdir(parents=True, exist_ok=True)
    for nome in nomi:
        shutil.copy(TOOLS / nome, dest / nome)
    (r / ".gitignore").write_text("_notes/\n", encoding="utf-8")
    # Il gancio globale si spegne: qui si misura chiudi da solo.
    git(r, env, "config", "core.hooksPath", (r.parent / "nessuno").as_posix())
    git(r, env, "add", "-A")
    assert git(r, env, "commit", "-qm", "strumenti").returncode == 0


def test_chiudi_esegue_il_controllo_dalla_copia_dei_modelli(tmp_path, macchina):
    r = progetto(tmp_path, macchina, False)
    con_i_modelli(r, macchina, "presidio-segreti.py", "test-identita-personali.py")
    segreto = chiave()
    (r / "conf.py").write_text("CHIAVE = '%s'\n" % segreto, encoding="utf-8")
    prima = git(r, macchina, "rev-parse", "HEAD").stdout
    rc, uscita = chiudi(r, macchina)
    assert rc == 1 and "segreti in stage" in uscita and segreto not in uscita, uscita
    assert git(r, macchina, "rev-parse", "HEAD").stdout == prima
    (r / "conf.py").write_text("CHIAVE = None\n", encoding="utf-8")
    rc, uscita = chiudi(r, macchina)
    assert git(r, macchina, "rev-parse", "HEAD").stdout != prima, uscita


@pytest.mark.parametrize("manca", ["presidio-segreti.py", "test-identita-personali.py"])
def test_chiudi_si_ferma_se_manca_un_controllo_di_sicurezza(tmp_path, macchina, manca):
    r = progetto(tmp_path, macchina, False)
    con_i_modelli(r, macchina, *({"presidio-segreti.py", "test-identita-personali.py"} - {manca}))
    (r / "a.txt").write_text("a\n", encoding="utf-8")
    prima = git(r, macchina, "rev-parse", "HEAD").stdout
    rc, uscita = chiudi(r, macchina)
    assert rc == 1 and "Controlli falliti: " + manca in uscita, uscita
    assert git(r, macchina, "rev-parse", "HEAD").stdout == prima


def test_la_prova_a_secco_vede_la_chiave_e_il_controllo_mancante(tmp_path, macchina):
    r = progetto(tmp_path, macchina, False)
    con_i_modelli(r, macchina, "presidio-segreti.py", "test-identita-personali.py")
    (r / "conf.py").write_text("CHIAVE = '%s'\n" % chiave(), encoding="utf-8")

    def prova():
        p = subprocess.run([sys.executable, str(TOOLS / "verifica-milestone.py"), "--radice", str(r), "--prova-chiusura"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=macchina)
        return p.returncode, p.stdout + p.stderr
    rc, uscita = prova()
    assert rc == 1 and "presidio-segreti.py fermerebbe il commit" in uscita, uscita
    (r / ".claude/templates/tools/presidio-segreti.py").unlink()
    rc, uscita = prova()
    assert rc == 1 and "presidio-segreti.py assente" in uscita, uscita
