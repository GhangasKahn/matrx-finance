# v6.1 Phase 4 SOP

## Scope
Validate v6.1 phase 4 artifacts.

## Commands
1. './bin/x "python scripts/v61_phase4_smoke.py"'
2. './bin/x "pytest -q tests/test_v61_phase4.py"'

## Gate
PASS when artifacts/v61_1/phase4/gate.json has status=pass and tests succeed.
