#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
#   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
#  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
# | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
# | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
#  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|
#
#  FULL-STACK PRODUCTION DEPLOY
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
REMOTE_CFG_DIR="/home/mks/printer_data/config/omniforge"
REMOTE_EXTRAS_DIR="/home/mks/klipper/klippy/extras"

RUNTIME_UNIT="/etc/systemd/system/omniforge-runtime.service"
API_UNIT="/etc/systemd/system/omniforge-api.service"
PANEL_UNIT="/etc/systemd/system/omniforge-panel.service"

export SSHPASS="$PASSWORD"
SSH_CMD=(sshpass -e ssh -o StrictHostKeyChecking=no -p "$PORT" "${USER_NAME}@${HOST}")
RSYNC_SSH="sshpass -p $PASSWORD ssh -o StrictHostKeyChecking=no -p $PORT"

echo "[full-stack] host=${HOST} user=${USER_NAME}"

echo "[full-stack] install system dependencies"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S apt-get update"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S apt-get install -y python3-venv python3-pip rsync curl"

echo "[full-stack] prepare remote directories"
"${SSH_CMD[@]}" "mkdir -p '$REMOTE_ROOT/src' '$REMOTE_ROOT/scripts' '$REMOTE_ROOT/deployment/printer' '$REMOTE_ROOT/logs' '$REMOTE_ROOT/artifacts/certification' '$REMOTE_ROOT/web' '$REMOTE_CFG_DIR'"

echo "[full-stack] sync source tree"
rsync -az --delete -e "$RSYNC_SSH" \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  "$ROOT_DIR/src/legionforge/" \
  "${USER_NAME}@${HOST}:${REMOTE_ROOT}/src/legionforge/"

echo "[full-stack] sync scripts and deployment assets"
rsync -az -e "$RSYNC_SSH" \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  "$ROOT_DIR/scripts/" \
  "${USER_NAME}@${HOST}:${REMOTE_ROOT}/scripts/"
rsync -az --delete -e "$RSYNC_SSH" \
  "$ROOT_DIR/deployment/printer/" \
  "${USER_NAME}@${HOST}:${REMOTE_ROOT}/deployment/printer/"

echo "[full-stack] deploy web cockpit"
rsync -az --delete -e "$RSYNC_SSH" \
  "$ROOT_DIR/deployment/printer/web/" \
  "${USER_NAME}@${HOST}:${REMOTE_ROOT}/web/"

echo "[full-stack] create and hydrate virtualenv"
"${SSH_CMD[@]}" "python3 -m venv '$REMOTE_ROOT/.venv'"
"${SSH_CMD[@]}" "'$REMOTE_ROOT/.venv/bin/pip' install --upgrade pip setuptools wheel"
"${SSH_CMD[@]}" "'$REMOTE_ROOT/.venv/bin/pip' install -r '$REMOTE_ROOT/deployment/printer/requirements-runtime.txt'"

echo "[full-stack] install klipper extra + macros"
"${SSH_CMD[@]}" "cp '$REMOTE_ROOT/deployment/printer/omniforge_dynamic_input_shaper.py' '$REMOTE_EXTRAS_DIR/omniforge_dynamic_input_shaper.py'"
"${SSH_CMD[@]}" "cp '$REMOTE_ROOT/deployment/printer/omniforge_macros.cfg' '$REMOTE_CFG_DIR/omniforge_macros.cfg'"

echo "[full-stack] wire include in printer.cfg"
"${SSH_CMD[@]}" "python3 -c \"from pathlib import Path; cfg=Path('/home/mks/printer_data/config/printer.cfg'); t=cfg.read_text(encoding='utf-8'); lines=t.splitlines(); rm={'# OmniForge include','[include omniforge/omniforge_macros.cfg]'}; clean=[ln for ln in lines if ln.strip() not in rm]; marker='#*# <---------------------- SAVE_CONFIG ---------------------->'; idx=next((i for i, ln in enumerate(clean) if marker in ln), len(clean)); clean[idx:idx]=['# OmniForge include','[include omniforge/omniforge_macros.cfg]','']; cfg.write_text('\\n'.join(clean).rstrip('\\n')+'\\n', encoding='utf-8'); print('include-wired')\""

echo "[full-stack] install systemd units"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S cp '$REMOTE_ROOT/deployment/printer/omniforge_runtime.service' '$RUNTIME_UNIT'"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S cp '$REMOTE_ROOT/deployment/printer/omniforge_api.service' '$API_UNIT'"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S cp '$REMOTE_ROOT/deployment/printer/omniforge_panel.service' '$PANEL_UNIT'"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S systemctl daemon-reload"

echo "[full-stack] install nginx omniforge site"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S cp '$REMOTE_ROOT/deployment/printer/omniforge_nginx.conf' /etc/nginx/sites-available/omniforge"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S ln -sf /etc/nginx/sites-available/omniforge /etc/nginx/sites-enabled/omniforge"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S rm -f /etc/nginx/sites-enabled/default /etc/nginx/sites-enabled/fluidd /etc/nginx/sites-enabled/mainsail"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S nginx -t"
"${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S systemctl restart nginx"

for svc in klipper omniforge-runtime omniforge-api omniforge-panel; do
  echo "[full-stack] enable+restart ${svc}.service"
  "${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S systemctl enable ${svc}.service"
  "${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S systemctl restart ${svc}.service"
done

echo "[full-stack] health checks"
for svc in klipper omniforge-runtime omniforge-api omniforge-panel; do
  "${SSH_CMD[@]}" "systemctl is-active ${svc}.service"
done
"${SSH_CMD[@]}" "curl -fsS http://127.0.0.1:9001/health"
"${SSH_CMD[@]}" "curl -fsS http://127.0.0.1:9001/screen/feature_catalog > /tmp/omniforge_feature_catalog.json && wc -c /tmp/omniforge_feature_catalog.json"

echo "[full-stack] run production certification"
"${SSH_CMD[@]}" "cd '$REMOTE_ROOT' && PYTHONPATH='$REMOTE_ROOT/src' '$REMOTE_ROOT/.venv/bin/python' '$REMOTE_ROOT/scripts/omniforge_production_certify.py' --host 127.0.0.1 --port 7125 --sample-seconds 20 --sample-interval 2 --output-dir '$REMOTE_ROOT/artifacts/certification' --log-level INFO || true"
"${SSH_CMD[@]}" "ls -lt '$REMOTE_ROOT/artifacts/certification' | head -n 10"

unset SSHPASS
echo "[full-stack] deploy completed"
echo "[full-stack] artifacts: $REMOTE_ROOT/artifacts/certification"
