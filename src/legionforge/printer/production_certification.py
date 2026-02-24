from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  PRODUCTION CERTIFICATION :: ZERO-TRUST PHYSICS GATE
"""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from statistics import mean, pstdev
from typing import Iterable

from legionforge.printer.gpr_bed_mesh import GPRPrediction
from legionforge.printer.omniforge_optimizer import OptimizationProfile


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


def _safe_stddev(values: Iterable[float], fail_value: float) -> float:
    series = [float(v) for v in values]
    if len(series) < 2:
        return fail_value
    return float(pstdev(series))


def _safe_mean(values: Iterable[float], default: float) -> float:
    series = [float(v) for v in values]
    if not series:
        return default
    return float(mean(series))


@dataclass(slots=True, frozen=True)
class ProductionThresholds:
    min_quality_score: float = 65.0
    min_profile_confidence: float = 0.65
    max_extruder_stddev_c: float = 0.35
    max_bed_stddev_c: float = 0.30
    max_mcu_task_stddev: float = 0.0015
    max_mesh_stddev_mm: float = 0.020
    max_mesh_span_mm: float = 0.060
    min_mesh_coverage: float = 0.997
    max_abs_dynamic_z_offset_mm: float = 0.180


@dataclass(slots=True, frozen=True)
class ProductionGate:
    name: str
    observed: float
    threshold: float
    passed: bool
    severity: str
    detail: str


@dataclass(slots=True, frozen=True)
class ProductionMetrics:
    quality_score: float
    profile_confidence: float
    extruder_temp_stddev_c: float
    bed_temp_stddev_c: float
    mcu_task_stddev: float
    mesh_max_stddev_mm: float
    mesh_max_span_mm: float
    mesh_coverage: float
    abs_dynamic_z_offset_mm: float


@dataclass(slots=True, frozen=True)
class CapabilityCard:
    expected_dimensional_accuracy_mm: float
    expected_first_layer_success_pct: float
    recommended_print_speed_mm_s: float
    recommended_print_accel_mm_s2: float
    recommended_volumetric_flow_mm3_s: float
    quality_tier: str


@dataclass(slots=True, frozen=True)
class ProductionCertificationReport:
    produced_at_utc: str
    production_ready: bool
    gating_score: float
    metrics: ProductionMetrics
    capability: CapabilityCard
    gates: tuple[ProductionGate, ...]
    recommendations: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return asdict(self)

    def to_markdown(self) -> str:
        lines = [
            "# OmniForge Production Certification",
            "",
            f"- Produced at (UTC): `{self.produced_at_utc}`",
            f"- Production ready: `{'YES' if self.production_ready else 'NO'}`",
            f"- Gate score: `{self.gating_score:.2f}%`",
            f"- Quality tier: `{self.capability.quality_tier}`",
            "",
            "## Capability Card",
            f"- Expected dimensional accuracy: `{self.capability.expected_dimensional_accuracy_mm:.4f} mm`",
            f"- Expected first-layer success: `{self.capability.expected_first_layer_success_pct:.2f}%`",
            f"- Recommended speed: `{self.capability.recommended_print_speed_mm_s:.2f} mm/s`",
            f"- Recommended accel: `{self.capability.recommended_print_accel_mm_s2:.2f} mm/s^2`",
            f"- Recommended volumetric flow: `{self.capability.recommended_volumetric_flow_mm3_s:.3f} mm^3/s`",
            "",
            "## Gates",
        ]
        for gate in self.gates:
            state = "PASS" if gate.passed else "FAIL"
            lines.append(
                f"- {gate.name}: `{state}` | observed `{gate.observed:.6f}` "
                f"vs threshold `{gate.threshold:.6f}` ({gate.detail})"
            )
        if self.recommendations:
            lines.extend(["", "## Recommendations", *[f"- {item}" for item in self.recommendations]])
        return "\n".join(lines) + "\n"


class ZeroTrustProductionCertifier:
    def __init__(self, thresholds: ProductionThresholds | None = None) -> None:
        self.thresholds = thresholds or ProductionThresholds()

    def certify(
        self,
        profile: OptimizationProfile,
        telemetry_rows: list[dict[str, object]],
        mesh_predictions: list[GPRPrediction],
        mesh_coverage: float,
        first_layer_success_rate: float | None = None,
        dimensional_error_mm: float | None = None,
    ) -> ProductionCertificationReport:
        ext_std = _safe_stddev(
            (float(v["temp_c"]) for v in telemetry_rows if v.get("heater") == "extruder" and v.get("temp_c") is not None),
            fail_value=9.999,
        )
        bed_std = _safe_stddev(
            (float(v["temp_c"]) for v in telemetry_rows if v.get("heater") == "heater_bed" and v.get("temp_c") is not None),
            fail_value=9.999,
        )
        mcu_std = _safe_mean(
            (float(v["mcu_task_stddev"]) for v in telemetry_rows if v.get("mcu_task_stddev") is not None),
            default=9.999,
        )

        if mesh_predictions:
            mesh_std_max = max(float(row.stddev_z) for row in mesh_predictions)
            mesh_span_max = max(float(row.upper - row.lower) for row in mesh_predictions)
        else:
            mesh_std_max = 9.999
            mesh_span_max = 9.999

        quality_score = float(profile.quality_score)
        profile_confidence = float(profile.confidence)
        abs_z_offset = abs(float(profile.dynamic_z_offset_mm))

        gates = (
            self._min_gate(
                "quality_score",
                quality_score,
                self.thresholds.min_quality_score,
                "critical",
                "optimizer quality envelope",
            ),
            self._min_gate(
                "profile_confidence",
                profile_confidence,
                self.thresholds.min_profile_confidence,
                "critical",
                "optimizer confidence envelope",
            ),
            self._max_gate(
                "extruder_temp_stddev_c",
                ext_std,
                self.thresholds.max_extruder_stddev_c,
                "critical",
                "heater stability",
            ),
            self._max_gate(
                "bed_temp_stddev_c",
                bed_std,
                self.thresholds.max_bed_stddev_c,
                "critical",
                "bed thermal drift",
            ),
            self._max_gate(
                "mcu_task_stddev",
                mcu_std,
                self.thresholds.max_mcu_task_stddev,
                "high",
                "scheduler jitter",
            ),
            self._max_gate(
                "mesh_max_stddev_mm",
                mesh_std_max,
                self.thresholds.max_mesh_stddev_mm,
                "critical",
                "topology uncertainty",
            ),
            self._max_gate(
                "mesh_max_span_mm",
                mesh_span_max,
                self.thresholds.max_mesh_span_mm,
                "high",
                "3-sigma confidence width",
            ),
            self._min_gate(
                "mesh_coverage",
                mesh_coverage,
                self.thresholds.min_mesh_coverage,
                "critical",
                "heldout confidence hit-rate",
            ),
            self._max_gate(
                "abs_dynamic_z_offset_mm",
                abs_z_offset,
                self.thresholds.max_abs_dynamic_z_offset_mm,
                "high",
                "thermal compensation stability",
            ),
        )

        pass_count = sum(1 for gate in gates if gate.passed)
        gating_score = round(100.0 * pass_count / len(gates), 3)
        production_ready = pass_count == len(gates)

        expected_dim_error = dimensional_error_mm
        if expected_dim_error is None:
            expected_dim_error = self._estimate_dimensional_error(
                quality_score=quality_score,
                profile_confidence=profile_confidence,
                extruder_std=ext_std,
                bed_std=bed_std,
                mesh_std=mesh_std_max,
                mesh_coverage=mesh_coverage,
                z_offset_abs=abs_z_offset,
            )

        first_layer_success = first_layer_success_rate
        if first_layer_success is None:
            first_layer_success = self._estimate_first_layer_success(
                quality_score=quality_score,
                mesh_coverage=mesh_coverage,
                mesh_span_max=mesh_span_max,
                bed_std=bed_std,
            )

        quality_tier = self._quality_tier(
            production_ready=production_ready,
            quality_score=quality_score,
            expected_dimensional_error_mm=expected_dim_error,
        )

        metrics = ProductionMetrics(
            quality_score=round(quality_score, 3),
            profile_confidence=round(profile_confidence, 5),
            extruder_temp_stddev_c=round(ext_std, 6),
            bed_temp_stddev_c=round(bed_std, 6),
            mcu_task_stddev=round(mcu_std, 6),
            mesh_max_stddev_mm=round(mesh_std_max, 6),
            mesh_max_span_mm=round(mesh_span_max, 6),
            mesh_coverage=round(mesh_coverage, 6),
            abs_dynamic_z_offset_mm=round(abs_z_offset, 6),
        )
        capability = CapabilityCard(
            expected_dimensional_accuracy_mm=round(expected_dim_error, 6),
            expected_first_layer_success_pct=round(first_layer_success, 3),
            recommended_print_speed_mm_s=round(float(profile.print_speed_mm_s), 3),
            recommended_print_accel_mm_s2=round(float(profile.print_accel_mm_s2), 3),
            recommended_volumetric_flow_mm3_s=round(float(profile.volumetric_flow_mm3_s), 3),
            quality_tier=quality_tier,
        )

        recommendations = tuple(self._recommendations(gates, quality_tier))
        return ProductionCertificationReport(
            produced_at_utc=datetime.now(UTC).isoformat(),
            production_ready=production_ready,
            gating_score=gating_score,
            metrics=metrics,
            capability=capability,
            gates=gates,
            recommendations=recommendations,
        )

    def _max_gate(
        self,
        name: str,
        observed: float,
        threshold: float,
        severity: str,
        detail: str,
    ) -> ProductionGate:
        return ProductionGate(
            name=name,
            observed=float(observed),
            threshold=float(threshold),
            passed=float(observed) <= float(threshold),
            severity=severity,
            detail=detail,
        )

    def _min_gate(
        self,
        name: str,
        observed: float,
        threshold: float,
        severity: str,
        detail: str,
    ) -> ProductionGate:
        return ProductionGate(
            name=name,
            observed=float(observed),
            threshold=float(threshold),
            passed=float(observed) >= float(threshold),
            severity=severity,
            detail=detail,
        )

    def _estimate_dimensional_error(
        self,
        quality_score: float,
        profile_confidence: float,
        extruder_std: float,
        bed_std: float,
        mesh_std: float,
        mesh_coverage: float,
        z_offset_abs: float,
    ) -> float:
        base_mm = 0.035
        thermal_penalty = 0.06 * extruder_std + 0.08 * bed_std
        mesh_penalty = 0.75 * mesh_std + 0.35 * max(0.0, 0.997 - mesh_coverage)
        z_penalty = 0.25 * z_offset_abs
        confidence_penalty = 0.08 * (1.0 - _clamp(profile_confidence, 0.0, 1.0))
        quality_bonus = 0.03 * (1.0 - _clamp(quality_score / 100.0, 0.0, 1.0))
        estimate = base_mm + thermal_penalty + mesh_penalty + z_penalty + confidence_penalty + quality_bonus
        return _clamp(estimate, 0.025, 0.300)

    def _estimate_first_layer_success(
        self,
        quality_score: float,
        mesh_coverage: float,
        mesh_span_max: float,
        bed_std: float,
    ) -> float:
        score = 92.0
        score += 0.06 * (quality_score - 70.0)
        score += 6.0 * (mesh_coverage - 0.95)
        score -= 180.0 * max(0.0, mesh_span_max - 0.030)
        score -= 10.0 * max(0.0, bed_std - 0.15)
        return _clamp(score, 50.0, 99.9)

    def _quality_tier(
        self,
        production_ready: bool,
        quality_score: float,
        expected_dimensional_error_mm: float,
    ) -> str:
        if production_ready and quality_score >= 88.0 and expected_dimensional_error_mm <= 0.055:
            return "CNC-LIKE"
        if production_ready:
            return "PRODUCTION"
        if quality_score >= 70.0:
            return "PILOT"
        return "LAB"

    def _recommendations(self, gates: tuple[ProductionGate, ...], quality_tier: str) -> list[str]:
        recs: list[str] = []
        failed = [gate for gate in gates if not gate.passed]
        for gate in failed:
            if gate.name == "extruder_temp_stddev_c":
                recs.append("Retune extruder PID and verify thermistor retention torque.")
            elif gate.name == "bed_temp_stddev_c":
                recs.append("Retune bed PID and increase bed soak before probing.")
            elif gate.name == "mcu_task_stddev":
                recs.append("Reduce host load and verify real-time priority for klippy services.")
            elif gate.name == "mesh_max_stddev_mm":
                recs.append("Increase sparse probe count and repeat mesh at thermal equilibrium.")
            elif gate.name == "mesh_coverage":
                recs.append("Recompute GPR length scales from fresh full-bed calibration samples.")
            elif gate.name == "abs_dynamic_z_offset_mm":
                recs.append("Review heatbreak expansion model constants (alpha, effective length).")
            elif gate.name == "quality_score":
                recs.append("Lower speed target to balanced/quality and re-run certification.")
            elif gate.name == "profile_confidence":
                recs.append("Collect more telemetry and reduce material humidity variance.")
            elif gate.name == "mesh_max_span_mm":
                recs.append("Increase mesh data density in high-curvature bed regions.")

        if not failed:
            recs.append("Certification gates cleared. Freeze profile and mark printer as production-ready.")
            if quality_tier == "CNC-LIKE":
                recs.append("Hold current envelope; only increase speed with new certification evidence.")
        return recs
