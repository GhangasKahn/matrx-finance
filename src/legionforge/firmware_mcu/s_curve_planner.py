from __future__ import annotations

from dataclasses import dataclass
from math import pi, sqrt


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


@dataclass(slots=True, frozen=True)
class MotionLimits:
    max_velocity_mm_s: float
    max_accel_mm_s2: float
    max_jerk_mm_s3: float


@dataclass(slots=True, frozen=True)
class MotionPlan:
    distance_mm: float
    entry_velocity_mm_s: float
    exit_velocity_mm_s: float
    cruise_velocity_mm_s: float
    accel_time_s: float
    cruise_time_s: float
    decel_time_s: float
    total_time_s: float
    peak_accel_mm_s2: float


def resonance_safe_accel(frequency_hz: float, max_amplitude_mm: float) -> float:
    """
    a_max = (2πf)^2 * A
    """
    if frequency_hz <= 0.0:
        raise ValueError("frequency_hz must be > 0")
    if max_amplitude_mm <= 0.0:
        raise ValueError("max_amplitude_mm must be > 0")
    amp_m = max_amplitude_mm / 1000.0
    accel_m_s2 = (2.0 * pi * frequency_hz) ** 2 * amp_m
    return accel_m_s2 * 1000.0


def plan_segment(
    distance_mm: float,
    entry_velocity_mm_s: float,
    exit_velocity_mm_s: float,
    limits: MotionLimits,
) -> MotionPlan:
    """
    Deterministic jerk-bounded trapezoidal solver.
    """
    if distance_mm <= 0.0:
        raise ValueError("distance_mm must be > 0")
    if limits.max_velocity_mm_s <= 0.0 or limits.max_accel_mm_s2 <= 0.0 or limits.max_jerk_mm_s3 <= 0.0:
        raise ValueError("limits must be positive")

    v0 = _clamp(entry_velocity_mm_s, 0.0, limits.max_velocity_mm_s)
    v1 = _clamp(exit_velocity_mm_s, 0.0, limits.max_velocity_mm_s)
    vmax = limits.max_velocity_mm_s
    amax = limits.max_accel_mm_s2
    jmax = limits.max_jerk_mm_s3

    def d_ramp(v_start: float, v_end: float) -> float:
        if v_end <= v_start:
            return 0.0
        return (v_end * v_end - v_start * v_start) / (2.0 * amax)

    d_to_vmax = d_ramp(v0, vmax) + d_ramp(v1, vmax)
    if d_to_vmax <= distance_mm:
        v_cruise = vmax
        d_cruise = distance_mm - d_to_vmax
    else:
        # Triangular profile: solve for peak velocity.
        v2 = max((2.0 * amax * distance_mm + v0 * v0 + v1 * v1) / 2.0, 0.0)
        v_cruise = min(vmax, sqrt(v2))
        d_cruise = 0.0

    t_accel = max(0.0, (v_cruise - v0) / amax)
    t_decel = max(0.0, (v_cruise - v1) / amax)
    t_cruise = d_cruise / max(v_cruise, 1e-9)

    # Jerk-limited onset/offset overhead.
    t_jerk = amax / jmax
    accel_time = t_accel + 2.0 * t_jerk
    decel_time = t_decel + 2.0 * t_jerk
    total = accel_time + t_cruise + decel_time

    return MotionPlan(
        distance_mm=distance_mm,
        entry_velocity_mm_s=v0,
        exit_velocity_mm_s=v1,
        cruise_velocity_mm_s=v_cruise,
        accel_time_s=accel_time,
        cruise_time_s=t_cruise,
        decel_time_s=decel_time,
        total_time_s=total,
        peak_accel_mm_s2=amax,
    )
