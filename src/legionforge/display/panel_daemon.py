from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  PANEL DAEMON :: TJC TOUCH -> SAFE MOONRAKER ACTIONS
"""

import logging
import time
from dataclasses import dataclass

from legionforge.display.control_plane import DisplayControlPlane
from legionforge.display.panel_profile import Neptune4ProPanelProfile, TouchBinding
from legionforge.display.protocol import DisplayEventType
from legionforge.display.tjc_transport import TJCFrameCodec
from legionforge.printer.runtime_stack_daemon import MoonrakerClient


@dataclass(slots=True, frozen=True)
class PanelDaemonConfig:
    serial_port: str = "/dev/ttyS1"
    baudrate: int = 115200
    moonraker_host: str = "127.0.0.1"
    moonraker_port: int = 7125
    moonraker_timeout_s: float = 5.0
    poll_sleep_s: float = 0.05
    speed_step_pct: float = 5.0
    temp_step_c: float = 5.0
    z_step_mm: float = 0.01


class Neptune4ProPanelDaemon:
    def __init__(
        self,
        config: PanelDaemonConfig | None = None,
        control: DisplayControlPlane | None = None,
        moonraker: MoonrakerClient | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self.config = config or PanelDaemonConfig()
        self.log = logger or logging.getLogger("omniforge.panel")
        self.control = control or DisplayControlPlane()
        self.moonraker = moonraker or MoonrakerClient(
            host=self.config.moonraker_host,
            port=self.config.moonraker_port,
            timeout_s=self.config.moonraker_timeout_s,
        )
        self.codec = TJCFrameCodec()
        self.profile = Neptune4ProPanelProfile()

    def run_forever(self) -> None:  # pragma: no cover - hardware loop
        try:
            import serial
        except Exception as exc:
            raise RuntimeError("pyserial is required for panel daemon") from exc

        self.log.info(
            "panel-daemon starting port=%s baud=%s",
            self.config.serial_port,
            self.config.baudrate,
        )
        with serial.Serial(self.config.serial_port, self.config.baudrate, timeout=0.2) as ser:
            while True:
                data = ser.read(128)
                if data:
                    for event in self.codec.feed(data):
                        self._handle_event(event)
                time.sleep(self.config.poll_sleep_s)

    def _handle_event(self, event) -> None:
        if event.event_type != DisplayEventType.TOUCH:
            return
        if event.page_id is None or event.component_id is None:
            return
        binding = self.profile.resolve(event.page_id, event.component_id)
        if binding is None:
            return
        commands = self._commands_for_binding(binding)
        if not commands:
            self.log.info("panel binding=%s has no direct command", binding.action_id)
            return
        try:
            self.control.execute_commands(
                commands=commands,
                action_id=binding.action_id,
                source="panel_touch",
                moonraker_host=self.config.moonraker_host,
                moonraker_port=self.config.moonraker_port,
                timeout_s=self.config.moonraker_timeout_s,
                strict_apply=False,
            )
            self.log.info("panel action=%s commands=%s", binding.action_id, commands)
        except Exception as exc:
            self.log.exception("panel action failed action=%s err=%s", binding.action_id, exc)

    def _commands_for_binding(self, binding: TouchBinding) -> list[str]:
        status = self._moonraker_status()
        action = binding.action_id
        if action == "pause_resume_toggle":
            state = str(status.get("print_state", "idle")).lower()
            return ["RESUME"] if state == "paused" else ["PAUSE"]
        if action == "stop_print":
            return ["CANCEL_PRINT"]
        if action == "emergency_stop":
            return ["M112"]
        if action == "speed_adjust_up":
            return [f"M220 S{100.0 + self.config.speed_step_pct:.2f}"]
        if action == "speed_adjust_down":
            return [f"M220 S{max(10.0, 100.0 - self.config.speed_step_pct):.2f}"]
        if action == "z_offset_plus":
            return [f"SET_GCODE_OFFSET Z_ADJUST={self.config.z_step_mm:+.4f} MOVE=0"]
        if action == "z_offset_minus":
            return [f"SET_GCODE_OFFSET Z_ADJUST={-self.config.z_step_mm:+.4f} MOVE=0"]
        if action == "temp_adjust_up":
            nozzle = float(status.get("nozzle_target_c", 0.0))
            return [f"SET_HEATER_TEMPERATURE HEATER=extruder TARGET={nozzle + self.config.temp_step_c:.2f}"]
        if action == "temp_adjust_down":
            nozzle = float(status.get("nozzle_target_c", 0.0))
            return [f"SET_HEATER_TEMPERATURE HEATER=extruder TARGET={max(0.0, nozzle - self.config.temp_step_c):.2f}"]
        return []

    def _moonraker_status(self) -> dict[str, float | str]:
        payload = self.moonraker.objects_query(["print_stats", "extruder"])
        status = payload.get("result", {}).get("status", {})  # type: ignore[assignment]
        if not isinstance(status, dict):
            return {"print_state": "idle", "nozzle_target_c": 0.0}
        print_stats = status.get("print_stats", {}) if isinstance(status.get("print_stats"), dict) else {}
        extruder = status.get("extruder", {}) if isinstance(status.get("extruder"), dict) else {}
        return {
            "print_state": str(print_stats.get("state", "idle")),
            "nozzle_target_c": float(extruder.get("target", 0.0) or 0.0),
        }
