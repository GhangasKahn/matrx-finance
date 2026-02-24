from __future__ import annotations

from legionforge.display.protocol import DisplayEventType
from legionforge.display.tjc_transport import TJCFrameCodec


def test_tjc_codec_parses_touch_event() -> None:
    codec = TJCFrameCodec()
    payload = bytes([0x65, 1, 9, 1]) + b"\xff\xff\xff"
    events = codec.feed(payload)
    assert len(events) == 1
    event = events[0]
    assert event.event_type == DisplayEventType.TOUCH
    assert event.page_id == 1
    assert event.component_id == 9
    assert event.touch_event == 1


def test_tjc_codec_parses_numeric_event() -> None:
    codec = TJCFrameCodec()
    payload = bytes([0x72, 4, 7, 0x01, 0xF4]) + b"\xff\xff\xff"  # value=500
    events = codec.feed(payload)
    assert len(events) == 1
    event = events[0]
    assert event.event_type == DisplayEventType.NUMERIC_INPUT
    assert event.page_id == 4
    assert event.component_id == 7
    assert event.value == 500


def test_tjc_codec_handles_fragmented_packets() -> None:
    codec = TJCFrameCodec()
    part_a = bytes([0x65, 3, 2, 1])
    part_b = b"\xff\xff\xff"
    first = codec.feed(part_a)
    second = codec.feed(part_b)
    assert first == []
    assert len(second) == 1
    assert second[0].event_type == DisplayEventType.TOUCH
