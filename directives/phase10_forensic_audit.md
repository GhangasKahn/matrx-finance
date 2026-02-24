# Phase 10 SOP — Full Forensic Repo Audit

## Scope + Acceptance Criteria
- Perform a deep line-by-line forensic scan of the project codebase.
- Produce machine-readable and human-readable audit artifacts.
- Surface architecture/risk findings with file and line evidence.
- PASS when audit artifacts are present and commands exit with code 0.

## Preconditions
- Python 3.12 available.
- `./bin/x` executable.
- Repo root `/Users/carriefetes/Documents/legion`.

## Commands (Neo Execution Only)
1. `./bin/x "python scripts/forensic_audit.py --root . --out artifacts/audit"`
2. `./bin/x "pytest -q tests/test_printer_gpr_bed_mesh.py tests/test_printer_dynamic_z_expansion.py tests/test_printer_immutable_state_capture.py tests/test_printer_resonance_control.py tests/test_printer_flow_compensation.py tests/test_printer_telemetry_optimizer.py tests/test_firmware_zero_trust_kernel.py tests/test_printer_omniforge_optimizer.py tests/test_dashboard_optimize_api.py"`
3. `./bin/x "python -m compileall -q src && echo ok"`

## Artifacts to Produce
- `artifacts/audit/forensic_audit_*.json`
- `artifacts/audit/forensic_audit_*.md`
- `logs/commands/neo.log`

## Gate
- PASS when:
  - audit reports are generated
  - test suite passes
  - compile gate passes

## Failure Modes
- Binary/generated folders accidentally scanned and exploding report scope
- False positives from broad regex rules
- Syntax regressions discovered by compile gate

## Ralph Wiggum Loop Fallback
1. Re-run audit with narrowed exclusions for vendor/generated folders.
2. Quarantine noisy low-severity rules and retain high/medium signal.
3. Keep raw JSON artifact for forensic trace even on partial pass.
