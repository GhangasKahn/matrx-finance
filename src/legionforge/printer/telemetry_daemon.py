from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol


HEATER_RE = re.compile(
    r"\b(extruder|heater_bed|heater_bed_outer):\s*target=([-+]?\d+(?:\.\d+)?)\s+temp=([-+]?\d+(?:\.\d+)?)"
)
MCU_RE = re.compile(
    r"\bmcu(?:\s+\w+)?:.*?\bmcu_task_avg=([-+]?\d+(?:\.\d+)?).*?\bmcu_task_stddev=([-+]?\d+(?:\.\d+)?)"
)
CURRENT_RE = re.compile(r"\b(stepper_[xyz]|extruder)\b.*?\bcurrent=([-+]?\d+(?:\.\d+)?)")


class TelemetrySink(Protocol):
    def push(self, payload: dict[str, object]) -> None:
        ...


@dataclass(slots=True)
class InMemoryTelemetryBuffer:
    items: list[dict[str, object]] = field(default_factory=list)

    def push(self, payload: dict[str, object]) -> None:
        self.items.append(payload)


class RedisTelemetryBuffer:
    def __init__(self, redis_url: str = "redis://127.0.0.1:6379/0", key: str = "omniforge:telemetry") -> None:
        self.redis_url = redis_url
        self.key = key
        self._client = None

    def _connect(self):
        if self._client is None:
            import redis  # type: ignore

            self._client = redis.Redis.from_url(self.redis_url, decode_responses=True)
        return self._client

    def push(self, payload: dict[str, object]) -> None:
        client = self._connect()
        client.rpush(self.key, json.dumps(payload, separators=(",", ":"), sort_keys=True))


@dataclass(slots=True, frozen=True)
class TelemetrySample:
    ts_utc: str
    heater: str | None
    target_c: float | None
    temp_c: float | None
    mcu_task_avg: float | None
    mcu_task_stddev: float | None
    stepper: str | None
    stepper_current: float | None
    raw: str

    def as_payload(self) -> dict[str, object]:
        return {
            "ts_utc": self.ts_utc,
            "heater": self.heater,
            "target_c": self.target_c,
            "temp_c": self.temp_c,
            "mcu_task_avg": self.mcu_task_avg,
            "mcu_task_stddev": self.mcu_task_stddev,
            "stepper": self.stepper,
            "stepper_current": self.stepper_current,
            "raw": self.raw,
        }


class KlippyTelemetryParser:
    def parse_line(self, line: str) -> TelemetrySample | None:
        heater = target_c = temp_c = None
        mcu_avg = mcu_std = None
        stepper = stepper_current = None

        hm = HEATER_RE.search(line)
        if hm:
            heater = hm.group(1)
            target_c = float(hm.group(2))
            temp_c = float(hm.group(3))

        mm = MCU_RE.search(line)
        if mm:
            mcu_avg = float(mm.group(1))
            mcu_std = float(mm.group(2))

        cm = CURRENT_RE.search(line)
        if cm:
            stepper = cm.group(1)
            stepper_current = float(cm.group(2))

        if all(v is None for v in [heater, mcu_avg, stepper]):
            return None

        return TelemetrySample(
            ts_utc=datetime.now(UTC).isoformat(),
            heater=heater,
            target_c=target_c,
            temp_c=temp_c,
            mcu_task_avg=mcu_avg,
            mcu_task_stddev=mcu_std,
            stepper=stepper,
            stepper_current=stepper_current,
            raw=line.rstrip("\n"),
        )


class KlippyWarRoomDaemon:
    def __init__(
        self,
        log_path: Path,
        sink: TelemetrySink,
        parser: KlippyTelemetryParser | None = None,
    ) -> None:
        self.log_path = Path(log_path)
        self.sink = sink
        self.parser = parser or KlippyTelemetryParser()
        self._offset = 0

    def poll_once(self) -> int:
        if not self.log_path.exists():
            return 0
        emitted = 0
        with self.log_path.open("r", encoding="utf-8", errors="replace") as handle:
            handle.seek(self._offset)
            for line in handle:
                sample = self.parser.parse_line(line)
                if sample is None:
                    continue
                self.sink.push(sample.as_payload())
                emitted += 1
            self._offset = handle.tell()
        return emitted
