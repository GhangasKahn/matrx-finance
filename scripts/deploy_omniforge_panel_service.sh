#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 3 ]]; then
  echo "Usage: $0 <host> <user> <password> [port]" >&2
  exit 1
fi

HOST="$1"
USER_NAME="$2"
PASSWORD="$3"
PORT="${4:-22}"

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
REMOTE_ROOT="/home/mks/omniforge"
REMOTE_SYSTEMD_UNIT="/etc/systemd/system/omniforge-panel.service"

export SSHPASS="$PASSWORD"
SSH_CMD=(sshpass -e ssh -o StrictHostKeyChecking=no -p "$PORT" "${USER_NAME}@${HOST}")
RSYNC_SSH="sshpass -e ssh -o StrictHostKeyChecking=no -p $PORT"

echo "[deploy-panel] preparing remote directories"
"${SSH_CMD[@]}" "mkdir -p '$REMOTE_ROOT/src' '$REMOTE_ROOT/logs' '$REMOTE_ROOT/scripts' '$REMOTE_ROOT/deployment'"

echo "[deploy-panel] syncing src and panel script"
rsync -az --delete -e "$RSYNC_SSH" \
  "$ROOT_DIR/src/legionforge/" \
  "${USER_NAME}@${HOST}:${REMOTE_ROOT}/src/legionforge/"
rsync -az -e "$RSYNC_SSH" \
  "$ROOT_DIR/scripts/omniforge_panel_daemon.py" \
  "${USER_NAME}@${HOST}:${REMOTE_ROOT}/scripts/"
rsync -az -e "$RSYNC_SSH" \
  "$ROOT_DIR/deployment/printer/omniforge_panel.service" \
  "${USER_NAME}@${HOST}:${REMOTE_ROOT}/deployment/"

echo "[deploy-panel] ensuring pyserial in venv"
"${SSH_CMD[@]}" "$REMOTE_ROOT/.venv/bin/pip install pyserial"

echo "[deploy-panel] installing and starting service"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S cp '$REMOTE_ROOT/deployment/omniforge_panel.service' '$REMOTE_SYSTEMD_UNIT'"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S systemctl daemon-reload"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S systemctl enable --now omniforge-panel.service"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S systemctl restart omniforge-panel.service"

echo "[deploy-panel] status"
"${SSH_CMD[@]}" "systemctl is-active omniforge-panel.service" || true
"${SSH_CMD[@]}" "systemctl --no-pager --full status omniforge-panel.service | sed -n '1,80p'" || true

echo "[deploy-panel] logs"
"${SSH_CMD[@]}" "tail -n 80 '$REMOTE_ROOT/logs/panel.out.log' || true"
"${SSH_CMD[@]}" "tail -n 80 '$REMOTE_ROOT/logs/panel.err.log' || true"

unset SSHPASS
echo "[deploy-panel] done"
