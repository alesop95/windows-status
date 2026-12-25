"""Distingue i modelli distribuiti dai pacchetti adottati e dalle istanze complete."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath


REGISTRO = ".claude/pacchetti.json"
RICETTE = ".claude/templates/pacchetti-istanza.json"
SETTORI = ".claude/templates/settori.json"
# di-sistema e di-account dal 2026-12-22 (audit, M4): una skill che arriva con l'allineamento o
# che vive sull'account non è un rifiuto, e registrarla così la faceva sparire fra i rifiutati.
STATI = ("adottato", "rifiutato", "rimandato", "di-sistema", "di-account")
STATI_SETTORE = ("confermato", "escluso")


def relativo(value):
    path = PurePosixPath(value)
    if not value or not path.parts or path.is_absolute() or ".." in path.parts or "\\" in value or ":" in value or path.parts[0] in (".git", "_notes"):
        raise ValueError("percorso pubblico non valido nel contratto del pacchetto")
    return path.as_posix()


def decisioni(project):
    path = project / REGISTRO
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if data.get("versione") != 1 or not isinstance(data.get("pacchetti"), dict):
        raise ValueError("registro dei pacchetti non valido")
    for name, entry in data["pacchetti"].items():
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or entry.get("stato") not in STATI:
            raise ValueError("decisione di pacchetto non valida")
    # Le decisioni di settore si validano solo dove si leggono, in riconosci_settori: qui una voce
    # malformata fermava piano() e audit(), cioè l'intera passata di allineamento, mentre il gate
    # la annota come conflitto (revisione 2026-12-22).
    return data["pacchetti"]


def piano(project, recipes, available, mancanti=None, estranei=None):
    """Solo decisioni esplicite o dotazioni comuni autorizzate producono file da istanziare.

    Con mancanti (una lista) un'origine assente dalla versione pubblicata si annota lì
    e si salta, invece di fermare la misura dell'intero progetto (L-118, 2026-12-15).
    """
    choices = decisioni(project)
    adopted = {name for name, item in choices.items() if item["stato"] == "adottato"}
    adopted.update(recipes.get("comuni", []))
    result = []
    for name in sorted(adopted):
        entry = choices.get(name, {})
        if entry.get("stato") in ("rifiutato", "rimandato"):
            continue
        files = entry.get("file", recipes.get("ricette", {}).get(name, {}).get("file", []))
        for item in files:
            source, target = relativo(item["origine"]), relativo(item["destinazione"])
            # Uno strumento condiviso elencato fra i file di un pacchetto si istanzia come gli altri:
            # se il passo degli strumenti condivisi l'ha gia' valutato con la stessa origine la
            # passata non lo ripete, se manca lo crea. Un'origine estranea ferma solo quella voce, se il
            # chiamante raccoglie gli estranei, invece dell'intera passata (2026-12-22: un registro
            # di progetto con check-visibilita.py fra i file di anonymization fermava tutto).
            condiviso = source.startswith(".claude/templates/tools/") and "/" not in source[len(".claude/templates/tools/"):]
            if not (condiviso or source.startswith(".claude/templates/" + name + "/")):
                if estranei is not None:
                    estranei.append((name, source, target))
                    continue
                raise ValueError("origine fuori dal pacchetto adottato: " + name)
            if target.startswith(".claude/templates/"):
                raise ValueError("una destinazione nel magazzino non è un'istanza")
            if not (project / target).resolve().is_relative_to(project.resolve()):
                raise ValueError("destinazione collegata fuori dal progetto")
            if source not in available and mancanti is not None:
                mancanti.append((name, source, target))
                continue
            if source not in available:
                raise ValueError("origine assente dalla versione pubblicata: " + source)
            # La convenzione scripts/ già adottata si conserva, senza una seconda copia.
            if target.startswith("tools/") and (project / ("scripts/" + target[6:])).is_file() and not (project / target).exists():
                target = "scripts/" + target[6:]
            result.append((name, source, target))
    return result


def riscontro_normativo(project, entry):
    reference = entry.get("riscontro_normativo")
    if not isinstance(reference, dict):
        return False
    name, title = reference.get("percorso"), reference.get("titolo")
    if not isinstance(name, str) or not name.strip() or not isinstance(title, str) or not title.strip():
        return False
    if "\n" in title or "\r" in title:
        return False
    path = (project / relativo(name)).resolve()
    if not path.is_relative_to(project.resolve()):
        raise ValueError("riscontro normativo fuori dal progetto")
    if not path.is_file():
        return False
    return any(
        re.match(r"^#{1,6}\s+", line) and title in line
        for line in path.read_text(encoding="utf-8-sig").splitlines()
    )


def audit(project, recipes, catalog):
    choices = decisioni(project)
    names = sorted(set(voci_catalogo(catalog, solo_opzionali=True)) | set(choices) | set(recipes.get("ricette", {})))
    result = []
    for name in names:
        entry = choices.get(name)
        state = entry["stato"] if entry else "non-censito"
        recipe = recipes.get("ricette", {}).get(name, {})
        files = (entry or {}).get("file", recipe.get("file", []))
        required = [relativo(item["destinazione"]) for item in files]
        present = [p for p in required if (project / p).is_file() or (p.startswith("tools/") and (project / ("scripts/" + p[6:])).is_file())]
        material = "completo" if required and len(present) == len(required) else "parziale" if present else "non-istanziato" if required else "non-verificabile"
        if (
            state == "adottato"
            and not required
            and recipe.get("tipo") == "normativo"
            and not recipe.get("file")
        ):
            material = "normativa-documentata" if riscontro_normativo(project, entry) else "normativa-da-documentare"
        result.append({"pacchetto": name, "decisione": state, "istanza": material, "presenti": present, "richiesti": required})
    # L'anonimizzazione richiede anche dati privati: non si leggono o esportano i valori.
    anon = next((item for item in result if item["pacchetto"] == "anonymization"), None)
    if anon:
        custom = choices.get("anonymization", {}).get("configurazione", {}).get("patterns", "_notes/.anonymization-patterns.json")
        config = (project / custom).resolve()
        if not config.is_relative_to(project.resolve()):
            raise ValueError("configurazione privata fuori dalla radice: usare un riferimento locale verificabile")
        ignored = subprocess.run(["git", "-C", str(project), "check-ignore", "-q", str(config)], capture_output=True).returncode == 0
        configured = False
        if config.is_file() and ignored:
            values = json.loads(config.read_text(encoding="utf-8-sig"))
            configured = not values.get("_da_compilare", False) and all(k in values for k in ("reti_documentali_ammesse", "ip_ammessi", "prefissi_reali", "mac_ammessi_prefissi", "email_ammesse", "nomi_propri"))
        anon["configurazione"] = "schema-presente-da-collaudare" if configured else "da-configurare"
        anon["percorso_configurazione"] = custom
        closers = [project / "tools/chiudi-sessione.ps1", project / "tools/chiudi-sessione.sh"]
        anon["richiamo"] = "presente-da-collaudare" if any(p.is_file() and "Test-Anonymization.py" in p.read_text(encoding="utf-8-sig") for p in closers) else "non-rilevato"
    return result


def voci_catalogo(catalog, *, solo_opzionali=False):
    """Il campo «Quando offrirlo» identifica le voci con un altro canale di attivazione."""
    names = set()
    for riga in catalog.splitlines():
        nome = re.match(r"^\| `([a-z0-9][a-z0-9-]*)`", riga)
        if not nome:
            continue
        celle = re.split(r"(?<!\\)\|", riga)
        if solo_opzionali and len(celle) > 3 and re.match(
            r"^\s*Non passa dal gate(?: dei pacchetti)?:", celle[3]
        ):
            continue
        names.add(nome[1])
    return sorted(names)


def voci_fuori_gate(catalog):
    """Le voci il cui «Quando offrirlo» comincia con «Non passa dal gate»."""
    return sorted(set(voci_catalogo(catalog)) - set(voci_catalogo(catalog, solo_opzionali=True)))


def settori_catalogo(catalog):
    """Titolo ### di ciascun settore del catalogo con le sue voci soggette al gate, in ordine."""
    opzionali = set(voci_catalogo(catalog, solo_opzionali=True))
    result, corrente = {}, None
    for riga in catalog.splitlines():
        if riga.startswith("## "):
            corrente = None
        elif riga.startswith("### "):
            corrente = riga[4:].strip()
            result.setdefault(corrente, [])
        else:
            nome = re.match(r"^\| `([a-z0-9][a-z0-9-]*)`", riga)
            if nome and corrente is not None and nome[1] in opzionali and nome[1] not in result[corrente]:
                result[corrente].append(nome[1])
    return result


# --- Riconoscimento dei settori (dal 2026-12-22, audit M4) -----------------------------------
# Prima il riconoscimento esisteva solo come giudizio dell'agente dentro la skill gate-pacchetti
# e non lasciava traccia: ogni tornata ripartiva dall'impressione. Qui si misura, in sola lettura,
# con i segnali dichiarati in settori.json, e la decisione del proprietario si persiste nel
# registro, chiave «settori», con data e motivo.

def settori_del_template(template):
    """settori.json del template indicato, o quello accanto allo strumento se lì manca."""
    proprio = Path(template) / SETTORI
    return carica_settori(proprio if proprio.is_file() else None)


def carica_settori(path=None):
    """La configurazione dei segnali, o None se il file non c'è (catalogo senza settori misurabili)."""
    path = Path(path) if path else Path(__file__).resolve().parents[1] / "settori.json"
    if not path.is_file():
        return None
    return valida_settori(json.loads(path.read_text(encoding="utf-8-sig")))


def valida_settori(cfg):
    """La configurazione dei settori se ha la forma attesa, altrimenti ValueError. La usa anche la
    passata di allineamento sulla versione pubblicata, che prima la passava al gate senza controlli
    (/code-review del 2026-12-23)."""
    if not isinstance(cfg, dict) or cfg.get("versione") != 1 or not isinstance(cfg.get("settori"), dict):
        raise ValueError("settori.json non valido")
    for sid, voce in cfg["settori"].items():
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", sid) or not isinstance(voce, dict) \
                or not isinstance(voce.get("titolo"), str) or not isinstance(voce.get("segnali"), list):
            raise ValueError("settore non valido in settori.json: " + str(sid))
    return cfg


class Misure:
    """I fatti del progetto da cui si leggono i segnali, calcolati una volta e solo se servono."""

    def __init__(self, project, cfg):
        self.project = Path(project)
        misura = cfg.get("misura", {})
        self.escludi = tuple(misura.get("escludi_prefissi", []))
        self.escludi_codice = tuple(misura.get("escludi_prefissi_codice", []))
        self.ext_codice = {e.lower() for e in misura.get("estensioni_codice", [])}
        self._file = None
        self._commit = None
        self._claude = None

    def _git(self, *args):
        r = subprocess.run(["git", "-C", str(self.project), *args], capture_output=True)
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None

    def file(self):
        """(tracciati, ovunque): ovunque aggiunge i non tracciati e non ignorati, cioè i
        candidati al prossimo commit. Senza git, la visita della cartella vale per entrambi."""
        if self._file is None:
            tracciati = self._git("ls-files", "-z")
            altri = self._git("ls-files", "-z", "-o", "--exclude-standard")
            if tracciati is None or altri is None:
                visti = sorted(p.relative_to(self.project).as_posix() for p in self.project.rglob("*")
                               if p.is_file() and not {".git", "node_modules"} & set(p.relative_to(self.project).parts))
                tracciati, ovunque = visti, visti
            else:
                tracciati = [p for p in tracciati.split("\0") if p]
                ovunque = sorted(set(tracciati) | {p for p in altri.split("\0") if p})
            def dentro(p):
                return not p.startswith(self.escludi)
            # «tutto» tiene anche .claude/ e simili, perché i diagrammi del sistema stanno in
            # .claude/context/diagrams; il solo magazzino resta fuori, è del template.
            self._tutto = [p for p in ovunque if not p.startswith(".claude/templates/")]
            self._file = ([p for p in tracciati if dentro(p)], [p for p in ovunque if dentro(p)])
        return self._file

    def commit(self):
        if self._commit is None:
            uscita = self._git("rev-list", "--count", "HEAD")
            self._commit = int(uscita.strip()) if uscita and uscita.strip().isdigit() else 0
        return self._commit

    def claude(self):
        if self._claude is None:
            f = self.project / "CLAUDE.md"
            self._claude = f.read_text(encoding="utf-8-sig", errors="replace") if f.is_file() else ""
        return self._claude

    def dichiarazione(self):
        """L'introduzione e la prima sezione di CLAUDE.md, dove il progetto dice che cosa è."""
        testo = self.claude()
        titoli = [m.start() for m in re.finditer(r"(?m)^## ", testo)]
        return testo[: titoli[1]] if len(titoli) > 1 else testo[:6000]

    def segnale(self, seg):
        """Valore misurato di un segnale e, per le parole, quali sono state trovate."""
        tipo = seg.get("tipo")
        tracciati, ovunque = self.file()
        if seg.get("tutto"):
            ovunque = self._tutto
        if tipo == "commit":
            return self.commit(), []
        if tipo == "codice":
            return sum(1 for p in tracciati if PurePosixPath(p).suffix.lower() in self.ext_codice
                       and not p.startswith(self.escludi_codice)), []
        if tipo == "estensioni":
            ext = {e.lower() for e in seg.get("estensioni", [])}
            return sum(1 for p in ovunque if PurePosixPath(p).suffix.lower() in ext), []
        if tipo == "cartelle":
            nomi = {n.casefold() for n in seg.get("nomi", [])}
            return sum(1 for p in ovunque if nomi & {c.casefold() for c in PurePosixPath(p).parts[:-1]}), []
        if tipo == "file":
            nomi = set(seg.get("nomi", []))
            return sum(1 for p in ovunque if PurePosixPath(p).name in nomi), []
        if tipo == "parole":
            trovate = parole_presenti(self.dichiarazione(), seg.get("parole", []))
            return len(trovate), trovate
        raise ValueError("tipo di segnale sconosciuto in settori.json: " + str(tipo))


def parole_presenti(testo, parole):
    """Parole cercate come inizio di parola, senza distinguere maiuscole."""
    basso = testo.casefold()
    return [w for w in parole if re.search(r"(?<!\w)" + re.escape(w.casefold()), basso)]


def registro(project):
    path = project / REGISTRO
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else {}


def riconosci_settori(project, catalog, cfg, misure=None):
    """Per ogni settore del catalogo: misure, proposta, decisione registrata e pertinenza.

    Pertinente è un settore confermato, oppure proposto dalle misure e non escluso. Un titolo
    del catalogo senza voce in settori.json resta senza segnali e si dichiara, invece di sparire."""
    misure = misure or Misure(project, cfg)
    decisi = registro(project).get("settori", {}) or {}
    # Un registro scritto a mano può portare una decisione di settore malformata: si dichiara
    # come ValueError, che gate() e allinea-dal-template annotano, invece di cadere su .get.
    if not isinstance(decisi, dict) or not all(
            isinstance(v, dict) and v.get("stato") in STATI_SETTORE for v in decisi.values()):
        raise ValueError("decisione di settore non valida nel registro dei pacchetti")
    per_titolo = {v["titolo"].strip(): (sid, v) for sid, v in cfg["settori"].items()}
    result = []
    for titolo, pacchetti in settori_catalogo(catalog).items():
        sid, voce = per_titolo.get(titolo, (None, None))
        righe = []
        for seg in (voce or {}).get("segnali", []):
            valore, trovate = misure.segnale(seg)
            soglia = int(seg.get("min", 1))
            righe.append({"etichetta": seg.get("etichetta", seg.get("tipo")), "valore": valore,
                          "min": soglia, "ok": valore >= soglia, "trovate": trovate})
        proposto = any(r["ok"] for r in righe)
        decisione = decisi.get(sid) if sid else None
        stato = (decisione or {}).get("stato")
        result.append({"id": sid, "titolo": titolo, "misure": righe, "proposto": proposto,
                       "decisione": decisione, "pertinente": stato == "confermato" or (proposto and stato != "escluso"),
                       "pacchetti": pacchetti})
    return result


def anonimizzazione(cfg, misure):
    """Il trigger che non dipende dal settore: visibilità dichiarata e materia di terzi insieme."""
    regola = cfg.get("anonymization") or {}
    mappa = {k.casefold(): v for k, v in (regola.get("visibilita") or {}).items()}
    visibilita = None
    if mappa:
        trovata = re.search(r"(?i)\b(?:repository|repo)\b[^.\n]{0,60}?\b(" + "|".join(map(re.escape, mappa)) + r")\b",
                            misure.claude())
        visibilita = mappa[trovata[1].casefold()] if trovata else None
    terzi = parole_presenti(misure.dichiarazione(), regola.get("terzi", []))
    return {"visibilita": visibilita, "terzi": terzi,
            "condizioni": bool(terzi) and visibilita in ("pubblico", "condiviso")}


def incoerenze(cfg, choices, misure):
    """Rifiuti da rivedere: l'artefatto che il pacchetto tratta esiste e il motivo non lo nomina."""
    result = []
    for nome, regola in sorted((cfg.get("incoerenze") or {}).items()):
        voce = choices.get(nome)
        if nome.startswith("_") or not isinstance(regola, dict) or (voce or {}).get("stato") != "rifiutato":
            continue
        n, _ = misure.segnale({"tipo": "estensioni", "estensioni": regola.get("estensioni", []), "tutto": True})
        if n and not parole_presenti(str(voce.get("motivo", "")), regola.get("consapevole", [])):
            result.append({"pacchetto": nome, "file": n, "estensioni": regola.get("estensioni", [])})
    return result


def plugin_dichiarati(template=None):
    """I plugin che ogni progetto dichiara da plugin-progetto.json: installati dal progetto, quindi
    portabili anche dove una decisione vecchia li dava come «di account». Si legge il file del
    template indicato, come il catalogo e settori.json, e quello accanto allo strumento se lì manca."""
    path = Path(template or ".") / ".claude/templates/plugin-progetto.json"
    if template is None or not path.is_file():
        path = Path(__file__).resolve().parents[1] / "plugin-progetto.json"
    try:
        dati = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return set()
    return {str(p).split("@", 1)[0] for p in dati.get("enabledPlugins", [])}


def non_portabili(cfg, choices, template=None):
    """Le scelte che vivono sull'account e non nel progetto: un clone altrove non le ritrova."""
    motivo = (cfg.get("stati_speciali") or {}).get("motivo_di_account") if cfg else None
    dichiarati = plugin_dichiarati(template)
    result = []
    for nome, voce in sorted(choices.items()):
        if nome in dichiarati:
            continue
        if voce.get("stato") == "di-account" or (
                voce.get("stato") == "adottato" and motivo and re.search(motivo, str(voce.get("motivo", "")), re.I)):
            result.append(nome)
    return result


def proposta_migrazione(cfg, choices, template=None):
    """In sola proposta: le voci da riportare agli stati di-sistema e di-account.

    Un'adozione si propone di account solo se il motivo registrato lo dice, con lo stesso criterio
    di non_portabili: la sola presenza del nome nell'elenco di settori.json non basta, perché una
    voce adottata e istanziata nel progetto perderebbe l'adozione. L'elenco vale per i rifiuti e i
    rinvii, che con l'adozione non hanno niente da perdere."""
    speciali = (cfg or {}).get("stati_speciali") or {}
    dichiarati = plugin_dichiarati(template)
    result = []
    for nome, voce in sorted(choices.items()):
        if nome in dichiarati:
            continue
        stato, motivo = voce.get("stato"), str(voce.get("motivo", ""))
        nuovo = None
        if stato in ("rifiutato", "rimandato", "adottato"):
            if (stato != "adottato" and nome in speciali.get("di-account", [])) or (
                    speciali.get("motivo_di_account") and re.search(speciali["motivo_di_account"], motivo, re.I)):
                nuovo = "di-account"
            elif stato != "adottato" and (nome in speciali.get("di-sistema", []) or (
                    speciali.get("motivo_di_sistema") and re.search(speciali["motivo_di_sistema"], motivo, re.I))):
                nuovo = "di-sistema"
        if nuovo and nuovo != stato:
            result.append((nome, stato, nuovo, motivo))
    return result


def scrivi_registro(project, data):
    """Scrive il registro conservando il fine riga che aveva; non tocca il file se non cambia."""
    path = project / REGISTRO
    prima = path.read_bytes().decode("utf-8-sig") if path.is_file() else ""
    nl = "\r\n" if "\r\n" in prima else "\n"
    testo = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").replace("\n", nl)
    if testo == prima:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(testo.encode("utf-8"))
    return True


def decidi_settore(project, cfg, sid, stato, motivo, data):
    """Registra un settore confermato o escluso; idempotente sulla stessa decisione e motivo."""
    if stato not in STATI_SETTORE:
        raise ValueError("stato di settore non valido: " + str(stato))
    if sid not in cfg["settori"]:
        raise ValueError("settore sconosciuto: %s (validi: %s)" % (sid, ", ".join(sorted(cfg["settori"]))))
    if not motivo or not motivo.strip():
        raise ValueError("la decisione di un settore chiede un motivo")
    decisioni(project)
    data_reg = registro(project) or {"versione": 1, "pacchetti": {}}
    settori = data_reg.setdefault("settori", {})
    prima = settori.get(sid) or {}
    if prima.get("stato") == stato and prima.get("motivo") == motivo.strip():
        return False
    settori[sid] = {"stato": stato, "data": data, "motivo": motivo.strip()}
    return scrivi_registro(project, data_reg)


def righe_settori(project, catalog, cfg):
    """La vista di --settori: misure, proposta e decisione per settore, poi i segnali trasversali."""
    misure = Misure(project, cfg)
    choices = decisioni(project)
    stati = riconosci_settori(project, catalog, cfg, misure)
    righe = ["Settori del progetto, misurati in sola lettura con i segnali di " + SETTORI + "."]
    for s in stati:
        dec = s["decisione"]
        if dec:
            esito = "%s il %s (%s)" % (dec["stato"], dec.get("data", "?"), dec.get("motivo", ""))
        else:
            esito = "proposto, da confermare" if s["proposto"] else "non proposto"
        misurate = "; ".join("%s %d (soglia %d)%s" % (m["etichetta"], m["valore"], m["min"],
                             ": " + ", ".join(m["trovate"]) if m["trovate"] else "") for m in s["misure"])
        aperti = sum(1 for n in s["pacchetti"] if n not in choices)
        righe.append("  [%s] %s - %s. Misure: %s. Voci senza decisione: %d su %d." % (
            s["id"] or "senza segnali", s["titolo"], esito, misurate or "nessun segnale dichiarato",
            aperti, len(s["pacchetti"])))
    pert = [s["id"] or s["titolo"] for s in stati if s["pertinente"]]
    righe.append("Settori pertinenti: " + (", ".join(pert) if pert else "nessuno") + ".")
    anon = anonimizzazione(cfg, misure)
    stato_anon = (choices.get("anonymization") or {}).get("stato", "mai deciso")
    righe.append("Anonymization, trigger fuori dai settori: visibilità %s, materia di terzi %s; decisione: %s%s." % (
        anon["visibilita"] or "non dichiarata in CLAUDE.md",
        ", ".join(anon["terzi"]) if anon["terzi"] else "non rilevata", stato_anon,
        ". Le due condizioni ricorrono: si decide per prima" if anon["condizioni"] and stato_anon != "adottato" else ""))
    for inc in incoerenze(cfg, choices, misure):
        righe.append("Rifiuto da rivedere: %s è rifiutato ma il progetto ha %d file %s, e il motivo non li nomina." % (
            inc["pacchetto"], inc["file"], "/".join(inc["estensioni"])))
    righe.append("Si conferma o si esclude con --conferma-settore ID o --escludi-settore ID, sempre con --motivo.")
    return righe


def matrice(project, catalog, recipes, cfg, template=None):
    """Una riga di matrice progetti per pacchetti: valore di ogni voce pertinente o decisa."""
    choices = decisioni(project)
    report = {r["pacchetto"]: r for r in audit(project, recipes, catalog)}
    stati = riconosci_settori(project, catalog, cfg) if cfg else []
    settore_di = {n: s["id"] or s["titolo"] for s in stati for n in s["pacchetti"]}
    pertinenti = {n for s in stati if s["pertinente"] for n in s["pacchetti"]}
    lontani = set(non_portabili(cfg, choices, template))
    result = {}
    for nome in sorted(pertinenti | set(choices)):
        voce = choices.get(nome) or {}
        stato = voce.get("stato")
        if nome in lontani:
            valore = "non portabile"
        elif stato == "adottato":
            istanza = report.get(nome, {}).get("istanza")
            valore = ("adottato e verificato" if istanza in ("completo", "normativa-documentata")
                      else "adottato non verificabile" if istanza in ("non-verificabile", "normativa-da-documentare", None)
                      else "adottato incompleto")
        elif stato == "rifiutato":
            valore = "rifiutato con motivo" if str(voce.get("motivo", "")).strip() else "rifiutato senza motivo"
        elif stato:
            valore = stato
        else:
            valore = "mai deciso"
        result[nome] = {"valore": valore, "pertinente": nome in pertinenti, "settore": settore_di.get(nome)}
    return {"settori_pertinenti": [s["id"] or s["titolo"] for s in stati if s["pertinente"]], "pacchetti": result}


def gate(project, catalog, settori=False):
    """Il debito del gate: voci nuove mai viste né decise, più le voci dei settori pertinenti
    ancora senza decisione.

    Dal 2026-11-20 (L-002 di un progetto istanziato). Un allineamento in blocco porta il catalogo
    nel progetto ma non esegue il gate, che è riservato al proprietario, e niente lo
    diceva alla sessione successiva: un progetto con novanta commit non aveva mai fatto
    una tornata. Il solo conto dei pacchetti senza decisione non basta, perché il gate
    propone soltanto i settori che riconosce e il resto resterebbe non censito per sempre:
    per questo ogni tornata registra in `tornate` l'elenco delle voci che ha visto, e il
    debito sono le voci comparse dopo l'ultima tornata e mai decise.

    Dal 2026-12-22 (audit M4) «viste» non basta più: la tornata registrava come viste tutte le
    voci del catalogo, anche quelle dei settori mai attraversati, e un progetto con 94 voci mai
    decise risultava in pari. Il debito comprende ora anche le voci dei settori pertinenti, cioè
    confermati o proposti dalle misure e non esclusi, che non hanno una decisione. `settori` è
    la configurazione dei segnali; False la carica accanto allo strumento, None la esclude.

    Quando i settori non si misurano, perché settori.json manca o non è valido, e quando un titolo
    del catalogo non ha voce in settori.json, lo stato lo porta con sé e riga_gate lo dice: un
    debito non calcolato non deve leggersi come un debito nullo. Dove una tornata ha registrato
    `viste`, le voci pertinenti senza decisione che nessuna tornata ha presentato si contano a parte."""
    if not voci_catalogo(catalog):
        return None
    names = voci_catalogo(catalog, solo_opzionali=True)
    path = project / REGISTRO
    data = json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else {}
    decided = set(data.get("pacchetti") or {})
    rounds = data.get("tornate") or []
    if not isinstance(rounds, list) or not all(isinstance(t, dict) and isinstance(t.get("catalogo"), list) for t in rounds):
        raise ValueError("tornate del gate non valide nel registro dei pacchetti")
    seen = set()
    for t in rounds:
        seen.update(t["catalogo"])
    new = [n for n in names if n not in seen and n not in decided]
    last = max((str(t.get("data", "")) for t in rounds), default="") or None
    if settori is False:
        try:
            cfg = carica_settori()
        except (OSError, ValueError):
            cfg = None
    else:
        cfg = settori
    pertinenti_settori, pertinenti, senza_segnali = [], [], []
    if cfg:
        for s in riconosci_settori(project, catalog, cfg):
            if s["id"] is None and s["pacchetti"]:
                senza_segnali.append(s["titolo"])
            if s["pertinente"]:
                pertinenti_settori.append(s["id"] or s["titolo"])
                pertinenti.extend(n for n in s["pacchetti"] if n not in decided and n not in pertinenti)
    presentate = [set(t["viste"]) for t in rounds if isinstance(t.get("viste"), list)]
    mai_presentate = None
    if presentate:
        viste = set().union(*presentate)
        mai_presentate = [n for n in pertinenti if n not in viste]
    mai_decise = [n for n in names if n not in decided]
    return {"dovuto": bool(new or pertinenti), "nuovi": new, "ultima": last, "voci": len(names),
            "registro": path.is_file(), "pertinenti": pertinenti, "settori_pertinenti": pertinenti_settori,
            "mai_decise": len(mai_decise), "settori_misurati": bool(cfg), "senza_segnali": senza_segnali,
            "mai_presentate": mai_presentate}


def avviso_settori(state):
    """Ciò che la riga del gate non ha potuto misurare: si dice, invece di contarlo come zero."""
    if not state.get("settori_misurati", True):
        return (" I settori non sono stati misurati (settori.json assente o non valido):"
                " il debito dei settori pertinenti non è calcolato.")
    if state.get("senza_segnali"):
        return " Settori del catalogo senza voce in settori.json, mai proposti: %s." % ", ".join(state["senza_segnali"])
    return ""


def riga_gate(state):
    if state is None:
        return "Gate dei pacchetti non calcolabile: catalogo assente."
    mai = state.get("mai_decise", 0)
    avviso = avviso_settori(state)
    if not state["dovuto"]:
        if not state["voci"]:
            return "Gate in pari: il catalogo non richiede scelte di pacchetto."
        if mai and state.get("settori_misurati", True) and not state.get("senza_segnali"):
            coda = " %d voci su %d restano mai decise, tutte fuori dai settori pertinenti." % (mai, state["voci"])
        elif mai:
            coda = " %d voci su %d restano mai decise." % (mai, state["voci"])
        else:
            coda = ""
        return ("Gate in pari: nessuna voce nuova e nessuna voce dei settori pertinenti senza decisione"
                " (%d voci soggette al gate).%s%s" % (state["voci"], coda, avviso))
    quando = "ultima tornata registrata il %s" % state["ultima"] if state["ultima"] else "nessuna tornata registrata"
    parti = []
    if state["nuovi"]:
        parti.append("%d voci del catalogo su %d non sono mai state viste dal gate né decise" % (
            len(state["nuovi"]), state["voci"]))
    if state.get("pertinenti"):
        mai_presentate = state.get("mai_presentate")
        parti.append("%d voci dei settori pertinenti (%s) sono senza decisione%s" % (
            len(state["pertinenti"]), ", ".join(state.get("settori_pertinenti", [])),
            ", %d delle quali mai presentate al proprietario" % len(mai_presentate) if mai_presentate else ""))
    return ("Gate dovuto: %s; %d voci su %d mai decise (%s). La tornata la avvia /riprendi, oppure /gate-pacchetti.%s"
            % ("; ".join(parti), mai, state["voci"], quando, avviso))


def registra_tornata(project, catalog, data, viste=None):
    """Scrive nel registro la tornata appena conclusa con le voci del catalogo viste.

    `catalogo` resta la fotografia delle voci che il catalogo aveva in quel momento, e serve
    a riconoscere le voci nuove della tornata successiva. `viste`, dal 2026-12-22, è l'elenco
    delle voci davvero presentate al proprietario: si scrive accanto e non al posto, perché una
    voce di un settore escluso non va presentata e non deve tornare nuova per sempre. Il debito
    dei settori pertinenti si conta comunque su ciò che non ha una decisione; gate() usa `viste`
    per dire quante voci pertinenti senza decisione nessuna tornata ha mai presentato. Una tornata
    con la stessa data e la stessa fotografia dell'ultima è la stessa tornata: si fonde con quella,
    unendo le voci viste, invece di accodarsi."""
    if not voci_catalogo(catalog):
        raise ValueError("catalogo assente: nessuna tornata da registrare")
    names = voci_catalogo(catalog, solo_opzionali=True)
    voce = {"data": data, "catalogo": names}
    if viste is not None:
        ignote = sorted(set(viste) - set(names))
        if ignote:
            raise ValueError("voci non soggette al gate o assenti dal catalogo: " + ", ".join(ignote))
        voce["viste"] = sorted(set(viste))
    decisioni(project)
    registry = registro(project) or {"versione": 1, "pacchetti": {}}
    tornate = registry.setdefault("tornate", [])
    ultima = tornate[-1] if tornate and isinstance(tornate[-1], dict) else None
    if ultima is not None and ultima.get("data") == data and ultima.get("catalogo") == names:
        viste_prima = ultima.get("viste")
        if isinstance(viste_prima, list) or "viste" in voce:
            voce["viste"] = sorted(set(viste_prima or []) | set(voce.get("viste", [])))
        tornate[-1] = voce
    else:
        tornate.append(voce)
    scrivi_registro(project, registry)
    return len(voce.get("viste", names))


def riepilogo(project, template):
    """Le righe che /riprendi mostra all'apertura: dove sta il progetto rispetto al template e
    che cosa usa del catalogo. Dal 2026-11-20: il proprietario voleva vederlo a ogni ripresa
    senza lanciare niente a mano, e prima lo sapeva solo chi apriva il registro."""
    righe = []
    marcatore = project / ".claude/allineamento-template.json"
    try:
        m = json.loads(marcatore.read_text(encoding="utf-8-sig"))
        righe.append("Template: allineato al commit %s del %s (%s)." % (
            str(m.get("template_commit", "?"))[:7], m.get("allineato_il", "?"), m.get("strumento", "?")))
    except (OSError, ValueError):
        righe.append("Template: nessun allineamento registrato in .claude/allineamento-template.json.")
    try:
        catalog = (template / ".claude/templates/PACKAGES.md").read_text(encoding="utf-8")
    except OSError:
        righe.append("Pacchetti: catalogo assente, niente da riepilogare.")
        return righe
    try:
        ricette_path = template / RICETTE
        recipes = json.loads(ricette_path.read_text(encoding="utf-8")) if ricette_path.is_file() else {}
        report = audit(project, recipes, catalog)
        choices = decisioni(project)
    except (OSError, ValueError, KeyError, TypeError) as error:
        righe.append("Pacchetti: registro non leggibile (%s)." % error)
        return righe
    adottati = ["%s (%s)" % (r["pacchetto"], r["istanza"]) for r in report if r["decisione"] == "adottato"]
    righe.append("Pacchetti adottati: " + (", ".join(adottati) if adottati else "nessuno registrato in " + REGISTRO) + ".")
    # Installati prima che il registro esistesse, o a mano: in uso ma senza decisione scritta.
    # La tornata del gate li mostra e chiede soltanto di registrarli.
    presenti = {r["pacchetto"] for r in report
                if r["decisione"] == "non-censito" and r["istanza"] in ("completo", "parziale")}
    # Le ricette coprono pochi pacchetti: il riconoscimento per skill e strumenti è quello di
    # cerca-pacchetto.py, riusato invece di riscriverlo.
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("cerca_pacchetto", Path(__file__).with_name("cerca-pacchetto.py"))
        cerca = importlib.util.module_from_spec(spec)
        # @dataclass cerca il modulo in sys.modules mentre lo si esegue
        sys.modules[spec.name] = cerca
        spec.loader.exec_module(cerca)
        opzionali = set(voci_catalogo(catalog, solo_opzionali=True))
        for voce in cerca.leggi_catalogo(template / ".claude/templates/PACKAGES.md"):
            if voce.nome in opzionali and voce.nome not in choices and cerca.adottato(voce, project, template / ".claude/templates"):
                presenti.add(voce.nome)
    except (OSError, ImportError, AttributeError) as error:
        righe.append("Riconoscimento dei pacchetti installati non riuscito: %s." % error)
    presenti = sorted(presenti)
    if presenti:
        righe.append("Pacchetti presenti ma mai registrati: " + ", ".join(presenti) + ".")
    for stato in ("rifiutato", "rimandato"):
        nomi = sorted(n for n, e in choices.items() if e.get("stato") == stato)
        if nomi:
            righe.append("Pacchetti %s: %s." % ("rifiutati" if stato == "rifiutato" else "rimandati", ", ".join(nomi)))
    try:
        cfg = settori_del_template(template)
    except (OSError, ValueError) as error:
        cfg = None
        righe.append("Settori non misurabili: %s." % error)
    # Le skill che non passano dal gate e quelle registrate come di-sistema non sono rifiuti: si
    # dicono a parte, così nessuno le scambia per scelte da rifare. Non entrano qui le di-account,
    # che hanno la riga «Non portabili», né l'elenco di settori.json, che serve alla sola proposta
    # di migrazione: una voce soggetta al gate e non decisa resta debito, non è sempre disponibile.
    sempre = set(voci_fuori_gate(catalog)) | {n for n, e in choices.items() if e.get("stato") == "di-sistema"}
    if sempre:
        righe.append("Sempre disponibili: " + ", ".join(sorted(sempre)) + ".")
    lontani = non_portabili(cfg, choices, template)
    if lontani:
        righe.append("Non portabili, installati sull'account e non nel progetto: " + ", ".join(lontani) + ".")
    if cfg:
        try:
            misure = Misure(project, cfg)
            anon = anonimizzazione(cfg, misure)
            if anon["condizioni"] and (choices.get("anonymization") or {}).get("stato") != "adottato":
                # Il trigger non dipende dal settore e un rifiuto in blocco lo copre in silenzio:
                # quando ricorrono le due condizioni la riga sale subito dopo quella del template.
                righe.insert(1, "Priorità anonymization: repository %s con materia di terzi (%s) e pacchetto %s: "
                             "si decide per primo, prima di ogni settore." % (
                                 anon["visibilita"], ", ".join(anon["terzi"]),
                                 (choices.get("anonymization") or {}).get("stato", "mai deciso")))
            for inc in incoerenze(cfg, choices, misure):
                righe.append("Rifiuto da rivedere: %s, il progetto ha %d file %s." % (
                    inc["pacchetto"], inc["file"], "/".join(inc["estensioni"])))
        except (OSError, ValueError, TypeError) as error:
            righe.append("Segnali dei settori non misurabili: %s." % error)
    try:
        righe.append(riga_gate(gate(project, catalog, cfg)))
    except (OSError, ValueError, TypeError) as error:
        righe.append("Gate non calcolabile: %s." % error)
    return righe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--progetto", type=Path, default=Path("."))
    parser.add_argument("--template", type=Path, default=Path("."))
    parser.add_argument("--json", type=Path)
    parser.add_argument("--gate", action="store_true",
                        help="dice soltanto se una tornata del gate è dovuta e su quante voci; esce sempre 0")
    parser.add_argument("--registra-tornata", action="store_true",
                        help="a fine tornata del gate: registra le voci del catalogo viste, con la data di sistema")
    parser.add_argument("--hook", action="store_true",
                        help="aggancio di apertura: il riepilogo, e l'istruzione all'agente se il gate e' dovuto; esce sempre 0")
    parser.add_argument("--riepilogo", action="store_true",
                        help="per /riprendi: allineamento al template, pacchetti adottati, rifiutati e rimandati, stato del gate")
    parser.add_argument("--viste", action="append", default=None,
                        help="con --registra-tornata: le voci davvero presentate, separate da virgola o ripetendo l'opzione")
    parser.add_argument("--settori", action="store_true",
                        help="misura i segnali dei settori e stampa la proposta accanto alle decisioni registrate; esce 0")
    parser.add_argument("--conferma-settore", metavar="ID", help="registra il settore come confermato, con --motivo")
    parser.add_argument("--escludi-settore", metavar="ID", help="registra il settore come escluso, con --motivo")
    parser.add_argument("--motivo", help="la ragione della decisione di settore")
    parser.add_argument("--migra-stati", action="store_true",
                        help="in sola proposta: voci da riportare agli stati di-sistema e di-account; non scrive niente")
    parser.add_argument("--matrice", action="store_true",
                        help="JSON della riga di matrice progetti per pacchetti pertinenti, per allinea-tutti")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    catalogo_path = args.template / ".claude/templates/PACKAGES.md"
    if args.conferma_settore or args.escludi_settore or args.settori or args.migra_stati or args.matrice:
        try:
            catalog = catalogo_path.read_text(encoding="utf-8")
            cfg = settori_del_template(args.template)
            if cfg is None:
                raise ValueError("settori.json assente: nessun segnale da misurare")
            progetto = args.progetto.resolve()
            if args.conferma_settore and args.escludi_settore:
                raise ValueError("un settore per volta: --conferma-settore oppure --escludi-settore")
            if args.conferma_settore or args.escludi_settore:
                import datetime
                sid = args.conferma_settore or args.escludi_settore
                stato = "confermato" if args.conferma_settore else "escluso"
                cambiato = decidi_settore(progetto, cfg, sid, stato, args.motivo or "", datetime.date.today().isoformat())
                print("Settore %s %s in %s%s." % (sid, stato, REGISTRO, "" if cambiato else ": già registrato così, niente da scrivere"))
            if args.migra_stati:
                proposte = proposta_migrazione(cfg, decisioni(progetto), args.template)
                print("Proposta di migrazione degli stati, nessun file scritto: %d voci." % len(proposte))
                for nome, prima, dopo, motivo in proposte:
                    print("  %s: %s -> %s (motivo registrato: %s)" % (nome, prima, dopo, motivo or "nessuno"))
            if args.matrice:
                ricette_path = args.template / RICETTE
                recipes = json.loads(ricette_path.read_text(encoding="utf-8")) if ricette_path.is_file() else {}
                riga = matrice(progetto, catalog, recipes, cfg, args.template)
                testo = json.dumps(riga, ensure_ascii=False, indent=2) + "\n"
                if args.json:
                    args.json.write_text(testo, encoding="utf-8", newline="\n")
                else:
                    print(testo, end="")
            if args.settori or args.conferma_settore or args.escludi_settore:
                for riga in righe_settori(progetto, catalog, cfg):
                    print(riga)
                print(riga_gate(gate(progetto, catalog, cfg)))
            return 0
        except (OSError, ValueError, KeyError, TypeError) as error:
            print("settori non calcolabili: " + str(error), file=sys.stderr)
            return 2
    if args.gate or args.registra_tornata:
        try:
            catalog = catalogo_path.read_text(encoding="utf-8")
            try:
                cfg = settori_del_template(args.template)
            except (OSError, ValueError) as error:
                cfg = None
                print("settori non misurabili: " + str(error), file=sys.stderr)
            if args.registra_tornata:
                import datetime
                viste = None
                if args.viste is not None:
                    viste = [v.strip() for gruppo in args.viste for v in gruppo.split(",") if v.strip()]
                n = registra_tornata(args.progetto.resolve(), catalog, datetime.date.today().isoformat(), viste)
                print("Tornata registrata in %s: %d voci %s." % (
                    REGISTRO, n, "presentate al proprietario" if viste is not None else "del catalogo viste"))
            print(riga_gate(gate(args.progetto.resolve(), catalog, cfg)))
            return 0
        except (OSError, ValueError, KeyError, TypeError) as error:
            print("gate non calcolabile: " + str(error), file=sys.stderr)
            return 0 if args.gate else 2
    if args.hook:
        # Dal 2026-12-23 (L-001 e L-101 di due progetti istanziati): il riepilogo e il gate dovuto
        # entravano in contesto solo passando da /riprendi, e una sessione aperta con una richiesta
        # diretta non li vedeva. L'aggancio di apertura li stampa sempre, e non ferma mai la sessione.
        # La cartella da cui l'aggancio parte non e' garantita: la radice si ricava dalla posizione
        # dello strumento, .claude/templates/tools/ sotto la radice, quando non e' stata data.
        if args.progetto == Path(".") and args.template == Path("."):
            args.progetto = args.template = Path(__file__).resolve().parents[3]
        try:
            righe = riepilogo(args.progetto.resolve(), args.template)
        except Exception as error:  # un aggancio non fa fallire l'apertura
            print("riepilogo dei pacchetti non calcolabile: " + str(error))
            return 0
        for riga in righe:
            print(riga)
        if any(riga.startswith("Gate dovuto") for riga in righe):
            print("ISTRUZIONE PER L'AGENTE: il gate dei pacchetti e' dovuto. Dillo all'utente nella prima "
                  "risposta e avvia la skill gate-pacchetti dopo il recap, senza aspettare che l'utente la chiami.")
        return 0
    if args.riepilogo:
        # Esce sempre 0: è la vista che /riprendi mostra all'apertura, non un controllo.
        for riga in riepilogo(args.progetto.resolve(), args.template):
            print(riga)
        return 0
    try:
        recipes = json.loads((args.template / RICETTE).read_text(encoding="utf-8"))
        report = audit(args.progetto.resolve(), recipes, (args.template / ".claude/templates/PACKAGES.md").read_text(encoding="utf-8"))
        if args.json:
            args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        for item in report:
            if item["decisione"] == "adottato" or item["pacchetto"] == "anonymization":
                print(json.dumps(item, ensure_ascii=False))
        print("Pacchetti senza decisione censita: " + str(sum(r["decisione"] == "non-censito" for r in report)))
        return 1 if any(r["decisione"] == "adottato" and (r["istanza"] not in ("completo", "normativa-documentata") or r.get("configurazione") == "da-configurare" or r.get("richiamo") == "non-rilevato") for r in report) else 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("pacchetti non verificabili: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
