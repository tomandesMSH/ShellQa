#!/usr/bin/env bash
# Nastaví Raspberry Pi (Zero 2 W / 3 / 4) jako kiosk monitor s cenami.
# Předpoklad: Raspberry Pi OS Lite (64-bit, Bookworm), připojeno k Wi-Fi/LAN.
#
#   Zkopírovat na Pi (scp) a spustit:
#   sudo bash setup-kiosk.sh http://hub.local:8000/display
set -euo pipefail

URL="${1:-http://hub.local:8000/display}"
USER_NAME="${SUDO_USER:-pi}"

apt-get update
apt-get install -y --no-install-recommends \
  xserver-xorg x11-xserver-utils xinit openbox unclutter \
  chromium-browser fonts-noto-core

# Openbox autostart: vypnout spořič, skrýt kurzor, spustit Chromium v kiosku.
# Smyčka zajistí restart prohlížeče, kdyby spadl.
AUTOSTART="/home/$USER_NAME/.config/openbox/autostart"
mkdir -p "$(dirname "$AUTOSTART")"
cat > "$AUTOSTART" <<EOF
xset s off
xset s noblank
xset -dpms
unclutter -idle 0.5 -root &
while true; do
  chromium-browser --kiosk --noerrdialogs --disable-infobars --incognito \\
    --disable-session-crashed-bubble --check-for-update-interval=31536000 \\
    --overscroll-history-navigation=0 --disable-pinch \\
    "$URL"
  sleep 5
done
EOF

# Start X automaticky po přihlášení na tty1
PROFILE="/home/$USER_NAME/.bash_profile"
grep -q "startx" "$PROFILE" 2>/dev/null || cat >> "$PROFILE" <<'EOF'
if [ -z "$DISPLAY" ] && [ "$(tty)" = "/dev/tty1" ]; then
  exec startx -- -nocursor
fi
EOF

# Automatické přihlášení na konzoli
raspi-config nonint do_boot_behaviour B2

# Monitor na výšku? Odkomentujte:
# echo 'display_lcd_rotate=1' >> /boot/firmware/config.txt   # nebo xrandr --rotate left v autostartu

# Každou noc ve 4:00 restart (čistá paměť, Chromium na Zero 2 W)
echo "0 4 * * * root /sbin/reboot" > /etc/cron.d/kiosk-reboot

chown -R "$USER_NAME:$USER_NAME" "/home/$USER_NAME/.config" "$PROFILE"
echo "Hotovo. Restartuji za 5 s – monitor zobrazí $URL"
sleep 5
reboot
