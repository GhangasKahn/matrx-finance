# Phase 11 SOP — Firmware Stack Foundation (MCU + OS)

## Scope + Acceptance Criteria
- Build deterministic `firmware_mcu` and `firmware_os` layers for motion math, thermal guard, service orchestration, watchdog, and rollback snapshots.
- Add API live-apply endpoint to push optimized profiles to Moonraker.
- Add/extend tests for MCU/OS modules and optimize apply endpoint.
- PASS when all commands below exit code `0`.

## Preconditions
- Python 3.12 available.
- Dependencies installed (`-e .[dev]`).
- `./bin/x` executable.
- Repo root `/Users/carriefetes/Documents/legion`.

## Commands (Neo Execution Only)
1. `./bin/x "pytest -q tests/test_firmware_mcu_stack.py tests/test_firmware_os_stack.py tests/test_dashboard_optimize_api.py tests/test_printer_runtime_stack_daemon.py tests/test_printer_omniforge_optimizer.py"`
2. `./bin/x "python -m compileall -q src scripts dashboard-next && echo ok"`

## Artifacts to Produce
- `src/legionforge/firmware_mcu/*`
- `src/legionforge/firmware_os/*`
- `src/legionforge/dashboard/api.py`
- `dashboard-next/app/optimize/page.tsx`
- `dashboard-next/lib/api.ts`
- `tests/test_firmware_mcu_stack.py`
- `tests/test_firmware_os_stack.py`
- `logs/commands/neo.log`

## Gate
- PASS when:
  - firmware mcu/os tests pass
  - optimize apply endpoint tests pass
  - compile gate passes

## Failure Modes
- Missing dependency or cycles in service graph.
- Watchdog threshold false positives.
- Moonraker command transport failures.
- Frontend type errors from API response changes.

## Ralph Wiggum Loop Fallback
1. Lock endpoint to profile-only mode (skip apply) if Moonraker transport fails.
2. Keep `strict_apply` false and return partial status with full error list.
3. Preserve deterministic unit tests and re-run compile gate before redeploy.
