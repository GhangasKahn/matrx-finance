"""Phase 1: RTX 5090 optimization profile for local model runtimes."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class RTX5090Profile:
    """Runtime profile tuned for 32GB-class RTX 5090 local inference."""

    model_family: str
    quantization: str
    max_vram_gb: int
    continuous_batching: bool
    pinned_memory: bool
    page_locked_transfer: bool
    max_batch_tokens: int
    target_temperature_c: int
    power_limit_watts: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def default_5090_profile() -> RTX5090Profile:
    """Return default profile for vLLM/Ollama runtime tuning."""
    return RTX5090Profile(
        model_family="70b-quantized",
        quantization="q4_k_m",
        max_vram_gb=32,
        continuous_batching=True,
        pinned_memory=True,
        page_locked_transfer=True,
        max_batch_tokens=16384,
        target_temperature_c=78,
        power_limit_watts=450,
    )


def validate_5090_profile(profile: RTX5090Profile) -> tuple[bool, list[str]]:
    """Validate profile constraints before deployment."""
    findings: list[str] = []
    if "70b" not in profile.model_family:
        findings.append("model_family must include 70b-tier local model")
    if profile.max_vram_gb < 32:
        findings.append("max_vram_gb must be at least 32")
    if not profile.continuous_batching:
        findings.append("continuous_batching must be enabled")
    if not profile.pinned_memory:
        findings.append("pinned_memory must be enabled")
    if profile.max_batch_tokens < 8192:
        findings.append("max_batch_tokens should be >= 8192 for throughput")
    if profile.power_limit_watts < 350:
        findings.append("power_limit_watts too low for sustained batch loads")
    return (len(findings) == 0, findings)
