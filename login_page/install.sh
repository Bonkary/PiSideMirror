#!/bin/bash
# Installs the WiFi setup service on the Pi.
#   sudo ./install.sh          (the mirror runs as the user who ran sudo)
#   sudo ./install.sh pi       (or name the mirror's user)
set -e

if [ "$(id -u)" -ne 0 ]; then
    echo "Run this with sudo." >&2
    exit 1
fi
if ! command -v nmcli >/dev/null; then
    echo "nmcli not found: this needs NetworkManager (the default on Raspberry Pi OS Bookworm and later)." >&2
    exit 1
fi

MIRROR_USER="${1:-${SUDO_USER:-pi}}"
MIRROR_UID="$(id -u "$MIRROR_USER")"
LOGIN_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"

install -Dm644 "$LOGIN_DIR/captive-portal.conf" /etc/NetworkManager/dnsmasq-shared.d/pisidemirror-captive.conf

sed -e "s|/home/pi/PiSideMirror/login_page|$LOGIN_DIR|g" \
    -e "s|/run/user/1000|/run/user/$MIRROR_UID|g" \
    "$LOGIN_DIR/../services/PiSideMirror-wifi-setup.service" > /etc/systemd/system/PiSideMirror-wifi-setup.service

systemctl daemon-reload
systemctl enable PiSideMirror-wifi-setup.service
systemctl restart PiSideMirror-wifi-setup.service

echo "Installed. Follow it with: journalctl -u PiSideMirror-wifi-setup -f"
echo "The mirror needs segno to draw the QR codes: /venv/mirror/bin/pip install segno"
