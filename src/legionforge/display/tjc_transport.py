from __future__ import annotations

r'''
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\____|_____|

  DISPLAY TRANSPORT :: TJC/NEXTION FRAME CODEC
'''

import struct
from collections.abc import Iterable

from legionforge.display.protocol import DisplayEvent, DisplayEventType


class TJCFrameCodec:
    EOL = b'\xff\xff\xff'

    # Length includes event byte + payload + EOL.
    PACKET_LENGTH_MAP = {
        0x65: 6,
        0x67: 9,
        0x68: 9,
        0x72: 8,
        0x86: 4,
        0x87: 4,
        0x88: 4,
    }

    def __init__(self) -> None:
        self._buffer = bytearray()

    def feed(self, data: bytes) -> list[DisplayEvent]:
        if not data:
            return []
        self._buffer.extend(data)
        return list(self._drain_events())

    def _drain_events(self) -> Iterable[DisplayEvent]:
        while True:
            eol_idx = self._buffer.find(self.EOL)
            if eol_idx < 0:
                return

            packet = bytes(self._buffer[:eol_idx])
            del self._buffer[: eol_idx + len(self.EOL)]
            if not packet:
                continue

            event = self._parse_packet(packet)
            if event is not None:
                yield event

    def _parse_packet(self, packet: bytes) -> DisplayEvent | None:
        event_code = packet[0]
        expected_total = self.PACKET_LENGTH_MAP.get(event_code)
        if expected_total is not None:
            expected_payload_plus_type = expected_total - len(self.EOL)
            if len(packet) < expected_payload_plus_type:
                return None

        try:
            event_type = DisplayEventType(event_code)
        except ValueError:
            return None

        payload = packet[1:]
        if event_type == DisplayEventType.TOUCH:
            if len(payload) < 3:
                return None
            page_id, component_id, touch_event = payload[0], payload[1], payload[2]
            return DisplayEvent(
                event_type=event_type,
                page_id=page_id,
                component_id=component_id,
                touch_event=touch_event,
                raw=packet,
            )

        if event_type in (DisplayEventType.TOUCH_COORDINATE, DisplayEventType.TOUCH_IN_SLEEP):
            if len(payload) < 5:
                return None
            x, y, touch_event = struct.unpack('>HHB', payload[:5])
            return DisplayEvent(
                event_type=event_type,
                x=x,
                y=y,
                touch_event=touch_event,
                raw=packet,
            )

        if event_type == DisplayEventType.NUMERIC_INPUT:
            if len(payload) < 4:
                return None
            page_id, component_id, value = struct.unpack('>BBH', payload[:4])
            return DisplayEvent(
                event_type=event_type,
                page_id=page_id,
                component_id=component_id,
                value=value,
                raw=packet,
            )

        return DisplayEvent(event_type=event_type, raw=packet)
