from __future__ import annotations

from legionforge.models.state import StrategyProposal
from legionforge.warroom.consensus import ConsensusEngine
from legionforge.warroom.graph import WarRoomDebateGraph


def test_warroom_debate_and_consensus() -> None:
    proposal = StrategyProposal(strategy_id="s1", claim="edge", evidence_commands=["echo ok"])
    graph = WarRoomDebateGraph(consensus_threshold=1)
    debated = graph.run(proposal, max_rounds=1)
    outcome = ConsensusEngine(threshold=1).tally(debated)
    assert len(debated.votes) == 7
    assert outcome.approvals >= 0
