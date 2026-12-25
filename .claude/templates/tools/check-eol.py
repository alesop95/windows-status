#!/usr/bin/env python3
"""Segnala i file di testo con fini riga miste, ossia CRLF e LF nello stesso file.

Perche' serve. La convenzione Markdown di questo progetto prescrive di conservare la
fine riga di ciascun file, CRLF o LF, e lo strumento md-unwrap la rispetta per
contratto. Ne segue che l'albero contiene legittimamente file con entrambe le
convenzioni, e che nessuno degli altri controlli si accorge se un file le mescola:
md-unwrap conserva e non pretende coerenza interna, il rendering a video e' identico,
e la catena tipografica guarda i caratteri e non le interruzioni.

Un file misto non e' un problema estetico. Con core.autocrlf a false e senza
.gitattributes, come in questo repository, git registra le fini riga cosi' come sono
sul disco: il file misto entra nella storia, e alla prima riscrittura da parte di
qualunque strumento le interruzioni si uniformano, trasformando una modifica di due
righe in una modifica dell'intero file. Il difetto e' stato introdotto per davvero il
2026-09-08 inserendo blocchi scritti con LF in due file CRLF, ed e' documentato in
MS-063 di docs/OPERATIONS-LOG.md.

Cosa NON fa. Non impone una convenzione e non converte niente: e' di sola lettura, e
la decisione su quale fine riga tenere resta di chi conosce il file. Le fixture di
prova di md-unwrap sono escluse perche' sono miste di proposito, dato che servono a
dimostrare che lo strumento le conserva.

Uso:
    python tools/check-eol.py              controlla la cartella corrente
    python tools/check-eol.py <percorso>   controlla un file o una cartella
    python tools/check-eol.py --dettaglio  elenca anche i file coerenti, con il formato

Esce con codice 1 se almeno un file risulta misto, 0 altrimenti.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

# Estensioni di testo su cui la fine riga conta. I binari non entrano.
ESTENSIONI = {".md", ".py", ".sh", ".ps1", ".json", ".txt", ".toml", ".yml", ".yaml", ".cfg"}

# Cartelle da non percorrere: metadati di git, materiale locale non versionato,
# e le fixture di md-unwrap, che sono miste di proposito.
CARTELLE_ESCLUSE = {".git", "_notes", "__pycache__", "node_modules", "fixtures", ".venv", "venv"}


def conta(percorso: Path) -> tuple[int, int]:
    """Numero di interruzioni CRLF e LF isolate in un file."""
    dati = percorso.read_bytes()
    crlf = dati.count(b"\r\n")
    lf = dati.count(b"\n") - crlf
    return crlf, lf


# Caratteri di controllo che in un file di testo non ci devono stare: tutti i C0 tranne
# tabulazione, ritorno a capo e avanzamento riga, il DEL, e i C1 nella forma in cui li
# scrive UTF-8. Nascono da una scrittura per script in cui una barra rovesciata e' stata
# letta come sequenza di escape: lo strumento non segnala niente, il diff mostra una riga
# cambiata come le altre, e il difetto resta finche' qualcuno non legge quei byte.
# Lezione L-007 di un progetto istanziato, 2026-11-09, tre volte su tre file in una sessione.
CONTROLLO = set(range(0, 32)) - {9, 10, 13} | {127}


def controlli(percorso: Path) -> list:
    """Posizioni dei caratteri di controllo trovati, con il loro codice."""
    # Non si passa da splitlines(): quella spezza anche su tabulazione verticale,
    # avanzamento modulo e separatori Unicode, cioe' proprio su alcuni dei caratteri
    # da trovare, che sparirebbero dal conteggio diventando interruzioni di riga.
    testo = percorso.read_text(encoding="utf-8", errors="replace")
    trovati = []
    riga = 1
    for c in testo:
        if c == "\n":
            riga += 1
            continue
        codice = ord(c)
        if codice in CONTROLLO or 0x80 <= codice <= 0x9F:
            trovati.append((riga, codice))
    return trovati


def ps1_senza_bom(percorso: Path) -> bool:
    """Uno script PowerShell con byte non ASCII e senza BOM UTF-8. Windows PowerShell 5.1 legge un
    file senza BOM con la codepage ANSI, quindi un accento o un caporale diventano due caratteri
    sbagliati, e dentro una stringa o un'espressione regolare cambiano cio' che lo script fa.
    L-089 di un progetto istanziato, 2026-12-23. Avviso e non difetto: i progetti ne hanno gia'
    alcuni, e la correzione, cioe' il BOM o il solo ASCII, la sceglie chi conosce il file."""
    if percorso.suffix.lower() != ".ps1":
        return False
    dati = percorso.read_bytes()
    return not dati.startswith(b"\xef\xbb\xbf") and any(b >= 0x80 for b in dati)


def candidati(radice: Path):
    if radice.is_file():
        yield radice
        return
    # Una cartella che porta il marcatore .md-unwrap-ignore contiene materiale esterno o
    # generato, copiato tale e quale: md-unwrap non la riformatta, e per la stessa ragione
    # non se ne pretende la coerenza delle fini riga, che appartiene alla fonte.
    marcate = {m.parent for m in radice.rglob(".md-unwrap-ignore")}
    # Un repository annidato, cioe' un sottomodulo o un clone con il proprio .git (che nel
    # sottomodulo e' un file e non una cartella), ha storia e controlli propri: le sue fini riga
    # appartengono a quel repository, non a questo. L-005 di un progetto istanziato, 2026-12-16.
    marcate |= {g.parent for g in radice.rglob(".git") if g.is_file() and g.parent != radice}
    for p in sorted(radice.rglob("*")):
        # Prima i filtri sul nome, che non toccano il disco: una cartella esclusa puo'
        # contenere voci che il sistema rifiuta di leggere, come i collegamenti di un
        # pacchetto per macOS estratto su Windows, e interrogarle farebbe cadere il controllo.
        if p.suffix not in ESTENSIONI or CARTELLE_ESCLUSE & set(p.parts):
            continue
        try:
            if not p.is_file():
                continue
        except OSError:
            continue
        if any(m == p.parent or m in p.parents for m in marcate):
            continue
        yield p


SOSTITUZIONE = "\ufffd"
# Un punto interrogativo fra due lettere in prosa: la forma che lascia uno strumento che scrive in
# una codifica senza le lettere accentate. Solo nei .md, dove un indirizzo con parametri e' raro.
LETTERA_PERSA = re.compile(r"[A-Za-z\u00c0-\u00ff]\?[A-Za-z\u00c0-\u00ff]")


def codifica_persa(radice: Path) -> list:
    """Righe aggiunte rispetto a HEAD, e righe dei file nuovi, con il segno di una codifica persa.

    Dal 2026-12-23 (L-069 di un progetto istanziato): un secondo agente aveva scritto sedici righe
    con il punto interrogativo al posto delle lettere accentate, e a video sembrava un difetto di
    visualizzazione. Si guardano solo le righe nuove perche' il carattere di sostituzione compare,
    legittimo, in dati presi da fonti esterne gia' versionati. Torna (file, riga) senza mai fallire."""
    def git(*a):
        return subprocess.run(["git", "-C", str(radice), *a], capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
    if git("rev-parse", "--verify", "-q", "HEAD").returncode:
        return []
    trovate = []
    corrente = None
    for riga in git("diff", "HEAD", "-U0", "--no-color", "--no-ext-diff").stdout.splitlines():
        if riga.startswith("+++ "):
            corrente = riga[6:] if riga.startswith("+++ b/") else None
        elif riga.startswith("+") and corrente:
            trovate += [(corrente, riga[1:])] if sospetta(corrente, riga[1:]) else []
    for nome in git("ls-files", "--others", "--exclude-standard").stdout.splitlines():
        try:
            testo = (radice / nome).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        trovate += [(nome, r) for r in testo.splitlines() if sospetta(nome, r)]
    return trovate


def sospetta(nome: str, riga: str) -> bool:
    if SOSTITUZIONE in riga:
        return True
    return nome.endswith(".md") and "://" not in riga and "`" not in riga and bool(LETTERA_PERSA.search(riga))


def main() -> int:
    # Le righe con il carattere di sostituzione non si stampano su una console cp1252 senza questo.
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("percorso", nargs="?", default=".", help="file o cartella da controllare")
    ap.add_argument("--dettaglio", action="store_true", help="elenca anche i file coerenti")
    args = ap.parse_args()

    radice = Path(args.percorso)
    if not radice.exists():
        print(f"percorso inesistente: {radice}", file=sys.stderr)
        return 2

    misti: list[tuple[Path, int, int]] = []
    sporchi: list[tuple[Path, int, int]] = []
    senza_bom: list[Path] = []
    esaminati = 0
    formati = {"CRLF": 0, "LF": 0, "senza interruzioni": 0}

    for p in candidati(radice):
        esaminati += 1
        try:
            crlf, lf = conta(p)
        except OSError as e:
            print(f"  illeggibile {p}: {e}")
            continue
        try:
            if ps1_senza_bom(p):
                senza_bom.append(p)
        except OSError:
            pass
        try:
            for riga, codice in controlli(p):
                sporchi.append((p, riga, codice))
        except OSError:
            pass
        if crlf and lf:
            misti.append((p, crlf, lf))
        elif crlf:
            formati["CRLF"] += 1
            if args.dettaglio:
                print(f"  CRLF {p}")
        elif lf:
            formati["LF"] += 1
            if args.dettaglio:
                print(f"  LF   {p}")
        else:
            formati["senza interruzioni"] += 1

    for p, crlf, lf in misti:
        prevalente, minoritario = ("CRLF", "LF") if crlf > lf else ("LF", "CRLF")
        print(f"  MISTO {p}: {crlf} CRLF e {lf} LF, prevalente {prevalente}")
        print(f"        va normalizzato a {prevalente}, che e' la fine riga originale del file")

    print(
        f"{esaminati} file esaminati, {len(misti)} misti, "
        f"{formati['CRLF']} CRLF, {formati['LF']} LF, "
        f"{formati['senza interruzioni']} senza interruzioni"
    )
    for percorso, riga, codice in sporchi:
        print(f"  CONTROLLO {percorso}:{riga}: carattere U+{codice:04X} in un file di testo")
        print("        possibile escape di script: verificare la causa; in un report importato il byte puo appartenere alla fonte;")
        print("        conservare l originale prima di correggere la copia; nei testi scritti da script usare percorsi con barre in avanti")
    for percorso in senza_bom:
        print(f"  AVVISO PS1 SENZA BOM {percorso}: byte non ASCII senza BOM UTF-8, che Windows PowerShell 5.1")
        print("        legge con la codepage ANSI; salvarlo in UTF-8 con BOM oppure riportarlo al solo ASCII")
    if radice.is_dir() and (radice / ".git").exists():
        for nome, riga in codifica_persa(radice):
            print(f"  AVVISO CODIFICA PERSA {nome}: {riga.strip()[:100]}")
        if codifica_persa(radice):
            print("        una riga nuova porta il carattere di sostituzione o un ? fra due lettere: verificare i byte,")
            print("        perche' il testo originale non si recupera, e avvisare chi ha scritto perche' corregga il proprio strumento")
    if misti:
        print("Le fini riga miste entrano nella storia di git: core.autocrlf e' false e")
        print("non esiste .gitattributes, quindi git registra cio' che trova sul disco.")
    return 1 if misti or sporchi else 0


if __name__ == "__main__":
    sys.exit(main())
