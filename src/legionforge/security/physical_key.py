from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path


@dataclass(slots=True)
class HardwareKeyChallenge:
    key_id: str
    operation: str
    nonce: str
    issued_at: str
    expires_at: str


@dataclass(slots=True)
class HardwareKeyRecord:
    key_id: str
    secret_b64: str
    operations: set[str]


class HardwareKeyRegistry:
    """HSM/YubiKey/Nitrokey integration stub via challenge-response contract."""

    def __init__(self, path: Path, ttl_seconds: int = 90) -> None:
        self.path = path
        self.ttl = timedelta(seconds=ttl_seconds)
        self._challenges: dict[str, HardwareKeyChallenge] = {}
        self._records = self._load_records()

    def _load_records(self) -> dict[str, HardwareKeyRecord]:
        if not self.path.exists():
            return {}
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        out: dict[str, HardwareKeyRecord] = {}
        for row in payload.get("keys", []):
            key_id = str(row["key_id"])
            out[key_id] = HardwareKeyRecord(
                key_id=key_id,
                secret_b64=str(row["secret_b64"]),
                operations={str(x).upper() for x in row.get("operations", [])},
            )
        return out

    def issue_challenge(self, key_id: str, operation: str) -> HardwareKeyChallenge:
        op = operation.upper()
        if key_id not in self._records:
            raise ValueError("unknown key_id")
        record = self._records[key_id]
        if op not in record.operations:
            raise ValueError("operation not allowed for key")
        issued = datetime.now(UTC)
        challenge = HardwareKeyChallenge(
            key_id=key_id,
            operation=op,
            nonce=secrets.token_urlsafe(24),
            issued_at=issued.isoformat(),
            expires_at=(issued + self.ttl).isoformat(),
        )
        self._challenges[challenge.nonce] = challenge
        return challenge

    def verify_response(self, key_id: str, nonce: str, response_b64: str) -> bool:
        challenge = self._challenges.get(nonce)
        if challenge is None:
            return False
        if challenge.key_id != key_id:
            return False

        now = datetime.now(UTC)
        expires = datetime.fromisoformat(challenge.expires_at)
        if now > expires:
            self._challenges.pop(nonce, None)
            return False

        record = self._records.get(key_id)
        if record is None:
            return False

        message = f"{challenge.key_id}:{challenge.operation}:{challenge.nonce}:{challenge.issued_at}".encode("utf-8")
        secret = base64.b64decode(record.secret_b64)
        expected = base64.b64encode(hmac.new(secret, message, hashlib.sha256).digest()).decode("utf-8")
        valid = hmac.compare_digest(expected, response_b64)
        if valid:
            self._challenges.pop(nonce, None)
        return valid


def bootstrap_local_registry(path: Path) -> None:
    """Creates a local development key registry if missing."""
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    secret = base64.b64encode(os.urandom(32)).decode("utf-8")
    payload = {
        "keys": [
            {
                "key_id": "ops-yubikey-01",
                "secret_b64": secret,
                "operations": ["KILL", "SCALE", "ATTEST"],
            }
        ]
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
