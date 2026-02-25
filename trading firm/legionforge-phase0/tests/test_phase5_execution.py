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
    PaperLedgerStore,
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
    receipt = BrokerExecutionGateway().submit(
        plan,
        decision_id="dec-1",
        decision_evidence=["vault-hit"],
        decision_dataview_query='LIST FROM "" WHERE contains(file.content, "AAPL")',
    )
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
            decision_dataview_query='LIST FROM "" WHERE contains(file.content, "AAPL")',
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
        decision_dataview_query='LIST FROM "" WHERE contains(file.content, "AAPL")',
    )
    assert receipt.order_id == "adapter-1"
    assert receipt.mode == "paper"


def test_gateway_requires_dataview_query_when_vault_enforced() -> None:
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
            decision_id="d-3",
            decision_evidence=["vault-note"],
            decision_dataview_query="",
        )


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


def test_paper_ledger_store_persists_position(tmp_path) -> None:
    store = PaperLedgerStore(tmp_path / "paper_ledger.db")
    engine = PaperExecutionEngine(store=store)
    plan = TradePlan(
        symbol="AAPL",
        side="BUY",
        quantity=3.0,
        venue="ibkr",
        max_slippage_bps=10,
        thesis_score=0.8,
    )
    quote = MarketQuote(
        symbol="AAPL",
        bid=199.5,
        ask=200.5,
        last=200.0,
        timestamp_utc="2026-02-25T00:00:00Z",
        source="test-quote",
    )
    receipt, lifecycle, position = engine.execute(plan, quote=quote, mode="paper")
    assert receipt.status == "filled"
    assert lifecycle.states[-1] == "SETTLED"
    persisted = store.latest_position("AAPL")
    assert persisted is not None
    assert persisted.quantity == position.quantity
    assert (tmp_path / "paper_ledger.db").exists()
    status = store.store_status()
    assert status["exists"] is True
    assert status["backend"] in {"sqlite3", "sqlcipher"}


def test_gateway_runtime_status_reports_sdk_and_fallback(monkeypatch) -> None:
    monkeypatch.setattr(BrokerExecutionGateway, "_sdk_available_ibkr", staticmethod(lambda: False))
    monkeypatch.setattr(BrokerExecutionGateway, "_sdk_available_coinbase", staticmethod(lambda: True))
    gateway = BrokerExecutionGateway(mode="paper", require_vault_evidence=False)
    status = gateway.runtime_status()
    assert status["ibkr"].sdk_available is False
    assert status["ibkr"].using_simulation is True
    assert status["coinbase"].sdk_available is True
    assert status["coinbase"].paper_mode is True
