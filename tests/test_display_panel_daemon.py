from __future__ import annotations

from legionforge.display.panel_daemon import Neptune4ProPanelDaemon
from legionforge.display.panel_profile import TouchBinding


class FakeMoonraker:
    def __init__(self, state: str = "printing", nozzle_target: float = 220.0) -> None:
        self.state = state
        self.nozzle_target = nozzle_target

    def objects_query(self, object_names: list[str]) -> dict[str, object]:
        assert "print_stats" in object_names
        return {
            "result": {
                "status": {
                    "print_stats": {"state": self.state},
                    "extruder": {"target": self.nozzle_target},
                }
            }
        }


def test_panel_daemon_pause_resume_mapping() -> None:
    daemon_printing = Neptune4ProPanelDaemon(moonraker=FakeMoonraker(state="printing"))  # type: ignore[arg-type]
    binding = TouchBinding(19, 1, "pause_resume_toggle", "Pause/Resume")
    assert daemon_printing._commands_for_binding(binding) == ["PAUSE"]

    daemon_paused = Neptune4ProPanelDaemon(moonraker=FakeMoonraker(state="paused"))  # type: ignore[arg-type]
    assert daemon_paused._commands_for_binding(binding) == ["RESUME"]


def test_panel_daemon_critical_actions() -> None:
    daemon = Neptune4ProPanelDaemon(moonraker=FakeMoonraker())  # type: ignore[arg-type]
    assert daemon._commands_for_binding(TouchBinding(19, 2, "stop_print", "Stop")) == ["CANCEL_PRINT"]
    assert daemon._commands_for_binding(TouchBinding(19, 4, "emergency_stop", "E-Stop")) == ["M112"]


def test_panel_daemon_temp_adjust_commands() -> None:
    daemon = Neptune4ProPanelDaemon(moonraker=FakeMoonraker(nozzle_target=210.0))  # type: ignore[arg-type]
    up = daemon._commands_for_binding(TouchBinding(27, 7, "temp_adjust_up", "Temp +"))
    down = daemon._commands_for_binding(TouchBinding(27, 6, "temp_adjust_down", "Temp -"))
    assert up == ["SET_HEATER_TEMPERATURE HEATER=extruder TARGET=215.00"]
    assert down == ["SET_HEATER_TEMPERATURE HEATER=extruder TARGET=205.00"]
