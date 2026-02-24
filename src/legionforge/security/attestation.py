from __future__ import annotations

import base64
import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta


@dataclass(slots=True)
class AttestationBundle:
    quote: str
    nonce: str
    timestamp: str
    platform: str
    measurement: str
    signature: str
    enclave_id: str = "core"


def decode_measurement_policy(raw: str) -> dict[str, set[str]]:
    if not raw.strip():
        return {}
    payload = json.loads(raw)
    out: dict[str, set[str]] = {}
    for enclave_id, measurements in payload.items():
        out[str(enclave_id)] = {str(item) for item in measurements}
    return out


class AttestationVerifier:
    """Validates signed attestation bundles for enclave-scoped telemetry access."""

    def __init__(
        self,
        shared_key: str,
        max_age_seconds: int = 60,
        allowed_platforms: set[str] | None = None,
        allowed_measurements: dict[str, set[str]] | None = None,
    ) -> None:
        self.shared_key = shared_key.encode("utf-8")
        self.max_age = timedelta(seconds=max_age_seconds)
        self.allowed_platforms = {p.lower() for p in (allowed_platforms or set())}
        self.allowed_measurements = allowed_measurements or {}

    def _canonical(self, bundle: AttestationBundle) -> bytes:
        payload = {
            "quote": bundle.quote,
            "nonce": bundle.nonce,
            "timestamp": bundle.timestamp,
            "platform": bundle.platform,
            "measurement": bundle.measurement,
            "enclave_id": bundle.enclave_id,
        }
        return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def _is_measurement_allowed(self, bundle: AttestationBundle) -> bool:
        if not self.allowed_measurements:
            return True
        enclave_measurements = self.allowed_measurements.get(bundle.enclave_id, set())
        return bundle.measurement in enclave_measurements

    def verify(self, bundle: AttestationBundle) -> bool:
        try:
            ts = datetime.fromisoformat(bundle.timestamp)
        except ValueError:
            return False

        now = datetime.now(UTC)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        age = now - ts
        if age > self.max_age or age < timedelta(seconds=-15):
            return False

        if self.allowed_platforms and bundle.platform.lower() not in self.allowed_platforms:
            return False

        if not self._is_measurement_allowed(bundle):
            return False

        digest = hmac.new(self.shared_key, self._canonical(bundle), hashlib.sha256).digest()
        expected = base64.b64encode(digest).decode("utf-8")
        return hmac.compare_digest(expected, bundle.signature)


def parse_attestation(raw: str) -> AttestationBundle:
    payload = json.loads(raw)
    return AttestationBundle(**payload)
