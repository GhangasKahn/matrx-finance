# v6.1 Phase 1 SOP

## Scope
Validate v6.1 phase 1 artifacts.

## Commands
1. './bin/x "python scripts/v61_phase1_smoke.py"'
2. './bin/x "pytest -q tests/test_v61_phase1.py"'

## Gate
PASS when artifacts/v61_1/phase1/gate.json has status=pass and tests succeed.
