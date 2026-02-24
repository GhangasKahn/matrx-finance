from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import TypedDict

from langgraph.graph import END, StateGraph

from legionforge.agents.tradingagents_bridge import TradingAgentsBridge
from legionforge.execution.determinism import stable_hash
from legionforge.models.state import RuntimeState, StrategyProposal, TradeDecision
from legionforge.rl.envs.finrl_adapter import FinRLEnvAdapter, FinRLEnvConfig


class GraphState(TypedDict):
    runtime: RuntimeState


@dataclass(slots=True)
class LangGraphRuntime:
    bridge: TradingAgentsBridge
    env: FinRLEnvAdapter = field(init=False)
    graph: object = field(init=False)

    def __post_init__(self) -> None:
        self.env = FinRLEnvAdapter(FinRLEnvConfig(symbols=["SPY", "QQQ", "BTC-USD"]))
        self.graph = self._build_graph().compile()

    def _build_graph(self) -> StateGraph:
        graph = StateGraph(GraphState)
        graph.add_node("sense", self._sense)
        graph.add_node("propose", self._propose)
        graph.add_node("decide", self._decide)
        graph.add_node("reflect", self._reflect)
        graph.set_entry_point("sense")
        graph.add_edge("sense", "propose")
        graph.add_edge("propose", "decide")
        graph.add_edge("decide", "reflect")
        graph.add_conditional_edges("reflect", self._should_continue, {"continue": "sense", "stop": END})
        return graph

    def run_cycle(self, max_loops: int = 3) -> RuntimeState:
        state = GraphState(
            runtime=RuntimeState(cycle_id=str(uuid.uuid4()), mode="shadow", artifacts={"loop": 0, "max": max_loops})
        )
        result = self.graph.invoke(state)
        return result["runtime"]

    def _sense(self, state: GraphState) -> GraphState:
        runtime = state["runtime"]
        obs = self.env.reset()
        runtime.artifacts["observation_shape"] = list(obs.shape)
        return {"runtime": runtime}

    def _propose(self, state: GraphState) -> GraphState:
        runtime = state["runtime"]
        signal = self.bridge.analyze("SPY", {"volatility": "moderate", "trend": "up"})
        proposal = StrategyProposal(
            strategy_id=f"strategy-{len(runtime.proposals)+1}",
            claim=signal.rationale,
            evidence_commands=["python -m legionforge.main run-directive 'generate evidence'"]
        )
        runtime.proposals.append(proposal)
        return {"runtime": runtime}

    def _decide(self, state: GraphState) -> GraphState:
        runtime = state["runtime"]
        proposal = runtime.proposals[-1]
        payload = {
            "strategy_id": proposal.strategy_id,
            "claim": proposal.claim,
            "proposal_count": len(runtime.proposals),
        }
        runtime.selected_decision = TradeDecision(
            symbol="SPY",
            side="BUY",
            size=1.0,
            confidence=0.55,
            strategy_id=proposal.strategy_id,
            evidence_hash=stable_hash(payload),
        )
        return {"runtime": runtime}

    def _reflect(self, state: GraphState) -> GraphState:
        runtime = state["runtime"]
        runtime.artifacts["loop"] = int(runtime.artifacts.get("loop", 0)) + 1
        runtime.artifacts.setdefault("reflections", []).append(
            {"decision": runtime.selected_decision.model_dump() if runtime.selected_decision else None}
        )
        return {"runtime": runtime}

    def _should_continue(self, state: GraphState) -> str:
        runtime = state["runtime"]
        loop = int(runtime.artifacts.get("loop", 0))
        max_loops = int(runtime.artifacts.get("max", 3))
        return "continue" if loop < max_loops else "stop"
