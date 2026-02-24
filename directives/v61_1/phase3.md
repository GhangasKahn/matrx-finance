# v6.1 Phase 3 SOP

## Scope
Validate v6.1 phase 3 artifacts.

## Commands
1. './bin/x "python scripts/v61_phase3_smoke.py"'
2. './bin/x "pytest -q tests/test_v61_phase3.py"'

## Gate
PASS when artifacts/v61_1/phase3/gate.json has status=pass and tests succeed.
