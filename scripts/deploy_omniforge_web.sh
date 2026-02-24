#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
#   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
#  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
# | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
# | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
#  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|
#
#  WEB CONTROL-PLANE HOT DEPLOY
# =============================================================================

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
REMOTE_WEB_DIR="${REMOTE_ROOT}/web"

export SSHPASS="$PASSWORD"
SSH_CMD=(sshpass -e ssh -o StrictHostKeyChecking=no -p "$PORT" "${USER_NAME}@${HOST}")
RSYNC_SSH="sshpass -p $PASSWORD ssh -o StrictHostKeyChecking=no -p $PORT"

echo "[web-deploy] host=${HOST} user=${USER_NAME}"
"${SSH_CMD[@]}" "mkdir -p '${REMOTE_WEB_DIR}'"

echo "[web-deploy] syncing web assets"
rsync -az --delete -e "$RSYNC_SSH" \
  "${ROOT_DIR}/deployment/printer/web/" \
  "${USER_NAME}@${HOST}:${REMOTE_WEB_DIR}/"

echo "[web-deploy] validating nginx"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S nginx -t"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S systemctl reload nginx"

echo "[web-deploy] smoke checks"
"${SSH_CMD[@]}" "curl -fsS http://127.0.0.1/ | head -n 20"
"${SSH_CMD[@]}" "curl -fsS http://127.0.0.1/api/health"

unset SSHPASS
echo "[web-deploy] complete: http://${HOST}/"
