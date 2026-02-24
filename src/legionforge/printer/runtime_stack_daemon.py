from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  AUTONOMOUS RUNTIME CONTROL LOOP (MOONRAKER -> PHYSICS -> KLIPPER)
"""

import json
import logging
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass

from legionforge.printer.omniforge_optimizer import (
    MachineLimits,
    OmniForgePhysicsOptimizer,
    OptimizationInput,
)


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


@dataclass(slots=True, frozen=True)
class OmniForgeRuntimeConfig:
    host: str = "127.0.0.1"
    port: int = 7125
    interval_s: float = 3.0
    min_apply_interval_s: float = 5.0
    material: str = "PLA"
    target: str = "balanced"
    ambient_temp_c: float = 25.0
    humidity_rh: float = 45.0
    layer_height_mm: float = 0.2
    nozzle_diameter_mm: float = 0.4
    line_width_mm: float = 0.44
    z_max_mm: float = 225.0
    full_height_mass_kg: float = 0.35
    max_velocity_mm_s: float = 500.0
    max_accel_mm_s2: float = 12000.0
    max_volumetric_flow_mm3_s: float = 26.0
    min_quality_score: float = 65.0
    apply_when_idle: bool = False
    request_timeout_s: float = 6.0
    speed_step_threshold: float = 2.0
    accel_step_threshold: float = 60.0
    shaper_step_threshold: float = 0.15
    z_offset_step_threshold: float = 0.002
    flow_step_threshold_pct: float = 0.25


class MoonrakerClient:
    def __init__(self, host: str, port: int, timeout_s: float = 6.0) -> None:
        self.base = f"http://{host}:{port}"
        self.timeout_s = timeout_s

    def objects_query(self, object_names: list[str]) -> dict[str, object]:
        query = "&".join(object_names)
        url = f"{self.base}/printer/objects/query?{query}"
        with urllib.request.urlopen(url, timeout=self.timeout_s) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return payload

    def send_gcode(self, command: str) -> dict[str, object]:
        qs = urllib.parse.urlencode({"script": command})
        url = f"{self.base}/printer/gcode/script?{qs}"
        req = urllib.request.Request(url, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout_s) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return payload


class OmniForgeRuntimeDaemon:
    def __init__(
        self,
        config: OmniForgeRuntimeConfig,
        moonraker: MoonrakerClient | None = None,
        optimizer: OmniForgePhysicsOptimizer | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self.config = config
        self.moonraker = moonraker or MoonrakerClient(config.host, config.port, config.request_timeout_s)
        self.optimizer = optimizer or OmniForgePhysicsOptimizer()
        self.log = logger or logging.getLogger("omniforge.runtime")
        self._last_apply_at = 0.0
        self._last_profile: dict[str, float] | None = None

    def poll_once(self) -> dict[str, object]:
        status_payload = self.moonraker.objects_query(
            ["print_stats", "toolhead", "extruder", "heater_bed", "fan"]
        )
        status = status_payload.get("result", {}).get("status", {})  # type: ignore[assignment]
        if not isinstance(status, dict):
            raise RuntimeError(f"unexpected moonraker response: {status_payload}")

        print_stats = status.get("print_stats", {}) if isinstance(status.get("print_stats"), dict) else {}
        state = str(print_stats.get("state", "unknown")).lower()
        if state not in {"printing", "paused"} and not self.config.apply_when_idle:
            return {"state": state, "action": "skip_not_printing"}

        extruder = status.get("extruder", {}) if isinstance(status.get("extruder"), dict) else {}
        heater_bed = status.get("heater_bed", {}) if isinstance(status.get("heater_bed"), dict) else {}
        toolhead = status.get("toolhead", {}) if isinstance(status.get("toolhead"), dict) else {}

        nozzle_target = float(extruder.get("target", 0.0) or 0.0)
        bed_target = float(heater_bed.get("target", 0.0) or 0.0)
        nozzle_temp = nozzle_target if nozzle_target > 0.0 else float(extruder.get("temperature", 0.0) or 0.0)
        bed_temp = bed_target if bed_target > 0.0 else float(heater_bed.get("temperature", 0.0) or 0.0)
        if nozzle_temp <= 0.0:
            nozzle_temp = 200.0
        if bed_temp <= 0.0:
            bed_temp = 20.0

        position = toolhead.get("position", [0.0, 0.0, 0.0])
        if not isinstance(position, list) or len(position) < 3:
            z_height = 0.0
        else:
            z_height = max(0.0, float(position[2]))

        profile, limit_scale = self._quality_gated_profile(
            nozzle_temp_c=nozzle_temp,
            bed_temp_c=bed_temp,
            z_height_mm=z_height,
        )
        current_metrics = {
            "print_speed_mm_s": float(profile["print_speed_mm_s"]),
            "print_accel_mm_s2": float(profile["print_accel_mm_s2"]),
            "input_shaper_freq_x_hz": float(profile["input_shaper_freq_x_hz"]),
            "input_shaper_freq_y_hz": float(profile["input_shaper_freq_y_hz"]),
            "dynamic_z_offset_mm": float(profile["dynamic_z_offset_mm"]),
            "extrusion_factor": float(profile["extrusion_factor"]),
        }

        now = time.monotonic()
        if now - self._last_apply_at < self.config.min_apply_interval_s:
            return {
                "state": state,
                "action": "skip_interval_gate",
                "quality_score": float(profile["quality_score"]),
                "limit_scale": limit_scale,
            }

        if not self._should_apply(current_metrics):
            return {
                "state": state,
                "action": "skip_small_delta",
                "quality_score": float(profile["quality_score"]),
                "limit_scale": limit_scale,
            }

        commands = self._build_commands(profile)
        for cmd in commands:
            response = self.moonraker.send_gcode(cmd)
            if response.get("result") != "ok":
                raise RuntimeError(f"gcode failed command={cmd} response={response}")

        self._last_profile = current_metrics
        self._last_apply_at = now
        return {
            "state": state,
            "action": "applied",
            "quality_score": float(profile["quality_score"]),
            "risk_level": profile["risk_level"],
            "limit_scale": limit_scale,
            "commands_sent": len(commands),
        }

    def run_forever(self) -> None:
        self.log.info("omniforge-runtime starting config=%s", asdict(self.config))
        while True:
            try:
                result = self.poll_once()
                self.log.info("omniforge-runtime cycle=%s", result)
            except Exception as exc:  # pragma: no cover - hardware/network path
                self.log.exception("omniforge-runtime cycle error: %s", exc)
            time.sleep(self.config.interval_s)

    def _quality_gated_profile(
        self,
        nozzle_temp_c: float,
        bed_temp_c: float,
        z_height_mm: float,
    ) -> tuple[dict[str, object], float]:
        request = OptimizationInput(
            material=self.config.material,
            nozzle_temp_c=nozzle_temp_c,
            bed_temp_c=bed_temp_c,
            ambient_temp_c=self.config.ambient_temp_c,
            humidity_rh=self.config.humidity_rh,
            layer_height_mm=self.config.layer_height_mm,
            nozzle_diameter_mm=self.config.nozzle_diameter_mm,
            line_width_mm=self.config.line_width_mm,
            z_height_mm=z_height_mm,
            target=self.config.target,
        )
        base_limits = MachineLimits(
            max_velocity_mm_s=self.config.max_velocity_mm_s,
            max_accel_mm_s2=self.config.max_accel_mm_s2,
            max_volumetric_flow_mm3_s=self.config.max_volumetric_flow_mm3_s,
            z_max_mm=self.config.z_max_mm,
            estimated_print_mass_at_z_max_kg=self.config.full_height_mass_kg,
        )
        scales = [1.0, 0.94, 0.88, 0.82, 0.76, 0.70, 0.64, 0.58]
        best_profile = None
        best_scale = 1.0
        for scale in scales:
            prof = self.optimizer.optimize(
                request,
                limits=MachineLimits(
                    max_velocity_mm_s=base_limits.max_velocity_mm_s * scale,
                    max_accel_mm_s2=base_limits.max_accel_mm_s2 * scale,
                    max_volumetric_flow_mm3_s=base_limits.max_volumetric_flow_mm3_s * scale,
                    z_max_mm=base_limits.z_max_mm,
                    estimated_print_mass_at_z_max_kg=base_limits.estimated_print_mass_at_z_max_kg,
                ),
            )
            best_profile = asdict(prof)
            best_scale = scale
            if float(prof.quality_score) >= self.config.min_quality_score:
                return best_profile, best_scale
        assert best_profile is not None
        return best_profile, best_scale

    def _should_apply(self, next_profile: dict[str, float]) -> bool:
        if self._last_profile is None:
            return True
        prev = self._last_profile
        if abs(next_profile["print_speed_mm_s"] - prev["print_speed_mm_s"]) >= self.config.speed_step_threshold:
            return True
        if abs(next_profile["print_accel_mm_s2"] - prev["print_accel_mm_s2"]) >= self.config.accel_step_threshold:
            return True
        if (
            abs(next_profile["input_shaper_freq_x_hz"] - prev["input_shaper_freq_x_hz"])
            >= self.config.shaper_step_threshold
        ):
            return True
        if (
            abs(next_profile["input_shaper_freq_y_hz"] - prev["input_shaper_freq_y_hz"])
            >= self.config.shaper_step_threshold
        ):
            return True
        if (
            abs(next_profile["dynamic_z_offset_mm"] - prev["dynamic_z_offset_mm"])
            >= self.config.z_offset_step_threshold
        ):
            return True
        prev_flow = prev["extrusion_factor"] * 100.0
        next_flow = next_profile["extrusion_factor"] * 100.0
        if abs(next_flow - prev_flow) >= self.config.flow_step_threshold_pct:
            return True
        return False

    def _build_commands(self, profile: dict[str, object]) -> list[str]:
        fan_ratio = _clamp(float(profile["fan_speed_percent"]) / 100.0, 0.0, 1.0)
        fan_pwm = int(round(fan_ratio * 255.0))
        z_cmd = str(profile["set_z_offset_cmd"]).replace(" MOVE=1", " MOVE=0")
        return [
            f"SET_GCODE_VARIABLE MACRO=AETHER_STATE VARIABLE=ambient_rh VALUE={self.config.humidity_rh:.2f}",
            f"SET_GCODE_VARIABLE MACRO=AETHER_STATE VARIABLE=ambient_temp VALUE={self.config.ambient_temp_c:.2f}",
            f"OMNIFORGE_SHAPER_MASS MASS={self.config.full_height_mass_kg:.4f}",
            f"SET_VELOCITY_LIMIT VELOCITY={float(profile['print_speed_mm_s']):.3f} "
            f"ACCEL={float(profile['print_accel_mm_s2']):.3f}",
            str(profile["set_input_shaper_cmd"]),
            str(profile["set_flow_cmd"]),
            z_cmd,
            f"M106 S{fan_pwm}",
            "OMNIFORGE_SHAPER_STATUS",
        ]
