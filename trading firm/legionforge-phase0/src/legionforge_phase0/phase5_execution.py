"""Phase 5: data fusion plus real broker adapter wiring for execution."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
import os
from typing import Any, Protocol


@dataclass(frozen=True)
class SignalPacket:
    """Single normalized signal from internal data or OSINT source."""

    source: str
    symbol: str
    direction: str
    confidence: float
    impact_score: float
    recency_minutes: int


@dataclass(frozen=True)
class FusedSignal:
    """Fused trading signal after weighted scoring."""

    symbol: str
    score: float
    side: str
    supporting_sources: list[str]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class TradePlan:
    """Execution-ready trade plan constrained to allowed brokers."""

    symbol: str
    side: str
    quantity: float
    venue: str
    max_slippage_bps: float
    thesis_score: float
    order_type: str = "MKT"
    time_in_force: str = "DAY"


@dataclass(frozen=True)
class ExecutionReceipt:
    """Immutable record returned by execution gateway."""

    order_id: str
    venue: str
    symbol: str
    status: str
    filled_quantity: float
    timestamp_utc: str
    mode: str
    broker_order_id: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class BrokerAdapter(Protocol):
    """Minimal adapter protocol implemented by each broker connector."""

    def place_order(self, plan: TradePlan, mode: str) -> ExecutionReceipt:
        ...


class IBKRAdapter:
    """IBKR execution adapter with optional ib_insync integration."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 7497,
        client_id: int = 2201,
        paper_account: bool = True,
        client: Any | None = None,
        allow_simulated_fallback: bool = True,
    ) -> None:
        self.host = host
        self.port = port
        self.client_id = client_id
        self.paper_account = paper_account
        self.client = client
        self.allow_simulated_fallback = allow_simulated_fallback

    def _simulated_receipt(self, plan: TradePlan, mode: str, reason: str) -> ExecutionReceipt:
        timestamp = datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        material = f"ibkr|{plan.symbol}|{plan.side}|{plan.quantity:.8f}|{mode}|{reason}|{timestamp}"
        order_id = sha256(material.encode("utf-8")).hexdigest()[:16]
        return ExecutionReceipt(
            order_id=order_id,
            venue="ibkr",
            symbol=plan.symbol,
            status="simulated",
            filled_quantity=plan.quantity,
            timestamp_utc=timestamp,
            mode=mode,
            broker_order_id=f"sim-{order_id}",
        )

    def place_order(self, plan: TradePlan, mode: str) -> ExecutionReceipt:
        if self.client is not None:
            broker_order_id = str(self.client.place_order(plan.symbol, plan.side, plan.quantity, mode=mode))
            timestamp = datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
            return ExecutionReceipt(
                order_id=sha256(f"ibkr|{broker_order_id}|{timestamp}".encode("utf-8")).hexdigest()[:16],
                venue="ibkr",
                symbol=plan.symbol,
                status="accepted",
                filled_quantity=plan.quantity,
                timestamp_utc=timestamp,
                mode=mode,
                broker_order_id=broker_order_id,
            )

        try:
            from ib_insync import IB, MarketOrder, Stock
        except Exception as exc:  # pragma: no cover - covered by fallback path tests.
            if self.allow_simulated_fallback:
                return self._simulated_receipt(plan, mode, reason=f"ib_insync-unavailable:{exc.__class__.__name__}")
            raise RuntimeError("ib_insync not available for IBKR live order execution") from exc

        ib = IB()
        try:
            ib.connect(self.host, self.port, clientId=self.client_id, readonly=False, timeout=6.0)
            contract = Stock(plan.symbol, "SMART", "USD")
            order = MarketOrder(plan.side.upper(), float(plan.quantity), tif=plan.time_in_force)
            trade = ib.placeOrder(contract, order)
            ib.sleep(0.5)
            broker_order_id = str(trade.order.permId or trade.order.orderId)
            status = trade.orderStatus.status.lower() if trade.orderStatus and trade.orderStatus.status else "submitted"
            timestamp = datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
            return ExecutionReceipt(
                order_id=sha256(f"ibkr|{broker_order_id}|{timestamp}".encode("utf-8")).hexdigest()[:16],
                venue="ibkr",
                symbol=plan.symbol,
                status=status,
                filled_quantity=float(trade.orderStatus.filled or 0.0),
                timestamp_utc=timestamp,
                mode=mode,
                broker_order_id=broker_order_id,
            )
        finally:
            if ib.isConnected():
                ib.disconnect()


class CoinbaseAdvancedAdapter:
    """Coinbase Advanced Trade adapter using the official SDK if available."""

    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        sandbox: bool = True,
        client: Any | None = None,
        allow_simulated_fallback: bool = True,
    ) -> None:
        self.api_key = api_key or os.getenv("COINBASE_API_KEY")
        self.api_secret = api_secret or os.getenv("COINBASE_API_SECRET")
        self.sandbox = sandbox
        self.client = client
        self.allow_simulated_fallback = allow_simulated_fallback

    def _simulated_receipt(self, plan: TradePlan, mode: str, reason: str) -> ExecutionReceipt:
        timestamp = datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        material = f"coinbase|{plan.symbol}|{plan.side}|{plan.quantity:.8f}|{mode}|{reason}|{timestamp}"
        order_id = sha256(material.encode("utf-8")).hexdigest()[:16]
        return ExecutionReceipt(
            order_id=order_id,
            venue="coinbase",
            symbol=plan.symbol,
            status="simulated",
            filled_quantity=plan.quantity,
            timestamp_utc=timestamp,
            mode=mode,
            broker_order_id=f"sim-{order_id}",
        )

    def _product_id(self, symbol: str) -> str:
        if "-" in symbol:
            return symbol
        if symbol.endswith("USD"):
            return f"{symbol[:-3]}-USD"
        return f"{symbol}-USD"

    def place_order(self, plan: TradePlan, mode: str) -> ExecutionReceipt:
        if self.client is not None:
            broker_order_id = str(self.client.place_order(plan.symbol, plan.side, plan.quantity, mode=mode))
            timestamp = datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
            return ExecutionReceipt(
                order_id=sha256(f"coinbase|{broker_order_id}|{timestamp}".encode("utf-8")).hexdigest()[:16],
                venue="coinbase",
                symbol=plan.symbol,
                status="accepted",
                filled_quantity=plan.quantity,
                timestamp_utc=timestamp,
                mode=mode,
                broker_order_id=broker_order_id,
            )

        try:
            from coinbase.rest import RESTClient
        except Exception as exc:  # pragma: no cover - covered by fallback path tests.
            if self.allow_simulated_fallback:
                return self._simulated_receipt(plan, mode, reason=f"coinbase-sdk-unavailable:{exc.__class__.__name__}")
            raise RuntimeError("coinbase SDK not available for live order execution") from exc

        if not self.api_key or not self.api_secret:
            if self.allow_simulated_fallback:
                return self._simulated_receipt(plan, mode, reason="missing-coinbase-credentials")
            raise RuntimeError("COINBASE_API_KEY and COINBASE_API_SECRET are required for live mode")

        product_id = self._product_id(plan.symbol)
        init_kwargs = {"api_key": self.api_key, "api_secret": self.api_secret}
        if self.sandbox:
            init_kwargs["is_sandbox"] = True
            init_kwargs["base_url"] = "https://api-public.sandbox.exchange.coinbase.com"
        try:
            client = RESTClient(**init_kwargs)
        except TypeError:
            # Older SDK versions do not expose sandbox kwargs consistently.
            client = RESTClient(api_key=self.api_key, api_secret=self.api_secret)

        if plan.side.upper() == "BUY":
            response = client.market_order_buy(client_order_id=str(sha256(product_id.encode("utf-8")).hexdigest()[:16]), product_id=product_id, quote_size=str(plan.quantity))
        else:
            response = client.market_order_sell(client_order_id=str(sha256((product_id + "-sell").encode("utf-8")).hexdigest()[:16]), product_id=product_id, base_size=str(plan.quantity))

        response_dict = response.to_dict() if hasattr(response, "to_dict") else dict(response)
        broker_order_id = str(response_dict.get("order_id") or response_dict.get("success_response", {}).get("order_id") or "unknown")
        timestamp = datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        return ExecutionReceipt(
            order_id=sha256(f"coinbase|{broker_order_id}|{timestamp}".encode("utf-8")).hexdigest()[:16],
            venue="coinbase",
            symbol=plan.symbol,
            status="accepted",
            filled_quantity=plan.quantity,
            timestamp_utc=timestamp,
            mode=mode,
            broker_order_id=broker_order_id,
        )


class SignalFusion:
    """Fuse multiple signals with deterministic recency weighting."""

    def fuse(self, packets: list[SignalPacket]) -> FusedSignal:
        if not packets:
            raise ValueError("at least one signal packet is required")
        symbol = packets[0].symbol
        weighted_score = 0.0
        total_weight = 0.0
        sources: list[str] = []
        for packet in packets:
            if packet.symbol != symbol:
                raise ValueError("all signal packets must target same symbol")
            age_penalty = 1.0 / (1 + max(0, packet.recency_minutes))
            weight = packet.confidence * age_penalty
            directional = packet.impact_score if packet.direction.upper() == "BUY" else -packet.impact_score
            weighted_score += directional * weight
            total_weight += weight
            sources.append(packet.source)

        normalized = 0.0 if total_weight == 0 else weighted_score / total_weight
        side = "BUY" if normalized >= 0 else "SELL"
        return FusedSignal(
            symbol=symbol,
            score=round(abs(normalized), 4),
            side=side,
            supporting_sources=sources,
        )


class BrokerExecutionGateway:
    """Execution gateway that enforces venue policy and decision-trace discipline."""

    ALLOWED_BROKERS = {"ibkr", "coinbase"}
    ALLOWED_MODES = {"dry-run", "paper", "live"}

    def __init__(
        self,
        mode: str = "dry-run",
        ibkr_adapter: BrokerAdapter | None = None,
        coinbase_adapter: BrokerAdapter | None = None,
        ibkr_paper_port: int = 7497,
        coinbase_sandbox: bool = True,
        require_vault_evidence: bool = True,
    ) -> None:
        normalized_mode = mode.lower()
        if normalized_mode not in self.ALLOWED_MODES:
            raise ValueError(f"unsupported execution mode: {mode}")
        self.mode = normalized_mode
        self.require_vault_evidence = require_vault_evidence
        self.adapters: dict[str, BrokerAdapter] = {
            "ibkr": ibkr_adapter
            or IBKRAdapter(
                host=os.getenv("IBKR_HOST", "127.0.0.1"),
                port=ibkr_paper_port,
                client_id=int(os.getenv("IBKR_CLIENT_ID", "2201")),
                paper_account=(normalized_mode == "paper"),
            ),
            "coinbase": coinbase_adapter or CoinbaseAdvancedAdapter(sandbox=coinbase_sandbox),
        }

    def _dry_run_receipt(self, plan: TradePlan) -> ExecutionReceipt:
        timestamp = datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        material = f"{plan.symbol}|{plan.side}|{plan.quantity:.6f}|{plan.venue}|{self.mode}|{timestamp}"
        order_id = sha256(material.encode("utf-8")).hexdigest()[:16]
        return ExecutionReceipt(
            order_id=order_id,
            venue=plan.venue.lower(),
            symbol=plan.symbol,
            status="accepted",
            filled_quantity=plan.quantity,
            timestamp_utc=timestamp,
            mode=self.mode,
            broker_order_id=f"dry-{order_id}",
        )

    def submit(
        self,
        plan: TradePlan,
        decision_id: str | None = None,
        decision_evidence: list[str] | None = None,
    ) -> ExecutionReceipt:
        venue = plan.venue.lower()
        if venue not in self.ALLOWED_BROKERS:
            raise ValueError(f"unsupported broker venue: {plan.venue}")
        if plan.quantity <= 0:
            raise ValueError("quantity must be positive")
        if self.require_vault_evidence:
            if not decision_id or not decision_evidence:
                raise ValueError("vault evidence is required before submitting execution")

        if self.mode == "dry-run":
            return self._dry_run_receipt(plan)

        adapter = self.adapters[venue]
        return adapter.place_order(plan, mode=self.mode)


class ExecutionEngine:
    """Build and route trade plans from fused signals."""

    def build_plan(self, signal: FusedSignal) -> TradePlan:
        if signal.score < 0.15:
            raise ValueError("signal score below actionable threshold")
        venue = "coinbase" if "-" in signal.symbol or signal.symbol.endswith("USD") else "ibkr"
        quantity = max(1.0, round(signal.score * 10, 2))
        return TradePlan(
            symbol=signal.symbol,
            side=signal.side,
            quantity=quantity,
            venue=venue,
            max_slippage_bps=12.0,
            thesis_score=signal.score,
        )
