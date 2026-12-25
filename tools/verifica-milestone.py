"""Perimetro di chiusura: inventario verificabile, stage preservato e avvisi didattici."""

import argparse
import hashlib
import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if result.returncode:
        raise ValueError("lettura git fallita: " + result.stderr.decode("utf-8", "replace"))
    return result.stdout


CONFLITTO = {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}


def in_merge(root):
    """Un'unione di rami in corso: c'è MERGE_HEAD. Il suo commit prende l'indice intero."""
    return subprocess.run(["git", "-C", str(root), "rev-parse", "-q", "--verify", "MERGE_HEAD"],
                          capture_output=True).returncode == 0


def inventario(root):
    records = git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all").split(b"\0")
    paths, staged = {}, False
    position = 0
    while position < len(records):
        record = records[position]
        position += 1
        if not record:
            continue
        status = record[:2].decode("ascii")
        path = record[3:].decode("utf-8")
        staged |= status[0] not in (" ", "?")
        names = [path]
        if "R" in status or "C" in status:
            names.append(records[position].decode("utf-8"))
            position += 1
        for name in names:
            target = root / name
            content = target.read_bytes() if target.is_file() else b"<assente>"
            paths[name] = {"status": status, "sha256": hashlib.sha256(content).hexdigest()}
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "HEAD"], capture_output=True)
    return {
        "head": head.stdout.decode().strip() if head.returncode == 0 else "PENDING-FIRST-COMMIT",
        "paths": sorted(paths),
        "files": paths,
        "staged": staged,
        "merge": in_merge(root),
    }


MARCATORE_CONSEGNA = "allineamento-in-sospeso.json"


def file_marcatore(root):
    """Il marcatore sta nella cartella di git dell'albero: non è mai tracciato, ogni albero di
    lavoro ha il proprio, ed esiste in qualunque repository senza contare su un `.gitignore`."""
    path = Path(git(root, "rev-parse", "--git-path", MARCATORE_CONSEGNA).decode("utf-8").strip())
    return path if path.is_absolute() else root / path


def consegna_in_sospeso(root, sporchi):
    """I file che la passata di allineamento del template ha scritto in questo albero e che
    `chiudi-allineamento` non ha ancora committato.

    Dal 2026-11-12: la passata registra il proprio blocco nel template, dove un progetto non lo
    vede, quindi una sessione aperta nel progetto poteva lanciare `chiudi` fra la consegna e
    `chiudi-allineamento` e portarsi nel proprio commit i file del template. La passata lascia
    qui l'elenco di ciò che ha scritto; una voce che termina con `/` vale per tutta la cartella.
    Il marcatore si toglie da sé quando nessuno di quei file risulta più modificato, cioè quando
    qualcuno li ha committati: non serve che chi li committa sappia che esiste."""
    try:
        path = file_marcatore(root)
        if not path.is_file():
            return [], {}
        dati = json.loads(path.read_text(encoding="utf-8-sig"))
        voci = [v for v in dati.get("file", []) if isinstance(v, str) and v]
    except (ValueError, OSError, AttributeError):
        return [], {}
    cartelle = tuple(v for v in voci if v.endswith("/"))
    esatti = set(voci)
    attivi = sorted(p for p in sporchi if p in esatti or (cartelle and p.startswith(cartelle)))
    impronte = dati.get("impronte")
    if isinstance(impronte, dict):
        # Dal 2026-12-23: con le impronte, in sospeso resta solo cio' che e' ancora com'e' stato
        # consegnato. Un file ritoccato dal progetto dopo la passata, o nato dopo sotto una cartella
        # generata, e' lavoro del progetto (L-017, L-064 e L-003 di tre progetti).
        def com_era(p):
            f = root / p
            attuale = hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else "<assente>"
            if p not in impronte:
                # Un file elencato per nome senza impronta viene da una corsa precedente alle
                # impronte: nel dubbio resta in sospeso. Uno nato sotto una cartella generata, senza
                # impronta, e' del progetto (/code-review del 2026-12-23).
                return p in esatti
            return impronte.get(p) == attuale
        attivi = [p for p in attivi if com_era(p)]
    if not attivi:
        try:
            path.unlink()
        except OSError:
            pass
        return [], {}
    return attivi, dati


def perimetro_del_merge(root, data):
    """Dal 2026-12-23 (L-119 e L-013 di due progetti): durante un'unione il commit prende l'indice
    intero e git non ammette un commit parziale, quindi il perimetro è lo stage dell'unione e non si
    tocca. I conflitti non risolti fermano; le modifiche fuori dallo stage, di questa o di altre
    sessioni, restano fuori dal commit e si dichiarano."""
    conflitti = sorted(p for p, v in data["files"].items() if v["status"] in CONFLITTO)
    if conflitti:
        raise ValueError("unione in corso con conflitti non risolti: " + ", ".join(conflitti[:5])
                         + (", ..." if len(conflitti) > 5 else "") + ". Risolverli e metterli in stage, poi ripetere")
    nello_stage = sorted(p for p, v in data["files"].items() if v["status"][0] not in (" ", "?"))
    scope = root / "_notes/COMMIT-SCOPE.json"
    if scope.is_file():
        attesi = json.loads(scope.read_text(encoding="utf-8-sig")).get("paths")
        if not isinstance(attesi, list) or set(attesi) != set(nello_stage):
            raise ValueError("unione in corso: il perimetro è lo stage dell'unione, e _notes/COMMIT-SCOPE.json"
                             " ne dichiara uno diverso. Toglierlo o allinearlo allo stage")
    fuori = sorted(set(data["paths"]) - set(nello_stage))
    residui = sorted(p for p in nello_stage if data["files"][p]["status"][1] not in (" ", "?"))
    data["fuori_perimetro"] = fuori
    data["paths"] = nello_stage
    data["files"] = {name: data["files"][name] for name in nello_stage}
    avvisi = ["Unione di rami in corso: si committa lo stage dell'unione (" + str(len(nello_stage)) + " file), senza toccarlo"]
    if residui:
        avvisi.append("File in stage con altre modifiche fuori dallo stage, che restano fuori dal commit: "
                      + ", ".join(residui[:5]) + (", ..." if len(residui) > 5 else ""))
    return avvisi


def controlla(root, data):
    avvisi_merge = []
    # L'elenco intero degli sporchi, prima che il perimetro lo restringa: la consegna si giudica su
    # quello, altrimenti durante un'unione i file in sospeso fuori dallo stage non si vedono e il
    # marcatore si cancella da se' (/code-review del 2026-12-23).
    tutti_sporchi = list(data["paths"])
    if data.get("merge") and not data["staged"]:
        # Un'unione senza niente in stage: chiudi la prenderebbe per un commit ordinario, ma lo
        # stage vero salta l'aggiunta durante un'unione e si fermerebbe su «stage diverso», mentre
        # la prova a secco diceva verde. Ci si ferma qui, uguale nei due casi (/code-review 2026-12-23).
        raise ValueError("unione di rami in corso senza niente in stage: concluderla con git commit"
                         " oppure annullarla con git merge --abort, poi ripetere")
    if data["staged"] and data.get("merge"):
        avvisi_merge = perimetro_del_merge(root, data)
    elif data["staged"]:
        raise ValueError("stage già presente: chiusura fermata senza modificarlo")
    consegnati, consegna = consegna_in_sospeso(root, tutti_sporchi)
    scope = root / "_notes/COMMIT-SCOPE.json"
    if scope.is_file() and not data.get("merge"):
        expected = json.loads(scope.read_text(encoding="utf-8-sig"))
        if expected.get("head") != data["head"]:
            raise ValueError("perimetro preparato su un altro HEAD: ricontrollare la milestone")
        paths = expected.get("paths")
        if not isinstance(paths, list) or not paths or any(not isinstance(p, str) for p in paths):
            raise ValueError("perimetro privo di una lista non vuota di percorsi esatti")
        outside = sorted(set(data["paths"]) - set(paths))
        missing = sorted(set(paths) - set(data["paths"]))
        if missing:
            raise ValueError("perimetro diverso: percorsi attesi assenti=" + repr(missing))
        data["fuori_perimetro"] = outside
        data["paths"] = sorted(set(paths))
        data["files"] = {name: data["files"][name] for name in data["paths"]}
    dentro = sorted(set(consegnati) & set(data["paths"]))
    if dentro:
        quando = consegna.get("scritto", "data ignota")
        raise ValueError(
            "la passata di allineamento del template (" + quando + ") ha consegnato qui "
            + str(len(consegnati)) + " file che aspettano `chiudi-allineamento`, e " + str(len(dentro))
            + " stanno in questo commit: " + ", ".join(dentro[:5]) + (", ..." if len(dentro) > 5 else "")
            + ". Lanciare `chiudi-allineamento.ps1 -Applica` dal template e poi ripetere; oppure dichiarare in"
            " _notes/COMMIT-SCOPE.json un perimetro che non li comprende; oppure, per committarli qui di"
            " proposito, cancellare " + str(file_marcatore(root)))
    groups = Counter(path.split("/", 1)[0] if "/" in path else "(radice)" for path in data["paths"])
    warnings = list(avvisi_merge)
    if consegnati:
        warnings.append("Consegna del template in attesa di `chiudi-allineamento`, lasciata fuori da questo commit: "
                        + str(len(consegnati)) + " file")
    data["conferma_aree"] = len(data["paths"]) > 10 or len(groups) > 1
    if data.get("fuori_perimetro"):
        warnings.append(f"Lavoro fuori perimetro conservato: {len(data['fuori_perimetro'])} file")
    if len(data["paths"]) > 10 or len(groups) > 1:
        warnings.append("Il messaggio deve descrivere tutte le aree: " + ", ".join(f"{k}: {v}" for k, v in sorted(groups.items())))
    master = ".claude/context/studio-didattico-master.md"
    if (root / master).is_file():
        changed = data["paths"]
        relevant = any(p.startswith(("tools/", "deploy/", "infra/")) or p == ".claude/memory/decisions.md" for p in changed)
        teaching = master in changed or any(p.startswith(".claude/context/refactor-") for p in changed)
        if relevant and not teaching:
            warnings.append("Didattica adottata: ADR, strumenti o deploy cambiati senza una voce nel registro; verificare se serve e motivare l'eventuale assenza.")
    data["warnings"] = warnings
    return data


def verifica_risoluzioni_index(root):
    registry = ".claude/allineamento-risolti.json"
    if not git(root, "diff", "--cached", "--name-only", "--", registry).strip():
        return
    staged = json.loads(git(root, "show", ":" + registry))
    previous = subprocess.run(["git", "-C", str(root), "show", "HEAD:" + registry], capture_output=True)
    old = json.loads(previous.stdout) if previous.returncode == 0 else {}
    for name, entry in staged.items():
        if old.get(name) == entry:
            continue
        if not isinstance(entry, dict):
            raise ValueError("voce di risoluzione nuova non valida: " + name)
        expected = entry.get("locale_sha256_lf")
        if not expected:
            raise ValueError("risoluzione nuova senza firma del contenuto: " + name)
        content = git(root, "show", ":" + name).replace(b"\r\n", b"\n")
        if hashlib.sha256(content).hexdigest() != expected:
            raise ValueError("la risoluzione e il contenuto fuso non sono nello stesso commit: " + name)


def stage_da_elenco(root, percorsi, prova=False):
    if not percorsi or any("\0" in p for p in percorsi):
        raise ValueError("perimetro non valido per lo stage")
    if in_merge(root):
        # L'indice dell'unione è già il commit: aggiungere dal disco vi porterebbe le modifiche
        # fuori dallo stage. Si verifica soltanto che coincida con il perimetro confermato.
        prova = False
        comando = None
    else:
        comando = ["git", "-C", str(root), "--literal-pathspecs", "add", "-A",
                   "--pathspec-from-file=-", "--pathspec-file-nul"]
    if comando and prova:
        comando.append("--dry-run")
    if comando:
        risultato = subprocess.run(comando, input="".join(p + "\0" for p in percorsi).encode("utf-8"),
                                   capture_output=True)
        if risultato.returncode:
            raise ValueError("stage Git fallito: " + risultato.stderr.decode("utf-8", "replace").strip())
        if prova:
            return risultato.stdout
        try:
            _dopo_lo_stage(root, percorsi)
        except Exception:
            # controlla() ha gia' verificato che lo stage fosse vuoto: un fallimento dopo `git add`
            # non deve lasciare l'indice pieno, che fermerebbe il chiudi successivo su «stage gia'
            # presente» (/code-review del 2026-12-23).
            subprocess.run(["git", "-C", str(root), "reset", "-q"], capture_output=True)
            raise
        return None
    _dopo_lo_stage(root, percorsi)


def _dopo_lo_stage(root, percorsi):
    if not in_merge(root):
        # Gli hook di primo livello entrano eseguibili anche da qui, non solo da chiudi-allineamento:
        # da Windows il file non porta il bit, e su un clone POSIX con core.hooksPath=.githooks git
        # li ignorerebbe spegnendo i controlli del commit (/code-review del 2026-12-23).
        hook = [p for p in percorsi if re.fullmatch(r"\.githooks/[^/]+", p) and (root / p).is_file()]
        if hook:
            git(root, "update-index", "--chmod=+x", "--", *hook)
    dati = git(root, "diff", "--cached", "--no-renames", "--name-only", "-z")
    staged = {p.decode("utf-8") for p in dati.split(b"\0") if p}
    attesi = set(percorsi)
    if staged != attesi:
        raise ValueError(f"stage diverso dal perimetro: {len(attesi - staged)} mancanti, "
                         f"{len(staged - attesi)} in più. Verificare lo stage prima del commit")


# I controlli che chiudi lancia sullo stage subito prima del commit: (strumento, argomenti, percorso
# che deve esistere perche' il controllo valga). {radice} si sostituisce con la radice.
CONTROLLI_STAGE = (
    ("test-identita-personali.py", ["--stage"], None),
    ("presidio-segreti.py", ["--stage"], None),
    ("verifica-schede.py", ["--radice", "{radice}", "--stage"], ".claude/context"),
)


# I passi di .githooks/pre-commit.d/ che fermano il commit, con lo strumento che lanciano: cercano
# in tools/ e poi nella copia dei modelli, come scritto nei passi stessi.
HOOK_STAGE = (("segreti", "presidio-segreti.py"), ("identita-personali", "test-identita-personali.py"))


def trova_strumento(root, nome):
    """Le stesse cartelle di chiudi: in un progetto tools/ e scripts/, cioè i soli controlli istanziati;
    nel bundle del template anche la copia dei modelli. Cercare altrove farebbe girare qui un controllo
    che la chiusura vera non lancia, e il verde smetterebbe di prevederla nell'altro verso."""
    bundle = (root / ".claude/templates/PACKAGES.md").is_file() and (root / ".claude/PROMPT-nuovo-progetto.md").is_file()
    basi = ["tools", ".claude/templates/tools"] if bundle else ["tools", "scripts"]
    for base in basi:
        if (root / base / nome).is_file():
            return root / base / nome
    return None


def prova_chiusura(root, data):
    """La chiusura vera, a secco: i controlli che chiudi farebbe dopo la conferma, su una copia
    dell'indice in cui stanno i soli file del perimetro. Lo stage vero non si tocca.

    Dal 2026-12-23 (otto lezioni di cinque progetti: «Controlli verdi» e poi la chiusura vera si
    ferma). -SoloControlli usciva prima di verifica-milestone e dei controlli sullo stage, quindi il
    suo verde non prevedeva uno stage già pieno, una consegna del template in sospeso, un dato
    personale o un segreto nei file che sarebbero entrati: ciascuno costava al proprietario un giro.
    Restituisce l'elenco dei difetti, vuoto se la chiusura passerebbe."""
    difetti = []
    for chiave in ("user.name", "user.email"):
        r = subprocess.run(["git", "-C", str(root), "config", "--local", chiave], capture_output=True)
        if r.returncode or not r.stdout.strip():
            difetti.append("identità git locale non impostata (" + chiave + "): chiudi si fermerebbe")
    if not data["paths"]:
        return difetti
    indice = Path(git(root, "rev-parse", "--git-path", "index").decode("utf-8").strip())
    indice = indice if indice.is_absolute() else root / indice
    with tempfile.TemporaryDirectory(prefix="prova-chiusura-") as cartella:
        copia = Path(cartella) / "index"
        if indice.is_file():
            shutil.copyfile(indice, copia)
        env = dict(os.environ, GIT_INDEX_FILE=str(copia))
        if not data.get("merge"):
            r = subprocess.run(["git", "-C", str(root), "--literal-pathspecs", "add", "-A",
                                "--pathspec-from-file=-", "--pathspec-file-nul"],
                               input="".join(p + "\0" for p in data["paths"]).encode("utf-8"),
                               capture_output=True, env=env)
            if r.returncode:
                return difetti + ["stage di prova fallito: " + r.stderr.decode("utf-8", "replace").strip()]
        # La verifica delle risoluzioni che chiudi esegue subito dopo lo stage, sulla stessa copia:
        # senza, il verde precedeva una chiusura ferma su «Risoluzione incoerente» (/code-review 2026-12-23).
        prima = os.environ.get("GIT_INDEX_FILE")
        os.environ["GIT_INDEX_FILE"] = str(copia)
        try:
            verifica_risoluzioni_index(root)
        except ValueError as errore:
            difetti.append("risoluzione incoerente, chiudi si fermerebbe: " + str(errore))
        finally:
            if prima is None:
                os.environ.pop("GIT_INDEX_FILE", None)
            else:
                os.environ["GIT_INDEX_FILE"] = prima
        for nome, argomenti, serve in CONTROLLI_STAGE:
            strumento = trova_strumento(root, nome)
            if strumento is None or (serve and not (root / serve).exists()):
                continue
            r = subprocess.run([sys.executable, str(strumento)] + [a.replace("{radice}", str(root)) for a in argomenti],
                               cwd=str(root), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode:
                coda = [riga for riga in (r.stdout + r.stderr).splitlines() if riga.strip()][-6:]
                difetti.append(nome + " fermerebbe il commit:\n      " + "\n      ".join(coda))
        # I passi bloccanti dell'hook pre-commit del progetto cercano lo strumento anche nella copia
        # dei modelli, che chiudi non lancia: senza ripeterli qui un verde precedeva un commit che
        # l'hook rifiuta, per esempio dove manca gitleaks (/code-review del 2026-12-23).
        for passo, nome in HOOK_STAGE:
            if not (root / ".githooks/pre-commit.d" / passo).is_file():
                continue
            gia = trova_strumento(root, nome)
            strumento = next((root / c / nome for c in ("tools", ".claude/templates/tools") if (root / c / nome).is_file()), None)
            if strumento is None or strumento == gia:
                continue
            r = subprocess.run([sys.executable, str(strumento), "--radice", str(root), "--stage"],
                               cwd=str(root), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode:
                coda = [riga for riga in (r.stdout + r.stderr).splitlines() if riga.strip()][-6:]
                difetti.append("l'hook pre-commit del progetto (passo " + passo + ") fermerebbe il commit:\n      "
                               + "\n      ".join(coda))
    return difetti


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radice", default=".")
    parser.add_argument("--snapshot", help="salva l'inventario per la conferma manuale")
    parser.add_argument("--verifica", help="rifiuta cambiamenti successivi all'inventario")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--paths0", action="store_true")
    parser.add_argument("--stage-risoluzioni", action="store_true")
    parser.add_argument("--prepara-stage", action="store_true", help="mette in stage i file della conferma verificata")
    parser.add_argument("--prova-chiusura", action="store_true",
                        help="la chiusura a secco: inventario e controlli sullo stage su una copia dell'indice")
    args = parser.parse_args()
    if args.prepara_stage and not args.verifica:
        parser.error("--prepara-stage richiede --verifica e il suo inventario confermato")
    try:
        root = Path(args.radice).resolve()
        if args.stage_risoluzioni:
            verifica_risoluzioni_index(root)
            print("Risoluzioni e contenuti nello stage coerenti.")
            return 0
        data = controlla(root, inventario(root))
        if args.prova_chiusura:
            difetti = prova_chiusura(root, data)
            for d in difetti:
                print("Chiusura fermata: " + d, file=sys.stderr)
            if not difetti:
                print("Prova della chiusura: " + str(len(data["paths"])) + " file passerebbero i controlli del commit")
                for message in data["warnings"]:
                    print("AVVISO: " + message)
            return 1 if difetti else 0
        if args.verifica:
            expected = json.loads(Path(args.verifica).read_text(encoding="utf-8"))
            keys = ("head", "paths", "files", "staged")
            if any(data.get(key) != expected.get(key) for key in keys):
                raise ValueError("file cambiati dopo l'anteprima: ripetere controlli e conferma")
        if args.prepara_stage:
            stage_da_elenco(root, data["paths"])
        if args.snapshot:
            Path(args.snapshot).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        if args.paths0:
            sys.stdout.buffer.write(b"\0".join(p.encode("utf-8") for p in data["paths"]) + b"\0")
        elif args.json:
            print(json.dumps(data))
        else:
            print("Perimetro: " + str(len(data["paths"])) + " file")
            for message in data["warnings"]:
                print("AVVISO: " + message)
        return 0
    except (ValueError, OSError, KeyError, IndexError) as error:
        print("Chiusura fermata: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
