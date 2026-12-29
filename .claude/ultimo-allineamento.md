# Ultimo allineamento dal template

<!-- generato da allinea-dal-template.py -->

Commit a monte: `67de5f7c099f786933126f2f381e14911a654f38`. File interessati dalla passata: 56. Commit e push del progetto restano manuali.

| Esito | File |
|---|---|
| VECCHIO | `.claude/PROJECT-SYSTEM.md` |
| VECCHIO | `.claude/rules/browser-senza-finestra.md` |
| VECCHIO | `.claude/rules/security-permissions.md` |
| MERGE | `.claude/skills/craft-apps/SKILL.md` |
| VECCHIO | `.claude/skills/prove-che-misurano/FONTI-E-ARTEFATTI.md` |
| VECCHIO | `.claude/skills/prove-che-misurano/RIFERIMENTO.md` |
| VECCHIO | `.claude/skills/prove-che-misurano/tools/verifica-ambiente-test.py` |
| VECCHIO | `.claude/templates/PACKAGES.md` |
| VECCHIO | `.claude/templates/agenti-terminale/tools/Avvia-Codex.ps1` |
| VECCHIO | `.claude/templates/agenti-terminale/tools/Installa-Codex.ps1` |
| VECCHIO | `.claude/templates/analisi-codice/assets/documento.css` |
| VECCHIO | `.claude/templates/analisi-codice/tools/documento-genera.py` |
| VECCHIO | `.claude/templates/anonymization/tools/Test-Anonymization.py` |
| VECCHIO | `.claude/templates/craft-apps/README.md` |
| VECCHIO | `.claude/templates/craft-apps/stili/design-system-lavoro.esempio.json` |
| VECCHIO | `.claude/templates/craft-apps/tools/craft_apps_comune.py` |
| VECCHIO | `.claude/templates/craft-apps/tools/test-craft-apps.py` |
| VECCHIO | `.claude/templates/documento-stampa/README.md` |
| VECCHIO | `.claude/templates/documento-stampa/tools/documento-stampa.py` |
| MERGE | `.claude/templates/gancio-globale/README.md` |
| VECCHIO | `.claude/templates/gancio-globale/hooks/pre-commit` |
| VECCHIO | `.claude/templates/lezioni-recepite.json` |
| VECCHIO | `.claude/templates/llm-local/tools/rileva-endpoint.py` |
| VECCHIO | `.claude/templates/memoria-di-progetto/tools/lint-memoria.py` |
| VECCHIO | `.claude/templates/operations-log/README.md` |
| VECCHIO | `.claude/templates/parita-client.json` |
| VECCHIO | `.claude/templates/readme-sync/githooks/pre-commit.d/segreti` |
| VECCHIO | `.claude/templates/settings.json` |
| VECCHIO | `.claude/templates/tools/README.md` |
| VECCHIO | `.claude/templates/tools/allinea-dal-template.py` |
| VECCHIO | `.claude/templates/tools/chiudi-allineamento.ps1` |
| VECCHIO | `.claude/templates/tools/chiudi-sessione.ps1` |
| VECCHIO | `.claude/templates/tools/chiudi-sessione.sh` |
| VECCHIO | `.claude/templates/tools/codex-parita.py` |
| VECCHIO | `.claude/templates/tools/lezioni-template.py` |
| VECCHIO | `.claude/templates/tools/presidio-segreti.py` |
| VECCHIO | `.claude/templates/tools/render-diagrams.mjs` |
| VECCHIO | `.claude/templates/tools/test-identita-personali.py` |
| VECCHIO | `.claude/templates/tools/test-parita.py` |
| NUOVO | `.claude/templates/tools/tests/conftest.py` |
| NUOVO | `.claude/templates/tools/tests/gitconfig` |
| VECCHIO | `.claude/templates/tools/tests/test_agents_blocco.py` |
| NUOVO | `.claude/templates/tools/tests/test_anonimizzazione_perimetro.py` |
| VECCHIO | `.claude/templates/tools/tests/test_chiudi_linux.py` |
| VECCHIO | `.claude/templates/tools/tests/test_chiudi_ps_unico.py` |
| VECCHIO | `.claude/templates/tools/tests/test_milestone_scope.py` |
| VECCHIO | `.claude/templates/tools/tests/test_prova_chiusura.py` |
| NUOVO | `.claude/templates/tools/tests/test_risoluzione_pendente.py` |
| NUOVO | `.claude/templates/tools/tests/test_segreti_nei_progetti.py` |
| NUOVO | `.claude/templates/tools/tests/test_valori_privati.py` |
| VECCHIO | `.claude/templates/tools/tests/test_wipe_per_sessione_linux.py` |
| VECCHIO | `.claude/templates/tools/verifica-milestone.py` |
| VECCHIO | `tools/chiudi-sessione.ps1` |
| VECCHIO | `tools/chiudi-sessione.sh` |
| VECCHIO | `tools/verifica-milestone.py` |
| VECCHIO | `.githooks/pre-commit.d/segreti` |

Conflitti ancora da risolvere: 2.

- `tools/presidio-segreti.py`
- `tools/Test-Anonymization.py`

## Gate dei pacchetti

Gate in pari: nessuna voce nuova e nessuna voce dei settori pertinenti senza decisione (109 voci soggette al gate). 58 voci su 109 restano mai decise, tutte fuori dai settori pertinenti.

La riga si ricalcola in ogni momento con `python .claude/templates/tools/verifica-pacchetti.py --gate`. Una tornata dovuta si dice al proprietario nella prima risposta della sessione, perché l'agente non può lanciare `/gate-pacchetti` da sé.
