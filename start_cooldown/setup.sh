#!/usr/bin/env bash
# One-time setup of a computer (WSL Ubuntu, or Linux) as the Genesis lab machine.
#
#   cd ~ && git -c core.autocrlf=false clone -b elong https://github.com/ellie-long/UNH-Genesis-Control.git \
#     && ~/UNH-Genesis-Control/start_cooldown/setup.sh
#
# Puts Genesis in ~/UNH-Genesis-Control, next to PyNMR in ~/jlab_pynmr (see
# common.sh).  Safe to re-run: every step checks first and skips what is
# already done.  Never stores a password: SSH keys are installed with the Pi's
# own password prompt, typed by you.
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." 2>/dev/null && pwd)"
if [[ -n "${GENESIS_ROOT:-}" ]]; then ROOT="$GENESIS_ROOT"
elif [[ -e "$here/.git" ]]; then ROOT="$here"                 # run from inside a clone
else ROOT="$HOME/UNH-Genesis-Control"; fi
REPO_URL="${GENESIS_REPO_URL:-https://github.com/ellie-long/UNH-Genesis-Control.git}"
BRANCH="${GENESIS_BRANCH:-elong}"
PHOEBUS_VERSION="${PHOEBUS_VERSION:-5.0.5}"
PHOEBUS_DIR="$HOME/phoebus/product-$PHOEBUS_VERSION"
PHOEBUS_URL="${PHOEBUS_URL:-https://github.com/ControlSystemStudio/phoebus/releases/download/v$PHOEBUS_VERSION/phoebus-$PHOEBUS_VERSION-linux.tar.gz}"
CRYO_PI=192.168.1.24
MW_PI=192.168.1.23

step() { printf '\n===== %s =====\n' "$*"; }
ok()   { printf '[OK] %s\n' "$*"; }
todo() { printf '[TODO] %s\n' "$*"; }

step "1. Ubuntu packages (asks for your password once)"
need=()
for pkg in git screen curl lsof openjdk-21-jre libgtk-3-0 python3-venv; do
    dpkg -s "$pkg" >/dev/null 2>&1 || need+=("$pkg")
done
if ((${#need[@]})); then
    sudo apt-get update && sudo apt-get install -y "${need[@]}"
else
    ok "all present"
fi

step "2. Genesis repository: $ROOT ($BRANCH)"
if [[ -e "$ROOT/.git" ]]; then
    # update.sh copes with start.sh's two settings edits
    GENESIS_BRANCH="$BRANCH" bash "$ROOT/start_cooldown/update.sh"
else
    # a Linux-native clone (LF line endings): Utsav's .sh scripts do not run
    # from a Windows checkout
    git -c core.autocrlf=false clone -q -b "$BRANCH" "$REPO_URL" "$ROOT" && ok "cloned $(git -C "$ROOT" log --oneline -1)"
fi
GENESIS_ROOT="$ROOT" source "$ROOT/start_cooldown/common.sh"   # VENV, CONDA_BASE, ENV_FILE ...

step "3. Genesis's Python environment: $VENV"
if [[ ! -x "$VENV/bin/python" ]]; then
    if command -v uv >/dev/null; then
        uv venv --python 3.13 "$VENV"
    else
        python3 -m venv "$VENV"
    fi
fi
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/python" -m pip install -q -r "$ROOT/requirements.txt" && ok "requirements installed ($("$VENV/bin/python" --version))"

step "4. Phoebus $PHOEBUS_VERSION: $PHOEBUS_DIR"
if [[ -f "$PHOEBUS_DIR/product-$PHOEBUS_VERSION.jar" ]]; then
    ok "present"
else
    mkdir -p "$HOME/phoebus/download"
    tarball="$HOME/phoebus/download/phoebus-$PHOEBUS_VERSION-linux.tar.gz"
    if curl -fL -o "$tarball" "$PHOEBUS_URL"; then
        tar -xzf "$tarball" -C "$HOME/phoebus" && ok "installed"
    else
        todo "download failed: put phoebus-$PHOEBUS_VERSION-linux.tar.gz in ~/phoebus/download and re-run"
    fi
fi

step "5. SSH keys for the two Raspberry Pis"
mkdir -p "$HOME/.ssh" && chmod 700 "$HOME/.ssh"
[[ -f "$HOME/.ssh/genesis_cryo_pi_ed25519" ]] || ssh-keygen -q -t ed25519 -N "" -C "genesis-cryo-$(hostname)" -f "$HOME/.ssh/genesis_cryo_pi_ed25519"
[[ -f "$HOME/.ssh/genesis_mw_pi_ed25519" ]] || ssh-keygen -q -t ed25519 -N "" -C "genesis-mw-$(hostname)" -f "$HOME/.ssh/genesis_mw_pi_ed25519"
if ! grep -q "^Host $MW_PI$" "$HOME/.ssh/config" 2>/dev/null; then
    printf '\nHost %s\n\tUser unhpoltarg\n\tIdentityFile ~/.ssh/genesis_mw_pi_ed25519\n\tIdentitiesOnly yes\n' "$MW_PI" >> "$HOME/.ssh/config"
fi
if ssh -o BatchMode=yes -o ConnectTimeout=6 -i "$HOME/.ssh/genesis_cryo_pi_ed25519" -o IdentitiesOnly=yes \
        "unhpoltarg@$CRYO_PI" status >/dev/null 2>&1; then
    ok "cryo Pi key works"
else
    echo "Installing the cryo Pi key (restricted to the bridge-control command). Type the Pi's password when asked:"
    printf 'restrict,command="/home/unhpoltarg/genesis_cryo_bridges/ssh_control.sh" %s\n' \
        "$(cat "$HOME/.ssh/genesis_cryo_pi_ed25519.pub")" |
        ssh -o PubkeyAuthentication=no "unhpoltarg@$CRYO_PI" 'cat >> ~/.ssh/authorized_keys' && ok "cryo Pi key installed"
fi
if ssh -o BatchMode=yes -o ConnectTimeout=6 "unhpoltarg@$MW_PI" true >/dev/null 2>&1; then
    ok "microwave Pi key works"
else
    echo "Installing the microwave Pi key. Type the Pi's password when asked:"
    ssh-copy-id -i "$HOME/.ssh/genesis_mw_pi_ed25519.pub" "unhpoltarg@$MW_PI" && ok "microwave Pi key installed"
fi

step "6. Settings file: $ENV_FILE"
if [[ ! -f "$ENV_FILE" ]]; then
    cat > "$ENV_FILE" <<'EOF'
# Genesis cool-down settings (read by start_cooldown/*.sh).  Every line is
# optional: the defaults are in start_cooldown/common.sh.
# PyNMR: its folder (default: jlab_pynmr next to UNH-Genesis-Control), its conda
# env, and a profile to skip its start-up dialog (empty: PyNMR asks)
#PYNMR_DIR=$HOME/jlab_pynmr
#PYNMR_CONDA_ENV=pynmr312
#PYNMR_PROFILE=Deuteron
# the online fitter's starting material (also changeable on the fitter screen)
#FITTER_MATERIAL=d-butanol
# where stop.sh copies the data (default: the Windows home folder, in WSL)
#DATA_COPY_DIR=/mnt/c/Users/<you>
EOF
    ok "written (all defaults; edit it to change any)"
else
    ok "present"
fi

step "7. Checks and things only you can do"
if pynmr_dir="$(find_pynmr)"; then ok "PyNMR found: $pynmr_dir"
else todo "PyNMR: clone jlab_pynmr (unh branch) next to Genesis, as $(dirname "$ROOT")/jlab_pynmr"; fi
if [[ -n "$CONDA_BASE" && -d "$CONDA_BASE/envs/$PYNMR_CONDA_ENV" ]]; then ok "PyNMR's conda env $PYNMR_CONDA_ENV found"
else todo "PyNMR: create its conda env $PYNMR_CONDA_ENV (Python 3.12+; see jlab_pynmr's unh/README.md)"; fi
todo "PyNMR: its unh/data_streamer.yaml needs 'enable: True' and port 8777 to feed the Genesis fitter"
todo "NMR network: this computer needs an address on 192.168.0.x with a /24 mask (the JLab NMR FPGA,"
todo "  192.168.0.72) as well as its 192.168.1.x address (see start_cooldown/README.md)"
todo "Stop Genesis / LabVIEW on any other computer that owns the instruments before starting here"
echo
echo "Setup done. Start everything with:  $ROOT/start_cooldown/start.sh"
