#!/usr/bin/env bash
# chiudi-sessione.sh - Chiusura di sessione in un comando solo (Bash su Linux/macOS).
#
# Stessa sequenza e stesse ragioni di chiudi-sessione.ps1, a cui si rimanda per il commento
# esteso: stato, controlli istanziati (si ferma se uno fallisce), commit con conferma, push
# verificato, impronta di ripresa, wipe degli account (conserva le sessioni ancora aperte) e resoconto.
# Si lancia dal proprio terminale dopo aver chiuso Claude Code. Le regole che applica sono elencate
# in testa a chiudi-sessione.ps1: il messaggio lo fa rispettare l'hook .githooks/commit-msg.
#
# Uso:
#   bash tools/chiudi-sessione.sh                      tutto, con conferma
#   bash tools/chiudi-sessione.sh -m "Testo"           messaggio esplicito
#   bash tools/chiudi-sessione.sh --si                 senza conferma
#   bash tools/chiudi-sessione.sh --solo-controlli     stato e controlli, nient'altro
#   bash tools/chiudi-sessione.sh --no-wipe            salta il wipe
#   bash tools/chiudi-sessione.sh --no-push            committa ma non pusha; l'impronta si registra sul commit locale
#   bash tools/chiudi-sessione.sh --account account2   wipe del solo ~/.claude-account2
set -u

messaggio=""; si=0; solo=0; nowipe=0; nopush=0; account=""; radice=""
while [ $# -gt 0 ]; do
    case "$1" in
        -m|--messaggio|--account|--radice)
            [ $# -ge 2 ] && [ -n "$2" ] || { echo "Valore mancante per $1" >&2; exit 2; }
            case "$1" in
                -m|--messaggio) messaggio="$2" ;;
                --account) account="$2" ;;
                --radice) radice="$2" ;;
            esac
            shift 2 ;;
        --si) si=1; shift ;;
        --solo-controlli) solo=1; shift ;;
        --no-wipe) nowipe=1; shift ;;
        --no-push) nopush=1; shift ;;
        *) echo "opzione sconosciuta: $1" >&2; exit 2 ;;
    esac
done

# Il messaggio si valida prima dello stage, dal 2026-11-12 (L-010 di un progetto istanziato):
# stesse due condizioni dell'hook .githooks/commit-msg. Stampa il difetto, o niente.
difetto_messaggio() {
    if printf '%s\n' "$1" | grep -qiE '^[[:space:]]*co-authored-by:|generated with .*claude|generated with .*codex|noreply@anthropic\.com|noreply@openai\.com'; then
        echo "il messaggio contiene un'attribuzione a un agente, che la regola git-commands-format.md vieta"; return
    fi
    lung="$(printf '%s' "$1" | LC_ALL=C.UTF-8 wc -m 2>/dev/null | tr -d ' ')"
    if [ -n "$lung" ] && [ "$lung" -gt 72 ]; then echo "l'oggetto e' di $lung caratteri, la regola ne ammette al massimo 72"; fi
}

# Dal 2026-12-23 (L-109): prima di chiedere si scarta cio' che e' stato battuto prima della
# domanda; si accettano solo s o n, tre tentativi, e una risposta vuota vale no, come dice [s/N].
esito_risposta() {
    case "$(printf '%s' "$1" | tr -d '[:space:]' | tr '[:upper:]' '[:lower:]')" in
        s|si|sì|SÌ|y|yes) echo si ;;
        ""|n|no) echo no ;;
        *) echo "" ;;
    esac
}
chiedi_si_no() {
    if [ -t 0 ]; then while read -r -t 0; do read -r -t 0.05 _ || break; done; fi
    for _tentativo in 1 2 3; do
        read -r -p "$1" risposta || return 1
        case "$(esito_risposta "$risposta")" in si) return 0 ;; no) return 1 ;; esac
        echo "   Rispondere s per confermare oppure n, o Invio, per annullare."
    done
    return 1
}

titolo() { printf '\n== %s\n' "$1"; }
ok() { printf '   ok  %s\n' "$1"; }
avvisi=0
ko() { avvisi=$((avvisi+1)); printf '   KO  %s\n' "$1"; }
nota() { printf '   %s\n' "$1"; }

dir_script="$(cd "$(dirname "$0")" && pwd)"
[ -n "$radice" ] || radice="$(git -C "$dir_script" rev-parse --show-toplevel 2>/dev/null)"
[ -n "$radice" ] || { echo "Non trovo il repository: passare --radice." >&2; exit 2; }
cd "$radice" || exit 2
# Il bundle si riconosce da due file insieme: PACKAGES.md da solo compare anche in ogni progetto
# allineato, perche' la procedura importa l'intera cartella dei modelli; PROMPT-nuovo-progetto.md
# vive solo nel bundle e non si importa mai.
bundle=0; [ -f .claude/templates/PACKAGES.md ] && [ -f .claude/PROMPT-nuovo-progetto.md ] && bundle=1

cartelle="tools .claude/templates/tools .claude/templates/md-unwrap/tools .claude/templates/readme-sync/tools .claude/templates/fix-typography/tools .claude/templates/verifica-link/tools .claude/templates/vault-di-progetto/tools"
# In un progetto si eseguono soltanto i controlli istanziati in tools/: le copie dei modelli sono
# pacchetti non ancora adottati, e lanciarli fermerebbe il commit per strumenti che nessuno ha scelto.
[ $bundle = 0 ] && cartelle="tools scripts"
trova() { for c in $cartelle; do [ -f "$c/$1" ] && { echo "$c/$1"; return; }; done; }
# Dal 2026-12-25 (L-032): i controlli di sicurezza si cercano anche nella copia dei modelli, dove la
# passata li consegna, e se mancano la chiusura si ferma. La ragione estesa sta nella variante .ps1.
sicurezza="presidio-segreti.py test-identita-personali.py"
trova_sicurezza() {
    p_sic="$(trova "$1")"
    [ -n "$p_sic" ] || { [ -f ".claude/templates/tools/$1" ] && p_sic=".claude/templates/tools/$1"; }
    echo "$p_sic"
}

python=""
# Il -c scarta l'alias del Microsoft Store, che su Windows risponde a command -v e non esegue.
for c in python3 python; do "$c" -c 'import sys' >/dev/null 2>&1 && { python="$c"; break; }; done

titolo "Stato"
# symbolic-ref funziona anche senza commit e fallisce con HEAD staccato, da fermare prima del commit.
ramo="$(git symbolic-ref --short -q HEAD)"
[ -n "$ramo" ] || { echo "HEAD staccato: passare a un ramo (git switch <ramo>) e rilanciare; niente e' stato committato."; exit 1; }
haorigin=0; git remote | grep -qx origin && haorigin=1
nota "repository: $radice"
nota "ramo: $ramo$([ $bundle = 1 ] && echo '   (bundle del template)')"
[ $haorigin = 1 ] || nota "attenzione: nessun remoto 'origin': si committa in locale e il push si salta"
ncambi="$(git status --porcelain | wc -l | tr -d ' ')"
if [ "$ncambi" = 0 ]; then nota "albero pulito: niente da committare"
else git --no-pager status --short; git rev-parse -q --verify HEAD >/dev/null && git --no-pager diff --stat HEAD; fi
resume="_notes/RESUME-PROMPT.md"
# Anche il nome storico con il trattino basso, che riprendi accetta gia'.
[ ! -f "$resume" ] && [ -f _notes/RESUME_PROMPT.md ] && resume="_notes/RESUME_PROMPT.md"
if [ -f "$resume" ] && [ -n "$(find "$resume" -mtime +0 2>/dev/null)" ]; then
    nota "attenzione: $resume non e' stato aggiornato nelle ultime 24 ore"
fi

titolo "Controlli"
b=""; m=""; o=""
[ $bundle = 1 ] && { b="--bundle"; m="--includi-modelli"; o="--oracle require"; }
# nome|argomenti|file richiesto|solo bundle
controlli="md-unwrap.py|--check --only-tracked $o .||0
sync-readme.py|--check $b|README.md|0
lint-md-commands.py|.||0
Test-Anonymization.py|--quiet||0
Test-Anonymization.py|--autotest||0
doc-ingest.py|--autotest||0
lint-doc-references.py|--solo-vivi $b||0
check-eol.py|.||0
misura-istruzioni.py|||0
verifica-schede.py||.claude/context|0
lint-memoria.py||.claude/memory/progress.md|0
lint-md-tables.py|.|tools/tables-exclude.txt|0
lint-md-tables.py|--self-test||1
lint-didattica.py||.claude/context/studio-didattico-master.md|0
lint-prosa.py|.claude/context|.claude/context/studio-didattico-master.md|0
fix-accents.py|--check $m .||0
fix-dashes.py|--check $m .||0
fix-missing-accents.py|--check $m .||0
codex-parita.py|--project-root . --check||0
verifica-parita.py|--esegui||1
verifica-parita.py|--autotest||1
codex-ponte.py|--autotest||1
codex-parita.py|--autotest||1
nuovi-strumenti.py|--autotest||1
verifica-link-progetto.py|--check --senza-rete|tools/verifica-link-progetto.json|0
check-copie-modelli.py|||1
check-catalogo.py|||1
check-raggiungibilita.py|||1
riferimento.py|--check||1
guida-grafica.py|--check||1
come-si-usa.py|--check||1
come-si-usa.py|--autotest||1
test-tipografia.py|||1
test-documenti-personali.py|||1
test-agenti-terminale.py|||1
controllo-rilascio.py|--autotest||1
vault-progetto.py|--autotest||1
vault-progetto.py|verifica --avviso|_vault*|0
legami-filoni.py|--check||1
legami-filoni.py|--autotest||1
test-identita-personali.py|||1
lint-strumenti.py|||1
check-visibilita.py|||0
fonti-a-monte.py|--autotest||1
retro-segnali.py|--autotest||1
lint-cultura.py|--autotest||1
presidio-segreti.py|--programma||0
presidio-segreti.py|--autotest||1
verifica-link-progetto.py|--prova||1"

falliti=""
if [ -z "$python" ]; then ko "Python non trovato"; falliti="python"
else
    # Dal 2026-12-23 (L-026): un controllo il cui strumento manca nel progetto si dichiara.
    saltati=""
    eseguiti=""
    while IFS='|' read -r nome argomenti serve solobundle; do
        [ "$solobundle" = 1 ] && [ $bundle = 0 ] && continue
        # serve puo' essere un modello (_vault* copre _vault-<nome> e la vecchia _vault)
        [ -n "$serve" ] && ! compgen -G "$serve" > /dev/null && continue
        p="$(trova "$nome")"
        # Dal 2026-11-30 il controllo di parita' con Codex gira in ogni progetto, e nei progetti lo
        # strumento sta nella copia dei modelli, non in tools/.
        [ -n "$p" ] || case "$nome" in
            codex-parita.py|presidio-segreti.py) [ -f ".claude/templates/tools/$nome" ] && p=".claude/templates/tools/$nome" ;;
            vault-progetto.py) [ -f ".claude/templates/vault-di-progetto/tools/$nome" ] && p=".claude/templates/vault-di-progetto/tools/$nome" ;;
        esac
        [ -n "$p" ] || { case " $sicurezza " in *" $nome "*) ;; *) saltati="$saltati $nome" ;; esac; continue; }
        eseguiti="$eseguiti $nome"
        # shellcheck disable=SC2086
        uscita="$("$python" "$p" $argomenti 2>&1)"; rc=$?
        if [ $rc = 0 ]; then
            case "$nome" in lint-prosa.py|vault-progetto.py) [ -z "$uscita" ] || printf '%s\n' "$uscita" ;; esac
            ok "$nome"
        else ko "$nome (uscita $rc)"; printf '%s\n' "$uscita" | tail -15 | sed 's/^/       /'; falliti="$falliti $nome"; fi
    done <<EOF
$controlli
EOF
    for nome in $sicurezza; do
        [ -n "$(trova_sicurezza "$nome")" ] || { ko "$nome assente: controllo di sicurezza non eseguibile, riallineare il progetto al template"; falliti="$falliti $nome"; }
    done
    # shellcheck disable=SC2086
    [ -z "$saltati" ] || nota "controlli saltati, strumento assente nel progetto: $(printf '%s\n' $saltati | sort -u | tr '\n' ' ')"
    # I controlli propri del progetto, dal 2026-11-11 (L-011 di un progetto istanziato): uno per
    # riga in tools/controlli-progetto.txt, nome dello strumento in tools/ e argomenti; righe vuote
    # e commenti si saltano, uno strumento dichiarato e assente ferma il commit.
    if [ -f tools/controlli-progetto.txt ]; then
        titolo "Controlli propri del progetto (tools/controlli-progetto.txt)"
        while read -r nome argomenti; do
            case "$nome" in ''|'#'*) continue ;; esac
            eseguiti="$eseguiti $nome"
            if [ ! -f "tools/$nome" ]; then ko "$nome dichiarato in tools/controlli-progetto.txt e assente"; falliti="$falliti $nome"; continue; fi
            # shellcheck disable=SC2086
            uscita="$("$python" "tools/$nome" $argomenti 2>&1)"; rc=$?
            if [ $rc = 0 ]; then ok "$nome${argomenti:+ $argomenti}"
            else ko "$nome${argomenti:+ $argomenti} (uscita $rc)"; printf '%s\n' "$uscita" | tail -15 | sed 's/^/       /'; falliti="$falliti $nome"; fi
        done < <(tr -d '\r' < tools/controlli-progetto.txt)
    fi
    # Dal 2026-12-23 (L-055): i passi Python della CI che chiudi non esegue si dichiarano.
    if [ -d .github/workflows ]; then
        soloci=""
        for n in $(cat .github/workflows/*.yml .github/workflows/*.yaml 2>/dev/null | grep -oE 'python3?[[:space:]]+(\./)?(tools|scripts)/[A-Za-z0-9_.-]+\.py' | sed 's#.*/##' | sort -u); do
            case " $eseguiti " in *" $n "*) ;; *) soloci="$soloci $n" ;; esac
        done
        [ -z "$soloci" ] || nota "passi della CI che chiudi non esegue (dichiararli in tools/controlli-progetto.txt):$soloci"
    fi
    # Dal 2026-12-23 (L-098): i file di prova del progetto che la chiusura non lancia si dichiarano.
    prove=""; nprove=0
    for n in $(git ls-files -- 'tests/test*.py' 'tools/test[-_]*.py' 'tools/tests/test*.py' 'scripts/test*.py' 2>/dev/null | sed 's#.*/##' | sort -u); do
        trovato=0
        for e in $eseguiti; do [ "${e##*/}" = "$n" ] && trovato=1; done
        [ $trovato = 1 ] && continue
        nprove=$((nprove + 1)); [ $nprove -le 6 ] && prove="$prove $n"
    done
    [ $nprove -le 6 ] || prove="$prove e altri $((nprove - 6))"
    [ $nprove = 0 ] || nota "file di prova che chiudi non lancia (dichiararli in tools/controlli-progetto.txt):$prove"
fi
# Le lezioni verso il template, dal 2026-10-19: avvisano e non fermano il commit. Nel progetto
# si vede che cosa il progetto deve al template; nel template, il debito di tutti i progetti.
if [ -n "$python" ] && [ -f .claude/templates/tools/lezioni-template.py ]; then
    if [ $bundle = 1 ]; then modo="raccogli --solo-locali"; else modo=controlla; fi
    # $modo resta senza virgolette di proposito: nel template porta due parole.
    lez=$("$python" .claude/templates/tools/lezioni-template.py $modo 2>&1 | grep -v '^[[:space:]]*$')
    [ $bundle = 1 ] && lez=$(printf '%s\n' "$lez" | tail -n 3)
    if [ -n "$lez" ]; then titolo "Lezioni per il template"; printf '%s\n' "$lez" | sed 's/^/   /'; fi
fi
# I plugin dichiarati dal progetto e non installati su un account della macchina, dal 2026-12-22
# (audit, M3): avvisano e non fermano il commit, perche' l'installazione e' dell'account e non del
# progetto. Si legge solo il disco degli account, senza rete.
if [ -n "$python" ] && [ -f .claude/templates/tools/installa-plugin.py ]; then
    # Anche con uscita 0 si mostra, se ci sono plugin installati a sessione aperta da ricaricare.
    plu=$("$python" .claude/templates/tools/installa-plugin.py --check --tutti-gli-account 2>&1); rcp=$?
    if [ "$rcp" -ne 0 ] || printf '%s' "$plu" | grep -q 'reload-plugins'; then
        titolo "Plugin del progetto (avviso)"; printf '%s\n' "$plu" | grep -v '^[[:space:]]*$' | sed 's/^/   /'
    fi
fi
# I raccordi di ogni strumento o skill toccato, dal 2026-12-22 (audit, M11): parita' con Codex,
# indice letto dagli agenti, prova e voce di work-log. Avvisa e non ferma, finche' le lacune che
# il template e i progetti hanno gia' non sono chiuse.
raccordi="$(trova nuovi-strumenti.py)"
[ -n "$raccordi" ] || { [ -f .claude/templates/tools/nuovi-strumenti.py ] && raccordi=.claude/templates/tools/nuovi-strumenti.py; }
if [ -n "$python" ] && [ -n "$raccordi" ]; then
    rac=$("$python" "$raccordi" 2>&1); rcr=$?
    if [ "$rcr" -ne 0 ]; then
        titolo "Raccordi degli strumenti toccati (avviso)"; printf '%s\n' "$rac" | grep -v '^[[:space:]]*$' | sed 's/^/   /'
    fi
fi
# Le fonti a monte, dal 2026-10-20: nel template una fonte non censita, senza filone, senza motivo
# o mai verificata ferma il commit (dal 2026-10-21); nel progetto il censimento avvisa e basta.
if [ -n "$python" ] && [ -f .claude/templates/tools/fonti-a-monte.py ]; then
    cf=0
    fon=$("$python" .claude/templates/tools/fonti-a-monte.py censisci --check 2>&1) || cf=$?
    fon=$(printf '%s\n' "$fon" | grep -v '^[[:space:]]*$' | grep -v '^censimento: 0 nuovi, 0 tolti' || true)
    if [ -n "$fon" ]; then titolo "Fonti a monte"; printf '%s\n' "$fon" | sed 's/^/   /'; fi
    if [ "$cf" != 0 ]; then falliti="$falliti fonti-a-monte.py"; fi
fi
# Le conversioni PowerShell che dipendono dalla cultura di sistema, dal 2026-10-20: nel template
# fermano il commit, nel progetto avvisano.
if [ -n "$python" ] && [ -f .claude/templates/tools/lint-cultura.py ]; then
    cc=0
    cul=$("$python" .claude/templates/tools/lint-cultura.py . 2>&1) || cc=$?
    cul=$(printf '%s\n' "$cul" | grep -v '^[[:space:]]*$' | grep -v '^lint-cultura: nessuna' | tail -n 12 || true)
    if [ -n "$cul" ]; then titolo "Cultura nelle conversioni"; printf '%s\n' "$cul" | sed 's/^/   /'; fi
    if [ "$cc" != 0 ]; then falliti="$falliti lint-cultura.py"; fi
fi
# Le voci parcheggiate fuori dal registro (L-006, 2026-11-12): avvisa e non ferma.
for pendente in _notes/PENDENTE-*; do
    [ -f "$pendente" ] || continue
    [ -n "${titolo_pendenti:-}" ] || { titolo "Voci parcheggiate fuori dal registro"; titolo_pendenti=1; }
    nota "$pendente: da incollare nel registro a cui appartiene, poi cancellare"
done
# Il messaggio preparato dall'agente si controlla insieme agli altri controlli (L-010).
if [ -f "_notes/COMMIT-MSG.txt" ]; then
    difetto="$(difetto_messaggio "$(grep -m1 -v '^[[:space:]]*$' "_notes/COMMIT-MSG.txt")")"
    if [ -n "$difetto" ]; then titolo "Messaggio di commit"; nota "_notes/COMMIT-MSG.txt: $difetto"; falliti="$falliti messaggio-di-commit"; fi
fi
# Dal 2026-12-23: il verde di --solo-controlli prevede la chiusura vera (verifica-milestone
# --prova-chiusura, su una copia dell'indice: lo stage vero non si tocca). Otto lezioni.
if [ $solo = 1 ] && [ "$ncambi" != 0 ] && [ -n "$python" ]; then
    prova_ch="$(trova verifica-milestone.py)"
    [ -n "$prova_ch" ] || prova_ch=".claude/templates/tools/verifica-milestone.py"
    [ -f "$prova_ch" ] || prova_ch="$dir_script/verifica-milestone.py"
    if [ -f "$prova_ch" ]; then
        titolo "Prova della chiusura"
        "$python" "$prova_ch" --radice "$radice" --prova-chiusura 2>&1 | sed 's/^/   /'
        [ "${PIPESTATUS[0]}" = 0 ] || falliti="$falliti prova-della-chiusura"
    fi
fi
if [ -n "$falliti" ]; then printf '\nControlli falliti:%s. Mi fermo prima del commit.\n' "$falliti"; exit 1; fi
[ $solo = 1 ] && { printf '\nControlli verdi.\n'; exit 0; }

filemsg="_notes/COMMIT-MSG.txt"
if [ "$ncambi" != 0 ]; then
    titolo "Commit"
    if [ -z "$messaggio" ] && [ -f "$filemsg" ]; then
        messaggio="$(grep -m1 -v '^[[:space:]]*$' "$filemsg")"
        [ -n "$messaggio" ] && nota "messaggio preparato dall'agente in $filemsg"
    fi
    if [ -z "$messaggio" ]; then
        read -r -p "   Messaggio di commit: " messaggio || { echo "Input non disponibile: mi fermo."; exit 1; }
    fi
    [ -n "$messaggio" ] || { echo "Messaggio vuoto: mi fermo."; exit 1; }
    difetto="$(difetto_messaggio "$messaggio")"
    [ -z "$difetto" ] || { echo "Messaggio non ammesso: $difetto. Niente e' stato messo in stage."; exit 1; }
    # skill identita-git: si firma solo con l'identita' locale del repository.
    nome="$(git config --local user.name)"; email="$(git config --local user.email)"
    [ -n "$nome" ] && [ -n "$email" ] || { echo "Identita' git locale non impostata: impostare user.name e user.email del repository e rilanciare."; exit 1; }
    nota "$ncambi file  ->  \"$messaggio\""
    # Dal 2026-12-23 (L-071): la firma vera, anche quando la danno le variabili GIT_AUTHOR_*.
    firma="$(git var GIT_AUTHOR_IDENT 2>/dev/null | sed -E 's/[[:space:]]+[0-9]+[[:space:]]+[+-][0-9]{4}$//')"
    nota "autore: ${firma:-$nome <$email>}"
    if [ $si = 0 ]; then
        if [ $nopush = 1 ]; then azione="Committo tutto, senza push,"; else azione="Committo tutto e pusho"; fi
        chiedi_si_no "   $azione su '$ramo'? [s/N] " || { echo "Annullato: niente e' stato committato."; exit 1; }
    fi
    perimetro="$(trova verifica-milestone.py)"
    [ -n "$perimetro" ] || perimetro=".claude/templates/tools/verifica-milestone.py"
    [ -f "$perimetro" ] || perimetro="$dir_script/verifica-milestone.py"
    [ -n "$python" ] && [ -f "$perimetro" ] || { echo "Manca verifica-milestone.py o Python: aggiornare gli strumenti."; exit 1; }
    snapshot="$(mktemp)" || exit 1
    "$python" "$perimetro" --radice "$radice" --snapshot "$snapshot" || exit 1
    # La conferma aggiuntiva vale anche con --si: il messaggio copre tutte le aree.
    molte_aree=$("$python" -c 'import json,sys; print(int(json.load(open(sys.argv[1],encoding="utf-8"))["conferma_aree"]))' "$snapshot")
    if [ "$molte_aree" = 1 ]; then
        chiedi_si_no "   Il messaggio descrive tutti i file e le aree mostrate? [s/N] " || { echo "Annullato: stage invariato."; exit 1; }
    fi
    # Dal 2026-12-23: lo stage lo prepara verifica-milestone, come nella variante PowerShell, cosi'
    # un'unione di rami in corso conserva il proprio indice invece di riceverne uno dal disco.
    in_merge=$("$python" -c 'import json,sys; print(int(bool(json.load(open(sys.argv[1],encoding="utf-8")).get("merge"))))' "$snapshot")
    [ "$in_merge" = 1 ] && nota "unione di rami in corso: si committa lo stage dell'unione, che non si tocca"
    "$python" "$perimetro" --radice "$radice" --verifica "$snapshot" --prepara-stage || { echo "Stage fallito: niente e' stato committato."; exit 1; }
    "$python" "$perimetro" --radice "$radice" --stage-risoluzioni || { echo "Risoluzione incoerente: stage conservato per la revisione."; exit 1; }
    # Dal 2026-10-21: nessun identificativo personale nei file in stage ne' nell'identita' del commit.
    # Che i due strumenti e Python ci siano lo hanno gia' preteso i controlli qui sopra.
    identita="$(trova_sicurezza test-identita-personali.py)"
    "$python" "$identita" --stage | sed 's/^/   /'
    if [ "${PIPESTATUS[0]}" != 0 ]; then
        [ "$in_merge" = 1 ] || git reset -q
        echo "Commit fermato: dati personali nel commit, o controllo che non ha potuto guardare. Niente e' stato committato."
        exit 1
    fi
    # Dal 2026-12-09: nessun segreto nei file in stage, per le regole di gitleaks e per forma.
    segreti="$(trova_sicurezza presidio-segreti.py)"
    "$python" "$segreti" --stage | sed 's/^/   /'
    if [ "${PIPESTATUS[0]}" != 0 ]; then
        [ "$in_merge" = 1 ] || git reset -q
        echo "Commit fermato: segreti in stage o gitleaks assente. Niente e' stato committato."
        exit 1
    fi
    # Dal 2026-12-22 (audit M7, 7c): un file in stage coperto da una scheda di contesto che non
    # entra nello stesso commit ferma la chiusura, salvo la voce di work-log che dice «nessun cambio».
    if [ -n "$python" ] && [ -d "$radice/.claude/context" ] && schede="$(trova verifica-schede.py)"; then
        "$python" "$schede" --radice "$radice" --stage | sed 's/^/   /'
        if [ "${PIPESTATUS[0]}" != 0 ]; then
            [ "$in_merge" = 1 ] || git reset -q
            echo "Commit fermato: una scheda di contesto copre file in stage e non e' aggiornata. Niente e' stato committato."
            exit 1
        fi
    fi
    # Lo stage era vuoto prima di questa chiusura: toglierlo riporta l'indice com'era (L-010).
    git commit -m "$messaggio" || { [ "$in_merge" = 1 ] || git reset -q; echo "Commit rifiutato (hook o errore): stage tolto, i file restano modificati. Correggere e rilanciare."; exit 1; }
    rm -f "$filemsg"
    rm -f "_notes/COMMIT-SCOPE.json" "$snapshot"
fi

titolo "Push"
# --no-push (2026-10-16): vedi la variante PowerShell. Il commit resta locale, l'impronta lo registra.
if [ $nopush = 1 ]; then nota "push saltato su richiesta (--no-push): il commit resta locale su '$ramo'"
elif [ $haorigin = 0 ]; then nota "nessun remoto 'origin': push saltato, il commit resta locale"
elif ! git rev-parse -q --verify HEAD >/dev/null; then nota "nessun commit sul ramo: niente da pushare"
else
    # Destinazione esplicita: un upstream diverso da origin non deve deviare la chiusura.
    # Un push caduto sulla rete non e' un push rifiutato: si ritenta, con attese
    # crescenti, prima di dichiarare fallita la chiusura.
    spinto=0
    for attesa in 5 15 0; do
        if git push -u origin "HEAD:refs/heads/$ramo"; then spinto=1; break; fi
        [ "$attesa" = "0" ] && break
        nota "push caduto, ritento fra $attesa secondi"
        sleep "$attesa"
    done
    [ "$spinto" = "1" ] || { echo "Push fallito: l'impronta non si registra finche' il remoto non e' allineato."; exit 1; }
    locale="$(git rev-parse HEAD)"
    # Un remoto puo' avere piu' URL di push (osservato il 2026-10-21): si verifica ognuno,
    # perche' ls-remote su 'origin' legge solo l'URL di fetch.
    n=0
    while IFS= read -r u; do
        [ -n "$u" ] || continue
        remoto="$(git ls-remote --exit-code "$u" "refs/heads/$ramo")" || { ko "verifica del ramo remoto fallita su $u"; exit 1; }
        remoto="${remoto%%[[:space:]]*}"
        [ "$locale" = "$remoto" ] || { ko "HEAD $locale diverso dal remoto $remoto su $u"; exit 1; }
        n=$((n + 1))
    done <<EOF_URL
$(git remote get-url --push --all origin)
EOF_URL
    ok "HEAD e remoto coincidono su '$ramo' (${locale:0:7}), $n URL di push verificati"
fi

# Sul template, una modifica a .claude/ si propaga ai progetti solo con la passata di
# allinea-tutti: lo si ricorda qui, dopo il push, invece di affidarlo alla memoria.
if [ $bundle = 1 ] && [ -n "$python" ] && [ -f .claude/templates/tools/passata-in-sospeso.py ]; then
    titolo "Propagazione ai progetti"
    "$python" .claude/templates/tools/passata-in-sospeso.py | sed 's/^/   /'
fi

titolo "Impronta di ripresa"
vr="$(trova verifica-ripresa.py)"
if [ -n "$vr" ] && [ -n "$python" ]; then
    "$python" "$vr" --radice "$radice" --registra && ok "impronta registrata" || ko "verifica-ripresa.py --registra"
else nota "verifica-ripresa.py non istanziato: passo saltato"; fi

# 0 se tutto e' andato, 3 se il commit e' fatto ma un passo successivo ha dato KO.
fine() {
    if [ "$avvisi" -gt 0 ]; then printf '\nChiusura completata con %s avvisi (KO sopra)%s.\n' "$avvisi" "$1"; exit 3; fi
    printf '\nChiusura completata%s.\n' "$1"; exit 0
}
[ $nowipe = 1 ] && fine ", wipe saltato su richiesta"
titolo "Wipe del magazzino nascosto"
scripts=()
for d in "$HOME"/.claude*; do
    [ -d "$d" ] || continue
    n="$(basename "$d")"
    [ -z "$account" ] || [ "$n" = ".claude-$account" ] || [ "$n" = "$account" ] || continue
    [ -f "$d/hooks/session-end-wipe.sh" ] && scripts+=("$d/hooks/session-end-wipe.sh")
done
# Dal 2026-10-09 il wipe toglie da se' cio' che appartiene a sessioni chiuse e conserva quelle
# aperte, quindi si esegue anche con altre sessioni vive; una copia anteriore rimanda tutto.
if [ ${#scripts[@]} -eq 0 ]; then nota "nessuno script di wipe installato negli account: passo saltato"
else
    if pgrep -x claude >/dev/null 2>&1; then
        nota "processi Claude Code ancora aperti: il wipe conserva le loro sessioni e toglie tutte le altre"
    fi
    for s in "${scripts[@]}"; do bash "$s" < /dev/null && ok "$s" || ko "$s"; done
fi
# Che cosa resta dopo il wipe: lo strumento e' in sola lettura, si cerca accanto a questo
# script e, in un progetto che non lo ha, nelle home degli account.
stato=""
for c in "$(dirname "$0")/stato-magazzino.py" "$HOME"/.claude*/hooks/stato-magazzino.py; do
    [ -f "$c" ] && { stato="$c"; break; }
done
if [ -n "$stato" ] && command -v python3 >/dev/null 2>&1; then python3 "$stato"
else nota "stato-magazzino.py o python3 non disponibili: resoconto dei residui saltato"; fi
fine ""
