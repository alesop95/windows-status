"""L'hook Stop di progetto ferma una volta la fine del giro se il codice e' cambiato dopo la memoria.

M6d dell'audit del 2026-12-22. Si prova sul comando vero che il settings.json del progetto lancia,
con il JSON che il client passa all'hook.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

STRUMENTO = Path(__file__).resolve().parents[1] / "memoria-sessione.py"


def stop(radice, attivo=False):
    dati = {"hook_event_name": "Stop", "cwd": str(radice), "stop_hook_active": attivo}
    p = subprocess.run([sys.executable, str(STRUMENTO), "hook", "--livello", "progetto"], input=json.dumps(dati),
                       capture_output=True, text=True, encoding="utf-8")
    return p.stdout


def evento(radice, nome, **altro):
    dati = {"hook_event_name": nome, "cwd": str(radice), **altro}
    return subprocess.run([sys.executable, str(STRUMENTO), "hook", "--livello", "progetto"], input=json.dumps(dati),
                          capture_output=True, text=True, encoding="utf-8").stdout


def progetto(tmp_path, memoria=True):
    if memoria:
        (tmp_path / ".claude/memory").mkdir(parents=True)
        (tmp_path / "_notes").mkdir()
        (tmp_path / ".claude/memory/progress.md").write_text("# Work-log\n", encoding="utf-8")
        (tmp_path / "_notes/RESUME-PROMPT.md").write_text("# Stato\n", encoding="utf-8")
    (tmp_path / "README").write_text("x\n", encoding="utf-8")
    for args in (["init", "-q"], ["add", "-A"],
                 ["-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-qm", "base"]):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)
    vecchio = time.time() - 3600
    if memoria:
        for f in (tmp_path / ".claude/memory/progress.md", tmp_path / "_notes/RESUME-PROMPT.md"):
            os.utime(f, (vecchio, vecchio))
    return vecchio


def test_codice_cambiato_nel_giro_blocca_una_volta(tmp_path):
    progetto(tmp_path)
    evento(tmp_path, "UserPromptSubmit", prompt="aggiungi lo strumento")
    (tmp_path / "strumento.py").write_text("print(1)\n", encoding="utf-8")
    uscita = stop(tmp_path)
    assert '"decision": "block"' in uscita and "strumento.py" in uscita
    assert stop(tmp_path, attivo=True).strip() == ""
    (tmp_path / ".claude/memory/progress.md").write_text("# Work-log\n\nvoce\n", encoding="utf-8")
    assert '"decision"' not in stop(tmp_path)


def test_una_modifica_vecchia_non_ferma_un_giro_di_conversazione(tmp_path):
    vecchio = progetto(tmp_path)
    f = tmp_path / "vecchio.py"
    f.write_text("print(1)\n", encoding="utf-8")
    os.utime(f, (vecchio + 60, vecchio + 60))
    evento(tmp_path, "UserPromptSubmit", prompt="che cosa manca?")
    assert stop(tmp_path).strip() == ""


def test_i_file_del_sistema_di_progetto_non_chiedono_la_voce(tmp_path):
    progetto(tmp_path)
    evento(tmp_path, "UserPromptSubmit", prompt="allinea")
    (tmp_path / ".claude/templates/tools").mkdir(parents=True)
    (tmp_path / ".claude/templates/tools/x.py").write_text("print(1)\n", encoding="utf-8")
    (tmp_path / ".githooks").mkdir()
    (tmp_path / ".githooks/pre-commit").write_text("#!/bin/sh\n", encoding="utf-8")
    assert stop(tmp_path).strip() == ""


def test_senza_documenti_di_memoria_non_si_blocca(tmp_path):
    progetto(tmp_path, memoria=False)
    evento(tmp_path, "UserPromptSubmit", prompt="aggiungi")
    (tmp_path / "strumento.py").write_text("print(1)\n", encoding="utf-8")
    assert stop(tmp_path).strip() == ""


def test_una_decisione_nel_prompt_porta_il_promemoria(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".claude/memory").mkdir(parents=True)

    def prompt(testo):
        dati = {"hook_event_name": "UserPromptSubmit", "cwd": str(tmp_path), "prompt": testo}
        return subprocess.run([sys.executable, str(STRUMENTO), "hook", "--livello", "progetto"],
                              input=json.dumps(dati), capture_output=True, text=True, encoding="utf-8").stdout

    assert "punti-fermi" in prompt("D'ora in poi i commit li faccio io")
    assert prompt("che ore sono?").strip() == ""
    for ordinaria in ("voglio vedere lo stato del build", "deve compilare anche la versione ES", "confermo, vai"):
        assert prompt(ordinaria).strip() == "", ordinaria
