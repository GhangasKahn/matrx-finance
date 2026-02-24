from __future__ import annotations

import json

from legionforge.dashboard.redaction import redact_payload
from legionforge.dashboard.telemetry_store import TelemetryStore


def test_redaction_filters_internal_keys(tmp_path) -> None:
    payload = {
        "equity_curve": [1.0],
        "position_map": {"SPY": 1},
        "evolution_log": ["x"],
        "internal_notes": "secret",
    }
    redacted = redact_payload(payload)
    assert "internal_notes" not in redacted


def test_telemetry_store_writes_allowed_shape(tmp_path) -> None:
    path = tmp_path / "telemetry.json"
    store = TelemetryStore(path)
    store.write([1.0, 1.2], {"SPY": 1.0}, ["mutation"]) 
    data = json.loads(path.read_text(encoding="utf-8"))
    assert "internal_notes" not in data
    assert "equity_curve" in data
