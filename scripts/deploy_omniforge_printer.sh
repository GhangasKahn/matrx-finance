#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
#    ____  __  __ _   _ ___ _____ ___  ____   ____ _____
#   / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
#  | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
#  | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
#   \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|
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
ASSET_DIR="$ROOT_DIR/deployment/printer"
REMOTE_CFG_DIR="/home/mks/printer_data/config/omniforge"
REMOTE_EXTRAS_DIR="/home/mks/klipper/klippy/extras"
REMOTE_PRINTER_CFG="/home/mks/printer_data/config/printer.cfg"
REMOTE_MARKER="$REMOTE_CFG_DIR/README_OMNIFORGE.txt"

export SSHPASS="$PASSWORD"
SSH_CMD=(sshpass -e ssh -o StrictHostKeyChecking=no -p "$PORT" "${USER_NAME}@${HOST}")
SCP_CMD=(sshpass -e scp -o StrictHostKeyChecking=no -P "$PORT")

echo "[deploy] ensuring remote directories"
"${SSH_CMD[@]}" "mkdir -p '$REMOTE_CFG_DIR' '$REMOTE_CFG_DIR/archive'"

STAMP="$(date -u +"%Y%m%dT%H%M%SZ")"
echo "[deploy] backup printer.cfg -> printer.cfg.bak_${STAMP}"
"${SSH_CMD[@]}" "cp '$REMOTE_PRINTER_CFG' '$REMOTE_PRINTER_CFG.bak_${STAMP}'"

echo "[deploy] uploading Klipper extra and OmniForge config"
"${SCP_CMD[@]}" \
  "$ASSET_DIR/omniforge_dynamic_input_shaper.py" \
  "${USER_NAME}@${HOST}:${REMOTE_EXTRAS_DIR}/omniforge_dynamic_input_shaper.py"
"${SCP_CMD[@]}" \
  "$ASSET_DIR/omniforge_macros.cfg" \
  "${USER_NAME}@${HOST}:${REMOTE_CFG_DIR}/omniforge_macros.cfg"

TMP_MARKER="$(mktemp)"
cat > "$TMP_MARKER" <<'EOF'
OMNIFORGE PRINTER DEPLOYMENT
============================
This folder is managed from:
/Users/carriefetes/Documents/legion

Artifacts:
- omniforge_macros.cfg
- /home/mks/klipper/klippy/extras/omniforge_dynamic_input_shaper.py
EOF
"${SCP_CMD[@]}" "$TMP_MARKER" "${USER_NAME}@${HOST}:${REMOTE_MARKER}"
rm -f "$TMP_MARKER"

echo "[deploy] wiring include in printer.cfg if missing"
"${SSH_CMD[@]}" "python3 - <<'PY'
from pathlib import Path

cfg = Path('/home/mks/printer_data/config/printer.cfg')
text = cfg.read_text(encoding='utf-8')
lines = text.splitlines()
remove = {'# OmniForge include', '[include omniforge/omniforge_macros.cfg]'}
clean = [line for line in lines if line.strip() not in remove]
marker = '#*# <---------------------- SAVE_CONFIG ---------------------->'
idx = next((i for i, line in enumerate(clean) if marker in line), len(clean))
insert = ['# OmniForge include', '[include omniforge/omniforge_macros.cfg]', '']
clean[idx:idx] = insert
cfg.write_text('\n'.join(clean).rstrip('\n') + '\n', encoding='utf-8')
print('include-wired')
PY"

echo "[deploy] restarting klipper service"
if ! "${SSH_CMD[@]}" "systemctl restart klipper"; then
  echo "[deploy] systemctl restart failed as user; retrying with sudo"
  restarted=0
  for attempt in 1 2 3; do
    if "${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S systemctl restart klipper"; then
      restarted=1
      break
    fi
    echo "[deploy] sudo restart attempt ${attempt} failed; retrying..."
    sleep 1
  done
  if [[ "$restarted" -ne 1 ]]; then
    echo "[deploy] unable to restart klipper after retries" >&2
    exit 1
  fi
fi

echo "[deploy] waiting for klippy log update"
sleep 2
"${SSH_CMD[@]}" "tail -n 120 /home/mks/printer_data/logs/klippy.log | sed -n '1,120p'"
unset SSHPASS

echo "[deploy] deployment complete"
echo "[deploy] verify in Fluidd -> Configuration Files -> omniforge/omniforge_macros.cfg"
