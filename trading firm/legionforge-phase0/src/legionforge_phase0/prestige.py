"""Prestige ledger with deterministic scoring and leaderboard snapshots."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Iterable

from .utils import utc_now_iso

GENESIS_PRESTIGE_GATE = 4000
WEAK_GENERATION_PENALTY = -500


@dataclass(frozen=True)
class PrestigeEvent:
    """Single score mutation event recorded for auditing."""

    agent_id: str
    delta: int
    reason: str
    cycle: int
    timestamp_utc: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, str | int]:
        return asdict(self)


class PrestigeLedger:
    """In-memory ledger intended for Phase 0 simulation and tests."""

    def __init__(self) -> None:
        self._scores: dict[str, int] = {}
        self._events: list[PrestigeEvent] = []

    @property
    def events(self) -> list[PrestigeEvent]:
        return list(self._events)

    def score(self, agent_id: str) -> int:
        return self._scores.get(agent_id, 0)

    def apply(self, event: PrestigeEvent) -> int:
        updated = self.score(event.agent_id) + event.delta
        self._scores[event.agent_id] = updated
        self._events.append(event)
        return updated

    def apply_many(self, events: Iterable[PrestigeEvent]) -> None:
        for event in events:
            self.apply(event)

    def leaderboard(self, limit: int = 10) -> list[tuple[str, int]]:
        rows = sorted(self._scores.items(), key=lambda item: item[1], reverse=True)
        return rows[:limit]

    def snapshot(self, cycle: int) -> dict[str, object]:
        return {
            "cycle": cycle,
            "scores": dict(sorted(self._scores.items())),
            "events": [event.to_dict() for event in self._events],
        }


def should_run_genesis(prestige_score: int) -> bool:
    """Gate for mandatory genesis protocol."""
    return prestige_score > GENESIS_PRESTIGE_GATE
