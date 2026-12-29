#!/usr/bin/env bash
# avvia.sh - prepara una macchina Linux e avvia postazione.py. Vedi docs/22.
#   bash avvia.sh            installa
#   bash avvia.sh verifica
set -euo pipefail
qui="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ $# -gt 0 ] || set -- installa
if [ "$1" = installa ]; then
    mancano=()
    for c in git python3 curl ssh-keygen xz; do command -v "$c" >/dev/null || mancano+=("$c"); done
    if [ ${#mancano[@]} -gt 0 ]; then
        if command -v apt-get >/dev/null; then cmd="sudo apt-get update && sudo apt-get install -y git python3 curl openssh-client xz-utils"
        elif command -v dnf >/dev/null; then cmd="sudo dnf install -y git python3 curl openssh-clients xz"
        elif command -v pacman >/dev/null; then cmd="sudo pacman -S --needed git python curl openssh xz"
        else echo "Installa a mano: ${mancano[*]}" >&2; exit 1; fi
        printf 'Mancano: %s\n  %s\nDigita SI per eseguirlo: ' "${mancano[*]}" "$cmd"
        read -r r; [ "$r" = SI ] || exit 1
        bash -c "$cmd"
    fi
    export PATH="$HOME/.local/bin:$PATH"
    # I pacchetti delle distribuzioni sono spesso vecchi: sotto la 20 si prende Node
    # LTS dal sito ufficiale, verificato per digest, nella home e senza sudo.
    maggiore="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
    if [ "$maggiore" -lt 20 ] || ! command -v npm >/dev/null; then
        read -r -p 'Node 20+ assente. Digita SI per scaricarlo da nodejs.org in ~/.local: ' r
        [ "$r" = SI ] || exit 1
        case "$(uname -m)" in x86_64) arch=x64 ;; aarch64) arch=arm64 ;; *) echo "Architettura non prevista" >&2; exit 1 ;; esac
        ver="$(curl -fsSL https://nodejs.org/dist/index.json | python3 -c 'import json,sys; print(next(v["version"] for v in json.load(sys.stdin) if v["lts"]))')"
        nome="node-$ver-linux-$arch"
        tmp="$(mktemp -d)"
        curl -fsSL "https://nodejs.org/dist/$ver/$nome.tar.xz" -o "$tmp/$nome.tar.xz"
        curl -fsSL "https://nodejs.org/dist/$ver/SHASUMS256.txt" -o "$tmp/somme"
        (cd "$tmp" && grep " $nome.tar.xz\$" somme | sha256sum -c -)
        mkdir -p "$HOME/.local/bin"
        tar -xJf "$tmp/$nome.tar.xz" -C "$HOME/.local"
        for c in node npm npx; do ln -sfn "$HOME/.local/$nome/bin/$c" "$HOME/.local/bin/$c"; done
        rm -r "$tmp"
    fi
    command -v gitleaks >/dev/null || echo "gitleaks assente: chiudi ferma i commit finche' non c'e'. Serve la 8.19 o successiva, da https://github.com/gitleaks/gitleaks/releases in ~/.local/bin: il pacchetto di Debian e Ubuntu e' piu' vecchio e non funziona."
    # Alcune distribuzioni rifiutano pip fuori da un ambiente separato: si dice e si prosegue.
    python3 -B "$qui/postazione.py" pacchetti || echo "Pacchetti Python: installali dal gestore della distribuzione."
    command -v code >/dev/null || echo "VS Code assente: https://code.visualstudio.com/docs/setup/linux (il resto procede)."
fi
exec python3 -B "$qui/postazione.py" "$@"
