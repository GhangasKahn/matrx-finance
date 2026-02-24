from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class PrestigeLevel(StrEnum):
    RECRUIT = "Recruit"
    WARRIOR = "Warrior"
    SPARTAN = "Spartan"
    LEGEND = "Legend"
    GOD_KING = "God-King"
    ETERNAL = "Eternal"


LEVEL_THRESHOLDS: list[tuple[PrestigeLevel, int]] = [
    (PrestigeLevel.RECRUIT, 0),
    (PrestigeLevel.WARRIOR, 1000),
    (PrestigeLevel.SPARTAN, 2500),
    (PrestigeLevel.LEGEND, 5000),
    (PrestigeLevel.GOD_KING, 7500),
    (PrestigeLevel.ETERNAL, 9000),
]


@dataclass(slots=True)
class PrestigeProfile:
    agent_id: str
    prestige_score: float = 0.0
    edge_contribution: float = 0.0
    breakthrough_count: int = 0
    crucible_survival: float = 1.0
    alliance_points: float = 0.0
    risk_adjusted_profit: float = 0.0

    @property
    def level(self) -> PrestigeLevel:
        current = PrestigeLevel.RECRUIT
        for candidate, threshold in LEVEL_THRESHOLDS:
            if self.prestige_score >= threshold:
                current = candidate
        return current

    @property
    def unlocks(self) -> list[str]:
        score = self.prestige_score
        out = ["base_vote"]
        if score >= 1000:
            out.append("subagent_slots:2")
        if score >= 2500:
            out.append("subagent_slots:5")
            out.append("lora_priority:normal")
        if score >= 5000:
            out.append("mutation_vote:weighted")
            out.append("compute_allocation:boost")
        if score >= 7500:
            out.append("obsidian_authorship")
            out.append("subagent_slots:10")
        if score >= 9000:
            out.append("council_priority")
        return out


@dataclass(slots=True)
class PrestigeDelta:
    edge_contribution: float
    breakthroughs: int
    crucible_survival: float
    alliances: float
    risk_adjusted_profit: float


@dataclass(slots=True)
class PrestigeCouncilOutcome:
    amplified: list[str]
    at_risk: list[str]


class PrestigeEngine:
    """Meritocratic scoring + weekly council selection logic."""

    def score_delta(self, delta: PrestigeDelta) -> float:
        score = 0.0
        score += delta.edge_contribution * 1.6
        score += delta.breakthroughs * 180.0
        score += delta.crucible_survival * 420.0
        score += delta.alliances * 0.8
        score += delta.risk_adjusted_profit * 1100.0
        return score

    def apply(self, profile: PrestigeProfile, delta: PrestigeDelta) -> PrestigeProfile:
        profile.edge_contribution += delta.edge_contribution
        profile.breakthrough_count += max(0, delta.breakthroughs)
        profile.crucible_survival = max(0.0, min(1.0, delta.crucible_survival))
        profile.alliance_points += delta.alliances
        profile.risk_adjusted_profit += delta.risk_adjusted_profit
        profile.prestige_score = max(0.0, min(10_000.0, profile.prestige_score + self.score_delta(delta)))
        return profile

    def weekly_council(self, profiles: list[PrestigeProfile]) -> PrestigeCouncilOutcome:
        if not profiles:
            return PrestigeCouncilOutcome(amplified=[], at_risk=[])

        ranked = sorted(profiles, key=lambda item: item.prestige_score, reverse=True)
        top_n = max(1, int(len(ranked) * 0.10))
        bottom_n = max(1, int(len(ranked) * 0.30))

        amplified = [item.agent_id for item in ranked[:top_n]]
        at_risk = [item.agent_id for item in ranked[-bottom_n:]]
        return PrestigeCouncilOutcome(amplified=amplified, at_risk=at_risk)
