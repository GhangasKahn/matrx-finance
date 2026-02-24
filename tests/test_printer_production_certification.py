from __future__ import annotations

from legionforge.printer.gpr_bed_mesh import GPRPrediction
from legionforge.printer.omniforge_optimizer import (
    MachineLimits,
    OmniForgePhysicsOptimizer,
    OptimizationInput,
)
from legionforge.printer.production_certification import ZeroTrustProductionCertifier


def _profile() -> object:
    optimizer = OmniForgePhysicsOptimizer()
    return optimizer.optimize(
        OptimizationInput(
            material="PLA",
            nozzle_temp_c=215.0,
            bed_temp_c=60.0,
            ambient_temp_c=25.0,
            humidity_rh=30.0,
            layer_height_mm=0.2,
            nozzle_diameter_mm=0.4,
            line_width_mm=0.44,
            z_height_mm=8.0,
            target="quality",
        ),
        limits=MachineLimits(
            max_velocity_mm_s=240.0,
            max_accel_mm_s2=4500.0,
            max_volumetric_flow_mm3_s=12.0,
        ),
    )


def _mesh_predictions(stddev: float, span: float, count: int = 100) -> list[GPRPrediction]:
    half = span / 2.0
    out: list[GPRPrediction] = []
    for idx in range(count):
        x = float(idx % 10)
        y = float(idx // 10)
        out.append(
            GPRPrediction(
                x=x,
                y=y,
                mean_z=0.0,
                stddev_z=stddev,
                lower=-half,
                upper=half,
                observed=False,
            )
        )
    return out


def _telemetry(ext_std: float, bed_std: float, mcu_std: float) -> list[dict[str, object]]:
    ext_vals = [215.0 - ext_std, 215.0 + ext_std, 215.0 - ext_std, 215.0 + ext_std]
    bed_vals = [60.0 - bed_std, 60.0 + bed_std, 60.0 - bed_std, 60.0 + bed_std]
    rows: list[dict[str, object]] = []
    for value in ext_vals:
        rows.append({"heater": "extruder", "temp_c": value, "mcu_task_stddev": mcu_std})
    for value in bed_vals:
        rows.append({"heater": "heater_bed", "temp_c": value, "mcu_task_stddev": mcu_std})
    return rows


def test_certifier_passes_stable_production_case() -> None:
    certifier = ZeroTrustProductionCertifier()
    report = certifier.certify(
        profile=_profile(),
        telemetry_rows=_telemetry(ext_std=0.08, bed_std=0.06, mcu_std=0.0009),
        mesh_predictions=_mesh_predictions(stddev=0.006, span=0.030),
        mesh_coverage=0.999,
    )
    assert report.production_ready
    assert report.gating_score == 100.0
    assert report.capability.expected_dimensional_accuracy_mm <= 0.10
    assert report.capability.quality_tier in {"PRODUCTION", "CNC-LIKE"}


def test_certifier_fails_unstable_case() -> None:
    certifier = ZeroTrustProductionCertifier()
    report = certifier.certify(
        profile=_profile(),
        telemetry_rows=_telemetry(ext_std=1.1, bed_std=0.7, mcu_std=0.0045),
        mesh_predictions=_mesh_predictions(stddev=0.05, span=0.20),
        mesh_coverage=0.80,
    )
    assert not report.production_ready
    assert report.gating_score < 100.0
    failed = [gate.name for gate in report.gates if not gate.passed]
    assert "mesh_coverage" in failed
    assert "extruder_temp_stddev_c" in failed


def test_certifier_is_deterministic_for_identical_input() -> None:
    certifier = ZeroTrustProductionCertifier()
    kwargs = {
        "profile": _profile(),
        "telemetry_rows": _telemetry(ext_std=0.10, bed_std=0.08, mcu_std=0.0010),
        "mesh_predictions": _mesh_predictions(stddev=0.008, span=0.035),
        "mesh_coverage": 0.998,
    }
    first = certifier.certify(**kwargs)
    second = certifier.certify(**kwargs)
    assert first.production_ready == second.production_ready
    assert first.gating_score == second.gating_score
    assert first.metrics == second.metrics
    assert first.capability == second.capability
    assert first.recommendations == second.recommendations
