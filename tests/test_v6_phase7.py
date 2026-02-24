from __future__ import annotations

import json

from legionforge.dashboard.telemetry_store import TelemetryStore


def test_telemetry_store_v6_fields(tmp_path) -> None:
    path = tmp_path / "telemetry.json"
    store = TelemetryStore(path)
    store.write(
        [1.0, 1.1],
        {"SPY": 2.0},
        ["evolved"],
        daily_update={"pnl": 1.2},
        obsidian_export="/tmp/vault.zip",
    )
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["daily_update"]["pnl"] == 1.2
    assert payload["obsidian_export"] == "/tmp/vault.zip"
