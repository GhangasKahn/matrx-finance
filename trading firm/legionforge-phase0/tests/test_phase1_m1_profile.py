from legionforge_phase0.phase1_m1_profile import (
    build_memory_sample,
    default_m1_8gb_profile,
    evaluate_autothrottle,
    profile_endpoints,
    validate_m1_8gb_profile,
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
