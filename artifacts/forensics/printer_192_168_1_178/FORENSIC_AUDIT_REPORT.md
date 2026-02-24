# Zero-Trust Forensic Audit

Target: `192.168.1.178` (`znp-k1`)  
Assessment date (UTC): `2026-02-24`  
Access method: SSH (`root`/`mks`) + Moonraker HTTP API, read-only collection

## Scope

- Network exposure and service posture
- SSH/auth hardening posture
- Moonraker/Fluidd/Mainsail trust and authorization behavior
- Persistence checks (systemd/cron), process and log triage
- Source/config integrity inventory and hashing

## Method

- Executed commands through logged wrapper `./bin/x` (Neo trail)
- Collected remote forensic dump to:
  - `artifacts/forensics/printer_192_168_1_178/remote_collect_output.txt`
- Pulled full printer config tree:
  - `artifacts/forensics/printer_192_168_1_178/config_copy/config/`
- Built integrity manifests:
  - `artifacts/forensics/printer_192_168_1_178/home_mks_source_hashes.txt` (`7880` files)
  - `artifacts/forensics/printer_192_168_1_178/printer_stack_source_hashes.txt` (`2726` files)

## Findings

### 1) Critical — Moonraker trust model permits unauthenticated LAN control path

Evidence:
- `moonraker` reports no login required and trusted session:
  - `artifacts/forensics/printer_192_168_1_178/moonraker_access_info.json`
- API key retrievable directly over HTTP from LAN:
  - `artifacts/forensics/printer_192_168_1_178/moonraker_access_api_key_attempt.json`
- Config explicitly trusts broad private ranges:
  - `artifacts/forensics/printer_192_168_1_178/config_copy/config/moonraker.conf:7`
  - `artifacts/forensics/printer_192_168_1_178/config_copy/config/moonraker.conf:13`
- Full config file download over API from trusted client:
  - `artifacts/forensics/printer_192_168_1_178/moonraker_printercfg_download_head.txt`
  - `artifacts/forensics/printer_192_168_1_178/moonraker_configfile_query.json`

Impact:
- Any actor on your LAN segment can obtain API access material and read operational config/state, then pivot to full printer control via Moonraker endpoints.

### 2) High — SSH allows root + password auth on exposed interface

Evidence:
- Effective policy:
  - `artifacts/forensics/printer_192_168_1_178/sshd_effective_policy.txt:1`
  - `artifacts/forensics/printer_192_168_1_178/sshd_effective_policy.txt:3`
- SSH listener on all interfaces:
  - `artifacts/forensics/printer_192_168_1_178/network_listeners.txt:7`

Impact:
- Password compromise or brute-force opportunities can yield immediate root shell.

### 3) Medium — Multiple admin surfaces open on all interfaces

Evidence:
- Exposed listeners:
  - `artifacts/forensics/printer_192_168_1_178/network_listeners.txt:9` (`80` fluidd)
  - `artifacts/forensics/printer_192_168_1_178/network_listeners.txt:10` (`81` mainsail)
  - `artifacts/forensics/printer_192_168_1_178/network_listeners.txt:11` (`7125` moonraker)

Impact:
- Enlarged attack surface from parallel UI/control planes.

### 4) Low — `crowsnest` service failed (webcam unavailable)

Evidence:
- Service failure:
  - `artifacts/forensics/printer_192_168_1_178/systemd_running_and_failed.txt:33`
- Root cause in logs:
  - `artifacts/forensics/printer_192_168_1_178/remote_collect_output.txt:1965`

Impact:
- Monitoring/streaming degraded, but no direct compromise indicator.

## Clean/No-Indicator Checks

- No unknown SSH source IPs during reviewed period:
  - `artifacts/forensics/printer_192_168_1_178/ssh_auth_event_summary.txt:37`
  - `artifacts/forensics/printer_192_168_1_178/ssh_auth_event_summary.txt:38`
- No world-writable files found under `/home/mks` and `/etc` in this pass:
  - `artifacts/forensics/printer_192_168_1_178/remote_collect_output.txt:2272`
- Update status shows tracked printer-stack repos clean/pristine and not behind:
  - `artifacts/forensics/printer_192_168_1_178/moonraker_update_status.pretty.json:32`
  - `artifacts/forensics/printer_192_168_1_178/moonraker_update_status.pretty.json:38`
  - `artifacts/forensics/printer_192_168_1_178/moonraker_update_status.pretty.json:63`
  - `artifacts/forensics/printer_192_168_1_178/moonraker_update_status.pretty.json:69`

## Priority Remediation

1. Lock down Moonraker auth immediately:
   - Narrow or remove broad `trusted_clients` ranges.
   - Set `force_logins: True` in `[authorization]` (see `moonraker_auth_doc_snippets.txt`).
   - Regenerate API key after policy change.
2. Harden SSH:
   - Disable root login (`PermitRootLogin no`).
   - Disable password auth (`PasswordAuthentication no`) and use keys only.
   - Restrict SSH ingress to trusted admin host(s) via firewall.
3. Reduce exposed services:
   - Bind UI/API to localhost and reverse-proxy with auth, or firewall ports `80/81/7125`.
4. Fix `crowsnest` only after security lockdown:
   - Validate webcam device path and udev visibility (`/dev/video*`).

## Artifact Index

- Full forensic dump: `artifacts/forensics/printer_192_168_1_178/remote_collect_output.txt`
- Collected script: `artifacts/forensics/printer_192_168_1_178/remote_collect.sh`
- Config copy: `artifacts/forensics/printer_192_168_1_178/config_copy/config/`
- Source-like hash manifests:
  - `artifacts/forensics/printer_192_168_1_178/home_mks_source_hashes.txt`
  - `artifacts/forensics/printer_192_168_1_178/printer_stack_source_hashes.txt`
