from __future__ import annotations

import json
from pathlib import Path

from legionforge.models.state import RuntimeState


class HUD:
    """Read-only high-level telemetry writer."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def publish(self, state: RuntimeState) -> None:
        redacted = {
            "cycle_id": state.cycle_id,
            "mode": state.mode,
            "proposal_count": len(state.proposals),
            "has_decision": state.selected_decision is not None,
            "decision": state.selected_decision.model_dump() if state.selected_decision else None,
        }
        self.path.write_text(json.dumps(redacted, indent=2), encoding="utf-8")
