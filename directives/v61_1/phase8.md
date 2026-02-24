# v6.1 Phase 8 SOP

## Scope
Validate v6.1 phase 8 artifacts.

## Commands
1. './bin/x "python scripts/v61_phase8_smoke.py"'
2. './bin/x "pytest -q tests/test_v61_phase8.py"'

## Gate
PASS when artifacts/v61_1/phase8/gate.json has status=pass and tests succeed.
