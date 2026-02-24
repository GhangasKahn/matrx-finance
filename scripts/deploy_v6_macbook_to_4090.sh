#!/usr/bin/env bash
set -euo pipefail

# Deploy package + artifacts from local MacBook workspace to remote RTX 4090 rig.
# Required env: LEGIONFORGE_REMOTE_HOST, LEGIONFORGE_REMOTE_USER, LEGIONFORGE_REMOTE_PATH

REMOTE_HOST="${LEGIONFORGE_REMOTE_HOST:?missing LEGIONFORGE_REMOTE_HOST}"
REMOTE_USER="${LEGIONFORGE_REMOTE_USER:?missing LEGIONFORGE_REMOTE_USER}"
REMOTE_PATH="${LEGIONFORGE_REMOTE_PATH:?missing LEGIONFORGE_REMOTE_PATH}"

ARCHIVE="legionforge-v6-$(date +%Y%m%dT%H%M%S).tar.gz"

echo "Packing workspace..."
tar czf "$ARCHIVE" \
  src \
  tests \
  enclave \
  compose \
  docker \
  k8s \
  docs \
  directives \
  scripts \
  pyproject.toml \
  requirements.txt \
  README.md

echo "Uploading archive..."
scp "$ARCHIVE" "${REMOTE_USER}@${REMOTE_HOST}:${REMOTE_PATH}/"

echo "Remote extract and bootstrap..."
ssh "${REMOTE_USER}@${REMOTE_HOST}" "cd ${REMOTE_PATH} && tar xzf ${ARCHIVE} && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"

echo "Deployment package transferred."
