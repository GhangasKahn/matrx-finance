from __future__ import annotations

from dataclasses import dataclass

from legionforge.brokers.alpaca import AlpacaAdapter
from legionforge.brokers.base import ExecutionStage, OrderIntent, OrderResult
from legionforge.brokers.bybit import BybitAdapter
from legionforge.brokers.coinbase_advanced import CoinbaseAdvancedTradeAdapter
from legionforge.brokers.ibkr import IBKRAdapter
from legionforge.config import Settings
from legionforge.security.sealed_secrets import SealedSecretLoader
from legionforge.v6.phalanx import SpartanAegisPhalanx, SpartanGateInput
from legionforge.warroom.consensus import ConsensusOutcome


@dataclass(slots=True)
class ExecutionDecision:
    execute: bool
    reasons: list[str]
    stage: ExecutionStage


@dataclass(slots=True)
class SpartanExecutionEnvelope:
    strategy_id: str
    attested: bool
    verifier_quorum: bool
    consensus_approvals: int
    consensus_threshold: int
    risk_within_bounds: bool
    drawdown: float
    max_drawdown: float
    slippage_bps: float
    max_slippage_bps: float
    liquidity_ok: bool
    exposure_ok: bool
    secrets_sealed: bool
    model_policy_ok: bool
    physical_key_authenticated: bool
    execution_mode: str


class ConsensusTradeGateway:
    """Backwards-compatible gateway for legacy routes."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.secrets = SealedSecretLoader.load()
        self.alpaca = AlpacaAdapter(
            self.secrets.alpaca_key or settings.alpaca_api_key,
            self.secrets.alpaca_secret or settings.alpaca_api_secret,
        )
        self.ibkr = IBKRAdapter(
            self.secrets.ibkr_host or settings.ibkr_gateway_host,
            self.secrets.ibkr_account_id or settings.ibkr_account_id,
        )
        self.bybit = BybitAdapter(
            self.secrets.bybit_key or settings.bybit_api_key,
            self.secrets.bybit_secret or settings.bybit_api_secret,
        )

    def can_execute(self, consensus: ConsensusOutcome, stage: ExecutionStage) -> ExecutionDecision:
        reasons: list[str] = []
        if consensus.approvals < self.settings.min_consensus:
            reasons.append(f"needs {self.settings.min_consensus} approvals, got {consensus.approvals}")
        if stage == ExecutionStage.LIVE and not self.settings.live_trading:
            reasons.append("live trading disabled")
        return ExecutionDecision(execute=not reasons, reasons=reasons, stage=stage)

    def route(self, venue: str, order: OrderIntent, stage: ExecutionStage) -> OrderResult:
        venue = venue.lower()
        if venue == "alpaca":
            return self.alpaca.place_order(order, stage)
        if venue == "ibkr":
            return self.ibkr.place_order(order, stage)
        if venue == "bybit":
            return self.bybit.place_order(order, stage)
        return OrderResult(False, venue, "", "unknown venue")


class SpartanTradeGateway:
    """v6 execution gateway with IBKR primary + Coinbase failover for crypto."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.secrets = SealedSecretLoader.load()
        self.phalanx = SpartanAegisPhalanx()

        self.ibkr = IBKRAdapter(
            self.secrets.ibkr_host or settings.ibkr_gateway_host,
            self.secrets.ibkr_account_id or settings.ibkr_account_id,
        )
        self.coinbase = CoinbaseAdvancedTradeAdapter(
            self.secrets.coinbase_key or settings.coinbase_api_key,
            self.secrets.coinbase_secret or settings.coinbase_api_secret,
        )

    def can_execute(self, envelope: SpartanExecutionEnvelope, stage: ExecutionStage) -> ExecutionDecision:
        gate = self.phalanx.evaluate(
            SpartanGateInput(
                attested=envelope.attested,
                verifier_quorum=envelope.verifier_quorum,
                consensus_approvals=envelope.consensus_approvals,
                consensus_threshold=envelope.consensus_threshold,
                risk_within_bounds=envelope.risk_within_bounds,
                drawdown=envelope.drawdown,
                max_drawdown=envelope.max_drawdown,
                slippage_bps=envelope.slippage_bps,
                max_slippage_bps=envelope.max_slippage_bps,
                liquidity_ok=envelope.liquidity_ok,
                exposure_ok=envelope.exposure_ok,
                secrets_sealed=envelope.secrets_sealed,
                model_policy_ok=envelope.model_policy_ok,
                physical_key_authenticated=envelope.physical_key_authenticated,
                execution_mode=envelope.execution_mode,
            )
        )

        reasons = [layer.reason for layer in gate.layers if not layer.passed]
        if stage == ExecutionStage.LIVE and not self.settings.live_trading:
            reasons.append("live trading disabled")

        return ExecutionDecision(execute=gate.allow and not reasons, reasons=reasons, stage=stage)

    def route(self, order: OrderIntent, stage: ExecutionStage) -> OrderResult:
        symbol = order.symbol.upper()
        # Crypto routes default to Coinbase Advanced Trade in v6.
        if symbol.endswith("-USD") or symbol.endswith("USD") and "/" not in symbol:
            result = self.coinbase.place_order(order, stage)
            if result.accepted:
                return result
            # Fallback route for NY-constrained failures can still run in paper/shadow via IBKR simulation.
            if stage != ExecutionStage.LIVE:
                return self.ibkr.place_order(order, stage)
            return result

        # Non-crypto defaults to IBKR.
        return self.ibkr.place_order(order, stage)
