# v6.1 Phase 2 SOP

## Scope
Validate v6.1 phase 2 artifacts.

## Commands
1. './bin/x "python scripts/v61_phase2_smoke.py"'
2. './bin/x "pytest -q tests/test_v61_phase2.py"'

## Gate
PASS when artifacts/v61_1/phase2/gate.json has status=pass and tests succeed.
