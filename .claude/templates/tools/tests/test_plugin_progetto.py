"""I plugin del filone qualita' del codice si fondono nel settings.json del progetto (passo 8c).

Decisione del proprietario del 2026-12-22: dichiarati nel progetto, non nell'account, cosi' arrivano
su ogni macchina e account. La fusione aggiunge i plugin mancanti e riaccende quelli che il progetto
aveva spento, perche' la decisione prevale sulle scelte precedenti; resta spento solo un plugin
rifiutato al gate dopo il 2026-12-22. Convive con l'aggancio della memoria di sessione (passo 8b)
ed e' idempotente.
"""

import json
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
TEMPLATE = TOOLS.parents[2]
STRUMENTO = TOOLS / "allinea-dal-template.py"


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def test_plugin_fusi_riaccesi_e_idempotenti(tmp_path):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude/settings.json").write_text('{"enabledPlugins": {"ponytail@ponytail": false}}\n', encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-qm", "base")
    subprocess.run([sys.executable, str(STRUMENTO), "--template", str(TEMPLATE), "--progetto", str(tmp_path), "--applica"],
                   capture_output=True)
    dati = json.loads((tmp_path / ".claude/settings.json").read_text(encoding="utf-8"))
    voluti = json.loads((TEMPLATE / ".claude/templates/plugin-progetto.json").read_text(encoding="utf-8"))
    for plugin in voluti["enabledPlugins"]:
        assert plugin in dati["enabledPlugins"]
    assert dati["enabledPlugins"]["ponytail@ponytail"] is True
    assert set(voluti["extraKnownMarketplaces"]) <= set(dati["extraKnownMarketplaces"])
    assert any("memoria-sessione" in json.dumps(g) for gruppi in dati["hooks"].values() for g in gruppi)
    rapporto = tmp_path / "seconda.json"
    subprocess.run([sys.executable, str(STRUMENTO), "--template", str(TEMPLATE), "--progetto", str(tmp_path),
                    "--json", str(rapporto)], capture_output=True)
    voci = json.loads(rapporto.read_text(encoding="utf-8"))
    voci = voci if isinstance(voci, list) else next(v for v in voci.values() if isinstance(v, list))
    assert not [v for v in voci if v["file"] == ".claude/settings.json"]


def test_blocco_codex_conserva_il_progetto_e_non_duplica_tabelle(tmp_path):
    (tmp_path / ".codex").mkdir()
    (tmp_path / ".codex/config.toml").write_text(
        '[mcp_servers.prova]\ncommand = "x"\n\n[plugins."ponytail@ponytail"]\nenabled = false\n', encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-qm", "base")
    comando = [sys.executable, str(STRUMENTO), "--template", str(TEMPLATE), "--progetto", str(tmp_path), "--applica"]
    subprocess.run(comando, capture_output=True)
    prima = (tmp_path / ".codex/config.toml").read_text(encoding="utf-8")
    assert "[mcp_servers.prova]" in prima
    assert prima.count('[plugins."ponytail@ponytail"]') == 1
    assert "enabled = false" not in prima
    assert '[plugins."code-simplifier@claude-plugins-official"]' in prima
    assert "[marketplaces.ponytail]" in prima
    import tomllib
    tomllib.loads(prima)
    subprocess.run(comando, capture_output=True)
    assert (tmp_path / ".codex/config.toml").read_text(encoding="utf-8") == prima


def test_rifiuto_del_gate_superato_con_traccia(tmp_path):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude/pacchetti.json").write_text(json.dumps({"versione": 1, "pacchetti": {
        "ponytail": {"stato": "rifiutato", "data": "2026-11-23", "motivo": "prova"},
        "altro": {"stato": "rifiutato", "data": "2026-11-23", "motivo": "resta"}}}), encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-qm", "base")
    comando = [sys.executable, str(STRUMENTO), "--template", str(TEMPLATE), "--progetto", str(tmp_path), "--applica"]
    subprocess.run(comando, capture_output=True)
    reg = json.loads((tmp_path / ".claude/pacchetti.json").read_text(encoding="utf-8"))
    assert reg["pacchetti"]["ponytail"]["stato"] == "adottato"
    assert reg["pacchetti"]["ponytail"]["superato"] == {"stato": "rifiutato", "data": "2026-11-23", "motivo": "prova"}
    assert reg["pacchetti"]["altro"]["stato"] == "rifiutato"
    prima = (tmp_path / ".claude/pacchetti.json").read_text(encoding="utf-8")
    subprocess.run(comando, capture_output=True)
    assert (tmp_path / ".claude/pacchetti.json").read_text(encoding="utf-8") == prima


def test_rifiuto_successivo_alla_decisione_resta(tmp_path):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude/pacchetti.json").write_text(json.dumps({"versione": 1, "pacchetti": {
        "ponytail": {"stato": "rifiutato", "data": "2027-01-10", "motivo": "nuova decisione", "extra": 1}}}), encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-qm", "base")
    subprocess.run([sys.executable, str(STRUMENTO), "--template", str(TEMPLATE), "--progetto", str(tmp_path), "--applica"],
                   capture_output=True)
    reg = json.loads((tmp_path / ".claude/pacchetti.json").read_text(encoding="utf-8"))
    assert reg["pacchetti"]["ponytail"]["stato"] == "rifiutato"
    dati = json.loads((tmp_path / ".claude/settings.json").read_text(encoding="utf-8"))
    assert dati["enabledPlugins"]["ponytail@ponytail"] is False
    assert dati["enabledPlugins"]["code-simplifier@claude-plugins-official"] is True
    assert '[plugins."ponytail@ponytail"]\nenabled = false' in (tmp_path / ".codex/config.toml").read_text(encoding="utf-8")


def _progetto(tmp_path, file):
    for nome, testo in file.items():
        (tmp_path / nome).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / nome).write_text(testo, encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-qm", "base")
    return subprocess.run([sys.executable, str(STRUMENTO), "--template", str(TEMPLATE), "--progetto", str(tmp_path),
                           "--applica"], capture_output=True, text=True, encoding="utf-8", errors="replace")


def test_rifiuto_recente_spegne_un_plugin_gia_acceso(tmp_path):
    """Un rifiuto successivo a una passata che aveva acceso il plugin lo spegne in entrambi i client."""
    _progetto(tmp_path, {
        ".claude/settings.json": '{"enabledPlugins": {"ponytail@ponytail": true}}\n',
        ".claude/pacchetti.json": json.dumps({"versione": 1, "pacchetti": {
            "ponytail": {"stato": "rifiutato", "data": "2026-12-23", "motivo": "prova"}}})})
    dati = json.loads((tmp_path / ".claude/settings.json").read_text(encoding="utf-8"))
    assert dati["enabledPlugins"]["ponytail@ponytail"] is False


def test_rifiuto_senza_data_resta(tmp_path):
    """Un rifiuto di cui non si sa la data non si supera: potrebbe essere recente."""
    _progetto(tmp_path, {".claude/pacchetti.json": json.dumps({"versione": 1, "pacchetti": {
        "ponytail": {"stato": "rifiutato", "motivo": "senza data"},
        "superpowers": {"stato": "rifiutato", "data": "10/11/2026", "motivo": "data in altra forma"}}})})
    reg = json.loads((tmp_path / ".claude/pacchetti.json").read_text(encoding="utf-8"))
    assert reg["pacchetti"]["ponytail"]["stato"] == "rifiutato"
    assert reg["pacchetti"]["superpowers"]["stato"] == "rifiutato"
    dati = json.loads((tmp_path / ".claude/settings.json").read_text(encoding="utf-8"))
    assert dati["enabledPlugins"]["ponytail@ponytail"] is False


def test_registro_invariato_se_settings_illeggibile(tmp_path):
    """Senza fusione nel settings.json il registro non deve dire adottato."""
    _progetto(tmp_path, {
        ".claude/settings.json": '{"enabledPlugins": {non e json\n',
        ".claude/pacchetti.json": json.dumps({"versione": 1, "pacchetti": {
            "ponytail": {"stato": "rifiutato", "data": "2026-11-23", "motivo": "prova"}}})})
    reg = json.loads((tmp_path / ".claude/pacchetti.json").read_text(encoding="utf-8"))
    assert reg["pacchetti"]["ponytail"]["stato"] == "rifiutato"
    # e nemmeno Codex accende il plugin che il registro dice rifiutato (/code-review del 2026-12-23)
    cx = tmp_path / ".codex/config.toml"
    assert not cx.exists() or "enabled = true" not in cx.read_text(encoding="utf-8")


def test_registro_illeggibile_non_forza_i_plugin(tmp_path):
    """Un pacchetti.json illeggibile non vuol dire nessun rifiuto: i plugin restano come sono e la passata
    non cade con un traceback."""
    r = _progetto(tmp_path, {
        ".claude/settings.json": '{"enabledPlugins": {"ponytail@ponytail": false}}\n',
        ".claude/pacchetti.json": '{"versione": 1, "pacchetti": {"ponytail": {"stato": "rifiutato"},}}'})
    dati = json.loads((tmp_path / ".claude/settings.json").read_text(encoding="utf-8"))
    assert dati["enabledPlugins"]["ponytail@ponytail"] is False
    uscita = r.stdout + r.stderr
    # Oggi la passata si ferma prima, alla lettura del registro per il gate, con un errore pulito:
    # la guardia del passo 8c resta per un registro che si legge li' e non qui.
    assert "Traceback" not in uscita, uscita[-800:]


def test_rifiuto_recente_spegne_la_tabella_codex_del_progetto(tmp_path):
    _progetto(tmp_path, {
        ".codex/config.toml": '[plugins."ponytail@ponytail"]\nenabled = true\n',
        ".claude/pacchetti.json": json.dumps({"versione": 1, "pacchetti": {
            "ponytail": {"stato": "rifiutato", "data": "2026-12-23", "motivo": "prova"}}})})
    testo = (tmp_path / ".codex/config.toml").read_text(encoding="utf-8")
    assert '[plugins."ponytail@ponytail"]\nenabled = false' in testo and testo.count('[plugins."ponytail@ponytail"]') == 1


def test_testata_codex_nel_commento_non_conta(tmp_path):
    """/code-review del 2026-12-23: un commento che nomina la testata veniva preso per la tabella."""
    _progetto(tmp_path, {".codex/config.toml": '[altro]\nx = 1\n# [plugins."ponytail@ponytail"] spento per prova\n'})
    testo = (tmp_path / ".codex/config.toml").read_text(encoding="utf-8")
    import re
    assert re.search(r'(?m)^\[plugins\."ponytail@ponytail"\]\nenabled = true', testo), testo
    assert "[altro]\nx = 1\n# [plugins" in testo
