from __future__ import annotations

from legionforge.firmware_mcu import (
    MotionLimits,
    Q16_16,
    ThermalRunawayGuard,
    plan_segment,
    resonance_safe_accel,
)


def test_q16_16_math_is_deterministic() -> None:
    a = Q16_16.from_float(1.25)
    b = Q16_16.from_float(0.50)
    assert (a + b).to_float() == 1.75
    assert (a - b).to_float() == 0.75
    assert (a * b).to_float() == 0.625
    assert (a / b).to_float() == 2.5


def test_q16_16_divide_by_zero_raises() -> None:
    one = Q16_16.from_int(1)
    zero = Q16_16.from_int(0)
    try:
        _ = one / zero
    except ZeroDivisionError:
        pass
    else:  # pragma: no cover
        raise AssertionError("expected ZeroDivisionError")


def test_resonance_safe_accel_is_positive() -> None:
    accel = resonance_safe_accel(frequency_hz=35.0, max_amplitude_mm=0.03)
    assert accel > 0.0
    assert accel < 20000.0


def test_plan_segment_returns_valid_timing() -> None:
    plan = plan_segment(
        distance_mm=25.0,
        entry_velocity_mm_s=20.0,
        exit_velocity_mm_s=15.0,
        limits=MotionLimits(
            max_velocity_mm_s=300.0,
            max_accel_mm_s2=5000.0,
            max_jerk_mm_s3=25000.0,
        ),
    )
    assert plan.total_time_s > 0.0
    assert plan.accel_time_s >= 0.0
    assert plan.decel_time_s >= 0.0
    assert plan.cruise_velocity_mm_s >= max(plan.entry_velocity_mm_s, plan.exit_velocity_mm_s)


def test_thermal_guard_detects_runaway_when_target_off() -> None:
    guard = ThermalRunawayGuard()
    first = guard.evaluate(
        now_s=1.0,
        current_temp_c=60.0,
        target_temp_c=0.0,
        heater_power_w=0.0,
    )
    second = guard.evaluate(
        now_s=2.0,
        current_temp_c=60.2,
        target_temp_c=0.0,
        heater_power_w=0.0,
    )
    assert not first.failsafe
    assert second.failsafe
    assert second.reason == "runaway_rise_while_target_off"
