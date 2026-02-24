from __future__ import annotations

from legionforge.models.state import AgentVote, StrategyProposal
from legionforge.v6.phalanx import SpartanGateInput
from legionforge.v6.prestige import PrestigeProfile
from legionforge.warroom.v6_debate import WarRoomDebateV6


def test_v6_debate_applies_council_and_phalanx() -> None:
    proposal = StrategyProposal(strategy_id="s1", claim="edge", evidence_commands=["echo ok"])
    proposal.votes = [
        AgentVote(agent_id="a1", vote=True, rationale="ok"),
        AgentVote(agent_id="a2", vote=True, rationale="ok"),
        AgentVote(agent_id="a3", vote=True, rationale="ok"),
        AgentVote(agent_id="a4", vote=True, rationale="ok"),
        AgentVote(agent_id="a5", vote=False, rationale="risk"),
    ]
    gate = SpartanGateInput(
        attested=True,
        verifier_quorum=True,
        consensus_approvals=4,
        consensus_threshold=4,
        risk_within_bounds=True,
        drawdown=0.03,
        max_drawdown=0.08,
        slippage_bps=2.0,
        max_slippage_bps=10.0,
        liquidity_ok=True,
        exposure_ok=True,
        secrets_sealed=True,
        model_policy_ok=True,
        physical_key_authenticated=False,
        execution_mode="paper",
    )
    outcome = WarRoomDebateV6(consensus_threshold=4).decide(
        proposal,
        profiles=[PrestigeProfile(agent_id=f"a{i}", prestige_score=1000 + i * 10) for i in range(15)],
        gate_payload=gate,
    )
    assert outcome.consensus_passed
    assert outcome.phalanx_passed
    assert len(outcome.amplified_agents) >= 1
