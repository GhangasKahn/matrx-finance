"""Phase 1: Apple Silicon M1 8GB optimization profile and runtime throttle guard."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import resource
import sys
from typing import Any

from .phase1_core import ModelEndpoint


TERMINAL_GOAL = (
    "MAKE AS MUCH LEGAL MONEY AS POSSIBLE to fund cancer treatment for Kyle's mom, "
    "erase family debt, and build generational wealth while time is limited."
)


@dataclass(frozen=True)
class LocalModelPlan:
    """Model selection contract for local non-flagship agents."""

    endpoint_id: str
    runtime: str
    model: str
    params_b: int
    quantization: str
    max_context: int
    max_batch_tokens: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class M1EightGBProfile:
    """Runtime tuning profile for 8GB unified-memory Apple Silicon hosts."""

    accelerator: str
    unified_memory_budget_gb: float
    throttle_threshold_gb: float
    continuous_batching: bool
    memory_pinning: bool
    dynamic_layer_offload: bool
    base_batch_tokens: int
    min_batch_tokens: int
    local_models: tuple[LocalModelPlan, ...]
    flagship_grok_model: str
    flagship_role_limit: int
    paper_mode_default: str
    coinbase_sandbox: bool
    ibkr_paper_port: int
    upgrade_profile: str

    def to_dict(self) -> dict[str, object]:
        return {
            "accelerator": self.accelerator,
            "unified_memory_budget_gb": self.unified_memory_budget_gb,
            "throttle_threshold_gb": self.throttle_threshold_gb,
            "continuous_batching": self.continuous_batching,
            "memory_pinning": self.memory_pinning,
            "dynamic_layer_offload": self.dynamic_layer_offload,
            "base_batch_tokens": self.base_batch_tokens,
            "min_batch_tokens": self.min_batch_tokens,
            "local_models": [model.to_dict() for model in self.local_models],
            "flagship_grok_model": self.flagship_grok_model,
            "flagship_role_limit": self.flagship_role_limit,
            "paper_mode_default": self.paper_mode_default,
            "coinbase_sandbox": self.coinbase_sandbox,
            "ibkr_paper_port": self.ibkr_paper_port,
            "upgrade_profile": self.upgrade_profile,
        }


@dataclass(frozen=True)
class MemorySample:
    """Single memory telemetry sample used by the auto-throttle guard."""

    usage_gb: float
    threshold_gb: float
    budget_gb: float

    def to_dict(self) -> dict[str, float]:
        return asdict(self)


@dataclass(frozen=True)
class ThrottleDecision:
    """Action returned by the guard when memory pressure rises."""

    throttled: bool
    target_batch_tokens: int
    cpu_offload_ratio: float
    reason: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def default_m1_8gb_profile() -> M1EightGBProfile:
    """Return default M1 profile constrained to quantized 7B-13B model classes."""
    local_models = (
        LocalModelPlan(
            endpoint_id="local-ollama",
            runtime="ollama",
            model="llama3.1:8b-instruct-q4_K_M",
            params_b=8,
            quantization="q4_k_m",
            max_context=8192,
            max_batch_tokens=2048,
        ),
        LocalModelPlan(
            endpoint_id="local-vllm",
            runtime="vllm",
            model="qwen2.5:13b-instruct-q3_K_M",
            params_b=13,
            quantization="q3_k_m",
            max_context=16384,
            max_batch_tokens=3072,
        ),
    )
    return M1EightGBProfile(
        accelerator="mlx",
        unified_memory_budget_gb=8.0,
        throttle_threshold_gb=7.5,
        continuous_batching=True,
        memory_pinning=True,
        dynamic_layer_offload=True,
        base_batch_tokens=2048,
        min_batch_tokens=256,
        local_models=local_models,
        flagship_grok_model="grok-4.20",
        flagship_role_limit=5,
        paper_mode_default="paper",
        coinbase_sandbox=True,
        ibkr_paper_port=7497,
        upgrade_profile="rtx5090",
    )


def validate_m1_8gb_profile(profile: M1EightGBProfile) -> tuple[bool, list[str]]:
    """Validate the profile against v6.6 constraints."""
    findings: list[str] = []

    if profile.accelerator.lower() != "mlx":
        findings.append("accelerator must be MLX for Apple Silicon")
    if profile.unified_memory_budget_gb > 8.5:
        findings.append("memory budget must stay within 8GB class host envelope")
    if profile.throttle_threshold_gb >= profile.unified_memory_budget_gb:
        findings.append("throttle_threshold_gb must be lower than memory budget")
    if profile.throttle_threshold_gb < 7.0:
        findings.append("throttle_threshold_gb must protect headroom near 7.5GB")
    if not profile.continuous_batching:
        findings.append("continuous_batching must be enabled")
    if not profile.memory_pinning:
        findings.append("memory_pinning must be enabled")
    if not profile.dynamic_layer_offload:
        findings.append("dynamic_layer_offload must be enabled")
    if profile.flagship_role_limit != 5:
        findings.append("flagship_role_limit must remain five")
    if profile.paper_mode_default != "paper":
        findings.append("paper_mode_default must be 'paper'")

    supported_quantizations = {"q3_k_m", "q4_k_m"}
    for model in profile.local_models:
        if model.runtime.lower() not in {"ollama", "vllm"}:
            findings.append(f"unsupported local runtime: {model.runtime}")
        if model.params_b < 7 or model.params_b > 13:
            findings.append(f"model params must stay in 7B-13B band: {model.model}")
        if model.quantization.lower() not in supported_quantizations:
            findings.append(f"unsupported quantization for 8GB mode: {model.quantization}")
        if model.max_batch_tokens > 4096:
            findings.append(f"batch size too large for 8GB profile: {model.model}")

    return (len(findings) == 0, findings)


def profile_endpoints(profile: M1EightGBProfile) -> list[ModelEndpoint]:
    """Build router endpoints from a validated M1 profile."""
    endpoints = [
        ModelEndpoint(
            endpoint_id=model.endpoint_id,
            runtime=model.runtime,
            model=model.model,
            context_window=model.max_context,
            max_batch_tokens=model.max_batch_tokens,
        )
        for model in profile.local_models
    ]
    endpoints.append(
        ModelEndpoint(
            endpoint_id="remote-grok",
            runtime="grok",
            model=profile.flagship_grok_model,
            context_window=128000,
            max_batch_tokens=16000,
            is_remote=True,
        )
    )
    return endpoints


def _coerce_ru_maxrss_to_gb(raw: int) -> float:
    # macOS reports bytes; Linux reports kilobytes.
    if sys.platform == "darwin":
        return raw / (1024**3)
    return raw / (1024**2)


def sample_memory_gb(override_usage_gb: float | None = None) -> float:
    """Read memory usage in GB, with optional deterministic override for tests."""
    if override_usage_gb is not None:
        return round(max(0.0, override_usage_gb), 4)

    env_override = os.getenv("LEGIONFORGE_RAM_GB_OVERRIDE")
    if env_override:
        try:
            return round(max(0.0, float(env_override)), 4)
        except ValueError:
            pass

    try:
        import psutil

        process = psutil.Process(os.getpid())
        return round(max(0.0, process.memory_info().rss / (1024**3)), 4)
    except Exception:
        pass

    usage = _coerce_ru_maxrss_to_gb(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return round(max(0.0, usage), 4)


def build_memory_sample(profile: M1EightGBProfile, override_usage_gb: float | None = None) -> MemorySample:
    """Create a memory sample object for telemetry and policy checks."""
    usage = sample_memory_gb(override_usage_gb=override_usage_gb)
    return MemorySample(
        usage_gb=usage,
        threshold_gb=profile.throttle_threshold_gb,
        budget_gb=profile.unified_memory_budget_gb,
    )


def evaluate_autothrottle(profile: M1EightGBProfile, sample: MemorySample) -> ThrottleDecision:
    """Scale batching and offload pressure as usage approaches the memory ceiling."""
    if sample.usage_gb < profile.throttle_threshold_gb:
        return ThrottleDecision(
            throttled=False,
            target_batch_tokens=profile.base_batch_tokens,
            cpu_offload_ratio=0.25,
            reason="memory within budget",
        )

    span = max(0.01, profile.unified_memory_budget_gb - profile.throttle_threshold_gb)
    severity = min(1.0, max(0.0, (sample.usage_gb - profile.throttle_threshold_gb) / span))

    target_batch = int(round(profile.base_batch_tokens * (1.0 - (0.75 * severity))))
    target_batch = max(profile.min_batch_tokens, target_batch)

    offload_ratio = round(0.35 + (0.55 * severity), 2)
    reason = f"memory pressure {sample.usage_gb:.2f}GB near {profile.unified_memory_budget_gb:.2f}GB budget"

    return ThrottleDecision(
        throttled=True,
        target_batch_tokens=target_batch,
        cpu_offload_ratio=offload_ratio,
        reason=reason,
    )


def write_m1_profile(path: Path, profile: M1EightGBProfile, validation: tuple[bool, list[str]]) -> Path:
    """Materialize profile and validation report for phase artifacts."""
    ok, findings = validation
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "profile": profile.to_dict(),
        "valid": ok,
        "findings": findings,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def write_memory_guard_log(
    path: Path,
    *,
    sample: MemorySample,
    decision: ThrottleDecision,
    profile: M1EightGBProfile,
    extra: dict[str, Any] | None = None,
) -> Path:
    """Append one JSONL row for memory-guard observability and incident review."""
    payload = {
        "profile": "m1-8gb",
        "accelerator": profile.accelerator,
        "budget_gb": profile.unified_memory_budget_gb,
        "threshold_gb": profile.throttle_threshold_gb,
        "usage_gb": sample.usage_gb,
        "throttled": decision.throttled,
        "target_batch_tokens": decision.target_batch_tokens,
        "cpu_offload_ratio": decision.cpu_offload_ratio,
        "reason": decision.reason,
    }
    if extra:
        payload.update(extra)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")
    return path
