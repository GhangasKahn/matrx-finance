from __future__ import annotations

from legionforge.printer.gpr_bed_mesh import GPRConfig, ProbePoint
from legionforge.printer.omniforge_optimizer import (
    MachineLimits,
    OmniForgePhysicsOptimizer,
    OptimizationInput,
)


def _request(humidity_rh: float, z_height_mm: float = 8.0) -> OptimizationInput:
    return OptimizationInput(
        material="PLA",
        nozzle_temp_c=215.0,
        bed_temp_c=60.0,
        ambient_temp_c=25.0,
        humidity_rh=humidity_rh,
        layer_height_mm=0.2,
        nozzle_diameter_mm=0.4,
        line_width_mm=0.44,
        z_height_mm=z_height_mm,
        target="balanced",
    )


def test_optimizer_is_deterministic_for_identical_input() -> None:
    optimizer = OmniForgePhysicsOptimizer()
    limits = MachineLimits()
    first = optimizer.optimize(_request(humidity_rh=35.0), limits=limits)
    second = optimizer.optimize(_request(humidity_rh=35.0), limits=limits)
    assert first == second
    assert first.print_speed_mm_s > 0.0
    assert first.print_accel_mm_s2 > 0.0
    assert first.extrusion_factor > 0.0


def test_humidity_derates_speed_and_quality() -> None:
    optimizer = OmniForgePhysicsOptimizer()
    limits = MachineLimits()
    dry = optimizer.optimize(_request(humidity_rh=20.0), limits=limits)
    wet = optimizer.optimize(_request(humidity_rh=75.0), limits=limits)
    assert wet.print_speed_mm_s < dry.print_speed_mm_s
    assert wet.quality_score < dry.quality_score
    assert wet.risk_level in {"moderate", "high"}


def test_y_frequency_drops_with_higher_z_mass_estimate() -> None:
    optimizer = OmniForgePhysicsOptimizer()
    limits = MachineLimits(estimated_print_mass_at_z_max_kg=0.35, z_max_mm=225.0)
    low_z = optimizer.optimize(_request(humidity_rh=35.0, z_height_mm=5.0), limits=limits)
    high_z = optimizer.optimize(_request(humidity_rh=35.0, z_height_mm=210.0), limits=limits)
    assert high_z.input_shaper_freq_y_hz < low_z.input_shaper_freq_y_hz


def test_gpr_plan_and_prediction_cover_sparse_to_full_mesh() -> None:
    optimizer = OmniForgePhysicsOptimizer()
    config = GPRConfig(
        x_min=0.0,
        x_max=225.0,
        y_min=0.0,
        y_max=225.0,
        grid_x_points=10,
        grid_y_points=10,
    )
    planned = optimizer.plan_gpr_probe_points(probe_count=10, seed=1337, config=config)
    assert len(planned) == 10
    assert len(set(planned)) == 10

    probes = [
        ProbePoint(x=x, y=y, z=0.0008 * x + 0.0011 * y - 0.02)
        for x, y in planned
    ]
    predictions = optimizer.predict_gpr_mesh(probes=probes, confidence_sigma=3.0, config=config)
    assert len(predictions) == 100
    predicted_points = [row for row in predictions if not row.observed]
    assert len(predicted_points) == 90
