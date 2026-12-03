#!/usr/bin/env bash
# Instalace hubu na Raspberry Pi 4 (Raspberry Pi OS Lite 64-bit).
#   sudo bash hub/deploy/install-hub.sh
set -euo pipefail

APP_DIR=/opt/shellqa
REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"

apt-get update
apt-get install -y python3-venv tesseract-ocr tesseract-ocr-ces avahi-daemon

# hostname hub -> dostupné jako http://hub.local:8000
hostnamectl set-hostname hub

mkdir -p "$APP_DIR"
cp -r "$REPO_DIR/hub" "$APP_DIR/"
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/hub/requirements.txt"

if [ ! -f /etc/shellqa.env ]; then
  cat > /etc/shellqa.env <<EOF
SHELLQA_DB=$APP_DIR/shellqa.db
SHELLQA_PIN=
SHELLQA_TOTEM_URL=http://totem-ir.local
SHELLQA_TOTEM_TOKEN=zmente-me
EOF
  chmod 600 /etc/shellqa.env
  echo "Vyplňte /etc/shellqa.env (PIN, token totemu)."
fi

cp "$REPO_DIR/hub/deploy/shellqa-hub.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now shellqa-hub
echo "Hub běží: http://hub.local:8000/admin"
