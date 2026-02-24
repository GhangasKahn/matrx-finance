from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import pstdev


@dataclass(slots=True, frozen=True)
class PID:
    kp: float
    ki: float
    kd: float


@dataclass(slots=True, frozen=True)
class CurrentTune:
    stepper_x: float
    stepper_y: float
    stepper_z: float
    extruder: float


@dataclass(slots=True, frozen=True)
class OptimizationResult:
    extruder_temp_stddev: float
    bed_temp_stddev: float
    mcu_task_stddev: float
    recommended_extruder_pid: PID
    recommended_bed_pid: PID
    recommended_currents: CurrentTune


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


class PostMortemAnalyzer:
    def __init__(
        self,
        target_extruder_stddev_c: float = 0.20,
        target_bed_stddev_c: float = 0.15,
        target_mcu_stddev: float = 0.0008,
    ) -> None:
        self.target_extruder_stddev_c = target_extruder_stddev_c
        self.target_bed_stddev_c = target_bed_stddev_c
        self.target_mcu_stddev = target_mcu_stddev

    def analyze(
        self,
        telemetry_rows: list[dict[str, object]],
        base_extruder_pid: PID,
        base_bed_pid: PID,
        base_currents: CurrentTune,
    ) -> OptimizationResult:
        ext_temps = [float(v["temp_c"]) for v in telemetry_rows if v.get("heater") == "extruder" and v.get("temp_c") is not None]
        bed_temps = [float(v["temp_c"]) for v in telemetry_rows if v.get("heater") == "heater_bed" and v.get("temp_c") is not None]
        mcu_stds = [float(v["mcu_task_stddev"]) for v in telemetry_rows if v.get("mcu_task_stddev") is not None]

        ext_std = pstdev(ext_temps) if len(ext_temps) >= 2 else 0.0
        bed_std = pstdev(bed_temps) if len(bed_temps) >= 2 else 0.0
        mcu_std = pstdev(mcu_stds) if len(mcu_stds) >= 2 else (mcu_stds[0] if len(mcu_stds) == 1 else 0.0)

        ext_pid = self._tune_pid(base_extruder_pid, ext_std, self.target_extruder_stddev_c)
        bed_pid = self._tune_pid(base_bed_pid, bed_std, self.target_bed_stddev_c)
        currents = self._tune_currents(base_currents, mcu_std)

        return OptimizationResult(
            extruder_temp_stddev=ext_std,
            bed_temp_stddev=bed_std,
            mcu_task_stddev=mcu_std,
            recommended_extruder_pid=ext_pid,
            recommended_bed_pid=bed_pid,
            recommended_currents=currents,
        )

    def _tune_pid(self, base: PID, observed_std: float, target_std: float) -> PID:
        if target_std <= 0.0:
            return base
        ratio = observed_std / target_std if target_std else 1.0
        # Deterministic conservative scaling:
        # noisier-than-target -> reduce Kp/Ki slightly, increase Kd slightly
        kp_scale = _clamp(1.0 - 0.08 * (ratio - 1.0), 0.85, 1.10)
        ki_scale = _clamp(1.0 - 0.12 * (ratio - 1.0), 0.80, 1.10)
        kd_scale = _clamp(1.0 + 0.15 * (ratio - 1.0), 0.85, 1.25)
        return PID(
            kp=round(base.kp * kp_scale, 6),
            ki=round(base.ki * ki_scale, 6),
            kd=round(base.kd * kd_scale, 6),
        )

    def _tune_currents(self, base: CurrentTune, mcu_std: float) -> CurrentTune:
        ratio = mcu_std / self.target_mcu_stddev if self.target_mcu_stddev > 0 else 1.0
        # If MCU jitter is high, slightly lower currents; if low, permit small increase.
        scale = _clamp(1.0 - 0.05 * (ratio - 1.0), 0.90, 1.05)
        return CurrentTune(
            stepper_x=round(base.stepper_x * scale, 4),
            stepper_y=round(base.stepper_y * scale, 4),
            stepper_z=round(base.stepper_z * scale, 4),
            extruder=round(base.extruder * scale, 4),
        )


class PrinterConfigUpdater:
    """
    Safe, deterministic in-place section-key updates for Klipper-style cfg files.
    """

    def update_cfg_text(self, cfg_text: str, section: str, updates: dict[str, float]) -> str:
        lines = cfg_text.splitlines()
        out: list[str] = []
        in_section = False
        section_header = f"[{section}]"
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                in_section = stripped == section_header
                out.append(line)
                continue
            if in_section:
                replaced = False
                for key, val in updates.items():
                    key_prefix_a = f"{key}:"
                    key_prefix_b = f"{key} ="
                    if stripped.startswith(key_prefix_a) or stripped.startswith(key_prefix_b):
                        out.append(f"{key}: {val:.6f}")
                        replaced = True
                        break
                if replaced:
                    continue
            out.append(line)
        return "\n".join(out) + "\n"

    def apply_optimization(self, cfg_path: Path, result: OptimizationResult) -> Path:
        path = Path(cfg_path)
        original = path.read_text(encoding="utf-8")
        updated = self.update_cfg_text(
            original,
            "extruder",
            {
                "pid_kp": result.recommended_extruder_pid.kp,
                "pid_ki": result.recommended_extruder_pid.ki,
                "pid_kd": result.recommended_extruder_pid.kd,
            },
        )
        updated = self.update_cfg_text(
            updated,
            "heater_bed",
            {
                "pid_kp": result.recommended_bed_pid.kp,
                "pid_ki": result.recommended_bed_pid.ki,
                "pid_kd": result.recommended_bed_pid.kd,
            },
        )
        updated = self.update_cfg_text(
            updated,
            "tmc2209 stepper_x",
            {"run_current": result.recommended_currents.stepper_x},
        )
        updated = self.update_cfg_text(
            updated,
            "tmc2209 stepper_y",
            {"run_current": result.recommended_currents.stepper_y},
        )
        updated = self.update_cfg_text(
            updated,
            "tmc2209 stepper_z",
            {"run_current": result.recommended_currents.stepper_z},
        )
        updated = self.update_cfg_text(
            updated,
            "tmc2209 extruder",
            {"run_current": result.recommended_currents.extruder},
        )

        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        backup_path = path.with_suffix(path.suffix + f".bak_{stamp}")
        backup_path.write_text(original, encoding="utf-8")
        path.write_text(updated, encoding="utf-8")
        return backup_path
