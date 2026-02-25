#!/usr/bin/env bash
set -euo pipefail
python3 -m venv .venv
source .venv/bin/activate
pip install -e .[dev,brokers]
if [[ -f requirements.txt ]]; then pip install -r requirements.txt; fi
legionforge-v69-build --cycle 1
