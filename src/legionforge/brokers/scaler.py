from __future__ import annotations

from dataclasses import dataclass

from legionforge.brokers.base import ExecutionStage


@dataclass(slots=True)
class ScaleMetrics:
    completed_shadow_cycles: int
    paper_win_rate: float
    paper_max_drawdown: float


class StageScaler:
    """Shadow -> paper -> live promotion logic."""

    def decide_stage(self, metrics: ScaleMetrics, live_enabled: bool) -> ExecutionStage:
        if metrics.completed_shadow_cycles < 50:
            return ExecutionStage.SHADOW
        if metrics.paper_win_rate < 0.55 or metrics.paper_max_drawdown > 0.08:
            return ExecutionStage.PAPER
        if live_enabled:
            return ExecutionStage.LIVE
        return ExecutionStage.PAPER
