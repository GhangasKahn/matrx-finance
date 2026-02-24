"""Phase 3: war room controls and Spartan Phalanx 10-layer gating."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class TradeIntent:
    """Proposed trade intent before execution authorization."""

    symbol: str
    venue: str
    side: str
    quantity: float
    expected_edge_bps: float
    strategy_confidence: float
    max_loss_usd: float
    jurisdiction: str
    attested_runtime: bool
    policy_hash: str
    liquidity_score: float


@dataclass(frozen=True)
class GateDecision:
    """Single Phalanx gate decision."""

    layer: str
    passed: bool
    reason: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class PhalanxVerdict:
    """Final gate verdict across all layers."""

    approved: bool
    decisions: list[GateDecision]

    def blocked_layers(self) -> list[str]:
        return [decision.layer for decision in self.decisions if not decision.passed]

    def to_dict(self) -> dict[str, object]:
        return {
            "approved": self.approved,
            "decisions": [decision.to_dict() for decision in self.decisions],
            "blocked_layers": self.blocked_layers(),
        }


class SpartanPhalanx:
    """10-layer gate stack for legal and risk-preserving execution."""

    _ALLOWED_VENUES = {"ibkr", "coinbase"}
    _ALLOWED_JURISDICTIONS = {"US", "NY", "GLOBAL-COMPLIANT"}

    def __init__(self, kill_switch_armed: bool = False) -> None:
        self.kill_switch_armed = kill_switch_armed

    def evaluate(self, intent: TradeIntent) -> PhalanxVerdict:
        decisions = [
            GateDecision("L1-Legal-Symbol", bool(intent.symbol), "symbol must be present"),
            GateDecision("L2-Venue-Allowlist", intent.venue.lower() in self._ALLOWED_VENUES, "venue must be ibkr or coinbase"),
            GateDecision("L3-Jurisdiction", intent.jurisdiction.upper() in self._ALLOWED_JURISDICTIONS, "jurisdiction must be compliant"),
            GateDecision("L4-Attestation", intent.attested_runtime, "runtime must be attested"),
            GateDecision("L5-Policy-Hash", len(intent.policy_hash) >= 16, "policy hash required"),
            GateDecision("L6-Edge-Threshold", intent.expected_edge_bps >= 5.0, "edge must exceed 5 bps"),
            GateDecision("L7-Confidence", intent.strategy_confidence >= 0.60, "confidence must exceed 0.60"),
            GateDecision("L8-Loss-Bound", 0.0 < intent.max_loss_usd <= 2500.0, "max loss must be bounded"),
            GateDecision("L9-Liquidity", intent.liquidity_score >= 0.50, "liquidity score too low"),
            GateDecision("L10-Kill-Switch", not self.kill_switch_armed, "kill switch must be disarmed"),
        ]
        approved = all(decision.passed for decision in decisions)
        return PhalanxVerdict(approved=approved, decisions=decisions)

