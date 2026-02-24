from __future__ import annotations

from legionforge.brokers.base import ExecutionStage
from legionforge.brokers.scaler import ScaleMetrics, StageScaler
from legionforge.config import Settings
from legionforge.execution.trade_gateway import ConsensusTradeGateway
from legionforge.warroom.consensus import ConsensusOutcome


def test_stage_scaler_transitions() -> None:
    scaler = StageScaler()
    assert scaler.decide_stage(ScaleMetrics(10, 0.6, 0.02), live_enabled=True) == ExecutionStage.SHADOW
    assert scaler.decide_stage(ScaleMetrics(80, 0.56, 0.06), live_enabled=False) == ExecutionStage.PAPER


def test_gateway_consensus_guard() -> None:
    settings = Settings(LEGIONFORGE_MIN_CONSENSUS=4)
    gateway = ConsensusTradeGateway(settings)
    decision = gateway.can_execute(ConsensusOutcome(True, approvals=4, rejections=3, threshold=4), ExecutionStage.PAPER)
    assert decision.execute
