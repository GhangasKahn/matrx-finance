from legionforge_phase0.security import build_measurement, sign_measurement, verify_envelope


def test_sign_and_verify_roundtrip() -> None:
    payload = {"a": 1, "b": 2}
    measurement = build_measurement(payload)
    envelope = sign_measurement("k", measurement, nonce="n1", timestamp_utc="2026-02-24T00:00:00Z")

    assert verify_envelope("k", envelope)


def test_verify_fails_when_tampered() -> None:
    payload = {"a": 1}
    measurement = build_measurement(payload)
    envelope = sign_measurement("k", measurement, nonce="n1", timestamp_utc="2026-02-24T00:00:00Z")

    tampered = sign_measurement("k", measurement, nonce="n2", timestamp_utc=envelope.timestamp_utc)
    assert tampered.signature != envelope.signature
