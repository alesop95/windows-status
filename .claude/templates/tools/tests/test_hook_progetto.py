"""Gli hook di sessione dichiarati in hook-progetto.json si fondono nel settings.json (passo 8d).

Dal 2026-12-22 la cassetta delle sessioni e il controllo Craft sono del progetto: si scrivono solo
se lo strumento che chiamano esiste nel progetto, sostituiscono un gruppo che chiama gia' lo stesso
strumento con lo stesso verbo, lasciano gli altri hook del progetto e sono idempotenti.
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


def comandi(dati, evento):
    return [h["command"] for g in dati.get("hooks", {}).get(evento, []) for h in g["hooks"]]


def test_hook_di_sessione_fusi_solo_se_lo_strumento_c_e(tmp_path):
    (tmp_path / ".claude").mkdir()
    proprio = {"type": "command", "command": "bash tools/mio.sh"}
    vecchio = {"type": "command", "command": "python x/posta-hook.py apertura"}
    (tmp_path / ".claude/settings.json").write_text(json.dumps(
        {"hooks": {"SessionStart": [{"hooks": [proprio]}, {"hooks": [vecchio]}]}}), encoding="utf-8")
    posta = tmp_path / ".claude/templates/agenti-terminale/tools/posta-hook.py"
    posta.parent.mkdir(parents=True)
    posta.write_text("# prova\n", encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-qm", "base")
    comando = [sys.executable, str(STRUMENTO), "--template", str(TEMPLATE), "--progetto", str(tmp_path), "--applica"]
    subprocess.run(comando, capture_output=True)
    dati = json.loads((tmp_path / ".claude/settings.json").read_text(encoding="utf-8"))
    avvio = comandi(dati, "SessionStart")
    assert "bash tools/mio.sh" in avvio
    assert sum("posta-hook.py" in c and "apertura" in c for c in avvio) == 1
    assert "python x/posta-hook.py apertura" not in avvio
    assert any("posta-hook.py" in c and "chiusura" in c for c in comandi(dati, "SessionEnd"))
    assert any("memoria-sessione" in c for c in avvio)
    if not (tmp_path / ".claude/templates/craft-apps/tools/craft-apps.py").is_file():
        assert not any("craft-apps.py" in c for c in avvio)
    prima = (tmp_path / ".claude/settings.json").read_text(encoding="utf-8")
    subprocess.run(comando, capture_output=True)
    assert (tmp_path / ".claude/settings.json").read_text(encoding="utf-8") == prima
