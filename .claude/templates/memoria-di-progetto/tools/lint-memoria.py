# -*- coding: utf-8 -*-
"""Segnala il lavoro che e' atterrato nel repository senza lasciare traccia nella memoria di progetto.

## Perche' esiste

La direttiva 13 dice che si documenta mentre si fa, non dopo, e senza che nessuno lo chieda. E'
scritta dal 2026-09-14 ed e' stata dovuta ripetere piu' volte, il che e' il sintomo preciso di una
regola senza presidio: **una direttiva che dipende dalla memoria di chi esegue non e' un presidio,
e' una speranza.** E' la stessa conclusione gia' tratta due volte su questo progetto, sulla guardia
di `fix-accents.py` e sulla verifica di non vacuita' delle prove.

Questo strumento non scrive niente al posto di nessuno. Fa l'unica cosa che un controllo puo' fare:
**rende visibile il divario nel momento in cui si apre**, invece di lasciarlo scoprire fra sei mesi
a chi cerca il perche' di una cosa e non lo trova.

## Che cosa controlla

**Commit senza voce di work-log.** Ogni commit ha una data; il work-log ha voci datate. Se esistono
commit piu' recenti dell'ultima voce, quel lavoro non e' tracciato. La severita' dipende da cosa
quei commit hanno toccato: codice sorgente senza una voce e' un difetto, documentazione senza una
voce e' un avviso, perche' spesso la documentazione **e'** la voce.

**Pendenti chiusi senza data.** Una voce del registro marcata come fatta deve dire quando. Una
chiusura senza data e' una fotografia senza scatto: non si puo' ne' verificare ne' collocare.

**Voci di work-log senza file toccati.** Una voce che non dichiara su che cosa ha agito costringe
chi legge a ricostruirlo dal diff, che e' precisamente il lavoro che la voce dovrebbe risparmiare.

## Che cosa NON controlla, e va detto

Non verifica che una voce sia **buona**, ne' che dica il perche' invece del solo cosa. Quella e' una
proprieta' di contenuto e nessun controllo meccanico la raggiunge. Lo strumento distingue il
silenzio dalla presenza, che e' meno di quanto servirebbe e molto piu' di niente.

## Uso

    python tools/lint-memoria.py

Esce con codice diverso da zero se trova qualcosa da sistemare.
"""

import io
import os
import re
import subprocess
import sys

WORKLOG = os.path.join(".claude", "memory", "progress.md")
REGISTRO = os.path.join(".claude", "context", "registro-dei-pendenti.md")

def _manutenzione():
    """La definizione unica di commit di manutenzione, da .claude/templates/tools/manutenzione.py.

    Senza, i commit di allineamento dal template risultavano lavoro sul codice senza voce, mentre
    memoria-sessione li considerava manutenzione: stesso commit, due verdetti (M6e dell'audit del
    2026-12-22). Se il modulo non c'e', nessun commit si esclude, come prima."""
    for base in (os.path.join(".claude", "templates", "tools"), os.path.dirname(os.path.abspath(__file__))):
        if os.path.isfile(os.path.join(base, "manutenzione.py")):
            sys.path.insert(0, base)
            try:
                import manutenzione
                return manutenzione.e_manutenzione, manutenzione.di_sistema
            except ImportError:
                pass
    return (lambda oggetto: False), (lambda percorso: False)


E_MANUTENZIONE, DI_SISTEMA = _manutenzione()

RE_VOCE = re.compile(r"^## (\d{4}-\d{2}-\d{2})", re.MULTILINE)
# Aggiungere qui i percorsi gestiti dal progetto, per esempio un dispatcher hook locale.
PERCORSI_CODICE_LOCALE = frozenset()
RE_CAMPO_FILE = re.compile(r"^[ \t]*\*\*File:\*\*(?=[ \t]|$)", re.MULTILINE)
RE_CHIUSA = re.compile(r"\*\*(?:FATTO|FATTA|DECISA|RISOLTO|CHIUSA)\b[^*]*\*\*")
RE_DATA = re.compile(r"\d{4}-\d{2}-\d{2}")


def git(*args):
    return subprocess.check_output(["git"] + list(args), stderr=subprocess.DEVNULL).decode("utf-8", "replace")


def ultima_voce_worklog():
    testo = io.open(WORKLOG, encoding="utf-8").read()
    date = RE_VOCE.findall(testo)
    return (max(date) if date else None), testo


def commit_dopo(data):
    """(sha, data, soggetto, file toccati) dei commit piu' recenti della data data.

    Un repository senza ancora nessun commit non ha lavoro atterrato da confrontare: git log
    esce con 128 e il controllo cadeva prima del primo commit, che e' proprio quello da fare."""
    if subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], capture_output=True).returncode:
        return []
    grezzo = git("log", "--since", data + " 00:00", "--pretty=format:%h|%ad|%s", "--date=short")
    fuori = []
    for riga in grezzo.strip().split("\n"):
        if not riga.strip():
            continue
        sha, data_c, soggetto = riga.split("|", 2)
        if data_c <= data:
            continue
        file = [f for f in git("show", "--name-only", "--pretty=format:", sha).split("\n") if f.strip()]
        fuori.append((sha, data_c, soggetto, file))
    return fuori


def main():
    problemi, avvisi = [], []

    data, testo_worklog = ultima_voce_worklog()
    if not data:
        print("nessuna voce datata nel work-log: non e' un divario, e' un'assenza")
        return 2

    # 1. Commit atterrati dopo l'ultima voce.
    date_scoperte = set()
    for sha, data_c, soggetto, file in commit_dopo(data):
        codice = [f for f in file if f.startswith(("src/", "functions/")) or f in PERCORSI_CODICE_LOCALE]
        riga = "%s (%s) %s" % (sha, data_c, soggetto[:70])
        # Un oggetto di manutenzione scusa il commit solo se tocca soltanto il sistema di progetto:
        # «Allineamento dei pulsanti» su src/ resta codice senza voce (revisione del 2026-12-22).
        if (E_MANUTENZIONE(soggetto) and file
                and all(DI_SISTEMA(f) and f not in PERCORSI_CODICE_LOCALE for f in file)):
            avvisi.append("commit di manutenzione del sistema di progetto, senza voce richiesta: %s" % riga)
            continue
        date_scoperte.add(data_c)
        if codice:
            problemi.append("commit su CODICE senza voce di work-log: %s -> %s"
                            % (riga, ", ".join(codice[:3]) + ("..." if len(codice) > 3 else "")))
        else:
            avvisi.append("commit senza voce di work-log (solo documentazione): %s" % riga)

    # 2. Pendenti chiusi senza data.
    if os.path.exists(REGISTRO):
        for n, riga in enumerate(io.open(REGISTRO, encoding="utf-8").read().split("\n"), 1):
            if not riga.startswith("|"):
                continue
            for chiusura in RE_CHIUSA.findall(riga):
                if not RE_DATA.search(chiusura):
                    problemi.append("pendente chiuso senza data, riga %d: %s" % (n, chiusura[:60]))

    # 3. Voci di work-log senza file toccati.
    voci = re.split(r"(?=^## \d{4}-\d{2}-\d{2})", testo_worklog, flags=re.MULTILINE)
    for v in voci:
        m = RE_VOCE.match(v)
        if not m or m.group(1) < "2026-09-01":
            continue  # la regola si applica da quando e' stata adottata, non al passato
        # Il template scrive il campo come **File:**, i progetti come File toccati: valgono entrambi
        # (2026-12-23, misurato sul template: 66 voci su 68 nella prima forma).
        if "File toccati" not in v and not RE_CAMPO_FILE.search(v):
            titolo = v.split("\n", 1)[0][:70]
            avvisi.append("voce senza l'elenco dei file toccati: %s" % titolo)

    # Dal 2026-12-23 (L-099 di un progetto istanziato): il caso piu' comune di commit scoperti e' una
    # sessione che passa la mezzanotte, scrive le voci con la data del giorno prima e committa con
    # quella nuova. Il rimedio non e' cambiare la data delle voci: e' una voce breve con la data dei
    # commit, che rimandi alla precedente.
    nuove = sorted(date_scoperte)
    if nuove:
        print("nota     i commit scoperti sono del %s, l'ultima voce del %s: se e' il lavoro di una sessione "
              "che ha passato la mezzanotte, aprire una voce breve datata %s che rimandi alla precedente"
              % (", ".join(nuove), data, nuove[-1]))

    for p in problemi:
        print("DIFETTO  %s" % p)
    for a in avvisi:
        print("avviso   %s" % a)
    if not problemi and not avvisi:
        print("memoria di progetto allineata: nessun lavoro senza traccia")
        return 0
    print()
    print("%d difetti, %d avvisi" % (len(problemi), len(avvisi)))
    return 1 if problemi else 0


if __name__ == "__main__":
    sys.exit(main())
