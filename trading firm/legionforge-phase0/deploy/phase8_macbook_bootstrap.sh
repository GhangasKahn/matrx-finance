#!/usr/bin/env bash
set -euo pipefail
python3 -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
legionforge-v67-build --cycle 1
