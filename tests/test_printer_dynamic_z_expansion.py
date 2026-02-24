from __future__ import annotations

from legionforge.printer.dynamic_z_expansion import (
    DynamicZExpansionCompensator,
    ThermalExpansionConfig,
)


def test_thermal_expansion_formula_matches_reference() -> None:
    cfg = ThermalExpansionConfig(
        alpha_per_c=1.0e-5,
        effective_length_mm=20.0,
        ambient_temp_c=25.0,
        precision_digits=9,
    )
    comp = DynamicZExpansionCompensator(cfg)
    # ΔZ = α * L * (Tn - Ta) = 1e-5 * 20 * (225 - 25) = 0.04 mm
    assert comp.thermal_expansion_mm(225.0) == 0.04


def test_interpolated_expansion_is_linear_between_samples() -> None:
    cfg = ThermalExpansionConfig(
        alpha_per_c=1.0e-5,
        effective_length_mm=20.0,
        ambient_temp_c=20.0,
        table_min_temp_c=20.0,
        table_max_temp_c=30.0,
        table_step_c=10.0,
        precision_digits=9,
    )
    comp = DynamicZExpansionCompensator(cfg)
    # midpoint between 20 and 30 should be halfway in expansion.
    assert comp.interpolated_expansion_mm(25.0) == 0.001


def test_compensated_z_offset_respects_sign_and_clamp() -> None:
    cfg = ThermalExpansionConfig(
        alpha_per_c=1.0e-4,
        effective_length_mm=50.0,
        ambient_temp_c=20.0,
        table_min_temp_c=20.0,
        table_max_temp_c=320.0,
        table_step_c=10.0,
        compensation_sign=-1.0,
        max_abs_offset_mm=0.2,
        precision_digits=6,
    )
    comp = DynamicZExpansionCompensator(cfg)
    # raw thermal expansion here would be > 0.2mm, so it must clamp.
    assert comp.compensated_z_offset_mm(320.0) == -0.2


def test_gcode_output_is_deterministic() -> None:
    comp = DynamicZExpansionCompensator()
    cmd = comp.gcode_set_z_offset(220.0, move=True)
    assert cmd.startswith("SET_GCODE_OFFSET Z_ADJUST=")
    assert cmd.endswith(" MOVE=1")
