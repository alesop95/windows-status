#!/usr/bin/env python3
"""Legami fra filoni, pacchetti, skill e regole, e controllo dei collegamenti fra i documenti.

Perché esiste. Il 2026-11-17 il vault del template, aperto in Obsidian, mostrava un grafo con
pochi archi: i documenti citano gli altri file fra apici inversi, come codice, e un arco nasce
soltanto da un collegamento Markdown vero. Il 2026-12-22 l'audit ha contato 7 archi fra i
documenti di `docs/` contro 87 riferimenti fra apici convertibili, quattro righe dell'indice
dei filoni con un settore che il catalogo non ha, tre documenti che nessun indice raggiungeva,
e un'osservazione già registrata nel README di un pacchetto che l'indice dei filoni dava ancora
aperta. Un rimando scritto in un posto solo è a senso unico: qui i legami si dichiarano una
volta, in `docs/filoni.json`, e si scrivono come collegamenti in tutti i posti che li mostrano.

Che cosa fa.
    --scrivi   rigenera da docs/filoni.json la tabella di docs/FILONI.md e il blocco «Legami»
               in coda a ogni documento di filone, fra marcatori; se c'è la cartella del vault
               scrive anche le note di `_vault/_legami/`, ignorate da git, con collegamenti
               nella forma di Obsidian, e la nota delle mappe HTML. Passa da rigenera_sicuro,
               che archivia la versione precedente, e si ferma se la tabella contiene una riga
               scritta a mano che il file dei dati non ha.
    --check    collegamenti Markdown rotti, risolti rispetto al repository e non al vault perché
               un `../.claude/...` è valido su GitHub; documenti di `docs/` che nessun indice
               raggiunge; collegamenti nella forma di Obsidian (doppie quadre) in un file
               tracciato, che GitHub e Codex non leggono come collegamenti. Dove c'è
               docs/filoni.json anche: settori fuori dal catalogo, pacchetti, skill, regole e
               strumenti che non esistono, documenti di filone senza rimando all'indice, tabella
               e blocchi non allineati ai dati. Con --avviso stampa e esce con 0.
    --grafo    misura nodi, archi e orfani del grafo dei documenti di `docs/`, e i riferimenti
               fra apici inversi che si potrebbero convertire in collegamenti.

La parte che non dipende da docs/filoni.json, cioè collegamenti rotti, orfani e doppie quadre,
vale in ogni progetto; quella sui filoni solo dove il file c'è, cioè nel template. In un progetto
le copie dei modelli sotto .claude/templates non si controllano per i collegamenti: puntano anche
a documenti che esistono solo nel template, e si correggono là.

Uso:
    python .claude/templates/tools/legami-filoni.py --scrivi [--radice .] [--forza]
    python .claude/templates/tools/legami-filoni.py --check [--radice .] [--avviso]
    python .claude/templates/tools/legami-filoni.py --grafo [--radice .]
    python .claude/templates/tools/legami-filoni.py --autotest
"""

from __future__ import annotations

import argparse
import ast
import fnmatch
import importlib.util
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

DATI = "docs/filoni.json"
INDICE = "docs/FILONI.md"
CATALOGO = ".claude/templates/PACKAGES.md"
VAULT = "_vault"  # il nome di prima; quello di difetto e' _vault-<nome del progetto> (2026-12-23)


def cartella_vault(radice: Path) -> str:
    """La cartella del vault, scelta da vault-progetto.py quando lo strumento e' raggiungibile, cosi' i
    due strumenti scelgono sempre la stessa (/code-review del 2026-12-23); altrimenti il nome nuovo o
    la vecchia _vault con .obsidian."""
    m = modulo_vault_progetto()
    if m is not None:
        return m.cartella_vault(Path(radice))
    r = Path(radice)
    nuovo = "_vault-" + r.resolve().name
    return VAULT if not (r / nuovo).is_dir() and (r / VAULT / ".obsidian").is_dir() else nuovo


def modulo_vault_progetto():
    """vault-progetto.py come modulo, se raggiungibile da qui."""
    for p in (Path(__file__).resolve().parents[1] / "vault-di-progetto/tools/vault-progetto.py",
              Path(__file__).resolve().parent / "vault-progetto.py"):
        if p.is_file():
            spec = importlib.util.spec_from_file_location("vault_progetto_per_legami", p)
            m = importlib.util.module_from_spec(spec)
            try:
                spec.loader.exec_module(m)
            except Exception:
                return None
            return m
    return None


CARTELLA_LEGAMI = "_legami"
# Le cartelle del vault e ciò a cui puntano: le stesse di COLLEGAMENTI in vault-progetto.py,
# che la prova di questo strumento confronta, perché una nota con un collegamento verso una
# cartella che il vault non ha è una nota che non porta da nessuna parte.
CARTELLE_VAULT = [("memoria", ".claude/memory"), ("contesto", ".claude/context"), ("docs", "docs"),
                  ("pacchetti", ".claude/templates"), ("skill", ".claude/skills"), ("regole", ".claude/rules")]
INDICI_PREDEFINITI = ["README.md", "CLAUDE.md", "docs/FILONI.md", "tools/README.md", ".claude/templates/tools/README.md"]
STATI = ("aperto", "chiuso", "osservazione")
CAMPI = ("id", "tema", "filone", "stato", "situazione", "settori", "nota_settore", "documenti", "pacchetti", "skill", "regole", "strumenti")
INTESTAZIONE = "| Tema | Filone | Stato | Settore di destinazione | Documento |"
TAB_INIZIO = "<!-- legami-filoni: tabella, inizio. Generata da docs/filoni.json con legami-filoni.py --scrivi: lo stato di un filone si aggiorna là. -->"
TAB_FINE = "<!-- legami-filoni: tabella, fine -->"
BLOCCO_INIZIO = "<!-- legami-filoni: inizio. Blocco generato da legami-filoni.py dai dati di docs/filoni.json: si corregge là, non qui. -->"
BLOCCO_FINE = "<!-- legami-filoni: fine -->"
RE_INIZIO_BLOCCO = re.compile(r"^<!-- legami-filoni: inizio\b.*-->\s*$")
RE_LINK = re.compile(r"\]\(\s*<?([^)#\s>]+\.md)>?(?:#[^)]*)?\s*\)")
RE_WIKI = re.compile(r"\[\[[^\]\n]+\]\]")
RE_APICI = re.compile(r"`([^`\n]+\.md)`")


# ---------------------------------------------------------------- lettura

def leggi(p: Path) -> str:
    return p.read_bytes().decode("utf-8-sig")


def senza_codice(testo: str) -> str:
    """Il testo con i blocchi recintati e il codice in linea svuotati, righe conservate."""
    fuori, recinto = [], None
    for riga in testo.split("\n"):
        m = re.match(r"^\s*(`{3,}|~{3,})", riga)
        if recinto:
            if m and m.group(1)[0] == recinto[0] and len(m.group(1)) >= len(recinto):
                recinto = None
            fuori.append("")
            continue
        if m:
            recinto = m.group(1)
            fuori.append("")
            continue
        fuori.append(re.sub(r"(`+)(?:(?!\1).)+?\1", lambda x: " " * len(x.group(0)), riga))
    return "\n".join(fuori)


def file_markdown(radice: Path) -> list:
    """I Markdown che stanno per essere pubblicati: tracciati più non tracciati e non ignorati."""
    r = subprocess.run(["git", "-C", str(radice), "ls-files", "-co", "--exclude-standard", "-z", "--", "*.md"],
                       capture_output=True)
    if r.returncode == 0:
        nomi = [n for n in r.stdout.decode("utf-8", "replace").split("\0") if n]
        return sorted({n for n in nomi if (radice / n).is_file()})
    esclusi = {".git", "_notes", VAULT, "node_modules", ".venv"}
    trovati = []
    for base, cartelle, nomi in os.walk(radice):
        cartelle[:] = [c for c in cartelle if c not in esclusi and not c.startswith(VAULT)]
        for n in nomi:
            if n.endswith(".md"):
                trovati.append(Path(base, n).relative_to(radice).as_posix())
    return sorted(trovati)


def bersaglio(origine: str, destinazione: str) -> str:
    """Il percorso, relativo al repository, a cui punta un collegamento scritto in `origine`."""
    destinazione = urllib.parse.unquote(destinazione)
    if destinazione.startswith("/"):
        return posixpath.normpath(destinazione.lstrip("/"))
    return posixpath.normpath(posixpath.join(posixpath.dirname(origine), destinazione))


def collegamenti(testo: str) -> list:
    """(numero di riga, destinazione) dei collegamenti Markdown verso un .md, fuori dal codice."""
    esito = []
    for n, riga in enumerate(senza_codice(testo).split("\n"), start=1):
        for m in RE_LINK.finditer(riga):
            d = m.group(1)
            if "://" in d or d.startswith("mailto:"):
                continue
            esito.append((n, d))
    return esito


def catalogo(radice: Path) -> tuple:
    """(settori, pacchetti) del catalogo: i titoli ### sotto «## Catalogo» e i nomi delle voci."""
    p = radice / CATALOGO
    if not p.is_file():
        return [], set()
    settori, pacchetti, dentro = [], set(), False
    for riga in leggi(p).splitlines():
        if riga.startswith("## "):
            dentro = riga[3:].strip() == "Catalogo"
        elif riga.startswith("### ") and dentro:
            settori.append(riga[4:].strip())
        m = re.match(r"^\| `([a-z0-9][a-z0-9-]*)`", riga)
        if m:
            pacchetti.add(m.group(1))
    return settori, pacchetti


def carica_dati(radice: Path):
    p = radice / DATI
    if not p.is_file():
        return None
    return json.loads(leggi(p))


# ---------------------------------------------------------------- dati dei filoni

def problemi_dati(radice: Path, dati: dict) -> list:
    """I difetti del file dei filoni rispetto al catalogo e al disco."""
    guai = []
    settori, pacchetti = catalogo(radice)
    if dati.get("versione") != 1 or not isinstance(dati.get("filoni"), list):
        return ["%s: serve versione 1 e un elenco «filoni»" % DATI]
    visti = set()
    for f in dati["filoni"]:
        ident = f.get("id", "?")
        mancanti = [c for c in CAMPI if c not in f]
        if mancanti:
            guai.append("filone %s: mancano i campi %s" % (ident, ", ".join(mancanti)))
            continue
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", ident) or ident in visti:
            guai.append("filone %s: identificativo non valido o ripetuto" % ident)
        visti.add(ident)
        if f["stato"] not in STATI:
            guai.append("filone %s: stato «%s» fuori da %s" % (ident, f["stato"], ", ".join(STATI)))
        for s in f["settori"]:
            if s not in settori:
                guai.append("filone %s: settore «%s» fuori dal catalogo" % (ident, s))
        if not f["settori"] and not f["nota_settore"]:
            guai.append("filone %s: né settore né nota che dica perché manca" % ident)
        if not f["documenti"]:
            guai.append("filone %s: nessun documento" % ident)
        for d in f["documenti"]:
            if not d.startswith("docs/") or not (radice / d).is_file():
                guai.append("filone %s: documento %s inesistente o fuori da docs/" % (ident, d))
        for p in f["pacchetti"]:
            if p not in pacchetti:
                guai.append("filone %s: pacchetto %s non è una voce del catalogo" % (ident, p))
        for s in f["skill"]:
            if not (radice / ".claude/skills" / s / "SKILL.md").is_file():
                guai.append("filone %s: skill %s inesistente" % (ident, s))
        for r in f["regole"]:
            if not (radice / ".claude/rules" / (r + ".md")).is_file():
                guai.append("filone %s: regola %s inesistente" % (ident, r))
        for t in f["strumenti"]:
            if not percorso_strumento(radice, t):
                guai.append("filone %s: strumento %s inesistente" % (ident, t))
    documentati = {d for f in dati["filoni"] for d in f.get("documenti", [])}
    for p in sorted((radice / "docs").glob("filone-*.md")):
        if "docs/" + p.name not in documentati:
            guai.append("docs/%s non è il documento di nessun filone di %s" % (p.name, DATI))
    return guai


def percorso_strumento(radice: Path, nome: str) -> str | None:
    for base in (".claude/templates/tools", "tools"):
        if (radice / base / nome).is_file():
            return base + "/" + nome
    return None


def percorso_pacchetto(radice: Path, nome: str) -> str:
    readme = ".claude/templates/%s/README.md" % nome
    return readme if (radice / readme).is_file() else CATALOGO


def relativo(da_file: str, verso: str) -> str:
    return posixpath.relpath(verso, posixpath.dirname(da_file) or ".")


def cella(testo: str) -> str:
    return testo.replace("|", "\\|").replace("\n", " ").strip()


def tabella(dati: dict) -> list:
    righe = [INTESTAZIONE, "|---|---|---|---|---|"]
    for f in dati["filoni"]:
        settore = "; ".join(f["settori"] + ([f["nota_settore"]] if f["nota_settore"] else []))
        documenti = ", ".join("[%s](%s)" % (posixpath.basename(d), relativo(INDICE, d)) for d in f["documenti"])
        righe.append("| %s | %s | %s | %s | %s |" % (cella(f["tema"]), cella(f["filone"]), cella(f["situazione"]), cella(settore), documenti))
    return righe


def elenco_link(voci: list) -> str:
    return ", ".join("[%s](%s)" % (t, p) for t, p in voci)


def paragrafi_legami(radice: Path, dati: dict, f: dict, doc: str) -> list:
    rel = lambda p: relativo(doc, p)  # noqa: E731
    settore = "; ".join(f["settori"]) or "nessuno"
    if f["nota_settore"]:
        settore += " (" + f["nota_settore"] + ")"
    righe = ["Questo filone, `%s`, sta nell'[indice dei filoni](%s) con stato *%s*. Settore di destinazione: %s."
             % (f["id"], rel(INDICE), f["stato"], settore)]
    parti = []
    for etichetta, voci in (
            ("Pacchetti", [(p, rel(percorso_pacchetto(radice, p))) for p in f["pacchetti"]]),
            ("Skill", [(s, rel(".claude/skills/%s/SKILL.md" % s)) for s in f["skill"]]),
            ("Regole", [(r, rel(".claude/rules/%s.md" % r)) for r in f["regole"]]),
            ("Strumenti", [(t, rel(percorso_strumento(radice, t) or t)) for t in f["strumenti"]])):
        if voci:
            parti.append("%s: %s." % (etichetta, elenco_link(voci)))
    if parti:
        righe.append(" ".join(parti))
    altri = [d for d in f["documenti"] if d != doc]
    vicini = []
    for g in dati["filoni"]:
        if g is f or not set(g["settori"]) & set(f["settori"]):
            continue
        principale = g["documenti"][0]
        if principale != doc and principale not in vicini and principale not in altri:
            vicini.append(principale)
    coda = []
    if altri:
        coda.append("Altri documenti del filone: %s." % elenco_link([(posixpath.basename(d), rel(d)) for d in altri]))
    if vicini:
        coda.append("Filoni dello stesso settore: %s." % elenco_link([(posixpath.basename(d), rel(d)) for d in vicini]))
    if coda:
        righe.append(" ".join(coda))
    return righe


def blocco(radice: Path, dati: dict, doc: str) -> list:
    propri = [f for f in dati["filoni"] if doc in f["documenti"]]
    righe = [BLOCCO_INIZIO, "## Legami", ""]
    for i, f in enumerate(propri):
        if len(propri) > 1:
            righe += ["### %s: %s" % (f["tema"], f["id"]), ""]
        for p in paragrafi_legami(radice, dati, f, doc):
            righe += [p, ""]
    return righe[:-1] + [BLOCCO_FINE]


def documenti_dei_filoni(dati: dict) -> list:
    visti = []
    for f in dati["filoni"]:
        for d in f["documenti"]:
            if d not in visti:
                visti.append(d)
    return visti


def documenti_con_blocco(dati: dict) -> list:
    """I documenti che ricevono il blocco: quelli che corrispondono a un modello di «blocchi», per
    difetto tutti. Il modello serve a estendere il blocco un gruppo di documenti alla volta."""
    modelli = dati.get("blocchi") or ["docs/*.md"]
    return [d for d in documenti_dei_filoni(dati) if any(fnmatch.fnmatchcase(d, m) for m in modelli)]


def a_capo(testo: str) -> str:
    return "\r\n" if "\r\n" in testo and testo.count("\r\n") == testo.count("\n") else "\n"


def con_blocco(testo: str, nuovo: list) -> str:
    """Il testo con il blocco generato al posto di quello vecchio, o in coda se manca."""
    nl = a_capo(testo)
    righe = testo.replace("\r\n", "\n").split("\n")
    finale = righe and righe[-1] == ""
    if finale:
        righe = righe[:-1]
    inizio = next((i for i, r in enumerate(righe) if RE_INIZIO_BLOCCO.match(r)), None)
    if inizio is not None:
        fine = next((i for i in range(inizio, len(righe)) if righe[i].strip() == BLOCCO_FINE), None)
        if fine is None:
            raise ValueError("marcatore di inizio senza marcatore di fine")
        righe = righe[:inizio] + nuovo + righe[fine + 1:]
    else:
        while righe and not righe[-1].strip():
            righe.pop()
        righe = righe + [""] + nuovo
    return nl.join(righe) + nl


def con_tabella(testo: str, nuova: list) -> str:
    nl = a_capo(testo)
    righe = testo.replace("\r\n", "\n").split("\n")
    if TAB_INIZIO in righe:
        i = righe.index(TAB_INIZIO)
        j = righe.index(TAB_FINE, i)
        righe = righe[:i + 1] + [""] + nuova + [""] + righe[j:]
    else:
        i = next((k for k, r in enumerate(righe) if r.strip() == INTESTAZIONE), None)
        if i is None:
            raise ValueError("%s: né marcatori né intestazione della tabella dei filoni" % INDICE)
        j = i
        while j < len(righe) and righe[j].startswith("|"):
            j += 1
        righe = righe[:i] + [TAB_INIZIO, ""] + nuova + ["", TAB_FINE] + righe[j:]
    return nl.join(righe)


def righe_a_mano(testo: str, dati: dict) -> list:
    """Le righe della tabella attuale il cui filone il file dei dati non conosce."""
    noti = {cella(f["filone"]) for f in dati["filoni"]}
    esito = []
    for r in testo.replace("\r\n", "\n").split("\n"):
        if not r.startswith("| ") or r.strip() == INTESTAZIONE:
            continue
        celle = [c.strip() for c in re.split(r"(?<!\\)\|", r.strip())[1:-1]]
        if len(celle) == 5 and celle[1] not in noti:
            esito.append(r)
    return esito


# ---------------------------------------------------------------- vault

def nel_vault(percorso: str) -> str | None:
    """Il percorso dentro il vault di un file del repository, o None se il vault non lo mostra."""
    for nome, vero in sorted(CARTELLE_VAULT, key=lambda c: -len(c[1])):
        if percorso.startswith(vero + "/"):
            return nome + "/" + percorso[len(vero) + 1:]
    return None


def note_vault(radice: Path, dati: dict) -> dict:
    """{nome del file: testo} delle note di _vault/_legami, con collegamenti nella forma di Obsidian."""
    def w(percorso, testo):
        v = nel_vault(percorso)
        return "[[%s|%s]]" % (v[:-3] if v.endswith(".md") else v, testo) if v else "`%s`" % testo

    note = {}
    for f in dati["filoni"]:
        r = ["# %s: %s" % (f["tema"], f["id"]), "",
             "Nota generata da legami-filoni.py, si rigenera a ogni --scrivi. Stato *%s*, settore %s. Indice: %s."
             % (f["stato"], "; ".join(f["settori"]) or "nessuno", w(INDICE, "FILONI")), "",
             "Documenti: %s." % ", ".join(w(d, posixpath.basename(d)[:-3]) for d in f["documenti"])]
        for etichetta, voci in (("Pacchetti", [w(percorso_pacchetto(radice, p), p) for p in f["pacchetti"]]),
                                ("Skill", [w(".claude/skills/%s/SKILL.md" % s, s) for s in f["skill"]]),
                                ("Regole", [w(".claude/rules/%s.md" % g, g) for g in f["regole"]]),
                                ("Strumenti", ["`%s`" % t for t in f["strumenti"]])):
            if voci:
                r += ["", "%s: %s." % (etichetta, ", ".join(voci))]
        note[f["id"] + ".md"] = "\n".join(r) + "\n"
    mappe = sorted(p.name for p in (radice / "docs").glob("*.html"))
    r = ["# Mappe HTML del progetto", "",
         "Nota generata da legami-filoni.py. Ogni mappa si incorpora con il plugin embed-html, che il vault ha fra i plugin di base.", ""]
    for m in mappe:
        r += ["## " + m, "", "![[docs/%s]]" % m, ""]
    note["mappe.md"] = "\n".join(r).rstrip("\n") + "\n"
    return note


def scrivi_vault(radice: Path, dati: dict) -> list:
    vault = radice / cartella_vault(radice)
    if not (vault / ".obsidian").is_dir():
        return ["vault assente: note di %s/%s non scritte" % (vault.name, CARTELLA_LEGAMI)]
    cartella = vault / CARTELLA_LEGAMI
    cartella.mkdir(exist_ok=True)
    note = note_vault(radice, dati)
    cambiate = 0
    for nome, testo in note.items():
        p = cartella / nome
        if not p.is_file() or p.read_text(encoding="utf-8") != testo:
            p.write_text(testo, encoding="utf-8", newline="\n")
            cambiate += 1
    tolte = 0
    for p in cartella.glob("*.md"):
        if p.name not in note:
            p.unlink()
            tolte += 1
    return ["note del vault: %d scritte o cambiate, %d tolte, %d in tutto" % (cambiate, tolte, len(note))]


# ---------------------------------------------------------------- scrittura

def rigeneratore(radice: Path):
    qui = Path(__file__).resolve().parent / "rigenera_sicuro.py"
    spec = importlib.util.spec_from_file_location("rigenera_sicuro", qui)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def attesi(radice: Path, dati: dict) -> dict:
    """{percorso relativo: testo atteso} per l'indice e per ogni documento di filone."""
    esito = {}
    p = radice / INDICE
    if p.is_file():
        esito[INDICE] = con_tabella(leggi(p), tabella(dati))
    for d in documenti_con_blocco(dati):
        q = radice / d
        if q.is_file():
            esito[d] = con_blocco(leggi(q), blocco(radice, dati, d))
    return esito


def scrivi(radice: Path, forza: bool = False) -> int:
    dati = carica_dati(radice)
    if dati is None:
        print("%s assente: niente da scrivere" % DATI)
        return 0
    guai = problemi_dati(radice, dati)
    if guai:
        print("FERMO: %s ha %d difetti, nessun file scritto:" % (DATI, len(guai)))
        for g in guai:
            print("  " + g)
        return 1
    indice = radice / INDICE
    if indice.is_file() and not forza:
        a_mano = righe_a_mano(leggi(indice), dati)
        if a_mano:
            print("FERMO: la tabella di %s ha %d righe che %s non conosce; portarle nel file dei dati o usare --forza:" % (INDICE, len(a_mano), DATI))
            for r in a_mano:
                print("  " + r[:160])
            return 1
    rs = rigeneratore(radice)
    archivio = str(radice / "_notes" / "archivio" / "rigenerazioni")
    esito, scritti = 0, 0
    for rel, testo in attesi(radice, dati).items():
        p = radice / rel
        if leggi(p) == testo:
            continue
        r = rs.scrivi(str(p), testo, schema=None, forza=forza, archivio=archivio, silenzioso=True)
        esito |= r
        if r == 0:
            scritti += 1
        else:
            # rigenera_sicuro si ferma senza dirlo quando la riscrittura toglierebbe righe strutturali
            # scritte a mano fra i marcatori (/code-review del 2026-12-23)
            print("FERMO: %s non riscritto: toglierebbe righe strutturali scritte a mano; si spostano fuori dai marcatori o si usa --forza" % rel)
    print("legami: %d file riscritti" % scritti)
    for r in scrivi_vault(radice, dati):
        print("  " + r)
    return esito


# ---------------------------------------------------------------- controllo

def raggiungibili(radice: Path, nomi: list, testi: dict, indici: list) -> set:
    presenti = set(nomi)
    visti = {i for i in indici if i in presenti}
    coda = list(visti)
    while coda:
        n = coda.pop()
        for _, d in collegamenti(testi[n]):
            b = bersaglio(n, d)
            if b in presenti and b not in visti:
                visti.add(b)
                coda.append(b)
    return visti


def difetti(radice: Path) -> list:
    nomi = file_markdown(radice)
    testi = {n: leggi(radice / n) for n in nomi}
    dati = carica_dati(radice)
    guai = []
    for n in nomi:
        # In un progetto, cioè dove docs/filoni.json non c'è, le copie dei modelli sotto
        # .claude/templates puntano anche a documenti che esistono solo nel template: i loro
        # collegamenti si controllano nel template, dove si correggono.
        if dati is None and n.startswith(".claude/templates/"):
            continue
        for riga, d in collegamenti(testi[n]):
            b = bersaglio(n, d)
            if b.startswith("../") or not (radice / b).is_file():
                guai.append("%s:%d: collegamento rotto verso %s" % (n, riga, d))
        if n.split("/", 1)[0].startswith(VAULT):
            continue
        for k, riga in enumerate(senza_codice(testi[n]).split("\n"), start=1):
            if RE_WIKI.search(riga):
                guai.append("%s:%d: collegamento nella forma di Obsidian in un file pubblicato: %s" % (n, k, RE_WIKI.search(riga).group(0)))
    indici = (dati or {}).get("indici") or INDICI_PREDEFINITI
    visti = raggiungibili(radice, nomi, testi, indici)
    for n in nomi:
        if n.startswith("docs/") and n not in visti:
            guai.append("%s: nessun indice lo raggiunge con un collegamento (indici: %s)" % (n, ", ".join(i for i in indici if i in nomi)))
    if dati is not None:
        problemi = problemi_dati(radice, dati)
        guai += problemi
        if not problemi:
            for rel, testo in attesi(radice, dati).items():
                if leggi(radice / rel) != testo:
                    guai.append("%s: non allineato a %s (lanciare --scrivi; una modifica fatta qui va portata nel file dei dati)" % (rel, DATI))
            for d in documenti_dei_filoni(dati):
                if not any(bersaglio(d, x) == INDICE for _, x in collegamenti(leggi(radice / d))):
                    guai.append("%s: documento di filone senza collegamento a %s" % (d, INDICE))
    return guai


def check(radice: Path, avviso: bool) -> int:
    guai = difetti(radice)
    for g in guai:
        print("  " + g)
    print("legami: %d difetti%s" % (len(guai), " (solo avviso)" if avviso and guai else ""))
    return 0 if avviso or not guai else 1


# ---------------------------------------------------------------- grafo

def misura(radice: Path) -> dict:
    nomi = file_markdown(radice)
    presenti = set(nomi)
    nodi = [n for n in nomi if n.startswith("docs/")]
    archi, convertibili = set(), 0
    for n in nodi:
        testo = leggi(radice / n)
        for _, d in collegamenti(testo):
            b = bersaglio(n, d)
            if b in presenti and b != n:
                archi.add((n, b))
        for m in RE_APICI.finditer(testo):
            v = m.group(1).strip()
            if (v in presenti or bersaglio(n, v) in presenti) and "*" not in v:
                convertibili += 1
    toccati = {a for a, _ in archi} | {b for _, b in archi}
    orfani = [n for n in nodi if n not in toccati]
    return {"nodi": len(nodi), "archi": len(archi), "orfani": len(orfani), "elenco_orfani": orfani, "apici_convertibili": convertibili}


def grafo(radice: Path) -> int:
    m = misura(radice)
    print("grafo di docs/: %d nodi, %d archi, %d orfani; riferimenti fra apici convertibili: %d"
          % (m["nodi"], m["archi"], m["orfani"], m["apici_convertibili"]))
    for o in m["elenco_orfani"]:
        print("  orfano: " + o)
    return 0


# ---------------------------------------------------------------- prove

def autotest() -> int:
    esiti = []

    def caso(nome, ok, dettaglio=""):
        esiti.append(bool(ok))
        print(("ok    " if ok else "ROSSO ") + nome + ("" if ok else "  " + str(dettaglio)[:400]))

    def w(base, rel, testo):
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(testo, encoding="utf-8", newline="\n")

    with tempfile.TemporaryDirectory(prefix="legami-") as tmp:
        r = Path(tmp)
        subprocess.run(["git", "-C", str(r), "init", "-q"], capture_output=True)
        w(r, ".gitignore", "_vault*/\n_notes/\n")
        w(r, CATALOGO, "# Catalogo\n\n## Catalogo\n\n### Settore uno\n\n| Nome | x |\n|---|---|\n| `alfa` | x |\n\n### Settore due\n\n| `beta` (plugin) | y |\n\n## Altro\n\n### Non un settore\n")
        w(r, ".claude/templates/alfa/README.md", "# alfa\n")
        w(r, ".claude/skills/esempio/SKILL.md", "# esempio\n")
        w(r, ".claude/rules/regola.md", "# regola\n")
        w(r, ".claude/templates/tools/strumento.py", "print(1)\n")
        w(r, "README.md", "# Progetto\n\nI [filoni](docs/FILONI.md).\n")
        w(r, INDICE, "# Filoni\n\nTesto.\n\n" + INTESTAZIONE + "\n|---|---|---|---|---|\n| T | Vecchio | s | Settore uno | `docs/filone-uno.md` |\n\nDopo la tabella, `docs/filone-due.md`.\n")
        w(r, "docs/filone-uno.md", "# Uno\n\nTesto con `docs/filone-due.md` fra apici.\n\n[^1]: nota.\n")
        w(r, "docs/filone-due.md", "# Due\r\n\r\nTesto.\r\n")
        w(r, "docs/mappa.html", "<html></html>\n")
        dati = {"versione": 1, "indici": ["docs/FILONI.md", "README.md"], "filoni": [
            {"id": "uno", "tema": "T", "filone": "Vecchio", "stato": "aperto", "situazione": "s", "settori": ["Settore uno"], "nota_settore": "",
             "documenti": ["docs/filone-uno.md"], "pacchetti": ["alfa", "beta"], "skill": ["esempio"], "regole": ["regola"], "strumenti": ["strumento.py"]},
            {"id": "due", "tema": "T2", "filone": "Secondo", "stato": "osservazione", "situazione": "a | b", "settori": ["Settore uno"], "nota_settore": "da confermare",
             "documenti": ["docs/filone-due.md"], "pacchetti": [], "skill": [], "regole": [], "strumenti": []}]}
        w(r, DATI, json.dumps(dati, ensure_ascii=False) + "\n")
        (r / VAULT / ".obsidian").mkdir(parents=True)
        mv = modulo_vault_progetto()
        if mv is not None:
            # una vista vera, con un collegamento, come quelle che vault-progetto.py riconosce
            mv.collega(r / VAULT / "docs", (r / "docs").resolve())
        prima = misura(r)
        caso("il grafo prima non ha archi e conta i riferimenti fra apici", prima["archi"] == 0 and prima["apici_convertibili"] == 3, prima)
        caso("prima della scrittura il controllo trova i documenti non raggiunti", any("filone-due.md: nessun indice" in g for g in difetti(r)), difetti(r))
        uscita = scrivi(r)
        g = difetti(r)
        caso("dopo --scrivi il controllo è pulito", uscita == 0 and g == [], g)
        uno = (r / "docs/filone-uno.md").read_text(encoding="utf-8")
        caso("il blocco ha i collegamenti a indice, pacchetti, skill, regole e strumenti",
             all(x in uno for x in ("](FILONI.md)", "](../.claude/templates/alfa/README.md)", "[beta](../.claude/templates/PACKAGES.md)",
                                     "](../.claude/skills/esempio/SKILL.md)", "](../.claude/rules/regola.md)", "](../.claude/templates/tools/strumento.py)",
                                     "[filone-due.md](filone-due.md)")), uno)
        caso("il blocco va in coda, dopo le note a piè di pagina", uno.index("[^1]: nota.") < uno.index(BLOCCO_INIZIO), uno)
        due = (r / "docs/filone-due.md").read_bytes()
        caso("un documento con CRLF resta con CRLF", due.count(b"\r\n") == due.count(b"\n") and BLOCCO_FINE.encode() in due, due[-200:])
        indice = (r / INDICE).read_text(encoding="utf-8")
        caso("la tabella si genera fra marcatori, con i documenti come collegamenti e il testo autorato intatto",
             TAB_INIZIO in indice and "[filone-uno.md](filone-uno.md)" in indice and "a \\| b" in indice
             and "Settore uno; da confermare" in indice and indice.startswith("# Filoni\n\nTesto.\n") and "Dopo la tabella" in indice, indice)
        note = sorted(p.name for p in (r / VAULT / CARTELLA_LEGAMI).glob("*.md"))
        nota = (r / VAULT / CARTELLA_LEGAMI / "uno.md").read_text(encoding="utf-8")
        caso("le note del vault portano i collegamenti nella forma di Obsidian verso le cartelle del vault",
             note == ["due.md", "mappe.md", "uno.md"] and "[[pacchetti/alfa/README|alfa]]" in nota and "[[skill/esempio/SKILL|esempio]]" in nota
             and "[[docs/FILONI|FILONI]]" in nota and "![[docs/mappa.html]]" in (r / VAULT / CARTELLA_LEGAMI / "mappe.md").read_text(encoding="utf-8"), (note, nota))
        istantanea = {p: p.read_bytes() for p in r.rglob("*") if p.is_file() and ".git" not in p.parts and "_notes" not in p.parts}
        scrivi(r)
        dopo = {p: p.read_bytes() for p in r.rglob("*") if p.is_file() and ".git" not in p.parts and "_notes" not in p.parts}
        caso("una seconda corsa non cambia niente", istantanea == dopo)
        w(r, VAULT + "/" + CARTELLA_LEGAMI + "/filone-tolto.md", "vecchia\n")
        scrivi(r)
        caso("la nota di un filone che non c'è più si toglie dal vault", not (r / VAULT / CARTELLA_LEGAMI / "filone-tolto.md").exists())
        nuovo = r / ("_vault-" + r.resolve().name)
        os.rename(r / VAULT, nuovo)
        shutil.rmtree(nuovo / CARTELLA_LEGAMI)
        scrivi(r)
        caso("con il nome nuovo _vault-<nome> le note vanno lì e il vault non entra fra i documenti pubblicati",
             (nuovo / CARTELLA_LEGAMI / "uno.md").is_file() and not (r / VAULT).exists() and difetti(r) == [], difetti(r))
        os.rename(nuovo, r / VAULT)
        dopo_grafo = misura(r)
        caso("il grafo dopo ha più archi di prima", dopo_grafo["archi"] >= 3 and dopo_grafo["orfani"] == 0, dopo_grafo)

        # Mutazioni deliberate: ciascuna deve far cadere il controllo con il suo messaggio.
        def muta(rel, vecchio, nuovo, atteso):
            p = r / rel
            originale = p.read_bytes()
            testo = originale.decode("utf-8")
            if vecchio is None:
                p.write_text(testo + nuovo, encoding="utf-8", newline="")
            else:
                p.write_text(testo.replace(vecchio, nuovo, 1), encoding="utf-8", newline="")
            trovati = [x for x in difetti(r) if atteso in x]
            p.write_bytes(originale)
            return trovati

        caso("mutazione: un collegamento rotto si trova", muta("docs/filone-uno.md", None, "\nVedi [x](inesistente.md).\n", "collegamento rotto verso inesistente.md"))
        caso("mutazione: un collegamento che esce dal repository è rotto", muta("README.md", None, "\n[f](../fuori.md)\n", "collegamento rotto verso ../fuori.md"))
        caso("mutazione: le doppie quadre in un file tracciato si trovano", muta("README.md", None, "\nVedi [[FILONI]].\n", "forma di Obsidian"))
        caso("negativo: le doppie quadre dentro un blocco di codice no", not muta("README.md", None, "\n```toml\n[[voce]]\n```\n", "forma di Obsidian"))
        caso("negativo: le doppie quadre e un collegamento dentro il codice in linea no",
             not muta("README.md", None, "\nLa forma `[[voce]]` e `[x](assente.md)`.\n", "README.md:"))
        caso("mutazione: un settore fuori catalogo si trova", muta(DATI, '"Settore uno"]', '"Settore inventato"]', "fuori dal catalogo"))
        caso("mutazione: un titolo ### fuori da «## Catalogo» non vale come settore", muta(DATI, '"Settore uno"]', '"Non un settore"]', "fuori dal catalogo"))
        caso("mutazione: un pacchetto inesistente si trova", muta(DATI, '"alfa", "beta"', '"alfa", "gamma"', "pacchetto gamma"))
        caso("mutazione: una regola inesistente si trova", muta(DATI, '["regola"]', '["nessuna"]', "regola nessuna inesistente"))
        caso("mutazione: una riga di tabella cambiata a mano si trova", muta(INDICE, "| a \\| b |", "| a, b |", "non allineato"))
        caso("mutazione: un blocco tolto si trova", muta("docs/filone-uno.md", "](FILONI.md)", "](README.md)", "senza collegamento a docs/FILONI.md"))
        w(r, "docs/filone-tre.md", "# Tre\n\n[i](FILONI.md)\n")
        caso("mutazione: un documento di filone non dichiarato si trova", any("filone-tre.md non è il documento" in x for x in difetti(r)))
        (r / "docs/filone-tre.md").unlink()
        w(r, "docs/sola.md", "# Sola\n")
        caso("mutazione: un documento che nessun indice raggiunge si trova", any("docs/sola.md: nessun indice" in x for x in difetti(r)))
        caso("il grafo conta il documento senza archi come orfano", "docs/sola.md" in misura(r)["elenco_orfani"])
        (r / "docs/sola.md").unlink()
        indice_prima = (r / INDICE).read_bytes()
        p = r / INDICE
        p.write_text(p.read_text(encoding="utf-8").replace(TAB_FINE, "| X | Riga a mano | s | Settore uno | d |\n" + TAB_FINE), encoding="utf-8", newline="\n")
        fermo = scrivi(r)
        caso("una riga scritta a mano nella tabella ferma --scrivi e il file resta com'era",
             fermo == 1 and "Riga a mano" in p.read_text(encoding="utf-8"))
        p.write_bytes(indice_prima)
        dati_ristretti = dict(dati, blocchi=["docs/filone-uno.md"])
        w(r, "docs/filone-due.md", "# Due\r\n\r\nTesto.\r\n")
        w(r, DATI, json.dumps(dati_ristretti, ensure_ascii=False) + "\n")
        scrivi(r)
        caso("con «blocchi» un documento fuori dai modelli non si tocca, e il controllo dice che non porta all'indice",
             (r / "docs/filone-due.md").read_bytes() == b"# Due\r\n\r\nTesto.\r\n"
             and any("filone-due.md: documento di filone senza collegamento" in x for x in difetti(r)), difetti(r))
        w(r, DATI, json.dumps(dati, ensure_ascii=False) + "\n")
        scrivi(r)
        archivio = r / "_notes/archivio/rigenerazioni"
        caso("la versione precedente dei file riscritti resta archiviata", archivio.is_dir() and any(archivio.iterdir()))
        caso("le cartelle del vault coincidono con quelle di vault-progetto.py", cartelle_di_vault_progetto() in (None, CARTELLE_VAULT), cartelle_di_vault_progetto())

        senza = r / "progetto"
        senza.mkdir()
        subprocess.run(["git", "-C", str(senza), "init", "-q"], capture_output=True)
        w(senza, "README.md", "# P\n\n[guida](docs/guida.md)\n")
        w(senza, "docs/guida.md", "# Guida\n\n[ritorno](../README.md)\n")
        w(senza, ".claude/templates/x/README.md", "[solo nel template](../../../docs/assente.md)\n")
        caso("in un progetto senza filoni.json valgono solo collegamenti, orfani e doppie quadre, fuori dalle copie dei modelli",
             difetti(senza) == [], difetti(senza))
        w(senza, "docs/guida.md", "# Guida\n\n[ritorno](../README.md) e [fuori](../../README.md)\n")
        caso("mutazione: un collegamento a un file che esiste ma sta fuori dal repository è rotto",
             any("collegamento rotto verso ../../README.md" in x for x in difetti(senza)), difetti(senza))
        w(senza, "docs/guida.md", "# Guida\n\n[ritorno](../README.md)\n")
        w(senza, "docs/persa.md", "# Persa\n")
        caso("e anche lì un documento non raggiunto si trova", any("docs/persa.md" in x for x in difetti(senza)))
    print("%d prove, %d fallite" % (len(esiti), esiti.count(False)))
    return 1 if False in esiti else 0


def cartelle_di_vault_progetto():
    """COLLEGAMENTI di vault-progetto.py, se lo strumento è raggiungibile da qui."""
    for p in (Path(__file__).resolve().parents[1] / "vault-di-progetto/tools/vault-progetto.py",
              Path(__file__).resolve().parent / "vault-progetto.py"):
        if p.is_file():
            m = re.search(r"^COLLEGAMENTI = (\[.*?\])\n", p.read_text(encoding="utf-8"), re.M | re.S)
            if m:
                return [tuple(x) for x in ast.literal_eval(m.group(1))]
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--scrivi", action="store_true")
    g.add_argument("--check", action="store_true")
    g.add_argument("--grafo", action="store_true")
    g.add_argument("--autotest", action="store_true")
    ap.add_argument("--radice", default=".")
    ap.add_argument("--forza", action="store_true", help="scrive anche se la tabella ha righe che il file dei dati non conosce")
    ap.add_argument("--avviso", action="store_true", help="con --check: stampa i difetti ed esce con 0")
    a = ap.parse_args()
    if a.autotest:
        return autotest()
    radice = Path(a.radice).resolve()
    try:
        if a.scrivi:
            return scrivi(radice, a.forza)
        if a.grafo:
            return grafo(radice)
        return check(radice, a.avviso)
    except (OSError, ValueError) as err:
        print("errore: %s" % err, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
