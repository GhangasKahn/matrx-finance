# v6.1 Phase 5 SOP

## Scope
Validate v6.1 phase 5 artifacts.

## Commands
1. './bin/x "python scripts/v61_phase5_smoke.py"'
2. './bin/x "pytest -q tests/test_v61_phase5.py"'

## Gate
PASS when artifacts/v61_1/phase5/gate.json has status=pass and tests succeed.
