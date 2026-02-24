# OmniForge Production Stack (Neptune 4 Pro)

```text
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|
```

## What This Adds
- A single deploy path: `scripts/deploy_omniforge_full_stack.sh`
- Runtime dependency manifest: `deployment/printer/requirements-runtime.txt`
- Zero-trust production certifier:
  - `src/legionforge/printer/production_certification.py`
  - `scripts/omniforge_production_certify.py`
- Production macro layer with thermal guard and deterministic start/end:
  - `deployment/printer/omniforge_macros.cfg`

## Zero-Trust Certification Gates
The certifier blocks production-ready status unless all gates pass:
- Optimizer quality score and confidence
- Extruder and bed thermal stability
- MCU timing jitter (from telemetry evidence)
- GPR mesh uncertainty and 3-sigma span
- GPR heldout coverage (target 99.7%)
- Dynamic Z compensation magnitude

## Deploy and Validate
1. Run:
```bash
./bin/x "bash scripts/deploy_omniforge_full_stack.sh 192.168.1.178 mks makerbase"
```
2. The deploy script:
- Syncs source/scripts/deployment assets
- Builds/updates `/home/mks/omniforge/.venv`
- Installs runtime dependencies
- Installs and restarts `omniforge-runtime`, `omniforge-api`, `omniforge-panel`
- Installs Klipper macro and extra files
- Wires printer include and restarts `klipper`
- Runs production certification and writes artifacts

## Certification Artifacts
Remote path:
- `/home/mks/omniforge/artifacts/certification/production_certification_<timestamp>.json`
- `/home/mks/omniforge/artifacts/certification/production_certification_<timestamp>.md`

If any gate fails, the report stays as evidence and the printer should remain on conservative profile until recertified.
