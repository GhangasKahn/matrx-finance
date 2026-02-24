# Phase 7 SOP

## Scope + Acceptance Criteria
- Implement and validate Phase 7 components.
- All listed artifacts exist on disk.
- Corresponding test file tests/test_phase7.py passes.

## Preconditions
- Python 3.12 available.
- Dependencies installed.
- ./bin/x executable.

## Commands (Neo execution only)
1. './bin/x "pytest -q tests/test_phase7.py"'
2. './bin/x "python scripts/phase7_smoke.py"'
3. './bin/x "ls -la artifacts"'

## Artifacts
- artifacts/phase7/gate.json
- artifacts/tickets/*.json
- logs/commands/neo.log

## Gate
- PASS when tests and smoke script return exit code 0 and gate artifact contains status=pass.

## Failure Modes
- Missing dependency
- Missing artifact path
- Policy verification reject
- Attestation verification reject

## Ralph Wiggum Loop Fallback
- If gate fails:
1. Write failure reason to artifacts/phase7/gate.json.
2. Retry once with reduced scope diagnostics.
3. If still failing, quarantine phase and continue in shadow mode with no live execution.
