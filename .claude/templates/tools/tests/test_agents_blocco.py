"""Il blocco del template in AGENTS.md arriva nei progetti che hanno gia' il file (passo 8e, M6g).

AGENTS.md e' del progetto e la passata non lo riscrive: un'istruzione nuova per Codex arrivava solo
ai progetti nuovi. Le prove guardano che il blocco arrivi, che il testo del progetto resti, che la
seconda passata non cambi niente e che un progetto senza AGENTS.md non ne riceva uno col solo blocco.
"""

import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
TEMPLATE = TOOLS.parents[2]
STRUMENTO = TOOLS / "allinea-dal-template.py"
INIZIO = "<!-- >>> istruzioni del template"


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def progetto(tmp_path, agents=None):
    tmp_path.mkdir(exist_ok=True)
    (tmp_path / "README.md").write_text("prova\n", encoding="utf-8")
    if agents is not None:
        (tmp_path / "AGENTS.md").write_text(agents, encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "-qm", "base")


def pubblicato(tmp_path, blocco=None, senza_modello=False):
    """Una copia del template in cui il blocco e' committato: la passata legge il blocco dalla
    versione pubblicata, quindi la prova non dipende dal fatto che il file sia gia' nel commit."""
    tpl = tmp_path / "template"
    subprocess.run(["git", "clone", "-q", "--local", "--shared", str(TEMPLATE), str(tpl)], check=True, capture_output=True)
    dest = tpl / ".claude/templates/agents-blocco.md"
    dest.write_bytes(blocco.encode("utf-8") if blocco is not None else (TEMPLATE / ".claude/templates/agents-blocco.md").read_bytes())
    git(tpl, "add", "-f", str(dest.relative_to(tpl)))
    if senza_modello:
        # senza il modello il passo 6b non produce AGENTS.md e il file nasce da codex-parita
        git(tpl, "rm", "-q", ".claude/templates/AGENTS.md")
    git(tpl, "-c", "user.name=x", "-c", "user.email=prova@example.invalid", "commit", "--allow-empty", "-qm", "blocco")
    return tpl


def allinea(prj, tpl):
    r = subprocess.run([sys.executable, str(STRUMENTO), "--template", str(tpl), "--progetto", str(prj),
                        "--applica"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout + r.stderr


def test_blocco_arriva_resta_unico_e_conserva_il_progetto(tmp_path):
    tpl, prj = pubblicato(tmp_path), tmp_path / "prj"
    progetto(prj)
    allinea(prj, tpl)
    f = prj / "AGENTS.md"
    # il progetto aggiunge una propria istruzione al file nato dal modello
    f.write_text(f.read_text(encoding="utf-8") + "\nRiga scritta a mano.\n", encoding="utf-8")
    allinea(prj, tpl)
    primo = f.read_text(encoding="utf-8")
    assert "Riga scritta a mano." in primo and primo.count(INIZIO) == 1 and "/hooks" in primo
    allinea(prj, tpl)
    assert f.read_text(encoding="utf-8") == primo


def test_conflitto_lascia_agents_e_mette_il_blocco_nella_proposta(tmp_path):
    tpl, prj = pubblicato(tmp_path), tmp_path / "prj"
    progetto(prj, "# Istruzioni del progetto\n\nRiga scritta a mano.\n")
    allinea(prj, tpl)
    assert (prj / "AGENTS.md").read_text(encoding="utf-8") == "# Istruzioni del progetto\n\nRiga scritta a mano.\n"
    proposta = prj / "AGENTS.md.conflitto"
    assert proposta.exists() and proposta.read_text(encoding="utf-8").count(INIZIO) == 1


def test_agents_nato_nella_passata_ha_il_blocco_ed_e_stabile(tmp_path):
    tpl, prj = pubblicato(tmp_path), tmp_path / "prj"
    progetto(prj)
    allinea(prj, tpl)
    f = prj / "AGENTS.md"
    assert f.exists()
    primo = f.read_text(encoding="utf-8")
    # nasce dal modello, non dal solo blocco, e porta il blocco gia' alla prima passata
    assert not primo.lstrip().startswith(INIZIO) and primo.count(INIZIO) == 1
    allinea(prj, tpl)
    assert f.read_text(encoding="utf-8") == primo


def test_agents_nato_da_codex_parita_ha_il_blocco(tmp_path):
    tpl, prj = pubblicato(tmp_path, senza_modello=True), tmp_path / "prj"
    progetto(prj)
    allinea(prj, tpl)
    f = prj / "AGENTS.md"
    assert f.exists() and f.read_text(encoding="utf-8").count(INIZIO) == 1
    primo = f.read_text(encoding="utf-8")
    allinea(prj, tpl)
    assert f.read_text(encoding="utf-8") == primo


def test_blocco_non_pubblicato_non_arriva(tmp_path):
    tpl, prj = pubblicato(tmp_path, "Testo pubblicato.\n"), tmp_path / "prj"
    (tpl / ".claude/templates/agents-blocco.md").write_text("Testo NON committato.\n", encoding="utf-8")
    progetto(prj)
    allinea(prj, tpl)
    testo = (prj / "AGENTS.md").read_text(encoding="utf-8")
    assert "Testo pubblicato." in testo and "NON committato" not in testo


def test_hook_proprio_del_progetto_resta_suo(tmp_path):
    tpl, prj = pubblicato(tmp_path), tmp_path / "prj"
    progetto(prj, "# Istruzioni\n")
    hook = prj / ".githooks" / "pre-commit"
    hook.parent.mkdir()
    hook.write_text("#!/bin/sh\nnpm run lint\n", encoding="utf-8")
    uscita = allinea(prj, tpl)
    assert hook.read_text(encoding="utf-8") == "#!/bin/sh\nnpm run lint\n"
    assert not (prj / ".githooks" / "pre-commit.conflitto").exists()
    assert "hook proprio del progetto" in uscita


def test_notes_ignorato_dopo_la_passata(tmp_path):
    tpl, prj = pubblicato(tmp_path), tmp_path / "prj"
    progetto(prj)
    allinea(prj, tpl)
    r = subprocess.run(["git", "-C", str(prj), "check-ignore", "-q", "--no-index", "_notes/x.json"])
    assert r.returncode == 0
    primo = (prj / ".gitignore").read_text(encoding="utf-8")
    allinea(prj, tpl)
    assert (prj / ".gitignore").read_text(encoding="utf-8") == primo and primo.count("_notes/") == 1


def test_agents_risolto_senza_blocco_ha_la_firma_del_file_scritto(tmp_path):
    """/code-review del 2026-12-23: --risolto firmava AGENTS.md prima che il passo 8e vi aggiungesse
    il blocco, e il commit si fermava su una risoluzione incoerente."""
    import hashlib
    import json
    tpl, prj = pubblicato(tmp_path), tmp_path / "prj"
    progetto(prj, "# Istruzioni del progetto\n\nRiga scritta a mano.\n")
    allinea(prj, tpl)
    r = subprocess.run([sys.executable, str(STRUMENTO), "--template", str(tpl), "--progetto", str(prj),
                        "--applica", "--risolto", "AGENTS.md"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    scritto = (prj / "AGENTS.md").read_bytes()
    assert scritto.decode("utf-8").count(INIZIO) == 1
    voce = json.loads((prj / ".claude/allineamento-risolti.json").read_text(encoding="utf-8"))["AGENTS.md"]
    assert voce["locale_sha256_lf"] == hashlib.sha256(scritto.replace(b"\r\n", b"\n")).hexdigest()


def test_agents_risolto_senza_applica_firma_il_disco(tmp_path):
    """/code-review del 2026-12-23: senza --applica la passata non scrive, e la firma deve restare
    quella del file su disco, non del contenuto con il blocco che non arriva mai."""
    import hashlib
    import json
    tpl, prj = pubblicato(tmp_path), tmp_path / "prj"
    progetto(prj, "# Istruzioni del progetto\n\nRiga scritta a mano.\n")
    allinea(prj, tpl)
    r = subprocess.run([sys.executable, str(STRUMENTO), "--template", str(tpl), "--progetto", str(prj),
                        "--risolto", "AGENTS.md"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    disco = (prj / "AGENTS.md").read_bytes()
    voce = json.loads((prj / ".claude/allineamento-risolti.json").read_text(encoding="utf-8"))["AGENTS.md"]
    assert voce["locale_sha256_lf"] == hashlib.sha256(disco.replace(b"\r\n", b"\n")).hexdigest()


def test_risolto_a_secco_poi_applicato_firma_il_file_col_blocco(tmp_path):
    """/code-review del 2026-12-23: --risolto senza --applica firmava il file senza blocco, la corsa
    con --applica vi scriveva il blocco e lasciava la firma vecchia: il commit si fermava."""
    import hashlib
    import json
    tpl, prj = pubblicato(tmp_path), tmp_path / "prj"
    progetto(prj, "# Istruzioni del progetto\n\nRiga scritta a mano.\n")
    allinea(prj, tpl)
    subprocess.run([sys.executable, str(STRUMENTO), "--template", str(tpl), "--progetto", str(prj),
                    "--risolto", "AGENTS.md"], capture_output=True, check=True)
    allinea(prj, tpl)
    scritto = (prj / "AGENTS.md").read_bytes()
    assert scritto.decode("utf-8").count(INIZIO) == 1
    voce = json.loads((prj / ".claude/allineamento-risolti.json").read_text(encoding="utf-8"))["AGENTS.md"]
    assert voce["locale_sha256_lf"] == hashlib.sha256(scritto.replace(b"\r\n", b"\n")).hexdigest()


def test_risoluzione_registrata_prima_della_firma_senza_blocco_non_si_riapre(tmp_path):
    """/code-review del 2026-12-23: una voce con la sola firma del contenuto si riapriva quando la
    passata aggiungeva il blocco; ora riceve la firma senza blocco e resta risolta."""
    import json
    tpl, prj = pubblicato(tmp_path), tmp_path / "prj"
    progetto(prj, "# Istruzioni del progetto\n\nRiga scritta a mano.\n")
    allinea(prj, tpl)
    subprocess.run([sys.executable, str(STRUMENTO), "--template", str(tpl), "--progetto", str(prj),
                    "--risolto", "AGENTS.md"], capture_output=True, check=True)
    reg = prj / ".claude/allineamento-risolti.json"
    dati = json.loads(reg.read_text(encoding="utf-8"))
    del dati["AGENTS.md"]["senza_blocco_sha256"]
    reg.write_text(json.dumps(dati), encoding="utf-8")
    allinea(prj, tpl)
    assert (prj / "AGENTS.md").read_text(encoding="utf-8").count(INIZIO) == 1
    (prj / "AGENTS.md.conflitto").unlink(missing_ok=True)
    allinea(prj, tpl)
    assert not (prj / "AGENTS.md.conflitto").exists()
    assert json.loads(reg.read_text(encoding="utf-8"))["AGENTS.md"].get("senza_blocco_sha256")


def test_marcatore_orfano_non_cancella_il_testo_del_progetto(tmp_path):
    """/code-review del 2026-12-23: con la fine del blocco cancellata, la passata aggiungeva un secondo
    blocco e quella dopo sostituiva tutto dall'inizio orfano, testo del progetto compreso."""
    tpl, prj = pubblicato(tmp_path), tmp_path / "prj"
    progetto(prj)
    allinea(prj, tpl)
    f = prj / "AGENTS.md"
    testo = f.read_text(encoding="utf-8")
    fine = next(r for r in testo.splitlines() if r.startswith("<!-- <<< istruzioni del template"))
    rotto = testo.replace(fine + "\n", "") + "\n## Sezione del progetto\n\nDa conservare.\n"
    f.write_text(rotto, encoding="utf-8")
    allinea(prj, tpl)
    allinea(prj, tpl)
    dopo = f.read_text(encoding="utf-8")
    assert "Da conservare." in dopo and dopo.count(INIZIO) == 1
