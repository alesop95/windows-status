#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Confronta lo stato pubblico o privato dichiarato dal progetto con quello che il servizio riporta.

Perche' esiste. La regola di anonimizzazione si attiva quando il repository e' leggibile
oltre la cerchia che lo scrive, ma la visibilita' e' un attributo che cambia con un clic e
che nessuno ricontrolla: un repository nato privato puo' diventare pubblico per errore o
per decisione presa altrove, e in quel momento tutto cio' che e' stato scritto confidando
sulla privatezza diventa pubblico insieme alla sua storia, senza che niente lo dica. La
dichiarazione nel CLAUDE.md, chiesta dalla lezione L-001 di un progetto istanziato del
2026-10-28, rende azionabile la regola ma invecchia da sola: questo controllo la rilegge
e la confronta con il servizio a ogni chiusura.

Tre esiti e non due, come prescrive il riferimento della skill `prove-che-misurano`.
Conforme: dichiarato e osservato coincidono. Non conforme: differiscono, e il controllo
fallisce, perche' significa che il progetto sta lavorando con un presupposto sbagliato.
Non verificabile: manca `gh`, manca l'autenticazione, oppure il remoto non e' su un
servizio che sappiamo interrogare; non fallisce, ma lo dichiara invece di tacere, perche'
un ripiego letto come conformita' e' il modo di fallire che questo controllo esiste per
evitare.

La dichiarazione sta nel CLAUDE.md del progetto, dove l'agente la legge a ogni sessione,
in un commento che il rendering non mostra:

    <!-- visibilita: private, verificata il 2026-10-28 -->

I valori ammessi sono quelli del servizio, cioe' public, private e internal. Senza la
riga il controllo avvisa e non blocca, perche' un progetto che non l'ha ancora scritta
non e' in pericolo per questo: diventa un errore solo quando la riga c'e' e mente.

Uso:
    python tools/check-visibilita.py              controlla il progetto corrente
    python tools/check-visibilita.py --giorni 90  avvisa se la verifica e' piu' vecchia
    python tools/check-visibilita.py --autotest   esegue le prove interne
    python tools/check-visibilita.py --account <owner> [--account <altro>] --cartelle <dir> [<dir>]
                                                  censisce tutti i repository dell'account

Il censimento per account (dal 2026-12-23, L-025 di un progetto istanziato) guarda anche i
repository che non discendono dal template e quindi non dichiarano niente: un repository di
utilita' personale con gli script di backup della macchina era pubblico e nessun controllo lo
vedeva. Elenca con `gh repo list` i repository di ogni account, cerca nelle cartelle date i
cloni locali e la loro dichiarazione, e segnala i pubblici che nessun clone dichiara pubblici.
Fallisce solo quando un repository pubblico e' dichiarato privato o interno da un suo clone.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import subprocess
import sys
from pathlib import Path

DICHIARAZIONE = re.compile(
    r"<!--\s*visibilit[aà]\s*:\s*(public|private|internal)\s*,\s*"
    r"verificata il (\d{4}-\d{2}-\d{2})\s*-->",
    re.I,
)
AMMESSI = {"public", "private", "internal"}


def dichiarata(radice: Path) -> tuple[str, str] | None:
    """Legge la riga di dichiarazione dal CLAUDE.md del progetto, se c'e'."""
    for nome in ("CLAUDE.md", ".claude/CLAUDE.md"):
        f = radice / nome
        if not f.is_file():
            continue
        m = DICHIARAZIONE.search(f.read_text(encoding="utf-8", errors="replace"))
        if m:
            return m.group(1).lower(), m.group(2)
    return None


def slug_da_remoto(radice: Path) -> str | None:
    """owner/repo dal remoto origin, nelle forme SSH con alias, SSH canonica e HTTPS."""
    r = subprocess.run(["git", "-C", str(radice), "config", "--get", "remote.origin.url"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    url = r.stdout.strip()
    if not url:
        return None
    m = re.search(r"[:/]([^/:]+)/([^/]+?)(?:\.git)?$", url)
    if not m:
        return None
    return f"{m.group(1)}/{m.group(2)}"


def osservata(slug: str) -> tuple[str | None, str]:
    """Chiede al servizio. Torna (visibilita, motivo) e la visibilita' e' None se non si sa."""
    try:
        r = subprocess.run(["gh", "api", f"repos/{slug}", "--jq", ".visibility"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return None, "gh non e' installato"
    v = r.stdout.strip().lower()
    if r.returncode != 0 or v not in AMMESSI:
        detto = (r.stderr or r.stdout).strip().splitlines()
        return None, "gh non ha risposto con una visibilita' (%s)" % (detto[-1][:90] if detto else "nessun messaggio")
    return v, ""


def controlla(radice: Path, giorni: int) -> int:
    d = dichiarata(radice)
    slug = slug_da_remoto(radice)
    if slug is None:
        print("check-visibilita: nessun remoto origin, niente da confrontare")
        return 0
    if d is None:
        print("check-visibilita: AVVISO, il CLAUDE.md non dichiara la visibilita' del repository.")
        print("  Si scrive una riga come questa, dove l'agente la legge a ogni sessione:")
        print("    <!-- visibilita: private, verificata il %s -->" % dt.date.today().isoformat())
        print("  Senza di essa la regola di anonimizzazione resta una prescrizione senza presupposto.")
        return 0

    detta, quando = d
    vista, motivo = osservata(slug)
    if vista is None:
        print("check-visibilita: NON VERIFICABILE per %s: %s" % (slug, motivo))
        print("  Dichiarata %s il %s, non confermata. Non e' un verde: e' un controllo che non ha guardato."
              % (detta, quando))
        return 0

    if vista != detta:
        print("check-visibilita: NON CONFORME. %s e' %s, il CLAUDE.md dichiara %s dal %s."
              % (slug, vista.upper(), detta, quando))
        if vista == "public":
            print("  Il repository e' leggibile da chiunque, insieme a tutta la sua storia:")
            print("  la regola di anonimizzazione si applica, e cio' che e' gia' dentro va guardato.")
        print("  Si corregge la riga nel CLAUDE.md, con la data di oggi, dopo aver deciso che fare.")
        return 1

    eta = (dt.date.today() - dt.date.fromisoformat(quando)).days
    print("check-visibilita: %s e' %s, come dichiarato il %s (%d giorni fa)." % (slug, vista, quando, eta))
    if eta > giorni:
        print("  AVVISO: la verifica ha piu' di %d giorni. Si aggiorna la data nel CLAUDE.md." % giorni)
    return 0


def repository_account(owner: str) -> tuple[list[dict] | None, str]:
    """I repository di un account con la visibilita', da gh. None se gh non risponde."""
    try:
        r = subprocess.run(["gh", "repo", "list", owner, "--limit", "1000", "--json", "nameWithOwner,visibility"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return None, "gh non e' installato"
    if r.returncode != 0:
        detto = (r.stderr or r.stdout).strip().splitlines()
        return None, detto[-1][:90] if detto else "nessun messaggio"
    import json
    return json.loads(r.stdout or "[]"), ""


def dichiarazioni_locali(cartelle: list[Path]) -> dict[str, str]:
    """owner/repo in minuscolo verso la visibilita' dichiarata, dai cloni nelle cartelle date."""
    trovate = {}
    for cartella in cartelle:
        if not cartella.is_dir():
            continue
        for radice in sorted(c for c in cartella.iterdir() if (c / ".git").exists()):
            slug, d = slug_da_remoto(radice), dichiarata(radice)
            if slug and d:
                trovate[slug.lower()] = d[0]
    return trovate


def classifica_account(repos: list[dict], dichiarati: dict[str, str]) -> tuple[list, list, list]:
    """(pubblici dichiarati, pubblici non dichiarati, pubblici dichiarati altro)."""
    ok, ignoti, contrari = [], [], []
    for repo in sorted(repos, key=lambda x: x["nameWithOwner"].lower()):
        if str(repo.get("visibility", "")).lower() != "public":
            continue
        detto = dichiarati.get(repo["nameWithOwner"].lower())
        (ok if detto == "public" else ignoti if detto is None else contrari).append((repo["nameWithOwner"], detto))
    return ok, ignoti, contrari


def utente_gh() -> str | None:
    try:
        r = subprocess.run(["gh", "api", "user", "--jq", ".login"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return None
    return r.stdout.strip() or None


def censisci_account(owners: list[str], cartelle: list[Path]) -> int:
    dichiarati = dichiarazioni_locali(cartelle)
    utente = utente_gh()
    esito = 0
    for owner in owners:
        repos, motivo = repository_account(owner)
        if repos is None:
            print("check-visibilita: NON VERIFICABILE per l'account %s: %s" % (owner, motivo))
            continue
        ok, ignoti, contrari = classifica_account(repos, dichiarati)
        print("check-visibilita: account %s, %d repository, %d pubblici" % (owner, len(repos), len(ok) + len(ignoti) + len(contrari)))
        if utente and utente.lower() != owner.lower():
            # Un utente diverso dal proprietario vede soltanto i pubblici: il conteggio dei privati
            # non e' una misura, e lo si dice invece di lasciarlo leggere come zero.
            print("  gh e' autenticato come un altro utente: i repository privati dell'account non sono visibili")
        for nome, _ in ok:
            print("  pubblico e dichiarato tale: %s" % nome)
        for nome, _ in ignoti:
            print("  AVVISO pubblico e non dichiarato da nessun clone nelle cartelle date: %s" % nome)
        for nome, detto in contrari:
            print("  NON CONFORME pubblico, il clone locale lo dichiara %s: %s" % (detto, nome))
            esito = 1
    return esito


def autotest() -> int:
    casi = rossi = 0

    def caso(nome: str, ok: bool) -> None:
        nonlocal casi, rossi
        casi += 1
        if not ok:
            rossi += 1
        print("%s %s" % ("ok  " if ok else "ROSSO", nome))

    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "CLAUDE.md").write_text("# prova\n\n<!-- visibilita: private, verificata il 2026-10-28 -->\n",
                                     encoding="utf-8")
        caso("la dichiarazione si legge dal CLAUDE.md", dichiarata(p) == ("private", "2026-10-28"))

        (p / "CLAUDE.md").write_text("# prova\n\n<!-- visibilità : PUBLIC , verificata il 2026-01-02 -->\n",
                                     encoding="utf-8")
        caso("accetta l'accento, gli spazi e le maiuscole", dichiarata(p) == ("public", "2026-01-02"))

        (p / "CLAUDE.md").write_text("# prova\n\nNessuna dichiarazione qui.\n", encoding="utf-8")
        caso("senza la riga torna None e non indovina", dichiarata(p) is None)

        (p / "CLAUDE.md").write_text("# prova\n\n<!-- visibilita: segreto, verificata il 2026-10-28 -->\n",
                                     encoding="utf-8")
        caso("un valore fuori dai tre ammessi non si accetta", dichiarata(p) is None)

        (p / "CLAUDE.md").write_text("# prova\n\n<!-- visibilita: private, verificata il ieri -->\n",
                                     encoding="utf-8")
        caso("una data non in forma ISO non si accetta", dichiarata(p) is None)

    # Gli indirizzi di prova sono inventati e nessuno di essi e' di una persona vera: questo
    # file e' tracciato e il template lo propaga in ogni progetto, quindi un identificativo
    # reale scritto qui si moltiplica per il numero dei repository che ne discendono. E' la
    # stessa ragione per cui l'autotest dell'anonimizzazione non porta mai un valore reale,
    # e il 2026-10-28 la guardia test-identita-personali ha fermato la passata proprio qui.
    for url, atteso in [
        ("git@alias-di-macchina:organizzazione-finta/progetto.git", "organizzazione-finta/progetto"),
        ("git@servizio.example:utente-finto/altro-progetto.git", "utente-finto/altro-progetto"),
        ("https://github.com/pola-rs/polars", "pola-rs/polars"),
    ]:
        m = re.search(r"[:/]([^/:]+)/([^/]+?)(?:\.git)?$", url)
        caso("dal remoto %s si ricava owner/repo" % url.split(":")[0],
             m is not None and f"{m.group(1)}/{m.group(2)}" == atteso)

    # Censimento per account (L-025): un pubblico senza dichiarazione si segnala, uno dichiarato
    # privato e' contrario, i privati non contano.
    repos = [{"nameWithOwner": "utente-finto/dichiarato", "visibility": "PUBLIC"},
             {"nameWithOwner": "utente-finto/utilita", "visibility": "PUBLIC"},
             {"nameWithOwner": "utente-finto/mente", "visibility": "PUBLIC"},
             {"nameWithOwner": "utente-finto/privato", "visibility": "PRIVATE"}]
    ok, ignoti, contrari = classifica_account(repos, {"utente-finto/dichiarato": "public", "utente-finto/mente": "private"})
    caso("il censimento per account separa dichiarati, ignoti e contrari",
         [n for n, _ in ok] == ["utente-finto/dichiarato"] and [n for n, _ in ignoti] == ["utente-finto/utilita"]
         and contrari == [("utente-finto/mente", "private")])
    with tempfile.TemporaryDirectory() as d:
        clone = Path(d) / "progetto"
        clone.mkdir()
        subprocess.run(["git", "init", "-q", str(clone)], capture_output=True)
        subprocess.run(["git", "-C", str(clone), "remote", "add", "origin", "git@servizio.example:Utente-Finto/Progetto.git"],
                       capture_output=True)
        (clone / "CLAUDE.md").write_text("<!-- visibilita: public, verificata il 2026-12-23 -->\n", encoding="utf-8")
        caso("le dichiarazioni locali si leggono dai cloni, con lo slug in minuscolo",
             dichiarazioni_locali([Path(d)]) == {"utente-finto/progetto": "public"})

    v, motivo = osservata("questo-owner-non-esiste-xyz/questo-repo-non-esiste-xyz")
    caso("un repository irraggiungibile e' NON VERIFICABILE e non conforme", v is None and bool(motivo))

    print("\n%d casi superati su %d" % (casi - rossi, casi))
    return 1 if rossi else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("radice", nargs="?", default=".", type=Path)
    ap.add_argument("--giorni", type=int, default=180,
                    help="oltre questa eta' della verifica si avvisa (default: 180)")
    ap.add_argument("--autotest", action="store_true")
    ap.add_argument("--account", action="append", metavar="OWNER",
                    help="censisce tutti i repository dell'account; si ripete per piu' account")
    ap.add_argument("--cartelle", nargs="+", type=Path, default=[],
                    help="con --account, le cartelle che contengono i cloni locali da cui leggere le dichiarazioni")
    a = ap.parse_args()
    if a.autotest:
        return autotest()
    if a.account:
        return censisci_account(a.account, [c.resolve() for c in a.cartelle])
    return controlla(a.radice.resolve(), a.giorni)


if __name__ == "__main__":
    sys.exit(main())
