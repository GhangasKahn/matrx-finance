# OmniForge Forensic Audit — 2026-02-24

## Scope
- Full repository line-by-line scan (text files) with evidence output.
- Source-focused scan for owned code (`src/`, `scripts/`, `dashboard-next/`, `deployment/`).
- External reference scan for upstream OpenNept4une clone.
- Live printer verification on `192.168.1.178` after OmniForge deploy.

## Artifacts
- Full repo scan:
  - `artifacts/audit/forensic_audit_legion_20260224T083359823713Z.json`
  - `artifacts/audit/forensic_audit_legion_20260224T083359823713Z.md`
- Source-only scans:
  - `artifacts/audit/forensic_audit_src_20260224T083400265637Z.json`
  - `artifacts/audit/forensic_audit_scripts_20260224T083400434741Z.json`
  - `artifacts/audit/forensic_audit_dashboard-next_20260224T083401699144Z.json`
  - `artifacts/audit/forensic_audit_deployment_20260224T083401866177Z.json`
- OpenNept4une scan:
  - `artifacts/audit/opennept4une/forensic_audit_OpenNept4une_20260224T083513228516Z.json`

## Findings (Actionable)

1. SSH attack surface observed in printer forensics data (critical operational risk).
   - Evidence:
     - `artifacts/forensics/printer_192_168_1_178/remote_collect_output.txt:2142`
     - `artifacts/forensics/printer_192_168_1_178/remote_collect_output.txt:2145`
     - `artifacts/forensics/printer_192_168_1_178/remote_collect_output.txt:2152`
   - Notes:
     - Repeated invalid-user attempts (`pi`, `ubuntu`, `admin`) and accepted `root` password logins from LAN host `192.168.1.126`.

2. Dynamic execution exists in REPL sandbox (security boundary requires strict trust assumptions).
   - Evidence:
     - `src/legionforge/data/context/repl_sandbox.py:61`
   - Notes:
     - `exec()` is constrained by AST allow-list and stripped builtins, but still deserves explicit runtime guardrails (time/memory/statement limits).

3. Printer runtime config integrity issue found during deployment and fixed.
   - Symptom:
     - Klipper config error: missing `[probe] z_offset`.
   - Root cause:
     - Include insertion near `SAVE_CONFIG` ordering initially interfered with saved probe state handling.
   - Fix:
     - `printer.cfg` now has explicit `z_offset: 1.275` and include wiring before save block.

4. Input shaper command availability mismatch found and fixed.
   - Symptom:
     - `Unknown command: "SET_INPUT_SHAPER"` log spam.
   - Root cause:
     - `[input_shaper]` section not loaded in active config include path.
   - Fix:
     - Added explicit `[input_shaper]` block to `deployment/printer/omniforge_macros.cfg` and redeployed.

## Runtime Status (Post-Fix)
- OmniForge files present on printer:
  - `/home/mks/printer_data/config/omniforge/omniforge_macros.cfg`
  - `/home/mks/klipper/klippy/extras/omniforge_dynamic_input_shaper.py`
- Klipper service status: active.
- `klippy.log` shows:
  - `OMNIFORGE_SHAPER ready`
  - `OMNIFORGE_SHAPER status ...`
  - no current `Unknown command:"SET_INPUT_SHAPER"` after fix.

## New Capability Added
- Physics profile pusher:
  - `scripts/omniforge_push_profile.py`
  - Computes profile via `src/legionforge/printer/omniforge_optimizer.py`
  - Applies live commands via Moonraker API.
  - Writes run snapshots into `artifacts/printer_profiles/`.

## Validation Gates
- `pytest -q tests/test_printer_omniforge_optimizer.py tests/test_dashboard_optimize_api.py` -> pass.
- `python -m compileall -q src scripts` -> pass.
- `dashboard-next` production build -> pass.
