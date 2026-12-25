---
generated-from-commit: 7db4de7
generated-from-branch: main
generated-date: 2026-06-10
covers-paths:
  - scripts/*.ps1
  - tests/
last-verified-commit: 82a036e
---

# Test di sviluppo

Per la maggior parte degli script PowerShell la verifica è manuale e segue il loro carattere di sola lettura. Le prove automatiche sono quattro file unittest sotto `tests/`: agenti e account, catena di prima installazione, perimetro dell'anonimizzazione, postazione. Dal 2026-12-25 `chiudi` le esegue a ogni commit, perché sono elencate in `tools/controlli-progetto.txt`: ognuna riproduce errori già commessi, e una prova nuova si aggiunge a quell'elenco. La verifica di chiusura `tools/chiudi-sessione.ps1 -SoloControlli` esegue i controlli di progetto (anonimizzazione, Markdown, tipografia, schede). Il ciclo minimo dopo ogni modifica a uno script è eseguirlo con i tre valori di `-Scope`, controllare che `SUMMARY.txt` e i file attesi vengano prodotti senza errori nelle sezioni, e soprattutto verificare la redazione: nessun output sotto `snapshots/` deve contenere token, password o chiavi in chiaro. Prima di ogni push, essendo il repository pubblico, si ricontrolla che i file tracciati non contengano identificativi reali (la checklist operativa locale vive in `_notes/TEST-CHECKLIST.md`, ignorata).

Una suite Pester per `Protect-Secrets` e per la struttura dell'output è un'estensione possibile ma non ancora decisa; se adottata andrà registrata come ADR e questa scheda aggiornata.
