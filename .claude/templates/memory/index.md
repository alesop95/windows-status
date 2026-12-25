# Snapshot di sincronizzazione

> Da leggere per primo a inizio sessione. Fotografa lo stato del progetto al commit di riferimento e mappa ogni scheda al suo stato di verifica. È la fonte di verità su cosa è fatto, non le spunte del diario. Vale per la branch dichiarata qui sotto e non per il progetto: se il progetto usa più alberi di lavoro e questa non è la branch più avanti, la memoria valida è quella dell'albero autorevole indicato (norma `.claude/skills/alberi-di-lavoro/RIFERIMENTO.md`).

## Stato

```
Branch attivo:        <branch>
Commit di riferimento: <hash del commit corrente>
Data snapshot:        <YYYY-MM-DD>
Albero autorevole:    <percorso assoluto, o "unico" se il progetto ha un solo albero>
Ambienti:             <solo con una branch per ambiente: commit di produzione e di staging sul remoto, e divergenza del ramo corrente, dopo un fetch>
```

## Stato di verifica delle schede

<!-- verifica-schede:tabella:inizio -->
| Scheda | last-verified-commit | covers-paths |
|---|---|---|
| STACK.md | <hash> | <numero di percorsi> |
| deployment.md | <hash> | <numero di percorsi> |
<!-- verifica-schede:tabella:fine -->

La tabella fra i due marcatori la scrive `python .claude/templates/tools/verifica-schede.py --tabella` dalle schede stesse; lo stato di ciascuna, se serve, si scrive sotto, in prosa.

## Punto di ripresa

<una riga di prossima azione concreta che dice da dove ricominciare>
