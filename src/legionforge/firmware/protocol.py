from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class SensorFrame:
    source_id: str
    channel: str
    value: float
    unit: str
    ts_ms: int
    seq: int
    signature: str

    def canonical_payload(self) -> str:
        body = {
            "channel": self.channel,
            "seq": self.seq,
            "source_id": self.source_id,
            "ts_ms": self.ts_ms,
            "unit": self.unit,
            "value": round(float(self.value), 9),
        }
        return json.dumps(body, sort_keys=True, separators=(",", ":"))


@dataclass(slots=True, frozen=True)
class MotionCommand:
    command_type: str
    value: float
    unit: str
    channel: str
    ts_ms: int
    reason: str

    def key(self) -> tuple[str, str]:
        return self.command_type, self.channel


class HMACSigner:
    def __init__(self, key: str) -> None:
        if not key:
            raise ValueError("key must not be empty")
        self._key = key.encode("utf-8")

    def sign(self, payload: str) -> str:
        digest = hmac.new(self._key, payload.encode("utf-8"), hashlib.sha256).hexdigest()
        return digest

    def verify(self, payload: str, signature: str) -> bool:
        expected = self.sign(payload)
        return hmac.compare_digest(expected, signature)
