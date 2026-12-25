#!/usr/bin/env python3
"""Indice delle capacità del progetto: per ogni bisogno, lo strumento e il comando.

Nato il 2026-12-22 (audit del template, M5). Gli strumenti c'erano quasi tutti, nei pacchetti
adottati, nelle skill, in `tools/` e nei server MCP, ma nessun punto letto all'apertura diceva dove
andare a pescare: l'agente ricostruiva a mano ciò che il progetto aveva già, oppure chiedeva al
proprietario. Questo strumento legge le fonti che dicono che cosa il progetto ha, e scrive
`.claude/capacita.md`, entro circa 2.500 caratteri, che `memoria-sessione.py` inietta per primo
all'apertura e dopo una compattazione e che `codex-parita.py` porta in un blocco di `AGENTS.md`.

Le fonti, tutte del progetto, così che l'indice sia lo stesso su ogni macchina e ogni account:

- `.claude/pacchetti.json`, i pacchetti adottati e lo stato delle voci della tabella dei diagrammi;
- il catalogo `.claude/templates/PACKAGES.md`, per il bisogno a cui risponde ogni pacchetto;
- il campo «come» di `.claude/templates/riferimento-voci.json`, per il comando quando il pacchetto
  non ha né una skill né uno strumento nel progetto;
- `.claude/skills` e `.agents/skills`, delle quali si elencano le sole skill proprie del progetto,
  perché quelle del template il client le annuncia già da sé;
- `tools/`, tutti gli strumenti, perché anche una copia di uno strumento del template va trovata;
- `.mcp.json`, i server dichiarati.

Le skill e i server installati sull'account non si leggono: cambiano da una macchina all'altra, e
un indice che dipende dalla macchina sarebbe in deriva a ogni apertura su un computer diverso.

    python .claude/templates/tools/capacita-progetto.py [--radice .]            stampa l'indice
    python .claude/templates/tools/capacita-progetto.py [--radice .] --scrivi   scrive .claude/capacita.md
    python .claude/templates/tools/capacita-progetto.py [--radice .] --check    esce 1 se è in deriva
    python .claude/templates/tools/capacita-progetto.py --autotest
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

QUI = Path(__file__).resolve().parent
FILE = ".claude/capacita.md"
MARCA = "<!-- generato da capacita-progetto.py: non modificare, si rigenera con --scrivi -->"
TETTO = 2500
RISERVA = 300   # lo spazio che resta agli strumenti di tools/ quando il resto è lungo
BUNDLE = ".claude/PROMPT-nuovo-progetto.md"
CODICE = {".py", ".ps1", ".sh", ".mjs", ".js"}
CERCA = "python .claude/templates/tools/cerca-pacchetto.py --progetto . <parole>"
RIGA_CATALOGO = re.compile(r"^\| `([^`]+)`(?: \(([^)]+)\))? \|")
SEPARATORE = re.compile(r"(?<!\\)\|")
COMANDO = re.compile(r"^(python3?|npx|node|uv|pipx|graphify|bash|powershell|/)")

# La tabella fissa dei diagrammi, dei grafi e della memoria: bisogno, pacchetto, comando. È fissa
# perché sono i sei bisogni che si confondono fra loro, e un pacchetto scelto per il bisogno
# sbagliato produce un artefatto che nessuno sa modificare.
DIAGRAMMI = (
    ("diagramma versionato (.mmd)", "diagrams", "node tools/render-diagrams.mjs"),
    ("diagramma modificabile o di rete (.drawio)", "drawio-skill", "skill drawio-skill"),
    ("diagramma per una pagina (HTML, SVG)", "diagram-design", "skill diagram-design"),
    ("grafo del codice o dei documenti", "graphify", "graphify . (CLI)"),
    ("impatto di un oggetto nel codice", "analisi-codice", "skill analisi-codice"),
    ("cercare nella memoria", "vault-di-progetto", "python tools/vault-progetto.py trova <parole>"),
)


def leggi_json(f: Path):
    try:
        return json.loads(f.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def magazzino(radice: Path) -> Path:
    """I modelli del template: quelli del progetto, oppure quelli accanto allo strumento."""
    proprio = radice / ".claude" / "templates"
    return proprio if (proprio / "PACKAGES.md").is_file() else QUI.parent


def decisioni(radice: Path) -> dict:
    d = leggi_json(radice / ".claude" / "pacchetti.json")
    voci = d.get("pacchetti") if isinstance(d, dict) else None
    return {k: v for k, v in voci.items() if isinstance(v, dict)} if isinstance(voci, dict) else {}


def catalogo(tpl: Path) -> dict[str, str]:
    """Nome del pacchetto -> colonna «Cosa fa» del catalogo."""
    fuori = {}
    try:
        righe = (tpl / "PACKAGES.md").read_text(encoding="utf-8").splitlines()
    except OSError:
        return fuori
    for riga in righe:
        m = RIGA_CATALOGO.match(riga)
        if m:
            celle = [c.strip() for c in SEPARATORE.split(riga)[1:-1]]
            if len(celle) >= 2:
                fuori.setdefault(m.group(1), celle[1])
    return fuori


def come(tpl: Path) -> dict[str, str]:
    d = leggi_json(tpl / "riferimento-voci.json")
    if not isinstance(d, dict):
        return {}
    return {k.split(":", 1)[1]: str(v.get("come") or "") for k, v in d.items()
            if k.startswith("pacchetto:") and isinstance(v, dict)}


def skill_del_template(radice: Path, tpl: Path) -> set[str]:
    """Le skill che arrivano dal template: di sistema, spedite e portate dai pacchetti."""
    nomi = set()
    allinea = tpl / "tools" / "allinea-dal-template.py"
    try:
        m = re.search(r"SKILL_SISTEMA\s*=\s*\[(.*?)\]", allinea.read_text(encoding="utf-8"), re.S)
        if m:
            nomi.update(re.findall(r'"([^"]+)"', m.group(1)))
    except OSError:
        pass
    spediti = leggi_json(tpl / "fonti-a-monte.json")
    if isinstance(spediti, dict):
        nomi.update((spediti.get("spediti") or {}).get("skills") or [])
    for d in tpl.glob("*/skills/*"):
        if d.is_dir():
            nomi.add(d.name)
    # il template stesso, riconosciuto dal marcatore che usa check-raggiungibilita: le sue skill
    # sono quelle che spedisce, non skill proprie
    if (radice / BUNDLE).is_file():
        nomi.update(p.name for p in (radice / ".claude" / "skills").glob("*") if p.is_dir())
    return nomi


def skill_progetto(radice: Path) -> set[str]:
    fuori = set()
    for base in (".claude/skills", ".agents/skills"):
        fuori.update(p.parent.name for p in (radice / base).glob("*/SKILL.md"))
    return fuori


def strumenti(radice: Path) -> list[str]:
    """Gli strumenti di tools/, senza le prove e i moduli importati da altri strumenti, che non si
    lanciano da soli: un nome con il trattino basso è un modulo, uno che comincia con test una prova."""
    d = radice / "tools"
    if not d.is_dir():
        return []
    return sorted(p.name for p in d.iterdir() if p.is_file() and p.suffix in CODICE and e_strumento(p.name))


def e_strumento(nome: str) -> bool:
    stem = Path(nome).stem
    return not stem.lower().startswith("test") and "_" not in stem


def server_mcp(radice: Path) -> list[str]:
    d = leggi_json(radice / ".mcp.json")
    s = d.get("mcpServers") if isinstance(d, dict) else None
    return sorted(s) if isinstance(s, dict) else []


def bisogno(cosa_fa: str, massimo: int = 48) -> str:
    """La prima proposizione della colonna «Cosa fa», senza markup, entro massimo caratteri."""
    t = re.sub(r"[`*]", "", cosa_fa)
    t = re.split(r"[,;:(]|\. ", t, maxsplit=1)[0].strip().rstrip(".")
    if len(t) > massimo:
        t = t[:massimo].rsplit(" ", 1)[0] + "…"
    return t[:1].lower() + t[1:] if t[:2] != t[:2].upper() else t


def lancio(nome_file: str) -> str:
    if nome_file.endswith((".mjs", ".js")):
        return "node tools/" + nome_file
    if nome_file.endswith(".sh"):
        return "bash tools/" + nome_file
    if nome_file.endswith(".ps1"):
        return "powershell -File tools/" + nome_file
    return "python tools/" + nome_file


def comando(nome: str, radice: Path, tpl: Path, testo_come: str, presenti: set[str], skill: set[str]) -> str:
    """Il modo di usare un pacchetto adottato, dal più diretto: skill, strumento, comando del «come»."""
    if nome in skill:
        return "skill `%s`" % nome
    portati = sorted(p.name for p in (tpl / nome / "tools").glob("*") if p.is_file() and p.name in presenti)
    if portati:
        principale = next((f for f in portati if Path(f).stem == nome), None) or \
            next((f for f in portati if not f.startswith(("test", "_")) and "_" not in Path(f).stem), portati[0])
        return "`%s`" % lancio(principale)
    sue = sorted(p.name for p in (tpl / nome / "skills").glob("*") if p.is_dir() and p.name in skill)
    if sue:
        return "skill " + ", ".join("`%s`" % s for s in sue[:3]) + (" e altre %d" % (len(sue) - 3) if len(sue) > 3 else "")
    for pezzo in re.findall(r"`([^`]+)`", testo_come):
        if COMANDO.match(pezzo.strip()) and len(pezzo) <= 70:
            return "`%s`" % pezzo.strip()
    # il campo come non sempre mette il comando fra apici inversi
    m = re.search(r"\b(?:npx|python3?|node|uv|pipx) [^\s,;`]+", testo_come)
    if m:
        return "`%s`" % m.group(0).rstrip(".")
    return "voce in PACKAGES.md"


def stato_voce(nome: str, scelte: dict, skill: set[str], presenti: set[str]) -> str:
    s = (scelte.get(nome) or {}).get("stato")
    if s:
        return s
    if nome in skill:
        return "presente"
    if nome == "diagrams" and ("render-diagrams.mjs" in presenti):
        return "presente"
    if nome == "vault-di-progetto" and "vault-progetto.py" in presenti:
        return "presente"
    return "da decidere"


def genera(radice: Path) -> str:
    radice = Path(radice)
    tpl = magazzino(radice)
    scelte = decisioni(radice)
    cosa = catalogo(tpl)
    usi = come(tpl)
    skill = skill_progetto(radice)
    presenti = strumenti(radice)
    insieme = set(presenti)
    righe = ["# Indice delle capacità", MARCA, "",
             "Prima di costruire a mano si pesca qui; ciò che manca si cerca con `%s`." % CERCA,
             "", "## Diagrammi, grafi e memoria", "",
             "| Bisogno | Pacchetto | Comando | Stato |", "|---|---|---|---|"]
    for chi, pacchetto, cmd in DIAGRAMMI:
        if pacchetto == "diagrams" and "render-diagrams.mjs" not in insieme:
            cmd = "node .claude/templates/tools/render-diagrams.mjs"
        if pacchetto == "vault-di-progetto" and "vault-progetto.py" not in insieme:
            cmd = "python .claude/templates/vault-di-progetto/tools/vault-progetto.py trova <parole>"
        cmd = "skill" if cmd == "skill " + pacchetto else "`%s`" % cmd
        righe.append("| %s | `%s` | %s | %s |" % (chi, pacchetto, cmd, stato_voce(pacchetto, scelte, skill, insieme)))
    nella_tabella = {p for _b, p, _c in DIAGRAMMI}
    adottati = sorted(n for n, v in scelte.items() if v.get("stato") == "adottato" and n not in nella_tabella)
    usi_adottati = {n: comando(n, radice, tpl, usi.get(n, ""), insieme, skill) for n in adottati}
    altre = []
    proprie = sorted(skill - skill_del_template(radice, tpl))
    if proprie:
        altre += ["", "## Skill del progetto", "", ", ".join("`%s`" % s for s in proprie)]
    mcp = server_mcp(radice)
    if mcp:
        altre += ["", "## Server MCP del progetto (.mcp.json)", "", ", ".join("`%s`" % s for s in mcp)]
    # Con molti pacchetti adottati il bisogno di ciascuno non sta nel tetto: si toglie a tutti,
    # non a una parte, perché un elenco che lo dice per alcuni e non per altri sembra incompleto.
    for con_bisogno in (True, False):
        pacchetti = ["", "## Pacchetti adottati", ""] if adottati else []
        for n in adottati:
            chi = bisogno(cosa.get(n, "")) if con_bisogno else ""
            pacchetti.append(("- %s: `%s` → %s" % (chi, n, usi_adottati[n])) if chi else
                             ("- `%s` → %s" % (n, usi_adottati[n])))
        if len("\n".join(righe + pacchetti + altre)) <= TETTO - RISERVA:
            break
    righe += pacchetti + altre
    # Gli strumenti vengono per ultimi perché sono l'elenco elastico. Quelli che CLAUDE.md nomina
    # già non si ripetono: CLAUDE.md si carica a ogni sessione, e un nome detto due volte costa due
    # volte. Se gli altri non stanno nel tetto si elencano finché c'è spazio e si dichiara quanti
    # restano fuori, invece di sforare: in un progetto con centinaia di strumenti l'indice giusto
    # è tools/README.md, che lint-doc-references --inverso accetta.
    istruzioni = leggi_testo(radice / "CLAUDE.md")
    nomi = [n for n in sorted({Path(f).stem for f in presenti}, key=str.lower) if not nominato(n, istruzioni)]
    if nomi:
        testa = "\n".join(righe) + "\n\n## Strumenti in tools/ non nominati in CLAUDE.md\n\n"
        dentro = []
        for i, n in enumerate(nomi):
            resto = len(nomi) - i - 1
            coda = ", e altri %d: vanno descritti in tools/README.md" % resto if resto else ""
            if len(testa) + len(", ".join(dentro + ["`%s`" % n])) + len(coda) + 1 > TETTO:
                break
            dentro.append("`%s`" % n)
        fuori = len(nomi) - len(dentro)
        if not dentro:
            riga = "%d strumenti: vanno descritti in tools/README.md" % fuori
        else:
            riga = ", ".join(dentro) + (", e altri %d: vanno descritti in tools/README.md" % fuori if fuori else "")
        righe += ["", "## Strumenti in tools/ non nominati in CLAUDE.md", "", riga]
    return "\n".join(righe) + "\n"


def leggi_testo(f: Path) -> str:
    try:
        return f.read_text(encoding="utf-8-sig")
    except OSError:
        return ""


def nominato(nome: str, testo: str) -> bool:
    """Vero se il testo nomina lo strumento o la skill come parola intera, con o senza estensione."""
    return re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(nome), testo) is not None


def corpo(testo: str) -> str:
    """Il testo dell'indice senza il marcatore, cioè ciò che si inietta o si porta in AGENTS.md."""
    return "\n".join(r for r in testo.replace("\r\n", "\n").splitlines() if r.strip() != MARCA).strip("\n") + "\n"


def generato(f: Path) -> bool:
    try:
        return MARCA in f.read_text(encoding="utf-8-sig")
    except OSError:
        return False


def controlla(radice: Path) -> list[str]:
    f = radice / FILE
    if not f.is_file():
        return ["%s manca: si genera con --scrivi" % FILE]
    if not generato(f):
        return ["%s non porta il marcatore del generatore: è del progetto e non si confronta" % FILE]
    if f.read_text(encoding="utf-8-sig").replace("\r\n", "\n") != genera(radice):
        return ["%s è in deriva da pacchetti.json, skill, tools/ o .mcp.json: si rigenera con --scrivi" % FILE]
    return []


def scrivi(radice: Path) -> int:
    f = radice / FILE
    if f.is_file() and not generato(f):
        print("%s esiste e non porta il marcatore del generatore: non lo sovrascrivo" % FILE, file=sys.stderr)
        return 1
    nuovo = genera(radice)
    if f.is_file() and f.read_text(encoding="utf-8-sig").replace("\r\n", "\n") == nuovo:
        print("%s già allineato" % FILE)
        return 0
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(nuovo.encode("utf-8"))
    print("%s scritto, %d caratteri" % (FILE, len(nuovo)))
    return 0


# --- prove --------------------------------------------------------------------------------------

def autotest() -> int:
    esiti = []

    def caso(nome, ok, dettaglio=""):
        esiti.append(bool(ok))
        print(("ok    " if ok else "ROSSO ") + nome + ("" if ok else "  " + str(dettaglio)[:400]))

    with tempfile.TemporaryDirectory(prefix="capacita-") as t:
        r = Path(t)
        tpl = r / ".claude" / "templates"
        (tpl / "tools").mkdir(parents=True)
        (tpl / "PACKAGES.md").write_text(
            "| Pacchetto | Cosa fa | Quando | Istanza | Note |\n|---|---|---|---|---|\n"
            "| `md-unwrap` | Formatter Markdown a diff minimo, che srotola | sempre | tools | - |\n"
            "| `ccusage` | Misura il consumo dai registri locali | prima | niente | - |\n"
            "| `rifiutato` | Una cosa rifiutata | mai | niente | - |\n", encoding="utf-8")
        (tpl / "riferimento-voci.json").write_text(json.dumps({
            "pacchetto:ccusage": {"come": "Si lancia `npx ccusage@latest` per i report."}}), encoding="utf-8")
        (tpl / "tools" / "allinea-dal-template.py").write_text('SKILL_SISTEMA = [\n    "riprendi",\n]\n', encoding="utf-8")
        (tpl / "md-unwrap" / "tools").mkdir(parents=True)
        (tpl / "md-unwrap" / "tools" / "md-unwrap.py").write_text("", encoding="utf-8")
        (r / "tools").mkdir()
        (r / "tools" / "md-unwrap.py").write_text("", encoding="utf-8")
        (r / "tools" / "guardia-cv.py").write_text("", encoding="utf-8")
        for s in ("riprendi", "latex-build"):
            (r / ".claude" / "skills" / s).mkdir(parents=True)
            (r / ".claude" / "skills" / s / "SKILL.md").write_text("---\nname: %s\n---\n" % s, encoding="utf-8")
        (r / ".mcp.json").write_text(json.dumps({"mcpServers": {"serena": {}}}), encoding="utf-8")
        (r / ".claude" / "pacchetti.json").write_text(json.dumps({"versione": 1, "pacchetti": {
            "md-unwrap": {"stato": "adottato"}, "ccusage": {"stato": "adottato"},
            "rifiutato": {"stato": "rifiutato"}, "graphify": {"stato": "rifiutato"}}}), encoding="utf-8")

        testo = genera(r)
        caso("la tabella dei diagrammi c'è sempre, con le sei righe",
             all(("`%s`" % p) in testo for _b, p, _c in DIAGRAMMI), testo)
        caso("lo stato della tabella viene da pacchetti.json", "`graphify` | `graphify . (CLI)` | rifiutato" in testo, testo)
        caso("un adottato con uno strumento nel progetto ha il comando dello strumento",
             "`md-unwrap` → `python tools/md-unwrap.py`" in testo, testo)
        caso("un adottato senza strumento prende il comando dal campo come",
             "`ccusage` → `npx ccusage@latest`" in testo, testo)
        caso("un rifiutato non entra fra gli adottati", "`rifiutato` →" not in testo, testo)
        caso("le skill del template non si elencano, quelle del progetto sì",
             "`latex-build`" in testo and "`riprendi`" not in testo, testo)
        caso("ogni strumento di tools/ compare per nome", "`guardia-cv`" in testo and "`md-unwrap`" in testo, testo)
        caso("i server MCP del progetto compaiono", "`serena`" in testo, testo)
        caso("l'indice sta entro il tetto", len(testo) <= TETTO, len(testo))

        caso("senza file il controllo chiede di generarlo", controlla(r) != [])
        caso("la scrittura riesce", scrivi(r) == 0)
        caso("dopo la scrittura il controllo è verde", controlla(r) == [], controlla(r))
        prima = (r / FILE).read_bytes()
        caso("la seconda scrittura non cambia niente", scrivi(r) == 0 and (r / FILE).read_bytes() == prima)
        caso("il file scritto con CRLF da git resta allineato",
             (r / FILE).write_bytes(prima.replace(b"\n", b"\r\n")) or controlla(r) == [])
        (r / ".claude" / "pacchetti.json").write_text(json.dumps({"versione": 1, "pacchetti": {
            "md-unwrap": {"stato": "adottato"}, "ccusage": {"stato": "adottato"},
            "anti-slop": {"stato": "adottato"}}}), encoding="utf-8")
        caso("un adottato nuovo senza riga è deriva", controlla(r) != [])
        scrivi(r)
        caso("dopo la rigenerazione l'adottato nuovo ha la sua riga", "`anti-slop` →" in (r / FILE).read_text(encoding="utf-8"))
        (r / "tools" / "nuovo-strumento.py").write_text("", encoding="utf-8")
        caso("uno strumento nuovo in tools/ è deriva", controlla(r) != [])
        (r / FILE).write_text("# scritto a mano\n", encoding="utf-8")
        caso("un capacita.md scritto a mano non si sovrascrive",
             scrivi(r) == 1 and (r / FILE).read_text(encoding="utf-8") == "# scritto a mano\n")
        caso("il corpo toglie il marcatore e conserva il resto",
             MARCA not in corpo(genera(r)) and "## Diagrammi, grafi e memoria" in corpo(genera(r)))
        (r / "CLAUDE.md").write_text("Prima del commit `python tools/guardia-cv.py`.\n", encoding="utf-8")
        testo = genera(r)
        caso("uno strumento che CLAUDE.md nomina già non si ripete", "`guardia-cv`" not in testo and "`nuovo-strumento`" in testo, testo)
        caso("un nome contenuto in un altro non conta come nominato", not nominato("cv", "guardia-cv.py") and nominato("guardia-cv", "tools/guardia-cv.py"))
        caso("prove e moduli non sono strumenti", not e_strumento("test-craft.py") and not e_strumento("craft_comune.py") and e_strumento("craft-apps.py"))
        for i in range(300):
            (r / "tools" / ("strumento-numero-%03d.py" % i)).write_text("", encoding="utf-8")
        testo = genera(r)
        caso("con centinaia di strumenti l'indice resta nel tetto e dichiara quanti restano fuori",
             len(testo) <= TETTO and re.search(r"e altri \d+: vanno descritti in tools/README.md", testo), len(testo))
    print("capacita-progetto: %d prove, %d fallite" % (len(esiti), esiti.count(False)))
    return 1 if esiti.count(False) else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--radice", default=".")
    gruppo = ap.add_mutually_exclusive_group()
    gruppo.add_argument("--scrivi", action="store_true", help="scrive .claude/capacita.md")
    gruppo.add_argument("--check", action="store_true", help="esce 1 se l'indice manca o è in deriva")
    gruppo.add_argument("--autotest", action="store_true")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    if a.autotest:
        return autotest()
    radice = Path(a.radice).resolve()
    if a.scrivi:
        return scrivi(radice)
    if a.check:
        errori = controlla(radice)
        for e in errori:
            print(e)
        if not errori:
            print("%s allineato" % FILE)
        return 1 if errori else 0
    sys.stdout.write(genera(radice))
    return 0


if __name__ == "__main__":
    sys.exit(main())
