from __future__ import annotations

from legionforge.brokers.base import ExecutionStage, OrderIntent
from legionforge.config import Settings
from legionforge.execution.trade_gateway import SpartanExecutionEnvelope, SpartanTradeGateway


def test_crypto_routes_to_coinbase() -> None:
    gateway = SpartanTradeGateway(Settings())
    result = gateway.route(OrderIntent(symbol="BTC-USD", side="BUY", qty=1), ExecutionStage.SHADOW)
    assert result.broker == "coinbase"


def test_gate_blocks_bad_risk() -> None:
    gateway = SpartanTradeGateway(Settings())
    decision = gateway.can_execute(
        SpartanExecutionEnvelope(
            strategy_id="s1",
            attested=True,
            verifier_quorum=True,
            consensus_approvals=5,
            consensus_threshold=4,
            risk_within_bounds=False,
            drawdown=0.12,
            max_drawdown=0.08,
            slippage_bps=15.0,
            max_slippage_bps=8.0,
            liquidity_ok=False,
            exposure_ok=False,
            secrets_sealed=True,
            model_policy_ok=True,
            physical_key_authenticated=False,
            execution_mode="paper",
        ),
        ExecutionStage.PAPER,
    )
    assert not decision.execute
