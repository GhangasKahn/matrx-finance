# Phase 9 SOP — OmniForge Physics Optimizer

## Scope + Acceptance Criteria
- Build an original OmniForge optimization layer for Klipper-based Neptune-class hardware.
- Expose API and dashboard controls for physics-driven parameter synthesis.
- Add deterministic tests validating optimization math and endpoint behavior.
- PASS when all listed tests execute successfully through `./bin/x`.

## Preconditions
- Python 3.12 available.
- Dependencies installed.
- `./bin/x` executable.
- Repo at `/Users/carriefetes/Documents/legion`.

## Commands (Neo Execution Only)
1. `./bin/x "pytest -q tests/test_printer_omniforge_optimizer.py tests/test_dashboard_optimize_api.py"`
2. `./bin/x "python -m compileall -q src/legionforge/printer src/legionforge/dashboard && echo ok"`
3. `./bin/x "cd dashboard-next && npm run build"`

## Artifacts to Produce
- `src/legionforge/printer/omniforge_optimizer.py`
- `src/legionforge/dashboard/api.py` (optimize endpoints)
- `dashboard-next/app/optimize/page.tsx`
- `docs/OMNIFORGE_STACK_MODEL.md`
- Test logs in command output and `logs/commands/neo.log`

## Gate
- PASS when:
  - API returns optimization profile with deterministic numeric outputs.
  - GPR bed mesh endpoint returns sparse plan and full prediction when probe data exists.
  - Tests pass with exit code `0`.

## Failure Modes
- Invalid parameter ranges in optimizer inputs.
- Attestation/capability gate rejects request.
- UI build failure due type mismatch.
- Numerical instability in GPR inputs.

## Ralph Wiggum Loop Fallback
1. Write failing command + error in phase ticket artifact.
2. Reduce scope to backend-only gate (skip frontend build once).
3. If still failing, quarantine endpoint and keep telemetry path unaffected.
