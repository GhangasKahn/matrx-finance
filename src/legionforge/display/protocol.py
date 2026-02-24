from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class DisplayEventType(IntEnum):
    TOUCH = 0x65
    TOUCH_COORDINATE = 0x67
    TOUCH_IN_SLEEP = 0x68
    NUMERIC_INPUT = 0x72
    AUTO_SLEEP = 0x86
    AUTO_WAKE = 0x87
    STARTUP = 0x88


@dataclass(slots=True, frozen=True)
class DisplayEvent:
    event_type: DisplayEventType
    page_id: int | None = None
    component_id: int | None = None
    x: int | None = None
    y: int | None = None
    touch_event: int | None = None
    value: int | None = None
    raw: bytes = b''


@dataclass(slots=True, frozen=True)
class DisplayCommand:
    command: str
    source: str = 'display_stack'
    critical: bool = False
