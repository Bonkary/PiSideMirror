#!/bin/bash
# Installs PiSideMirror on a Raspberry Pi and starts it at boot.
#
#   curl -fsSL https://raw.githubusercontent.com/Bonkary/PiSideMirror/main/install.sh | bash
#
# or, from a copy of the project:
#
#   bash install.sh [--no-website] [--no-wifi]
#
#   --no-website   skip the config website
#   --no-wifi      skip the WiFi setup screen (hotspot and QR codes when offline)
#
# Run it as the user the mirror should run as, not with sudo. It's safe to run again: it
# never changes your settings. To update later, use update.sh.
set -euo pipefail

REPO_URL="https://github.com/Bonkary/PiSideMirror.git"
VENV_DIR="/venv/mirror"  # must match run.sh
UNIT_DIR="/etc/systemd/system"

say() { printf '\n==> %s\n' "$*"; }
warn() { printf 'Warning: %s\n' "$*" >&2; }
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }

# The website's Update Mirror button runs this as root with MIRROR_USER set
# (services/PiSideMirror-update.service). Then root's steps need no sudo, and the rest runs as that user.
if [ "$(id -u)" -eq 0 ] && [ -n "${MIRROR_USER:-}" ]; then
    sudo() { "$@"; }
    asUser() { runuser -u "$MIRROR_USER" -- env HOME="$(getent passwd "$MIRROR_USER" | cut -d: -f6)" "$@"; }
else
    MIRROR_USER="$(id -un)"
    asUser() { command "$@"; }
fi

checkSystem() {
    [ "$MIRROR_USER" != root ] || fail "Run this as your normal user, without sudo. It asks for your password when it needs to."
    command -v apt-get >/dev/null || fail "This installer needs a Debian-based system, such as Raspberry Pi OS."
    command -v sudo >/dev/null || fail "This installer needs sudo."
    case "$(uname -m)" in
        aarch64|x86_64) ;;
        *) fail "PySide6 needs a 64-bit system. Reinstall with the 64-bit version of Raspberry Pi OS." ;;
    esac
    command -v python3 >/dev/null || fail "python3 isn't installed."
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' \
        || fail "This needs Python 3.12 or newer, and you have $(python3 -V 2>&1). Raspberry Pi OS Trixie or later has it."
}

installPackages() {
    say "Installing system packages"
    sudo apt-get update </dev/null
    # labwc and wlr-randr show and rotate the mirror, and seatd lets labwc use the screen from a service.
    # polkitd is for the website's Restart Mirror button. The rest is what PySide6 needs.
    sudo apt-get install -y git python3-venv labwc wlr-randr seatd polkitd \
        libegl1 libgl1 libfontconfig1 libdbus-1-3 libxkbcommon0 fonts-dejavu-core </dev/null
}

# Sets PROJECT_DIR: the copy this script is in, or a download in ~/PiSideMirror
findProject() {
    local scriptPath="${BASH_SOURCE[0]:-}"
    PROJECT_DIR=""
    if [ -f "$scriptPath" ]; then
        PROJECT_DIR="$(cd "$(dirname "$(readlink -f "$scriptPath")")" && pwd)"
        [ -f "$PROJECT_DIR/PiSideMirror/main.py" ] || PROJECT_DIR=""
    fi

    if [ -z "$PROJECT_DIR" ]; then
        PROJECT_DIR="$HOME/PiSideMirror"
        if [ -d "$PROJECT_DIR/.git" ]; then
            say "Updating $PROJECT_DIR"
            asUser git -C "$PROJECT_DIR" pull --ff-only || warn "Couldn't update it, so the copy that's there will be used."
        elif [ -e "$PROJECT_DIR" ]; then
            fail "$PROJECT_DIR already exists but wasn't downloaded with git. Run 'bash $PROJECT_DIR/install.sh', or move it away."
        else
            say "Downloading PiSideMirror to $PROJECT_DIR"
            asUser git clone "$REPO_URL" "$PROJECT_DIR"
        fi
    fi

    [ -f "$PROJECT_DIR/run.sh" ] || fail "$PROJECT_DIR has no run.sh, so it may be an old version."
    # The path goes into service files as it is
    [[ "$PROJECT_DIR" =~ ^[A-Za-z0-9_./-]+$ ]] || fail "Move the project to a folder without spaces or symbols in its path: $PROJECT_DIR"
    chmod +x "$PROJECT_DIR"/*.sh "$PROJECT_DIR"/login_page/*.sh
}

installPython() {
    say "Installing Python packages (this can take a while)"
    if [ ! -x "$VENV_DIR/bin/python" ]; then
        sudo install -d -o "$MIRROR_USER" -g "$(id -gn "$MIRROR_USER")" "$VENV_DIR"
        asUser python3 -m venv "$VENV_DIR"
    fi
    "$VENV_DIR/bin/python" -c 'import sys; sys.exit(sys.version_info < (3, 12))' \
        || fail "$VENV_DIR uses an older Python than 3.12. Move it away and run this again."

    # PySide6 is too big for /tmp on Pis that keep it in memory
    local pipCommand=(env TMPDIR=/var/tmp "$VENV_DIR/bin/python" -m pip install --no-cache-dir -r "$PROJECT_DIR/requirements.txt")
    if asUser test -w "$VENV_DIR/bin"; then
        asUser "${pipCommand[@]}" </dev/null
    else
        sudo "${pipCommand[@]}" </dev/null
    fi
}

# Copies a service or rule file into place with this user and project folder filled in
installFile() {
    local sourcePath="$1" targetPath="$2"
    sed -e "s|/home/pi/PiSideMirror|$PROJECT_DIR|g" \
        -e "s|^User=pi\$|User=$MIRROR_USER|" \
        -e "s|^Environment=MIRROR_USER=pi\$|Environment=MIRROR_USER=$MIRROR_USER|" \
        -e "s|subject.user == \"pi\"|subject.user == \"$MIRROR_USER\"|" \
        "$sourcePath" | sudo tee "$targetPath" >/dev/null
    sudo chmod 644 "$targetPath"
}

installMirror() {
    say "Setting up the mirror"
    local group
    for group in video input render; do
        if getent group "$group" >/dev/null; then
            sudo usermod -aG "$group" "$MIRROR_USER"
        fi
    done
    sudo systemctl enable --now seatd
    # Keeps /run/user/<id> around without anyone logged in; the mirror's command socket is there
    sudo loginctl enable-linger "$MIRROR_USER"

    installFile "$PROJECT_DIR/services/PiSideMirror.service" "$UNIT_DIR/PiSideMirror.service"
    sudo systemctl daemon-reload
    sudo systemctl enable PiSideMirror
}

installWebsite() {
    say "Setting up the config website"
    sudo mkdir -p /etc/polkit-1/rules.d
    installFile "$PROJECT_DIR/services/50-pisidemirror-restart.rules" /etc/polkit-1/rules.d/50-pisidemirror-restart.rules
    sudo systemctl restart polkit || warn "Couldn't restart polkit, so Restart Mirror may not work until you reboot."

    # The website's service used to have this name, and both would want port 8080
    if [ -e "$UNIT_DIR/pisidemirror-config.service" ]; then
        echo "Turning off pisidemirror-config, the website's old service"
        sudo systemctl disable --now pisidemirror-config
    fi

    # Keeps a website password that was set in the service file
    local unitPath="$UNIT_DIR/PiSideMirror-webserver.service"
    if [ -e "$unitPath" ] && sudo grep -q '^Environment=CONFIG_SITE_PASSWORD=' "$unitPath"; then
        echo "Keeping your PiSideMirror-webserver.service, because it has your password in it"
    else
        installFile "$PROJECT_DIR/services/PiSideMirror-webserver.service" "$unitPath"
    fi
    # Only runs when someone presses Update Mirror
    installFile "$PROJECT_DIR/services/PiSideMirror-update.service" "$UNIT_DIR/PiSideMirror-update.service"
    sudo systemctl daemon-reload
    sudo systemctl enable PiSideMirror-webserver
    sudo systemctl restart PiSideMirror-webserver
}

installWifiSetup() {
    if ! command -v nmcli >/dev/null; then
        warn "Skipped the WiFi setup screen, because it needs NetworkManager."
        return
    fi
    say "Setting up the WiFi setup screen"
    sudo bash "$PROJECT_DIR/login_page/install.sh" "$MIRROR_USER"
}

startMirror() {
    if systemctl is-active --quiet display-manager; then
        say "Installed, but not started"
        echo "The desktop is using the screen. Set the Pi to start without it, then reboot:"
        echo "    sudo raspi-config    (System Options > Boot > Console)"
        return
    fi

    say "Starting the mirror"
    sudo systemctl restart PiSideMirror
    sleep 5
    if systemctl is-active --quiet PiSideMirror; then
        say "Done! The mirror is running and will start by itself at boot."
    else
        warn "The mirror was installed but isn't running. Reboot, and if that doesn't help, see why with:"
        echo "    journalctl -u PiSideMirror -n 50"
    fi
}

main() {
    local wantsWebsite=true wantsWifi=true option
    for option in "$@"; do
        case "$option" in
            --no-website) wantsWebsite=false ;;
            --no-wifi) wantsWifi=false ;;
            -h|--help) echo "Usage: bash install.sh [--no-website] [--no-wifi]"; exit 0 ;;
            *) fail "Unknown option: $option" ;;
        esac
    done

    checkSystem
    installPackages
    findProject
    installPython
    installMirror
    if $wantsWebsite; then installWebsite; fi
    if $wantsWifi; then installWifiSetup; fi
    startMirror

    # update.sh compares this to the latest version
    if [ -e "$PROJECT_DIR/.git" ]; then
        asUser git -C "$PROJECT_DIR" rev-parse HEAD \
            | asUser tee "$(asUser git -C "$PROJECT_DIR" rev-parse --absolute-git-dir)/installed-version" >/dev/null
    fi

    if $wantsWebsite; then
        echo
        echo "Change settings at http://$(hostname -I | awk '{print $1}'):8080"
        echo "Anyone on your network can open that page. The README explains how to set a password."
    fi
}

# Last, so a download that's cut off partway doesn't run half a script
main "$@"
