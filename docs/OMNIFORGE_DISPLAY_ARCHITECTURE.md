# OmniForge Display Architecture (Neptune 4 Pro)

## Hardware/Stack Constraints (researched)
- Neptune 4-class touch display is a serially-connected TJC panel, not a native browser UI.
- The community display connector architecture maps touch events and page IDs to Moonraker/Klipper actions.
- Practical production stack needs:
  - transport codec for panel events
  - strict command policy
  - deterministic state model
  - robust action audit trail

## Reference Inputs
- OpenNept4une display connector project:
  - https://github.com/OpenNeptune3D/display_connector
- Display connector internals reviewed:
  - `display.py`
  - `src/communicator.py`
  - `src/tjc.py`
  - `src/mapping.py`
  - `src/response_actions.py`
- OpenNept4une stack reference:
  - https://github.com/OpenNeptune3D/OpenNept4une

## Custom OmniForge Display Stack (from scratch)
- `display.protocol`:
  - event/command domain model for display transport and command intent.
- `display.tjc_transport`:
  - deterministic packet framing for TJC/Nextion event stream.
  - supports touch, coordinate, numeric input, sleep/wake/startup events.
- `display.control_plane`:
  - allowlisted command execution path into Moonraker.
  - manual tune synthesis (speed/flow/fan/temp/z-offset/velocity/accel).
  - action history ring buffer for postmortem and operator accountability.
- `display.panel_profile`:
  - deterministic Neptune 4 Pro page/component touch bindings.
- `display.panel_daemon`:
  - serial touch-event ingestion (`/dev/ttyS1`) through `TJCFrameCodec`.
  - binding resolution to safe control-plane command execution.

## API Surface
- `GET /screen/feature_catalog`
- `POST /screen/cockpit_state`
- `POST /screen/recommend_actions`
- `POST /screen/execute_action`
- `POST /screen/manual_tune`
- `GET /screen/action_history`
- `GET /screen/panel_bindings`

## Services
- `omniforge-api.service`:
  - serves the operator API on port `9001`.
- `omniforge-panel.service`:
  - consumes touchscreen events and executes allowlisted actions.

## UI Surface
- `/display` page:
  - feature catalog
  - mission cockpit scores and phase model
  - recommended action execution deck
  - manual tune deck
  - action history viewer

## Production Hardening Next
- persistent action history (sqlite/redis) with retention policy
- operator RBAC and signed action sessions
- websocket live stream for panel + web dashboard synchronization
- panel daemon using `/dev/ttyS1` with bidirectional state rendering
- camera feed and print anomaly overlays
- out-of-band failsafe action channel for emergency stop policy
