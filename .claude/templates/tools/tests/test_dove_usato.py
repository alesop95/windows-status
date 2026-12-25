"""dove-usato avvisa quando un termine è anche una parola comune (dal 2026-12-23, L-132 di un progetto istanziato)."""
import importlib.util
from pathlib import Path

STRUMENTO = Path(__file__).resolve().parents[2] / "analisi-codice" / "tools" / "dove-usato.py"


def carica():
    spec = importlib.util.spec_from_file_location("dove_usato", STRUMENTO)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def occ(livello, n):
    return [{"livello": livello, "modulo": "m", "file": f"f{i}", "riga": i, "sorgente": "s", "repo": "o/r",
             "effetto": "e", "link": "l", "tipo": "t", "contesto": "", "testo": "x", "origine": None, "metodo": "", "record": ""} for i in range(n)]


def test_avviso_solo_per_il_termine_che_sta_soprattutto_in_traduzione():
    du = carica()
    trovati = {"presenza": occ("etichetta", 12) + occ("logica", 4), "simbolo": occ("logica", 12) + occ("etichetta", 3)}
    md = du.markdown(trovati, ["presenza", "simbolo"], {}, set())
    riepilogo = md.split("### Riepilogo per termine")[1].split(":::\n")[0]
    blocchi = riepilogo.split("---")
    assert "Avviso: più della metà" in blocchi[0]
    assert "Avviso" not in blocchi[1]


def test_pochi_risultati_non_bastano_per_avvisare():
    du = carica()
    assert not du.parola_comune(occ("etichetta", 5))
    assert du.parola_comune(occ("etichetta", 6) + occ("logica", 4))
