"""Legami fra filoni, pacchetti e regole, e vault come grafo (audit M8 del 2026-12-22).

Le prove guardano lo strumento dall'esterno, come lo lanciano chiudi e un agente, Claude Code o
Codex: codici di uscita, idempotenza della scrittura, e l'accordo fra le cartelle del vault che
legami-filoni.py presuppone e quelle che vault-progetto.py crea.
"""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
LEGAMI = TOOLS / "legami-filoni.py"
VAULT = TOOLS.parent / "vault-di-progetto" / "tools" / "vault-progetto.py"
GUIDA = TOOLS / "guida-grafica.py"


def modulo(percorso, nome):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def lancia(*argomenti, cwd=None):
    ambiente = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, *map(str, argomenti)], capture_output=True, text=True, encoding="utf-8", cwd=cwd, env=ambiente)


def scrivi(base, rel, testo):
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(testo, encoding="utf-8", newline="\n")


def progetto(tmp_path):
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True, capture_output=True)
    scrivi(tmp_path, ".gitignore", "_vault/\n_notes/\n")
    scrivi(tmp_path, ".claude/templates/PACKAGES.md", "## Catalogo\n\n### Settore\n\n| `alfa` | x |\n")
    scrivi(tmp_path, "README.md", "# P\n\n[filoni](docs/FILONI.md)\n")
    scrivi(tmp_path, "docs/FILONI.md", "# Filoni\n\n| Tema | Filone | Stato | Settore di destinazione | Documento |\n|---|---|---|---|---|\n")
    scrivi(tmp_path, "docs/filone-a.md", "# A\n")
    dati = {"versione": 1, "filoni": [{"id": "a", "tema": "A", "filone": "Il filone A", "stato": "aperto", "situazione": "in corso",
                                        "settori": ["Settore"], "nota_settore": "", "documenti": ["docs/filone-a.md"],
                                        "pacchetti": ["alfa"], "skill": [], "regole": [], "strumenti": []}]}
    scrivi(tmp_path, "docs/filoni.json", json.dumps(dati) + "\n")
    return tmp_path


def test_autotest_dei_due_strumenti():
    for strumento in (LEGAMI, VAULT, GUIDA):
        r = lancia(strumento, "--autotest")
        assert r.returncode == 0, r.stdout[-2000:]
        assert ", 0 fallite" in r.stdout


def test_check_rosso_poi_verde_e_scrittura_idempotente(tmp_path):
    radice = progetto(tmp_path)
    prima = lancia(LEGAMI, "--check", "--radice", radice)
    assert prima.returncode == 1 and "non allineato" in prima.stdout
    assert lancia(LEGAMI, "--check", "--avviso", "--radice", radice).returncode == 0
    assert lancia(LEGAMI, "--scrivi", "--radice", radice).returncode == 0
    istantanea = {p: p.read_bytes() for p in (radice / "docs").iterdir()}
    assert lancia(LEGAMI, "--scrivi", "--radice", radice).returncode == 0
    assert istantanea == {p: p.read_bytes() for p in (radice / "docs").iterdir()}
    dopo = lancia(LEGAMI, "--check", "--radice", radice)
    assert dopo.returncode == 0, dopo.stdout
    assert "[filone-a.md](filone-a.md)" in (radice / "docs/FILONI.md").read_text(encoding="utf-8")
    grafo = lancia(LEGAMI, "--grafo", "--radice", radice)
    assert grafo.returncode == 0 and "2 nodi, 3 archi, 0 orfani" in grafo.stdout, grafo.stdout


def test_progetto_senza_filoni_controlla_solo_la_parte_generica(tmp_path):
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True, capture_output=True)
    scrivi(tmp_path, "README.md", "# P\n\n[guida](docs/guida.md)\n")
    scrivi(tmp_path, "docs/guida.md", "# Guida\n")
    assert lancia(LEGAMI, "--check", "--radice", tmp_path).returncode == 0
    scrivi(tmp_path, "docs/guida.md", "# Guida\n\n[[Altro]] e [rotto](nessuno.md)\n")
    r = lancia(LEGAMI, "--check", "--radice", tmp_path)
    assert r.returncode == 1 and "forma di Obsidian" in r.stdout and "collegamento rotto verso nessuno.md" in r.stdout


def test_cartelle_del_vault_concordano():
    legami = modulo(LEGAMI, "legami_filoni")
    vault = modulo(VAULT, "vault_progetto")
    assert legami.CARTELLE_VAULT == vault.COLLEGAMENTI


def test_vault_cerca_rinominato_e_verifica_come_avviso(tmp_path):
    r = lancia(VAULT, "cerca", "grafo")
    assert r.returncode == 2 and "cerca-plugin" in r.stderr
    assert lancia(VAULT, "verifica", "--radice", tmp_path).returncode == 1
    assert lancia(VAULT, "verifica", "--avviso", "--radice", tmp_path).returncode == 0


def test_vault_trova_e_vicini_senza_vault(tmp_path):
    scrivi(tmp_path, ".claude/memory/index.md", "# Indice\n\nRegistro delle decisioni.\n")
    scrivi(tmp_path, "docs/nota.md", "Vedi [indice](../.claude/memory/index.md).\n")
    trova = lancia(VAULT, "trova", "decisioni", "--radice", tmp_path)
    assert trova.returncode == 0 and trova.stdout.startswith(".claude/memory/index.md")
    vicini = lancia(VAULT, "vicini", "index.md", "--radice", tmp_path)
    assert vicini.returncode == 0 and "in entrata (1):\n  docs/nota.md" in vicini.stdout, vicini.stdout


def test_guida_grafica_legge_la_tabella_generata():
    guida = modulo(GUIDA, "guida_grafica")
    righe = guida.filoni("| Tema | Filone | Stato | Settore di destinazione | Documento |\n|---|---|---|---|---|\n"
                         "| T | F | vedi [x.md](x.md) | S | [a.md](a.md), [b.md](b.md) |\n")
    assert righe == [{"nome": "T", "stato": "vedi x.md", "settore": "S", "documento": "docs/a.md"}]
