from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import UTC, datetime
from pathlib import Path

from legionforge.security.attestation import AttestationBundle, AttestationVerifier
from legionforge.security.physical_key import HardwareKeyRegistry


def _sign(key: str, payload: dict[str, str]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hmac.new(key.encode(), canonical, hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


def test_phase0_assets_exist() -> None:
    assert Path("enclave/gramine/legionforge-v2-core.manifest.template").exists()
    assert Path("enclave/gramine/legionforge-v2-tax.manifest.template").exists()
    assert Path("enclave/gramine/legionforge-v2-procurement.manifest.template").exists()
    assert Path("enclave/kata/legionforge-v2-kata-enclaves.yaml").exists()
    assert Path("compose/docker-compose.yml").exists()


def test_attestation_verifier_accepts_valid_bundle() -> None:
    key = "abc123"
    payload = {
        "quote": "quote",
        "nonce": "nonce",
        "timestamp": datetime.now(UTC).isoformat(),
        "platform": "tdx",
        "measurement": "m-core",
        "enclave_id": "core",
    }
    verifier = AttestationVerifier(
        shared_key=key,
        allowed_platforms={"tdx", "snp", "nitro"},
        allowed_measurements={"core": {"m-core"}},
    )
    bundle = AttestationBundle(signature=_sign(key, payload), **payload)
    assert verifier.verify(bundle)


def test_attestation_rejects_unknown_measurement() -> None:
    key = "abc123"
    payload = {
        "quote": "quote",
        "nonce": "nonce",
        "timestamp": datetime.now(UTC).isoformat(),
        "platform": "tdx",
        "measurement": "m-rogue",
        "enclave_id": "core",
    }
    verifier = AttestationVerifier(
        shared_key=key,
        allowed_platforms={"tdx"},
        allowed_measurements={"core": {"m-core"}},
    )
    bundle = AttestationBundle(signature=_sign(key, payload), **payload)
    assert not verifier.verify(bundle)


def test_physical_key_challenge_response_round_trip(tmp_path: Path) -> None:
    secret = base64.b64encode(b"x" * 32).decode("utf-8")
    registry_file = tmp_path / "hardware_keys.json"
    registry_file.write_text(
        json.dumps(
            {
                "keys": [
                    {
                        "key_id": "ops-yubikey-01",
                        "secret_b64": secret,
                        "operations": ["KILL", "SCALE"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    registry = HardwareKeyRegistry(registry_file, ttl_seconds=90)
    challenge = registry.issue_challenge("ops-yubikey-01", "KILL")
    message = (
        f"{challenge.key_id}:{challenge.operation}:{challenge.nonce}:{challenge.issued_at}".encode(
            "utf-8"
        )
    )
    signature = base64.b64encode(hmac.new(b"x" * 32, message, hashlib.sha256).digest()).decode("utf-8")
    assert registry.verify_response(challenge.key_id, challenge.nonce, signature)
