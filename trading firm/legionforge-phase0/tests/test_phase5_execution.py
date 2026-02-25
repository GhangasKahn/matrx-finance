import pytest

from legionforge_phase0.phase5_execution import (
    BrokerExecutionGateway,
    CoinbaseAdvancedAdapter,
    ExecutionEngine,
    ExecutionReceipt,
    FusedSignal,
    IBKRAdapter,
    MarketQuote,
    PaperExecutionEngine,
    SignalFusion,
    SignalPacket,
    TradePlan,
)


class _FakeAdapter:
    def place_order(self, plan: TradePlan, mode: str) -> ExecutionReceipt:
        return ExecutionReceipt(
            order_id="adapter-1",
            venue=plan.venue,
            symbol=plan.symbol,
            status="accepted",
            filled_quantity=plan.quantity,
            timestamp_utc="2026-02-24T00:00:00Z",
            mode=mode,
            broker_order_id="broker-123",
        )

    def get_quote(self, symbol: str) -> MarketQuote:
        return MarketQuote(
            symbol=symbol,
            bid=99.5,
            ask=100.5,
            last=100.0,
            timestamp_utc="2026-02-24T00:00:00Z",
            source="fake-adapter",
        )


def test_signal_fusion_and_execution_roundtrip() -> None:
    fused = SignalFusion().fuse(
        [
            SignalPacket("edgar", "AAPL", "BUY", 0.8, 0.7, 5),
            SignalPacket("fred", "AAPL", "BUY", 0.7, 0.6, 10),
        ]
    )
    plan = ExecutionEngine().build_plan(fused)
    receipt = BrokerExecutionGateway().submit(plan, decision_id="dec-1", decision_evidence=["vault-hit"])
    assert receipt.status == "accepted"
    assert receipt.mode == "dry-run"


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
            ),
            decision_id="d1",
            decision_evidence=["e1"],
        )


def test_gateway_requires_vault_evidence_by_default() -> None:
    gateway = BrokerExecutionGateway()
    with pytest.raises(ValueError):
        gateway.submit(
            TradePlan(
                symbol="AAPL",
                side="BUY",
                quantity=1,
                venue="ibkr",
                max_slippage_bps=10,
                thesis_score=0.5,
            ),
        )


def test_gateway_uses_adapter_in_paper_mode() -> None:
    gateway = BrokerExecutionGateway(
        mode="paper",
        ibkr_adapter=_FakeAdapter(),
        coinbase_adapter=_FakeAdapter(),
    )
    receipt = gateway.submit(
        TradePlan(
            symbol="AAPL",
            side="BUY",
            quantity=2,
            venue="ibkr",
            max_slippage_bps=10,
            thesis_score=0.6,
        ),
        decision_id="d-2",
        decision_evidence=["vault-note"],
    )
    assert receipt.order_id == "adapter-1"
    assert receipt.mode == "paper"


def test_execution_engine_rejects_weak_signal() -> None:
    weak = FusedSignal(symbol="AAPL", score=0.1, side="BUY", supporting_sources=["s1"])
    with pytest.raises(ValueError):
        ExecutionEngine().build_plan(weak)


def test_gateway_defaults_to_paper_and_sandbox_paths() -> None:
    gateway = BrokerExecutionGateway(mode="paper", require_vault_evidence=False)
    ibkr = gateway.adapters["ibkr"]
    coinbase = gateway.adapters["coinbase"]
    assert isinstance(ibkr, IBKRAdapter)
    assert ibkr.paper_account is True
    assert ibkr.port == 7497
    assert isinstance(coinbase, CoinbaseAdvancedAdapter)
    assert coinbase.sandbox is True


def test_paper_lifecycle_simulation_updates_position() -> None:
    gateway = BrokerExecutionGateway(
        mode="paper",
        require_vault_evidence=False,
        simulate_paper_lifecycle=True,
        ibkr_adapter=_FakeAdapter(),
        coinbase_adapter=_FakeAdapter(),
        paper_engine=PaperExecutionEngine(),
    )
    plan = TradePlan(
        symbol="AAPL",
        side="BUY",
        quantity=2.0,
        venue="ibkr",
        max_slippage_bps=10,
        thesis_score=0.8,
    )
    receipt, lifecycle, position, quote = gateway.submit_with_lifecycle(plan)
    assert receipt.status == "filled"
    assert lifecycle is not None
    assert "FILLED" in lifecycle.states
    assert position is not None
    assert position.quantity > 0
    assert quote is not None
