from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  PANEL PROFILE :: NEPTUNE 4 PRO TOUCH BINDINGS
"""

from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class TouchBinding:
    page_id: int
    component_id: int
    action_id: str
    title: str
    critical: bool = False


class Neptune4ProPanelProfile:
    """
    Canonical binding map for the stock Neptune 4 Pro TJC touchscreen.
    Built from scratch for OmniForge action IDs.
    """

    def __init__(self) -> None:
        self._bindings = (
            TouchBinding(1, 1, "open_files", "Open Files"),
            TouchBinding(1, 2, "open_prepare", "Open Prepare"),
            TouchBinding(1, 3, "open_settings", "Open Settings"),
            TouchBinding(1, 4, "open_leveling", "Open Leveling"),
            TouchBinding(19, 1, "pause_resume_toggle", "Pause/Resume"),
            TouchBinding(19, 2, "stop_print", "Stop Print", critical=True),
            TouchBinding(19, 4, "emergency_stop", "Emergency Stop", critical=True),
            TouchBinding(27, 6, "temp_adjust_down", "Temp -"),
            TouchBinding(27, 7, "temp_adjust_up", "Temp +"),
            TouchBinding(127, 4, "z_offset_plus", "Z Offset +"),
            TouchBinding(127, 5, "z_offset_minus", "Z Offset -"),
            TouchBinding(135, 7, "speed_adjust_down", "Speed -"),
            TouchBinding(135, 8, "speed_adjust_up", "Speed +"),
        )
        self._index = {(item.page_id, item.component_id): item for item in self._bindings}

    def resolve(self, page_id: int, component_id: int) -> TouchBinding | None:
        return self._index.get((page_id, component_id))

    def as_rows(self) -> list[dict[str, object]]:
        return [
            {
                "page_id": item.page_id,
                "component_id": item.component_id,
                "action_id": item.action_id,
                "title": item.title,
                "critical": item.critical,
            }
            for item in self._bindings
        ]
