"""Un'origine fuori dal pacchetto nel registro di un progetto non ferma l'intera passata (2026-12-22).

Un progetto elencava fra i file di anonymization lo strumento condiviso check-visibilita.py, e
piano() alzava un'eccezione che fermava tutta la passata: niente memoria di sessione, niente plugin.
"""

import importlib.util
import json
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("verifica_pacchetti", TOOLS / "verifica-pacchetti.py")
vp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vp)

DISP = {".claude/templates/anonymization/tools/Test-Anonymization.py", ".claude/templates/tools/check-visibilita.py",
        ".claude/templates/altro/x.py"}


def registro(tmp_path, file):
    (tmp_path / ".claude").mkdir()
    (tmp_path / vp.REGISTRO).write_text(json.dumps({"versione": 1, "pacchetti": {
        "anonymization": {"stato": "adottato", "data": "2026-12-21", "motivo": "prova", "file": file}}}),
        encoding="utf-8")


def test_strumento_condiviso_si_istanzia(tmp_path):
    registro(tmp_path, [{"origine": ".claude/templates/anonymization/tools/Test-Anonymization.py",
                         "destinazione": "tools/Test-Anonymization.py"},
                        {"origine": ".claude/templates/tools/check-visibilita.py",
                         "destinazione": "tools/check-visibilita.py"}])
    estranei = []
    voci = vp.piano(tmp_path, {}, DISP, [], estranei)
    # Lo strumento condiviso resta nel piano: se il progetto non l'ha, la passata lo crea.
    assert [v[2] for v in voci] == ["tools/Test-Anonymization.py", "tools/check-visibilita.py"] and estranei == []


def test_origine_estranea_ferma_solo_la_voce(tmp_path):
    registro(tmp_path, [{"origine": ".claude/templates/altro/x.py", "destinazione": "tools/x.py"}])
    estranei = []
    assert vp.piano(tmp_path, {}, DISP, [], estranei) == []
    assert estranei == [("anonymization", ".claude/templates/altro/x.py", "tools/x.py")]
    with pytest.raises(ValueError):
        vp.piano(tmp_path, {}, DISP)
