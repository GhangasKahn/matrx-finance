import pytest

from legionforge_phase0.phase5_execution import (
    BrokerExecutionGateway,
    ExecutionEngine,
    SignalFusion,
    SignalPacket,
    TradePlan,
)


def test_signal_fusion_and_execution_roundtrip() -> None:
    fused = SignalFusion().fuse(
        [
            SignalPacket("edgar", "AAPL", "BUY", 0.8, 0.7, 5),
            SignalPacket("fred", "AAPL", "BUY", 0.7, 0.6, 10),
        ]
    )
    plan = ExecutionEngine().build_plan(fused)
    receipt = BrokerExecutionGateway().submit(plan)
    assert receipt.status == "accepted"


def test_gateway_rejects_non_allowlisted_broker() -> None:
    gateway = BrokerExecutionGateway()
    with pytest.raises(ValueError):
        gateway.submit(
            TradePlan(
                symbol="AAPL",
                side="BUY",
                quantity=1,
                venue="alpaca",
                max_slippage_bps=10,
                thesis_score=0.5,
            )
        )
