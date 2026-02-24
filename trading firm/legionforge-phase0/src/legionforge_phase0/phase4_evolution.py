"""Phase 4: hyper-evolution, self-play feedback, and apothecary review."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .genesis import generate_batch
from .phase2_personality import WarriorProfile
from .prestige import (
    ApothecaryFlag,
    GENESIS_PRESTIGE_GATE,
    PrestigeEvent,
    WEAK_GENERATION_PENALTY,
)


@dataclass(frozen=True)
class PerformanceSnapshot:
    """Per-agent results consumed by self-play and prestige updates."""

    agent_id: str
    pnl_usd: float
    compliance_breaches: int
    drawdown_pct: float


@dataclass(frozen=True)
class EvolutionOutcome:
    """Materialized evolution outputs for one cycle."""

    spawned_agents: list[WarriorProfile]
    prestige_events: list[PrestigeEvent]
    apothecary_flags: list[ApothecaryFlag]
    culled_generators: list[str]

    def to_dict(self) -> dict[str, object]:
        return {
            "spawned_agents": [agent.to_dict() for agent in self.spawned_agents],
            "prestige_events": [asdict(event) for event in self.prestige_events],
            "apothecary_flags": [asdict(flag) for flag in self.apothecary_flags],
            "culled_generators": self.culled_generators,
        }


def _performance_event(snapshot: PerformanceSnapshot, cycle: int) -> PrestigeEvent:
    if snapshot.compliance_breaches > 0:
        return PrestigeEvent(
            agent_id=snapshot.agent_id,
            delta=-300 * snapshot.compliance_breaches,
            reason="compliance breach",
            cycle=cycle,
        )
    if snapshot.pnl_usd > 0:
        return PrestigeEvent(
            agent_id=snapshot.agent_id,
            delta=min(300, int(snapshot.pnl_usd / 100)),
            reason="profitable cycle",
            cycle=cycle,
        )
    return PrestigeEvent(
        agent_id=snapshot.agent_id,
        delta=-100,
        reason="unprofitable cycle",
        cycle=cycle,
    )


def run_evolution_cycle(
    roster: list[WarriorProfile],
    performances: list[PerformanceSnapshot],
    cycle: int,
) -> EvolutionOutcome:
    """Mandatory genesis: every warrior with prestige > 4000 spawns each cycle."""
    existing_names = {agent.name for agent in roster}
    spawned_agents: list[WarriorProfile] = []
    prestige_events = [_performance_event(snapshot, cycle) for snapshot in performances]
    flags: list[ApothecaryFlag] = []
    culled: list[str] = []

    for idx, warrior in enumerate(roster, start=1):
        if warrior.prestige <= GENESIS_PRESTIGE_GATE:
            continue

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
            flags.append(
                ApothecaryFlag(
                    generator_id=warrior.agent_id,
                    reason="weak-or-duplicate-agent-generated",
                    cycle=cycle,
                )
            )
            culled.append(warrior.agent_id)
            continue

        candidate = generated[0]
        child = WarriorProfile(
            agent_id=candidate.agent_id,
            name=candidate.name,
            role="Genesis Vanguard",
            specialty=candidate.specialty,
            prestige=max(3900, warrior.prestige - 25),
        )
        spawned_agents.append(child)
        existing_names.add(child.name)

    # Explicit policy hook in case external logic needs to inject penalties.
    if not spawned_agents and any(agent.prestige > GENESIS_PRESTIGE_GATE for agent in roster):
        prestige_events.append(
            PrestigeEvent(
                agent_id="forge-lord",
                delta=WEAK_GENERATION_PENALTY,
                reason="mandatory genesis produced no valid children",
                cycle=cycle,
            )
        )

    return EvolutionOutcome(
        spawned_agents=spawned_agents,
        prestige_events=prestige_events,
        apothecary_flags=flags,
        culled_generators=culled,
    )

