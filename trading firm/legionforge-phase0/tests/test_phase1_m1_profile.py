from pathlib import Path

from legionforge_phase0.phase1_m1_profile import (
    build_memory_sample,
    default_m1_8gb_profile,
    evaluate_autothrottle,
    profile_endpoints,
    validate_m1_8gb_profile,
    write_memory_guard_log,
)


def test_default_m1_profile_is_valid() -> None:
    profile = default_m1_8gb_profile()
    ok, findings = validate_m1_8gb_profile(profile)
    assert ok
    assert findings == []


def test_profile_endpoints_include_remote_grok() -> None:
    profile = default_m1_8gb_profile()
    endpoints = profile_endpoints(profile)
    endpoint_ids = {endpoint.endpoint_id for endpoint in endpoints}
    assert {"local-ollama", "local-vllm", "remote-grok"}.issubset(endpoint_ids)


def test_autothrottle_reduces_batch_size_under_pressure() -> None:
    profile = default_m1_8gb_profile()
    sample = build_memory_sample(profile, override_usage_gb=7.7)
    decision = evaluate_autothrottle(profile, sample)
    assert decision.throttled is True
    assert decision.target_batch_tokens < profile.base_batch_tokens
    assert decision.cpu_offload_ratio > 0.35


def test_autothrottle_noop_when_below_threshold() -> None:
    profile = default_m1_8gb_profile()
    sample = build_memory_sample(profile, override_usage_gb=6.2)
    decision = evaluate_autothrottle(profile, sample)
    assert decision.throttled is False
    assert decision.target_batch_tokens == profile.base_batch_tokens


def test_memory_guard_log_writes_jsonl(tmp_path: Path) -> None:
    profile = default_m1_8gb_profile()
    sample = build_memory_sample(profile, override_usage_gb=7.6)
    decision = evaluate_autothrottle(profile, sample)
    log_path = write_memory_guard_log(tmp_path / "memory_guard.log", sample=sample, decision=decision, profile=profile, extra={"cycle": 9})
    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert lines
    assert '"cycle": 9' in lines[-1]
