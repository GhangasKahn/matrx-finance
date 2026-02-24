from __future__ import annotations

"""
Klipper extra: runtime Y-axis shaper frequency adaptation.

Copy this file into the printer's Klipper extras directory, then include:

    [omniforge_dynamic_input_shaper]
    x_baseline_freq_hz: 52.0
    x_moving_mass_kg: 0.78
    y_baseline_freq_hz: 38.0
    y_bed_mass_kg: 1.45
    damping_ratio: 0.05
    z_max_mm: 225
    estimated_print_mass_at_z_max_kg: 0.35
    update_interval_s: 2.0
    max_freq_step_hz: 1.25
    shaper_type: mzv
"""

from legionforge.printer.resonance_control import (
    AxisResonanceProfile,
    DynamicInputShaperController,
    DynamicShaperConfig,
    equivalent_stiffness_from_frequency,
)


class OmniforgeDynamicInputShaper:
    def __init__(self, config) -> None:
        self.printer = config.get_printer()
        self.gcode = self.printer.lookup_object("gcode")
        self.toolhead = None
        self.print_stats = None
        self.reactor = self.printer.get_reactor()
        self.timer_handle = None

        damping = config.getfloat("damping_ratio", default=0.05, minval=0.0, maxval=0.99)
        x_mass = config.getfloat("x_moving_mass_kg", default=0.78, minval=0.1)
        y_mass = config.getfloat("y_bed_mass_kg", default=1.45, minval=0.1)
        x_f0 = config.getfloat("x_baseline_freq_hz", default=52.0, minval=5.0)
        y_f0 = config.getfloat("y_baseline_freq_hz", default=38.0, minval=5.0)

        x_profile = AxisResonanceProfile(
            axis="x",
            moving_mass_kg=x_mass,
            stiffness_n_per_m=equivalent_stiffness_from_frequency(x_f0, x_mass),
            damping_ratio=damping,
            min_freq_hz=config.getfloat("x_min_freq_hz", default=20.0, minval=1.0),
            max_freq_hz=config.getfloat("x_max_freq_hz", default=90.0, minval=2.0),
        )
        y_profile = AxisResonanceProfile(
            axis="y",
            moving_mass_kg=y_mass,
            stiffness_n_per_m=equivalent_stiffness_from_frequency(y_f0, y_mass),
            damping_ratio=damping,
            min_freq_hz=config.getfloat("y_min_freq_hz", default=15.0, minval=1.0),
            max_freq_hz=config.getfloat("y_max_freq_hz", default=80.0, minval=2.0),
        )
        self.update_interval_s = config.getfloat("update_interval_s", default=2.0, minval=0.2)

        model_cfg = DynamicShaperConfig(
            y_axis=y_profile,
            x_axis=x_profile,
            z_max_mm=config.getfloat("z_max_mm", default=225.0, minval=10.0),
            estimated_print_mass_at_z_max_kg=config.getfloat(
                "estimated_print_mass_at_z_max_kg", default=0.35, minval=0.0
            ),
            max_freq_step_hz_per_update=config.getfloat(
                "max_freq_step_hz", default=1.25, minval=0.05
            ),
            min_update_interval_s=self.update_interval_s,
            shaper_type=config.get("shaper_type", default="mzv"),
            confidence_margin_hz=config.getfloat("confidence_margin_hz", default=0.0, minval=0.0),
        )
        self.controller = DynamicInputShaperController(model_cfg)

        self.printer.register_event_handler("klippy:ready", self._handle_ready)
        self.gcode.register_command(
            "OMNIFORGE_SHAPER_TICK",
            self.cmd_OMNIFORGE_SHAPER_TICK,
            desc="Apply one deterministic dynamic shaper update step.",
        )
        self.gcode.register_command(
            "OMNIFORGE_SHAPER_STATUS",
            self.cmd_OMNIFORGE_SHAPER_STATUS,
            desc="Report current dynamic input shaper estimate.",
        )

    def _handle_ready(self) -> None:
        self.toolhead = self.printer.lookup_object("toolhead")
        self.print_stats = self.printer.lookup_object("print_stats")
        if self.timer_handle is None:
            self.timer_handle = self.reactor.register_timer(self._timer_cb, self.reactor.NOW)

    def _timer_cb(self, eventtime):
        if self._print_active(eventtime):
            self._apply(eventtime)
        return eventtime + self.update_interval_s

    def cmd_OMNIFORGE_SHAPER_TICK(self, gcmd) -> None:
        now = self.reactor.monotonic()
        applied = self._apply(now)
        if not applied:
            gcmd.respond_info("OMNIFORGE_SHAPER: no update (interval gate)")

    def cmd_OMNIFORGE_SHAPER_STATUS(self, gcmd) -> None:
        z = self._z_height_mm()
        fy = self.controller.target_frequency_y_hz(z)
        fx = self.controller.target_frequency_x_hz()
        gcmd.respond_info(
            "OMNIFORGE_SHAPER status: "
            f"z={z:.3f}mm target_x={fx if fx is not None else float('nan'):.3f}Hz "
            f"target_y={fy:.3f}Hz"
        )

    def _apply(self, now_s: float) -> bool:
        z = self._z_height_mm()
        freq_x, freq_y = self.controller.step(now_s=now_s, z_height_mm=z)
        if freq_x is None and freq_y is None:
            return False
        command = self.controller.build_set_input_shaper_command(freq_x, freq_y)
        self.gcode.run_script_from_command(command)
        self.gcode.respond_info(
            f"OMNIFORGE_SHAPER applied: z={z:.3f} x={freq_x if freq_x else float('nan'):.3f} "
            f"y={freq_y if freq_y else float('nan'):.3f}"
        )
        return True

    def _z_height_mm(self) -> float:
        if self.toolhead is None:
            return 0.0
        pos = self.toolhead.get_position()
        if len(pos) < 3:
            return 0.0
        return max(0.0, float(pos[2]))

    def _print_active(self, eventtime) -> bool:
        if self.print_stats is None:
            return False
        status = self.print_stats.get_status(eventtime)
        state = str(status.get("state", "idle")).lower()
        return state in ("printing", "paused")


def load_config(config):
    return OmniforgeDynamicInputShaper(config)
