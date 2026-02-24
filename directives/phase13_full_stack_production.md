# Phase 13 SOP — OmniForge Full-Stack Production Build

## Scope + Acceptance Criteria
- Build and deploy a single-command production stack for Neptune 4 Pro.
- Enforce zero-trust certification gates before declaring production readiness.
- Ship deterministic artifacts (JSON + Markdown certification report).
- PASS when all commands below exit code `0` (or documented expected non-zero for failed certification).

## Preconditions
- Repo root: `/Users/carriefetes/Documents/legion`.
- `./bin/x` executable and command logging enabled.
- Network reachability to printer host.
- SSH credentials with sudo rights.

## Commands (Neo Execution Only)
1. `./bin/x "pytest -q tests/test_printer_omniforge_optimizer.py tests/test_printer_production_certification.py tests/test_printer_runtime_stack_daemon.py"`
2. `./bin/x "python -m compileall -q src scripts && echo ok"`
3. `./bin/x "bash scripts/deploy_omniforge_full_stack.sh 192.168.1.178 mks makerbase"`
4. `./bin/x "sshpass -p makerbase ssh -o StrictHostKeyChecking=no mks@192.168.1.178 'curl -fsS http://127.0.0.1:9001/health'"`

## Artifacts to Produce
- `src/legionforge/printer/production_certification.py`
- `scripts/omniforge_production_certify.py`
- `scripts/deploy_omniforge_full_stack.sh`
- `deployment/printer/requirements-runtime.txt`
- `deployment/printer/omniforge_macros.cfg`
- `deployment/printer/omniforge_runtime.service`
- `artifacts/certification/` (remote under `/home/mks/omniforge/artifacts/certification`)
- `logs/commands/neo.log`

## Gate
- PASS when:
  - Unit tests pass.
  - Compile gate passes.
  - Runtime/API/panel services are active.
  - Certification artifacts are generated.

## Failure Modes
- Printer has no valid `bed_mesh` matrix yet -> mesh confidence gates fail by design.
- Telemetry evidence missing from `klippy.log` -> thermal/mcu gates fail by design.
- Missing venv/system packages -> services fail to start.
- Macro include not wired in `printer.cfg`.

## Ralph Wiggum Loop Fallback
1. If certification fails, do not claim production-ready; preserve failed report as evidence.
2. Run `OMNIFORGE_ZERO_TRUST_AUDIT`, recalibrate mesh/thermal, and rerun certification.
3. Apply only conservative profile (`OMNIFORGE_PROFILE_QUALITY`) until all gates pass.
