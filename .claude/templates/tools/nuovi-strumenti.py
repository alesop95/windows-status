#!/usr/bin/env python3
"""Ogni strumento o skill nuovo o cambiato porta con sé parità, indice, prova e work-log.

Perché esiste. Il 2026-12-22 l'audit del template ha trovato che le funzionalità arrivavano
complete nel codice e incomplete nei raccordi: uno strumento senza la riga di parità fra
Claude Code e Codex, una skill che nessun indice nominava, un controllo senza prova, un
lavoro che il work-log non raccontava. Ciascun controllo esistente ne guarda un pezzo e
sull'intero albero; questo guarda soltanto ciò che il giro di lavoro ha toccato, e per
ciascun pezzo chiede tutte e quattro le cose insieme, così che un micro-sviluppo non si
chiuda con uno dei quattro raccordi dimenticato.

Che cosa guarda. I file aggiunti o cambiati rispetto a HEAD, compresi i non tracciati e non
ignorati; con `--stage` soltanto quelli nello stage, cioè il prossimo commit. Un file che
cambia solo nel ritorno a capo di fine riga non conta; un cambio di indentazione conta,
perché in Python e in YAML cambia il significato. Ogni file si riconduce a un'unità:

    strumento   un file di codice (.py .ps1 .sh .js .mjs) sotto una cartella del template
                o, in un progetto, sotto tools/ o scripts/
    skill       una cartella .claude/skills/<nome>/ o <pacchetto>/skills/<nome>/

Restano fuori le prove stesse (cartelle tests/ e file test_*), le cartelle di
fixture e __pycache__, gli esempi di valori (*.esempio.sh, *.example.sh), i wrapper Codex
generati sotto .agents/ e, in un progetto, tutto ciò che arriva dal template: .claude/templates/,
le skill di sistema elencate in riferimento-voci.json, le skill dei pacchetti, cioè ogni
nome che esiste come .claude/templates/<pacchetto>/skills/<nome>/, e le copie in tools/ di
uno strumento che esiste sotto .claude/templates/. Quei file si verificano nel template, dove
nascono. Un file test-*.py fuori da tests/ non è una prova di qualcos'altro ma un controllo
che chiudi lancia, quindi è uno strumento come gli altri.

Che cosa chiede, nel template (riconosciuto da .claude/PROMPT-nuovo-progetto.md).

    parità    uno strumento di tools/ o di agenti-terminale/tools/ è in copertura_speciale
              o in strumenti_condivisi di parita-client.json, esattamente come chiede
              verifica-parita.py, che non accetta una riga che lo nomini soltanto; uno script sotto hooks/ è coperto dalla riga
              hook-progetto, perché diventa hook di progetto e il ponte lo porta a Codex;
              per gli altri strumenti di pacchetto la riga mancante è un avviso, perché il
              contratto di verifica-parita.py non la chiede e 99 strumenti di pacchetto su
              122 non l'hanno (misura del 2026-12-22); una skill di sistema ha il wrapper
              .agents/skills/<nome>/SKILL.md; una skill di pacchetto è coperta dalla riga skill
    indice    strumento di tools/: `nome` in docs/RIFERIMENTO.md, generato da riferimento.py,
              o in tools/README.md; strumento di pacchetto: il nome nel README del pacchetto,
              in PACKAGES.md o in riferimento-voci.json; codice dentro una skill: il nome in
              un .md della skill; skill di sistema: la voce skill:<nome> di riferimento-voci.json;
              skill di pacchetto: la voce pacchetto:<pacchetto>
    prova     lo strumento accetta --autotest come argomento (add_argument, un confronto
              su argv, [switch]$Autotest, un ramo di case), e non basta che la stringa
              compaia in un commento o in una tabella; oppure un'altra prova del repository
              ne cita il nome; un controllo test-*.py è prova di sé stesso
    work-log  le righe aggiunte a .claude/memory/progress.md, nello stesso perimetro
              (albero o stage), nominano il file; una skill si nomina come skills/<nome>,
              `<nome>` o «skill <nome>», perché il nome nudo di una skill è spesso una
              parola italiana qualunque, oppure con il nome di un suo file cambiato che
              non sia SKILL.md, README.md o RIFERIMENTO.md

In un progetto cambiano parità e indice. Uno strumento si lancia da riga di comando allo
stesso modo nei due client e la parità non ha una riga da cercare: si chiede solo per le
skill, come wrapper sotto .agents/skills/. L'indice è quello che l'agente legge a ogni
sessione: CLAUDE.md, AGENTS.md o tools/README.md.

Le lezioni. Una voce `## L-NNN` aggiunta a .claude/memory/lezioni-template.md che il
registro lezioni-recepite.json non chiude ancora è segnalata come aperta, e non blocca,
perché aperta è lo stato normale di una lezione appena nata. Blocca invece se il work-log
dello stesso perimetro non la cita: è il caso in cui la lezione esiste e nessuno sa da
quale lavoro è nata.

    python .claude/templates/tools/nuovi-strumenti.py [--radice <repo>]
    python .claude/templates/tools/nuovi-strumenti.py --stage
    python .claude/templates/tools/nuovi-strumenti.py --autotest

Esce con 0 senza lacune, con 1 se ce n'è almeno una, con 2 se git non risponde.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

CODICE = {".py", ".ps1", ".sh", ".js", ".mjs"}
SALTA_CARTELLE = {"tests", "fixtures", "__pycache__", "node_modules"}
MARCATORE_TEMPLATE = ".claude/PROMPT-nuovo-progetto.md"
MATRICE = ".claude/templates/parita-client.json"
VOCI = ".claude/templates/riferimento-voci.json"
CATALOGO = ".claude/templates/PACKAGES.md"
RIFERIMENTO = "docs/RIFERIMENTO.md"
README_TOOLS = ".claude/templates/tools/README.md"
WORKLOG = ".claude/memory/progress.md"
LEZIONI = ".claude/memory/lezioni-template.md"
RECEPITE = ".claude/templates/lezioni-recepite.json"
VOCE_LEZIONE = re.compile(r"^## (L-\d{3,}) - ", re.M)
# Le cartelle dove verifica-parita.py chiede una riga per ogni strumento: qui la lacuna blocca.
CARTELLE_PARITA = (".claude/templates/tools", ".claude/templates/agenti-terminale/tools")
# Nomi che ogni skill ha: nominarli nel work-log non dice quale skill è cambiata.
NOMI_COMUNI = {"SKILL.md", "README.md", "RIFERIMENTO.md"}
# Le forme con cui uno strumento accetta --autotest come argomento, non come stringa qualunque:
# argparse, un confronto su argv in Python o in JavaScript, il parametro PowerShell, il ramo
# di un case o un test in shell. Una tabella di chiudi che lo passa ad altri non vale.
ACCETTA_AUTOTEST = re.compile(
    r"""(add_argument\([^)\n]*['"]--autotest['"]"""
    r"""|['"]--autotest['"]\s*(?:in\b|==|!=)"""
    r"""|(?:==|!=|\bin)\s*\[?\s*['"]--autotest['"]"""
    r"""|includes\(\s*['"]--autotest['"]"""
    r"""|-(?:contains|eq)\s*['"]--autotest['"]"""
    r"""|\[switch\]\s*\$Autotest\b"""
    r"""|(?:^|[\s|])--autotest\s*\)"""
    r"""|\[\[?\s*['"]?\$[\w{}@#:-]+['"]?\s*==?\s*['"]?--autotest)""",
    re.M | re.I)


class ErroreGit(Exception):
    pass


def git(radice: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(radice), *args], capture_output=True)
    if r.returncode:
        raise ErroreGit(r.stderr.decode("utf-8", "replace").strip() or "git " + " ".join(args))
    return r.stdout.decode("utf-8", "replace")


def ha_head(radice: Path) -> bool:
    return subprocess.run(["git", "-C", str(radice), "rev-parse", "-q", "--verify", "HEAD"],
                          capture_output=True).returncode == 0


def cambiati(radice: Path, stage: bool) -> list[str]:
    """File aggiunti o modificati nel perimetro, esclusi quelli che cambiano solo nei fine riga.

    `--ignore-cr-at-eol` dà 0 e 0 per un file che cambia solo nel CR di fine riga: una
    rinormalizzazione di .gitattributes tocca decine di strumenti senza cambiarne una riga.
    Non `-w`, che ignorerebbe anche l'indentazione, cioè un cambio di significato in Python.
    """
    base = ["diff", "--cached"] if stage else ["diff", "HEAD"] if ha_head(radice) else None
    fuori: list[str] = []
    if base:
        uscita = git(radice, *base, "--ignore-cr-at-eol", "--numstat", "--diff-filter=ACMR", "-z", "--no-renames")
        for voce in uscita.split("\0"):
            parti = voce.split("\t")
            if len(parti) == 3 and parti[2] and (parti[0], parti[1]) != ("0", "0"):
                fuori.append(parti[2])
    if not stage:
        fuori += [p for p in git(radice, "ls-files", "--others", "--exclude-standard", "-z").split("\0") if p]
        if not base:
            fuori += [p for p in git(radice, "ls-files", "-z").split("\0") if p]
    return sorted(set(fuori))


def aggiunte(radice: Path, rel: str, stage: bool) -> str:
    """Le righe aggiunte a un file nel perimetro; per un file non tracciato, tutto il file."""
    tracciato = bool(git(radice, "ls-files", "--", rel).strip())
    if not tracciato or not ha_head(radice):
        if stage:
            return git(radice, "show", ":" + rel) if tracciato else ""
        f = radice / rel
        return f.read_text(encoding="utf-8", errors="replace") if f.is_file() else ""
    diff = git(radice, "diff", *(["--cached"] if stage else ["HEAD"]), "-U0", "--", rel)
    return "\n".join(r[1:] for r in diff.splitlines() if r.startswith("+") and not r.startswith("+++"))


def leggi(radice: Path, rel: str) -> str:
    f = radice / rel
    return f.read_text(encoding="utf-8", errors="replace") if f.is_file() else ""


def e_prova(p: PurePosixPath) -> bool:
    """Una prova o un file di supporto alle prove. Un test-*.py fuori da tests/ è un controllo."""
    return p.name.startswith("test_") or any(x in SALTA_CARTELLE for x in p.parts[:-1])


def classifica(rel: str, template: bool, sistema: set[str], modelli: set[str]) -> dict | None:
    """Riconduce un file alla sua unità, o None se il file non è uno strumento né una skill."""
    p = PurePosixPath(rel)
    parti = p.parts
    if e_prova(p) or p.name.endswith((".esempio.sh", ".example.sh")) or parti[0] == ".agents":
        return None
    codice = p.suffix in CODICE
    if template:
        if parti[:2] == (".claude", "skills") and len(parti) > 3:
            if codice:
                return {"tipo": "strumento", "file": rel, "skill": parti[2], "pacchetto": None}
            return {"tipo": "skill", "nome": parti[2], "pacchetto": None, "file": rel}
        if parti[:2] == (".claude", "templates") and len(parti) > 3:
            pacchetto = None if parti[2] == "tools" else parti[2]
            if pacchetto and len(parti) > 5 and parti[3] == "skills":
                if codice:
                    return {"tipo": "strumento", "file": rel, "skill": parti[4], "pacchetto": pacchetto}
                return {"tipo": "skill", "nome": parti[4], "pacchetto": pacchetto, "file": rel}
            if codice:
                return {"tipo": "strumento", "file": rel, "skill": None, "pacchetto": pacchetto}
            return None
        if parti[0] == "tools" and codice and p.name not in modelli:
            return {"tipo": "strumento", "file": rel, "skill": None, "pacchetto": None}
        return None
    if parti[:2] == (".claude", "templates"):
        return None
    if parti[:2] == (".claude", "skills") and len(parti) > 3:
        if parti[2] in sistema:
            return None
        if codice:
            return {"tipo": "strumento", "file": rel, "skill": parti[2], "pacchetto": None}
        return {"tipo": "skill", "nome": parti[2], "pacchetto": None, "file": rel}
    if parti[0] in ("tools", "scripts") and codice and p.name not in modelli:
        return {"tipo": "strumento", "file": rel, "skill": None, "pacchetto": None}
    return None


def file_del_repository(radice: Path) -> list[str]:
    """Tracciati più non tracciati e non ignorati: ciò che il repository contiene davvero."""
    return [p for p in git(radice, "ls-files", "-co", "--exclude-standard", "-z").split("\0") if p]


def nomi_modelli(tutti: list[str]) -> set[str]:
    """Nomi degli strumenti che esistono sotto .claude/templates/: le loro copie altrove non sono nuove."""
    return {PurePosixPath(p).name for p in tutti
            if p.startswith(".claude/templates/") and PurePosixPath(p).suffix in CODICE}


def nomi_skill_pacchetti(tutti: list[str]) -> set[str]:
    """Le skill che i pacchetti del template portano: in un progetto sono copie, non skill proprie."""
    return {PurePosixPath(p).parts[4] for p in tutti
            if len(PurePosixPath(p).parts) > 5 and PurePosixPath(p).parts[:2] == (".claude", "templates")
            and PurePosixPath(p).parts[3] == "skills"}


def corpus_prove(radice: Path, tutti: list[str]) -> dict[str, str]:
    """Il testo di ogni prova del repository, in cui si cerca il nome di uno strumento.

    Valgono le prove (tests/, test_*) e i controlli test-*.py, che lanciano l'autotest di
    altri strumenti; il file stesso si esclude al momento del confronto, perché un controllo
    che nomina sé stesso nel docstring non è la prova di niente.
    """
    testi = {}
    for rel in tutti:
        p = PurePosixPath(rel)
        if (p.suffix in CODICE and (e_prova(p) or p.name.startswith("test-"))
                and "fixtures" not in p.parts and not rel.startswith("_notes/")):
            testi[rel] = leggi(radice, rel)
    return testi


def nominato(nome: str, testo: str) -> bool:
    return re.search(r"(?<![\w.-])" + re.escape(nome) + r"(?![\w-])", testo) is not None


def skill_nominata(nome: str, testo: str) -> bool:
    n = re.escape(nome)
    return re.search(r"(skills/" + n + r"(?![\w-])|`" + n + r"`|\bskill\s+" + n + r"(?![\w-]))", testo, re.I) is not None


def esamina(radice: Path, stage: bool = False) -> dict:
    radice = radice.resolve()
    template = (radice / MARCATORE_TEMPLATE).is_file()
    try:
        voci = json.loads(leggi(radice, VOCI) or "{}")
    except ValueError:
        voci = {}
    sistema = {k.split(":", 1)[1] for k in voci if k.startswith("skill:")}
    tutti = file_del_repository(radice)
    if not template:
        sistema |= nomi_skill_pacchetti(tutti)
    modelli = nomi_modelli(tutti)
    unita: dict[str, dict] = {}
    for rel in cambiati(radice, stage):
        u = classifica(rel, template, sistema, modelli)
        if not u:
            continue
        chiave = u["file"] if u["tipo"] == "strumento" else f"skill:{u['pacchetto'] or ''}:{u['nome']}"
        unita.setdefault(chiave, {**u, "file": []})["file"].append(rel)
    log = aggiunte(radice, WORKLOG, stage)
    try:
        matrice = json.loads(leggi(radice, MATRICE) or "{}")
    except ValueError:
        matrice = {}
    testo_matrice = json.dumps(matrice.get("funzionalita") or [], ensure_ascii=False)
    coperti = set(matrice.get("copertura_speciale") or {}) | set(matrice.get("strumenti_condivisi") or [])
    righe = {r.get("id") for r in matrice.get("funzionalita") or []}
    riferimento, readme_tools = leggi(radice, RIFERIMENTO), leggi(radice, README_TOOLS)
    catalogo, testo_voci = leggi(radice, CATALOGO), json.dumps(voci, ensure_ascii=False)
    indice_progetto = leggi(radice, "CLAUDE.md") + leggi(radice, "AGENTS.md") + leggi(radice, "tools/README.md")
    prove: dict[str, str] | None = None
    lacune, avvisi, esaminate = [], [], []
    for chiave, u in sorted(unita.items()):
        mancano = []
        if u["tipo"] == "strumento":
            rel = u["file"][0]
            nome = PurePosixPath(rel).name
            esaminate.append(rel)
            if u["skill"]:
                cartella = (f".claude/templates/{u['pacchetto']}/skills/{u['skill']}" if u["pacchetto"]
                            else f".claude/skills/{u['skill']}")
                md = "".join(leggi(radice, f.relative_to(radice).as_posix())
                             for f in (radice / cartella).glob("*.md"))
                if not nominato(nome, md):
                    mancano.append(f"indice: nessun .md di {cartella} nomina {nome}")
                if not template and not (radice / ".agents/skills" / u["skill"] / "SKILL.md").is_file():
                    mancano.append(f"parità: manca il wrapper .agents/skills/{u['skill']}/SKILL.md")
            elif template:
                # Sotto CARTELLE_PARITA vale solo ciò che accetta verifica-parita.py; altrove
                # basta una riga che nomini lo strumento, e la mancanza è un avviso.
                riga = rel in coperti or rel in testo_matrice
                if rel not in coperti and str(PurePosixPath(rel).parent) in CARTELLE_PARITA:
                    mancano.append(f"parità: {rel} non è in copertura_speciale, in strumenti_condivisi né in una riga di {MATRICE}")
                elif not riga and "hooks" in PurePosixPath(rel).parts:
                    # Uno script di hook diventa hook di progetto, e Codex lo riceve dal ponte.
                    if "hook-progetto" not in righe:
                        mancano.append(f"parità: {MATRICE} non ha la riga hook-progetto che porta gli hook a Codex")
                elif not riga:
                    avvisi.append(f"{rel}: nessuna riga di parità lo nomina; verifica-parita.py la chiede solo "
                                  f"sotto {' e '.join(CARTELLE_PARITA)}, quindi qui è un avviso")
                if u["pacchetto"]:
                    readme = leggi(radice, f".claude/templates/{u['pacchetto']}/README.md")
                    if not any(nominato(nome, t) for t in (readme, catalogo, testo_voci)):
                        mancano.append(f"indice: {nome} non è nel README di {u['pacchetto']}, in PACKAGES.md né in riferimento-voci.json")
                elif not (f"`{nome}`" in riferimento or nominato(nome, readme_tools)):
                    mancano.append(f"indice: {nome} non è in {RIFERIMENTO} (rigenerare con riferimento.py --scrivi) né in {README_TOOLS}")
            elif not nominato(nome, indice_progetto):
                mancano.append(f"indice: {nome} non è nominato da CLAUDE.md, AGENTS.md né tools/README.md")
            if not (nome.startswith("test-") or ACCETTA_AUTOTEST.search(leggi(radice, rel))):
                if prove is None:
                    prove = corpus_prove(radice, tutti)
                stem = PurePosixPath(nome).stem
                altre = "\n".join(t for r, t in prove.items() if r != rel)
                if not any(nominato(n, altre) for n in {nome, stem, stem.replace("-", "_")}):
                    mancano.append("prova: niente --autotest e nessuna prova ne cita il nome")
            if not nominato(nome, log):
                mancano.append(f"work-log: le righe aggiunte a {WORKLOG} non nominano {nome}")
        else:
            nome, pacchetto = u["nome"], u["pacchetto"]
            etichetta = f"skill {pacchetto + '/' if pacchetto else ''}{nome}"
            esaminate.append(etichetta)
            if pacchetto:
                if "skill" not in righe:
                    mancano.append(f"parità: {MATRICE} non ha la riga skill che copre le skill di pacchetto")
                if f"pacchetto:{pacchetto}" not in voci:
                    mancano.append(f"indice: manca la voce pacchetto:{pacchetto} in {VOCI}")
            else:
                if not (radice / ".agents/skills" / nome / "SKILL.md").is_file():
                    mancano.append(f"parità: manca il wrapper .agents/skills/{nome}/SKILL.md (sync-codex-skills.py)")
                if template and f"skill:{nome}" not in voci:
                    mancano.append(f"indice: manca la voce skill:{nome} in {VOCI}")
                if not template and not skill_nominata(nome, indice_progetto):
                    mancano.append(f"indice: la skill {nome} non è nominata da CLAUDE.md né da AGENTS.md")
            distintivi = {PurePosixPath(f).name for f in u["file"]} - NOMI_COMUNI
            if not skill_nominata(nome, log) and not any(nominato(d, log) for d in distintivi):
                mancano.append(f"work-log: le righe aggiunte a {WORKLOG} non nominano la skill {nome}")
        lacune += [(esaminate[-1], m) for m in mancano]
    # Lezioni nuove nel perimetro.
    if (radice / LEZIONI).is_file():
        nuove = VOCE_LEZIONE.findall(aggiunte(radice, LEZIONI, stage))
        try:
            recepite = json.loads(leggi(radice, RECEPITE) or "[]")
        except ValueError:
            recepite = []
        progetto = radice.name
        impronta = hashlib.sha256(progetto.encode("utf-8")).hexdigest()[:12]
        chiuse = {r.get("id") for r in recepite if r.get("progetto") in (impronta, progetto)}
        for ident in nuove:
            if ident in chiuse:
                continue
            avvisi.append(f"lezione {ident} nuova e non ancora recepita dal template: la raccoglie lezioni-template.py raccogli")
            if not re.search(r"\*\*Template:\*\*[^\n]*" + re.escape(ident) + r"(?!\d)", log):
                lacune.append((ident, f"work-log: le righe aggiunte a {WORKLOG} non citano {ident} nel campo **Template:**"))
    return {"template": template, "stage": stage, "esaminate": esaminate, "lacune": lacune, "avvisi": avvisi}


def stampa(e: dict) -> int:
    for chi, cosa in e["lacune"]:
        print(f"LACUNA {chi}: {cosa}")
    for a in e["avvisi"]:
        print(f"AVVISO {a}")
    perimetro = "stage" if e["stage"] else "albero di lavoro"
    print(f"nuovi-strumenti: {len(e['esaminate'])} unità nel perimetro ({perimetro}), "
          f"{len(e['lacune'])} lacune, {len(e['avvisi'])} avvisi")
    return 1 if e["lacune"] else 0


# --------------------------------------------------------------------------- autotest

def scrivi(radice: Path, rel: str, testo: str) -> None:
    f = radice / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(testo, encoding="utf-8", newline="\n")


def autotest() -> int:
    falliti = []

    def caso(nome: str, ok: bool, dettaglio: str = "") -> None:
        print(("ok      " if ok else "FALLITO ") + nome + ("" if ok else "  " + dettaglio))
        if not ok:
            falliti.append(nome)

    with tempfile.TemporaryDirectory(prefix="nuovi-strumenti-") as tmp:
        base = Path(tmp)
        senza_hook = base / "senza-hook"
        senza_hook.mkdir()

        def repo(nome: str, template: bool) -> Path:
            r = base / nome
            r.mkdir()
            for a in (("init", "-q"), ("config", "user.name", "prova"), ("config", "user.email", "prova@example.invalid"),
                      ("config", "core.hooksPath", str(senza_hook)), ("config", "core.autocrlf", "false")):
                git(r, *a)
            scrivi(r, WORKLOG, "# Work-log\n\n## 2026-01-01 - Inizio\n\nNiente su vecchio.py.\n")
            scrivi(r, MATRICE, json.dumps({"funzionalita": [{"id": "skill"}], "copertura_speciale": {},
                                        "strumenti_condivisi": []}))
            scrivi(r, VOCI, json.dumps({"skill:base": {}, "pacchetto:pkg": {}}))
            scrivi(r, RECEPITE, "[]")
            scrivi(r, RIFERIMENTO, "# Riferimento\n")
            scrivi(r, ".claude/skills/base/SKILL.md", "---\nname: base\n---\n")
            scrivi(r, ".agents/skills/base/SKILL.md", "x\n")
            scrivi(r, ".claude/templates/tools/vecchio.py", "print(1)\n")
            if template:
                scrivi(r, MARCATORE_TEMPLATE, "x\n")
            else:
                scrivi(r, "CLAUDE.md", "# Progetto\n")
                scrivi(r, LEZIONI, "# Lezioni\n\nAdottato il: 2026-01-01\n")
            git(r, "add", "-A")
            git(r, "commit", "-q", "-m", "base")
            return r

        def lacune(r: Path, stage: bool = False) -> list[str]:
            return [c for _, c in esamina(r, stage)["lacune"]]

        t = repo("template", True)
        scrivi(t, ".claude/templates/tools/nuovo.py", "import sys\nif sys.argv[1:] == [\"--autotest\"]:\n    pass\n")
        scrivi(t, MATRICE, json.dumps({"funzionalita": [{"id": "skill"}], "copertura_speciale":
                                      {".claude/templates/tools/nuovo.py": "skill"}, "strumenti_condivisi": []}))
        scrivi(t, RIFERIMENTO, "# Riferimento\n| `nuovo.py` | prova |\n")
        scrivi(t, WORKLOG, leggi(t, WORKLOG) + "\n## 2026-01-02 - Nuovo\n\nAggiunto nuovo.py.\n")
        lt = lacune(t)
        caso("template: strumento completo senza lacune", lt == [], str(lt))

        scrivi(t, MATRICE, json.dumps({"funzionalita": [{"id": "skill"}], "copertura_speciale": {},
                                      "strumenti_condivisi": []}))
        lt = lacune(t)
        caso("mutazione: tolta la riga di parità", len(lt) == 1 and lt[0].startswith("parità"), str(lt))
        scrivi(t, MATRICE, json.dumps({"funzionalita": [{"id": "skill", "prova_claude": [
            "python", ".claude/templates/tools/nuovo.py", "--autotest"]}], "copertura_speciale": {},
            "strumenti_condivisi": []}))
        lt = lacune(t)
        caso("parità: citato solo nella prova di un'altra riga non basta, come per verifica-parita.py",
             len(lt) == 1 and lt[0].startswith("parità"), str(lt))
        scrivi(t, MATRICE, json.dumps({"funzionalita": [{"id": "skill"}], "copertura_speciale": {},
                                      "strumenti_condivisi": [".claude/templates/tools/nuovo.py"]}))

        scrivi(t, RIFERIMENTO, "# Riferimento\n")
        lt = lacune(t)
        caso("mutazione: tolta la voce dell'indice", len(lt) == 1 and lt[0].startswith("indice"), str(lt))
        scrivi(t, README_TOOLS, "# tools\n\n## nuovo.py\n\nChe cosa fa.\n")

        scrivi(t, ".claude/templates/tools/nuovo.py", "import sys\n")
        lt = lacune(t)
        caso("mutazione: tolto --autotest senza prova", len(lt) == 1 and lt[0].startswith("prova"), str(lt))
        scrivi(t, ".claude/templates/tools/nuovo.py", "import sys\n# lanciare con --autotest\n")
        lt = lacune(t)
        caso("--autotest solo in un commento non è una prova", len(lt) == 1 and lt[0].startswith("prova"), str(lt))
        scrivi(t, ".claude/templates/tools/nuovo.py", "import sys\n")
        for testo, atteso in (('ap.add_argument("--autotest", action="store_true")', True),
                              ('ap.add_argument("--self-test", "--autotest", dest="x")', True),
                              ("if argv[:1] == ['--autotest']:", True),
                              ('if "--autotest" in sys.argv:', True),
                              ("param([switch]$Autotest)", True),
                              ('  --autotest) autotest ;;', True),
                              ('[ "$1" = "--autotest" ]', True),
                              ("if (process.argv.includes('--autotest'))", True),
                              ("verifica-parita.py|--autotest||1", False),
                              ('@{ n = "x.py"; a = @("--autotest"); solobundle = $true },', False),
                              ('subprocess.run([sys.executable, str(p), "--autotest"])', False),
                              ("# python x.py --autotest", False)):
            caso(f"accetta --autotest: {testo!r} -> {atteso}", bool(ACCETTA_AUTOTEST.search(testo)) == atteso)
        scrivi(t, ".claude/templates/tools/tests/test_nuovo.py", "# esercita nuovo.py\n")
        caso("una prova che cita il nome basta", lacune(t) == [], str(lacune(t)))

        scrivi(t, WORKLOG, "# Work-log\n\n## 2026-01-01 - Inizio\n\nNiente su vecchio.py.\n")
        lt = lacune(t)
        caso("mutazione: tolta la voce di work-log", len(lt) == 1 and lt[0].startswith("work-log"), str(lt))
        scrivi(t, WORKLOG, leggi(t, WORKLOG) + "\n## 2026-01-02 - Nuovo\n\nAggiunto nuovo.py.\n")

        caso("stage vuoto: nessuna unità", esamina(t, True)["esaminate"] == [], str(esamina(t, True)))
        git(t, "add", ".claude/templates/tools/nuovo.py")
        ls = lacune(t, True)
        caso("stage: lo strumento senza work-log nello stage è una lacuna",
             any(c.startswith("work-log") for c in ls), str(ls))
        git(t, "add", "-A")
        caso("stage: tutto nello stage, nessuna lacuna", lacune(t, True) == [], str(lacune(t, True)))

        (t / ".claude/templates/tools/vecchio.py").write_bytes(b"print(1)\r\n")
        caso("un cambio di soli fine riga non conta",
             ".claude/templates/tools/vecchio.py" not in esamina(t)["esaminate"], str(esamina(t)["esaminate"]))
        # print(1) esce dal ramo dell'if: cambia il significato, e -w non lo vedrebbe.
        scrivi(t, ".claude/templates/tools/vecchio.py", "if 1:\n    pass\n    print(1)\n")
        git(t, "commit", "-q", "-m", "rientro", "--", ".claude/templates/tools/vecchio.py")
        scrivi(t, ".claude/templates/tools/vecchio.py", "if 1:\n    pass\nprint(1)\n")
        caso("un cambio di sola indentazione conta",
             ".claude/templates/tools/vecchio.py" in esamina(t)["esaminate"], str(esamina(t)["esaminate"]))
        scrivi(t, ".claude/templates/tools/vecchio.py", "print(3)\n")
        lv = [c for chi, c in esamina(t)["lacune"] if chi.endswith("vecchio.py")]
        caso("una riga di work-log già committata non vale per un cambio nuovo",
             any(c.startswith("work-log") for c in lv), str(lv))
        scrivi(t, ".claude/templates/tools/vecchio.py", "if 1:\n    pass\n    print(1)\n")

        scrivi(t, ".claude/templates/tools/test-controllo.py", "# test-controllo.py lancia altri autotest\n")
        e = esamina(t)
        lt = [c for chi, c in e["lacune"] if chi.endswith("test-controllo.py")]
        caso("un controllo test-*.py è uno strumento: parità, indice e work-log, prova di sé",
             ".claude/templates/tools/test-controllo.py" in e["esaminate"]
             and sorted(c.split(":")[0] for c in lt) == ["indice", "parità", "work-log"], str(e))
        (t / ".claude/templates/tools/test-controllo.py").unlink()

        scrivi(t, ".claude/skills/nuova/SKILL.md", "---\nname: nuova\n---\n")
        lt = lacune(t)
        caso("skill senza wrapper, voce e work-log: tre lacune", len(lt) == 3, str(lt))
        scrivi(t, ".agents/skills/nuova/SKILL.md", "x\n")
        scrivi(t, VOCI, json.dumps({"skill:base": {}, "skill:nuova": {}, "pacchetto:pkg": {}}))
        scrivi(t, WORKLOG, leggi(t, WORKLOG) + "\nAggiunta la skill `nuova`.\n")
        caso("skill completa senza lacune", lacune(t) == [], str(lacune(t)))
        scrivi(t, ".claude/skills/base/ESEMPI-NUOVI.md", "x\n")
        lt = lacune(t)
        caso("skill di sistema cambiata senza work-log: una lacuna",
             len(lt) == 1 and lt[0].startswith("work-log"), str(lt))
        scrivi(t, WORKLOG, leggi(t, WORKLOG) + "\nAggiunto ESEMPI-NUOVI.md.\n")
        caso("skill: il work-log che nomina il file cambiato basta", lacune(t) == [], str(lacune(t)))

        scrivi(t, ".claude/templates/pkg/tools/attrezzo.py", 'import argparse\nargparse.ArgumentParser().add_argument("--autotest")\n')
        e = esamina(t)
        lt = [c for _, c in e["lacune"]]
        caso("strumento di pacchetto senza riga: avviso, più indice e work-log",
             len(lt) == 2 and any("attrezzo.py" in a for a in e["avvisi"]), str(e))
        scrivi(t, ".claude/templates/pkg/README.md", "Usa attrezzo.py.\n")
        scrivi(t, MATRICE, json.dumps({"funzionalita": [{"id": "skill"}], "copertura_speciale": {},
                                      "strumenti_condivisi": [".claude/templates/tools/nuovo.py",
                                                              ".claude/templates/pkg/tools/attrezzo.py"]}))
        scrivi(t, WORKLOG, leggi(t, WORKLOG) + "\nE attrezzo.py nel pacchetto.\n")
        caso("strumento di pacchetto completo", lacune(t) == [] and esamina(t)["avvisi"] == [], str(esamina(t)))

        scrivi(t, ".claude/templates/pkg/hooks/gancio.sh", 'case "$1" in\n  --autotest) exit 0 ;;\nesac\n')
        scrivi(t, WORKLOG, leggi(t, WORKLOG) + "\nE l'hook gancio.sh, descritto da attrezzo.py e gancio.sh.\n")
        scrivi(t, ".claude/templates/pkg/README.md", "Usa attrezzo.py e gancio.sh.\n")
        caso("hook di pacchetto senza la riga hook-progetto: lacuna di parità",
             [c[:7] for c in lacune(t)] == ["parità:"], str(lacune(t)))
        scrivi(t, MATRICE, json.dumps({"funzionalita": [{"id": "skill"}, {"id": "hook-progetto"}], "copertura_speciale": {},
                                      "strumenti_condivisi": [".claude/templates/tools/nuovo.py",
                                                              ".claude/templates/pkg/tools/attrezzo.py"]}))
        caso("hook di pacchetto coperto dalla riga hook-progetto", lacune(t) == [], str(lacune(t)))

        p = repo("progetto", False)
        scrivi(p, "tools/mio.py", "import sys\nif sys.argv[1:] == [\"--autotest\"]:\n    pass\n")
        scrivi(p, ".claude/templates/tools/vecchio.py", "print(2)\n")
        scrivi(p, "tools/vecchio.py", "print(2)\n")
        lp = lacune(p)
        caso("progetto: le copie del template restano fuori, lo strumento proprio no",
             esamina(p)["esaminate"] == ["tools/mio.py"] and len(lp) == 2, str(esamina(p)))
        scrivi(p, "CLAUDE.md", "# Progetto\n\ntools/mio.py  fa una cosa\n")
        scrivi(p, WORKLOG, leggi(p, WORKLOG) + "\n## 2026-01-02 - Mio\n\nAggiunto mio.py.\n**Template:** nessuna\n")
        caso("progetto: strumento indicizzato e raccontato", lacune(p) == [], str(lacune(p)))

        scrivi(p, LEZIONI, leggi(p, LEZIONI) + "\n## L-001 - 2026-01-02 - Una lezione\n\nTesto.\n")
        e = esamina(p)
        caso("lezione nuova non citata: lacuna e avviso",
             len(e["lacune"]) == 1 and e["lacune"][0][0] == "L-001" and len(e["avvisi"]) == 1, str(e))
        scrivi(p, WORKLOG, leggi(p, WORKLOG) + "\n## 2026-01-03 - Lezione\n\nNata la L-001.\n**Template:** nessuna\n")
        caso("lezione nominata fuori dal campo **Template:**: resta la lacuna", len(esamina(p)["lacune"]) == 1,
             str(esamina(p)))
        scrivi(p, WORKLOG, leggi(p, WORKLOG) + "\n## 2026-01-04 - Lezione\n\n**File:** x **Template:** L-001\n")
        e = esamina(p)
        caso("lezione citata: resta solo l'avviso", e["lacune"] == [] and len(e["avvisi"]) == 1, str(e))
        impronta = hashlib.sha256(b"progetto").hexdigest()[:12]
        scrivi(p, RECEPITE, json.dumps([{"progetto": impronta, "id": "L-001"}]))
        caso("lezione recepita: nessun avviso", esamina(p)["avvisi"] == [], str(esamina(p)))

        scrivi(p, ".claude/skills/base/SKILL.md", "x\n")
        caso("progetto: una skill di sistema è del template",
             not any("base" in x for x in esamina(p)["esaminate"]), str(esamina(p)["esaminate"]))
        scrivi(p, ".claude/templates/pkg/skills/devil/SKILL.md", "---\nname: devil\n---\n")
        scrivi(p, ".claude/skills/devil/SKILL.md", "---\nname: devil\n---\n")
        caso("progetto: una skill di pacchetto installata è del template",
             not any("devil" in x for x in esamina(p)["esaminate"]), str(esamina(p)["esaminate"]))

        (base / "non-git").mkdir()
        try:
            esamina(base / "non-git")
            caso("fuori da git: errore dichiarato", False, "nessun errore")
        except ErroreGit:
            caso("fuori da git: errore dichiarato", True)

    print(f"nuovi-strumenti autotest: {'tutto verde' if not falliti else str(len(falliti)) + ' falliti'}")
    return 1 if falliti else 0


def main(argv=None) -> int:
    for flusso in (sys.stdout, sys.stderr):
        if hasattr(flusso, "reconfigure"):
            flusso.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--radice", default=".", help="radice del repository, predefinita la cartella corrente")
    ap.add_argument("--stage", action="store_true", help="guarda solo lo stage, cioè il prossimo commit")
    ap.add_argument("--autotest", action="store_true")
    a = ap.parse_args(argv)
    if a.autotest:
        return autotest()
    try:
        return stampa(esamina(Path(a.radice), a.stage))
    except ErroreGit as e:
        print(f"nuovi-strumenti: git non risponde: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
