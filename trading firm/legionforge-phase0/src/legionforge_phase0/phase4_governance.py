"""Phase 4: Forge Lord + Prestige Council + Apothecary governance nodes."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .genesis import generate_batch
from .phase2_personality import WarriorProfile
from .phase4_evolution import EvolutionOutcome, PerformanceSnapshot
from .prestige import ApothecaryFlag, GENESIS_PRESTIGE_GATE, PrestigeEvent


@dataclass(frozen=True)
class GovernanceRecord:
    """Per-generator governance audit row."""

    generator_id: str
    attempted_spawn: bool
    accepted_spawn: bool
    culled: bool
    reason: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class GovernanceOutcome:
    """Outcome wrapper including evolution material plus governance audit."""

    evolution: EvolutionOutcome
    records: list[GovernanceRecord]

    def to_dict(self) -> dict[str, object]:
        return {
            "evolution": self.evolution.to_dict(),
            "records": [record.to_dict() for record in self.records],
        }


class ForgeLordNode:
    """Select generators required to run mandatory genesis each cycle."""

    def eligible_generators(self, roster: list[WarriorProfile]) -> list[WarriorProfile]:
        return [warrior for warrior in roster if warrior.prestige > GENESIS_PRESTIGE_GATE]


class PrestigeCouncilNode:
    """Apply objective performance deltas to prestige events."""

    def performance_events(self, snapshots: list[PerformanceSnapshot], cycle: int) -> list[PrestigeEvent]:
        events: list[PrestigeEvent] = []
        for snapshot in snapshots:
            if snapshot.compliance_breaches > 0:
                events.append(
                    PrestigeEvent(
                        agent_id=snapshot.agent_id,
                        delta=-300 * snapshot.compliance_breaches,
                        reason="compliance breach",
                        cycle=cycle,
                    )
                )
            elif snapshot.pnl_usd > 0:
                events.append(
                    PrestigeEvent(
                        agent_id=snapshot.agent_id,
                        delta=min(300, int(snapshot.pnl_usd / 100)),
                        reason="profitable cycle",
                        cycle=cycle,
                    )
                )
            else:
                events.append(
                    PrestigeEvent(
                        agent_id=snapshot.agent_id,
                        delta=-100,
                        reason="unprofitable cycle",
                        cycle=cycle,
                    )
                )
        return events


class ApothecaryNode:
    """Review weak generations and produce flags for culling workflows."""

    def flag(self, generator_id: str, cycle: int, reason: str) -> ApothecaryFlag:
        return ApothecaryFlag(generator_id=generator_id, reason=reason, cycle=cycle)


def run_governed_genesis_cycle(
    roster: list[WarriorProfile],
    performances: list[PerformanceSnapshot],
    cycle: int,
) -> GovernanceOutcome:
    """Run mandatory genesis through Forge Lord, Prestige Council, and Apothecary nodes."""
    forge_lord = ForgeLordNode()
    prestige_council = PrestigeCouncilNode()
    apothecary = ApothecaryNode()

    existing_names = {warrior.name for warrior in roster}
    spawned_agents: list[WarriorProfile] = []
    prestige_events: list[PrestigeEvent] = prestige_council.performance_events(performances, cycle=cycle)
    flags: list[ApothecaryFlag] = []
    culled: list[str] = []
    records: list[GovernanceRecord] = []

    for idx, warrior in enumerate(forge_lord.eligible_generators(roster), start=1):
        generated, penalties = generate_batch(
            generator_id=warrior.agent_id,
            generator_prestige=warrior.prestige,
            count=1,
            cycle=cycle,
            existing_names=existing_names,
            seed=(cycle * 1000) + idx,
        )
        if penalties:
            prestige_events.extend(penalties)
            flags.append(apothecary.flag(warrior.agent_id, cycle, "weak-or-duplicate-agent-generated"))
            culled.append(warrior.agent_id)
            records.append(
                GovernanceRecord(
                    generator_id=warrior.agent_id,
                    attempted_spawn=True,
                    accepted_spawn=False,
                    culled=True,
                    reason="generation failed killer-grade checks",
                )
            )
            continue

        candidate = generated[0]
        child = WarriorProfile(
            agent_id=f"{warrior.agent_id}-g{cycle:03d}",
            name=candidate.name,
            role="Genesis Vanguard",
            specialty=candidate.specialty,
            prestige=max(3900, warrior.prestige - 25),
        )
        spawned_agents.append(child)
        existing_names.add(child.name)
        records.append(
            GovernanceRecord(
                generator_id=warrior.agent_id,
                attempted_spawn=True,
                accepted_spawn=True,
                culled=False,
                reason="generation accepted",
            )
        )

    outcome = EvolutionOutcome(
        spawned_agents=spawned_agents,
        prestige_events=prestige_events,
        apothecary_flags=flags,
        culled_generators=culled,
    )
    return GovernanceOutcome(evolution=outcome, records=records)
