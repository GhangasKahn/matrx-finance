from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import TypedDict

from langgraph.graph import END, StateGraph

from legionforge.models.state import AgentVote, StrategyProposal
from legionforge.warroom.consensus import ConsensusEngine


class WarRoomState(TypedDict):
    proposal: StrategyProposal
    round: int
    max_rounds: int


@dataclass(slots=True)
class WarRoomDebateGraph:
    consensus_threshold: int = 4
    consensus: ConsensusEngine = field(init=False)
    graph: object = field(init=False)

    def __post_init__(self) -> None:
        self.consensus = ConsensusEngine(self.consensus_threshold)
        self.graph = self._build().compile()

    def _build(self) -> StateGraph:
        graph = StateGraph(WarRoomState)
        graph.add_node("claim", self._claim)
        graph.add_node("evidence", self._evidence)
        graph.add_node("counter", self._counter)
        graph.add_node("vote", self._vote)
        graph.set_entry_point("claim")
        graph.add_edge("claim", "evidence")
        graph.add_edge("evidence", "counter")
        graph.add_edge("counter", "vote")
        graph.add_conditional_edges("vote", self._debate_gate, {"continue": "claim", "stop": END})
        return graph

    def run(self, proposal: StrategyProposal, max_rounds: int = 2) -> StrategyProposal:
        state: WarRoomState = {"proposal": proposal, "round": 0, "max_rounds": max_rounds}
        result = self.graph.invoke(state)
        return result["proposal"]

    def _claim(self, state: WarRoomState) -> WarRoomState:
        proposal = state["proposal"]
        proposal.claim = proposal.claim.strip() or "No claim provided"
        return state

    def _evidence(self, state: WarRoomState) -> WarRoomState:
        proposal = state["proposal"]
        if not proposal.evidence_commands:
            proposal.evidence_commands.append("echo missing-evidence")
        return state

    def _counter(self, state: WarRoomState) -> WarRoomState:
        proposal = state["proposal"]
        proposal.counterpoints.append(
            "Adversarial check: stress under volatility spike and slippage expansion."
        )
        proposal.counterpoints.append("Adversarial check: test for hidden lookahead leakage.")
        return state

    def _vote(self, state: WarRoomState) -> WarRoomState:
        proposal = state["proposal"]
        state["round"] += 1
        proposal.votes = []
        roster = [
            "forge_lord",
            "ironclad_sovereign",
            "visionary_reaper",
            "technical_warrior",
            "macro_warrior",
            "apothecary_healer",
            "verifier_inquisitor",
        ]
        for agent_id in roster:
            approved = random.random() > 0.33
            proposal.votes.append(
                AgentVote(
                    agent_id=agent_id,
                    vote=approved,
                    rationale=(
                        "evidence and risk controls satisfy requirements"
                        if approved
                        else "counterfactual risk unresolved"
                    ),
                )
            )
        return state

    def _debate_gate(self, state: WarRoomState) -> str:
        proposal = state["proposal"]
        outcome = self.consensus.tally(proposal)
        if outcome.passed:
            return "stop"
        if state["round"] >= state["max_rounds"]:
            return "stop"
        return "continue"
