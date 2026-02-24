# Phase 12 SOP — OmniForge Display Stack (Production Track)

## Scope + Acceptance Criteria
- Build a custom display stack for Neptune 4 Pro operator control, monitoring, and tuning.
- Implement zero-trust command execution with allowlist and action audit history.
- Add UI for cockpit state, recommendations, manual tuning, and execution feedback.
- PASS when all commands below exit code `0`.

## Preconditions
- Python 3.12 available.
- Node/npm available for dashboard build.
- Dependencies installed.
- `./bin/x` executable.
- Repo root `/Users/carriefetes/Documents/legion`.

## Commands (Neo Execution Only)
1. `./bin/x "pytest -q tests/test_display_transport.py tests/test_display_control_plane.py tests/test_display_panel_profile.py tests/test_display_panel_daemon.py tests/test_dashboard_optimize_api.py"`
2. `./bin/x "python -m compileall -q src scripts dashboard-next && echo ok"`
3. `./bin/x "cd dashboard-next && npm run build"`

## Artifacts to Produce
- `src/legionforge/display/`
- `src/legionforge/dashboard/api.py`
- `deployment/printer/omniforge_api.service`
- `deployment/printer/omniforge_panel.service`
- `scripts/deploy_omniforge_api_service.sh`
- `scripts/deploy_omniforge_panel_service.sh`
- `dashboard-next/app/display/page.tsx`
- `dashboard-next/lib/api.ts`
- `tests/test_display_transport.py`
- `tests/test_display_control_plane.py`
- `docs/OMNIFORGE_DISPLAY_ARCHITECTURE.md`
- `logs/commands/neo.log`

## Gate
- PASS when:
  - display protocol/control plane tests pass
  - dashboard API tests pass
  - compile gate passes
  - frontend build succeeds

## Failure Modes
- Invalid manual tune ranges causing command rejection.
- UI/API mismatch in request/response schemas.
- Moonraker command failures due unavailable macros.
- Unsupported panel transport behavior under reconnect conditions.

## Ralph Wiggum Loop Fallback
1. Keep allowlist strict; reject unknown commands and return actionable errors.
2. Force `strict_apply=false` for degraded operation and return partial status.
3. Preserve audit history endpoint for all attempted actions, then re-run gates.
