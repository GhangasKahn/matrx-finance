#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
#   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
#  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
# | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
# | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
#  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|
#
#  PRINTER NON-CRITICAL PURGE (ZERO-TRUST SAFE MODE)
# =============================================================================

if [[ $# -lt 3 ]]; then
  echo "Usage: $0 <host> <user> <password> [port] [--apply]" >&2
  exit 1
fi

HOST="$1"
USER_NAME="$2"
PASSWORD="$3"
PORT="${4:-22}"
APPLY_MODE="${5:-}"

export SSHPASS="$PASSWORD"

echo "[purge] host=${HOST} user=${USER_NAME} apply=${APPLY_MODE:-no}"

sshpass -e ssh -o StrictHostKeyChecking=no -p "$PORT" "${USER_NAME}@${HOST}" \
  "bash -s -- '$PASSWORD' '$APPLY_MODE'" <<'REMOTE'
set -euo pipefail
SUDO_PASS="$1"
APPLY_MODE="$2"

PATHS=(
  "/home/mks/OpenNept4une"
  "/home/mks/Klipper-Adaptive-Meshing-Purging"
  "/home/mks/ampon_anchor"
  "/home/mks/crowsnest"
  "/home/mks/display_connector"
  "/home/mks/fluidd"
  "/home/mks/fluidd-config"
  "/home/mks/kiauh"
  "/home/mks/kiauh-backups"
  "/home/mks/mainsail"
  "/home/mks/mainsail-config"
  "/home/mks/mobileraker-env"
  "/home/mks/mobileraker_companion"
)

UNITS=(
  "display.service"
  "crowsnest.service"
  "mobileraker.service"
)

echo "[purge] preflight critical services"
systemctl is-active klipper moonraker omniforge-runtime omniforge-api omniforge-panel

echo "[purge] candidate paths (existing only):"
for path in "${PATHS[@]}"; do
  if [[ -e "$path" ]]; then
    du -sh "$path"
  fi
done

if [[ "$APPLY_MODE" != "--apply" ]]; then
  echo "[purge] dry-run only. Re-run with --apply to execute deletions."
  exit 0
fi

echo "[purge] disabling non-critical third-party services"
for unit in "${UNITS[@]}"; do
  echo "$SUDO_PASS" | sudo -S systemctl disable --now "$unit" || true
done

echo "[purge] removing service unit files"
echo "$SUDO_PASS" | sudo -S rm -f /etc/systemd/system/display.service /etc/systemd/system/crowsnest.service /etc/systemd/system/mobileraker.service
echo "$SUDO_PASS" | sudo -S systemctl daemon-reload

echo "[purge] removing nginx static site links for removed UIs"
echo "$SUDO_PASS" | sudo -S rm -f /etc/nginx/sites-enabled/fluidd /etc/nginx/sites-enabled/mainsail
echo "$SUDO_PASS" | sudo -S nginx -t
echo "$SUDO_PASS" | sudo -S systemctl reload nginx

echo "[purge] deleting non-critical directories"
for path in "${PATHS[@]}"; do
  rm -rf "$path"
done

echo "[purge] clearing package and temp caches"
echo "$SUDO_PASS" | sudo -S apt-get clean
rm -rf /home/mks/.cache/* || true

echo "[purge] re-validating critical services"
echo "$SUDO_PASS" | sudo -S systemctl restart klipper moonraker omniforge-runtime omniforge-api omniforge-panel
systemctl is-active klipper moonraker omniforge-runtime omniforge-api omniforge-panel

df -h /
ls -la /home/mks | sed -n '1,220p'
echo "[purge] complete"
REMOTE

unset SSHPASS
