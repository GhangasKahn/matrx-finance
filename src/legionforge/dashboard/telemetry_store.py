from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from legionforge.dashboard.redaction import redact_payload


class TelemetryStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(
        self,
        equity_curve: list[float],
        position_map: dict[str, float],
        evolution_log: list[str],
        daily_update: dict[str, object] | None = None,
        obsidian_export: str | None = None,
    ) -> None:
        payload = {
            "timestamp": datetime.now(UTC).isoformat(),
            "equity_curve": equity_curve,
            "position_map": position_map,
            "evolution_log": evolution_log,
            "daily_update": daily_update or {},
            "obsidian_export": obsidian_export or "",
            "internal_notes": "redacted",
            "prompt_internals": "redacted",
        }
        self.path.write_text(json.dumps(redact_payload(payload), indent=2), encoding="utf-8")
