from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class GateLayerResult:
    name: str
    passed: bool
    reason: str


@dataclass(slots=True)
class SpartanGateInput:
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


@dataclass(slots=True)
class SpartanGateDecision:
    allow: bool
    layers: list[GateLayerResult]


class SpartanAegisPhalanx:
    """Ten-layer gatekeeper for every execution request."""

    def evaluate(self, payload: SpartanGateInput) -> SpartanGateDecision:
        layers = [
            GateLayerResult("attestation", payload.attested, "attestation required"),
            GateLayerResult("verifier_quorum", payload.verifier_quorum, "verifier quorum required"),
            GateLayerResult(
                "consensus",
                payload.consensus_approvals >= payload.consensus_threshold,
                f"need {payload.consensus_threshold} approvals",
            ),
            GateLayerResult("risk_budget", payload.risk_within_bounds, "risk budget exceeded"),
            GateLayerResult(
                "drawdown",
                payload.drawdown <= payload.max_drawdown,
                f"drawdown {payload.drawdown:.4f} > {payload.max_drawdown:.4f}",
            ),
            GateLayerResult(
                "slippage",
                payload.slippage_bps <= payload.max_slippage_bps,
                f"slippage {payload.slippage_bps:.2f}bps > {payload.max_slippage_bps:.2f}bps",
            ),
            GateLayerResult("liquidity", payload.liquidity_ok, "liquidity insufficient"),
            GateLayerResult("exposure", payload.exposure_ok, "portfolio exposure invalid"),
            GateLayerResult("sealed_secrets", payload.secrets_sealed, "sealed secret validation failed"),
            GateLayerResult("model_policy", payload.model_policy_ok, "model/policy mismatch"),
        ]

        if payload.execution_mode.lower() == "live":
            layers.append(
                GateLayerResult(
                    "physical_key",
                    payload.physical_key_authenticated,
                    "physical key auth required for live execution",
                )
            )

        allow = all(layer.passed for layer in layers)
        return SpartanGateDecision(allow=allow, layers=layers)
