"""Gli hook git del template arrivano in ogni progetto (passo 5b, M2 dell'audit del 2026-12-22).

Prima arrivavano solo dove .githooks/pre-commit.d/ esisteva gia', e revisione, segreti e controllo
delle attribuzioni restavano dichiarati e non eseguiti in 37 progetti su 45. Le prove guardano che
la passata li porti, che aggiunga la riga LF in .gitattributes, che sia idempotente, che rispetti
un progetto con husky, e che il gancio globale deleghi il commit-msg del progetto.
"""

import shutil
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
TEMPLATE = TOOLS.parents[2]
STRUMENTO = TOOLS / "allinea-dal-template.py"
GANCIO = TEMPLATE / ".claude/templates/gancio-globale/hooks"


def git(root, *args, check=True):
    return subprocess.run(["git", "-C", str(root), *args], check=check, capture_output=True, text=True)


def progetto(tmp_path, husky=False):
    (tmp_path / "README.md").write_text("prova\n", encoding="utf-8")
    if husky:
        (tmp_path / ".husky").mkdir()
        (tmp_path / ".husky/pre-commit").write_text("#!/bin/sh\n", encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-qm", "base")


def applica(tmp_path):
    subprocess.run([sys.executable, str(STRUMENTO), "--template", str(TEMPLATE), "--progetto", str(tmp_path),
                    "--applica"], capture_output=True)


def fotografia(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(root).parts}


def test_hook_portati_e_idempotenti(tmp_path):
    progetto(tmp_path)
    applica(tmp_path)
    for rel in ("pre-commit", "commit-msg", "pre-commit.d/revisione", "pre-commit.d/segreti"):
        assert (tmp_path / ".githooks" / rel).is_file(), rel
    attr = (tmp_path / ".gitattributes").read_text(encoding="utf-8")
    assert ".githooks/** text eol=lf" in attr.splitlines()
    prima = fotografia(tmp_path)
    applica(tmp_path)
    assert fotografia(tmp_path) == prima


def test_progetto_con_husky_non_riceve_hook(tmp_path):
    progetto(tmp_path, husky=True)
    applica(tmp_path)
    assert not (tmp_path / ".githooks").exists()


def test_gancio_globale_delega_il_commit_msg_del_progetto(tmp_path):
    if shutil.which("sh") is None and shutil.which("bash") is None:
        return
    repo = tmp_path / "repo"
    repo.mkdir()
    progetto(repo)
    (repo / ".githooks").mkdir()
    shutil.copy(TEMPLATE / ".claude/templates/readme-sync/githooks/commit-msg", repo / ".githooks/commit-msg")
    ganci = tmp_path / "ganci"
    ganci.mkdir()
    shutil.copy(GANCIO / "commit-msg", ganci / "commit-msg")
    for f in ganci.iterdir():
        f.chmod(0o755)
    git(repo, "config", "core.hooksPath", ganci.as_posix())
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    git(repo, "add", "a.txt")
    rifiutato = git(repo, "-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-q",
                    "-m", "Prova\n\nCo-Authored-By: Qualcuno <prova@example.invalid>", check=False)
    assert rifiutato.returncode != 0
    accettato = git(repo, "-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-q",
                    "-m", "Prova senza attribuzioni", check=False)
    assert accettato.returncode == 0, accettato.stderr


def test_hook_uguale_ma_crlf_torna_lf(tmp_path):
    """Un hook uguale al template ma estratto con CRLF va riscritto: sh si fermerebbe su set -eu\\r."""
    progetto(tmp_path)
    applica(tmp_path)
    hook = tmp_path / ".githooks" / "pre-commit"
    hook.write_bytes(hook.read_bytes().replace(b"\n", b"\r\n"))
    applica(tmp_path)
    assert b"\r\n" not in hook.read_bytes()


def test_gitignore_utf16_non_si_corrompe(tmp_path):
    """Un .gitignore UTF-16, come lo scrive PowerShell 5, resta com'era e la riga si chiede a mano."""
    progetto(tmp_path)
    originale = "dist/\r\n".encode("utf-16")
    (tmp_path / ".gitignore").write_bytes(originale)
    r = subprocess.run([sys.executable, str(STRUMENTO), "--template", str(TEMPLATE), "--progetto", str(tmp_path),
                        "--applica"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert (tmp_path / ".gitignore").read_bytes() == originale
    assert "non UTF-8" in r.stdout + r.stderr


def test_gitignore_con_bom_conserva_il_bom(tmp_path):
    progetto(tmp_path)
    (tmp_path / ".gitignore").write_bytes(b"\xef\xbb\xbfdist/\n")
    applica(tmp_path)
    dati = (tmp_path / ".gitignore").read_bytes()
    assert dati.startswith(b"\xef\xbb\xbfdist/\n") and dati.count(b"\xef\xbb\xbf") == 1 and b"_notes/" in dati



def test_passi_bloccanti_lanciano_i_controlli_anche_in_un_progetto(tmp_path):
    """/code-review del 2026-12-23: nei progetti i due strumenti stanno solo nella copia dei modelli
    (39 progetti su 45 misurati, nessuno in tools/), e una correzione che limitava l'hook a tools/ e
    scripts/ li spegneva. L'hook deve trovarli e il loro esito deve fermare il commit."""
    import pytest
    sh = shutil.which("sh")
    if sh is None:
        pytest.skip("sh non disponibile")
    progetto(tmp_path)
    modelli = tmp_path / ".claude/templates/tools"
    modelli.mkdir(parents=True)
    for nome in ("presidio-segreti.py", "test-identita-personali.py"):
        (modelli / nome).write_text("import sys\nsys.exit(2)\n", encoding="utf-8")
    passi = TEMPLATE / ".claude/templates/readme-sync/githooks/pre-commit.d"
    env = dict(__import__("os").environ, PYTHON_CMD=sys.executable.replace("\\", "/"))
    for passo in ("segreti", "identita-personali"):
        r = subprocess.run([sh, str(passi / passo).replace("\\", "/")], cwd=tmp_path, env=env, capture_output=True)
        assert r.returncode == 2, (passo, r.stdout, r.stderr)
