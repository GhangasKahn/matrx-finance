from __future__ import annotations

from dataclasses import dataclass
from math import exp


@dataclass(slots=True, frozen=True)
class ThermalGuardConfig:
    ambient_temp_c: float = 25.0
    thermal_resistance_c_per_w: float = 1.2
    thermal_capacitance_j_per_c: float = 18.0
    runaway_slope_c_per_s: float = 0.06
    cooldown_target_c: float = 5.0


@dataclass(slots=True, frozen=True)
class ThermalGuardEvent:
    failsafe: bool
    reason: str
    predicted_temp_c: float
    observed_slope_c_per_s: float


class ThermalRunawayGuard:
    def __init__(self, config: ThermalGuardConfig | None = None) -> None:
        self.config = config or ThermalGuardConfig()
        self._last_temp_c: float | None = None
        self._last_t_s: float | None = None

    def predict_temp(self, current_temp_c: float, heater_power_w: float, dt_s: float) -> float:
        if dt_s <= 0.0:
            return current_temp_c
        cfg = self.config
        tau = cfg.thermal_resistance_c_per_w * cfg.thermal_capacitance_j_per_c
        if tau <= 0.0:
            return current_temp_c
        steady = cfg.ambient_temp_c + heater_power_w * cfg.thermal_resistance_c_per_w
        decay = exp(-dt_s / tau)
        return steady + (current_temp_c - steady) * decay

    def evaluate(
        self,
        now_s: float,
        current_temp_c: float,
        target_temp_c: float,
        heater_power_w: float,
    ) -> ThermalGuardEvent:
        predicted = self.predict_temp(current_temp_c, heater_power_w, dt_s=1.0)
        slope = 0.0
        if self._last_temp_c is not None and self._last_t_s is not None and now_s > self._last_t_s:
            slope = (current_temp_c - self._last_temp_c) / (now_s - self._last_t_s)

        self._last_temp_c = current_temp_c
        self._last_t_s = now_s

        # If target is effectively off and measured temp rises too quickly -> runaway.
        if target_temp_c <= self.config.cooldown_target_c and slope > self.config.runaway_slope_c_per_s:
            return ThermalGuardEvent(
                failsafe=True,
                reason="runaway_rise_while_target_off",
                predicted_temp_c=predicted,
                observed_slope_c_per_s=slope,
            )

        return ThermalGuardEvent(
            failsafe=False,
            reason="ok",
            predicted_temp_c=predicted,
            observed_slope_c_per_s=slope,
        )
