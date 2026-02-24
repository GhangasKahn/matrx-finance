from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  OMNIFORGE DISPLAY STACK :: COCKPIT INTELLIGENCE CORE
"""

from dataclasses import asdict, dataclass

from legionforge.printer.omniforge_optimizer import (
    MachineLimits,
    OmniForgePhysicsOptimizer,
    OptimizationInput,
)


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


def _fan_pwm(percent: float) -> int:
    return int(round(_clamp(percent, 0.0, 100.0) * 2.55))


MATERIAL_HUMIDITY_IDEAL = {"PLA": 30.0, "PETG": 20.0}
MATERIAL_HUMIDITY_CRITICAL = {"PLA": 55.0, "PETG": 45.0}


@dataclass(slots=True, frozen=True)
class CockpitRequest:
    material: str
    nozzle_temp_c: float
    bed_temp_c: float
    ambient_temp_c: float
    humidity_rh: float
    layer_height_mm: float
    nozzle_diameter_mm: float
    line_width_mm: float | None
    z_height_mm: float
    progress_pct: float
    target: str
    machine_max_velocity_mm_s: float
    machine_max_accel_mm_s2: float
    machine_max_volumetric_flow_mm3_s: float
    z_max_mm: float
    estimated_print_mass_at_z_max_kg: float


class OmniForgeScreenStack:
    def __init__(self, optimizer: OmniForgePhysicsOptimizer | None = None) -> None:
        self.optimizer = optimizer or OmniForgePhysicsOptimizer()

    def feature_catalog(self) -> dict[str, object]:
        return {
            "stack_name": "OmniForge Display Stack",
            "mission_mode": "zero_trust_operator_cockpit",
            "modules": [
                {
                    "id": "cockpit_health",
                    "title": "Live Health Envelope",
                    "capability": "Thermal, resonance, and print-quality risk fusion",
                },
                {
                    "id": "adaptive_actions",
                    "title": "Action Recommender",
                    "capability": "Safe, prioritized command plans with allowlisted execution",
                },
                {
                    "id": "material_intelligence",
                    "title": "Material Intelligence",
                    "capability": "Humidity-aware and temperature-aware tuning guidance",
                },
                {
                    "id": "phase_map",
                    "title": "Print Phase Map",
                    "capability": "First-layer, body, and tower phase controls by Z/progress",
                },
                {
                    "id": "flight_recorder",
                    "title": "Deterministic Flight Recorder",
                    "capability": "One-click state snapshots and postmortem-ready traces",
                },
                {
                    "id": "calibration_orchestrator",
                    "title": "Calibration Orchestrator",
                    "capability": "Executable macro programs for preflight, mesh, PID, and shutdown",
                },
                {
                    "id": "physics_audit",
                    "title": "Physics Audit Decomposition",
                    "capability": "Headroom decomposition for flow, accel, resonance, and confidence",
                },
            ],
            "operator_panels": [
                "Mission Control",
                "Thermal Twin",
                "Kinematic Envelope",
                "Material Advisor",
                "Command Deck",
            ],
        }

    def cockpit_state(self, request: CockpitRequest) -> dict[str, object]:
        profile = self._profile(request)
        quality = float(profile["quality_score"])
        humidity_risk = self._humidity_risk(request.material, request.humidity_rh)
        thermal_risk = self._thermal_risk(
            nozzle_temp_c=request.nozzle_temp_c,
            ambient_temp_c=request.ambient_temp_c,
        )
        resonance_risk = self._resonance_risk(float(profile["input_shaper_freq_y_hz"]))
        progress = _clamp(request.progress_pct, 0.0, 100.0)
        phase = self._phase(progress, request.z_height_mm, request.layer_height_mm)
        overall_risk = _clamp(
            (100.0 - quality) * 0.45
            + humidity_risk * 0.20
            + thermal_risk * 0.20
            + resonance_risk * 0.15,
            0.0,
            100.0,
        )

        return {
            "profile": profile,
            "phase": phase,
            "scores": {
                "quality_score": round(quality, 3),
                "humidity_risk": round(humidity_risk, 3),
                "thermal_risk": round(thermal_risk, 3),
                "resonance_risk": round(resonance_risk, 3),
                "overall_risk": round(overall_risk, 3),
                "overall_health": round(100.0 - overall_risk, 3),
            },
            "panels": {
                "mission_control": {
                    "target_mode": request.target,
                    "material": request.material,
                    "progress_pct": round(progress, 3),
                    "phase": phase,
                },
                "thermal_twin": {
                    "nozzle_temp_c": request.nozzle_temp_c,
                    "bed_temp_c": request.bed_temp_c,
                    "ambient_temp_c": request.ambient_temp_c,
                    "fan_speed_percent": int(profile["fan_speed_percent"]),
                    "dynamic_z_offset_mm": float(profile["dynamic_z_offset_mm"]),
                },
                "kinematic_envelope": {
                    "print_speed_mm_s": float(profile["print_speed_mm_s"]),
                    "print_accel_mm_s2": float(profile["print_accel_mm_s2"]),
                    "shaper_x_hz": float(profile["input_shaper_freq_x_hz"]),
                    "shaper_y_hz": float(profile["input_shaper_freq_y_hz"]),
                },
                "material_advisor": {
                    "humidity_rh": request.humidity_rh,
                    "extrusion_factor": float(profile["extrusion_factor"]),
                    "volumetric_flow_mm3_s": float(profile["volumetric_flow_mm3_s"]),
                },
            },
        }

    def recommend_actions(self, request: CockpitRequest) -> list[dict[str, object]]:
        profile = self._profile(request)
        action_map = self._action_command_map(request, profile)
        recommendations: list[dict[str, object]] = []

        quality = float(profile["quality_score"])
        humidity_risk = self._humidity_risk(request.material, request.humidity_rh)
        thermal_risk = self._thermal_risk(
            nozzle_temp_c=request.nozzle_temp_c,
            ambient_temp_c=request.ambient_temp_c,
        )
        resonance_risk = self._resonance_risk(float(profile["input_shaper_freq_y_hz"]))
        overall_risk = _clamp(
            (100.0 - quality) * 0.45
            + humidity_risk * 0.20
            + thermal_risk * 0.20
            + resonance_risk * 0.15,
            0.0,
            100.0,
        )
        progress = _clamp(request.progress_pct, 0.0, 100.0)
        phase = self._phase(progress, request.z_height_mm, request.layer_height_mm)

        recommendations.append(
            {
                "action_id": "sync_profile_now",
                "title": "Sync Full Profile",
                "priority": 95,
                "reason": "Align firmware state with current physics model",
                "commands": action_map["sync_profile_now"],
            }
        )
        recommendations.append(
            {
                "action_id": "refresh_input_shaper",
                "title": "Refresh Input Shaper",
                "priority": 85,
                "reason": "Re-apply shaper frequencies for current mass envelope",
                "commands": action_map["refresh_input_shaper"],
            }
        )

        if phase == "first_layer":
            recommendations.append(
                {
                    "action_id": "first_layer_precision",
                    "title": "First Layer Precision",
                    "priority": 98,
                    "reason": "Reduce velocity and enforce thermal Z compensation",
                    "commands": action_map["first_layer_precision"],
                }
            )
        if humidity_risk >= 40.0:
            recommendations.append(
                {
                    "action_id": "humidity_recovery",
                    "title": "Humidity Recovery",
                    "priority": 90,
                    "reason": "Raise airflow and derate throughput under moisture load",
                    "commands": action_map["humidity_recovery"],
                }
            )
        if quality < 70.0:
            recommendations.append(
                {
                    "action_id": "quality_stabilize",
                    "title": "Quality Stabilize",
                    "priority": 92,
                    "reason": "Immediate kinematic derate for defect containment",
                    "commands": action_map["quality_stabilize"],
                }
            )
        if quality > 85.0 and phase not in {"first_layer", "tower_high_risk"}:
            recommendations.append(
                {
                    "action_id": "speed_burst_safe",
                    "title": "Safe Speed Burst",
                    "priority": 70,
                    "reason": "Controlled +5% speed with accel cap",
                    "commands": action_map["speed_burst_safe"],
                }
            )
        if thermal_risk >= 60.0:
            recommendations.append(
                {
                    "action_id": "thermal_stabilize",
                    "title": "Thermal Stabilize",
                    "priority": 91,
                    "reason": "Derate kinematics and increase airflow under thermal stress",
                    "commands": action_map["thermal_stabilize"],
                }
            )
        if resonance_risk >= 55.0:
            recommendations.append(
                {
                    "action_id": "resonance_safety",
                    "title": "Resonance Safety",
                    "priority": 89,
                    "reason": "Apply conservative accel/speed limits and refresh shaper",
                    "commands": action_map["resonance_safety"],
                }
            )
        if overall_risk >= 70.0:
            recommendations.append(
                {
                    "action_id": "run_zt_audit",
                    "title": "Run Zero-Trust Audit",
                    "priority": 96,
                    "reason": "Execute deterministic preflight audit under high composite risk",
                    "commands": action_map["run_zt_audit"],
                }
            )
        if overall_risk >= 92.0:
            recommendations.append(
                {
                    "action_id": "emergency_stop",
                    "title": "Emergency Stop",
                    "priority": 100,
                    "reason": "Composite risk exceeded hard-stop threshold",
                    "commands": action_map["emergency_stop"],
                }
            )

        recommendations = sorted(recommendations, key=lambda item: item["priority"], reverse=True)
        return recommendations

    def action_commands(
        self,
        request: CockpitRequest,
        action_id: str,
    ) -> list[str]:
        profile = self._profile(request)
        action_map = self._action_command_map(request, profile)
        if action_id not in action_map:
            raise ValueError(f"unknown action_id: {action_id}")
        return action_map[action_id]

    def _action_command_map(
        self,
        request: CockpitRequest,
        profile: dict[str, object],
    ) -> dict[str, list[str]]:
        base_speed = float(profile["print_speed_mm_s"])
        base_accel = float(profile["print_accel_mm_s2"])
        base_fan_pwm = _fan_pwm(float(profile["fan_speed_percent"]))
        z_cmd = str(profile["set_z_offset_cmd"]).replace(" MOVE=1", " MOVE=0")
        flow_cmd = str(profile["set_flow_cmd"])
        shaper_cmd = str(profile["set_input_shaper_cmd"])

        return {
            "sync_profile_now": [
                f"SET_GCODE_VARIABLE MACRO=AETHER_STATE VARIABLE=ambient_rh VALUE={request.humidity_rh:.2f}",
                (
                    f"SET_GCODE_VARIABLE MACRO=AETHER_STATE VARIABLE=ambient_temp "
                    f"VALUE={request.ambient_temp_c:.2f}"
                ),
                (
                    "OMNIFORGE_SHAPER_MASS "
                    f"MASS={request.estimated_print_mass_at_z_max_kg:.4f}"
                ),
                f"SET_VELOCITY_LIMIT VELOCITY={base_speed:.3f} ACCEL={base_accel:.3f}",
                shaper_cmd,
                flow_cmd,
                z_cmd,
                f"M106 S{base_fan_pwm}",
                "OMNIFORGE_SHAPER_STATUS",
            ],
            "refresh_input_shaper": [shaper_cmd, "OMNIFORGE_SHAPER_STATUS"],
            "first_layer_precision": [
                f"SET_VELOCITY_LIMIT VELOCITY={base_speed * 0.65:.3f} ACCEL={base_accel * 0.70:.3f}",
                z_cmd,
                flow_cmd,
            ],
            "humidity_recovery": [
                f"M106 S{max(base_fan_pwm, 220)}",
                f"SET_VELOCITY_LIMIT VELOCITY={base_speed * 0.88:.3f} ACCEL={base_accel * 0.82:.3f}",
                flow_cmd,
            ],
            "quality_stabilize": [
                f"SET_VELOCITY_LIMIT VELOCITY={base_speed * 0.90:.3f} ACCEL={base_accel * 0.85:.3f}",
                shaper_cmd,
            ],
            "speed_burst_safe": [
                f"SET_VELOCITY_LIMIT VELOCITY={base_speed * 1.05:.3f} ACCEL={base_accel * 1.03:.3f}",
            ],
            "thermal_stabilize": [
                "M106 S255",
                f"SET_VELOCITY_LIMIT VELOCITY={base_speed * 0.75:.3f} ACCEL={base_accel * 0.72:.3f}",
                (
                    "SET_HEATER_TEMPERATURE HEATER=extruder "
                    f"TARGET={_clamp(request.nozzle_temp_c - 8.0, 160.0, 330.0):.2f}"
                ),
                (
                    "SET_HEATER_TEMPERATURE HEATER=heater_bed "
                    f"TARGET={_clamp(request.bed_temp_c - 5.0, 20.0, 120.0):.2f}"
                ),
            ],
            "resonance_safety": [
                f"SET_VELOCITY_LIMIT VELOCITY={base_speed * 0.80:.3f} ACCEL={base_accel * 0.74:.3f}",
                shaper_cmd,
                "OMNIFORGE_SHAPER_STATUS",
            ],
            "run_zt_audit": [
                "OMNIFORGE_ZERO_TRUST_AUDIT",
                "OMNIFORGE_SHAPER_STATUS",
                "AETHER_STATUS",
            ],
            "emergency_stop": [
                "M112",
            ],
        }

    def _profile(self, request: CockpitRequest) -> dict[str, object]:
        profile = self.optimizer.optimize(
            OptimizationInput(
                material=request.material,
                nozzle_temp_c=request.nozzle_temp_c,
                bed_temp_c=request.bed_temp_c,
                ambient_temp_c=request.ambient_temp_c,
                humidity_rh=request.humidity_rh,
                layer_height_mm=request.layer_height_mm,
                nozzle_diameter_mm=request.nozzle_diameter_mm,
                line_width_mm=request.line_width_mm,
                z_height_mm=request.z_height_mm,
                target=request.target,
            ),
            limits=MachineLimits(
                max_velocity_mm_s=request.machine_max_velocity_mm_s,
                max_accel_mm_s2=request.machine_max_accel_mm_s2,
                max_volumetric_flow_mm3_s=request.machine_max_volumetric_flow_mm3_s,
                z_max_mm=request.z_max_mm,
                estimated_print_mass_at_z_max_kg=request.estimated_print_mass_at_z_max_kg,
            ),
        )
        return asdict(profile)

    def _phase(self, progress_pct: float, z_height_mm: float, layer_height_mm: float) -> str:
        first_layer_zone = max(layer_height_mm * 2.2, 0.45)
        if z_height_mm <= first_layer_zone:
            return "first_layer"
        if z_height_mm >= 150.0 or progress_pct >= 85.0:
            return "tower_high_risk"
        if progress_pct >= 50.0:
            return "body_cruise"
        return "stabilization"

    def _humidity_risk(self, material: str, humidity_rh: float) -> float:
        key = material.strip().upper()
        ideal = MATERIAL_HUMIDITY_IDEAL.get(key, 30.0)
        critical = MATERIAL_HUMIDITY_CRITICAL.get(key, 50.0)
        if humidity_rh <= ideal:
            return 0.0
        return _clamp(((humidity_rh - ideal) / (critical - ideal)) * 100.0, 0.0, 100.0)

    def _thermal_risk(self, nozzle_temp_c: float, ambient_temp_c: float) -> float:
        delta = nozzle_temp_c - ambient_temp_c
        return _clamp((delta - 150.0) * 0.60, 0.0, 100.0)

    def _resonance_risk(self, y_freq_hz: float) -> float:
        return _clamp((40.0 - y_freq_hz) * 3.0, 0.0, 100.0)
