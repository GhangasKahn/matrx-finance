from __future__ import annotations

r'''
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\____|_____|

  DISPLAY CONTROL PLANE :: SAFE COMMAND EXECUTION + AUDIT
'''

from collections import deque
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Callable

from legionforge.printer.runtime_stack_daemon import MoonrakerClient


@dataclass(slots=True, frozen=True)
class ManualTuneEnvelope:
    speed_percent: float | None = None
    flow_percent: float | None = None
    fan_percent: float | None = None
    nozzle_target_c: float | None = None
    bed_target_c: float | None = None
    z_offset_delta_mm: float | None = None
    velocity_limit_mm_s: float | None = None
    accel_limit_mm_s2: float | None = None
    include_outer_bed: bool = False


@dataclass(slots=True, frozen=True)
class ActionRecord:
    ts_utc: str
    action_id: str
    source: str
    status: str
    command_count: int
    error_count: int
    commands: tuple[str, ...]


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


class DisplayControlPlane:
    def __init__(
        self,
        moonraker_factory: Callable[[str, int, float], MoonrakerClient] | None = None,
        history_size: int = 400,
    ) -> None:
        self.moonraker_factory = moonraker_factory or (
            lambda host, port, timeout: MoonrakerClient(host=host, port=port, timeout_s=timeout)
        )
        self._history: deque[ActionRecord] = deque(maxlen=history_size)
        self._allowed_prefixes = (
            'SET_VELOCITY_LIMIT',
            'SET_INPUT_SHAPER',
            'SET_GCODE_OFFSET',
            'SET_GCODE_VARIABLE',
            'SET_HEATER_TEMPERATURE',
            'OMNIFORGE_SHAPER_MASS',
            'OMNIFORGE_SHAPER_STATUS',
            'OMNIFORGE_ZERO_TRUST_AUDIT',
            'OMNIFORGE_PRODUCTION_START',
            'OMNIFORGE_PRODUCTION_END',
            'OMNIFORGE_APPLY_PROFILE',
            'AETHER_STATUS',
            'AETHER_CALIBRATE_SUITE',
            'M106',
            'M220',
            'M221',
            'PAUSE',
            'RESUME',
            'CANCEL_PRINT',
            'M112',
            'FIRMWARE_RESTART',
        )

    def build_manual_tune_commands(self, tune: ManualTuneEnvelope) -> list[str]:
        fields = asdict(tune)
        if not any(value is not None and value is not False for value in fields.values()):
            raise ValueError('manual tune request must set at least one field')

        commands: list[str] = []

        if tune.velocity_limit_mm_s is not None or tune.accel_limit_mm_s2 is not None:
            parts: list[str] = []
            if tune.velocity_limit_mm_s is not None:
                velocity = _clamp(float(tune.velocity_limit_mm_s), 10.0, 1200.0)
                parts.append(f'VELOCITY={velocity:.3f}')
            if tune.accel_limit_mm_s2 is not None:
                accel = _clamp(float(tune.accel_limit_mm_s2), 100.0, 100000.0)
                parts.append(f'ACCEL={accel:.3f}')
            commands.append('SET_VELOCITY_LIMIT ' + ' '.join(parts))

        if tune.speed_percent is not None:
            speed = _clamp(float(tune.speed_percent), 10.0, 300.0)
            commands.append(f'M220 S{speed:.2f}')

        if tune.flow_percent is not None:
            flow = _clamp(float(tune.flow_percent), 50.0, 200.0)
            commands.append(f'M221 S{flow:.2f}')

        if tune.fan_percent is not None:
            fan_pwm = int(round(_clamp(float(tune.fan_percent), 0.0, 100.0) * 2.55))
            commands.append(f'M106 S{fan_pwm}')

        if tune.nozzle_target_c is not None:
            nozzle = _clamp(float(tune.nozzle_target_c), 0.0, 350.0)
            commands.append(f'SET_HEATER_TEMPERATURE HEATER=extruder TARGET={nozzle:.2f}')

        if tune.bed_target_c is not None:
            bed = _clamp(float(tune.bed_target_c), 0.0, 130.0)
            commands.append(f'SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET={bed:.2f}')
            if tune.include_outer_bed:
                commands.append(f'SET_HEATER_TEMPERATURE HEATER=heater_bed_outer TARGET={bed:.2f}')

        if tune.z_offset_delta_mm is not None:
            delta = _clamp(float(tune.z_offset_delta_mm), -1.0, 1.0)
            commands.append(f'SET_GCODE_OFFSET Z_ADJUST={delta:+.4f} MOVE=0')

        commands.append('AETHER_STATUS')
        return commands

    def execute_commands(
        self,
        *,
        commands: list[str],
        action_id: str,
        source: str,
        moonraker_host: str,
        moonraker_port: int,
        timeout_s: float,
        strict_apply: bool,
    ) -> dict[str, object]:
        if not commands:
            raise ValueError('commands must not be empty')

        for command in commands:
            self._validate_command(command)

        client = self.moonraker_factory(moonraker_host, moonraker_port, timeout_s)
        applied_count = 0
        errors: list[dict[str, str]] = []
        for command in commands:
            try:
                response = client.send_gcode(command)
                if response.get('result') != 'ok':
                    raise RuntimeError(f'non-ok response: {response}')
                applied_count += 1
            except Exception as exc:
                errors.append({'command': command, 'error': str(exc)})
                if strict_apply:
                    raise

        status = 'ok' if not errors else 'partial'
        self._history.append(
            ActionRecord(
                ts_utc=datetime.now(UTC).isoformat(),
                action_id=action_id,
                source=source,
                status=status,
                command_count=len(commands),
                error_count=len(errors),
                commands=tuple(commands),
            )
        )

        return {
            'action_id': action_id,
            'commands': commands,
            'apply': {
                'status': status,
                'applied_commands': applied_count,
                'error_count': len(errors),
                'errors': errors,
            },
        }

    def action_history(self, limit: int = 50) -> list[dict[str, object]]:
        size = max(1, min(int(limit), len(self._history)))
        return [asdict(item) for item in list(self._history)[-size:]][::-1]

    def _validate_command(self, command: str) -> None:
        text = command.strip()
        if not text:
            raise ValueError('empty command is not allowed')
        if not any(text.startswith(prefix) for prefix in self._allowed_prefixes):
            raise ValueError(f'command blocked by allowlist: {text}')
