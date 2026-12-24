"""
rumore.py - analisi del rumore di un PC: registrazione audio e log dei sensori.

Due comandi, entrambi in sola lettura sui file che ricevono:

  python -I rumore.py audio <file audio o video> [--ffmpeg ffmpeg]
      Estrae l'audio con ffmpeg (mono, 48 kHz), calcola lo spettro medio
      (Welch), l'energia per banda e i picchi tonali che sporgono dal fondo
      locale. Un picco tonale fra 100 e 1000 Hz e' di norma la frequenza di
      passaggio delle pale di una ventola: f = giri/60 * pale.

  python -I rumore.py sensori <log CSV di HWiNFO> [--pale 7,9,11]
      Legge il log CSV di HWiNFO (colonne con unita' fra parentesi quadre:
      [RPM], [°C], [%], [MHz]), riassume minimo, media e massimo delle
      ventole e delle temperature, e per ogni ventola stima la frequenza
      delle pale per i numeri di pale piu' comuni.

  python -I rumore.py incrocio <file audio o video> <log CSV di HWiNFO>
      I due precedenti, piu' l'abbinamento fra picchi tonali e ventole:
      un picco a meno del 4% da giri/60*pale indica la ventola probabile.

Uscita: testo su stdout, oppure JSON con --json. Richiede numpy; ffmpeg solo
per l'audio. Non scrive file fuori dalla cartella temporanea di sistema, da
cui toglie il WAV estratto. Vedi docs/21_RUMORE_E_SENSORI.md.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

BANDE = [(20, 100), (100, 300), (300, 1000), (1000, 3000), (3000, 8000), (8000, 20000)]
PALE_DEFAULT = (5, 7, 9, 11)


# ----------------------------------------------------------------------------
# Audio
# ----------------------------------------------------------------------------
def estrai_wav(sorgente: str, ffmpeg: str) -> str:
    fd, wav = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    cmd = [ffmpeg, "-v", "error", "-y", "-i", sorgente, "-vn", "-ac", "1", "-ar", "48000", wav]
    subprocess.run(cmd, check=True)
    return wav


def leggi_wav(path: str) -> tuple[np.ndarray, int]:
    with wave.open(path) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32768
    return x, sr


def analizza_audio(sorgente: str, ffmpeg: str = "ffmpeg") -> dict:
    wav = estrai_wav(sorgente, ffmpeg)
    try:
        x, sr = leggi_wav(wav)
    finally:
        os.remove(wav)
    if len(x) < sr:
        raise SystemExit("registrazione troppo corta: serve almeno un secondo")

    n = 8192
    win = np.hanning(n)
    passi = range(0, len(x) - n, n // 2)
    P = np.mean([np.abs(np.fft.rfft(x[i:i + n] * win)) ** 2 for i in passi], axis=0)
    f = np.fft.rfftfreq(n, 1 / sr)
    db = 10 * np.log10(P + 1e-20)

    bande = {}
    for lo, hi in BANDE:
        m = (f >= lo) & (f < hi)
        bande[f"{lo}-{hi}"] = round(float(10 * np.log10(P[m].sum() + 1e-20)), 1)

    # fondo locale: mediana su ~600 Hz attorno a ogni bin
    k = 50
    pad = np.pad(db, k, mode="edge")
    fondo = np.array([np.median(pad[i:i + 2 * k + 1]) for i in range(len(db))])
    picchi = []
    for i in range(2, len(db) - 2):
        if f[i] < 30 or f[i] > 5000:
            continue
        if db[i] == db[i - 2:i + 3].max() and db[i] - fondo[i] > 8:
            picchi.append({"hz": round(float(f[i]), 1), "sopra_fondo_db": round(float(db[i] - fondo[i]), 1)})
    picchi.sort(key=lambda p: -p["sopra_fondo_db"])

    # stabilita' nel tempo del picco principale: una ventola che rincorre il
    # carico sposta il tono, una ventola a giri fissi no
    stabilita = None
    if picchi:
        f0 = picchi[0]["hz"]
        n2 = 16384
        w2 = np.hanning(n2)
        f2 = np.fft.rfftfreq(n2, 1 / sr)
        banda = (f2 > f0 * 0.85) & (f2 < f0 * 1.15)
        idx = np.where(banda)[0]
        tracce = []
        for i in range(0, len(x) - n2, sr // 2):
            s = np.abs(np.fft.rfft(x[i:i + n2] * w2)) ** 2
            tracce.append(float(f2[idx[np.argmax(s[idx])]]))
        if tracce:
            stabilita = {"min_hz": round(min(tracce), 1), "max_hz": round(max(tracce), 1),
                         "finestre": len(tracce)}

    rms = float(np.sqrt(np.mean(x ** 2)))
    return {
        "sorgente": os.path.basename(sorgente),
        "durata_s": round(len(x) / sr, 2),
        "livello_dbfs": round(20 * np.log10(rms + 1e-12), 1),
        "bande_db": bande,
        "picchi": picchi[:12],
        "stabilita_picco_principale": stabilita,
    }


# ----------------------------------------------------------------------------
# Sensori (log CSV di HWiNFO)
# ----------------------------------------------------------------------------
def _numero(v: str):
    v = (v or "").strip().replace(",", ".")
    if v in ("", "No", "Yes", "Sì", "Si"):
        return None
    try:
        return float(v)
    except ValueError:
        return None


def leggi_hwinfo(path: str) -> dict[str, list[float]]:
    """Restituisce {nome colonna: valori}. HWiNFO scrive in ANSI con il
    separatore di elenco della lingua e ripete l'intestazione in coda."""
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            testo = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    righe = testo.splitlines()
    sep = ";" if righe[0].count(";") > righe[0].count(",") else ","
    dati = list(csv.reader(righe, delimiter=sep))
    intest = dati[0]
    serie: dict[str, list[float]] = {}
    for r in dati[1:]:
        if not r or r[0] == intest[0] or r[0].strip() == "":
            continue
        for nome, v in zip(intest, r):
            x = _numero(v)
            if x is not None:
                serie.setdefault(nome, []).append(x)
    return serie


def analizza_sensori(path: str, pale=PALE_DEFAULT) -> dict:
    serie = leggi_hwinfo(path)

    def riassunto(nome, vals):
        a = np.array(vals)
        return {"nome": nome, "min": round(float(a.min()), 1), "media": round(float(a.mean()), 1),
                "max": round(float(a.max()), 1), "campioni": len(a)}

    ventole, temp, carico, clock = [], [], [], []
    for nome, vals in serie.items():
        if "[RPM]" in nome:
            r = riassunto(nome, vals)
            if r["max"] > 0:
                r["pale_hz"] = {str(p): round(r["media"] / 60 * p, 1) for p in pale}
                ventole.append(r)
        elif "[°C]" in nome or "[Â°C]" in nome:
            temp.append(riassunto(nome, vals))
        elif nome.endswith("[%]") and ("Usage" in nome or "Utilizzo" in nome or "Load" in nome):
            carico.append(riassunto(nome, vals))
        elif "[MHz]" in nome and ("Effective" in nome or "effettivo" in nome):
            clock.append(riassunto(nome, vals))
    temp.sort(key=lambda t: -t["max"])
    return {"file": os.path.basename(path), "ventole": ventole, "temperature": temp[:15],
            "carico": carico[:6], "clock_effettivo": clock[:4]}


def incrocia(audio: dict, sensori: dict, tolleranza=0.04) -> list[dict]:
    esito = []
    for p in audio["picchi"]:
        if not 80 <= p["hz"] <= 2000:
            continue
        for v in sensori["ventole"]:
            for n, hz in v["pale_hz"].items():
                # anche la seconda armonica della frequenza delle pale
                for arm in (1, 2):
                    att = hz * arm
                    if att and abs(p["hz"] - att) / att <= tolleranza:
                        esito.append({"picco_hz": p["hz"], "ventola": v["nome"], "pale": int(n),
                                      "armonica": arm, "atteso_hz": round(att, 1)})
    return esito


# ----------------------------------------------------------------------------
def stampa(obj: dict) -> None:
    if "picchi" in obj:
        print(f"Audio: {obj['sorgente']}, {obj['durata_s']} s, livello {obj['livello_dbfs']} dBFS")
        print("  Energia per banda (dB relativi):")
        for b, v in obj["bande_db"].items():
            print(f"    {b:>11} Hz  {v:6.1f}")
        print("  Picchi tonali (dB sopra il fondo locale):")
        for p in obj["picchi"]:
            print(f"    {p['hz']:8.1f} Hz  +{p['sopra_fondo_db']}")
        s = obj["stabilita_picco_principale"]
        if s:
            print(f"  Picco principale nel tempo: {s['min_hz']}-{s['max_hz']} Hz su {s['finestre']} finestre")
    if "ventole" in obj:
        print(f"Sensori: {obj['file']}")
        for v in obj["ventole"]:
            pale = ", ".join(f"{k} pale {h} Hz" for k, h in v["pale_hz"].items())
            print(f"  {v['nome']}: {v['min']}-{v['max']} giri (media {v['media']}); {pale}")
        for t in obj["temperature"]:
            print(f"  {t['nome']}: {t['min']}-{t['max']} (media {t['media']})")
        for c in obj["carico"] + obj["clock_effettivo"]:
            print(f"  {c['nome']}: {c['min']}-{c['max']} (media {c['media']})")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("audio"); a.add_argument("sorgente"); a.add_argument("--ffmpeg", default="ffmpeg")
    s = sub.add_parser("sensori"); s.add_argument("csv"); s.add_argument("--pale", default="5,7,9,11")
    i = sub.add_parser("incrocio"); i.add_argument("sorgente"); i.add_argument("csv")
    i.add_argument("--ffmpeg", default="ffmpeg"); i.add_argument("--pale", default="5,7,9,11")
    for p in (a, s, i):
        p.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    out: dict = {}
    if args.cmd in ("audio", "incrocio"):
        out["audio"] = analizza_audio(args.sorgente, args.ffmpeg)
    if args.cmd in ("sensori", "incrocio"):
        pale = tuple(int(p) for p in args.pale.split(","))
        out["sensori"] = analizza_sensori(args.csv, pale)
    if args.cmd == "incrocio":
        out["abbinamenti"] = incrocia(out["audio"], out["sensori"])

    if args.json:
        json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
        print()
    else:
        for k in ("audio", "sensori"):
            if k in out:
                stampa(out[k])
        if "abbinamenti" in out:
            print("Abbinamenti picco -> ventola:")
            for m in out["abbinamenti"] or [{"nessuno": True}]:
                if m.get("nessuno"):
                    print("  nessun picco entro il 4% di giri/60*pale")
                else:
                    print(f"  {m['picco_hz']} Hz ~ {m['ventola']} con {m['pale']} pale"
                          f" (armonica {m['armonica']}, atteso {m['atteso_hz']} Hz)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
