# OmniForge Stack Model (Ground-Up)

```text
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|
```

## Source Research Baseline

- OpenNept4une repo inspected at commit `1032f0a` from:
  [OpenNeptune3D/OpenNept4une](https://github.com/OpenNeptune3D/OpenNept4une)
- Key upstream topology:
  - `OpenNept4une.sh` (main installer/orchestrator)
  - `img-config/` (setup scripts, service generation)
  - `printer-confs/` (model config templates)
  - `mcu-firmware/` (firmware payload build artifacts)
  - `dtb/` + `orca-profiles/` + support assets

## OmniForge Ground-Up Topology

| Upstream Pattern | OmniForge Equivalent | Purpose |
|---|---|---|
| `OpenNept4une.sh` monolith | `src/legionforge/firmware/` + `directives/` + `scripts/` | Split orchestration from deterministic execution and policy gates |
| `img-config/` setup scripts | `src/legionforge/execution/` + `scripts/phase*_smoke.py` | Deterministic, auditable execution primitives |
| `printer-confs/` templates | `src/legionforge/printer/` | Physics models, compensation logic, runtime optimization |
| system service install flow | `src/legionforge/dashboard/api.py` + UI in `dashboard-next/` | Zero-trust API + operator control planes |

## Physics-First Modules (Current)

- `src/legionforge/printer/resonance_control.py`
  - Pole-zero resonance model and dynamic input shaper targets.
- `src/legionforge/printer/flow_compensation.py`
  - Non-Newtonian extrusion compensation model.
- `src/legionforge/printer/dynamic_z_expansion.py`
  - Thermal expansion compensation and G-code offset generation.
- `src/legionforge/printer/gpr_bed_mesh.py`
  - Gaussian Process Regression bed topology estimator.
- `src/legionforge/printer/omniforge_optimizer.py`
  - Unified deterministic optimizer for speed/quality/risk profile synthesis.

## Control Plane Extensions (Current)

- `POST /optimize/profile`
  - Inputs: material, nozzle/bed/ambient temperatures, RH, geometry, machine limits.
  - Output: constrained speed/accel profile, shaper frequencies, extrusion factor, dynamic Z offset, generated commands.
- `POST /optimize/bed_mesh_gpr`
  - Outputs deterministic probe plan (10-point sparse option) and optional full 10x10 GPR mesh prediction.

## Non-Wrapper Rule

- OmniForge only uses upstream research for topology references.
- Control logic, math modules, API, tests, and UI are authored in this repo.
- Deterministic evidence is required: if artifacts/tests are missing, the work is treated as incomplete.
