from __future__ import annotations

import json
from pathlib import Path

from legionforge.v6.daily_update import DailyUpdatePublisher


def test_daily_update_written(tmp_path: Path) -> None:
    out = tmp_path / "daily.json"
    publisher = DailyUpdatePublisher(out)
    publisher.publish(
        pnl=2.7,
        highlights=["war room pass"],
        obsidian_export=Path("/tmp/vault.zip"),
        attested=True,
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["attested"] is True
    assert "evolution_highlights" in payload
