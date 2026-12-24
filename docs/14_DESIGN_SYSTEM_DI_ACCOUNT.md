# 14 - Design system ereditato da un account

> Come si fa in modo che ogni account degli agenti da terminale, su questa macchina, disegni con lo stesso design system invece che con la palette che si ricorda. Il documento descrive la capacità in astratto: quale sia il design system di questa macchina non è scritto qui, perché questo repository è pubblico e resta anonimo. Il valore reale vive in `CLAUDE.local.md`, ignorato da git.

## Il problema

Un agente che genera una pagina, un export o un mock sceglie i colori e la tipografia da qualcosa. Se quel qualcosa è un file prodotto in una sessione precedente, il marchio si degrada per copie successive: la seconda pagina eredita gli errori della prima, la terza quelli della seconda, e nessuno se ne accorge finché qualcuno mette due artefatti accanto. Se invece è un pacchetto con i token, i font e le regole, l'agente ha una fonte, e la fonte si aggiorna in un posto solo.

Il secondo problema è la moltiplicazione delle radici. Su questa macchina convivono più account di Claude Code e più account di Codex, ciascuno con la propria radice di configurazione nel profilo utente e con un proprio file di istruzioni letto a inizio sessione. Una skill installata a mano in una radice vale per quella radice soltanto, e la divergenza non emette nessun errore: semplicemente, due account dello stesso utente disegnano in modo diverso.

## La forma della soluzione

Il design system si confeziona come un pacchetto skill, cioè una cartella con un `SKILL.md` in testa, il cui frontmatter dichiara `name` e `description`, e accanto tutto il resto: token di colore, tipografia e spaziatura, font, loghi, icone, componenti, regole scritte. Che cosa contenga oltre al `SKILL.md` non riguarda questa capacità: conta che sia una cartella autonoma e che il suo nome e la sua descrizione si leggano dal pacchetto stesso.

Di quel pacchetto esiste una sola copia reale, nel magazzino di macchina. Dove stia il magazzino lo decide chi installa, e la scelta si ricorda invece di ripetersi: su una macchina nuova vale `.design-systems` nel profilo utente, mentre dopo il primo `-Applica` vale il percorso registrato nella variabile utente `DESIGN_SYSTEMS_DEPOSITO`, che resta sulla macchina e non viaggia con il progetto, e che un `-Deposito` esplicito sovrascrive. La possibilità di spostarlo serve, e il 2026-11-04 è stata usata per portarlo dal profilo utente a un disco dati, dove sopravvive a una reinstallazione di Windows; senza il percorso registrato, da quel momento ogni invocazione avrebbe dovuto ripetere `-Deposito` e la prima che se lo fosse dimenticato si sarebbe fermata senza spiegare perché. Ogni radice di account riceve un collegamento di cartella, cioè una junction, dentro la propria sottocartella `skills`. Il collegamento non duplica i byte: aggiornare il pacchetto nel magazzino aggiorna tutte le radici nello stesso istante, che è esattamente il comportamento che si vuole da un design system. La copia, al contrario, avrebbe prodotto tante versioni quante sono le radici, e la prima divergenza sarebbe passata inosservata.

Essere presente non basta: una skill che nessuno nomina non viene invocata. Per questo lo strumento scrive anche, nel file di istruzioni di ogni radice, un blocco delimitato da marcatori che dichiara il design system, dove sta e che cosa copre. Il testo del blocco si genera dal frontmatter del pacchetto, quindi il nome del marchio non entra mai in questo repository: entra nelle radici, che sono fuori da git.

## Lo strumento

`scripts\Installa-DesignSystem.ps1`. Di default è in sola lettura e mostra, radice per radice, se il design system è collegato e se è ricordato nel file di istruzioni.

```powershell
cd "E:\windows-status"
.\scripts\Installa-DesignSystem.ps1 -Verifica
```

La propagazione vera chiede il percorso del pacchetto e il permesso esplicito, secondo il paletto 1 del progetto.

```powershell
cd "E:\windows-status"
.\scripts\Installa-DesignSystem.ps1 -Sorgente "<percorso del pacchetto>" -Applica
```

Le radici servite per default sono tutte le `.claude-account*` e `.codex-account*` del profilo utente. Le radici predefinite `.claude` e `.codex`, che non appartengono a un account configurato, restano fuori salvo `-IncludiPredefinite`. Con `-Radici` si indica un elenco esplicito, con `-Nome` si forza il nome breve della skill quando non si vuole quello del frontmatter, con `-Deposito` si sposta il magazzino. Con `-Rimuovi -Applica` si tolgono i collegamenti e i blocchi, mentre il magazzino resta: lo strumento non cancella mai una cartella reale, e se ne trova una al posto del collegamento la mette da parte rinominandola invece di sovrascriverla.

## Tre cose che è meglio sapere prima

Una sessione già aperta non vede una skill installata dopo il suo avvio. Dopo la propagazione, le sessioni in corso vanno riaperte, e questo vale per entrambi gli agenti.

Le radici di Codex vengono riscritte quando si ridistribuisce la configurazione di riferimento con la catena del template, cioè con un `-Forza`. In quel momento il collegamento sopravvive, perché sta in `skills`, ma il blocco di istruzioni in `AGENTS.md` sparisce, perché quel file viene rimpiazzato per intero. Lo strumento va quindi rilanciato dopo ogni ridistribuzione, e la verifica in sola lettura lo segnala mostrando una radice collegata ma non ricordata.

Il collegamento è un punto unico di guasto, ed è il prezzo del vantaggio: se il magazzino viene spostato o cancellato, tutte le radici perdono il pacchetto insieme. Il magazzino sta quindi nel profilo utente e non in una cartella temporanea o di scaricamento, che sono precisamente i posti da cui un riferimento sparisce senza preavviso. Lo stesso vale per la sorgente da cui si è depositato: dopo l'installazione non serve più, e non deve diventare il percorso che qualcuno annota.

## Rapporto con gli altri pezzi della macchina

La catena dei due agenti da terminale, cioè installazione delle radici, avvio isolato e pulizia, vive nel template e si richiama da `scripts\Agenti.ps1`: questa capacità non la tocca e non la duplica. Agisce dopo, su radici già esistenti, e si limita a due gesti idempotenti, il collegamento e il blocco di istruzioni. Può essere rilanciata quante volte si vuole senza effetti cumulativi.
