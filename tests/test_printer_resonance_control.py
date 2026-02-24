from __future__ import annotations

from legionforge.printer.resonance_control import (
    DynamicInputShaperController,
    DynamicShaperConfig,
    Neptune4ProStockModel,
    estimate_print_mass_from_z,
    natural_frequency_hz,
    pole_zero_cancellation,
)


def test_stock_model_profiles_produce_expected_baseline_frequencies() -> None:
    x_axis, y_axis = Neptune4ProStockModel().to_axis_profiles()
    x_fn = natural_frequency_hz(x_axis.stiffness_n_per_m, x_axis.moving_mass_kg)
    y_fn = natural_frequency_hz(y_axis.stiffness_n_per_m, y_axis.moving_mass_kg)
    assert abs(x_fn - 52.0) < 1e-9
    assert abs(y_fn - 38.0) < 1e-9


def test_pole_zero_frequency_drops_with_extra_mass() -> None:
    _, y_axis = Neptune4ProStockModel().to_axis_profiles()
    baseline = pole_zero_cancellation(y_axis, extra_mass_kg=0.0)
    loaded = pole_zero_cancellation(y_axis, extra_mass_kg=0.30)
    assert loaded.natural_frequency_hz < baseline.natural_frequency_hz


def test_estimate_print_mass_from_z_is_linear_and_clamped() -> None:
    assert estimate_print_mass_from_z(0.0, 225.0, 0.36) == 0.0
    assert abs(estimate_print_mass_from_z(112.5, 225.0, 0.36) - 0.18) < 1e-12
    assert estimate_print_mass_from_z(300.0, 225.0, 0.36) == 0.36


def test_dynamic_controller_step_has_interval_gate_and_step_limit() -> None:
    x_axis, y_axis = Neptune4ProStockModel().to_axis_profiles()
    controller = DynamicInputShaperController(
        DynamicShaperConfig(
            y_axis=y_axis,
            x_axis=x_axis,
            z_max_mm=225.0,
            estimated_print_mass_at_z_max_kg=0.40,
            max_freq_step_hz_per_update=0.5,
            min_update_interval_s=2.0,
        )
    )

    # First call applies.
    fx0, fy0 = controller.step(now_s=0.0, z_height_mm=0.0)
    assert fx0 is not None
    assert fy0 is not None

    # Interval gate should block immediate next call.
    fx1, fy1 = controller.step(now_s=0.5, z_height_mm=200.0)
    assert fx1 is None
    assert fy1 is None

    # After enough time, update applies with bounded step size.
    fx2, fy2 = controller.step(now_s=2.5, z_height_mm=200.0)
    assert fx2 is not None
    assert fy2 is not None
    assert abs(fy2 - fy0) <= 0.5 + 1e-12


def test_set_input_shaper_command_format() -> None:
    x_axis, y_axis = Neptune4ProStockModel().to_axis_profiles()
    controller = DynamicInputShaperController(DynamicShaperConfig(y_axis=y_axis, x_axis=x_axis))
    cmd = controller.build_set_input_shaper_command(51.23456, 35.98765)
    assert cmd.startswith("SET_INPUT_SHAPER SHAPER_TYPE=")
    assert "SHAPER_FREQ_X=51.235" in cmd
    assert "SHAPER_FREQ_Y=35.988" in cmd
