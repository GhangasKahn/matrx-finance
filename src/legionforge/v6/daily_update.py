from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path


@dataclass(slots=True)
class DailyAttestedUpdate:
    date: str
    pnl: float
    evolution_highlights: list[str]
    obsidian_export: str
    attested: bool


class DailyUpdatePublisher:
    """Writes high-level observer updates with no internal prompt/model leakage."""

    def __init__(self, out_path: Path) -> None:
        self.out_path = out_path
        self.out_path.parent.mkdir(parents=True, exist_ok=True)

    def publish(self, pnl: float, highlights: list[str], obsidian_export: Path, attested: bool) -> DailyAttestedUpdate:
        update = DailyAttestedUpdate(
            date=datetime.now(UTC).date().isoformat(),
            pnl=pnl,
            evolution_highlights=highlights,
            obsidian_export=str(obsidian_export),
            attested=attested,
        )
        self.out_path.write_text(json.dumps(asdict(update), indent=2), encoding="utf-8")
        return update
