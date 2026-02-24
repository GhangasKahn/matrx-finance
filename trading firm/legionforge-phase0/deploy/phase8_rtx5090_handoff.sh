#!/usr/bin/env bash
set -euo pipefail
rsync -av --delete ./ user@rtx5090:/srv/legionforge-phase0/
ssh user@rtx5090 'cd /srv/legionforge-phase0 && source .venv/bin/activate && legionforge-v66-build --cycle 1'
