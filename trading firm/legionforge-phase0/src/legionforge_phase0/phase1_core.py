"""Phase 1: deterministic graph runtime and model routing controls."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Iterable

LOCAL_RUNTIMES = ("ollama", "vllm")
FLAGSHIP_ELITE_ROLES = (
    "Forge Lord",
    "Prestige Council Prime",
    "Spartan Phalanx Marshal",
    "Apothecary Prime",
    "War Room Prime",
)


@dataclass(frozen=True)
class ModelEndpoint:
    """Single model endpoint with runtime and model metadata."""

    endpoint_id: str
    runtime: str
    model: str
    context_window: int
    max_batch_tokens: int
    is_remote: bool = False


@dataclass(frozen=True)
class RoutingDecision:
    """Result of model routing for one agent execution."""

    agent_id: str
    role: str
    endpoint_id: str
    reason: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass
class ModelState:
    """Track active endpoint and failover swaps for zero-downtime operation."""

    active_endpoint: str
    fallback_endpoint: str
    swap_count: int = 0
    history: list[str] = field(default_factory=list)

    def swap(self) -> None:
        self.active_endpoint, self.fallback_endpoint = self.fallback_endpoint, self.active_endpoint
        self.swap_count += 1
        self.history.append(self.active_endpoint)


class ModelRouter:
    """Route tasks to local open-source runtimes with restricted Grok usage."""

    def __init__(
        self,
        endpoints: Iterable[ModelEndpoint],
        flagship_roles: Iterable[str] = FLAGSHIP_ELITE_ROLES,
    ) -> None:
        endpoint_list = list(endpoints)
        endpoint_map = {endpoint.endpoint_id: endpoint for endpoint in endpoint_list}
        if len(endpoint_map) != len(endpoint_list):
            raise ValueError("endpoint ids must be unique")
        self.endpoints = endpoint_map
        self.flagship_roles = set(flagship_roles)
        self._validate_endpoints()

    def _validate_endpoints(self) -> None:
        for endpoint in self.endpoints.values():
            runtime = endpoint.runtime.lower()
            if runtime in LOCAL_RUNTIMES:
                continue
            if runtime == "grok":
                continue
            raise ValueError(f"unsupported runtime {endpoint.runtime}")

    def _endpoint_for_runtime(self, runtime: str) -> ModelEndpoint:
        for endpoint in self.endpoints.values():
            if endpoint.runtime.lower() == runtime.lower():
                return endpoint
        raise KeyError(f"no endpoint registered for runtime={runtime}")

    def route(
        self,
        agent_id: str,
        role: str,
        estimated_tokens: int,
        latency_budget_ms: int,
    ) -> RoutingDecision:
        if role in self.flagship_roles:
            endpoint = self._endpoint_for_runtime("grok")
            return RoutingDecision(
                agent_id=agent_id,
                role=role,
                endpoint_id=endpoint.endpoint_id,
                reason="flagship-elite-route",
            )

        # Prefer vLLM for wider context or strict latency, otherwise use Ollama.
        if estimated_tokens > 4000 or latency_budget_ms < 400:
            endpoint = self._endpoint_for_runtime("vllm")
            reason = "latency-or-context-optimized"
        else:
            endpoint = self._endpoint_for_runtime("ollama")
            reason = "local-economy-route"

        return RoutingDecision(
            agent_id=agent_id,
            role=role,
            endpoint_id=endpoint.endpoint_id,
            reason=reason,
        )


@dataclass(frozen=True)
class GraphState:
    """Core state passed between deterministic graph nodes."""

    symbol: str
    signal_strength: float
    confidence: float
    max_loss_usd: float

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class CoreLangGraphRuntime:
    """Small deterministic substitute for a larger orchestration graph."""

    def ingest(self, state: GraphState) -> GraphState:
        return state

    def score(self, state: GraphState) -> GraphState:
        scored = min(1.0, max(0.0, (state.signal_strength * 0.7) + (state.confidence * 0.3)))
        return GraphState(
            symbol=state.symbol,
            signal_strength=scored,
            confidence=state.confidence,
            max_loss_usd=state.max_loss_usd,
        )

    def risk_gate(self, state: GraphState) -> GraphState:
        bounded_loss = max(0.0, min(state.max_loss_usd, 2500.0))
        return GraphState(
            symbol=state.symbol,
            signal_strength=state.signal_strength,
            confidence=state.confidence,
            max_loss_usd=bounded_loss,
        )

    def execute(self, state: GraphState) -> dict[str, object]:
        approved = state.signal_strength >= 0.6 and state.confidence >= 0.55 and state.max_loss_usd <= 2500.0
        side = "BUY" if state.signal_strength >= 0.5 else "SELL"
        return {
            "approved": approved,
            "symbol": state.symbol,
            "side": side,
            "signal_strength": round(state.signal_strength, 4),
            "confidence": round(state.confidence, 4),
            "max_loss_usd": round(state.max_loss_usd, 2),
        }

    def run(self, state: GraphState) -> dict[str, object]:
        current = self.ingest(state)
        current = self.score(current)
        current = self.risk_gate(current)
        return self.execute(current)
