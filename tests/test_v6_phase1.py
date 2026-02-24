from __future__ import annotations

from legionforge.brokers.base import ExecutionStage, OrderIntent
from legionforge.config import Settings
from legionforge.execution.trade_gateway import SpartanExecutionEnvelope, SpartanTradeGateway


def test_spartan_gateway_route_shadow() -> None:
    settings = Settings(LEGIONFORGE_LIVE_TRADING=False)
    gateway = SpartanTradeGateway(settings)
    order = OrderIntent(symbol="SPY", side="BUY", qty=1)
    result = gateway.route(order, ExecutionStage.SHADOW)
    assert result.broker == "ibkr"


def test_spartan_gateway_can_execute_with_passed_envelope() -> None:
    settings = Settings(LEGIONFORGE_LIVE_TRADING=False)
    gateway = SpartanTradeGateway(settings)
    envelope = SpartanExecutionEnvelope(
        strategy_id="s1",
        attested=True,
        verifier_quorum=True,
        consensus_approvals=5,
        consensus_threshold=4,
        risk_within_bounds=True,
        drawdown=0.03,
        max_drawdown=0.08,
        slippage_bps=3.0,
        max_slippage_bps=10.0,
        liquidity_ok=True,
        exposure_ok=True,
        secrets_sealed=True,
        model_policy_ok=True,
        physical_key_authenticated=False,
        execution_mode="paper",
    )
    decision = gateway.can_execute(envelope, ExecutionStage.PAPER)
    assert decision.execute
