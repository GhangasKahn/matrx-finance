from __future__ import annotations

from legionforge.display.control_plane import DisplayControlPlane, ManualTuneEnvelope


class FakeMoonraker:
    def __init__(self) -> None:
        self.commands: list[str] = []

    def send_gcode(self, command: str) -> dict[str, object]:
        self.commands.append(command)
        return {"result": "ok"}


def test_manual_tune_build_requires_values() -> None:
    plane = DisplayControlPlane(moonraker_factory=lambda *_: FakeMoonraker())
    try:
        _ = plane.build_manual_tune_commands(ManualTuneEnvelope())
    except ValueError as exc:
        assert "at least one field" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected ValueError")


def test_manual_tune_build_generates_expected_commands() -> None:
    plane = DisplayControlPlane(moonraker_factory=lambda *_: FakeMoonraker())
    cmds = plane.build_manual_tune_commands(
        ManualTuneEnvelope(
            speed_percent=95.0,
            flow_percent=102.0,
            fan_percent=70.0,
            z_offset_delta_mm=0.0125,
        )
    )
    assert any(cmd.startswith("M220 S95.00") for cmd in cmds)
    assert any(cmd.startswith("M221 S102.00") for cmd in cmds)
    assert any(cmd.startswith("M106 S") for cmd in cmds)
    assert any(cmd.startswith("SET_GCODE_OFFSET Z_ADJUST=") for cmd in cmds)
    assert cmds[-1] == "AETHER_STATUS"


def test_execute_commands_blocks_disallowed_command() -> None:
    plane = DisplayControlPlane(moonraker_factory=lambda *_: FakeMoonraker())
    try:
        _ = plane.execute_commands(
            commands=["RUN_SHELL COMMAND=rm -rf /"],
            action_id="bad",
            source="test",
            moonraker_host="127.0.0.1",
            moonraker_port=7125,
            timeout_s=2.0,
            strict_apply=False,
        )
    except ValueError as exc:
        assert "allowlist" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected ValueError")


def test_execute_commands_records_history() -> None:
    fake = FakeMoonraker()
    plane = DisplayControlPlane(moonraker_factory=lambda *_: fake)
    result = plane.execute_commands(
        commands=["M106 S120", "AETHER_STATUS"],
        action_id="quick_fan",
        source="test",
        moonraker_host="127.0.0.1",
        moonraker_port=7125,
        timeout_s=2.0,
        strict_apply=False,
    )
    assert result["apply"]["status"] == "ok"
    assert fake.commands == ["M106 S120", "AETHER_STATUS"]
    history = plane.action_history(limit=5)
    assert len(history) == 1
    assert history[0]["action_id"] == "quick_fan"
