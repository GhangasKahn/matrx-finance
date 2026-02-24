#!/usr/bin/env bash
set -euo pipefail

for i in 0 1 2 3 4 5 6 7 8; do
  python "scripts/v61_phase${i}_smoke.py"
  pytest -q "tests/test_v61_phase${i}.py"
done
