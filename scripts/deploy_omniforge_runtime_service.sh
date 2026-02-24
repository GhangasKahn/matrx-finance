#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# OMNIFORGE RUNTIME SERVICE DEPLOY
# Syncs source stack to printer and installs omniforge-runtime systemd service.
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
REMOTE_SYSTEMD_UNIT="/etc/systemd/system/omniforge-runtime.service"

export SSHPASS="$PASSWORD"
SSH_CMD=(sshpass -e ssh -o StrictHostKeyChecking=no -p "$PORT" "${USER_NAME}@${HOST}")
RSYNC_SSH="sshpass -e ssh -o StrictHostKeyChecking=no -p $PORT"

echo "[deploy-runtime] preparing remote directories"
"${SSH_CMD[@]}" "mkdir -p '$REMOTE_ROOT/src' '$REMOTE_ROOT/scripts' '$REMOTE_ROOT/deployment' '$REMOTE_ROOT/logs'"

echo "[deploy-runtime] syncing src/legionforge package"
rsync -az --delete -e "$RSYNC_SSH" \
  "$ROOT_DIR/src/legionforge/" \
  "${USER_NAME}@${HOST}:${REMOTE_ROOT}/src/legionforge/"

echo "[deploy-runtime] syncing runtime entrypoint and service"
rsync -az -e "$RSYNC_SSH" \
  "$ROOT_DIR/scripts/omniforge_runtime_daemon.py" \
  "${USER_NAME}@${HOST}:${REMOTE_ROOT}/scripts/"
rsync -az -e "$RSYNC_SSH" \
  "$ROOT_DIR/deployment/printer/omniforge_runtime.service" \
  "${USER_NAME}@${HOST}:${REMOTE_ROOT}/deployment/"

echo "[deploy-runtime] installing systemd unit"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S cp '$REMOTE_ROOT/deployment/omniforge_runtime.service' '$REMOTE_SYSTEMD_UNIT'"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S systemctl daemon-reload"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S systemctl enable --now omniforge-runtime.service"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S systemctl restart omniforge-runtime.service"

echo "[deploy-runtime] service status"
"${SSH_CMD[@]}" "systemctl is-active omniforge-runtime.service" || true
"${SSH_CMD[@]}" "systemctl --no-pager --full status omniforge-runtime.service | sed -n '1,80p'" || true

echo "[deploy-runtime] recent runtime logs"
"${SSH_CMD[@]}" "tail -n 60 '$REMOTE_ROOT/logs/runtime.out.log' || true"
"${SSH_CMD[@]}" "tail -n 60 '$REMOTE_ROOT/logs/runtime.err.log' || true"

unset SSHPASS
echo "[deploy-runtime] done"
