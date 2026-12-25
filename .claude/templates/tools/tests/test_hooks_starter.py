"""Gli hook di hooks-starter nelle due forme, PowerShell e bash, con gli stessi ingressi.

Nessuna prova li eseguiva: la revisione di portabilita' del 2026-12-22 ne ha cambiato i commenti e
nuovi-strumenti.py li ha segnalati senza prova. Le due forme devono dare lo stesso verdetto, perche'
un progetto attiva l'una o l'altra a seconda della macchina.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[2] / "hooks-starter" / "hooks"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")
BASH = shutil.which("bash") if os.name != "nt" else None
FORME = [f for f, ok in (("ps1", POWERSHELL), ("sh", BASH)) if ok]


def lancia(nome, forma, ingresso="", cwd=None, env=None):
    hook = HOOKS / f"{nome}.{forma}"
    cmd = ([POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(hook)]
           if forma == "ps1" else [BASH, str(hook)])
    return subprocess.run(cmd, input=ingresso, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=cwd, env=env)


@pytest.mark.parametrize("forma", FORME)
@pytest.mark.parametrize("percorso,bloccato", [
    (".env", True), ("config/.env.local", True), ("chiavi/server.pem", True), ("id.key", True),
    (".git/config", True), ("repo/.git/HEAD", True), ("C:\\\\progetto\\\\.env", True),
    (".env.example", False), ("src/app.py", False), ("docs/env.md", False),
])
def test_protect_sensitive_files(forma, percorso, bloccato):
    r = lancia("protect-sensitive-files", forma, json.dumps({"tool_input": {"file_path": percorso}}))
    assert r.returncode == (2 if bloccato else 0), (percorso, r.stderr)


@pytest.mark.parametrize("forma", FORME)
def test_protect_lascia_passare_un_ingresso_rotto(forma):
    assert lancia("protect-sensitive-files", forma, "non json").returncode == 0


@pytest.mark.parametrize("forma", FORME)
def test_session_context_stampa_lo_stato(forma, tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".claude" / "memory").mkdir(parents=True)
    (tmp_path / ".claude" / "memory" / "index.md").write_text("# Indice\n\nPunto di ripresa: prova.\n", encoding="utf-8")
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(tmp_path))
    r = lancia("session-context", forma, cwd=str(tmp_path), env=env)
    assert r.returncode == 0, r.stderr
    assert "Contesto di ripresa" in r.stdout and "Punto di ripresa: prova." in r.stdout
