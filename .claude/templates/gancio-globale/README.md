# gancio-globale

<!-- readme-summary: un presidio pre-commit valido per ogni repository della macchina, compresi quelli che non esistono ancora, con core.hooksPath globale invece di un'installazione per progetto -->

> **Valori della macchina che lo ha prodotto:** nessuno. Questo pacchetto non contiene percorsi, alias, nomi di chiave né identità: usa soltanto `$HOME` e due file che la macchina ricevente crea per sé. È una scelta deliberata, perché il difetto che il pacchetto esiste per prevenire è esattamente un file di configurazione che descriveva una macchina e che è stato copiato su altre.

Un presidio pre-commit che vale per **ogni repository della macchina**, compresi quelli che non esistono ancora, attivato una volta sola e senza alcuna installazione per progetto.

## Il problema che risolve

Un hook git vive in `.git/hooks`, che non è versionato e non si propaga. La risposta consueta è versionare gli hook in `.githooks/` e far impostare a ogni progetto `core.hooksPath`. Funziona, e ha un difetto che si vede solo contando: **l'installazione resta un gesto per progetto**, quindi la copertura è sempre parziale e manca proprio dove serve, cioè nei repository nati dopo che la regola è stata scritta.

Il caso che ha prodotto questo pacchetto, in un progetto istanziato: un controllo che impediva a un'identità di finire nei file versionati esisteva da sei giorni, era corretto, era documentato, ed era installato in **sei repository su cinquantacinque**. In uno dei quarantanove scoperti un dato che quel controllo avrebbe fermato stava, già pubblicato, da quattro mesi. Non era mancata la regola: era mancata l'installazione, quarantanove volte, in silenzio.

## Il meccanismo

`core.hooksPath` si può impostare **nella configurazione globale**, e allora vale per ogni repository che non ne dichiari una propria. È una riga, e da quel momento non c'è più niente da installare da nessuna parte.

```sh
mkdir -p ~/.githooks
cp templates/gancio-globale/hooks/pre-commit templates/gancio-globale/hooks/commit-msg ~/.githooks/
chmod +x ~/.githooks/pre-commit ~/.githooks/commit-msg
git config --global core.hooksPath ~/.githooks
```

Si annulla con `git config --global --unset core.hooksPath`, e nessun repository se ne accorge.

## Le tre cose da sapere prima di adottarlo

**Un `core.hooksPath` locale vince su quello globale.** Non è un difetto: è la precedenza normale della configurazione git, ed è quella che permette a un progetto di avere una catena di hook propria. La conseguenza pratica, però, è che i repository con hook propri **non ricevono** il gancio globale, e sono proprio i più curati. Si collegano aggiungendo in fondo al loro `pre-commit` una riga che delega, e che resta allineata da sola perché non duplica niente:

```sh
"$HOME/.githooks/pre-commit" || exit 1
```

Vale identica per un progetto che usa husky, dove il file è `.husky/pre-commit`.

La posizione della riga conta più della riga: va in testa al `pre-commit` locale, prima di ogni uscita, protetta da un controllo che il gancio globale esista, e non in fondo. Un `pre-commit` che finisce con un `exit 0` incondizionato, o che esce in anticipo per i commit senza righe aggiunte, non arriva mai a una riga scritta in coda, e lo fa senza errori e senza avvisi. Lo strumento che installa o verifica il collegamento controlla quindi che nel `pre-commit` locale la riga di delega preceda il primo `exit`. Nel caso osservato la delega in fondo non è mai stata eseguita per sei settimane e il controllo delle identità non ha guardato un solo commit di quel repository; lo ha trovato una rilettura delle schede, non uno strumento (L-087 di un progetto istanziato, 2026-12-07).

**Gira su ogni commit di ogni repository della macchina**, compresi quelli usa e getta e quelli di altri. Deve quindi essere veloce, non avere stato, non scrivere nulla nel repository e non aprire connessioni. Quando non può lavorare ferma il commit e dice che cosa manca: Python, il percorso del template, uno dei due strumenti o gitleaks. Fermarsi anche senza Python è una scelta del proprietario, confermata il 2026-12-27: un controllo che non parte non deve lasciar passare il commit. Fino al 2026-12-25 usciva con 0 se mancavano Python o lo strumento, per non rendere impossibile committare su una macchina mal configurata; ma un controllo di sicurezza spento senza un avviso è il difetto che questo pacchetto esiste per togliere (L-032 di un progetto istanziato). Chi deve committare lo stesso usa `--no-verify`, che è una scelta visibile.

**Il controllo che il gancio invoca va cercato in un posto solo.** Se ogni progetto ne ha una copia, il gancio ne eseguirà una diversa a ogni repository, e la più vecchia guarderà meno cose di quante creda chi la lancia. Il modello cerca prima la copia del template, il cui percorso legge da `~/.config/template-claude-path.txt` - un file della macchina, creato da chi installa, contenente una riga sola - e solo come ripiego quella del progetto.

## I passi del progetto, dal 2026-12-22

Dal 2026-12-22 l'allineamento porta in ogni progetto `.githooks/pre-commit`, `.githooks/commit-msg` e i passi di `.githooks/pre-commit.d/`, cioè revisione, segreti, risoluzioni e identità. Git li esegue da sé solo nei progetti che impostano `core.hooksPath` a `.githooks`; negli altri li esegue questo gancio: dopo i controlli delle identità e dei segreti il `pre-commit` lancia con `sh` i passi di `pre-commit.d/` del repository, saltando quei due già fatti, e il `commit-msg` delega al `commit-msg` del progetto, che rifiuta le attribuzioni a un agente e gli oggetti oltre i 72 caratteri. Senza il file `commit-msg` in `~/.githooks` quel controllo non girerebbe mai, perché con `core.hooksPath` globale git cerca ogni hook in quella cartella. I passi si lanciano con `sh` e non per bit di esecuzione, che su Windows non viaggia con il clone. La copia installata in `~/.githooks` si riallinea con l'installatore della macchina, non con la passata.

## Che cosa ci si attacca

Il modello invoca `test-identita-personali.py --stage` e, dal 2026-12-25, `presidio-segreti.py --stage`, che cerca password e chiavi con gitleaks e con le proprie regole per forma. Il secondo gira con la copia del template in ogni repository, anche in uno che il template non ha mai allineato, e il suo rapporto sta in `_notes/sicurezza/` solo dove git ignora quel percorso, altrimenti in una cartella temporanea che si cancella. Serve quindi gitleaks sulla macchina: senza, ogni commit si ferma. La prova è `tools/tests/test_segreti_nei_progetti.py`. Il pacchetto però non riguarda quei controlli: riguarda **il modo di renderne universale uno qualunque**. Ci si attacca bene tutto ciò che è veloce, deterministico, in sola lettura e con un codice di uscita: ricerca di credenziali, dati identificanti, convenzioni sui messaggi, dimensione dei file. Non ci si attacca nulla che richieda rete, che impieghi secondi, o che possa cambiare i file in stage: un hook che modifica ciò che stai per committare produce commit che nessuno ha scritto.

Sul codice di uscita vale una distinzione che conviene adottare anche altrove: **0 vuol dire ho guardato e va bene, 1 ho guardato e ho trovato, 2 non ho potuto guardare.** Il terzo caso non è un successo, e un presidio che lo tratta come tale si dichiara verde proprio nelle condizioni in cui è cieco. Il modello traduce il 2 in un rifiuto con un messaggio che dice che cosa manca.

## Prova che è attivo

La verifica non è leggere la configurazione, è vedere il gancio rifiutare. In una cartella usa e getta:

```sh
git init prova && cd prova
git config --local user.email "prova@esempio.invalid"
git config --local user.name "Prova"
printf 'contenuto che il controllo deve respingere\n' > x.txt
git add x.txt
git commit -m prova     # deve fermarsi, e dire perché
```

Per password e chiavi la prova è la stessa con una chiave finta: `python -c "import secrets; print('gh' + 'p_' + secrets.token_hex(18))" > x.txt`, poi `git add x.txt` e il commit.

Prima di attivarlo si lancia il controllo vero sul lavoro in corso, con `python <template>/.claude/templates/tools/test-identita-personali.py --radice . --stage` in un repository di lavoro e in uno personale. Un elenco delle identità senza righe `ambito:` tratta ogni repository come di lavoro e rifiuta i commit dei progetti personali: è giusto su una macchina di solo lavoro, sbagliato su una che ospita entrambi, e lo strumento lo dice quando ferma un commit (L-028 di un progetto istanziato, 2026-12-27).

Se il commit di prova passa, il gancio non sta girando: controlla che `core.hooksPath` sia impostato a livello globale, che il file sia eseguibile, e che il repository di prova non abbia un `core.hooksPath` proprio.
