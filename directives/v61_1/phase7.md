# v6.1 Phase 7 SOP

## Scope
Validate v6.1 phase 7 artifacts.

## Commands
1. './bin/x "python scripts/v61_phase7_smoke.py"'
2. './bin/x "pytest -q tests/test_v61_phase7.py"'

## Gate
PASS when artifacts/v61_1/phase7/gate.json has status=pass and tests succeed.
