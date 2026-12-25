"""Che cosa conta come manutenzione del template, in un posto solo.

M6e dell'audit del 2026-12-22: tre strumenti decidevano ciascuno da se' se un commit fosse lavoro da
registrare nel work-log o manutenzione del sistema di progetto, e davano verdetti diversi sullo stesso
commit. In un progetto istanziato i due commit di allineamento del 2026-12-22 erano difetti per lint-memoria e
manutenzione per memoria-sessione. Ora la definizione sta qui e gli strumenti la importano.
"""

import re

# L'oggetto dei commit di sola manutenzione: allineamenti dal template, propagazioni, merge.
MANUTENZIONE = re.compile(r"(?i)^(allineament|allineato al template|strumenti di progetto aggiornati|"
                          r"passata (di allineamento|allinea)|merge (branch|pull request)|propagazione|"
                          r"aggiornato \.claude e tools|ancore delle schede|ripristinat\w* .*sanatura)")

# I percorsi del sistema di progetto: un commit che tocca solo questi non chiede una voce.
SISTEMA = (".claude/templates/", ".claude/rules/", ".claude/skills/", ".claude/norme/", ".claude/agents/",
           ".claude/commands/", ".claude/hooks/", ".claude/PROJECT-SYSTEM.md", ".claude/settings.json",
           ".claude/ultimo-allineamento.md", ".claude/fonti-a-monte.json", ".claude/memory/lezioni-template.md",
           ".agents/", ".codex/", "AGENTS.md", ".githooks/")


def e_manutenzione(oggetto: str) -> bool:
    return bool(MANUTENZIONE.search(oggetto or ""))


def di_sistema(percorso: str) -> bool:
    p = (percorso or "").replace("\\", "/")
    # Una voce che finisce con la barra e' una cartella e vale come prefisso; le altre sono file e
    # valgono solo per intero: «AGENTS.md.conflitto» e' una proposta da decidere, non sistema.
    return any(p.startswith(s) if s.endswith("/") else p == s for s in SISTEMA)
