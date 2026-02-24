from __future__ import annotations

import json
from pathlib import Path

from legionforge.models.state import RuntimeState, StrategyProposal, TradeDecision
from legionforge.orchestrator.v61_daily_cycle import V61DailyCycle
from legionforge.v61.model_router import RoutedResponse


def test_v61_daily_cycle_generates_artifacts(monkeypatch) -> None:
    project_root = Path.cwd()
    cycle = V61DailyCycle(project_root)

    state = RuntimeState(
        cycle_id="test-cycle-v61",
        mode="shadow",
        proposals=[StrategyProposal(strategy_id="s1", claim="edge", evidence_commands=["echo ok"])],
        selected_decision=TradeDecision(
            symbol="SPY",
            side="BUY",
            size=1.0,
            confidence=0.6,
            strategy_id="s1",
            evidence_hash="hash",
        ),
    )

    monkeypatch.setattr(type(cycle.runtime), "run_cycle", lambda self, max_loops=2: state)
    monkeypatch.setattr(
        cycle.router,
        "route",
        lambda agent_id, prompt, system_prompt, high_stakes: RoutedResponse(
            provider="ollama",
            model="qwen3-70b",
            content="ok",
        ),
    )

    result = cycle.run()
    assert result.daily_update_path.exists()
    payload = json.loads(result.daily_update_path.read_text(encoding="utf-8"))
    assert payload["attested"] is True
