# Indice delle capacità
<!-- generato da capacita-progetto.py: non modificare, si rigenera con --scrivi -->

Prima di costruire a mano si pesca qui; ciò che manca si cerca con `python .claude/templates/tools/cerca-pacchetto.py --progetto . <parole>`.

## Diagrammi, grafi e memoria

| Bisogno | Pacchetto | Comando | Stato |
|---|---|---|---|
| diagramma versionato (.mmd) | `diagrams` | `node .claude/templates/tools/render-diagrams.mjs` | rifiutato |
| diagramma modificabile o di rete (.drawio) | `drawio-skill` | skill | da decidere |
| diagramma per una pagina (HTML, SVG) | `diagram-design` | skill | da decidere |
| grafo del codice o dei documenti | `graphify` | `graphify . (CLI)` | da decidere |
| impatto di un oggetto nel codice | `analisi-codice` | skill | presente |
| cercare nella memoria | `vault-di-progetto` | `python .claude/templates/vault-di-progetto/tools/vault-progetto.py trova <parole>` | rimandato |

## Pacchetti adottati

- skill con quattro principi comportamentali…: `andrej-karpathy-skills` → `/plugin marketplace add multica-ai/andrej-karpathy-skills`
- guard-rail che cerca nei file del repository i…: `anonymization` → `python tools/Test-Anonymization.py`
- guida ai quattordici segni ricorrenti dei…: `anti-slop` → `python tools/lint-prosa.py`
- passa il codice già scritto attraverso un…: `code-simplifier` → `/plugin marketplace add anthropics/claude-plugins-official`
- tre strumenti che attuano le convenzioni…: `fix-typography` → `python tools/fix-accents.py`
- skill di conformità della raccolta…: `grc-skills` → skill `cis-controls`, `iso27001`
- verifica prima del commit che cartelle private…: `guardia-pubblicazione` → `python tools/guardia-pubblicazione.py`
- formatter Markdown a diff minimo che srotola i…: `md-unwrap` → `python tools/md-unwrap.py`
- impone la disciplina "senior developer pigro"…: `ponytail` → voce in PACKAGES.md
- quattro agenti di esempio pronti all'uso: `subagent-template` → voce in PACKAGES.md
- metodo di sviluppo in quindici skill che…: `superpowers` → `/plugin install superpowers@claude-plugins-official`

## Strumenti in tools/ non nominati in CLAUDE.md

`check-visibilita`, `chiudi-sessione`, `fix-accents`, `fix-dashes`, `fix-missing-accents`, `guardia-pubblicazione`, `latest-screenshot`, `lint-md-commands`, `lint-md-tables`, `lint-prosa`, `md-unwrap`, `misura-istruzioni`, `presidio-segreti`, `sync-codex-skills`, `verifica-milestone`, `verifica-ripresa`, `verifica-schede`
