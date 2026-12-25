"""verifica-milestone --prova-chiusura: il verde di -SoloControlli prevede la chiusura vera.

Otto lezioni di cinque progetti (2026-12-23): «Controlli verdi» e poi chiudi si fermava per uno
stage già pieno, una consegna del template in sospeso o un controllo sullo stage. Ogni caso verifica
anche che l'indice vero resti identico, perché la prova lavora su una copia.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

VM = Path(__file__).resolve().parents[1] / "verifica-milestone.py"

# Un controllo sullo stage finto, nella posizione dei progetti: rifiuta un file «vietato» in stage.
FINTO = '''import subprocess, sys
nomi = subprocess.run(["git", "diff", "--cached", "--name-only"], capture_output=True, text=True).stdout.split()
bad = [n for n in nomi if "vietato" in n]
print("trovato " + ", ".join(bad) if bad else "pulito")
sys.exit(1 if bad else 0)
'''


def repo(tmp_path, identita=True):
    r = tmp_path / "prj"
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    if identita:
        subprocess.run(["git", "-C", str(r), "config", "user.name", "x"], check=True)
        subprocess.run(["git", "-C", str(r), "config", "user.email", "prova@example.invalid"], check=True)
    (r / "tools").mkdir()
    (r / "tools" / "test-identita-personali.py").write_text(FINTO, encoding="utf-8")
    (r / "a.txt").write_text("a\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(r), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=x", "-c", "user.email=prova@example.invalid",
                    "commit", "-qm", "base"], check=True)
    return r


def prova(r):
    return subprocess.run([sys.executable, str(VM), "--radice", str(r), "--prova-chiusura"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=dict(os.environ, PYTHONIOENCODING="utf-8"))


def indice(r):
    return (r / ".git" / "index").read_bytes()


def test_cambio_pulito_passa_e_non_tocca_lo_stage(tmp_path):
    r = repo(tmp_path)
    (r / "b.txt").write_text("b\n", encoding="utf-8")
    prima = indice(r)
    esito = prova(r)
    assert esito.returncode == 0 and "1 file passerebbero" in esito.stdout, esito.stderr
    assert indice(r) == prima


def test_un_controllo_sullo_stage_che_fermerebbe_il_commit(tmp_path):
    r = repo(tmp_path)
    (r / "vietato.txt").write_text("x\n", encoding="utf-8")
    prima = indice(r)
    esito = prova(r)
    assert esito.returncode == 1 and "test-identita-personali.py fermerebbe il commit" in esito.stderr
    assert "vietato.txt" in esito.stderr
    assert indice(r) == prima


def test_stage_gia_pieno(tmp_path):
    r = repo(tmp_path)
    (r / "b.txt").write_text("b\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(r), "add", "b.txt"], check=True)
    esito = prova(r)
    assert esito.returncode == 1 and "stage già presente" in esito.stderr


def test_consegna_del_template_in_sospeso(tmp_path):
    r = repo(tmp_path)
    (r / "a.txt").write_text("cambiato dalla passata\n", encoding="utf-8")
    (r / ".git" / "allineamento-in-sospeso.json").write_text(
        json.dumps({"scritto": "2026-12-23", "file": ["a.txt"]}), encoding="utf-8")
    esito = prova(r)
    assert esito.returncode == 1 and "chiudi-allineamento" in esito.stderr


def test_identita_locale_assente(tmp_path):
    r = repo(tmp_path, identita=False)
    (r / "b.txt").write_text("b\n", encoding="utf-8")
    esito = prova(r)
    assert esito.returncode == 1 and "identità git locale non impostata" in esito.stderr


def marcatore(r, file, impronte):
    (r / ".git" / "allineamento-in-sospeso.json").write_text(
        json.dumps({"scritto": "2026-12-23", "file": file, "impronte": impronte}), encoding="utf-8")


def sha(r, rel):
    import hashlib
    return hashlib.sha256((r / rel).read_bytes()).hexdigest()


def test_con_le_impronte_un_file_com_era_consegnato_resta_in_sospeso(tmp_path):
    r = repo(tmp_path)
    (r / "a.txt").write_text("dalla passata\n", encoding="utf-8")
    marcatore(r, ["a.txt"], {"a.txt": sha(r, "a.txt")})
    assert prova(r).returncode == 1


def test_un_file_ritoccato_dal_progetto_dopo_la_passata_non_e_piu_in_sospeso(tmp_path):
    r = repo(tmp_path)
    (r / "a.txt").write_text("dalla passata\n", encoding="utf-8")
    marcatore(r, ["a.txt"], {"a.txt": sha(r, "a.txt")})
    (r / "a.txt").write_text("dalla passata, poi ritoccato dal progetto\n", encoding="utf-8")
    esito = prova(r)
    assert esito.returncode == 0, esito.stderr


def test_un_file_nato_dopo_sotto_una_cartella_generata_e_del_progetto(tmp_path):
    r = repo(tmp_path)
    (r / "gen").mkdir()
    (r / "gen" / "x.md").write_text("generato\n", encoding="utf-8")
    marcatore(r, ["gen/"], {"gen/x.md": sha(r, "gen/x.md")})
    (r / "gen" / "nuovo-del-progetto.md").write_text("mio\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(r), "add", "gen/x.md"], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=x", "-c", "user.email=prova@example.invalid",
                    "commit", "-qm", "consegna committata"], check=True)
    esito = prova(r)
    assert esito.returncode == 0, esito.stderr


def test_una_risoluzione_incoerente_si_vede_gia_a_secco(tmp_path):
    r = repo(tmp_path)
    (r / ".claude").mkdir()
    (r / ".claude" / "allineamento-risolti.json").write_text(
        json.dumps({"a.txt": {"testa": "x", "locale_sha256_lf": "0" * 64}}), encoding="utf-8")
    (r / "a.txt").write_text("fuso a mano\n", encoding="utf-8")
    prima = indice(r)
    esito = prova(r)
    assert esito.returncode != 0 and "risoluzione incoerente" in esito.stdout + esito.stderr, esito.stdout
    assert indice(r) == prima


def test_un_passo_dell_hook_che_fermerebbe_il_commit_si_vede_a_secco(tmp_path):
    """/code-review del 2026-12-23: l'hook pre-commit del progetto lancia la copia dei modelli dei
    controlli, che chiudi non lancia; la prova a secco deve ripeterla."""
    r = repo(tmp_path)
    (r / "tools" / "test-identita-personali.py").unlink()
    modelli = r / ".claude" / "templates" / "tools"
    modelli.mkdir(parents=True)
    (modelli / "presidio-segreti.py").write_text("import sys\nprint('gitleaks assente')\nsys.exit(2)\n", encoding="utf-8")
    passi = r / ".githooks" / "pre-commit.d"
    passi.mkdir(parents=True)
    (passi / "segreti").write_text("#!/bin/sh\n", encoding="utf-8")
    (r / "b.txt").write_text("b\n", encoding="utf-8")
    esito = prova(r)
    assert esito.returncode != 0 and "passo segreti" in esito.stdout + esito.stderr, esito.stdout
