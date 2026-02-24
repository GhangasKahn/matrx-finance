from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  KLIPPER EXTRA :: OMNIFORGE DYNAMIC INPUT SHAPER
"""

from dataclasses import dataclass
from math import pi, sqrt


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


@dataclass(slots=True, frozen=True)
class AxisModel:
    axis: str
    moving_mass_kg: float
    stiffness_n_per_m: float
    damping_ratio: float
    min_freq_hz: float
    max_freq_hz: float


def _equivalent_stiffness(freq_hz: float, mass_kg: float) -> float:
    return (2.0 * pi * freq_hz) ** 2 * mass_kg


def _natural_freq_hz(stiffness_n_per_m: float, mass_kg: float) -> float:
    return sqrt(stiffness_n_per_m / mass_kg) / (2.0 * pi)


def _estimate_print_mass(z_height_mm: float, z_max_mm: float, max_print_mass_kg: float) -> float:
    if z_max_mm <= 0.0:
        return 0.0
    z_clamped = _clamp(float(z_height_mm), 0.0, z_max_mm)
    return (z_clamped / z_max_mm) * max_print_mass_kg


class OmniForgeDynamicInputShaper:
    def __init__(self, config) -> None:
        self.printer = config.get_printer()
        self.gcode = self.printer.lookup_object("gcode")
        self.reactor = self.printer.get_reactor()
        self.toolhead = None
        self.print_stats = None
        self.timer = None
        self.last_update = None
        self.last_x = None
        self.last_y = None

        damping = config.getfloat("damping_ratio", default=0.05, minval=0.0, maxval=0.99)
        x_mass = config.getfloat("x_moving_mass_kg", default=0.78, minval=0.1)
        y_mass = config.getfloat("y_bed_mass_kg", default=1.45, minval=0.1)
        x_f0 = config.getfloat("x_baseline_freq_hz", default=52.0, minval=5.0)
        y_f0 = config.getfloat("y_baseline_freq_hz", default=38.0, minval=5.0)

        self.x = AxisModel(
            axis="x",
            moving_mass_kg=x_mass,
            stiffness_n_per_m=_equivalent_stiffness(x_f0, x_mass),
            damping_ratio=damping,
            min_freq_hz=config.getfloat("x_min_freq_hz", default=20.0, minval=1.0),
            max_freq_hz=config.getfloat("x_max_freq_hz", default=90.0, minval=2.0),
        )
        self.y = AxisModel(
            axis="y",
            moving_mass_kg=y_mass,
            stiffness_n_per_m=_equivalent_stiffness(y_f0, y_mass),
            damping_ratio=damping,
            min_freq_hz=config.getfloat("y_min_freq_hz", default=15.0, minval=1.0),
            max_freq_hz=config.getfloat("y_max_freq_hz", default=80.0, minval=2.0),
        )

        self.z_max_mm = config.getfloat("z_max_mm", default=225.0, minval=10.0)
        self.max_print_mass_kg = config.getfloat(
            "estimated_print_mass_at_z_max_kg", default=0.35, minval=0.0
        )
        self.update_interval_s = config.getfloat("update_interval_s", default=2.0, minval=0.2)
        self.max_step_hz = config.getfloat("max_freq_step_hz", default=1.25, minval=0.05)
        self.shaper_type = config.get("shaper_type", default="mzv")

        self.printer.register_event_handler("klippy:ready", self._handle_ready)
        self.gcode.register_command(
            "OMNIFORGE_SHAPER_TICK",
            self.cmd_OMNIFORGE_SHAPER_TICK,
            desc="Force one dynamic input shaper update tick.",
        )
        self.gcode.register_command(
            "OMNIFORGE_SHAPER_STATUS",
            self.cmd_OMNIFORGE_SHAPER_STATUS,
            desc="Report current dynamic shaper targets.",
        )
        self.gcode.register_command(
            "OMNIFORGE_SHAPER_MASS",
            self.cmd_OMNIFORGE_SHAPER_MASS,
            desc="Set full-height estimated print mass in kg.",
        )

    def _handle_ready(self) -> None:
        self.toolhead = self.printer.lookup_object("toolhead")
        self.print_stats = self.printer.lookup_object("print_stats")
        if self.timer is None:
            self.timer = self.reactor.register_timer(self._timer_cb, self.reactor.NOW)
        self.gcode.respond_info("OMNIFORGE_SHAPER ready")

    def _timer_cb(self, eventtime):
        if self._print_active(eventtime):
            self._apply(eventtime)
        return eventtime + self.update_interval_s

    def _target_freq_x(self) -> float:
        f = _natural_freq_hz(self.x.stiffness_n_per_m, self.x.moving_mass_kg)
        return _clamp(f, self.x.min_freq_hz, self.x.max_freq_hz)

    def _target_freq_y(self, z_height_mm: float) -> float:
        extra_mass = _estimate_print_mass(z_height_mm, self.z_max_mm, self.max_print_mass_kg)
        f = _natural_freq_hz(self.y.stiffness_n_per_m, self.y.moving_mass_kg + extra_mass)
        return _clamp(f, self.y.min_freq_hz, self.y.max_freq_hz)

    def _bounded_step(self, previous: float | None, target: float) -> float:
        if previous is None:
            return target
        delta = target - previous
        if delta > self.max_step_hz:
            return previous + self.max_step_hz
        if delta < -self.max_step_hz:
            return previous - self.max_step_hz
        return target

    def _z_height(self) -> float:
        if self.toolhead is None:
            return 0.0
        pos = self.toolhead.get_position()
        if len(pos) < 3:
            return 0.0
        return max(0.0, float(pos[2]))

    def _apply(self, now_s: float) -> bool:
        if self.last_update is not None and now_s - self.last_update < self.update_interval_s:
            return False
        z = self._z_height()
        target_x = self._target_freq_x()
        target_y = self._target_freq_y(z)
        next_x = self._bounded_step(self.last_x, target_x)
        next_y = self._bounded_step(self.last_y, target_y)

        cmd = (
            f"SET_INPUT_SHAPER SHAPER_TYPE={self.shaper_type} "
            f"SHAPER_FREQ_X={next_x:.3f} SHAPER_FREQ_Y={next_y:.3f}"
        )
        self.gcode.run_script_from_command(cmd)
        self.gcode.respond_info(
            f"OMNIFORGE_SHAPER z={z:.3f} x={next_x:.3f} y={next_y:.3f}"
        )
        self.last_x = next_x
        self.last_y = next_y
        self.last_update = now_s
        return True

    def _print_active(self, eventtime) -> bool:
        if self.print_stats is None:
            return False
        status = self.print_stats.get_status(eventtime)
        state = str(status.get("state", "idle")).lower()
        return state in ("printing", "paused")

    def cmd_OMNIFORGE_SHAPER_TICK(self, gcmd) -> None:
        applied = self._apply(self.reactor.monotonic())
        if not applied:
            gcmd.respond_info("OMNIFORGE_SHAPER: interval gate active")

    def cmd_OMNIFORGE_SHAPER_STATUS(self, gcmd) -> None:
        z = self._z_height()
        gcmd.respond_info(
            f"OMNIFORGE_SHAPER status z={z:.3f} "
            f"target_x={self._target_freq_x():.3f} target_y={self._target_freq_y(z):.3f} "
            f"mass_full={self.max_print_mass_kg:.4f}"
        )

    def cmd_OMNIFORGE_SHAPER_MASS(self, gcmd) -> None:
        mass = gcmd.get_float("MASS", above=0.0)
        self.max_print_mass_kg = mass
        gcmd.respond_info(f"OMNIFORGE_SHAPER mass update -> {mass:.4f}kg")


def load_config(config):
    return OmniForgeDynamicInputShaper(config)
