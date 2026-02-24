"""Attestation and zero-trust policy helpers used for signed exports."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import hmac
import json
from typing import Any, Mapping


@dataclass(frozen=True)
class AttestationEnvelope:
    """Signed envelope attached to exported telemetry artifacts."""

    measurement: str
    nonce: str
    timestamp_utc: str
    signature: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass(frozen=True)
class ZeroTrustPolicy:
    """Immutable runtime policy enforced from boot to execution."""

    allowed_confidential_runtimes: tuple[str, ...] = ("gramine", "kata")
    require_attestation: bool = True
    operator_access_mode: str = "observer-only"

    def validate_runtime(self, runtime: str) -> bool:
        return runtime.lower() in {item.lower() for item in self.allowed_confidential_runtimes}


@dataclass(frozen=True)
class BootEvidence:
    """Minimal claims expected from confidential boot attestation."""

    runtime: str
    enclave_measurement: str
    secure_boot: bool
    secrets_sealed: bool

    def to_payload(self) -> dict[str, object]:
        return asdict(self)


def build_measurement(payload: Mapping[str, Any]) -> str:
    """Hash payload content into a stable digest that can be signed and verified."""
    normalized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def sign_measurement(secret_key: str, measurement: str, nonce: str, timestamp_utc: str) -> AttestationEnvelope:
    """Create a deterministic HMAC signature over key attestation fields."""
    message = f"{measurement}|{nonce}|{timestamp_utc}".encode("utf-8")
    signature = hmac.new(secret_key.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return AttestationEnvelope(
        measurement=measurement,
        nonce=nonce,
        timestamp_utc=timestamp_utc,
        signature=signature,
    )


def verify_envelope(secret_key: str, envelope: AttestationEnvelope) -> bool:
    """Constant-time verification to avoid timing side channels."""
    expected = sign_measurement(
        secret_key=secret_key,
        measurement=envelope.measurement,
        nonce=envelope.nonce,
        timestamp_utc=envelope.timestamp_utc,
    )
    return hmac.compare_digest(expected.signature, envelope.signature)


def verify_boot_evidence(policy: ZeroTrustPolicy, evidence: BootEvidence) -> bool:
    """Validate runtime claims required for zero-trust execution."""
    if policy.require_attestation and not evidence.enclave_measurement:
        return False
    return (
        policy.validate_runtime(evidence.runtime)
        and evidence.secure_boot
        and evidence.secrets_sealed
    )
