"""Le prove non leggono la configurazione globale di git della macchina.

Dove il gancio globale è attivo ogni commit di prova passerebbe da gitleaks e dall'elenco di identità di
quella macchina: l'esito dipenderebbe dal posto in cui si lanciano, e la suite durerebbe di più
(2026-12-27). Chi prova il gancio globale costruisce la propria configurazione."""
import os
from pathlib import Path

os.environ["GIT_CONFIG_GLOBAL"] = str(Path(__file__).with_name("gitconfig"))
