from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  ZERO-TRUST PHYSICS CORE :: BUILT FROM THE GROUND UP
"""

from dataclasses import dataclass
from math import pi
from typing import TYPE_CHECKING

from legionforge.printer.dynamic_z_expansion import (
    DynamicZExpansionCompensator,
    ThermalExpansionConfig,
)
from legionforge.printer.flow_compensation import (
    ExtrusionCompensationConfig,
    MATERIAL_LIBRARY,
    NonNewtonianExtrusionCompensator,
)
from legionforge.printer.resonance_control import (
    DynamicInputShaperController,
    DynamicShaperConfig,
    Neptune4ProStockModel,
)

if TYPE_CHECKING:
    from legionforge.printer.gpr_bed_mesh import GPRConfig, GPRPrediction, ProbePoint


TARGET_SPEED_SCALE = {"quality": 0.72, "balanced": 0.86, "speed": 0.97}
TARGET_RES_AMP_MM = {"quality": 0.020, "balanced": 0.030, "speed": 0.040}
MATERIAL_MAX_FLOW = {"PLA": 24.0, "PETG": 16.0}
MATERIAL_HUMIDITY_IDEAL = {"PLA": 30.0, "PETG": 20.0}
MATERIAL_HUMIDITY_CRITICAL = {"PLA": 55.0, "PETG": 45.0}
MATERIAL_BED_TEMP_REF = {"PLA": 20.0, "PETG": 70.0}


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


@dataclass(slots=True, frozen=True)
class MachineLimits:
    max_velocity_mm_s: float = 500.0
    max_accel_mm_s2: float = 12000.0
    max_volumetric_flow_mm3_s: float = 26.0
    z_max_mm: float = 225.0
    estimated_print_mass_at_z_max_kg: float = 0.35


@dataclass(slots=True, frozen=True)
class OptimizationInput:
    material: str
    nozzle_temp_c: float
    bed_temp_c: float
    ambient_temp_c: float
    humidity_rh: float
    layer_height_mm: float
    nozzle_diameter_mm: float = 0.4
    line_width_mm: float | None = None
    z_height_mm: float = 0.0
    target: str = "balanced"


@dataclass(slots=True, frozen=True)
class OptimizationProfile:
    material: str
    target: str
    quality_score: float
    confidence: float
    risk_level: str
    print_speed_mm_s: float
    outer_wall_speed_mm_s: float
    inner_wall_speed_mm_s: float
    infill_speed_mm_s: float
    travel_speed_mm_s: float
    print_accel_mm_s2: float
    wall_accel_mm_s2: float
    input_shaper_freq_x_hz: float
    input_shaper_freq_y_hz: float
    volumetric_flow_mm3_s: float
    extrusion_factor: float
    fan_speed_percent: int
    dynamic_z_offset_mm: float
    set_input_shaper_cmd: str
    set_flow_cmd: str
    set_z_offset_cmd: str
    notes: tuple[str, ...]


class OmniForgePhysicsOptimizer:
    def __init__(self, stock_model: Neptune4ProStockModel | None = None) -> None:
        self.stock_model = stock_model or Neptune4ProStockModel()

    def optimize(self, request: OptimizationInput, limits: MachineLimits | None = None) -> OptimizationProfile:
        machine = limits or MachineLimits()
        material = request.material.strip().upper()
        if material not in MATERIAL_LIBRARY:
            raise ValueError(f"unsupported material: {request.material}")
        if request.target not in TARGET_SPEED_SCALE:
            raise ValueError(f"unsupported target: {request.target}")
        if request.nozzle_diameter_mm <= 0.0:
            raise ValueError("nozzle_diameter_mm must be positive")
        if request.layer_height_mm <= 0.0:
            raise ValueError("layer_height_mm must be positive")
        if request.humidity_rh < 0.0 or request.humidity_rh > 100.0:
            raise ValueError("humidity_rh must be in [0, 100]")

        line_width_mm = request.line_width_mm
        if line_width_mm is None:
            line_width_mm = round(request.nozzle_diameter_mm * 1.10, 4)
        if line_width_mm <= 0.0:
            raise ValueError("line_width_mm must be positive")

        x_freq, y_freq = self._input_shaper_targets(
            z_height_mm=request.z_height_mm,
            z_max_mm=machine.z_max_mm,
            estimated_mass_kg=machine.estimated_print_mass_at_z_max_kg,
        )
        flow_cap = self._flow_capacity(material, request.humidity_rh, machine.max_volumetric_flow_mm3_s)
        section_mm2 = line_width_mm * request.layer_height_mm
        max_speed_by_flow = flow_cap / max(section_mm2, 1e-6)
        resonance_speed_cap = min(x_freq, y_freq) * 8.5
        base_speed = min(machine.max_velocity_mm_s, max_speed_by_flow, resonance_speed_cap)
        speed_scale = TARGET_SPEED_SCALE[request.target]
        print_speed = base_speed * speed_scale
        volumetric_flow = print_speed * section_mm2

        accel_cap = self._resonance_accel_limit(min(x_freq, y_freq), request.target)
        print_accel = min(machine.max_accel_mm_s2, accel_cap * (0.95 + 0.08 * speed_scale))
        wall_accel = print_accel * (0.60 if request.target == "quality" else 0.72)

        outer_scale = 0.50 if request.target == "quality" else 0.58
        outer_wall_speed = print_speed * outer_scale
        inner_wall_speed = print_speed * 0.84
        infill_speed = min(machine.max_velocity_mm_s, print_speed * 1.20)
        travel_speed = min(machine.max_velocity_mm_s, max(130.0, print_speed * 1.65))

        flow_comp = NonNewtonianExtrusionCompensator(
            ExtrusionCompensationConfig(
                nozzle_diameter_mm=request.nozzle_diameter_mm,
                reference_volumetric_flow_mm3_s=min(8.0, flow_cap),
            )
        )
        extrusion_factor = flow_comp.extrusion_factor(
            nozzle_temp_c=request.nozzle_temp_c,
            volumetric_flow_mm3_s=volumetric_flow,
            material_name=material,
        )

        z_comp = DynamicZExpansionCompensator(
            ThermalExpansionConfig(ambient_temp_c=request.ambient_temp_c)
        )
        z_offset = z_comp.compensated_z_offset_mm(request.nozzle_temp_c)
        quality_score, confidence, risk = self._quality_confidence(
            material=material,
            nozzle_temp_c=request.nozzle_temp_c,
            bed_temp_c=request.bed_temp_c,
            humidity_rh=request.humidity_rh,
            flow_mm3_s=volumetric_flow,
            flow_cap_mm3_s=flow_cap,
            y_freq_hz=y_freq,
        )
        fan_speed = self._fan_speed(material, request.humidity_rh, request.nozzle_temp_c)

        notes = (
            f"Flow-limited cap: {max_speed_by_flow:.2f}mm/s from {flow_cap:.2f}mm^3/s",
            f"Resonance-limited cap: {resonance_speed_cap:.2f}mm/s at min(freq)={min(x_freq, y_freq):.2f}Hz",
            f"Humidity-aware material limit engaged at RH={request.humidity_rh:.1f}%",
        )

        return OptimizationProfile(
            material=material,
            target=request.target,
            quality_score=quality_score,
            confidence=confidence,
            risk_level=risk,
            print_speed_mm_s=round(print_speed, 3),
            outer_wall_speed_mm_s=round(outer_wall_speed, 3),
            inner_wall_speed_mm_s=round(inner_wall_speed, 3),
            infill_speed_mm_s=round(infill_speed, 3),
            travel_speed_mm_s=round(travel_speed, 3),
            print_accel_mm_s2=round(print_accel, 3),
            wall_accel_mm_s2=round(wall_accel, 3),
            input_shaper_freq_x_hz=round(x_freq, 3),
            input_shaper_freq_y_hz=round(y_freq, 3),
            volumetric_flow_mm3_s=round(volumetric_flow, 3),
            extrusion_factor=round(extrusion_factor, 5),
            fan_speed_percent=fan_speed,
            dynamic_z_offset_mm=round(z_offset, 6),
            set_input_shaper_cmd=(
                f"SET_INPUT_SHAPER SHAPER_TYPE=mzv SHAPER_FREQ_X={x_freq:.3f} SHAPER_FREQ_Y={y_freq:.3f}"
            ),
            set_flow_cmd=flow_comp.gcode_m221_command(
                request.nozzle_temp_c,
                volumetric_flow,
                material,
            ),
            set_z_offset_cmd=z_comp.gcode_set_z_offset(request.nozzle_temp_c),
            notes=notes,
        )

    def plan_gpr_probe_points(
        self,
        probe_count: int = 10,
        seed: int = 1337,
        config: GPRConfig | None = None,
    ) -> list[tuple[float, float]]:
        from legionforge.printer.gpr_bed_mesh import GPRBedMeshModel, GPRConfig

        model = GPRBedMeshModel(config or GPRConfig())
        points = model.select_probe_locations(probe_count=probe_count, seed=seed)
        return [(float(p[0]), float(p[1])) for p in points]

    def predict_gpr_mesh(
        self,
        probes: list[ProbePoint],
        confidence_sigma: float = 3.0,
        config: GPRConfig | None = None,
    ) -> list[GPRPrediction]:
        from legionforge.printer.gpr_bed_mesh import GPRBedMeshModel, GPRConfig

        if len(probes) < 2:
            raise ValueError("at least two probes are required")
        model = GPRBedMeshModel(config or GPRConfig(confidence_sigma=confidence_sigma))
        model.fit(probes)
        return model.predict_full_mesh(confidence_sigma=confidence_sigma)

    def _input_shaper_targets(
        self,
        z_height_mm: float,
        z_max_mm: float,
        estimated_mass_kg: float,
    ) -> tuple[float, float]:
        x_axis, y_axis = self.stock_model.to_axis_profiles()
        controller = DynamicInputShaperController(
            DynamicShaperConfig(
                y_axis=y_axis,
                x_axis=x_axis,
                z_max_mm=z_max_mm,
                estimated_print_mass_at_z_max_kg=estimated_mass_kg,
            )
        )
        x_freq = controller.target_frequency_x_hz() or self.stock_model.x_baseline_freq_hz
        y_freq = controller.target_frequency_y_hz(z_height_mm=z_height_mm)
        return x_freq, y_freq

    def _flow_capacity(self, material: str, humidity_rh: float, machine_cap: float) -> float:
        base = MATERIAL_MAX_FLOW[material]
        ideal = MATERIAL_HUMIDITY_IDEAL[material]
        critical = MATERIAL_HUMIDITY_CRITICAL[material]
        if humidity_rh <= ideal:
            humidity_penalty = 0.0
        else:
            humidity_penalty = _clamp((humidity_rh - ideal) / (critical - ideal), 0.0, 1.0)
        moisture_derate = 1.0 - 0.35 * humidity_penalty
        return min(machine_cap, base * moisture_derate)

    def _resonance_accel_limit(self, min_freq_hz: float, target: str) -> float:
        amp_mm = TARGET_RES_AMP_MM[target]
        amp_m = amp_mm / 1000.0
        accel_m_s2 = (2.0 * pi * min_freq_hz) ** 2 * amp_m
        return accel_m_s2 * 1000.0

    def _fan_speed(self, material: str, humidity_rh: float, nozzle_temp_c: float) -> int:
        profile = MATERIAL_LIBRARY[material]
        base = 55.0 if material == "PLA" else 35.0
        humidity_boost = max(0.0, humidity_rh - MATERIAL_HUMIDITY_IDEAL[material]) * 0.9
        thermal_boost = max(0.0, nozzle_temp_c - profile.reference_temp_c) * 0.25
        return int(round(_clamp(base + humidity_boost + thermal_boost, 20.0, 100.0)))

    def _quality_confidence(
        self,
        material: str,
        nozzle_temp_c: float,
        bed_temp_c: float,
        humidity_rh: float,
        flow_mm3_s: float,
        flow_cap_mm3_s: float,
        y_freq_hz: float,
    ) -> tuple[float, float, str]:
        profile = MATERIAL_LIBRARY[material]
        thermal_error = _clamp(
            abs(nozzle_temp_c - profile.reference_temp_c) / 60.0,
            0.0,
            1.0,
        )
        humidity_penalty = _clamp(
            (humidity_rh - MATERIAL_HUMIDITY_IDEAL[material]) / 40.0,
            0.0,
            1.0,
        )
        bed_error = _clamp(
            abs(bed_temp_c - MATERIAL_BED_TEMP_REF[material]) / 40.0,
            0.0,
            1.0,
        )
        flow_stress = _clamp(flow_mm3_s / max(flow_cap_mm3_s, 1e-6), 0.0, 1.0)
        resonance_penalty = _clamp((40.0 - y_freq_hz) / 25.0, 0.0, 1.0)

        confidence = _clamp(
            0.98
            - 0.25 * thermal_error
            - 0.10 * bed_error
            - 0.25 * humidity_penalty
            - 0.20 * flow_stress
            - 0.20 * resonance_penalty,
            0.20,
            0.99,
        )
        quality_score = _clamp(100.0 * confidence, 0.0, 100.0)
        if quality_score >= 80.0:
            risk = "low"
        elif quality_score >= 65.0:
            risk = "moderate"
        else:
            risk = "high"
        return round(quality_score, 3), round(confidence, 5), risk
