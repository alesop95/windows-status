#!/usr/bin/env python3
"""Installa sugli account i plugin che il progetto dichiara, per Claude Code e per Codex, e lo verifica.

Perché esiste. Dal 2026-12-22 il progetto dichiara i plugin del filone qualità del codice
(.claude/settings.json per Claude Code, .codex/config.toml per Codex), ma l'installazione resta
dell'account: aperto su un'altra macchina, con un altro abbonamento o un altro account, il progetto
diceva quali plugin servivano e nessuno li installava. Decisione del proprietario: ciò che il
progetto eredita dal template deve funzionare dentro il progetto, ovunque lo si apra. L'audit del
2026-12-22 ha misurato che dichiarati e installati divergevano su due account Claude su tre e su
tutti gli account Codex, senza che nessun controllo se ne accorgesse: da qui `--check`.

Come si misura l'installato. In Claude Code il registro plugins/installed_plugins.json della
cartella dell'account; vale una voce con scope user, oppure con scope project o local legata a
questo progetto, perché un'installazione di progetto fatta altrove qui non carica niente. In Codex
la cartella di versione plugins/cache/<marketplace>/<plugin>/<versione> più la tabella
[plugins."<id>"] nel config.toml dell'account, cioè le due cose che `codex plugin add` scrive
(misurato con Codex 0.172 il 2026-12-22). Dopo un'installazione Codex la verifica passa anche da
`codex plugin list --json`.

Come si installa. Claude: `claude plugin install <nome> --marketplace <repo> -y` per ciascun plugin
mancante. Codex, dalla cartella del progetto: `codex plugin marketplace add <repo>` per i marketplace
che la CLI non vede, `codex plugin marketplace upgrade`, `codex plugin add <id>` per ciascun plugin
mancante, poi `codex plugin list --json`. Misurato il 2026-12-22: Codex 0.172 legge [marketplaces] e
[plugins] dal .codex/config.toml di un progetto fidato, ma `enabled = true` da solo non installa
niente, l'installazione la fa `codex plugin add`; in un progetto non fidato nessun marketplace del
progetto è visibile, da qui il `marketplace add`. Un plugin già installato non si reinstalla, quindi
una seconda corsa non lancia nessun comando.

L'esito di un'installazione fallita si scrive in _notes/plugin-installazione.json del progetto
(livello privato, ignorato da git), una voce per account, e si toglie quando l'installazione riesce:
l'apertura successiva e `--check` lo riportano invece di lasciarlo in un registro temporaneo.

Come hook SessionStart (startup e resume) segna l'ora di apertura per l'account e, se manca
qualcosa, avvia l'installazione in un processo staccato, così l'apertura non aspetta la rete; non
riprova più di una volta al giorno per account e progetto e non fallisce mai. `--check` dice anche
quali plugin sono stati installati dopo l'apertura della sessione, che Claude Code carica solo con
/reload-plugins.

    python installa-plugin.py --hook                          (hook SessionStart, evento su stdin)
    python installa-plugin.py --stato [--tutti-gli-account]   (dice che cosa manca, esce con zero)
    python installa-plugin.py --check [--tutti-gli-account]   (come --stato, esce con 1 se manca qualcosa)
    python installa-plugin.py --installa [--tutti-gli-account] (installa ciò che manca, in primo piano)
    python installa-plugin.py --autotest
"""
from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ESITI = "_notes/plugin-installazione.json"
VARIABILI_CONTO = ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "CODEX_PONTE", "CLAUDE_PROJECT_DIR")


def client(env=os.environ) -> str:
    return "codex" if env.get("CODEX_PONTE") == "1" else "claude"


def dichiarati(radice: Path):
    """(plugin attivi, marketplace -> repo) dal settings.json del progetto, che è la fonte unica:
    il blocco di .codex/config.toml è generato dallo stesso elenco."""
    try:
        dati = json.loads((radice / ".claude/settings.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return [], {}
    voluti = [k for k, v in (dati.get("enabledPlugins") or {}).items() if v is True and "@" in k]
    repo = {}
    for nome, voce in (dati.get("extraKnownMarketplaces") or {}).items():
        sorgente = (voce or {}).get("source") or {}
        if sorgente.get("repo"):
            repo[nome] = sorgente["repo"]
    return voluti, repo


def casa_utente(env=os.environ) -> Path:
    return Path(env.get("USERPROFILE" if os.name == "nt" else "HOME") or Path.home())


def casa_corrente(cl: str, env=os.environ) -> Path:
    if cl == "codex":
        return Path(env.get("CODEX_HOME") or casa_utente(env) / ".codex")
    return Path(env.get("CLAUDE_CONFIG_DIR") or casa_utente(env) / ".claude")


def conti(cl: str, env=os.environ, tutti: bool = False) -> list[tuple[str, Path]]:
    """Gli account da guardare: quello corrente, oppure tutti quelli della macchina per i due client.
    Con --tutti-gli-account una cartella conta se porta le credenziali o un registro dei plugin; la
    cartella predefinita, che spesso esiste senza essere usata, entra comunque se è l'unica."""
    if not tutti:
        return [(cl, casa_corrente(cl, env))]
    casa = casa_utente(env)
    out: list[tuple[str, Path]] = []
    regole = (("claude", "CLAUDE_CONFIG_DIR", ".claude", (".credentials.json", ".claude.json", "plugins/installed_plugins.json")),
              ("codex", "CODEX_HOME", ".codex", ("auth.json", "config.toml")))
    for nome, variabile, base, segni in regole:
        trovati: list[Path] = []
        dichiarata = Path(env[variabile]) if env.get(variabile) else None
        candidati = ([dichiarata] if dichiarata else []) + sorted(casa.glob(base + "-account*")) + [casa / base]
        for c in candidati:
            if not c.is_dir() or any(c.resolve() == t.resolve() for t in trovati):
                continue
            if c == dichiarata or any((c / s).exists() for s in segni):
                trovati.append(c)
        if not trovati and (casa / base).is_dir():
            trovati.append(casa / base)
        out += [(nome, t) for t in trovati]
    return out


def _stesso(a: str, b: Path) -> bool:
    try:
        return bool(a) and Path(a).resolve() == b.resolve()
    except (OSError, ValueError):
        return False


def installati_claude(casa: Path, radice: Path) -> dict[str, str]:
    """id -> ora d'installazione più recente, per le voci che valgono in questo progetto."""
    try:
        dati = json.loads((casa / "plugins/installed_plugins.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out = {}
    for pid, voci in (dati.get("plugins") or {}).items():
        if not isinstance(voci, list) or not voci:
            out[pid] = ""  # forma vecchia o vuota: la chiave basta
            continue
        valide = [v for v in voci if isinstance(v, dict) and (v.get("scope") in (None, "user")
                  or (v.get("scope") in ("project", "local") and _stesso(str(v.get("projectPath") or ""), radice)))]
        if valide:
            out[pid] = max(str(v.get("lastUpdated") or v.get("installedAt") or "") for v in valide)
    return out


def installati_codex(casa: Path) -> dict[str, str]:
    cache = casa / "plugins/cache"
    try:
        config = (casa / "config.toml").read_text(encoding="utf-8-sig")
    except OSError:
        config = ""
    out = {}
    if cache.is_dir():
        for m in cache.iterdir():
            for p in (m.iterdir() if m.is_dir() else []):
                pid = f"{p.name}@{m.name}"
                if p.is_dir() and any(v.is_dir() for v in p.iterdir()) and f'[plugins."{pid}"]' in config:
                    out[pid] = ""
    return out


def installati(cl: str, casa: Path, radice: Path) -> dict[str, str]:
    return installati_codex(casa) if cl == "codex" else installati_claude(casa, radice)


def mancanti(radice: Path, cl: str, casa: Path):
    voluti, repo = dichiarati(radice)
    presenti = installati(cl, casa, radice)
    return [p for p in voluti if p not in presenti], repo


def chiave(cl: str, casa: Path) -> str:
    return f"{cl}|{casa}"


def leggi_esiti(radice: Path) -> dict:
    try:
        return json.loads((radice / ESITI).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def registra_esito(radice: Path, cl: str, casa: Path, manca: list[str], dettaglio: str, registro: str = "") -> None:
    """Scrive o toglie la voce dell'account; non crea il file per dire che va tutto bene."""
    esiti = leggi_esiti(radice)
    k = chiave(cl, casa)
    if manca:
        esiti[k] = {"client": cl, "account": str(casa), "quando": dt.datetime.now().isoformat(timespec="seconds"),
                    "mancanti": manca, "dettaglio": dettaglio[-600:], "registro": registro}
    elif k in esiti:
        del esiti[k]
    else:
        return
    f = radice / ESITI
    if not esiti:
        f.unlink(missing_ok=True)
        return
    if not f.parent.is_dir():
        return  # senza il livello privato non si scrive nel progetto
    f.write_text(json.dumps(esiti, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def esegui_cmd(cmd: list[str], env: dict, cwd: Path, log: list[str]) -> tuple[int, str]:
    log.append("$ " + " ".join(cmd))
    try:
        r = subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", stdin=subprocess.DEVNULL, timeout=900)
    except (OSError, subprocess.SubprocessError) as e:
        log.append(f"errore {e}")
        return 1, str(e)
    uscita = (r.stdout or "") + (r.stderr or "")
    log.append(uscita.rstrip())
    log.append(f"uscita {r.returncode}")
    return r.returncode, uscita


def installa_conto(radice: Path, cl: str, casa: Path, env=os.environ) -> tuple[list[str], list[str]]:
    """Installa i plugin mancanti su un account; torna (ancora mancanti, righe di registro)."""
    manca, repo = mancanti(radice, cl, casa)
    log: list[str] = []
    if not manca:
        return [], log
    figlio = dict(env)
    variabile, base = ("CODEX_HOME", ".codex") if cl == "codex" else ("CLAUDE_CONFIG_DIR", ".claude")
    # La cartella predefinita si raggiunge lasciando la variabile vuota, come faceva la versione
    # precedente: in Claude Code CLAUDE_CONFIG_DIR=~/.claude non equivale a nessun valore, perché
    # sposta la configurazione globale da ~/.claude.json a ~/.claude/.claude.json.
    if _stesso(env.get(variabile, ""), casa):
        pass
    elif _stesso(str(casa), casa_utente(env) / base):
        figlio.pop(variabile, None)
    else:
        figlio[variabile] = str(casa)
    exe = shutil.which(cl, path=figlio.get("PATH"))
    if not exe:
        log.append(f"il comando `{cl}` non è nel PATH")
        return manca, log
    if cl == "codex":
        _, elenco = esegui_cmd([exe, "plugin", "marketplace", "list"], figlio, radice, log)
        visti = {r.split()[0] for r in elenco.splitlines() if r.strip()}
        for mercato in sorted({p.split("@", 1)[1] for p in manca}):
            if mercato not in visti and mercato in repo:
                esegui_cmd([exe, "plugin", "marketplace", "add", repo[mercato]], figlio, radice, log)
        esegui_cmd([exe, "plugin", "marketplace", "upgrade"], figlio, radice, log)
        for p in manca:
            esegui_cmd([exe, "plugin", "add", p], figlio, radice, log)
        _, uscita = esegui_cmd([exe, "plugin", "list", "--json"], figlio, radice, log)
        try:
            dati, _ = json.JSONDecoder().raw_decode(uscita[uscita.index("{"):])
            elencati = {v.get("pluginId") for v in dati.get("installed", [])}
            log.append("codex plugin list, ancora assenti: " + (", ".join(p for p in manca if p not in elencati) or "nessuno"))
        except (ValueError, AttributeError):
            log.append("codex plugin list: uscita non leggibile")
    else:
        for p in manca:
            nome, mercato = p.split("@", 1)
            cmd = [exe, "plugin", "install", p, "-y"]
            if mercato in repo:
                cmd = [exe, "plugin", "install", nome, "--marketplace", repo[mercato], "-y"]
            esegui_cmd(cmd, figlio, radice, log)
    dopo, _ = mancanti(radice, cl, casa)
    return dopo, log


def installa(radice: Path, env=os.environ, tutti: bool = False, registro: str = "") -> int:
    rossi = 0
    for cl, casa in conti(client(env), env, tutti):
        dopo, log = installa_conto(radice, cl, casa, env)
        # Prima si registra e poi si stampa, e anche quando non c'era niente da fare: così un errore
        # di stampa non perde l'esito, e un esito vecchio sparisce se i plugin sono arrivati per altra via.
        registra_esito(radice, cl, casa, dopo, "\n".join(log), registro)
        if log:
            print("\n".join(log))
        print(f"{'ok   ' if not dopo else 'manca'} {cl} {casa}: " + (", ".join(dopo) or "plugin del progetto installati"))
        rossi += 1 if dopo else 0
    return 1 if rossi else 0


def timbro(radice: Path, cl: str, casa: Path) -> Path:
    k = hashlib.sha256(f"{cl}|{casa}|{radice.resolve()}".encode("utf-8")).hexdigest()[:16]
    return Path(tempfile.gettempdir()) / f"installa-plugin-{k}.json"


def leggi_timbro(t: Path) -> dict:
    try:
        return json.loads(t.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def segna_apertura(radice: Path, cl: str, casa: Path, quando: str | None = None) -> None:
    t = timbro(radice, cl, casa)
    dati = leggi_timbro(t)
    dati["aperta"] = quando or dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    t.write_text(json.dumps(dati), encoding="utf-8")


def da_ricaricare(radice: Path, cl: str, casa: Path) -> list[str]:
    """Plugin dichiarati installati dopo l'apertura della sessione: Claude Code li carica solo con
    /reload-plugins. Osservato su account3 il 2026-12-22, installazione delle 14:48Z a sessione aperta."""
    aperta = leggi_timbro(timbro(radice, cl, casa)).get("aperta")
    if cl != "claude" or not aperta:
        return []
    voluti, _ = dichiarati(radice)
    presenti = installati_claude(casa, radice)
    return [p for p in voluti if presenti.get(p, "") > aperta]


def rapporto(radice: Path, env=os.environ, tutti: bool = False) -> tuple[int, list[str]]:
    voluti, _ = dichiarati(radice)
    if not voluti:
        return 0, ["Il progetto non dichiara plugin."]
    esiti = leggi_esiti(radice)
    righe, rossi = [], 0
    for cl, casa in conti(client(env), env, tutti):
        manca, _ = mancanti(radice, cl, casa)
        if manca:
            rossi += 1
            righe.append(f"manca {cl} {casa}: {', '.join(manca)}")
            e = esiti.get(chiave(cl, casa))
            if e and set(e.get("mancanti") or []) & set(manca):  # un esito che non riguarda questi plugin non è la causa
                ultima = (str(e.get("dettaglio") or "").strip().splitlines() or [""])[-1][:200]
                righe.append(f"      ultima installazione fallita il {e.get('quando')}: {ultima} ({ESITI})")
            continue
        righe.append(f"ok    {cl} {casa}: {len(voluti)} plugin dichiarati e installati")
        ric = da_ricaricare(radice, cl, casa)
        if ric:
            righe.append(f"      installati dopo l'apertura della sessione: {', '.join(ric)}; se non l'hai già fatto, lancia /reload-plugins")
    if rossi:
        righe.append("Per installarli: python .claude/templates/tools/installa-plugin.py --installa"
                     + (" --tutti-gli-account" if tutti else "") + ", dalla cartella del progetto.")
    return (1 if rossi else 0), righe


def avvia(radice: Path, registro: Path) -> None:
    """Lancia --installa in un processo staccato, con l'uscita nel registro."""
    out = open(registro, "a", encoding="utf-8")
    opzioni = {"stdin": subprocess.DEVNULL, "stdout": out, "stderr": out, "cwd": str(radice)}
    if os.name == "nt":
        opzioni["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        opzioni["start_new_session"] = True
    try:
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--installa", "--radice", str(radice),
                          "--registro", str(registro)], **opzioni)
    finally:
        out.close()


def esegui(radice: Path, installa_ora: bool, env=os.environ, oggi: str | None = None) -> str:
    cl = client(env)
    casa = casa_corrente(cl, env)
    manca, _ = mancanti(radice, cl, casa)
    if not manca:
        with contextlib.suppress(OSError):
            registra_esito(radice, cl, casa, [], "")  # toglie un esito vecchio, se c'era
        return ""
    nomi = ", ".join(manca)
    if not installa_ora:
        return f"Plugin del progetto non installati su questo account ({cl}): {nomi}."
    oggi = oggi or dt.date.today().isoformat()
    t = timbro(radice, cl, casa)
    registro = t.with_suffix(".log")
    gia = leggi_timbro(t)
    if cl == "codex":
        dopo = "a installazione finita apri una sessione nuova di Codex; gli hook dei plugin si approvano con /hooks"
    else:
        dopo = "a installazione finita lancia /reload-plugins"
    a_mano = "python .claude/templates/tools/installa-plugin.py --installa, dalla cartella del progetto"
    fallita = leggi_esiti(radice).get(chiave(cl, casa))
    if gia.get("giorno") == oggi and gia.get("mancanti") == manca:
        nota = f" Ultimo esito in {ESITI}, del {fallita.get('quando')}." if fallita else ""
        return (f"Plugin del progetto non installati su questo account ({cl}): {nomi}. L'installazione automatica è già "
                f"stata tentata oggi e non è riuscita: registro {registro}.{nota} A mano: {a_mano}. "
                "ISTRUZIONE PER L'AGENTE: dillo all'utente nella prima risposta, con il registro.")
    if not shutil.which(cl, path=env.get("PATH")):
        return (f"Plugin del progetto non installati su questo account ({cl}): {nomi}, e il comando `{cl}` non è nel "
                f"PATH per installarli da qui. A mano: {a_mano}. ISTRUZIONE PER L'AGENTE: dillo all'utente nella prima risposta.")
    try:
        gia.update({"giorno": oggi, "mancanti": manca})
        t.write_text(json.dumps(gia), encoding="utf-8")
        avvia(radice, registro)
    except OSError as e:
        return f"Plugin del progetto non installati ({cl}): {nomi}; installazione non avviata ({e}). A mano: {a_mano}."
    prima = f" L'installazione precedente era fallita ({ESITI}, {fallita.get('quando')})." if fallita else ""
    return (f"Plugin del progetto non installati su questo account ({cl}): {nomi}. Installazione avviata in background, "
            f"registro {registro}; {dopo}.{prima} ISTRUZIONE PER L'AGENTE: dillo all'utente nella prima risposta.")


# Le CLI finte dell'autotest scrivono su disco ciò che scrivono le CLI vere, misurate con Claude Code
# e con Codex 0.172 il 2026-12-22: il registro installed_plugins.json, la cartella di versione nella
# cache e la tabella [plugins."<id>"] nel config.toml dell'account.
FALSA_CLI = r'''
import datetime, json, os, sys
from pathlib import Path
cl, a = sys.argv[1], sys.argv[2:]
with open(os.environ["FALSA_CHIAMATE"], "a", encoding="utf-8") as f:
    f.write(cl + " " + " ".join(a) + "\n")
if os.environ.get("FALSA_AMBIENTE"):
    with open(os.environ["FALSA_AMBIENTE"], "a", encoding="utf-8") as f:
        f.write(os.environ.get("CLAUDE_CONFIG_DIR", "<vuota>") + "\n")
if os.environ.get("FALSA_FALLISCI") == "1":
    # La CLI vera stampa simboli fuori da cp1252: si scrivono in UTF-8 come fa lei.
    sys.stdout.buffer.write("\u2718 errore simulato: rete assente \u276f\n".encode("utf-8"))
    sys.exit(1)
if cl == "claude":
    conto = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.environ.get("USERPROFILE") or os.environ["HOME"], ".claude")
    reg = Path(conto) / "plugins/installed_plugins.json"
    dati = json.loads(reg.read_text(encoding="utf-8")) if reg.is_file() else {"plugins": {}}
    nome = a[2]
    pid = nome if "@" in nome else nome + "@" + a[a.index("--marketplace") + 1].split("/")[1]
    ora = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    dati["plugins"][pid] = [{"scope": "user", "installedAt": ora, "lastUpdated": ora}]
    reg.parent.mkdir(parents=True, exist_ok=True)
    reg.write_text(json.dumps(dati), encoding="utf-8")
    sys.exit(0)
casa = Path(os.environ["CODEX_HOME"])
mk = casa / "mk.txt"
visti = mk.read_text(encoding="utf-8").split() if mk.is_file() else []
if a[:3] == ["plugin", "marketplace", "list"]:
    print("MARKETPLACE  ROOT")
    for m in visti:
        print(m + "  x")
elif a[:3] == ["plugin", "marketplace", "add"]:
    mk.write_text(" ".join(visti + [a[3].split("/")[1]]), encoding="utf-8")
elif a[:2] == ["plugin", "add"]:
    nome, m = a[2].split("@", 1)
    if m not in visti:
        print("marketplace sconosciuto")
        sys.exit(1)
    (casa / "plugins/cache" / m / nome / "1.0.0").mkdir(parents=True, exist_ok=True)
    with open(casa / "config.toml", "a", encoding="utf-8") as f:
        f.write('\n[plugins."%s"]\nenabled = true\n' % a[2])
elif a[:2] == ["plugin", "list"]:
    cache = casa / "plugins/cache"
    ids = [p.name + "@" + m.name for m in cache.iterdir() for p in m.iterdir()] if cache.is_dir() else []
    print(json.dumps({"installed": [{"pluginId": i, "installed": True, "enabled": True} for i in ids]}))
'''


def falsa_cli(cartella: Path) -> str:
    """Mette in una cartella un `claude` e un `codex` finti, da anteporre al PATH."""
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / "falsa.py").write_text(FALSA_CLI, encoding="utf-8")
    for nome in ("claude", "codex"):
        if os.name == "nt":
            (cartella / f"{nome}.cmd").write_text(f'@"{sys.executable}" "%~dp0falsa.py" {nome} %*\r\n', encoding="utf-8")
        else:
            f = cartella / nome
            f.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$(dirname "$0")/falsa.py" {nome} "$@"\n', encoding="utf-8")
            f.chmod(0o755)
    return str(cartella)


def autotest() -> int:
    casi = []
    zitto = lambda: contextlib.redirect_stdout(io.StringIO())  # noqa: E731
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        r = d / "prj"
        (r / ".claude").mkdir(parents=True)
        (r / "_notes").mkdir()
        (r / ".claude/settings.json").write_text(json.dumps({
            "enabledPlugins": {"a@m1": True, "b@m2": True, "spento@m1": False},
            "extraKnownMarketplaces": {"m1": {"source": {"source": "github", "repo": "o/m1"}},
                                       "m2": {"source": {"source": "github", "repo": "o/m2"}}}}), encoding="utf-8")
        casa = d / "utente"
        acc = casa / ".claude-account1"
        (acc / "plugins").mkdir(parents=True)
        (acc / "plugins/installed_plugins.json").write_text(json.dumps({"plugins": {
            "a@m1": [{"scope": "user", "installedAt": "2026-01-01T00:00:00.000Z"}],
            "b@m2": [{"scope": "project", "projectPath": str(d / "altro"), "installedAt": "2026-01-01T00:00:00.000Z"}]}}),
            encoding="utf-8")
        chiamate = d / "chiamate.txt"
        chiamate.write_text("", encoding="utf-8")
        n_chiamate = lambda: len(chiamate.read_text(encoding="utf-8").splitlines())  # noqa: E731
        base = {k: v for k, v in os.environ.items() if k not in VARIABILI_CONTO}
        base.update({"USERPROFILE": str(casa), "HOME": str(casa), "FALSA_CHIAMATE": str(chiamate),
                     "PATH": falsa_cli(d / "bin") + os.pathsep + os.environ.get("PATH", "")})
        env = dict(base, CLAUDE_CONFIG_DIR=str(acc))  # il CLAUDE_CONFIG_DIR finto
        m, _ = mancanti(r, "claude", acc)
        casi.append(("manca il plugin installato solo per un altro progetto", m == ["b@m2"]))
        casi.append(("il plugin spento dal progetto non si installa", "spento@m1" not in m))
        casi.append(("senza installare dice che cosa manca", "b@m2" in esegui(r, False, env)))
        segna_apertura(r, "claude", acc, "2026-06-01T00:00:00.000Z")
        with zitto():
            rc = main(["--check"], env, r)
        casi.append(("--check fallisce prima dell'installazione simulata", rc == 1))
        with zitto():
            installa(r, dict(env, FALSA_FALLISCI="1"))
        esito = leggi_esiti(r).get(chiave("claude", acc)) or {}
        casi.append(("l'installazione fallita resta scritta nel progetto",
                     esito.get("mancanti") == ["b@m2"] and "simulato" in esito.get("dettaglio", "")))
        rc, righe = rapporto(r, env)
        casi.append(("--check riporta l'installazione fallita", rc == 1 and any("fallita" in x for x in righe)))
        with zitto():
            installa(r, env)
        ultima = chiamate.read_text(encoding="utf-8").splitlines()[-1]
        casi.append(("il marketplace dichiarato passa come sorgente", "install b --marketplace o/m2" in ultima))
        with zitto():
            rc = main(["--check"], env, r)
        casi.append(("--check passa dopo l'installazione simulata", rc == 0))
        casi.append(("l'esito fallito si toglie quando l'installazione riesce", not (r / ESITI).exists()))
        _, righe = rapporto(r, env)
        casi.append(("installato a sessione aperta: si suggerisce /reload-plugins", any("/reload-plugins" in x for x in righe)))
        n = n_chiamate()
        with zitto():
            installa(r, env)
        casi.append(("una seconda corsa non lancia nessun comando", n_chiamate() == n))
        casi.append(("tutto installato: l'hook non dice e non fa niente", esegui(r, True, env) == ""))
        vecchio = {"client": "claude", "account": str(acc), "quando": "2026-01-02T00:00:00", "mancanti": ["b@m2"],
                   "dettaglio": "errore vecchio", "registro": ""}
        (r / ESITI).write_text(json.dumps({chiave("claude", acc): vecchio}), encoding="utf-8")
        with zitto():
            installa(r, env)
        casi.append(("plugin arrivati per altra via: --installa toglie l'esito vecchio", not (r / ESITI).exists()))
        (r / ESITI).write_text(json.dumps({chiave("claude", acc): vecchio}), encoding="utf-8")
        esegui(r, True, env)
        casi.append(("plugin arrivati per altra via: l'hook toglie l'esito vecchio", not (r / ESITI).exists()))
        (r / ESITI).write_text(json.dumps({chiave("claude", acc): dict(vecchio, mancanti=["altro@m1"])}), encoding="utf-8")
        (r / ".claude/settings.json").write_text(json.dumps(dict(json.loads((r / ".claude/settings.json").read_text(
            encoding="utf-8")), enabledPlugins={"a@m1": True, "b@m2": True, "nuovo@m1": True})), encoding="utf-8")
        _, righe = rapporto(r, env)
        casi.append(("un esito su altri plugin non si presenta come causa", not any("fallita" in x for x in righe)))
        (r / ".claude/settings.json").write_text(json.dumps(dict(json.loads((r / ".claude/settings.json").read_text(
            encoding="utf-8")), enabledPlugins={"a@m1": True, "b@m2": True, "spento@m1": False})), encoding="utf-8")
        (r / ESITI).unlink(missing_ok=True)

        predef = casa / ".claude"
        (predef / "plugins").mkdir(parents=True)
        ambiente = d / "ambiente.txt"
        envd = dict(base, FALSA_AMBIENTE=str(ambiente))
        with zitto():
            installa(r, envd)
        casi.append(("account predefinito: CLAUDE_CONFIG_DIR resta vuota per la CLI",
                     ambiente.read_text(encoding="utf-8").split() == ["<vuota>", "<vuota>"]))
        shutil.rmtree(predef)

        cx = casa / ".codex-account2"
        (cx / "plugins/cache/m1/a").mkdir(parents=True)
        (cx / "auth.json").write_text("{}", encoding="utf-8")
        envx = dict(base, CODEX_PONTE="1", CODEX_HOME=str(cx))
        casi.append(("in Codex una cartella di cache vuota non vale come installazione",
                     mancanti(r, "codex", cx)[0] == ["a@m1", "b@m2"]))
        with zitto():
            installa(r, envx)
        fatte = chiamate.read_text(encoding="utf-8").splitlines()[n:]
        casi.append(("in Codex: marketplace add, upgrade, plugin add, poi plugin list",
                     "codex plugin marketplace add o/m1" in fatte and "codex plugin marketplace upgrade" in fatte
                     and "codex plugin add b@m2" in fatte and fatte[-1:] == ["codex plugin list --json"]))
        with zitto():
            rc = main(["--check"], envx, r)
        casi.append(("in Codex --check passa dopo l'installazione", rc == 0))
        k = n_chiamate()
        with zitto():
            installa(r, envx)
        casi.append(("in Codex la seconda corsa non lancia nessun comando", n_chiamate() == k))

        (casa / ".claude").mkdir()
        (casa / ".claude-account2").mkdir()
        (casa / ".claude-account2/.credentials.json").write_text("{}", encoding="utf-8")
        trovati = sorted(c.name for _, c in conti("claude", base, True))
        casi.append(("--tutti-gli-account trova gli account dei due client e salta la cartella inusata",
                     trovati == [".claude-account1", ".claude-account2", ".codex-account2"]))
        rc, righe = rapporto(r, base, True)
        casi.append(("--tutti-gli-account fallisce per l'account senza plugin",
                     rc == 1 and any(x.startswith("manca claude") and ".claude-account2" in x for x in righe)))
        vuoto = d / "senza"
        vuoto.mkdir()
        casi.append(("un progetto senza dichiarazioni non fa niente", esegui(vuoto, True, env) == "" and rapporto(vuoto, env)[0] == 0))
        timbro(r, "claude", acc).unlink(missing_ok=True)
    ok = sum(1 for _, v in casi if v)
    for nome, v in casi:
        print(("ok   " if v else "KO   ") + nome)
    print(f"{ok} casi superati su {len(casi)}")
    return 0 if ok == len(casi) else 1


def main(argv=None, env=os.environ, radice: Path | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # Su Windows, con l'uscita su file o in una pipe, Python scrive in cp1252, e le CLI stampano
    # simboli che cp1252 non ha (misurato U+276F in `claude plugin marketplace list`): senza questo
    # print() solleva UnicodeEncodeError. Si cambia solo la gestione degli errori, non la codifica.
    for flusso in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):
            flusso.reconfigure(errors="replace")
    if "--autotest" in argv:
        return autotest()
    if radice is None:
        radice = Path(env.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    if "--radice" in argv:
        radice = Path(argv[argv.index("--radice") + 1])
    tutti = "--tutti-gli-account" in argv
    if "--installa" in argv:
        registro = argv[argv.index("--registro") + 1] if "--registro" in argv else ""
        return installa(radice, env, tutti, registro)
    if "--check" in argv or "--stato" in argv:
        rc, righe = rapporto(radice, env, tutti)
        print("\n".join(righe))
        return rc if "--check" in argv else 0
    try:
        if "--hook" in argv:
            try:
                evento = json.loads(sys.stdin.read() or "{}")
            except ValueError:
                evento = {}
            if evento.get("cwd") and not env.get("CLAUDE_PROJECT_DIR"):
                radice = Path(evento["cwd"])
            if str(evento.get("source") or "startup") not in ("startup", "resume"):
                return 0
            cl = client(env)
            with contextlib.suppress(OSError):
                segna_apertura(radice, cl, casa_corrente(cl, env))
            testo = esegui(radice, True, env)
        else:
            testo = esegui(radice, False, env) or "Tutti i plugin dichiarati dal progetto sono installati su questo account."
        if testo:
            print(testo)
    except Exception as e:  # noqa: BLE001 - l'hook non deve mai fermare la sessione
        print(f"installa-plugin: controllo non eseguito ({e})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
