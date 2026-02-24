from __future__ import annotations

from legionforge.printer.runtime_stack_daemon import (
    OmniForgeRuntimeConfig,
    OmniForgeRuntimeDaemon,
)


def _payload(state: str = "printing", z: float = 0.0) -> dict[str, object]:
    return {
        "result": {
            "status": {
                "print_stats": {"state": state},
                "toolhead": {"position": [0.0, 0.0, z]},
                "extruder": {"target": 218.0, "temperature": 217.5},
                "heater_bed": {"target": 20.0, "temperature": 20.1},
                "fan": {"speed": 0.5},
            }
        }
    }


class FakeMoonraker:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload
        self.commands: list[str] = []

    def objects_query(self, object_names: list[str]) -> dict[str, object]:
        assert "print_stats" in object_names
        return self.payload

    def send_gcode(self, command: str) -> dict[str, object]:
        self.commands.append(command)
        return {"result": "ok"}


def test_runtime_daemon_applies_profile_when_printing() -> None:
    fake = FakeMoonraker(_payload(state="printing", z=12.0))
    daemon = OmniForgeRuntimeDaemon(
        config=OmniForgeRuntimeConfig(
            interval_s=0.01,
            min_apply_interval_s=0.0,
            material="PLA",
            target="balanced",
        ),
        moonraker=fake,  # type: ignore[arg-type]
    )
    result = daemon.poll_once()
    assert result["action"] == "applied"
    assert result["commands_sent"] == 9
    assert any(cmd.startswith("SET_INPUT_SHAPER") for cmd in fake.commands)
    assert any(cmd.startswith("SET_VELOCITY_LIMIT") for cmd in fake.commands)


def test_runtime_daemon_skips_when_not_printing() -> None:
    fake = FakeMoonraker(_payload(state="standby", z=0.0))
    daemon = OmniForgeRuntimeDaemon(
        config=OmniForgeRuntimeConfig(
            interval_s=0.01,
            min_apply_interval_s=0.0,
            apply_when_idle=False,
        ),
        moonraker=fake,  # type: ignore[arg-type]
    )
    result = daemon.poll_once()
    assert result["action"] == "skip_not_printing"
    assert fake.commands == []


def test_runtime_daemon_skips_small_delta_after_initial_apply() -> None:
    fake = FakeMoonraker(_payload(state="printing", z=8.0))
    daemon = OmniForgeRuntimeDaemon(
        config=OmniForgeRuntimeConfig(
            interval_s=0.01,
            min_apply_interval_s=0.0,
        ),
        moonraker=fake,  # type: ignore[arg-type]
    )
    first = daemon.poll_once()
    second = daemon.poll_once()
    assert first["action"] == "applied"
    assert second["action"] == "skip_small_delta"
