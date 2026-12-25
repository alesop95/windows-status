"""L'indice delle capacità arriva a Claude Code dall'hook di apertura e a Codex da AGENTS.md (M5, 2026-12-22).

Le prove usano i comandi veri: l'hook di progetto con il JSON che il client gli passa all'apertura e
dopo una compattazione, codex-parita come lo lanciano la passata e chiudi, lint-doc-references con
--inverso. Lanciato come script con l'argomento claude o codex esegue le prove di quel client, ed è
la forma con cui lo chiama la riga indice-capacita di parita-client.json.
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]


def modulo(nome, file):
    spec = importlib.util.spec_from_file_location(nome, TOOLS / file)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


cap = modulo("capacita_progetto", "capacita-progetto.py")
parita = modulo("codex_parita", "codex-parita.py")


def progetto(r: Path) -> Path:
    """Un progetto finto con catalogo, un adottato, uno strumento proprio, punti fermi e ripresa."""
    tpl = r / ".claude" / "templates"
    (tpl / "tools").mkdir(parents=True)
    (tpl / "PACKAGES.md").write_text(
        "| Pacchetto | Cosa fa | Quando | Istanza | Note |\n|---|---|---|---|---|\n"
        "| `md-unwrap` | Formatter Markdown a diff minimo | sempre | tools | - |\n", encoding="utf-8")
    (tpl / "AGENTS.md").write_text("# Istruzioni per Codex\n", encoding="utf-8")
    (tpl / "md-unwrap" / "tools").mkdir(parents=True)
    (tpl / "md-unwrap" / "tools" / "md-unwrap.py").write_text("", encoding="utf-8")
    (r / ".claude" / "pacchetti.json").write_text(json.dumps(
        {"versione": 1, "pacchetti": {"md-unwrap": {"stato": "adottato"}, "graphify": {"stato": "rifiutato"}}}),
        encoding="utf-8")
    (r / "tools").mkdir()
    (r / "tools" / "md-unwrap.py").write_text("", encoding="utf-8")
    (r / "tools" / "guardia-cv.py").write_text("", encoding="utf-8")
    (r / "_notes").mkdir()
    (r / "_notes" / "punti-fermi.md").write_text("# Punti fermi\n\n- Una decisione.\n", encoding="utf-8")
    (r / "_notes" / "RESUME-PROMPT.md").write_text("# Stato\n\nProssimo passo.\n", encoding="utf-8")
    (r / "CLAUDE.md").write_text("Skill riprendi all'apertura; punti fermi in _notes/punti-fermi.md.\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(r), "init", "-q"], check=True, capture_output=True)
    return r


def apertura(r: Path, sorgente: str) -> str:
    dati = {"hook_event_name": "SessionStart", "source": sorgente, "cwd": str(r)}
    p = subprocess.run([sys.executable, str(TOOLS / "memoria-sessione.py"), "hook", "--livello", "progetto"],
                       input=json.dumps(dati), capture_output=True, text=True, encoding="utf-8")
    return json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"] if p.stdout.strip() else ""


# --- Claude Code: l'hook di apertura ---------------------------------------------------------------

def test_claude_indice_iniettato_per_primo_all_apertura_e_dopo_la_compattazione(tmp_path):
    r = progetto(tmp_path)
    assert cap.scrivi(r) == 0
    for sorgente in ("startup", "compact"):
        testo = apertura(r, sorgente)
        assert testo.startswith("=== Indice delle capacità (.claude/capacita.md) ===")
        assert testo.index("Indice delle capacità") < testo.index("Punti fermi") < testo.index("Prossimo passo")
        assert "`guardia-cv`" in testo and "`md-unwrap` → `python tools/md-unwrap.py`" in testo
        assert cap.MARCA not in testo and len(testo) <= 10000


def test_claude_senza_file_l_indice_si_calcola_senza_scriverlo(tmp_path):
    r = progetto(tmp_path)
    testo = apertura(r, "startup")
    assert "Diagrammi, grafi e memoria" in testo and not (r / cap.FILE).exists()


def test_claude_un_progetto_senza_catalogo_non_riceve_un_indice_vuoto(tmp_path):
    (tmp_path / "_notes").mkdir()
    (tmp_path / "_notes" / "RESUME-PROMPT.md").write_text("# Stato\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True, capture_output=True)
    assert "Indice delle capacità" not in apertura(tmp_path, "startup")


# --- Codex: il blocco di AGENTS.md ------------------------------------------------------------------

def test_codex_agents_porta_lo_stesso_indice_una_volta_e_la_seconda_corsa_non_cambia_niente(tmp_path):
    r = progetto(tmp_path)
    (r / "AGENTS.md").write_text("# Istruzioni del progetto\n\nRiga scritta a mano.\n", encoding="utf-8")
    voci = parita.voci_capacita(r, [])
    parita.applica(r, voci)
    agents = (r / "AGENTS.md").read_text(encoding="utf-8")
    assert agents.count(parita.INIZIO_CAP) == 1 and "Riga scritta a mano." in agents
    indice = cap.corpo((r / cap.FILE).read_text(encoding="utf-8"))
    blocco = agents.split(parita.INIZIO_CAP, 1)[1].split(parita.FINE_CAP, 1)[0]
    # stesso testo, con i titoli scesi di un livello
    assert blocco.replace("### ", "## ").replace("## Indice", "# Indice").strip() == indice.strip()
    assert parita.voci_capacita(r, []) == []
    assert cap.controlla(r) == []


def test_codex_la_deriva_dell_indice_si_vede_nel_controllo(tmp_path):
    r = progetto(tmp_path)
    (r / "AGENTS.md").write_text("# A\n", encoding="utf-8")
    parita.applica(r, parita.voci_capacita(r, []))
    (r / "tools" / "nuovo.py").write_text("", encoding="utf-8")
    voci = parita.voci_capacita(r, [])
    assert {v["file"] for v in voci} == {cap.FILE, "AGENTS.md"}
    parita.applica(r, voci)
    assert (r / "AGENTS.md").read_text(encoding="utf-8").count(parita.INIZIO_CAP) == 1


# --- entrambi: l'indice come indice degli strumenti --------------------------------------------------

def test_indice_scritto_soddisfa_il_controllo_inverso(tmp_path):
    r = progetto(tmp_path)
    lint = [sys.executable, str(TOOLS / "lint-doc-references.py"), "--inverso", "--radice", str(r)]
    prima = subprocess.run(lint, capture_output=True, text=True, encoding="utf-8")
    assert prima.returncode == 1 and "tools/guardia-cv.py" in prima.stdout
    cap.scrivi(r)
    dopo = subprocess.run(lint, capture_output=True, text=True, encoding="utf-8")
    assert dopo.returncode == 0, dopo.stdout


def test_autotest_dello_strumento():
    p = subprocess.run([sys.executable, str(TOOLS / "capacita-progetto.py"), "--autotest"],
                       capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, p.stdout[-800:]


PROVE = {
    "claude": [test_claude_indice_iniettato_per_primo_all_apertura_e_dopo_la_compattazione,
               test_claude_senza_file_l_indice_si_calcola_senza_scriverlo,
               test_claude_un_progetto_senza_catalogo_non_riceve_un_indice_vuoto],
    "codex": [test_codex_agents_porta_lo_stesso_indice_una_volta_e_la_seconda_corsa_non_cambia_niente,
              test_codex_la_deriva_dell_indice_si_vede_nel_controllo],
}


if __name__ == "__main__":
    client = sys.argv[1] if len(sys.argv) > 1 else ""
    if client not in PROVE:
        print("uso: test_capacita_progetto.py claude|codex")
        sys.exit(2)
    falliti = 0
    for prova in PROVE[client] + [test_indice_scritto_soddisfa_il_controllo_inverso]:
        with tempfile.TemporaryDirectory(prefix="capacita-") as t:
            try:
                prova(Path(t))
                print("ok    " + prova.__name__)
            except AssertionError as e:
                falliti += 1
                print("ROSSO " + prova.__name__ + "  " + str(e)[:300])
    print("indice-capacita %s: %d prove, %d fallite" % (client, len(PROVE[client]) + 1, falliti))
    sys.exit(1 if falliti else 0)
