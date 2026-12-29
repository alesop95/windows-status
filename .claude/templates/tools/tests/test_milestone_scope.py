"""La conferma di una milestone non può includere altro lavoro o uno stage preesistente."""

import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest


TOOLS = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("milestone_tested", TOOLS / "verifica-milestone.py")
milestone = importlib.util.module_from_spec(spec)
spec.loader.exec_module(milestone)


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    assert result.returncode == 0, result.stderr
    return result.stdout


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.name", "Fixture")
    git(tmp_path, "config", "user.email", "prova@example.invalid")
    (tmp_path / ".gitignore").write_text("_notes/\n", encoding="utf-8")
    (tmp_path / "uno.txt").write_text("prima\n", encoding="utf-8")
    # chiudi pretende i due controlli di sicurezza (L-032): qui bastano due finti verdi, nella copia dei modelli.
    modelli = tmp_path / ".claude/templates/tools"
    modelli.mkdir(parents=True)
    for nome in ("presidio-segreti.py", "test-identita-personali.py"):
        (modelli / nome).write_text("", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "Base della prova")
    (tmp_path / "uno.txt").write_text("dopo\n", encoding="utf-8")
    return tmp_path


def test_scope_excludes_other_session_files_and_leaves_stage_untouched(repo):
    (repo / "due.txt").write_text("altro lavoro\n", encoding="utf-8")
    data = milestone.inventario(repo)
    scope = repo / "_notes/COMMIT-SCOPE.json"
    scope.parent.mkdir()
    scope.write_text(json.dumps({"head": data["head"], "paths": ["uno.txt"]}), encoding="utf-8")
    before = git(repo, "diff", "--cached")
    report = milestone.controlla(repo, data)
    assert report["paths"] == ["uno.txt"]
    assert report["fuori_perimetro"] == ["due.txt"]
    assert git(repo, "diff", "--cached") == before


def test_preexisting_stage_is_preserved_and_rejected(repo):
    git(repo, "add", "uno.txt")
    before = git(repo, "diff", "--cached")
    with pytest.raises(ValueError, match="stage già presente"):
        milestone.controlla(repo, milestone.inventario(repo))
    assert git(repo, "diff", "--cached") == before


def test_content_change_after_preview_is_observable_even_when_names_are_identical(repo):
    first = milestone.controlla(repo, milestone.inventario(repo))
    (repo / "uno.txt").write_text("cambiato dopo i controlli\n", encoding="utf-8")
    second = milestone.controlla(repo, milestone.inventario(repo))
    assert first["paths"] == second["paths"]
    assert first != second


def test_adopted_teaching_warns_without_blocking_a_routine_change(repo):
    master = repo / ".claude/context/studio-didattico-master.md"
    master.parent.mkdir(parents=True)
    master.write_text("# Registro\n", encoding="utf-8")
    git(repo, "add", str(master))
    git(repo, "commit", "-q", "-m", "Livello didattico adottato")
    tool = repo / "tools/prova.py"
    tool.parent.mkdir()
    tool.write_text("print(1)\n", encoding="utf-8")
    report = milestone.controlla(repo, milestone.inventario(repo))
    assert any("Didattica adottata" in item for item in report["warnings"])


@pytest.mark.skipif(os.name != "nt", reason="esercita la variante PowerShell su Windows")
def test_windows_closure_rejects_preexisting_stage_before_committing(repo):
    git(repo, "add", "uno.txt")
    before = git(repo, "diff", "--cached")
    head = git(repo, "rev-parse", "HEAD")
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOOLS / "chiudi-sessione.ps1"),
         "-Radice", str(repo), "-Messaggio", "Aggiornato il file di prova", "-Si", "-NoPush", "-NoWipe"],
        capture_output=True, timeout=45,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert git(repo, "diff", "--cached") == before
    assert git(repo, "rev-parse", "HEAD") == head


@pytest.mark.skipif(os.name != "nt", reason="esercita la variante PowerShell su Windows")
def test_windows_closure_commits_only_prepared_scope_and_keeps_other_work(repo):
    (repo / "due.txt").write_text("lavoro di un'altra sessione\n", encoding="utf-8")
    scope = repo / "_notes/COMMIT-SCOPE.json"
    scope.parent.mkdir()
    scope.write_text(json.dumps({"head": milestone.inventario(repo)["head"], "paths": ["uno.txt"]}), encoding="utf-8")
    head = git(repo, "rev-parse", "HEAD")
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOOLS / "chiudi-sessione.ps1"),
         "-Radice", str(repo), "-Messaggio", "Aggiornato il file di prova", "-Si", "-NoPush", "-NoWipe"],
        capture_output=True, timeout=45,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert git(repo, "diff", "--cached") == b""
    assert git(repo, "rev-parse", "HEAD") != head
    assert git(repo, "show", "--format=", "--name-only", "HEAD").strip() == b"uno.txt"
    assert (repo / "due.txt").read_text(encoding="utf-8") == "lavoro di un'altra sessione\n"


def _marcatore(repo, voci):
    path = milestone.file_marcatore(repo)
    path.write_text(json.dumps({"scritto": "2026-11-12T10:00:00+01:00", "file": voci}), encoding="utf-8")
    return path


def test_delivery_from_template_blocks_a_commit_that_would_take_it(repo):
    _marcatore(repo, ["uno.txt"])
    with pytest.raises(ValueError, match="chiudi-allineamento"):
        milestone.controlla(repo, milestone.inventario(repo))


def test_delivery_outside_the_prepared_scope_only_warns(repo):
    (repo / "due.txt").write_text("lavoro della sessione\n", encoding="utf-8")
    _marcatore(repo, ["uno.txt"])
    data = milestone.inventario(repo)
    scope = repo / "_notes/COMMIT-SCOPE.json"
    scope.parent.mkdir()
    scope.write_text(json.dumps({"head": data["head"], "paths": ["due.txt"]}), encoding="utf-8")
    report = milestone.controlla(repo, data)
    assert report["paths"] == ["due.txt"]
    assert any("chiudi-allineamento" in w for w in report["warnings"])


def test_delivery_marker_removes_itself_once_its_files_are_committed(repo):
    path = _marcatore(repo, ["uno.txt"])
    git(repo, "commit", "-q", "-am", "Allineamento chiuso altrove")
    (repo / "tre.txt").write_text("lavoro nuovo\n", encoding="utf-8")
    report = milestone.controlla(repo, milestone.inventario(repo))
    assert report["paths"] == ["tre.txt"]
    assert not path.exists()


def test_delivery_folder_entry_covers_generated_adapters(repo):
    (repo / ".agents/skills/x").mkdir(parents=True)
    (repo / ".agents/skills/x/SKILL.md").write_text("adattatore\n", encoding="utf-8")
    git(repo, "commit", "-q", "-am", "Base")
    _marcatore(repo, [".agents/skills/"])
    with pytest.raises(ValueError, match="chiudi-allineamento"):
        milestone.controlla(repo, milestone.inventario(repo))


def test_unreadable_delivery_marker_does_not_stop_a_closure(repo):
    milestone.file_marcatore(repo).write_text("{non json", encoding="utf-8")
    assert milestone.controlla(repo, milestone.inventario(repo))["paths"] == ["uno.txt"]


def test_stage_of_a_large_scope_beyond_windows_command_line_limit(repo):
    # L-006 di un progetto istanziato, 2026-12-22: 723 percorsi passati a git add come argomenti
    # facevano una riga di 40.863 caratteri e Windows rifiutava la chiamata (limite 32.767).
    # Lo stage passa i percorsi su stdin, delimitati da NUL, e verifica che coincida col perimetro.
    cartella = repo / ("cartella-con-un-nome-volutamente-lungo-" * 2)
    cartella.mkdir()
    percorsi = []
    for i in range(800):
        f = cartella / f"file-numero-{i:04d}-con-nome-lungo-per-superare-il-limite.txt"
        f.write_text(f"{i}\n", encoding="utf-8")
        percorsi.append(f.relative_to(repo).as_posix())
    percorsi.append("uno.txt")
    assert sum(len(p) + 1 for p in percorsi) > 32767
    milestone.stage_da_elenco(repo, percorsi)
    staged = set(git(repo, "diff", "--cached", "--name-only").decode().split())
    assert staged == set(percorsi)


def test_stage_refuses_when_result_differs_from_scope(repo):
    (repo / "uno.txt").write_text("prima\n", encoding="utf-8")  # niente da mettere in stage
    with pytest.raises(ValueError, match="stage diverso dal perimetro"):
        milestone.stage_da_elenco(repo, ["uno.txt"])


# Dal 2026-12-23 (L-119 e L-013 di due progetti): un'unione di rami in corso si chiude con chiudi.
# Il commit prende l'indice dell'unione, che non si tocca; il resto dell'albero resta fuori.
def _unione(repo, conflitto=False):
    git(repo, "add", "uno.txt")
    git(repo, "commit", "-q", "-m", "Uno aggiornato")
    git(repo, "checkout", "-q", "-b", "altro")
    (repo / "tre.txt").write_text("dal ramo\n", encoding="utf-8")
    if conflitto:
        (repo / "uno.txt").write_text("dal ramo\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Lavoro del ramo")
    git(repo, "checkout", "-q", "main")
    (repo / "quattro.txt").write_text("da main\n", encoding="utf-8")
    if conflitto:
        (repo / "uno.txt").write_text("da main\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Lavoro di main")
    subprocess.run(["git", "-C", str(repo), "merge", "--no-ff", "--no-commit", "altro"], capture_output=True)
    (repo / "quattro.txt").write_text("da main, poi ritoccato da un'altra sessione\n", encoding="utf-8")
    (repo / "due.txt").write_text("lavoro di un'altra sessione\n", encoding="utf-8")


def test_merge_in_progress_scope_is_the_merge_stage_and_leaves_the_rest(repo):
    _unione(repo)
    prima = git(repo, "diff", "--cached")
    data = milestone.controlla(repo, milestone.inventario(repo))
    assert data["merge"] is True
    assert data["paths"] == ["tre.txt"]
    assert set(data["fuori_perimetro"]) == {"due.txt", "quattro.txt"}
    assert any("Unione di rami in corso" in w for w in data["warnings"])
    milestone.stage_da_elenco(repo, data["paths"])
    assert git(repo, "diff", "--cached") == prima
    assert git(repo, "rev-parse", "-q", "--verify", "MERGE_HEAD").strip()


def test_merge_keeps_the_delivery_marker_of_files_outside_the_merge_stage(repo):
    # /code-review del 2026-12-23: durante l'unione la consegna si leggeva sul solo stage, e il
    # marcatore di un file in sospeso fuori dallo stage si cancellava da se'.
    _unione(repo)
    marcatore = _marcatore(repo, ["due.txt"])
    milestone.controlla(repo, milestone.inventario(repo))
    assert marcatore.is_file()


def test_merge_with_empty_stage_stops_before_the_closure(repo):
    # /code-review del 2026-12-23: con l'unione aperta e niente in stage la prova a secco diceva
    # verde e lo stage vero si fermava su «stage diverso».
    git(repo, "add", "uno.txt")
    git(repo, "commit", "-q", "-m", "Uno aggiornato")
    git(repo, "checkout", "-q", "-b", "altro")
    (repo / "tre.txt").write_text("dal ramo\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Lavoro del ramo")
    git(repo, "checkout", "-q", "main")
    subprocess.run(["git", "-C", str(repo), "merge", "-s", "ours", "--no-commit", "altro"], capture_output=True)
    assert git(repo, "rev-parse", "-q", "--verify", "MERGE_HEAD").strip()
    (repo / "due.txt").write_text("sporco\n", encoding="utf-8")
    with pytest.raises(ValueError, match="senza niente in stage"):
        milestone.controlla(repo, milestone.inventario(repo))


def test_merge_with_unresolved_conflicts_stops(repo):
    _unione(repo, conflitto=True)
    with pytest.raises(ValueError, match="conflitti non risolti: uno.txt"):
        milestone.controlla(repo, milestone.inventario(repo))


def test_merge_scope_file_must_match_the_merge_stage(repo):
    _unione(repo)
    scope = repo / "_notes/COMMIT-SCOPE.json"
    scope.parent.mkdir()
    scope.write_text(json.dumps({"head": "x", "paths": ["due.txt"]}), encoding="utf-8")
    with pytest.raises(ValueError, match="stage dell'unione"):
        milestone.controlla(repo, milestone.inventario(repo))


def _chiudi_unione(repo, comando):
    _unione(repo)
    head = git(repo, "rev-parse", "HEAD").strip()
    result = subprocess.run(comando, capture_output=True, timeout=90)
    assert result.returncode == 0, (result.stdout + result.stderr).decode("utf-8", "replace")
    genitori = git(repo, "rev-list", "--parents", "-n", "1", "HEAD").split()
    assert len(genitori) == 3 and genitori[1] == head
    assert git(repo, "diff", "--name-only", "HEAD^1", "HEAD").strip() == b"tre.txt"
    assert (repo / "due.txt").read_text(encoding="utf-8") == "lavoro di un'altra sessione\n"
    assert "ritoccato" in (repo / "quattro.txt").read_text(encoding="utf-8")
    assert subprocess.run(["git", "-C", str(repo), "rev-parse", "-q", "--verify", "MERGE_HEAD"],
                          capture_output=True).returncode != 0


@pytest.mark.skipif(os.name != "nt", reason="esercita la variante PowerShell su Windows")
def test_windows_closure_commits_a_merge_and_keeps_other_work(repo):
    _chiudi_unione(repo, ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                          str(TOOLS / "chiudi-sessione.ps1"), "-Radice", str(repo),
                          "-Messaggio", "Unito il ramo altro", "-Si", "-NoPush", "-NoWipe"])


@pytest.mark.skipif(os.name == "nt", reason="esercita la variante Bash su Linux e macOS")
def test_bash_closure_commits_a_merge_and_keeps_other_work(repo):
    _chiudi_unione(repo, ["bash", str(TOOLS / "chiudi-sessione.sh"), "--radice", str(repo),
                          "--messaggio", "Unito il ramo altro", "--si", "--no-push", "--no-wipe"])


def _controllo_che_ferma(repo, comando):
    """Un controllo sullo stage che ferma il commit durante un'unione: lo stato dell'unione resta."""
    (repo / "tools").mkdir()
    (repo / "tools" / "test-identita-personali.py").write_text("import sys\nprint('fermo')\nsys.exit(1)\n", encoding="utf-8")
    git(repo, "add", "tools")
    git(repo, "commit", "-q", "-m", "Controllo finto")
    _unione(repo)
    prima = git(repo, "diff", "--cached")
    head = git(repo, "rev-parse", "HEAD")
    result = subprocess.run(comando, capture_output=True, timeout=90)
    assert result.returncode == 1, (result.stdout + result.stderr).decode("utf-8", "replace")
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "diff", "--cached") == prima
    assert git(repo, "rev-parse", "-q", "--verify", "MERGE_HEAD").strip()


@pytest.mark.skipif(os.name != "nt", reason="esercita la variante PowerShell su Windows")
def test_windows_closure_keeps_the_merge_when_a_check_stops_it(repo):
    _controllo_che_ferma(repo, ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                str(TOOLS / "chiudi-sessione.ps1"), "-Radice", str(repo),
                                "-Messaggio", "Unito il ramo altro", "-Si", "-NoPush", "-NoWipe"])


@pytest.mark.skipif(os.name == "nt", reason="esercita la variante Bash su Linux e macOS")
def test_bash_closure_keeps_the_merge_when_a_check_stops_it(repo):
    _controllo_che_ferma(repo, ["bash", str(TOOLS / "chiudi-sessione.sh"), "--radice", str(repo),
                                "--messaggio", "Unito il ramo altro", "--si", "--no-push", "--no-wipe"])


@pytest.mark.skipif(os.name != "nt", reason="esercita la variante PowerShell su Windows")
def test_windows_closure_asks_again_on_an_unexpected_answer(repo):
    # Dal 2026-12-23 (L-109): una risposta che non e' s ne' n si richiede, invece di annullare.
    head = git(repo, "rev-parse", "HEAD")
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOOLS / "chiudi-sessione.ps1"),
         "-Radice", str(repo), "-Messaggio", "Aggiornato il file di prova", "-NoPush", "-NoWipe"],
        input=b"forse\ns\n", capture_output=True, timeout=60,
    )
    assert result.returncode == 0, (result.stdout + result.stderr).decode("utf-8", "replace")
    assert b"Rispondere s per confermare" in result.stdout
    assert git(repo, "rev-parse", "HEAD") != head


@pytest.mark.skipif(os.name != "nt", reason="esercita la variante PowerShell su Windows")
def test_windows_closure_shows_the_author_from_the_environment(repo):
    # Dal 2026-12-23 (L-071): su un albero condiviso la firma viene da GIT_AUTHOR_*, non dalla config.
    env = dict(os.environ, GIT_AUTHOR_NAME="Altra Persona", GIT_AUTHOR_EMAIL="autore@example.com")
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOOLS / "chiudi-sessione.ps1"),
         "-Radice", str(repo), "-Messaggio", "Aggiornato il file di prova", "-NoPush", "-NoWipe"],
        input=b"n\n", capture_output=True, timeout=60, env=env,
    )
    assert b"autore: Altra Persona <autore@example.com>" in result.stdout, result.stdout.decode("utf-8", "replace")


@pytest.mark.skipif(os.name != "nt", reason="esercita la variante PowerShell su Windows")
def test_windows_checks_only_declares_skipped_tools(repo):
    # Dal 2026-12-23 (L-026 di un progetto istanziato): un progetto senza i propri strumenti in
    # tools/ vede in una riga i controlli che chiudi non ha potuto lanciare.
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOOLS / "chiudi-sessione.ps1"),
         "-Radice", str(repo), "-SoloControlli", "-NoWipe"],
        capture_output=True, timeout=180,
    )
    out = result.stdout.decode("utf-8", "replace")
    assert "controlli saltati, strumento assente nel progetto:" in out and "check-eol.py" in out, out


@pytest.mark.skipif(os.name == "nt" or shutil.which("bash") is None, reason="variante bash, fuori da Windows")
def test_bash_checks_only_declares_skipped_tools(repo):
    result = subprocess.run(["bash", str(TOOLS / "chiudi-sessione.sh"), "--radice", str(repo), "--solo-controlli", "--no-wipe"],
                            capture_output=True, timeout=180)
    out = result.stdout.decode("utf-8", "replace")
    assert "controlli saltati, strumento assente nel progetto:" in out and "check-eol.py" in out, out


def _ci_fixture(repo):
    (repo / ".github" / "workflows").mkdir(parents=True)
    (repo / ".github" / "workflows" / "ci.yml").write_text(
        "jobs:\n  a:\n    steps:\n      - run: python3 tools/solo-ci.py --check\n      - run: python tools/dichiarato.py\n",
        encoding="utf-8")
    (repo / "tools").mkdir()
    (repo / "tools" / "dichiarato.py").write_text("print('ok')\n", encoding="utf-8")
    (repo / "tools" / "controlli-progetto.txt").write_text("dichiarato.py\n", encoding="utf-8")


@pytest.mark.skipif(os.name != "nt", reason="esercita la variante PowerShell su Windows")
def test_windows_checks_only_declares_ci_only_steps(repo):
    # Dal 2026-12-23 (L-055 di un progetto istanziato).
    _ci_fixture(repo)
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOOLS / "chiudi-sessione.ps1"),
         "-Radice", str(repo), "-SoloControlli", "-NoWipe"],
        capture_output=True, timeout=180,
    )
    out = result.stdout.decode("utf-8", "replace")
    riga = [r for r in out.splitlines() if "passi della CI che chiudi non esegue" in r]
    assert riga and "solo-ci.py" in riga[0] and "dichiarato.py" not in riga[0], out


@pytest.mark.skipif(os.name == "nt" or shutil.which("bash") is None, reason="variante bash, fuori da Windows")
def test_bash_checks_only_declares_ci_only_steps(repo):
    _ci_fixture(repo)
    result = subprocess.run(["bash", str(TOOLS / "chiudi-sessione.sh"), "--radice", str(repo), "--solo-controlli", "--no-wipe"],
                            capture_output=True, timeout=180)
    out = result.stdout.decode("utf-8", "replace")
    riga = [r for r in out.splitlines() if "passi della CI che chiudi non esegue" in r]
    assert riga and "solo-ci.py" in riga[0] and "dichiarato.py" not in riga[0], out


def _prove_fixture(repo):
    # Dal 2026-12-23 (L-098 di un progetto istanziato): file di prova del progetto fuori dai controlli.
    (repo / "tests").mkdir()
    (repo / "tests" / "test_invariante.py").write_text("print('ok')\n", encoding="utf-8")
    (repo / "tools").mkdir()
    (repo / "tools" / "test-dichiarato.py").write_text("print('ok')\n", encoding="utf-8")
    (repo / "tools" / "controlli-progetto.txt").write_text("test-dichiarato.py\n", encoding="utf-8")
    git(repo, "add", "tests", "tools")


def _riga_prove(out):
    return [r for r in out.splitlines() if "file di prova che chiudi non lancia" in r]


@pytest.mark.skipif(os.name != "nt", reason="esercita la variante PowerShell su Windows")
def test_windows_checks_only_declares_undeclared_test_files(repo):
    _prove_fixture(repo)
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOOLS / "chiudi-sessione.ps1"),
         "-Radice", str(repo), "-SoloControlli", "-NoWipe"],
        capture_output=True, timeout=180,
    )
    out = result.stdout.decode("utf-8", "replace")
    riga = _riga_prove(out)
    assert riga and "test_invariante.py" in riga[0] and "test-dichiarato.py" not in riga[0], out


@pytest.mark.skipif(os.name == "nt" or shutil.which("bash") is None, reason="variante bash, fuori da Windows")
def test_bash_checks_only_declares_undeclared_test_files(repo):
    _prove_fixture(repo)
    result = subprocess.run(["bash", str(TOOLS / "chiudi-sessione.sh"), "--radice", str(repo), "--solo-controlli", "--no-wipe"],
                            capture_output=True, timeout=180)
    out = result.stdout.decode("utf-8", "replace")
    riga = _riga_prove(out)
    assert riga and "test_invariante.py" in riga[0] and "test-dichiarato.py" not in riga[0], out


def test_stage_marks_top_level_hooks_executable(repo):
    # /code-review del 2026-12-23: un hook committato da chiudi entrava 100644 e su un clone POSIX
    # git lo ignorava.
    hook = repo / ".githooks" / "pre-commit"
    hook.parent.mkdir()
    hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    milestone.stage_da_elenco(repo, [".githooks/pre-commit", "uno.txt"])
    assert git(repo, "ls-files", "-s", ".githooks/pre-commit").split()[0] == b"100755"


def test_stage_fallito_dopo_git_add_lascia_l_indice_vuoto(tmp_path):
    """/code-review del 2026-12-23: un fallimento dopo `git add` lasciava l'indice pieno."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("vm_stage", Path(__file__).resolve().parents[1] / "verifica-milestone.py")
    vm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vm)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=prova@example.invalid", "commit", "-q", "--allow-empty", "-m", "base"], check=True)
    (tmp_path / "nuovo.txt").write_text("x\n", encoding="utf-8")
    (tmp_path / "fermo.txt").write_text("y\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "fermo.txt"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=prova@example.invalid", "commit", "-q", "-m", "f"], check=True)
    try:
        vm.stage_da_elenco(tmp_path, ["nuovo.txt", "fermo.txt"])
        sollevato = False
    except ValueError:
        sollevato = True
    indice = subprocess.run(["git", "-C", str(tmp_path), "diff", "--cached", "--name-only"], capture_output=True, text=True).stdout
    assert sollevato and indice == ""


def test_un_file_riscritto_con_altri_fine_riga_non_entra_nel_perimetro(repo):
    """L-030 di un progetto istanziato: git status lo elenca, git add non produce niente e la chiusura si
    fermava con «stage diverso dal perimetro» dopo le conferme."""
    git(repo, "config", "core.autocrlf", "true")
    (repo / "due.txt").write_bytes(b"a\nb\n")
    git(repo, "add", "due.txt")
    git(repo, "commit", "-q", "-m", "Secondo file")
    (repo / "due.txt").write_bytes(b"a\r\nb\r\n")
    assert b"due.txt" in git(repo, "status", "--porcelain")
    assert milestone.inventario(repo)["paths"] == ["uno.txt"]
