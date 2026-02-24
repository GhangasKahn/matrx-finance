"""Phase 5: data/OSINT fusion and broker execution gateway."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256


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


@dataclass(frozen=True)
class ExecutionReceipt:
    """Immutable record returned by execution gateway."""

    order_id: str
    venue: str
    symbol: str
    status: str
    filled_quantity: float
    timestamp_utc: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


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
    """Execution gateway that enforces IBKR/Coinbase-only venue policy."""

    ALLOWED_BROKERS = {"ibkr", "coinbase"}

    def submit(self, plan: TradePlan) -> ExecutionReceipt:
        venue = plan.venue.lower()
        if venue not in self.ALLOWED_BROKERS:
            raise ValueError(f"unsupported broker venue: {plan.venue}")
        if plan.quantity <= 0:
            raise ValueError("quantity must be positive")

        timestamp = datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        material = f"{plan.symbol}|{plan.side}|{plan.quantity:.6f}|{venue}|{timestamp}"
        order_id = sha256(material.encode("utf-8")).hexdigest()[:16]
        return ExecutionReceipt(
            order_id=order_id,
            venue=venue,
            symbol=plan.symbol,
            status="accepted",
            filled_quantity=plan.quantity,
            timestamp_utc=timestamp,
        )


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

