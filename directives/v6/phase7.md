# v6 Phase 7 SOP

## Scope
Deliver phase 7 implementation and pass automated gate checks.

## Preconditions
- 	t./bin/x available
- Python dependencies installed
- Attestation test fixtures available for security-sensitive phases

## Commands
1. './bin/x "python scripts/v6_phase7_smoke.py"'
2. './bin/x "pytest -q tests/test_v6_phase7.py"'

## Gate
Pass when smoke artifact exists at artifacts/v6/phase7/gate.json with status=pass and test command exits 0.

## Ralph Wiggum Loop Fallback
1. Capture failure in artifacts/v6/phase7/gate.json with status=fail.
2. Retry one narrowed diagnostic pass.
3. If still failing, quarantine feature and continue shadow mode only.
