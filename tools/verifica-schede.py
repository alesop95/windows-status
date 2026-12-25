# -*- coding: utf-8 -*-
"""
Misura lo stato delle schede di `.claude/context/` rispetto al codice che dichiarano di coprire.

## Perché esiste

La skill `sync-context` confronta il `last-verified-commit` di ogni scheda con i file elencati nei
suoi `covers-paths`, e segnala la scheda come superata se uno di quei file è cambiato dopo. È un
buon confronto, ma ha cecità che lo fanno rispondere "aggiornata" proprio quando non lo è. In un
progetto istanziato, il 2026-10-05, ne sono state misurate tre:

- **Un percorso coperto che non esiste.** `git diff` su un file inesistente non restituisce niente,
  quindi la scheda risulta aggiornata per costruzione: un sensore staccato che segna verde. Erano
  quattro, su file rimossi o scritti sbagliati fin dalla prima stesura.
- **Una scheda con `covers-paths` ma senza ancora.** Il confronto non ha da dove partire, quindi la
  scheda non viene guardata affatto. Erano tre, scritte a giugno e mai più confrontate.
- **Un'ancora segnaposto o inesistente.** Due schede portavano ancora `PENDING-FIRST-COMMIT`, il
  valore delle schede nate prima del primo commit, tre mesi dopo il primo commit.

Questo strumento fa fallire rumorosamente quelle tre condizioni, invece di lasciarle passare come
aree senza cambiamenti. Non vede la quarta cecità dichiarata nella skill, cioè una scheda ancorata
quando già divergeva dal codice: quella la trova soltanto un confronto per contenuto, e nessuno
strumento lo sostituisce.

Il 2026-12-22 un audit su quarantadue progetti ha trovato altri silenzi dello stesso genere, e
ciascuno è diventato un difetto: un progetto con ventidue schede e nessun frontmatter di
riconciliazione rispondeva «nessun difetto»; una chiave `last-verified:` al posto di
`last-verified-commit:` passava come canonica; `index.md` era diventato un diario di tremila righe
con la fotografia dello stato alla riga 2813; la tabella delle schede di `index.md` dichiarava un
commit diverso da quello dei frontmatter; i diagrammi non erano confrontati con niente.

## Che cosa riporta

**Difetti**, che fanno uscire con codice 1:

- ancora mancante, ancora che non è un commit del repository, percorso coperto inesistente;
- una scheda strutturale (STACK, deployment, dev-testing, design-and-security, current-work,
  roadmap) senza `covers-paths` nel frontmatter;
- una chiave non canonica, `last-verified:` senza `last-verified-commit:`; quando il valore è un
  hash, `--migra` rinomina la chiave;
- schede presenti e nessuna con `covers-paths` non vuoto;
- la forma di `.claude/memory/index.md`: la prima sezione di livello 2 non è una sezione del
  modello (Stato, Stato di verifica delle schede, Punto di ripresa) o arriva dopo la riga 40,
  più di 3 intestazioni datate, più di 400 righe;
- la tabella generata fra i marcatori di `index.md` non corrisponde ai frontmatter;
- con l'indice dei diagrammi presente, un sorgente di diagramma non indicizzato o un sorgente
  indicizzato che non esiste; le voci dell'indice si confrontano come schede.

Le esenzioni stanno in `tools/schede-narrative.txt`, versionato: uno schema glob per riga,
relativo a `.claude/context/`, per i documenti narrativi che non descrivono codice. Un'esenzione
è una scelta scritta e non un silenzio.

**Informazione**, che non fa fallire: le schede superate, cioè con file coperti cambiati dopo
l'ancora (la procedura è `sync-context`, e con `--rigoroso` fanno fallire), le schede da popolare,
i documenti senza frontmatter e non dichiarati narrativi, la tabella non ancora generata, i
diagrammi senza indice.

## Modalità

`--stage` è il rigore mirato al commit: fallisce se un file in stage ricade nei `covers-paths` di
una scheda che non è anch'essa in stage, a meno che la voce di `progress.md` in stage nomini la
scheda con «nessun cambio». Non si accende `--rigoroso` ovunque, perché bloccherebbe l'arretrato
di tutti i progetti in un colpo. `--tabella` scrive la tabella delle schede fra i marcatori di
`index.md` passando da `rigenera_sicuro`; la prima volta, senza marcatori, sostituisce la tabella
sotto la sezione delle schede e si ferma se toglierebbe righe scritte a mano, che `--forza`
archivia e sostituisce. `--consegna FILE` scrive il contenuto di una consegna per
`consegne-progetto.py deposita`, con l'arretrato da smaltire a lotti con `sync-context`.

## Uso

    python tools/verifica-schede.py
    python tools/verifica-schede.py --rigoroso
    python tools/verifica-schede.py --stage
    python tools/verifica-schede.py --migra
    python tools/verifica-schede.py --tabella [--forza]
    python tools/verifica-schede.py --consegna _notes/consegna-schede.json
    python tools/verifica-schede.py --self-test
"""
import argparse
import fnmatch
import glob
import io
import json
import os
import re
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

STRUTTURALI = {"STACK.md", "deployment.md", "dev-testing.md", "design-and-security.md",
               "current-work.md", "roadmap.md"}
CONTESTO = ".claude/context/"
NARRATIVE = "tools/schede-narrative.txt"
INDICE = ".claude/memory/index.md"
INDICE_DIAGRAMMI = ".claude/context/diagrams/indice.json"
SORGENTI_DIAGRAMMA = (".mmd", ".drawio", ".puml", ".dot")
INIZIO = "<!-- verifica-schede:tabella:inizio -->"
FINE = "<!-- verifica-schede:tabella:fine -->"
# Le sezioni del modello, eventualmente con una data o una qualificazione: «Stato», «Stato al
# 2026-12-22», «Stato del progetto», «Stato di verifica delle schede» e il nome precedente
# «Stato delle schede», «Punto di ripresa».
# Un titolo che comincia soltanto con le stesse lettere, come «Statoxyz» o «Stato delle fasi»,
# non è la fotografia del modello.
SEZIONE_MODELLO = re.compile(r"^(?:Stato(?:\s+(?:al|del|corrente|attuale|(?:di verifica )?delle schede)\b.*|\s+\d.*|\s*[-:(].*)?"
                             r"|Punto di ripresa\b.*)$")
PRIMA_SEZIONE_ENTRO = 40
MAX_DATATE = 3
MAX_RIGHE_INDICE = 400
MESI = "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre"
DATA = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{4}\b|\b\d{1,2} (?:%s) \d{4}\b" % MESI, re.IGNORECASE)
HASH = re.compile(r"^[0-9a-f]{7,40}$")


def leggi_frontmatter(testo):
    """Ritorna (covers_paths, ancora) dal frontmatter, oppure None se il file non ne ha uno."""
    testo = testo.lstrip("﻿")
    if not testo.startswith("---"):
        return None
    parti = testo.split("---", 2)
    if len(parti) < 3:
        return None
    fm = parti[1]
    # Una scheda può avere sia `last-verified:` (una data, con nota) sia `last-verified-commit:`:
    # l'ancora è il commit quando c'è, e la data vale solo dove manca.
    ancora = (re.search(r"^last-verified-commit:[ \t]*(\S+)", fm, re.MULTILINE)
              or re.search(r"^last-verified:[ \t]*(\S+)", fm, re.MULTILINE))
    percorsi = None
    in_linea = re.search(r"^covers-paths:\s*\[(.*?)\]", fm, re.MULTILINE | re.DOTALL)
    if in_linea:
        percorsi = [p.strip().strip("\"'") for p in in_linea.group(1).split(",") if p.strip()]
    else:
        blocco = re.search(r"^covers-paths:\s*\n((?:[ \t]+-[^\n]*\n?)+)", fm, re.MULTILINE)
        if blocco:
            percorsi = [r.strip()[1:].strip().strip("\"'") for r in blocco.group(1).splitlines() if r.strip()]
        elif re.search(r"^covers-paths:", fm, re.MULTILINE):
            percorsi = []
    return percorsi, (ancora.group(1) if ancora else None)


def chiavi_frontmatter(testo):
    """Le chiavi di primo livello del frontmatter, oppure None se il file non ne ha uno."""
    testo = testo.lstrip("﻿")
    if not testo.startswith("---"):
        return None
    parti = testo.split("---", 2)
    if len(parti) < 3:
        return None
    return {m.group(1) for m in re.finditer(r"^([A-Za-z][\w-]*)[ \t]*:", parti[1], re.MULTILINE)}


def chiave_non_canonica(testo):
    """Il valore di `last-verified:` quando sta al posto di `last-verified-commit:`, altrimenti None."""
    chiavi = chiavi_frontmatter(testo)
    if not chiavi or "last-verified" not in chiavi or "last-verified-commit" in chiavi:
        return None
    m = re.search(r"^last-verified:[ \t]*(\S*)", testo.lstrip("﻿").split("---", 2)[1], re.MULTILINE)
    return m.group(1) if m else ""


def migra_testo(testo):
    """Rinomina `last-verified: <hash>` in `last-verified-commit: <hash>`; con una data non tocca niente."""
    valore = chiave_non_canonica(testo)
    if valore is None or not HASH.match(valore):
        return testo
    return re.sub(r"(?m)^last-verified:([ \t]*%s)" % re.escape(valore), r"last-verified-commit:\1", testo, count=1)


def classifica(nome, percorsi, ancora, esiste, commit_valido, cambiati):
    """
    Classifica una scheda. `esiste`, `commit_valido` e `cambiati` sono funzioni passate dal
    chiamante, così che la logica si possa provare senza un repository.
    Ritorna (difetti, superati): una lista di stringhe e una lista di file cambiati.
    """
    difetti = []
    if percorsi is None:
        return difetti, []
    if not percorsi:
        return difetti, []
    if ancora is None:
        difetti.append(f"{nome}: ha `covers-paths` ma nessun `last-verified-commit`, quindi nessun confronto la guarda")
        return difetti, []
    if not commit_valido(ancora):
        difetti.append(f"{nome}: l'ancora `{ancora}` non è un commit antenato di HEAD (inesistente o fuori dalla storia del ramo)")
        return difetti, []
    if ancora == SEGNAPOSTO:
        return difetti, []
    for p in percorsi:
        if not esiste(p):
            difetti.append(f"{nome}: il percorso coperto `{p}` non corrisponde a nessun file")
    return difetti, cambiati(ancora, [p for p in percorsi if esiste(p)])


def esiste_su_disco(percorso):
    return bool(glob.glob(percorso, recursive=True)) or os.path.exists(percorso)


SEGNAPOSTO = "PENDING-FIRST-COMMIT"
ISTRUZIONE_DEL_MODELLO = re.compile(r"^>.*\bPopolare leggendo\b", re.MULTILINE)


def da_popolare(testo):
    """La scheda porta ancora la riga con cui il modello dice a chi la istanzia come riempirla."""
    return bool(ISTRUZIONE_DEL_MODELLO.search(testo))


def git(*argomenti):
    # Con core.quotepath acceso git stampa un percorso con byte non ASCII fra virgolette e in
    # ottale, `"src/pok\303\250.py"`, che nessun covers-path riconosce: il file sfuggirebbe al
    # rigore del commit senza una parola.
    return subprocess.run(["git", "-c", "core.quotepath=off", *argomenti], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def repository_senza_commit():
    return git("rev-parse", "--verify", "HEAD").returncode != 0


def ancora_valida(ancora, senza_commit):
    """Il segnaposto è legittimo solo finché il repository non ha commit: dopo è un'ancora dimenticata."""
    if ancora == SEGNAPOSTO:
        return senza_commit
    return git("merge-base", "--is-ancestor", ancora, "HEAD").returncode == 0


def e_un_commit(valore):
    return git("rev-parse", "--verify", "--quiet", valore + "^{commit}").returncode == 0


def commit_del_repository(ancora):
    return ancora_valida(ancora, repository_senza_commit())


# Con --albero l'ancora si confronta con i file su disco e non con HEAD, compresi i nuovi non
# ancora tracciati: una rilettura che precede i commit si dimensiona su ciò che entrerà, non su
# ciò che è già entrato (L-089 di un progetto istanziato, 2026-12-08: 10 schede superate contro HEAD,
# 46 contro l'albero).
ALBERO = False


def file_cambiati(ancora, percorsi):
    if not percorsi:
        return []
    if not ALBERO:
        r = git("diff", "--name-only", f"{ancora}..HEAD", "--", *percorsi)
        return [riga for riga in r.stdout.splitlines() if riga.strip()]
    cambiati = git("diff", "--name-only", ancora, "--", *percorsi).stdout.splitlines()
    nuovi = git("ls-files", "--others", "--exclude-standard", "--", *percorsi).stdout.splitlines()
    return sorted({riga for riga in cambiati + nuovi if riga.strip()})


def leggi_narrative(testo):
    return [r.strip() for r in testo.splitlines() if r.strip() and not r.strip().startswith("#")]


def narrativa(nome, schemi):
    return any(fnmatch.fnmatchcase(nome, s) for s in schemi)


def ha_percorsi(testo):
    fm = leggi_frontmatter(testo)
    return bool(fm and fm[0])


def corrisponde(percorso, schema):
    """Un file corrisponde a un covers-path: stesso file, file dentro la cartella, o glob con `**`."""
    schema = schema.strip()
    schema = schema[2:] if schema.startswith("./") else schema
    if not any(c in schema for c in "*?["):
        base = schema.rstrip("/")
        return percorso == base or percorso.startswith(base + "/")
    regola, i = "", 0
    while i < len(schema):
        if schema.startswith("**/", i):
            regola, i = regola + "(?:.*/)?", i + 3
        elif schema.startswith("**", i):
            regola, i = regola + ".*", i + 2
        elif schema[i] == "*":
            regola, i = regola + "[^/]*", i + 1
        elif schema[i] == "?":
            regola, i = regola + "[^/]", i + 1
        else:
            regola, i = regola + re.escape(schema[i]), i + 1
    return re.fullmatch(regola, percorso) is not None or re.match(regola + "/", percorso) is not None


def scoperti_dal_commit(in_stage, schede, assolte):
    """
    Il rigore mirato al commit. `schede` è una lista di (percorso della scheda, covers-paths),
    `assolte` l'insieme dei nomi di scheda che il work-log in stage dichiara verificati senza
    cambio. Ritorna le coppie (file, scheda) che il commit lascerebbe scoperte.
    """
    stage = set(in_stage)
    mancanti = []
    for scheda, percorsi in schede:
        relativo = scheda[len(CONTESTO):] if scheda.startswith(CONTESTO) else scheda
        if scheda in stage or relativo in assolte:
            continue
        for f in sorted(stage):
            if f != scheda and any(corrisponde(f, p) for p in percorsi):
                mancanti.append((f, scheda))
    return mancanti


def assolte_dal_worklog(diff, nomi):
    """
    I nomi di scheda, relativi a `.claude/context/`, che una riga aggiunta del work-log dichiara
    verificati con «nessun cambio». Il nome si riconosce come parola intera, così che
    `OLD-STACK.md` non assolva `STACK.md`; il solo nome del file basta quando nessun'altra
    scheda lo porta in un'altra cartella, altrimenti serve il percorso relativo.
    """
    aggiunte = [r[1:] for r in diff.splitlines()
                if r.startswith("+") and not r.startswith("+++") and "nessun cambio" in r.lower()]
    basi = {}
    for n in nomi:
        basi.setdefault(os.path.basename(n), []).append(n)
    assolte = set()
    for n in nomi:
        forme = [n] + ([os.path.basename(n)] if len(basi[os.path.basename(n)]) == 1 else [])
        regola = re.compile(r"(?<![\w./-])(?:\.claude/context/)?(?:%s)(?![\w-])" % "|".join(re.escape(x) for x in forme))
        if any(regola.search(r) for r in aggiunte):
            assolte.add(n)
    return assolte


def intestazioni(testo):
    """(numero di riga, livello, titolo) delle intestazioni fuori dai blocchi di codice."""
    dentro, uscita = False, []
    for n, riga in enumerate(testo.splitlines(), 1):
        if riga.lstrip().startswith("```"):
            dentro = not dentro
            continue
        m = None if dentro else re.match(r"^(#{1,6})\s+(.*?)\s*$", riga)
        if m:
            uscita.append((n, len(m.group(1)), m.group(2)))
    return uscita


def forma_indice(testo):
    """I difetti di forma di index.md: la fotografia in testa, niente diario, una misura contenuta."""
    difetti = []
    sezioni = [(n, t) for n, livello, t in intestazioni(testo) if livello == 2]
    if not sezioni:
        difetti.append("index.md non ha sezioni di livello 2: mancano Stato, Stato di verifica delle schede e Punto di ripresa del modello")
    else:
        n, titolo = sezioni[0]
        if not SEZIONE_MODELLO.match(titolo):
            difetti.append(f"index.md comincia con «{titolo[:70]}» alla riga {n} invece che con una sezione del modello (Stato, Punto di ripresa): la fotografia dello stato va in testa")
        elif n > PRIMA_SEZIONE_ENTRO:
            difetti.append(f"index.md apre la prima sezione alla riga {n}, oltre la riga {PRIMA_SEZIONE_ENTRO}")
    datate = [t for _n, livello, t in intestazioni(testo) if livello >= 2 and DATA.search(t)]
    if len(datate) > MAX_DATATE:
        difetti.append(f"index.md ha {len(datate)} intestazioni datate, al massimo {MAX_DATATE}: le voci datate stanno in progress.md")
    righe = len(testo.splitlines())
    if righe > MAX_RIGHE_INDICE:
        difetti.append(f"index.md ha {righe} righe, oltre il tetto di {MAX_RIGHE_INDICE}: è una fotografia, non un diario")
    return difetti


def tabella(righe_schede):
    """Il blocco generato: una riga per scheda, con l'ancora e il numero di covers-paths."""
    corpo = [INIZIO,
             "Generata da `verifica-schede.py --tabella` dai frontmatter; lo stato rispetto a HEAD lo dà `verifica-schede.py`.",
             "",
             "| Scheda | last-verified-commit | covers-paths |",
             "|---|---|---|"]
    for nome, ancora, percorsi in sorted(righe_schede):
        corpo.append(f"| {nome} | {ancora or 'assente'} | {len(percorsi)} |")
    corpo.append(FINE)
    return "\n".join(corpo)


def fine_riga(testo):
    """Il terminatore delle righe nuove: quello prevalente. Le righe esistenti tengono il proprio."""
    crlf = testo.count("\r\n")
    return "\r\n" if crlf > testo.count("\n") - crlf else "\n"


def con_tabella(testo, blocco, eol="\n"):
    """
    Il testo di index.md con il blocco al suo posto; None se non c'è dove metterlo. Lavora sul
    testo originale: le righe fuori dal blocco conservano il proprio terminatore, anche in un file
    con fine riga misti, e solo le righe scritte qui prendono `eol`.
    """
    blocco = blocco.replace("\n", eol)
    if INIZIO in testo and FINE in testo and testo.index(INIZIO) < testo.index(FINE):
        a, b = testo.index(INIZIO), testo.index(FINE) + len(FINE)
        return testo[:a] + blocco + testo[b:]
    righe = testo.split("\n")  # una riga CRLF tiene qui il proprio \r finale
    cr = eol[:-1]
    sezione = next((i for i, r in enumerate(righe)
                    if re.match(r"^##\s+Stato (di verifica )?delle schede", r)), None)
    if sezione is None:
        return None
    fine = next((i for i in range(sezione + 1, len(righe)) if righe[i].startswith("## ")), len(righe))
    tab = [i for i in range(sezione + 1, fine) if righe[i].lstrip().startswith("|")]
    if not tab:
        return "\n".join(righe[:sezione + 1] + [cr, blocco + cr] + righe[sezione + 1:])
    a, b = tab[0], tab[0]
    while b + 1 < fine and righe[b + 1].lstrip().startswith("|"):
        b += 1
    return "\n".join(righe[:a] + [blocco + cr] + righe[b + 1:])


def blocco_attuale(testo):
    if INIZIO in testo and FINE in testo and testo.index(INIZIO) < testo.index(FINE):
        return testo[testo.index(INIZIO):testo.index(FINE) + len(FINE)]
    return None


def importa_rigenera():
    for cartella in (os.path.dirname(os.path.abspath(__file__)), os.path.join(os.getcwd(), ".claude", "templates", "tools")):
        if os.path.isfile(os.path.join(cartella, "rigenera_sicuro.py")) and cartella not in sys.path:
            sys.path.insert(0, cartella)
    try:
        import rigenera_sicuro
        return rigenera_sicuro
    except ImportError:
        return None


def leggi(f):
    return io.open(f, encoding="utf-8", errors="replace").read()


def misura():
    """Percorre schede, diagrammi e indice dalla radice corrente; ritorna lo stato misurato."""
    esito = {"difetti": [], "superate": [], "vuote": [], "senza_fm": [], "migrabili": [],
             "riconciliabili": [], "esenti": 0, "con_frontmatter": 0, "non_applicabili": 0,
             "schede": 0, "con_percorsi": 0, "info": []}
    schemi = leggi_narrative(leggi(NARRATIVE)) if os.path.isfile(NARRATIVE) else []
    for f in sorted(glob.glob(".claude/context/**/*.md", recursive=True)):
        nome = os.path.relpath(f, ".claude/context").replace("\\", "/")
        testo = leggi(f)
        if narrativa(nome, schemi):
            # L'esenzione vale per i documenti che non dichiarano codice: uno schema largo non
            # deve spegnere una scheda vera, che con covers-paths si misura comunque.
            if not ha_percorsi(testo):
                esito["esenti"] += 1
                continue
            esito["info"].append(f"{nome}: dichiarata in {NARRATIVE} ma con `covers-paths`, quindi misurata come scheda")
        esito["schede"] += 1
        if da_popolare(testo):
            esito["vuote"].append(nome)
        valore = chiave_non_canonica(testo)
        if valore is not None:
            # Una data tutta cifre, come 20261222, ha la forma di un hash abbreviato: si migra
            # solo un valore che il repository risolve in un commit.
            migrabile = bool(HASH.match(valore)) and e_un_commit(valore)
            if migrabile:
                esito["migrabili"].append(f)
            esito["difetti"].append(f"{nome}: chiave non canonica `last-verified: {valore}` al posto di `last-verified-commit:`"
                                    + ("; `--migra` la rinomina" if migrabile else "; il valore non è un commit del repository, va ancorata a mano"))
        fm = leggi_frontmatter(testo)
        if fm is None or fm[0] is None:
            if "/" not in nome and nome in STRUTTURALI:
                esito["difetti"].append(f"{nome}: scheda strutturale senza frontmatter di riconciliazione (`covers-paths` e `last-verified-commit`)")
            elif valore is None:
                esito["senza_fm"].append(nome)
            continue
        esito["con_frontmatter"] += 1
        percorsi, ancora = fm
        esito["riconciliabili"].append((nome, ancora, percorsi))
        if not percorsi:
            esito["non_applicabili"] += 1
            continue
        esito["con_percorsi"] += 1
        d, cambiati = classifica(nome, percorsi, ancora, esiste_su_disco, commit_del_repository, file_cambiati)
        esito["difetti"] += d
        if cambiati:
            esito["superate"].append((nome, ancora, cambiati))
    # I diagrammi indicizzati con covers-paths guardano il codice come le schede, quindi contano
    # nell'aggregato: si misurano prima.
    misura_diagrammi(esito)
    if esito["schede"] and not esito["con_percorsi"]:
        esito["difetti"].append(f"{esito['schede']} schede e nessuna con `covers-paths` non vuoto: nessun confronto guarda il codice"
                                f" (i documenti narrativi si dichiarano in {NARRATIVE})")
    if os.path.isfile(INDICE):
        testo = leggi(INDICE)
        esito["difetti"] += [d for d in forma_indice(testo)]
        attuale = blocco_attuale(testo)
        if attuale is None:
            if esito["riconciliabili"]:
                esito["info"].append("la tabella delle schede di index.md non è generata: `--tabella` la porta fra marcatori")
        elif attuale.replace("\r\n", "\n") != tabella(esito["riconciliabili"]):
            esito["difetti"].append("la tabella delle schede di index.md non corrisponde ai frontmatter: `--tabella` la rigenera")
    return esito


def voci_diagrammi():
    """Le voci (sorgente, covers-paths, ancora) dell'indice dei diagrammi; None se non si legge.
    `covers-paths` deve essere una lista di stringhe: una stringa sola verrebbe percorsa carattere
    per carattere e produrrebbe un difetto per ogni lettera."""
    try:
        voci = json.loads(leggi(INDICE_DIAGRAMMI)).get("diagrammi", [])
        uscita = []
        for v in voci:
            percorsi = v.get("covers-paths") or []
            if not isinstance(percorsi, list) or not all(isinstance(p, str) for p in percorsi):
                return None
            uscita.append((str(v["sorgente"]), percorsi, v.get("last-verified-commit")))
        return uscita
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def misura_diagrammi(esito):
    sorgenti = sorted(os.path.relpath(f, ".claude/context").replace("\\", "/")
                      for est in SORGENTI_DIAGRAMMA
                      for f in glob.glob(".claude/context/diagrams/**/*" + est, recursive=True))
    if not os.path.isfile(INDICE_DIAGRAMMI):
        if sorgenti:
            esito["info"].append(f"{len(sorgenti)} diagrammi senza indice: {INDICE_DIAGRAMMI} li confronta con il codice come le schede")
        return
    voci = voci_diagrammi()
    if voci is None:
        esito["difetti"].append(f"{INDICE_DIAGRAMMI}: non si legge come {{\"diagrammi\": [{{\"sorgente\", \"covers-paths\": [...], \"last-verified-commit\"}}]}}")
        return
    indicizzati = {"diagrams/" + s for s, _p, _a in voci}
    for s in sorgenti:
        if s not in indicizzati:
            esito["difetti"].append(f"{s}: diagramma assente da {INDICE_DIAGRAMMI}")
    for s, percorsi, ancora in voci:
        nome = "diagrams/" + s
        if not os.path.isfile(os.path.join(".claude/context", nome)):
            esito["difetti"].append(f"{nome}: indicizzato in {INDICE_DIAGRAMMI} ma il file non esiste")
            continue
        if percorsi:
            esito["con_percorsi"] += 1
        d, cambiati = classifica(nome, percorsi, ancora, esiste_su_disco, commit_del_repository, file_cambiati)
        esito["difetti"] += d
        if cambiati:
            esito["superate"].append((nome, ancora, cambiati))


def controllo_stage():
    """Ritorna le righe di difetto del rigore mirato al commit."""
    in_stage = [r for r in git("diff", "--cached", "--name-only").stdout.splitlines() if r.strip()]
    if not in_stage:
        return []
    # Come nella misura, l'esenzione narrativa non toglie una scheda con covers-paths.
    schede = []
    for f in sorted(glob.glob(".claude/context/**/*.md", recursive=True)):
        nome = os.path.relpath(f, ".claude/context").replace("\\", "/")
        fm = leggi_frontmatter(leggi(f))
        if fm is None or not fm[0]:
            continue
        schede.append((CONTESTO + nome, fm[0]))
    # Anche un diagramma indicizzato copre del codice: il suo sorgente va aggiornato o assolto.
    if os.path.isfile(INDICE_DIAGRAMMI):
        schede += [(CONTESTO + "diagrams/" + s, p) for s, p, _a in (voci_diagrammi() or []) if p]
    diff = git("diff", "--cached", "--", ".claude/memory/progress.md").stdout
    assolte = assolte_dal_worklog(diff, {s[len(CONTESTO):] for s, _p in schede})
    return [f"{f}: in stage e coperto da {s}, che non è in stage; aggiornarla con `sync-context`, "
            f"oppure scrivere nel work-log «{s[len(CONTESTO):]}: verificata, nessun cambio»"
            for f, s in scoperti_dal_commit(in_stage, schede, assolte)]


def migra(file):
    """Rinomina la chiave nei file indicati, conservando i byte e i fine riga; ritorna i file cambiati."""
    cambiati = []
    for f in file:
        dati = open(f, "rb").read()
        try:
            testo = dati.decode("utf-8")
        except UnicodeDecodeError:
            # La misura legge con sostituzione, la scrittura no: riscrivere un file non UTF-8
            # ne altererebbe i byte, quindi si salta e si dice.
            print(f"  {f}: non è UTF-8 valido, chiave non migrata; va corretta a mano")
            continue
        nuovo = migra_testo(testo)
        if nuovo != testo:
            open(f, "wb").write(nuovo.encode("utf-8"))
            cambiati.append(f)
    return cambiati


def scrivi_tabella(esito, forza):
    if not os.path.isfile(INDICE):
        print(f"{INDICE} non esiste: nessuna tabella da scrivere")
        return 2
    rs = importa_rigenera()
    if rs is None:
        print("rigenera_sicuro.py non trovato accanto allo strumento né in .claude/templates/tools: nessun file scritto")
        return 2
    dati = open(INDICE, "rb").read()
    try:
        testo = dati.decode("utf-8")
    except UnicodeDecodeError:
        print(f"{INDICE} non è UTF-8 valido: nessuna tabella scritta")
        return 2
    base = testo.replace("\r\n", "\n")
    nuovo = con_tabella(testo, tabella(esito["riconciliabili"]), fine_riga(testo))
    if nuovo is None:
        print(f"{INDICE} non ha la sezione «## Stato di verifica delle schede» né i marcatori: aggiungere\n  {INIZIO}\n  {FINE}")
        return 1
    # Fra i marcatori il blocco è generato; la prima volta la tabella era scritta a mano, quindi
    # ogni sua riga è strutturale e la sostituzione si ferma finché non la si conferma.
    schema = r"^#{1,6} " if blocco_attuale(base) is not None else r"^#{1,6} |^\s*\|"
    archivio = os.path.join(os.getcwd(), "_notes", "archivio", "rigenerazioni")
    return rs.scrivi(os.path.abspath(INDICE), nuovo, schema=schema, forza=forza, archivio=archivio)


def contenuto_consegna(esito):
    """Il contenuto per `consegne-progetto.py deposita`, oppure None se non c'è arretrato."""
    file = {CONTESTO + n for n, _a, _c in esito["superate"]}
    for d in esito["difetti"]:
        prefisso = d.split(":", 1)[0]
        file |= {f for f in (CONTESTO + prefisso, prefisso) if os.path.isfile(f)}
    # Tre difetti non nominano un file, e senza questi rami un progetto che ha soltanto quelli
    # uscirebbe con 1 e nessuna consegna: la forma e la tabella di index.md, e l'aggregato.
    forma = [d for d in esito["difetti"] if d.startswith("index.md") or d.startswith("la tabella delle schede")]
    if forma and os.path.isfile(INDICE):
        file.add(INDICE)
    aggregato = any("nessuna con `covers-paths` non vuoto" in d for d in esito["difetti"])
    if aggregato:
        file |= {CONTESTO + n for n in esito["senza_fm"]} | {CONTESTO + n for n, _a, _p in esito["riconciliabili"]}
    if esito["difetti"] and not file and os.path.isfile(INDICE):
        file.add(INDICE)
    file = sorted(f for f in file if os.path.isfile(f))
    if not file:
        return None
    passi = ["Lanciare `python tools/verifica-schede.py` e leggere difetti e schede superate prima di toccarle."]
    if esito["migrabili"]:
        passi.append("Rinominare le chiavi non canoniche con `python tools/verifica-schede.py --migra` e rileggere il diff.")
    if aggregato:
        passi.append(f"Dare `covers-paths` e `last-verified-commit` alle schede che descrivono codice, e dichiarare in {NARRATIVE} i documenti narrativi.")
    if any(f.startswith(".claude/context/") for f in file):
        passi.append("Smaltire l'arretrato con la skill sync-context a lotti, poche schede per giro, una voce di work-log per lotto.")
    if forma:
        passi.append("Riscrivere la testa di .claude/memory/index.md dal modello (Stato, Stato di verifica delle schede, Punto di ripresa) e togliere le voci datate già presenti in progress.md.")
    passi.append("Generare la tabella delle schede con `python tools/verifica-schede.py --tabella` e riconciliare questa consegna.")
    return {"chiave": "verifica-schede:arretrato",
            "titolo": "Arretrato delle schede e della memoria da smaltire",
            "sintesi": f"verifica-schede misura {len(esito['difetti'])} difetti e {len(esito['superate'])} schede superate; "
                       "i difetti fanno fallire verifica-schede, che chiudi esegue, e l'arretrato si smaltisce a lotti.",
            "file": file, "prossimi_passi": passi}


def self_test():
    casi = []

    def prova(nome, ok, dettaglio=""):
        casi.append((nome, bool(ok), dettaglio))

    fm = leggi_frontmatter('---\ncovers-paths: ["a.ts", "b.ts"]\nlast-verified-commit: abc\n---\n')
    prova("legge una lista in linea e l'ancora", fm == (["a.ts", "b.ts"], "abc"), str(fm))
    fm = leggi_frontmatter("---\ncovers-paths:\n  - a.ts\n  - b.ts\nlast-verified-commit: abc\n---\n")
    prova("legge una lista a righe", fm == (["a.ts", "b.ts"], "abc"), str(fm))
    fm = leggi_frontmatter("---\ncovers-paths: []\n---\n")
    prova("una lista vuota non è assenza di lista", fm == ([], None), str(fm))
    prova("un file senza frontmatter non è una scheda", leggi_frontmatter("# titolo\n") is None)
    fm = leggi_frontmatter("---\ncovers-paths: [a.ts]\nlast-verified: 2026-06-24 (nota)\nlast-verified-commit: abc\n---\n")
    prova("con data e commit vale il commit, non la data", fm == (["a.ts"], "abc"), str(fm))

    def tutto(p):
        return True

    def niente_cambiato(a, ps):
        return []

    def valido(a):
        return a == "abc"

    d, s = classifica("x", ["a.ts"], None, tutto, valido, niente_cambiato)
    prova("percorsi senza ancora sono un difetto", len(d) == 1 and "nessun" in d[0], str(d))
    d, s = classifica("x", ["a.ts"], "PENDING-FIRST-COMMIT", tutto, valido, niente_cambiato)
    prova("un'ancora segnaposto è un difetto", len(d) == 1 and "non è un commit" in d[0], str(d))
    d, s = classifica("x", ["a.ts", "sparito.ts"], "abc", lambda p: p != "sparito.ts", valido, niente_cambiato)
    prova("un percorso inesistente è un difetto, non un'area ferma", len(d) == 1 and "sparito.ts" in d[0], str(d))
    d, s = classifica("x", ["a.ts"], "abc", tutto, valido, lambda a, ps: ["a.ts"])
    prova("un file cambiato rende la scheda superata, non difettosa", d == [] and s == ["a.ts"], str((d, s)))
    prova("il segnaposto è valido in un repository senza commit", ancora_valida(SEGNAPOSTO, True))
    prova("il segnaposto è un difetto in un repository con commit", not ancora_valida(SEGNAPOSTO, False))
    d, s = classifica("x", [], None, tutto, valido, niente_cambiato)
    prova("covers-paths vuoto: non applicabile, nessun difetto", d == [] and s == [], str((d, s)))
    chiamati = []
    classifica("x", ["a.ts", "sparito.ts"], "abc", lambda p: p != "sparito.ts", valido,
               lambda a, ps: chiamati.append(ps) or [])
    prova("il confronto riceve solo i percorsi esistenti", chiamati == [["a.ts"]], str(chiamati))

    prova("la riga di istruzione del modello segna la scheda da popolare",
          da_popolare("---\n---\n# Stack\n\n> Documento di recupero. Popolare leggendo il codice.\n"))
    prova("la stessa frase in prosa, fuori dalla citazione, non la segna",
          not da_popolare("# Stack\n\nLa scheda si doveva Popolare leggendo il codice, ed e' stato fatto.\n"))

    # Chiavi non canoniche e migrazione: la mutazione è la chiave sbagliata, che prima passava.
    vecchia = "---\nlast-verified: fd4c865\n---\n# Stack\n"
    prova("`last-verified:` senza commit è non canonica", chiave_non_canonica(vecchia) == "fd4c865")
    prova("`last-verified:` accanto al commit è ammessa",
          chiave_non_canonica("---\nlast-verified: 2026-06-24\nlast-verified-commit: abc\n---\n") is None)
    migrato = migra_testo(vecchia)
    prova("la migrazione rinomina la chiave e conserva il resto",
          migrato == "---\nlast-verified-commit: fd4c865\n---\n# Stack\n", repr(migrato))
    prova("la migrazione è idempotente", migra_testo(migrato) == migrato)
    prova("una data non si migra", migra_testo("---\nlast-verified: 2026-06-24\n---\n") == "---\nlast-verified: 2026-06-24\n---\n")
    prova("le esenzioni narrative leggono schemi e commenti",
          narrativa("refactor-03.md", leggi_narrative("# documenti narrativi\nrefactor-*.md\n")))

    # Forma di index.md: il modello passa, il diario no.
    modello = "# Snapshot\n\n## Stato\n\n```\nData snapshot: 2026-12-22\n```\n\n## Stato di verifica delle schede\n\n## Punto di ripresa\n"
    prova("il modello di index.md non ha difetti di forma", forma_indice(modello) == [], str(forma_indice(modello)))
    diario = "# Snapshot\n\n" + "".join(f"## 1{i}/12/2026 - voce\n\ntesto\n\n" for i in range(4)) + modello
    d = forma_indice(diario)
    prova("un diario in testa è un difetto di apertura e di voci datate",
          any("comincia con" in x for x in d) and any("intestazioni datate" in x for x in d), str(d))
    prova("una data a parole conta come intestazione datata",
          "intestazioni datate" in " ".join(forma_indice(modello + "".join(f"## Revisione del {i} dicembre 2026\n" for i in range(1, 5)))))
    prova("oltre il tetto di righe è un difetto",
          any("tetto" in x for x in forma_indice(modello + "riga\n" * MAX_RIGHE_INDICE)))
    prova("un'intestazione dentro un blocco di codice non conta",
          forma_indice("## Stato\n```\n## 01/12/2026\n## 02/12/2026\n## 03/12/2026\n## 04/12/2026\n```\n") == [])

    # Tabella fra marcatori: la prima volta sostituisce la tabella a mano, poi è idempotente.
    righe = [("STACK.md", "abc1234", ["src/**"]), ("roadmap.md", None, [])]
    vecchio = "## Stato\n\n## Stato di verifica delle schede\n\nNota.\n\n| Scheda | x |\n|---|---|\n| STACK.md | 7bf003a |\n\n## Punto di ripresa\n"
    primo = con_tabella(vecchio, tabella(righe))
    prova("la prima generazione sostituisce la tabella e conserva la nota",
          primo is not None and "Nota." in primo and "7bf003a" not in primo and "| STACK.md | abc1234 | 1 |" in primo, repr(primo))
    prova("la seconda generazione non cambia niente", con_tabella(primo, tabella(righe)) == primo)
    prova("senza sezione né marcatori non scrive", con_tabella("## Stato\n", tabella(righe)) is None)

    # Rigore mirato al commit.
    schede = [(".claude/context/STACK.md", ["src/**", "package.json"])]
    prova("un file coperto in stage senza la sua scheda è scoperto",
          scoperti_dal_commit(["src/a/b.ts"], schede, set()) == [("src/a/b.ts", ".claude/context/STACK.md")])
    prova("la scheda in stage copre il commit", scoperti_dal_commit(["src/a.ts", ".claude/context/STACK.md"], schede, set()) == [])
    prova("il work-log con «nessun cambio» assolve la scheda",
          assolte_dal_worklog("+++ b/progress.md\n+STACK.md: verificata, nessun cambio\n", {"STACK.md"}) == {"STACK.md"})
    prova("un file non coperto non chiede niente", scoperti_dal_commit(["docs/x.md"], schede, set()) == [])
    prova("una cartella senza glob copre i file che contiene", corrisponde("tools/x.py", "tools") and not corrisponde("toolsx/y", "tools"))
    prova("«OLD-STACK.md» nel work-log non assolve STACK.md",
          assolte_dal_worklog("+OLD-STACK.md: verificata, nessun cambio\n", {"STACK.md", "OLD-STACK.md"}) == {"OLD-STACK.md"})
    prova("con due schede omonime serve il percorso relativo",
          assolte_dal_worklog("+STACK.md: verificata, nessun cambio\n", {"STACK.md", "web/STACK.md"}) == {"STACK.md"}
          and assolte_dal_worklog("+.claude/context/web/STACK.md: nessun cambio\n", {"STACK.md", "web/STACK.md"}) == {"web/STACK.md"})
    prova("la scheda in una sottocartella si assolve per nome relativo",
          scoperti_dal_commit(["src/a.ts"], [(CONTESTO + "web/STACK.md", ["src/**"])], {"web/STACK.md"}) == [])

    # Titolo della prima sezione: il modello con una data passa, un prefisso uguale no.
    for titolo in ("Stato", "Stato al 2026-12-22", "Stato del progetto", "Stato 2026-12-22", "Stato delle schede", "Punto di ripresa"):
        prova(f"«{titolo}» apre index.md come il modello", forma_indice(f"## {titolo}\n") == [], str(forma_indice(f"## {titolo}\n")))
    for titolo in ("Statoxyz", "Stato delle fasi", "Le date che non si spostano"):
        prova(f"«{titolo}» non apre index.md come il modello", any("comincia con" in x for x in forma_indice(f"## {titolo}\n")))

    # Fine riga misti: le righe fuori dalla tabella tengono il proprio terminatore.
    misto = "## Stato\n\r\n## Stato di verifica delle schede\n\n| a |\n|---|\n\n## Punto di ripresa\r\nfine\n"
    nuovo = con_tabella(misto, tabella(righe), fine_riga(misto))
    prova("con fine riga misti cambiano solo le righe della tabella",
          nuovo is not None and nuovo.startswith("## Stato\n\r\n## Stato di verifica delle schede\n\n" + INIZIO + "\n")
          and nuovo.endswith(FINE + "\n\n## Punto di ripresa\r\nfine\n"), repr(nuovo))
    tutto_crlf = vecchio.replace("\n", "\r\n")
    nuovo = con_tabella(tutto_crlf, tabella(righe), fine_riga(tutto_crlf))
    prova("un file tutto CRLF resta tutto CRLF", nuovo is not None and "\n" not in nuovo.replace("\r\n", ""), repr(nuovo))
    prova("e rigenerato non cambia", con_tabella(nuovo, tabella(righe), fine_riga(nuovo)) == nuovo)

    # --albero: un file cambiato su disco e uno nuovo non tracciato superano l'ancora, contro HEAD no.
    global ALBERO
    import tempfile
    prima, salvato = os.getcwd(), ALBERO
    with tempfile.TemporaryDirectory(prefix="schede-albero-") as cartella:
        try:
            os.chdir(cartella)
            for a in (("init", "-q", "-b", "main"), ("config", "user.name", "prova"), ("config", "user.email", "prova@example.invalid")):
                git(*a)
            os.makedirs("src")
            with open("src/a.py", "w", encoding="utf-8") as f:
                f.write("uno\n")
            git("add", "-A")
            git("commit", "-q", "-m", "base")
            ancora = git("rev-parse", "HEAD").stdout.strip()
            with open("src/a.py", "w", encoding="utf-8") as f:
                f.write("due\n")
            with open("src/b.py", "w", encoding="utf-8") as f:
                f.write("nuovo\n")
            ALBERO = False
            contro_head = file_cambiati(ancora, ["src"])
            ALBERO = True
            contro_albero = file_cambiati(ancora, ["src"])
        finally:
            ALBERO = salvato
            os.chdir(prima)
    prova("contro HEAD le modifiche non committate non contano", contro_head == [], str(contro_head))
    prova("con --albero contano il file cambiato e quello nuovo", contro_albero == ["src/a.py", "src/b.py"], str(contro_albero))

    falliti = sum(0 if ok else 1 for _, ok, _ in casi)
    for nome, ok, dettaglio in casi:
        print(f"  {nome.ljust(62)}  {'ok' if ok else 'FALLITO'}{('  ' + dettaglio[:120]) if not ok else ''}")
    print(f"\n{len(casi)} prove, {falliti} fallite.")
    return 1 if falliti else 0


def main():
    parser = argparse.ArgumentParser(description="Verifica copertura e ancore delle schede di contesto")
    parser.add_argument("--radice", help="radice del progetto da controllare; altrimenti il repository corrente")
    parser.add_argument("--rigoroso", action="store_true", help="anche le schede superate e da popolare fanno fallire")
    parser.add_argument("--stage", action="store_true", help="fallisce se un file in stage è coperto da una scheda non in stage")
    parser.add_argument("--migra", action="store_true", help="rinomina `last-verified: <hash>` in `last-verified-commit:`")
    parser.add_argument("--tabella", action="store_true", help="scrive la tabella delle schede fra i marcatori di index.md")
    parser.add_argument("--forza", action="store_true", help="con --tabella, sostituisce anche una tabella scritta a mano")
    parser.add_argument("--consegna", metavar="FILE", help="scrive il contenuto di una consegna con l'arretrato")
    parser.add_argument("--albero", action="store_true",
                        help="confronta l'ancora con i file su disco, nuovi compresi, invece che con HEAD: per la rilettura prima dei commit")
    parser.add_argument("--self-test", "--autotest", dest="self_test", action="store_true")
    args = parser.parse_args()
    global ALBERO
    ALBERO = args.albero
    if args.self_test:
        return self_test()
    radice = args.radice or os.getcwd()
    repo = subprocess.run(["git", "-C", radice, "rev-parse", "--show-toplevel"], capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    if repo.returncode:
        print("radice non verificabile: non è un repository git")
        return 2
    consegna = os.path.abspath(args.consegna) if args.consegna else None
    os.chdir(repo.stdout.strip())
    if args.stage:
        difetti = controllo_stage()
        print(f"rigore mirato al commit: {len(difetti)} file in stage coperti da schede non aggiornate")
        for d in difetti:
            print(f"  {d}")
        return 1 if difetti else 0
    esito = misura()
    if args.migra:
        cambiati = migra(esito["migrabili"])
        print(f"chiavi migrate a `last-verified-commit:`: {len(cambiati)}")
        for f in cambiati:
            print(f"  {f}")
        esito = misura()
    if args.tabella:
        codice = scrivi_tabella(esito, args.forza)
        if codice:
            return codice
        esito = misura()
    if consegna:
        contenuto = contenuto_consegna(esito)
        if contenuto is None and esito["difetti"]:
            print("difetti presenti ma nessun file da citare nella consegna: consegna non scritta, leggere i difetti qui sotto")
        elif contenuto is None:
            print("nessun arretrato: nessuna consegna da scrivere")
        else:
            with open(consegna, "w", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(contenuto, ensure_ascii=False, indent=2) + "\n")
            print(f"consegna scritta in {consegna}: depositarla con consegne-progetto.py deposita --file")
    difetti, superate, vuote = esito["difetti"], esito["superate"], esito["vuote"]
    print(f"schede con covers-paths: {esito['con_frontmatter']}, di cui non applicabili (lista vuota): {esito['non_applicabili']}"
          + (f"; narrative esenti: {esito['esenti']}" if esito["esenti"] else ""))
    print(f"superate rispetto all'ancora{', contando i file su disco' if ALBERO else ''}: {len(superate)}")
    for nome, ancora, cambiati in superate:
        print(f"  {nome} ({ancora[:9]}): {', '.join(cambiati[:6])}{' ...' if len(cambiati) > 6 else ''}")
    if vuote:
        print(f"da popolare, con la riga di istruzione del modello ancora presente: {len(vuote)}")
        for nome in vuote:
            print(f"  {nome}")
    if esito["senza_fm"]:
        print(f"senza frontmatter e non dichiarate in {NARRATIVE}: {len(esito['senza_fm'])}")
        for nome in esito["senza_fm"]:
            print(f"  {nome}")
    for riga in esito["info"]:
        print(riga)
    print(f"difetti: {len(difetti)}")
    for d in difetti:
        print(f"  {d}")
    if difetti or (args.rigoroso and (superate or vuote)):
        return 1
    print("nessun difetto" + ("" if superate else ", nessuna scheda superata"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
