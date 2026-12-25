"""Il gate misura le decisioni e riconosce i settori in modo deterministico (audit del 2026-12-22, M4).

Prima il riconoscimento dei settori era solo un giudizio dell'agente, la tornata segnava come viste
tutte le voci del catalogo e un progetto con 94 voci mai decise risultava «in pari». Queste prove
esercitano lo strumento vero, da riga di comando, su un template e un progetto costruiti: misure e
proposta di --settori, persistenza delle decisioni di settore, debito sui settori pertinenti,
--viste, stati di-sistema e di-account, rifiuti da rivedere, priorità di anonymization e matrice.
"""

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

STRUMENTI = Path(__file__).resolve().parents[1]
VERIFICA = STRUMENTI / "verifica-pacchetti.py"
SETTORI_VERI = STRUMENTI.parent / "settori.json"
CATALOGO_VERO = STRUMENTI.parent / "PACKAGES.md"

spec = importlib.util.spec_from_file_location("verifica_pacchetti_settori", VERIFICA)
vp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vp)

CATALOGO = """# Pacchetti

## Catalogo

### Sviluppo, qualità e revisione del codice

| Pacchetto | Cosa fa | Quando offrirlo | Cosa istanzia | Note |
|---|---|---|---|---|
| `alfa` | prova | sempre | niente | nessuna |
| `beta` | prova | sempre | niente | nessuna |
| `analisi-codice` | prova | Non passa dal gate: skill di sistema | niente | nessuna |

### Voce, audio e trascrizione

| Pacchetto | Cosa fa | Quando offrirlo | Cosa istanzia | Note |
|---|---|---|---|---|
| `gamma` | prova | sempre | niente | nessuna |

### Scrittura, documentazione e tipografia

| Pacchetto | Cosa fa | Quando offrirlo | Cosa istanzia | Note |
|---|---|---|---|---|
| `diagrams` | prova | sempre | niente | nessuna |
| `anonymization` | prova | sempre | niente | nessuna |

## Aggiungere un pacchetto
"""


def git(cartella, *args):
    subprocess.run(["git", "-C", str(cartella), *args], check=True, capture_output=True)


def lancia(progetto, template, *extra):
    r = subprocess.run([sys.executable, str(VERIFICA), "--progetto", str(progetto), "--template", str(template), *extra],
                       capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


@pytest.fixture
def ambiente(tmp_path):
    template, progetto = tmp_path / "template", tmp_path / "progetto"
    (template / ".claude/templates").mkdir(parents=True)
    (template / ".claude/templates/PACKAGES.md").write_text(CATALOGO, encoding="utf-8", newline="\n")
    shutil.copyfile(SETTORI_VERI, template / ".claude/templates/settori.json")
    progetto.mkdir()
    (progetto / "CLAUDE.md").write_text(
        "# prova\n\n## Che cosa è\n\nUn programma per i clienti dello studio. Il repository è pubblico.\n\n"
        "## Altro\n\nQui il template parla di audio e di trascrizione, e non conta.\n", encoding="utf-8", newline="\n")
    (progetto / "pyproject.toml").write_text("[project]\nname = 'prova'\n", encoding="utf-8")
    (progetto / "src").mkdir()
    for i in range(6):
        (progetto / "src" / f"m{i}.py").write_text("x = %d\n" % i, encoding="utf-8")
    for args in (("init", "-q", "-b", "main"), ("config", "user.name", "prova"),
                 ("config", "user.email", "prova@example.invalid"), ("add", "-A"),
                 ("commit", "-q", "--no-verify", "-m", "inizio")):
        git(progetto, *args)
    return template, progetto


def scrivi_registro(progetto, dati):
    (progetto / ".claude").mkdir(exist_ok=True)
    (progetto / ".claude/pacchetti.json").write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")


def test_settori_json_copre_ogni_settore_del_catalogo():
    cfg = vp.carica_settori(SETTORI_VERI)
    titoli = {v["titolo"] for v in cfg["settori"].values()}
    del_catalogo = set(vp.settori_catalogo(CATALOGO_VERO.read_text(encoding="utf-8")))
    assert del_catalogo, "il catalogo vero deve avere settori"
    assert del_catalogo == titoli, (sorted(del_catalogo - titoli), sorted(titoli - del_catalogo))
    tipi = {"commit", "codice", "estensioni", "cartelle", "file", "parole"}
    for sid, voce in cfg["settori"].items():
        assert voce["segnali"], sid
        assert all(s["tipo"] in tipi and int(s.get("min", 1)) >= 1 for s in voce["segnali"]), sid


def test_settori_misura_e_propone_senza_scrivere(ambiente):
    template, progetto = ambiente
    codice, uscita = lancia(progetto, template, "--settori")
    assert codice == 0, uscita
    riga_sviluppo = next(r for r in uscita.splitlines() if r.strip().startswith("[sviluppo]"))
    assert "proposto, da confermare" in riga_sviluppo
    assert "file di codice tracciati 6 (soglia 5)" in riga_sviluppo
    assert "manifest di un progetto software 1 (soglia 1)" in riga_sviluppo
    # le parole fuori dalla dichiarazione in testa a CLAUDE.md non contano
    assert "non proposto" in next(r for r in uscita.splitlines() if r.strip().startswith("[voce]"))
    assert "Settori pertinenti: sviluppo." in uscita
    assert "visibilità pubblico, materia di terzi clienti" in uscita
    assert not (progetto / ".claude/pacchetti.json").exists()


def test_decisione_di_settore_persistita_con_data_e_motivo_e_idempotente(ambiente):
    template, progetto = ambiente
    codice, uscita = lancia(progetto, template, "--escludi-settore", "sviluppo", "--motivo", "prova di esclusione")
    assert codice == 0, uscita
    f = progetto / ".claude/pacchetti.json"
    registro = json.loads(f.read_text(encoding="utf-8"))
    voce = registro["settori"]["sviluppo"]
    assert voce["stato"] == "escluso" and voce["motivo"] == "prova di esclusione"
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", voce["data"])
    prima = f.read_bytes()
    codice, uscita = lancia(progetto, template, "--escludi-settore", "sviluppo", "--motivo", "prova di esclusione")
    assert codice == 0 and "già registrato" in uscita
    assert f.read_bytes() == prima
    assert "Settori pertinenti: nessuno." in uscita
    assert lancia(progetto, template, "--conferma-settore", "voce")[0] == 2  # senza motivo
    assert lancia(progetto, template, "--conferma-settore", "inesistente", "--motivo", "x")[0] == 2
    assert f.read_bytes() == prima


def test_il_debito_conta_le_voci_pertinenti_mai_decise(ambiente):
    template, progetto = ambiente
    # Una tornata che registra tutto il catalogo come visto non mette più in pari il gate.
    codice, uscita = lancia(progetto, template, "--registra-tornata")
    assert codice == 0, uscita
    assert "Gate dovuto: 2 voci dei settori pertinenti (sviluppo) sono senza decisione" in uscita
    assert "5 voci su 5 mai decise" in uscita
    scrivi_registro(progetto, {**json.loads((progetto / ".claude/pacchetti.json").read_text(encoding="utf-8")),
                               "pacchetti": {"alfa": {"stato": "adottato"}, "beta": {"stato": "rifiutato", "motivo": "x"}}})
    codice, uscita = lancia(progetto, template, "--gate")
    assert codice == 0
    assert "Gate in pari" in uscita and "3 voci su 5 restano mai decise, tutte fuori dai settori pertinenti" in uscita
    # Confermare un settore lo rende pertinente anche senza segnali: gamma torna debito.
    lancia(progetto, template, "--conferma-settore", "voce", "--motivo", "il proprietario registra podcast")
    assert "1 voci dei settori pertinenti (sviluppo, voce)" in lancia(progetto, template, "--gate")[1]


def test_viste_registra_le_voci_presentate_accanto_al_catalogo(ambiente):
    template, progetto = ambiente
    codice, uscita = lancia(progetto, template, "--registra-tornata", "--viste", "alfa,beta")
    assert codice == 0, uscita
    assert "2 voci presentate al proprietario" in uscita
    registro = json.loads((progetto / ".claude/pacchetti.json").read_text(encoding="utf-8"))
    assert registro["tornate"] == [{"data": registro["tornate"][0]["data"],
                                    "catalogo": ["alfa", "anonymization", "beta", "diagrams", "gamma"],
                                    "viste": ["alfa", "beta"]}]
    # le voci non presentate restano note: gamma non torna nuova, il debito resta sui pertinenti
    assert "mai state viste" not in uscita
    lancia(progetto, template, "--registra-tornata", "--viste", "beta", "--viste", "alfa")
    registro = json.loads((progetto / ".claude/pacchetti.json").read_text(encoding="utf-8"))
    assert len(registro["tornate"]) == 1
    assert lancia(progetto, template, "--registra-tornata", "--viste", "analisi-codice")[0] == 2


def test_viste_entra_nel_debito_e_la_tornata_dello_stesso_giorno_si_fonde(ambiente):
    template, progetto = ambiente
    # alfa presentata e non decisa, beta mai presentata: la riga lo distingue.
    codice, uscita = lancia(progetto, template, "--registra-tornata", "--viste", "alfa")
    assert codice == 0, uscita
    assert "2 voci dei settori pertinenti (sviluppo) sono senza decisione, 1 delle quali mai presentate" in uscita
    # La stessa tornata rifatta senza --viste non si accoda e non perde le voci presentate.
    codice, uscita = lancia(progetto, template, "--registra-tornata")
    registro = json.loads((progetto / ".claude/pacchetti.json").read_text(encoding="utf-8"))
    assert len(registro["tornate"]) == 1 and registro["tornate"][0]["viste"] == ["alfa"]
    codice, uscita = lancia(progetto, template, "--registra-tornata", "--viste", "beta")
    registro = json.loads((progetto / ".claude/pacchetti.json").read_text(encoding="utf-8"))
    assert registro["tornate"][0]["viste"] == ["alfa", "beta"]
    assert "mai presentate" not in uscita
    # Senza nessuna tornata con --viste il conteggio non si dà: non c'è niente con cui confrontare.
    scrivi_registro(progetto, {"versione": 1, "pacchetti": {}, "tornate": [
        {"data": "2026-12-01", "catalogo": ["alfa", "anonymization", "beta", "diagrams", "gamma"]}]})
    assert "mai presentate" not in lancia(progetto, template, "--gate")[1]


def test_settori_non_misurati_o_senza_voce_si_dichiarano(ambiente):
    template, progetto = ambiente
    scrivi_registro(progetto, {"versione": 1, "pacchetti": {
        "alfa": {"stato": "adottato"}, "beta": {"stato": "rifiutato", "motivo": "x"}}})
    (template / ".claude/templates/settori.json").write_text("{non json", encoding="utf-8")
    righe = lancia(progetto, template, "--riepilogo")[1]
    assert "tutte fuori dai settori pertinenti" not in righe
    assert "I settori non sono stati misurati" in righe
    stato = vp.gate(progetto, CATALOGO, None)
    assert stato["settori_misurati"] is False and "non sono stati misurati" in vp.riga_gate(stato)
    # Un titolo del catalogo senza voce in settori.json resta mai proposto, e la riga lo dice.
    cfg = vp.carica_settori(SETTORI_VERI)
    cfg["settori"] = {k: v for k, v in cfg["settori"].items() if v["titolo"] != "Voce, audio e trascrizione"}
    riga = vp.riga_gate(vp.gate(progetto, CATALOGO, cfg))
    assert "senza voce in settori.json, mai proposti: Voce, audio e trascrizione" in riga
    assert "tutte fuori dai settori pertinenti" not in riga


def test_decisione_di_settore_malformata_e_un_valueerror(ambiente):
    template, progetto = ambiente
    scrivi_registro(progetto, {"versione": 1, "pacchetti": {}, "settori": {"voce": "escluso"}})
    with pytest.raises(ValueError):
        vp.gate(progetto, CATALOGO, vp.carica_settori(SETTORI_VERI))


def test_stati_di_sistema_e_di_account_e_migrazione_in_sola_proposta(ambiente):
    template, progetto = ambiente
    scrivi_registro(progetto, {"versione": 1, "pacchetti": {
        "analisi-codice": {"stato": "rifiutato", "motivo": "Skill di sistema."},
        "gamma": {"stato": "adottato", "motivo": "già in uso: skill di account, nessun file nel progetto"},
        "beta": {"stato": "rifiutato", "motivo": "non come plugin di account: copiata nel progetto"},
        "alfa": {"stato": "di-account", "motivo": "installata con -g"},
        "diagrams": {"stato": "di-sistema"},
        "graphify": {"stato": "adottato", "motivo": "istanziato nel progetto"},
        "craft-apps": {"stato": "adottato"}}})
    f = progetto / ".claude/pacchetti.json"
    prima = f.read_bytes()
    codice, uscita = lancia(progetto, template, "--migra-stati")
    assert codice == 0, uscita
    assert "analisi-codice: rifiutato -> di-sistema" in uscita
    assert "gamma: adottato -> di-account" in uscita
    assert "beta:" not in uscita
    # graphify è nell'elenco di-account ma è adottato senza un motivo di account: niente proposta.
    assert "graphify:" not in uscita
    assert f.read_bytes() == prima
    codice, uscita = lancia(progetto, template, "--riepilogo")
    assert codice == 0, uscita
    # Sempre disponibili: le voci fuori dal gate e le registrate di-sistema; non le di-account,
    # che stanno fra i non portabili, né craft-apps adottato, che sta fra gli adottati.
    assert "Sempre disponibili: analisi-codice, diagrams." in uscita
    assert "Non portabili, installati sull'account e non nel progetto: alfa, gamma." in uscita


def test_rifiuto_di_diagrams_con_file_mmd_e_da_rivedere(ambiente):
    template, progetto = ambiente
    schema = progetto / ".claude/context/diagrams/rete.mmd"
    schema.parent.mkdir(parents=True)
    schema.write_text("graph TD\n", encoding="utf-8")
    scrivi_registro(progetto, {"versione": 1, "pacchetti": {"diagrams": {"stato": "rifiutato", "motivo": "non serve"}}})
    assert "Rifiuto da rivedere: diagrams è rifiutato ma il progetto ha 1 file .mmd" in lancia(progetto, template, "--settori")[1]
    scrivi_registro(progetto, {"versione": 1, "pacchetti": {"diagrams": {"stato": "rifiutato", "motivo": "Mermaid si legge già"}}})
    assert "Rifiuto da rivedere" not in lancia(progetto, template, "--settori")[1]


def test_anonymization_ha_priorita_quando_ricorrono_le_due_condizioni(ambiente):
    template, progetto = ambiente
    righe = lancia(progetto, template, "--riepilogo")[1].splitlines()
    assert righe[1].startswith("Priorità anonymization: repository pubblico con materia di terzi (clienti)")
    scrivi_registro(progetto, {"versione": 1, "pacchetti": {"anonymization": {"stato": "adottato"}}})
    assert "Priorità anonymization" not in lancia(progetto, template, "--riepilogo")[1]
    (progetto / "CLAUDE.md").write_text("# prova\n\nUn programma per i clienti. Il repository è privato.\n", encoding="utf-8")
    scrivi_registro(progetto, {"versione": 1, "pacchetti": {}})
    assert "Priorità anonymization" not in lancia(progetto, template, "--riepilogo")[1]


def test_matrice_dice_il_valore_di_ogni_voce_pertinente_o_decisa(ambiente):
    template, progetto = ambiente
    scrivi_registro(progetto, {"versione": 1, "pacchetti": {
        "beta": {"stato": "rifiutato", "motivo": "coperto"}, "gamma": {"stato": "di-account"}}})
    codice, uscita = lancia(progetto, template, "--matrice")
    assert codice == 0, uscita
    riga = json.loads(uscita)
    assert riga["settori_pertinenti"] == ["sviluppo"]
    valori = {n: v["valore"] for n, v in riga["pacchetti"].items()}
    assert valori == {"alfa": "mai deciso", "beta": "rifiutato con motivo", "gamma": "non portabile"}
    assert riga["pacchetti"]["gamma"]["pertinente"] is False


def test_registro_scritto_conserva_il_fine_riga(ambiente):
    template, progetto = ambiente
    (progetto / ".claude").mkdir()
    f = progetto / ".claude/pacchetti.json"
    f.write_bytes(b'{\r\n  "versione": 1,\r\n  "pacchetti": {}\r\n}\r\n')
    assert lancia(progetto, template, "--conferma-settore", "sviluppo", "--motivo", "codice")[0] == 0
    dati = f.read_bytes()
    assert b"\r\n" in dati and b"\n" not in dati.replace(b"\r\n", b"")


def test_settori_pubblicati_malformati_non_passano_per_assenti():
    """La passata valida il settori.json pubblicato come carica_settori fa con quello locale."""
    for cattivo in ({"versione": 1}, {"versione": 2, "settori": {}}, {"versione": 1, "settori": {"X Y": {}}}):
        with pytest.raises(ValueError):
            vp.valida_settori(cattivo)
    assert vp.valida_settori(json.loads(SETTORI_VERI.read_text(encoding="utf-8-sig")))["versione"] == 1
