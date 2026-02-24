from __future__ import annotations

from dataclasses import dataclass

from legionforge.agents.tradingagents_bridge import TradingSignal
from legionforge.orchestrator.langgraph_runtime import LangGraphRuntime


@dataclass
class DummyBridge:
    def analyze(self, symbol: str, market_snapshot: dict[str, object]) -> TradingSignal:
        return TradingSignal(symbol=symbol, side="BUY", confidence=0.8, rationale="signal")


def test_langgraph_runtime_cycle() -> None:
    runtime = LangGraphRuntime(bridge=DummyBridge())
    state = runtime.run_cycle(max_loops=1)
    assert state.selected_decision is not None
    assert len(state.proposals) >= 1
