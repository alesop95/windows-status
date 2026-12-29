#!/usr/bin/env python3
"""Nessun identificativo personale nei file che il template propaga, né in un commit di un progetto.

Perché esiste. Fino al commit 74b6f6b il template aveva una regola versionata sulle identità git
di questa macchina che conteneva, accanto al profilo di lavoro, il profilo personale: utente,
email e alias SSH. L'inizializzazione e l'allineamento copiano le regole in ogni progetto, quindi
quel profilo è finito, committato e spinto, nei repository di lavoro; il 2026-10-21 lo si è
trovato nella storia di dieci di loro, e toglierlo ha richiesto di riscriverne la storia e di
chiedere a GitHub di eliminare i riferimenti delle pull request. Lo stesso giorno si è visto che
il dato poteva entrare anche senza il template, scritto a mano nella documentazione di un
progetto. Le barriere quindi sono due.

Nel template, senza opzioni, lo strumento cerca ogni voce dell'elenco nei file tracciati sotto
`.claude/`, cioè in ciò che l'allineamento propaga; `chiudi` lo lancia e ferma il commit del
template, `allinea-tutti.ps1` lo lancia e non parte. In qualunque progetto, con `--stage`, cerca
le voci nei file in stage, letti dall'indice, e nell'identità con cui il commit verrà firmato:
`chiudi` lo lancia fra lo stage e il commit, e il passo `.githooks/pre-commit.d/identita-personali`
lo lancia nei commit manuali. In entrambi i modi esce con 1 se trova qualcosa.

L'elenco non è mai versionato, perché è esso stesso un dato personale. Si cerca, nell'ordine, in
`_notes/allineamento/identita-personali.txt` del template e in `~/.config/identita-personali.txt`
della macchina; una voce per riga, # per i commenti. Una voce può essere in chiaro, e allora si
cerca come sottostringa senza distinguere maiuscole, oppure nella forma `sha256:<impronta>` del
testo in minuscolo, e allora si confronta con l'impronta di ogni parola e di ogni indirizzo email
della riga: è la forma da usare sulle macchine di lavoro, dove il dato in chiaro non deve stare.
`--impronta <testo>` stampa la riga da aggiungere. Nel template un elenco mancante ferma, perché un
controllo senza elenco direbbe sempre pulito; in un progetto avvisa ad alta voce e non ferma, così
una macchina senza elenco non blocca ogni commit, ma lo dice a ogni commit.

Dal 2026-12-29 (L-001 di un progetto istanziato) il controllo del template cerca negli stessi file
anche i valori dei design system privati, cioe' colori e caratteri letti dal magazzino di macchina e
da `_notes/design-systems`, e i nomi delle cartelle dei progetti, letti dal registro della passata e
dalle radici della macchina. Un nome che e' anche una parola comune o un prodotto pubblico si
dichiara in `_notes/allineamento/nomi-comuni.txt`, in chiaro o come impronta. Senza magazzino il
controllo si ferma, per la stessa ragione per cui si ferma senza elenco.

    python .claude/templates/tools/test-identita-personali.py
    python .claude/templates/tools/test-identita-personali.py --stage
    python .claude/templates/tools/test-identita-personali.py --tracciati
    python .claude/templates/tools/test-identita-personali.py --impronta "testo"
    python .claude/templates/tools/test-identita-personali.py --autotest
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PERIMETRO = [".claude"]
FUORI = {"_notes", "__pycache__", ".git", "node_modules"}
ELENCHI = [Path("_notes") / "allineamento" / "identita-personali.txt", Path.home() / ".config" / "identita-personali.txt"]
QUESTO = "test-identita-personali.py"
LIMITE_BYTE = 2 * 1024 * 1024
AMMESSE = Path(".claude") / "templates" / "tools" / "identita-forme-ammesse.txt"
PERCORSO_TEMPLATE = Path.home() / ".config" / "template-claude-path.txt"
# Un percorso di un'unita' della postazione fuori dal perimetro di lavoro e' un dato personale
# quanto un indirizzo, e lo resta anche quando il nome della cartella non sta in nessun elenco. E'
# la sola forma che vale per verso: in un repository di lavoro ferma, in uno personale no, perche'
# li' citarla e' legittimo. Senza di essa una cartella nata domani non sarebbe coperta finche'
# qualcuno non ne scrivesse il nome a mano in un elenco.
FORMA_DISCO_PRIVATO = ("percorso privato", re.compile(r"[Ee]:[\\/][A-Za-z0-9._-]+"))
FORME = [
    ("indirizzo", re.compile(r"[A-Za-z0-9._%+@-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", re.I)),
    ("chiave", re.compile(r"\bid_(?:rsa|dsa|ecdsa|ed25519)[A-Za-z0-9_.-]*", re.I)),
    FORMA_DISCO_PRIVATO,
]
NON_CONTROLLATO = 2
# Le cartelle che in un progetto istanziato arrivano dal template con l'allineamento.
CONSEGNATI = (".claude/", ".agents/", "tools/")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PAROLA = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]*")
NOMI_COMUNI = Path("_notes") / "allineamento" / "nomi-comuni.txt"
# Un colore con il cancelletto, oppure sei cifre esadecimali nude se mescolano cifre e lettere:
# senza questa condizione una data o una parola come «accede» sarebbe un colore.
# shortcut: rgb() e gli otto caratteri con la trasparenza non si riconoscono, aggiungerli se un magazzino li usa.
COLORE = re.compile(r"(?:#|%23)([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})(?![0-9A-Za-z])"
                    r"|(?<![0-9A-Za-z#%])(?=[A-Fa-f]*[0-9])(?=[0-9]*[A-Fa-f])([0-9A-Fa-f]{6})(?![0-9A-Za-z])")
CARATTERE = re.compile(r"""--[\w-]*font[\w-]*\s*:\s*["']?([^"',;}(\s\d.][^"',;}(]*)["',;}]|"font_\w+"\s*:\s*"([^"]+)\"""")
CARATTERI_DI_SISTEMA = {"arial", "calibri", "cambria", "cascadia mono", "consolas", "courier new", "georgia", "helvetica",
                        "inherit", "monospace", "sans-serif", "segoe ui", "serif", "system-ui", "times new roman", "verdana"}


def impronta(testo: str) -> str:
    return "sha256:" + hashlib.sha256(testo.strip().lower().encode("utf-8")).hexdigest()


def leggi_elenco(radice: Path, esplicito: str = "", stage: bool = False) -> tuple:
    # Il controllo dei commit usa l'elenco della macchina, con il suo ambito: quello del template
    # serve a ciò che il template propaga, e non dice quali repository della macchina sono di lavoro.
    candidati = [Path(esplicito)] if esplicito else ([ELENCHI[1]] if stage else [radice / ELENCHI[0], ELENCHI[1]])
    letti = [f for f in candidati if f.is_file()]
    if not letti:
        return None, []
    if esplicito or stage:
        letti = letti[:1]
    # Nel template si leggono entrambi gli elenchi e non il primo trovato: il 2026-11-17 una voce
    # che stava solo nell'elenco della macchina, il nome del repository del template, e' arrivata
    # con la passata nei progetti di lavoro, dove il gancio di commit legge proprio quell'elenco e
    # ha rifiutato quattro commit. Il controllo del template deve fermare cio' che i progetti fermano.
    voci = []
    for f in letti:
        for r in f.read_text(encoding="utf-8").splitlines():
            r = r.strip()
            if r and not r.startswith("#") and r not in voci:
                voci.append(r)
    return letti[0], voci


def ambiti(voci: list) -> list:
    """Le righe `ambito: x` dell'elenco: frammenti di remoto o di email che rendono di lavoro un
    repository. Su una macchina che ospita anche progetti personali il controllo dei commit vale
    solo dove uno di essi compare; senza righe di ambito vale ovunque."""
    return [v.split(":", 1)[1].strip().lower() for v in voci if v.lower().startswith("ambito:") and v.split(":", 1)[1].strip()]


def voci_di_lavoro(voci: list) -> list:
    """Le righe `lavoro: x` dell'elenco: gli identificativi del profilo di lavoro. Si cercano nel
    verso opposto a quelli personali, cioe' nei repository FUORI dall'ambito di lavoro, perche' in
    un progetto personale e' l'identita' di lavoro a non doverci stare. Senza queste righe il
    controllo resta quello di prima, a senso unico."""
    return [v.split(":", 1)[1].strip() for v in voci if v.lower().startswith("lavoro:") and v.split(":", 1)[1].strip()]


def nell_ambito(radice: Path, frammenti: list) -> bool:
    if not frammenti:
        return True
    remoti = git(radice, "remote", "-v").stdout.decode("utf-8", errors="replace")
    email = git(radice, "config", "user.email").stdout.decode("utf-8", errors="replace")
    testo = (remoti + "\n" + email).lower()
    return any(f in testo for f in frammenti)


class Cercatore:
    def __init__(self, voci: list):
        voci = [v for v in voci if not v.lower().startswith(("ambito:", "lavoro:"))]
        self.chiare = [v.lower() for v in voci if not v.startswith("sha256:")]
        self.impronte = {v.lower() for v in voci if v.startswith("sha256:")}

    def trova(self, riga: str) -> bool:
        bassa = riga.lower()
        if any(v in bassa for v in self.chiare):
            return True
        if not self.impronte:
            return False
        candidati = set(EMAIL.findall(bassa))
        for parola in PAROLA.findall(bassa):
            candidati.add(parola)
            candidati.update(p for p in re.split(r"[._+-]", parola) if p)
        return any(impronta(c) in self.impronte for c in candidati)


def git(radice: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(radice), *args], capture_output=True)


def file_del_perimetro(radice: Path) -> list:
    """File tracciati e nuovi candidati al commit, esclusi i file locali ignorati
    come `settings.local.json`; fuori da un repository, tutti i file."""
    r = git(radice, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *PERIMETRO)
    if r.returncode == 0:
        return [radice / p for p in r.stdout.decode("utf-8", errors="replace").split("\0") if p]
    return [f for base in PERIMETRO for f in sorted((radice / base).rglob("*"))]


def testi_del_perimetro(radice: Path):
    for f in file_del_perimetro(radice):
        rel = f.relative_to(radice)
        if not f.is_file() or FUORI.intersection(rel.parts) or f.name in (QUESTO, AMMESSE.name):
            continue
        try:
            yield rel.as_posix(), f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue


def cerca_template(radice: Path, cercatore: Cercatore) -> list:
    return [(rel, n) for rel, testo in testi_del_perimetro(radice)
            for n, riga in enumerate(testo.splitlines(), 1) if cercatore.trova(riga)]


def colori(testo: str):
    """(colore normalizzato, posizione) per ogni colore che non sia un grigio, il bianco o il nero."""
    for m in COLORE.finditer(testo):
        c = (m.group(1) or m.group(2)).lower()
        c = c if len(c) == 6 else "".join(x * 2 for x in c)
        if not c[:2] == c[2:4] == c[4:]:
            yield c, m.start()


def valori_del_magazzino(radice: Path) -> tuple:
    """Colori e caratteri dei design system privati, e quanti file si sono letti: il magazzino di macchina
    e la sua sorgente locale. Zero file e' un magazzino assente, zero colori puo' essere una scala di grigi."""
    tinte, caratteri, letti = set(), set(), 0
    for base in (Path(os.environ.get("DESIGN_SYSTEMS_DEPOSITO") or Path.home() / ".design-systems"),
                 radice / "_notes" / "design-systems"):
        for f in base.rglob("*") if base.is_dir() else ():
            if not f.is_file() or f.stat().st_size > LIMITE_BYTE:
                continue
            grezzo = f.read_bytes()
            if b"\0" in grezzo[:8192]:
                continue
            testo = grezzo.decode("utf-8", errors="ignore")
            letti += 1
            tinte.update(c for c, _ in colori(testo))
            caratteri.update((a or b).strip() for a, b in CARATTERE.findall(testo))
    return tinte, {c for c in caratteri if len(c) > 2 and c.lower() not in CARATTERI_DI_SISTEMA}, letti


def righe(f: Path) -> list:
    testo = f.read_text(encoding="utf-8-sig") if f.is_file() else ""
    return [r.strip() for r in testo.splitlines() if r.strip() and not r.strip().startswith("#")]


def nomi_dei_progetti(radice: Path) -> set:
    """I nomi delle cartelle dei progetti: dal registro della passata, che conosce anche quelli su altre
    macchine, e dalle cartelle istanziate accanto al template e sotto le radici di questa macchina."""
    registro = radice / "_notes" / "allineamento" / "registro.json"
    percorsi = json.loads(registro.read_text(encoding="utf-8")) if registro.is_file() else {}
    nomi = {p.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1] for p in percorsi}
    for base in [radice.parent, *(Path(r) for r in righe(radice / "_notes" / "allineamento" / "radici.txt"))]:
        try:
            nomi.update(d for d in os.listdir(base) if os.path.isfile(base / d / ".claude" / "PROJECT-SYSTEM.md"))
        except OSError:
            continue
    comuni = {c.lower() for c in righe(radice / NOMI_COMUNI)}
    return {n for n in nomi if n and n != radice.name and not {n.lower(), impronta(n)} & comuni}


def cerca_privati(radice: Path, tinte: set, caratteri: set, nomi: set) -> list:
    """(file, riga, che cosa) per ogni valore di un design system e ogni nome di progetto."""
    # Un carattere di una parola sola vale fra apici: nudo sarebbe spesso una parola italiana.
    forme = [(c.lower(), "carattere di un design system privato",
              re.compile(re.escape(c) if " " in c else "[\"'`]%s[\"'`]" % re.escape(c), re.I)) for c in caratteri]
    forme += [(n.lower(), "nome di progetto", re.compile(r"(?<![\w-])%s(?![\w-])" % re.escape(n), re.I)) for n in nomi]
    # Prima la sottostringa, poi l'espressione: con cento nomi le sole espressioni costano minuti a ogni chiusura.
    segni = tinte | {segno + c[::2] for c in tinte if c[::2] == c[1::2] for segno in ("#", "%23")}
    trovate = set()
    for rel, testo in testi_del_perimetro(radice):
        basso = testo.lower()
        posizioni = []
        if any(x in basso for x in segni):
            posizioni = [(p, "colore di un design system privato") for c, p in colori(testo) if c in tinte]
        posizioni += [(m.start(), cosa) for voce, cosa, forma in forme if voce in basso for m in forma.finditer(testo)]
        trovate.update((rel, testo.count("\n", 0, p) + 1, cosa) for p, cosa in posizioni)
    return sorted(trovate)


def cerca_stage(radice: Path, cercatore: Cercatore) -> list:
    """I file in stage letti dall'indice, cioè ciò che il commit conterrà davvero, più l'identità
    con cui verrà firmato: autore e committer."""
    trovate = []
    for rel, testo in testi_in_stage(radice):
        trovate += [(rel, n) for n, riga in enumerate(testo.splitlines(), 1) if cercatore.trova(riga)]
    for var in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
        ident = git(radice, "var", var).stdout.decode("utf-8", errors="replace")
        if ident and cercatore.trova(ident.rsplit(">", 1)[0]):
            trovate.append(("identita del commit (%s)" % var.split("_")[1].lower(), 0))
    return trovate


def file_tracciati(radice: Path) -> list:
    """Tutti i file tracciati del repository, non il solo perimetro del template: serve a
    ritrovare cio' che e' entrato prima che il controllo esistesse, e che ne' `--stage` ne' il
    controllo del template rileggono mai piu'."""
    r = git(radice, "ls-files", "-z")
    if r.returncode != 0:
        return []
    return [radice / p for p in r.stdout.decode("utf-8", errors="replace").split("\0") if p]


def cerca_tracciati(radice: Path, cercatore: Cercatore) -> list:
    """Come il controllo del template ma su tutti i file tracciati, saltando i binari e i file
    molto grandi, che non contengono identita' scritte a mano e costerebbero l'intera scansione."""
    trovate = []
    for rel, testo in testi_tracciati(radice):
        trovate += [(rel, n) for n, riga in enumerate(testo.splitlines(), 1) if cercatore.trova(riga)]
    return trovate


def forme_ammesse(radice: Path) -> set:
    f = radice / AMMESSE
    if not f.is_file():
        return set()
    return {r.strip().lower() for r in f.read_text(encoding="utf-8").splitlines() if r.strip() and not r.strip().startswith("#")}


def cerca_forme(radice: Path) -> list:
    """Nel perimetro che il template propaga non entra NESSUN indirizzo e NESSUN nome di file di
    chiave che non sia un esempio dichiarato. E' il controllo che non dipende da un elenco di
    identita' note: riconosce la forma del dato invece dei colpevoli gia' schedati, quindi ferma
    anche l'indirizzo di un collega, o uno nuovo che nessuno ha pensato di censire."""
    ammesse = forme_ammesse(radice)
    return [t for rel, testo in testi_del_perimetro(radice) for t in forme_nel_testo(rel, testo, ammesse, FORME)]


def forme_nel_testo(rel: str, testo: str, ammesse: set, forme: list) -> list:
    """Le stringhe che hanno una delle forme cercate e non sono dichiarate fra gli esempi ammessi.
    La punteggiatura finale appartiene alla frase e non al valore: senza toglierla un segnaposto
    gia' dichiarato non si riconosce quando chiude un periodo."""
    trovate = []
    for n, riga in enumerate(testo.splitlines(), 1):
        for nome, forma in forme:
            for v in forma.findall(riga):
                if v.lower().rstrip("._-") not in ammesse:
                    trovate.append((rel, n, nome))
    return trovate


def testi_in_stage(radice: Path):
    """I file in stage letti dall'indice, cioe' il contenuto che il commit avra' davvero.

    I binari si saltano come in `testi_tracciati`: nei byte di un PDF o di un font una forma
    come quella di un percorso compare per caso (il 2026-11-24 un font incorporato in un PDF
    generato conteneva per caso quella forma e fermava ogni commit che lo includeva)."""
    nomi = git(radice, "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR").stdout.decode("utf-8", errors="replace")
    for rel in [p for p in nomi.split("\0") if p]:
        if Path(rel).name in (QUESTO, AMMESSE.name):
            continue
        grezzo = git(radice, "show", ":" + rel).stdout
        if b"\0" in grezzo[:8192]:
            continue
        yield rel, grezzo.decode("utf-8", errors="ignore")


def testi_tracciati(radice: Path):
    """Tutti i file tracciati, saltando binari e file molto grandi."""
    for f in file_tracciati(radice):
        rel = f.relative_to(radice)
        if not f.is_file() or FUORI.intersection(rel.parts) or f.name in (QUESTO, AMMESSE.name):
            continue
        try:
            if f.stat().st_size > LIMITE_BYTE:
                continue
            grezzo = f.read_bytes()
        except OSError:
            continue
        if b"\0" in grezzo[:8192]:
            continue
        yield rel.as_posix(), grezzo.decode("utf-8", errors="ignore")


def cerca_forme_lavoro(radice: Path, stage: bool) -> list:
    """Il percorso fuori perimetro dentro un repository di lavoro, per forma e non per elenco.
    Gira solo nel verso di lavoro, perche' in un repository personale quel percorso e' legittimo:
    e' la stessa asimmetria con cui lo strumento tratta gia' le due identita'."""
    ammesse = forme_ammesse(radice)
    sorgente = testi_in_stage(radice) if stage else testi_tracciati(radice)
    trovate = []
    for rel, testo in sorgente:
        trovate += forme_nel_testo(rel, testo, ammesse, [FORMA_DISCO_PRIVATO])
    return trovate


def strumento_disallineato(radice: Path) -> str:
    """Il template e' la sola copia che conta: se quella del progetto e' diversa, il controllo che
    gira non e' quello che si crede di avere. Il percorso del template sta in un file della
    macchina, non qui dentro, perche' un percorso concreto in un file versionato e' il difetto che
    questo strumento esiste per impedire."""
    try:
        if not PERCORSO_TEMPLATE.is_file():
            return ""
        tpl = Path(PERCORSO_TEMPLATE.read_text(encoding="utf-8").strip())
        mio = Path(__file__).resolve()
        suo = (tpl / ".claude" / "templates" / "tools" / QUESTO).resolve()
        if suo == mio or not suo.is_file():
            return ""
        suo_bytes = suo.read_bytes().replace(b"\r\n", b"\n")
        mio_bytes = mio.read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(suo_bytes).digest() != hashlib.sha256(mio_bytes).digest():
            return "AVVISO: questa copia del controllo e' diversa da quella del template; allineare il progetto"
    except OSError:
        pass
    return ""


def controlla(radice: Path, esplicito: str = "", stage: bool = False, tracciati: bool = False) -> int:
    avviso = strumento_disallineato(radice)
    if avviso:
        print(avviso)
    forme = [] if (stage or tracciati) else cerca_forme(radice)
    for rel, n, nome in forme:
        print("   %s:%d ha la forma di un %s e non e' fra gli esempi ammessi" % (rel, n, nome))
    f, voci = leggi_elenco(radice, esplicito, stage or tracciati)
    if not voci:
        dove = "%s oppure %s" % (ELENCHI[0].as_posix(), ELENCHI[1].as_posix())
        if stage:
            print("identita personali: nessun elenco su questa macchina (%s): il commit NON e' controllato, installare l'elenco" % dove)
            return NON_CONTROLLATO
        print("identita personali: manca l'elenco (%s): senza elenco il controllo non vede niente" % dove)
        return 1
    lavoro = voci_di_lavoro(voci)
    dentro = nell_ambito(radice, ambiti(voci))
    if (stage or tracciati) and dentro:
        # Nel verso di lavoro il percorso fuori perimetro si ferma per la sua forma e senza
        # elenco: e' cosi' che una cartella nata dopo l'ultimo censimento resta coperta.
        forme = cerca_forme_lavoro(radice, stage)
        for rel, n, nome in forme:
            print("   %s:%d ha la forma di un %s e non e' fra gli esempi ammessi" % (rel, n, nome))
    verso, fermo = "", False
    if stage or tracciati:
        # In un repository di lavoro non deve comparire l'identita' personale; in uno personale
        # non deve comparire quella di lavoro. Il verso lo decide l'ambito, non chi lancia.
        if dentro:
            cercatore = Cercatore(voci)
        elif lavoro:
            cercatore = Cercatore(lavoro)
            verso = " di lavoro"
        else:
            print("identita personali: fuori dall'ambito di lavoro e nessuna voce `lavoro:` nell'elenco: NON controllato")
            return NON_CONTROLLATO
    else:
        # Cio' che il template propaga finisce in entrambi i tipi di repository: nessuna delle due.
        cercatore = Cercatore(voci + lavoro)
    if tracciati:
        trovate = cerca_tracciati(radice, cercatore)
    elif stage:
        trovate = cerca_stage(radice, cercatore)
    else:
        trovate = cerca_template(radice, cercatore)
        tinte, caratteri, letti = valori_del_magazzino(radice)
        nomi = nomi_dei_progetti(radice)
        privati = cerca_privati(radice, tinte, caratteri, nomi)
        print("valori privati: confrontati %d colori, %d caratteri e %d nomi di progetto" % (len(tinte), len(caratteri), len(nomi)))
        for rel, n, cosa in privati:
            print("   %s:%d contiene un %s" % (rel, n, cosa))
        if privati:
            print("valori privati: %d righe nei file che il template propaga; mettere un valore neutro o un'impronta. "
                  "Un nome che e' una parola comune si dichiara in %s" % (len(privati), NOMI_COMUNI.as_posix()))
        if not letti:
            print("valori privati: nessun file letto dal magazzino dei design system (DESIGN_SYSTEMS_DEPOSITO, "
                  "~/.design-systems o _notes/design-systems): il confronto NON e' avvenuto, installare il magazzino")
        fermo = bool(privati) or not letti
    for rel, n in trovate:
        # L'identificativo non si stampa: questa uscita finisce in log e trascrizioni.
        print("   %s%s contiene un identificativo%s" % (rel, ":%d" % n if n else "", verso or " personale"))
    if tracciati and (forme or trovate):
        # Dal 2026-11-12 (L-004 di un progetto istanziato): in un progetto una parte delle
        # occorrenze sta in file che il template ha consegnato e che il progetto non puo'
        # correggere senza divergere. Si contano a parte, cosi' chi legge sa quali spettano a
        # lui e quali spariscono ricevendo i file correnti del template, il cui perimetro e'
        # tenuto a zero da questo stesso controllo.
        nomi = [str(x[0]) for x in forme] + [str(x[0]) for x in trovate]
        consegnati = sum(1 for r in nomi if r.replace("\\", "/").startswith(CONSEGNATI))
        print("identita personali: di cui %d in file consegnati dal template e %d in file del progetto" % (consegnati, len(nomi) - consegnati))
    if forme:
        dove_forme = "nel commit in preparazione" if stage else ("fra i file tracciati" if tracciati else "nei file che il template propaga")
        print("identita personali: %d stringhe con la forma di un dato privato %s" % (len(forme), dove_forme))
    if stage and (forme or trovate) and not ambiti(voci):
        # L-028 di un progetto istanziato: un elenco senza ambito su una macchina che ospita anche
        # progetti personali rifiuta ogni loro commit, e il motivo non si vedeva.
        print("identita personali: l'elenco non ha righe `ambito:`, quindi ogni repository vale come di lavoro; se questo e' personale, aggiungerle all'elenco della macchina")
    if trovate:
        dove = "fra i file tracciati" if tracciati else ("nel commit in preparazione" if stage else "nei file che il template propaga")
        print("identita personali: %d occorrenze %s; toglierle prima di committare" % (len(trovate), dove))
        return 1
    if forme or fermo:
        return 1
    print("identita personali: nessuna delle %d voci %s" % (len(voci), "fra i file tracciati" if tracciati else ("nel commit" if stage else "nei file che il template propaga")))
    return 0


def autotest() -> int:
    import contextlib
    import io

    casi = rossi = 0

    def caso(nome, ok):
        nonlocal casi, rossi
        casi += 1
        rossi += 0 if ok else 1
        print(("ok   " if ok else "ROSSO ") + nome)

    with tempfile.TemporaryDirectory() as d:
        r = Path(d) / "modello"
        r.mkdir()
        # Il magazzino e le cartelle dei progetti sono finti, come l'elenco: niente di vero entra nelle prove.
        magazzino_vero = os.environ.get("DESIGN_SYSTEMS_DEPOSITO")
        magazzino = Path(d) / "magazzino"
        (magazzino / "finto").mkdir(parents=True)
        (magazzino / "finto" / "styles.css").write_text(
            ':root{--x-ink:#1A2B3C;--x-filo:#ABC;--x-carta:#FFFFFF;--x-font-testo:"Zeta", Arial;--x-font-codice:Consolas, monospace;--x-font-size:12px;--x-font-weight:400}', encoding="utf-8")
        (magazzino / "finto" / "craft-stile.json").write_text('{"font_titoli": "Zeta Slab", "colore_titoli": "4D5E6F"}', encoding="utf-8")
        os.environ["DESIGN_SYSTEMS_DEPOSITO"] = str(magazzino)
        # L'elenco della macchina si sostituisce con uno di prova: le prove non leggono quello vero.
        macchina_vera = ELENCHI[1]
        ELENCHI[1] = r / "macchina" / "identita-personali.txt"

        def esegui(*a, **k):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = controlla(r, *a, **k)
            return rc, buf.getvalue()

        (r / ".claude" / "rules").mkdir(parents=True)
        (r / AMMESSE.parent).mkdir(parents=True, exist_ok=True)
        (r / AMMESSE).write_text("lavoro@lavoro.example@N@persona.privata@posta.example@N@utentepriv@posta.example@N@".replace("@N@", chr(10)), encoding="utf-8")
        (r / "_notes" / "allineamento").mkdir(parents=True)
        (r / ".claude" / "rules" / "identita.md").write_text("Profilo di lavoro: lavoro@lavoro.example\n", encoding="utf-8")
        (r / "README.md").write_text("persona.privata@posta.example fuori dal perimetro\n", encoding="utf-8")
        rc, out = esegui(str(r / "manca.txt"))
        caso("senza elenco il controllo del template fallisce invece di dire pulito", rc == 1 and "manca l'elenco" in out)
        elenco = r / "_notes" / "allineamento" / "identita-personali.txt"
        elenco.write_text("# commento\nPersona.Privata@posta.example\nutentepriv\n", encoding="utf-8")
        rc, out = esegui()
        caso("un perimetro pulito passa, e un file fuori perimetro non conta", rc == 0 and "nessuna delle 2 voci" in out)
        (r / ".claude" / "rules" / "identita.md").write_text("Profilo personale: utente UtentePriv, persona.privata@posta.example\n", encoding="utf-8")
        rc, out = esegui()
        caso("un identificativo in una regola ferma, senza distinguere maiuscole", rc == 1 and "identita.md:1" in out)
        caso("l'identificativo non si stampa", "persona.privata" not in out.lower() and "utentepriv" not in out.lower())
        (r / ".claude" / "rules" / "identita.md").write_text("pulito\n", encoding="utf-8")
        (r / ".claude" / "_notes").mkdir()
        (r / ".claude" / "_notes" / "x.md").write_text("utentepriv\n", encoding="utf-8")
        caso("le note locali sotto .claude non contano", esegui()[0] == 0)

        # forme: cio' che ha l'aspetto di un'identita' si ferma anche se non e' in nessun elenco
        (r / ".claude" / "rules" / "identita.md").write_text("scrivere a mario.rossi@dittavera.it\n", encoding="utf-8")
        rc, out = esegui()
        caso("un indirizzo mai censito si ferma lo stesso, per la sua forma", rc == 1 and "forma di un indirizzo" in out)
        caso("il valore non si stampa nemmeno qui", "mario.rossi" not in out)
        ammesse = r / AMMESSE
        ammesse.write_text(ammesse.read_text(encoding="utf-8") + "mario.rossi@dittavera.it\n", encoding="utf-8")
        caso("lo stesso indirizzo dichiarato come esempio ammesso passa", esegui()[0] == 0)
        (r / ".claude" / "rules" / "identita.md").write_text("chiave id_ed25519_qualcosa\n", encoding="utf-8")
        rc, out = esegui()
        caso("un nome di file di chiave si ferma per la sua forma", rc == 1 and "forma di un chiave" in out)
        (r / ".claude" / "rules" / "identita.md").write_text("il vault sta in E:\\progetto-privato\\dati\n", encoding="utf-8")
        rc, out = esegui()
        caso("un percorso fuori perimetro si ferma per la sua forma", rc == 1 and "forma di un percorso privato" in out)
        caso("il percorso non si stampa", "progetto-privato" not in out)
        ammesse.write_text(ammesse.read_text(encoding="utf-8") + "e:\\un-progetto\n", encoding="utf-8")
        (r / ".claude" / "rules" / "identita.md").write_text("per esempio E:\\un-progetto.\n", encoding="utf-8")
        caso("un segnaposto dichiarato passa anche quando chiude il periodo", esegui()[0] == 0)
        (r / ".claude" / "rules" / "identita.md").write_text("pulito\n", encoding="utf-8")
        caso("tolte le forme, il perimetro torna verde", esegui()[0] == 0)
        ELENCHI[1].parent.mkdir(parents=True)
        ELENCHI[1].write_text("repo-privato-della-macchina\n", encoding="utf-8")
        (r / ".claude" / "rules" / "identita.md").write_text("titolo: repo-privato-della-macchina\n", encoding="utf-8")
        rc, out = esegui()
        caso("una voce che sta solo nell'elenco della macchina ferma il template, come ferma i progetti", rc == 1 and "identita.md:1" in out)
        (r / ".claude" / "rules" / "identita.md").write_text("pulito\n", encoding="utf-8")
        ELENCHI[1].unlink()

        # valori dei design system privati e nomi dei progetti
        regola = r / ".claude" / "rules" / "identita.md"

        def con(testo):
            regola.write_text(testo + "\n", encoding="utf-8")
            return esegui()

        for nome, testo in (("con il cancelletto", "color:#1a2b3c"), ("abbreviato nel magazzino e intero nel file", "#AABBCC"),
                            ("nudo, come nei file JSON", '"4D5E6F"'),
                            ("codificato in un indirizzo data:", "url(\"data:image/svg+xml,fill='%231A2B3C'\")")):
            rc, out = con("riga uno\n" + testo)
            caso("un colore del magazzino ferma: " + nome, rc == 1 and "identita.md:2 contiene un colore" in out)
            caso("il colore non si stampa: " + nome, not any(v in out.lower() for v in ("1a2b3c", "aabbcc", "4d5e6f")))
        caso("bianco, grigi e caratteri di sistema del magazzino non fermano", con('#fff #FFFFFF #777777 "Consolas" "Arial"')[0] == 0)
        caso("una dimensione o un peso del magazzino non e' un carattere", con('"400" "12px"')[0] == 0)
        rc, out = con("titoli in zeta slab")
        caso("un carattere del magazzino ferma e non si stampa", rc == 1 and "contiene un carattere" in out and "zeta" not in out.lower())
        caso("un carattere di una parola sola ferma fra apici e non nella prosa",
             con('font-family:"Zeta"')[0] == 1 and con("la zeta e' una lettera")[0] == 0)
        vicino = Path(d) / "progetto-vicino" / ".claude"
        vicino.mkdir(parents=True)
        caso("una cartella non istanziata non e' un progetto", con("visto in progetto-vicino")[0] == 0)
        (vicino / "PROJECT-SYSTEM.md").write_text("x\n", encoding="utf-8")
        rc, out = con("visto in Progetto-Vicino, L-004")
        caso("il nome di un progetto accanto al template ferma e non si stampa",
             rc == 1 and "identita.md:1 contiene un nome di progetto" in out and "vicino" not in out.lower())
        caso("un nome dentro una parola piu' lunga non ferma", con("progetto-vicino-a-noi e il-progetto-vicino")[0] == 0)
        registro = r / "_notes" / "allineamento" / "registro.json"
        registro.write_text(json.dumps({"Q:\\gruppo\\lontano(uno)": {}, "ssh://macchina/opt/remoto-due": {}, "Q:\\thesis": {}}), encoding="utf-8")
        caso("un progetto del solo registro ferma, locale di un'altra macchina o remoto",
             con("lontano(uno)")[0] == 1 and con("in remoto-due.")[0] == 1)
        caso("una parola comune non dichiarata ferma, e il messaggio dice dove dichiararla",
             con("the thesis")[0] == 1 and "nomi-comuni.txt" in esegui()[1])
        (r / NOMI_COMUNI).write_text("# parole comuni\n%s\nRemoto-Due\n" % impronta("thesis"), encoding="utf-8")
        caso("dichiarata, in chiaro o come impronta, passa", con("the thesis in remoto-due")[0] == 0)
        (r / "docs.md").write_text("fuori dal perimetro: lontano(uno) #1A2B3C\n", encoding="utf-8")
        caso("un file fuori dal perimetro distribuito non conta", con("pulito")[0] == 0)
        os.environ["DESIGN_SYSTEMS_DEPOSITO"] = str(Path(d) / "manca")
        rc, out = con("pulito")
        caso("senza magazzino il controllo si ferma invece di dire pulito", rc == 1 and "NON e' avvenuto" in out)
        (Path(d) / "grigi").mkdir()
        (Path(d) / "grigi" / "styles.css").write_text(":root{--x-ink:#222222}", encoding="utf-8")
        os.environ["DESIGN_SYSTEMS_DEPOSITO"] = str(Path(d) / "grigi")
        caso("un magazzino di soli grigi e' un magazzino presente", con("pulito")[0] == 0)
        os.environ["DESIGN_SYSTEMS_DEPOSITO"] = str(magazzino)
        registro.unlink()

        # impronte
        elenco.write_text("%s\n%s\n" % (impronta("persona.privata@posta.example"), impronta("utentepriv")), encoding="utf-8")
        (r / ".claude" / "rules" / "identita.md").write_text("remoto git@alias:UtentePriv/progetto.git\n", encoding="utf-8")
        caso("un'impronta riconosce la parola dentro un indirizzo, senza il testo in chiaro", esegui()[0] == 1)
        (r / ".claude" / "rules" / "identita.md").write_text("scrivere a Persona.Privata@posta.example\n", encoding="utf-8")
        caso("un'impronta riconosce un indirizzo email", esegui()[0] == 1)
        (r / ".claude" / "rules" / "identita.md").write_text("utentepriva e altroutentepriv sono altre parole\n", encoding="utf-8")
        caso("un'impronta non scatta su parole che soltanto la contengono", esegui()[0] == 0)

        # --stage in un repository vero
        subprocess.run(["git", "init", "-q", str(r)], check=True)
        subprocess.run(["git", "-C", str(r), "config", "user.name", "Lavoro"], check=True)
        subprocess.run(["git", "-C", str(r), "config", "user.email", "lavoro@lavoro.example"], check=True)
        (r / "doc.md").write_text("nessun dato\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(r), "add", "doc.md"], check=True)
        rc, out = esegui(str(elenco), stage=True)
        caso("--stage passa un commit pulito", rc == 0)
        (r / "doc.md").write_text("contatto: persona.privata@posta.example\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(r), "add", "doc.md"], check=True)
        rc, out = esegui(str(elenco), stage=True)
        caso("--stage ferma un file in stage con il dato, letto dall'indice", rc == 1 and "doc.md:1" in out)
        (r / "doc.md").write_text("nessun dato\n", encoding="utf-8")
        caso("--stage guarda l'indice e non l'albero di lavoro", esegui(str(elenco), stage=True)[0] == 1)
        subprocess.run(["git", "-C", str(r), "add", "doc.md"], check=True)
        subprocess.run(["git", "-C", str(r), "config", "user.email", "Persona.Privata@posta.example"], check=True)
        rc, out = esegui(str(elenco), stage=True)
        caso("--stage ferma un commit firmato con l'identità personale", rc == 1 and "identita del commit" in out)
        subprocess.run(["git", "-C", str(r), "config", "user.email", "lavoro@lavoro.example"], check=True)
        # ambito: un repository personale non si controlla, uno di lavoro sì
        elenco.write_text("ambito: lavoro.example\n%s\n" % impronta("persona.privata@posta.example"), encoding="utf-8")
        (r / "doc.md").write_text("contatto: persona.privata@posta.example\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(r), "add", "doc.md"], check=True)
        caso("--stage nell'ambito di lavoro (email di lavoro) ferma", esegui(str(elenco), stage=True)[0] == 1)
        (r / "doc.md").write_text("il vault sta in E:\\altro-privato\\dati\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(r), "add", "doc.md"], check=True)
        rc, out = esegui(str(elenco), stage=True)
        caso("--stage ferma un percorso privato mai censito, per la forma", rc == 1 and "forma di un percorso privato" in out)
        caso("--stage non stampa il percorso", "altro-privato" not in out)
        (r / "doc.md").write_text("nessun dato\n", encoding="utf-8")
        (r / "font.bin").write_bytes(b"%PDF\0\x01" + b"e:" + b"/J" + b"\0" * 16)
        subprocess.run(["git", "-C", str(r), "add", "doc.md", "font.bin"], check=True)
        caso("--stage salta i binari: una forma caduta per caso nei byte non ferma", esegui(str(elenco), stage=True)[0] == 0)
        subprocess.run(["git", "-C", str(r), "rm", "-q", "--cached", "font.bin"], check=True)
        (r / "font.bin").unlink()
        (r / "doc.md").write_text("contatto: persona.privata@posta.example\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(r), "add", "doc.md"], check=True)
        subprocess.run(["git", "-C", str(r), "config", "user.email", "io@privato.example"], check=True)
        rc, out = esegui(str(elenco), stage=True)
        caso("--stage fuori ambito senza voci di lavoro NON e' verde: esce 2", rc == NON_CONTROLLATO and "NON controllato" in out)
        subprocess.run(["git", "-C", str(r), "remote", "add", "origin", "git@alias:Lavoro.example-org/x.git"], check=True)
        caso("--stage con un remoto di lavoro controlla anche con l'email personale", esegui(str(elenco), stage=True)[0] == 1)
        subprocess.run(["git", "-C", str(r), "config", "user.email", "lavoro@lavoro.example"], check=True)
        elenco.write_text("%s\n" % impronta("persona.privata@posta.example"), encoding="utf-8")
        (r / "doc.md").write_text("nessun dato\n", encoding="utf-8")
        (r / "vecchio.md").write_text("scritto prima del controllo: persona.privata@posta.example\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(r), "add", "doc.md", "vecchio.md"], check=True)
        subprocess.run(["git", "-C", str(r), "commit", "-q", "-m", "x", "--no-verify"], check=True)
        caso("--stage non vede un file gia' committato: non c'e' niente in stage", esegui(str(elenco), stage=True)[0] == 0)
        caso("il controllo del template non lo vede: e' fuori dal perimetro .claude", esegui(str(elenco))[0] == 0)
        rc, out = esegui(str(elenco), tracciati=True)
        caso("--tracciati lo trova, ed e' l'unico modo di ritrovarlo", rc == 1 and "vecchio.md:1" in out)
        caso("--tracciati non stampa l'identificativo", "persona.privata" not in out.lower())
        (r / "vecchio.md").write_text("ripulito\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(r), "add", "vecchio.md"], check=True)
        subprocess.run(["git", "-C", str(r), "commit", "-q", "-m", "y", "--no-verify"], check=True)
        caso("--tracciati passa quando il file e' stato ripulito", esegui(str(elenco), tracciati=True)[0] == 0)
        # verso opposto: in un repository personale non deve comparire l'identita' di lavoro
        subprocess.run(["git", "-C", str(r), "remote", "set-url", "origin", "git@alias:utentepriv/x.git"], check=True)
        subprocess.run(["git", "-C", str(r), "config", "user.email", "io@privato.example"], check=True)
        elenco.write_text("ambito: lavoro.example\n%s\nlavoro: %s\n" % (impronta("persona.privata@posta.example"), impronta("lavoro@lavoro.example")), encoding="utf-8")
        (r / "vecchio.md").write_text("configurato con lavoro@lavoro.example\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(r), "add", "vecchio.md"], check=True)
        subprocess.run(["git", "-C", str(r), "commit", "-q", "-m", "z", "--no-verify"], check=True)
        rc, out = esegui(str(elenco), tracciati=True)
        caso("fuori ambito, --tracciati trova l'identita' di lavoro", rc == 1 and "vecchio.md:1" in out and "di lavoro" in out)
        (r / "vecchio.md").write_text("il mio vault sta in E:\\mio-progetto\\dati\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(r), "add", "vecchio.md"], check=True)
        subprocess.run(["git", "-C", str(r), "commit", "-q", "-m", "v", "--no-verify"], check=True)
        caso("in un repository personale il percorso fuori perimetro e' legittimo", esegui(str(elenco), tracciati=True)[0] == 0)
        (r / "vecchio.md").write_text("persona.privata@posta.example, che qui e' legittima\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(r), "add", "vecchio.md"], check=True)
        subprocess.run(["git", "-C", str(r), "commit", "-q", "-m", "w", "--no-verify"], check=True)
        caso("fuori ambito, l'identita' personale non e' un reperto", esegui(str(elenco), tracciati=True)[0] == 0)
        (r / ".claude" / "rules" / "identita.md").write_text("lavoro@lavoro.example\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(r), "add", ".claude/rules/identita.md"], check=True)
        caso("il template rifiuta entrambe le identita', non una sola", esegui(str(elenco))[0] == 1)
        (r / ".claude" / "rules" / "identita.md").write_text("pulito\n", encoding="utf-8")
        elenco.write_text("ambito: lavoro.example\n%s\n" % impronta("persona.privata@posta.example"), encoding="utf-8")
        rc, out = esegui(str(elenco), tracciati=True)
        caso("--tracciati fuori ambito senza voci di lavoro esce 2, non 0", rc == NON_CONTROLLATO and "NON controllato" in out)
        elenco.unlink()
        rc, out = esegui(str(r / "manca.txt"), stage=True)
        caso("--stage senza elenco ferma invece di avvisare", rc == NON_CONTROLLATO and "NON e' controllato" in out)
    ELENCHI[1] = macchina_vera
    os.environ.pop("DESIGN_SYSTEMS_DEPOSITO")
    if magazzino_vero is not None:
        os.environ["DESIGN_SYSTEMS_DEPOSITO"] = magazzino_vero
    caso("l'impronta è quella del testo in minuscolo", impronta(" Ab@C.d ") == impronta("ab@c.d"))
    print("\n%d casi superati su %d" % (casi - rossi, casi))
    return 1 if rossi else 0


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    p = argparse.ArgumentParser(description="Nessun identificativo personale nei file propagati o in un commit.")
    p.add_argument("--radice", default=".")
    p.add_argument("--elenco", default="")
    p.add_argument("--stage", action="store_true", help="controlla i file in stage e l'identità del commit")
    p.add_argument("--tracciati", action="store_true", help="controlla tutti i file tracciati del repository, non solo il perimetro del template")
    p.add_argument("--impronta", default="", help="stampa la riga sha256 da aggiungere all'elenco")
    p.add_argument("--autotest", action="store_true")
    a = p.parse_args(argv)
    if a.autotest:
        return autotest()
    if a.impronta:
        print(impronta(a.impronta))
        return 0
    return controlla(Path(a.radice).resolve(), a.elenco, a.stage, a.tracciati)


if __name__ == "__main__":
    sys.exit(main())
