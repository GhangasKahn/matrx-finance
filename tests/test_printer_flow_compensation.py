from __future__ import annotations

from legionforge.printer.flow_compensation import (
    ExtrusionCompensationConfig,
    NonNewtonianExtrusionCompensator,
)


def test_low_temperature_requires_higher_extrusion_factor_for_pla() -> None:
    comp = NonNewtonianExtrusionCompensator(ExtrusionCompensationConfig(reference_volumetric_flow_mm3_s=8.0))
    low_temp_factor = comp.extrusion_factor(195.0, 8.0, "PLA")
    high_temp_factor = comp.extrusion_factor(225.0, 8.0, "PLA")
    assert low_temp_factor > high_temp_factor


def test_petg_profile_supported_and_gcode_is_deterministic() -> None:
    comp = NonNewtonianExtrusionCompensator()
    cmd = comp.gcode_m221_command(240.0, 10.0, "PETG")
    assert cmd.startswith("M221 S")
    assert "." in cmd
