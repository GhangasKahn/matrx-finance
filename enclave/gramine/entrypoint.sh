#!/usr/bin/env bash
set -euo pipefail

if [[ "${LEGIONFORGE_ATTESTATION_REQUIRED:-true}" != "true" ]]; then
  echo "attestation requirement disabled - refusing to start"
  exit 1
fi

exec python -m legionforge.dashboard.api
