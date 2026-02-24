# v6.1 Phase 6 SOP

## Scope
Validate v6.1 phase 6 artifacts.

## Commands
1. './bin/x "python scripts/v61_phase6_smoke.py"'
2. './bin/x "pytest -q tests/test_v61_phase6.py"'

## Gate
PASS when artifacts/v61_1/phase6/gate.json has status=pass and tests succeed.
