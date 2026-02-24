from __future__ import annotations

from dataclasses import dataclass

from legionforge.models.state import StrategyProposal
from legionforge.v6.phalanx import SpartanGateInput
from legionforge.v6.prestige import PrestigeProfile
from legionforge.warroom.consensus import ConsensusEngine
from legionforge.warroom.prestige_council import PrestigeCouncil
from legionforge.warroom.spartan_phalanx_gate import WarRoomPhalanxGate


@dataclass(slots=True)
class V6DebateOutcome:
    consensus_passed: bool
    phalanx_passed: bool
    approvals: int
    failed_layers: list[str]
    amplified_agents: list[str]
    at_risk_agents: list[str]


class WarRoomDebateV6:
    """War room decision cycle with prestige council and phalanx veto path."""

    def __init__(self, consensus_threshold: int = 4) -> None:
        self.consensus = ConsensusEngine(consensus_threshold)
        self.council = PrestigeCouncil()
        self.phalanx = WarRoomPhalanxGate()

    def decide(
        self,
        proposal: StrategyProposal,
        profiles: list[PrestigeProfile],
        gate_payload: SpartanGateInput,
    ) -> V6DebateOutcome:
        consensus_outcome = self.consensus.tally(proposal)
        council = self.council.convene(profiles)
        phalanx = self.phalanx.vet(gate_payload)

        return V6DebateOutcome(
            consensus_passed=consensus_outcome.passed,
            phalanx_passed=phalanx.allow,
            approvals=consensus_outcome.approvals,
            failed_layers=phalanx.failed_layers,
            amplified_agents=council.amplified,
            at_risk_agents=council.at_risk,
        )
