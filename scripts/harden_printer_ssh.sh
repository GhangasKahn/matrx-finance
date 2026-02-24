#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# OMNIFORGE SSH HARDENING (SAFE MODE)
# - Disables root SSH login
# - Restricts SSH users to mks
# - Preserves password auth by default to avoid lockout
# =============================================================================

if [[ $# -lt 3 ]]; then
  echo "Usage: $0 <host> <user> <password> [port] [--apply]" >&2
  exit 1
fi

HOST="$1"
USER_NAME="$2"
PASSWORD="$3"
PORT="${4:-22}"
APPLY_FLAG="${5:-}"

export SSHPASS="$PASSWORD"
SSH_CMD=(sshpass -e ssh -o StrictHostKeyChecking=no -p "$PORT" "${USER_NAME}@${HOST}")

if [[ "$APPLY_FLAG" != "--apply" ]]; then
  echo "[plan] dry-run only. Use --apply to enforce."
fi

echo "[check] current ssh auth lines"
"${SSH_CMD[@]}" "grep -nE '^(PermitRootLogin|PasswordAuthentication|PubkeyAuthentication|AllowUsers|MaxAuthTries)' /etc/ssh/sshd_config || true"

if [[ "$APPLY_FLAG" == "--apply" ]]; then
  echo "[apply] patching /etc/ssh/sshd_config"
  "${SSH_CMD[@]}" "echo '$PASSWORD' | sudo -S bash -c '
set -e
cfg=/etc/ssh/sshd_config
cp \"\$cfg\" \"\$cfg.bak_$(date -u +%Y%m%dT%H%M%SZ)\"
sed -i \"s/^#\\?PermitRootLogin.*/PermitRootLogin no/\" \"\$cfg\" || true
sed -i \"s/^#\\?PasswordAuthentication.*/PasswordAuthentication yes/\" \"\$cfg\" || true
sed -i \"s/^#\\?PubkeyAuthentication.*/PubkeyAuthentication yes/\" \"\$cfg\" || true
if ! grep -q \"^PermitRootLogin\" \"\$cfg\"; then echo \"PermitRootLogin no\" >> \"\$cfg\"; fi
if ! grep -q \"^PasswordAuthentication\" \"\$cfg\"; then echo \"PasswordAuthentication yes\" >> \"\$cfg\"; fi
if ! grep -q \"^PubkeyAuthentication\" \"\$cfg\"; then echo \"PubkeyAuthentication yes\" >> \"\$cfg\"; fi
if grep -q \"^AllowUsers\" \"\$cfg\"; then
  sed -i \"s/^AllowUsers.*/AllowUsers mks/\" \"\$cfg\"
else
  echo \"AllowUsers mks\" >> \"\$cfg\"
fi
if grep -q \"^MaxAuthTries\" \"\$cfg\"; then
  sed -i \"s/^MaxAuthTries.*/MaxAuthTries 3/\" \"\$cfg\"
else
  echo \"MaxAuthTries 3\" >> \"\$cfg\"
fi
sshd -t
systemctl restart ssh
'"
  echo "[apply] complete"
fi

echo "[result] effective ssh auth lines"
"${SSH_CMD[@]}" "grep -nE '^(PermitRootLogin|PasswordAuthentication|PubkeyAuthentication|AllowUsers|MaxAuthTries)' /etc/ssh/sshd_config || true"
unset SSHPASS
