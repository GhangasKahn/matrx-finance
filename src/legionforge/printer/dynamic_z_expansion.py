from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class ThermalExpansionConfig:
    alpha_per_c: float = 1.10e-5
    effective_length_mm: float = 22.0
    ambient_temp_c: float = 25.0
    table_min_temp_c: float = 20.0
    table_max_temp_c: float = 330.0
    table_step_c: float = 5.0
    compensation_sign: float = -1.0
    max_abs_offset_mm: float = 0.5
    precision_digits: int = 6


class DynamicZExpansionCompensator:
    """
    Dynamic Z expansion compensation model.

    Physical expansion:
        ΔZ = α * L * (T_nozzle - T_ambient)
    """

    def __init__(self, config: ThermalExpansionConfig | None = None) -> None:
        self.config = config or ThermalExpansionConfig()
        self._validate_config()
        self._temps, self._deltas = self._build_table()

    def _validate_config(self) -> None:
        cfg = self.config
        if cfg.alpha_per_c <= 0.0:
            raise ValueError("alpha_per_c must be positive")
        if cfg.effective_length_mm <= 0.0:
            raise ValueError("effective_length_mm must be positive")
        if cfg.table_step_c <= 0.0:
            raise ValueError("table_step_c must be positive")
        if cfg.table_max_temp_c <= cfg.table_min_temp_c:
            raise ValueError("table_max_temp_c must be greater than table_min_temp_c")
        if cfg.compensation_sign not in (-1.0, 1.0):
            raise ValueError("compensation_sign must be either -1.0 or 1.0")
        if cfg.max_abs_offset_mm <= 0.0:
            raise ValueError("max_abs_offset_mm must be positive")
        if cfg.precision_digits < 0 or cfg.precision_digits > 9:
            raise ValueError("precision_digits out of range")

    def thermal_expansion_mm(self, nozzle_temp_c: float) -> float:
        cfg = self.config
        delta = cfg.alpha_per_c * cfg.effective_length_mm * (float(nozzle_temp_c) - cfg.ambient_temp_c)
        return round(delta, cfg.precision_digits)

    def interpolated_expansion_mm(self, nozzle_temp_c: float) -> float:
        t = float(nozzle_temp_c)
        temps = self._temps
        deltas = self._deltas
        if t <= temps[0]:
            return deltas[0]
        if t >= temps[-1]:
            return deltas[-1]

        idx = bisect_left(temps, t)
        if idx < len(temps) and temps[idx] == t:
            return deltas[idx]

        t0, t1 = temps[idx - 1], temps[idx]
        z0, z1 = deltas[idx - 1], deltas[idx]
        ratio = (t - t0) / (t1 - t0)
        interp = z0 + ratio * (z1 - z0)
        return round(interp, self.config.precision_digits)

    def compensated_z_offset_mm(self, nozzle_temp_c: float) -> float:
        raw = self.config.compensation_sign * self.interpolated_expansion_mm(nozzle_temp_c)
        clamped = max(-self.config.max_abs_offset_mm, min(self.config.max_abs_offset_mm, raw))
        return round(clamped, self.config.precision_digits)

    def z_offset_table(self) -> list[tuple[float, float]]:
        return list(zip(self._temps, self._deltas, strict=True))

    def gcode_set_z_offset(self, nozzle_temp_c: float, move: bool = True) -> str:
        offset = self.compensated_z_offset_mm(nozzle_temp_c)
        move_flag = 1 if move else 0
        return f"SET_GCODE_OFFSET Z_ADJUST={offset:.6f} MOVE={move_flag}"

    def pre_first_layer_commands(self, nozzle_temp_c: float, move: bool = True) -> list[str]:
        offset = self.compensated_z_offset_mm(nozzle_temp_c)
        return [
            f"RESPOND TYPE=echo MSG=\"DYNAMIC_Z_EXPANSION offset={offset:.6f}mm\"",
            self.gcode_set_z_offset(nozzle_temp_c, move=move),
        ]

    def _build_table(self) -> tuple[list[float], list[float]]:
        cfg = self.config
        temps: list[float] = []
        deltas: list[float] = []
        t = cfg.table_min_temp_c
        while t <= cfg.table_max_temp_c + 1e-12:
            t_rounded = round(t, cfg.precision_digits)
            temps.append(t_rounded)
            deltas.append(self.thermal_expansion_mm(t_rounded))
            t += cfg.table_step_c
        return temps, deltas
