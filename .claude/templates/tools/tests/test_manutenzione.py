"""La definizione condivisa di manutenzione del template (M6e dell'audit del 2026-12-22).

lint-memoria, memoria-sessione e verifica-ripresa la importano: un cambio qui cambia il verdetto
di tutti e tre, quindi i casi di confine si fissano in una prova invece di restare nel commento.
"""

import importlib.util
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("manutenzione", TOOLS / "manutenzione.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_oggetti_di_manutenzione():
    for oggetto in ("Strumenti di progetto aggiornati", "Allineamento al template del 22/12",
                    "Merge pull request #12 from x/y", "Propagazione delle regole", "allineato al template"):
        assert m.e_manutenzione(oggetto), oggetto


def test_oggetti_di_lavoro():
    for oggetto in ("Prove sintetiche del conguaglio", "Nuova regola revisione del codice",
                    "Aggiornati gli strumenti di build", "", None):
        assert not m.e_manutenzione(oggetto), oggetto


def test_percorsi_di_sistema_e_di_progetto():
    for p in (".claude/templates/tools/x.py", ".claude/rules/a.md", "AGENTS.md", ".agents/skills/s/SKILL.md",
              ".githooks/pre-commit", ".claude\\skills\\riprendi\\SKILL.md", ".claude/settings.json"):
        assert m.di_sistema(p), p
    # La memoria e le schede sono del progetto: un commit che le tocca chiede una voce.
    for p in (".claude/memory/progress.md", ".claude/context/STACK.md", "src/app.py", "tools/build.py",
              "AGENTS.md.conflitto", ".claude/settings.local.json", "", None):
        assert not m.di_sistema(p), p
