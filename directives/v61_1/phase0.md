# v6.1 Phase 0 SOP

## Scope
Validate v6.1 phase 0 artifacts.

## Commands
1. './bin/x "python scripts/v61_phase0_smoke.py"'
2. './bin/x "pytest -q tests/test_v61_phase0.py"'

## Gate
PASS when artifacts/v61_1/phase0/gate.json has status=pass and tests succeed.
