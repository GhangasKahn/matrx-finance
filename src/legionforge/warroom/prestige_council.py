from __future__ import annotations

from dataclasses import dataclass

from legionforge.v6.prestige import PrestigeCouncilOutcome, PrestigeEngine, PrestigeProfile


@dataclass(slots=True)
class PrestigeCouncilDecision:
    amplified: list[str]
    at_risk: list[str]
    alliance_bonus: dict[str, float]


class PrestigeCouncil:
    """Weekly meritocratic council that amplifies top agents and marks bottom cohort."""

    def __init__(self, engine: PrestigeEngine | None = None) -> None:
        self.engine = engine or PrestigeEngine()

    def convene(self, profiles: list[PrestigeProfile]) -> PrestigeCouncilDecision:
        outcome: PrestigeCouncilOutcome = self.engine.weekly_council(profiles)
        alliance_bonus = {agent_id: 1.15 for agent_id in outcome.amplified}
        return PrestigeCouncilDecision(
            amplified=outcome.amplified,
            at_risk=outcome.at_risk,
            alliance_bonus=alliance_bonus,
        )
