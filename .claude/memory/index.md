# Snapshot di sincronizzazione

> Da leggere per primo. Fotografa lo stato attuale e basta: la cronaca datata sta in `progress.md`, le decisioni in `decisions.md`, la fotografia precedente in `archivio-index-2026-12.md`.

## Stato

Branch attivo: `fix/valori-macchina-destinazione`. Commit di riferimento: 2f987c1, pubblicato sul ramo. Data: 2026-12-29. Albero unico: la copia sul disco esterno, che si legge come E:; quella in `C:/sviluppo` è stata eliminata.

Il progetto prepara e controlla una postazione qualunque, non una macchina precisa: utente, disco e cartelle si ricavano dalla destinazione. Portatile in allestimento: debloat e snellimento applicati e verificati dopo il riavvio; sei account installati senza login; design system privato installato. Allineato al template 11ebe94 del 2026-12-23. Le prove del progetto girano a ogni `chiudi`.

## Punto di ripresa

Gancio globale attivo. Percorso per una macchina nuova rivisto e corretto il 27/12. Corretto anche il rientro in `sync-dev`, da committare là e da portare per primo sul PC di partenza. Una sessione nel template ha attuato le lezioni da L-018 a L-036: cinque commit pubblicati, fino a 6918c66; L-037, L-038 e L-039 sono nuove. Un'altra sessione toglie dal template i valori che non vanno pubblicati; quando il suo commit è pubblicato si allinea questo progetto, con due conflitti da risolvere a mano. Caratteri, design predefinito e 18 applicazioni Craft installati su questo PC con la voce nuova `Kd` e provati con un documento; ciò che manca ancora, con priorità, sta nella voce del 29/12 di `progress.md`. Il proprietario lancia il passo CONTROLLO e fa i login dei sei account. Lo stato della postazione si legge con la voce `Kv`. Dopo: allineamento degli altri progetti, che è ciò che porta anche a loro il controllo di password e chiavi.

## Stato di verifica delle schede

<!-- verifica-schede:tabella:inizio -->
Generata da `verifica-schede.py --tabella` dai frontmatter; lo stato rispetto a HEAD lo dà `verifica-schede.py`.

| Scheda | last-verified-commit | covers-paths |
|---|---|---|
| STACK.md | 82a036e | 1 |
| current-work.md | 82a036e | 1 |
| deployment.md | 82a036e | 2 |
| design-and-security.md | 82a036e | 2 |
| dev-testing.md | 82a036e | 2 |
| roadmap.md | 82a036e | 2 |
<!-- verifica-schede:tabella:fine -->

## Capacità dello strumento (sintesi)

Snapshot (`scripts/Snapshot-Stato.ps1`): identità+hardware, account, config+licenza+readiness, software riproducibile+driver di terze parti, servizi, avvio, rete, sicurezza+postura+catena di fiducia, Veeam, superficie d'attacco/persistenza+audit ACL, export ripristinabili, per-account (Claude multi-profilo/git/SSH), ambiente dev. Compare con ~16 categorie di alert. Allinea- BestPractice (baseline + restore point automatico + eccezioni risk-accepted). Avvia.ps1 (menu).

## Interventi sul sistema già applicati (changelog completo nella mappa compilata)

ScriptBlock logging ON; cache bitmap RDP disattivata; task one-shot rimossa; debloating Gruppo A (Xbox+DevHome), B (Spotify), AI (Copilot) per utente e a livello macchina (residuo solo nel profilo Administrator); SMB in ingresso ristretto al solo client di sviluppo via firewall; baseline applicato il 2026-06-15 (PS Module logging ON, LLMNR off, blocco macro Office da Internet - punteggio Allinea 100% sui controlli auto-valutabili). Rischi accettati (NON modificare): Administrator e secondo account locale tenuti abilitati.
