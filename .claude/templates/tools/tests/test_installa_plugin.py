"""installa-plugin.py: plugin dichiarati uguale plugin installati, misurato (M3 dell'audit del 2026-12-22).

Le prove girano sul processo vero, con un CLAUDE_CONFIG_DIR e un CODEX_HOME finti e con le CLI finte
che l'autotest dello strumento mette nel PATH: `--check` fallisce prima dell'installazione e passa
dopo, l'errore resta scritto nel progetto, la seconda corsa non lancia comandi.
"""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

STRUMENTO = Path(__file__).resolve().parents[1] / "installa-plugin.py"


def modulo():
    spec = importlib.util.spec_from_file_location("installa_plugin", STRUMENTO)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def ambiente(tmp_path, **extra):
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "CODEX_PONTE", "CLAUDE_PROJECT_DIR")}
    env.update({"USERPROFILE": str(tmp_path / "utente"), "HOME": str(tmp_path / "utente"), "FALSA_CHIAMATE": str(tmp_path / "chiamate.txt"),
                "PATH": modulo().falsa_cli(tmp_path / "bin") + os.pathsep + os.environ.get("PATH", "")})
    env.update(extra)
    return env


def progetto(tmp_path):
    r = tmp_path / "prj"
    (r / ".claude").mkdir(parents=True)
    (r / "_notes").mkdir()
    (r / ".claude/settings.json").write_text(json.dumps({
        "enabledPlugins": {"p@m": True},
        "extraKnownMarketplaces": {"m": {"source": {"source": "github", "repo": "o/m"}}}}), encoding="utf-8")
    return r


def lancia(r, env, *argomenti):
    return subprocess.run([sys.executable, str(STRUMENTO), *argomenti], cwd=str(r), env=env,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def test_autotest():
    r = subprocess.run([sys.executable, str(STRUMENTO), "--autotest"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr


def test_check_prima_e_dopo_con_claude_config_dir_finto(tmp_path):
    r = progetto(tmp_path)
    conto = tmp_path / "utente" / ".claude-account9"
    (conto / "plugins").mkdir(parents=True)
    (conto / "plugins/installed_plugins.json").write_text('{"plugins": {}}', encoding="utf-8")
    (tmp_path / "chiamate.txt").write_text("", encoding="utf-8")
    env = ambiente(tmp_path, CLAUDE_CONFIG_DIR=str(conto))
    assert lancia(r, env, "--check").returncode == 1
    fallita = lancia(r, dict(env, FALSA_FALLISCI="1"), "--installa")
    assert fallita.returncode == 1
    esiti = json.loads((r / "_notes/plugin-installazione.json").read_text(encoding="utf-8"))
    assert list(esiti.values())[0]["mancanti"] == ["p@m"]
    assert "fallita" in lancia(r, env, "--check").stdout
    assert lancia(r, env, "--installa").returncode == 0
    assert lancia(r, env, "--check").returncode == 0
    assert not (r / "_notes/plugin-installazione.json").exists()
    chiamate = (tmp_path / "chiamate.txt").read_text(encoding="utf-8").splitlines()
    assert lancia(r, env, "--installa").returncode == 0
    assert (tmp_path / "chiamate.txt").read_text(encoding="utf-8").splitlines() == chiamate


def test_codex_e_tutti_gli_account(tmp_path):
    r = progetto(tmp_path)
    (tmp_path / "chiamate.txt").write_text("", encoding="utf-8")
    cx = tmp_path / "utente" / ".codex-account1"
    cx.mkdir(parents=True)
    (cx / "auth.json").write_text("{}", encoding="utf-8")
    env = ambiente(tmp_path)
    assert lancia(r, env, "--check", "--tutti-gli-account").returncode == 1
    assert lancia(r, dict(env, CODEX_PONTE="1", CODEX_HOME=str(cx)), "--installa").returncode == 0
    chiamate = (tmp_path / "chiamate.txt").read_text(encoding="utf-8").splitlines()
    assert chiamate == ["codex plugin marketplace list", "codex plugin marketplace add o/m", "codex plugin marketplace upgrade",
                        "codex plugin add p@m", "codex plugin list --json"]
    assert lancia(r, env, "--check", "--tutti-gli-account").returncode == 0


def test_uscita_su_file_in_cp1252_non_perde_l_esito(tmp_path):
    """L'hook lancia --installa con l'uscita su un file: su Windows Python scrive allora in cp1252, e la
    CLI che fallisce stampa simboli fuori da cp1252. L'esito deve comunque restare scritto nel progetto."""
    r = progetto(tmp_path)
    conto = tmp_path / "utente" / ".claude-account9"
    (conto / "plugins").mkdir(parents=True)
    (tmp_path / "chiamate.txt").write_text("", encoding="utf-8")
    env = ambiente(tmp_path, CLAUDE_CONFIG_DIR=str(conto), FALSA_FALLISCI="1", PYTHONIOENCODING="cp1252")
    env.pop("PYTHONUTF8", None)
    fallita = lancia(r, env, "--installa")
    assert "Traceback" not in fallita.stderr, fallita.stderr
    assert fallita.returncode == 1
    esiti = json.loads((r / "_notes/plugin-installazione.json").read_text(encoding="utf-8"))
    assert "\u2718" in list(esiti.values())[0]["dettaglio"]
    check = lancia(r, env, "--check")
    assert "Traceback" not in check.stderr, check.stderr
    assert check.returncode == 1 and "fallita" in check.stdout
