#!/usr/bin/env bash
set -euo pipefail

# Generic bootstrap for Hetzner/Oracle free-tier hosts with container runtime.
# Required env: TARGET_HOST TARGET_USER TARGET_PATH

TARGET_HOST="${TARGET_HOST:?missing TARGET_HOST}"
TARGET_USER="${TARGET_USER:?missing TARGET_USER}"
TARGET_PATH="${TARGET_PATH:?missing TARGET_PATH}"

rsync -az --delete ./ "${TARGET_USER}@${TARGET_HOST}:${TARGET_PATH}/"
ssh "${TARGET_USER}@${TARGET_HOST}" "cd ${TARGET_PATH}/compose && docker compose up -d --build"

echo "Remote stack started at ${TARGET_HOST}."
