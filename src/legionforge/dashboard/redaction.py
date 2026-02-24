from __future__ import annotations

from typing import Any


ALLOWED_KEYS = {
    "equity_curve",
    "position_map",
    "evolution_log",
    "status",
    "timestamp",
    "daily_update",
    "obsidian_export",
}


def redact_payload(payload: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in payload.items() if k in ALLOWED_KEYS}
