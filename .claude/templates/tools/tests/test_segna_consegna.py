"""La seconda corsa della passata non riattribuisce a se' i file che il progetto ha ritoccato.

Dal 2026-12-23, /code-review di allinea-dal-template.py: le impronte della corsa precedente si
caricavano, ma ogni file di quella corsa si rimisurava dal disco, e un file cambiato dal progetto
fra le due corse tornava a risultare consegna della passata.
"""
import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

STRUMENTO = Path(__file__).resolve().parents[1] / "allinea-dal-template.py"


def _modulo():
    spec = importlib.util.spec_from_file_location("allinea_dal_template", STRUMENTO)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_seconda_corsa_conserva_l_impronta_del_file_ritoccato(tmp_path):
    m = _modulo()
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    (tmp_path / "a.md").write_bytes(b"consegnato\n")
    m.segna_consegna(tmp_path, [{"esito": "NUOVO", "file": "a.md", "template": "a.md"}], False, "x")
    prima = hashlib.sha256(b"consegnato\n").hexdigest()
    (tmp_path / "a.md").write_bytes(b"ritoccato dal progetto\n")
    (tmp_path / "b.md").write_bytes(b"seconda corsa\n")
    m.segna_consegna(tmp_path, [{"esito": "NUOVO", "file": "b.md", "template": "b.md"}], False, "x")
    dati = json.loads((tmp_path / ".git" / "allineamento-in-sospeso.json").read_text(encoding="utf-8"))
    assert dati["file"] == ["a.md", "b.md"]
    assert dati["impronte"]["a.md"] == prima
    assert dati["impronte"]["b.md"] == hashlib.sha256(b"seconda corsa\n").hexdigest()


def test_cartella_generata_si_rimisura_a_ogni_corsa(tmp_path):
    m = _modulo()
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    skill = tmp_path / ".agents" / "skills" / "x" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_bytes(b"prima generazione\n")
    m.segna_consegna(tmp_path, [{"esito": "NUOVO", "file": "a.md", "template": "a.md"},
                                {"esito": "NUOVO", "file": ".agents/skills/x/SKILL.md", "template": None}], False, "x")
    skill.write_bytes(b"rigenerata dalla seconda corsa\n")
    # la seconda corsa la rigenera e codex-parita la elenca negli esiti
    m.segna_consegna(tmp_path, [{"esito": "NUOVO", "file": "b.md", "template": "b.md"},
                                {"esito": "VECCHIO", "file": ".agents/skills/x/SKILL.md", "template": None}], False, "x")
    dati = json.loads((tmp_path / ".git" / "allineamento-in-sospeso.json").read_text(encoding="utf-8"))
    assert dati["impronte"][".agents/skills/x/SKILL.md"] == hashlib.sha256(b"rigenerata dalla seconda corsa\n").hexdigest()


def _verifica():
    spec = importlib.util.spec_from_file_location("verifica_milestone", STRUMENTO.with_name("verifica-milestone.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_file_elencato_senza_impronta_resta_in_sospeso(tmp_path):
    """Un marcatore di prima delle impronte, esteso da una corsa nuova, non perde i propri file."""
    v = _verifica()
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    (tmp_path / "x.md").write_bytes(b"vecchia corsa\n")
    (tmp_path / "y.md").write_bytes(b"nuova corsa\n")
    (tmp_path / "gen").mkdir()
    (tmp_path / "gen" / "nato-dopo.md").write_bytes(b"del progetto\n")
    (tmp_path / ".git" / "allineamento-in-sospeso.json").write_text(json.dumps({
        "file": ["gen/", "x.md", "y.md"],
        "impronte": {"y.md": hashlib.sha256(b"nuova corsa\n").hexdigest()}}), encoding="utf-8")
    attivi, _ = v.consegna_in_sospeso(tmp_path, ["gen/nato-dopo.md", "x.md", "y.md"])
    assert attivi == ["x.md", "y.md"]


def test_agents_risolto_resta_risolto_dopo_il_blocco():
    """Una risoluzione a mano di AGENTS.md vale ancora dopo che la passata vi aggiunge il blocco."""
    m = _modulo()
    risolto = b"# Istruzioni del progetto\n\nRiga decisa a mano.\n"
    m.RISOLTI.clear()
    m.RISOLTI["AGENTS.md"] = {"testa": "abc", "locale_sha256_lf": m.firma_risoluzione(risolto)}
    con_blocco = risolto.rstrip(b"\n") + b"\n\n" + m.AG_INIZIO.encode() + b"\n\nistruzioni\n\n" + m.AG_FINE.encode() + b"\n"
    assert m.risoluzione_valida("AGENTS.md", "abc", risolto)
    assert m.risoluzione_valida("AGENTS.md", "abc", con_blocco)
    assert not m.risoluzione_valida("AGENTS.md", "abc", con_blocco.replace(b"Riga decisa", b"Riga cambiata"))


def test_agents_risolto_con_il_blocco_resta_risolto_quando_il_blocco_cambia():
    m = _modulo()

    def blocco(v):
        return m.AG_INIZIO.encode() + b"\n\n" + v + b"\n\n" + m.AG_FINE.encode() + b"\n"

    adottato = b"# Progetto\n\nRiga decisa a mano.\n\n" + blocco(b"istruzioni v1")
    m.RISOLTI.clear()
    m.RISOLTI["AGENTS.md"] = {"testa": "abc", "locale_sha256_lf": m.firma_risoluzione(adottato),
                              "senza_blocco_sha256": m.firma_senza_blocco(adottato)}
    assert m.risoluzione_valida("AGENTS.md", "abc", adottato.replace(b"istruzioni v1", b"istruzioni v2"))


def test_file_tolto_dalla_cartella_generata_resta_della_passata(tmp_path):
    m = _modulo()
    v = _verifica()
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    skill = tmp_path / ".agents" / "skills" / "x" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_bytes(b"generata\n")
    m.segna_consegna(tmp_path, [{"esito": "NUOVO", "file": "a.md", "template": "a.md"},
                                {"esito": "NUOVO", "file": ".agents/skills/x/SKILL.md", "template": None}], False, "x")
    skill.unlink()
    (tmp_path / ".agents" / "skills" / "y.md").write_bytes(b"altra\n")
    # la passata la toglie e codex-parita lo dice con un RIMOSSO
    m.segna_consegna(tmp_path, [{"esito": "NUOVO", "file": "b.md", "template": "b.md"},
                                {"esito": "RIMOSSO", "file": ".agents/skills/x/SKILL.md", "template": None}], True, "x")
    dati = json.loads((tmp_path / ".git" / "allineamento-in-sospeso.json").read_text(encoding="utf-8"))
    assert dati["impronte"][".agents/skills/x/SKILL.md"] == "<assente>"
    attivi, _ = v.consegna_in_sospeso(tmp_path, [".agents/skills/x/SKILL.md"])
    assert attivi == [".agents/skills/x/SKILL.md"]


def test_avviso_di_apertura_non_attribuisce_alla_passata_il_lavoro_del_progetto(tmp_path):
    """/code-review del 2026-12-23: verifica-ripresa contava ogni file sporco dell'elenco, e diceva
    del template un file che il progetto aveva cambiato dopo la passata."""
    m = _modulo()
    spec = importlib.util.spec_from_file_location("verifica_ripresa", STRUMENTO.with_name("verifica-ripresa.py"))
    vr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vr)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    for nome in ("a.md", "b.md"):
        (tmp_path / nome).write_bytes(b"consegnato\n")
    m.segna_consegna(tmp_path, [{"esito": "NUOVO", "file": n, "template": n} for n in ("a.md", "b.md")], False, "x")
    assert vr.consegna_in_sospeso(str(tmp_path)) == 2
    (tmp_path / "a.md").write_bytes(b"ritoccato dal progetto\n")
    assert vr.consegna_in_sospeso(str(tmp_path)) == 1


def test_file_aggiunto_dal_progetto_nella_cartella_generata_resta_suo(tmp_path):
    """/code-review del 2026-12-23: la cartella si rimisurava per intero a ogni corsa e un file
    aggiunto dal progetto riceveva l'impronta della passata."""
    m = _modulo()
    v = _verifica()
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    skill = tmp_path / ".agents" / "skills" / "x" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_bytes(b"generata\n")
    m.segna_consegna(tmp_path, [{"esito": "NUOVO", "file": "a.md", "template": "a.md"},
                                {"esito": "NUOVO", "file": ".agents/skills/x/SKILL.md", "template": None}], False, "x")
    propria = tmp_path / ".agents" / "skills" / "y" / "SKILL.md"
    propria.parent.mkdir(parents=True)
    propria.write_bytes(b"del progetto\n")
    m.segna_consegna(tmp_path, [{"esito": "NUOVO", "file": "b.md", "template": "b.md"}], False, "x")
    dati = json.loads((tmp_path / ".git" / "allineamento-in-sospeso.json").read_text(encoding="utf-8"))
    assert ".agents/skills/y/SKILL.md" not in dati["impronte"]
    attivi, _ = v.consegna_in_sospeso(tmp_path, [".agents/skills/y/SKILL.md", ".agents/skills/x/SKILL.md"])
    assert attivi == [".agents/skills/x/SKILL.md"]


def test_file_tolto_dal_progetto_nella_cartella_generata_resta_suo(tmp_path):
    """/code-review del 2026-12-23: un file mancante senza esito RIMOSSO l'ha tolto il progetto."""
    m = _modulo()
    v = _verifica()
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    skill = tmp_path / ".agents" / "skills" / "x" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_bytes(b"generata\n")
    m.segna_consegna(tmp_path, [{"esito": "NUOVO", "file": "a.md", "template": "a.md"},
                                {"esito": "NUOVO", "file": ".agents/skills/x/SKILL.md", "template": None}], False, "x")
    skill.unlink()
    m.segna_consegna(tmp_path, [{"esito": "NUOVO", "file": "b.md", "template": "b.md"}], False, "x")
    dati = json.loads((tmp_path / ".git" / "allineamento-in-sospeso.json").read_text(encoding="utf-8"))
    assert dati["impronte"][".agents/skills/x/SKILL.md"] == hashlib.sha256(b"generata\n").hexdigest()
    attivi, _ = v.consegna_in_sospeso(tmp_path, [".agents/skills/x/SKILL.md", "b.md"])
    assert ".agents/skills/x/SKILL.md" not in attivi


def test_prima_consegna_non_misura_le_modifiche_del_progetto_nella_cartella(tmp_path):
    """/code-review del 2026-12-23: senza impronte precedenti la cartella si misurava per intero e una
    modifica del progetto in .agents/skills/ prendeva l'impronta della passata."""
    m = _modulo()
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    propria = tmp_path / ".agents" / "skills" / "y" / "SKILL.md"
    propria.parent.mkdir(parents=True)
    propria.write_bytes(b"modificata dal progetto\n")
    m.segna_consegna(tmp_path, [{"esito": "NUOVO", "file": "a.md", "template": "a.md"}], False, "x")
    dati = json.loads((tmp_path / ".git" / "allineamento-in-sospeso.json").read_text(encoding="utf-8"))
    assert ".agents/skills/y/SKILL.md" not in dati["impronte"]
