#!/usr/bin/env bash
set -euo pipefail

for i in 0 1 2 3 4 5 6 7 8; do
  python "scripts/v6_phase${i}_smoke.py"
  pytest -q "tests/test_v6_phase${i}.py"
done
