from legionforge_phase0.phase1_gpu_5090 import default_5090_profile, validate_5090_profile


def test_default_5090_profile_is_valid() -> None:
    profile = default_5090_profile()
    ok, findings = validate_5090_profile(profile)
    assert ok
    assert findings == []
