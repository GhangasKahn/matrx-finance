#!/usr/bin/env python3
from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  PRODUCTION CERTIFICATION RUNNER (ZERO-TRUST)
"""

import argparse
import json
import logging
import sys
import time
from collections import deque
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from legionforge.printer.gpr_bed_mesh import GPRBedMeshModel, GPRConfig, ProbePoint
from legionforge.printer.omniforge_optimizer import (
    MachineLimits,
    OmniForgePhysicsOptimizer,
    OptimizationInput,
)
from legionforge.printer.production_certification import ZeroTrustProductionCertifier
from legionforge.printer.runtime_stack_daemon import MoonrakerClient
from legionforge.printer.telemetry_daemon import KlippyTelemetryParser


MATERIAL_TESTPOINTS = {
    "PLA": (215.0, 60.0),
    "PETG": (240.0, 80.0),
}


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


def _tail_lines(path: Path, max_lines: int) -> list[str]:
    if not path.exists():
        return []
    bag: deque[str] = deque(maxlen=max_lines)
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            bag.append(line)
    return list(bag)


def _parse_telemetry_from_log(path: Path, max_lines: int) -> list[dict[str, object]]:
    parser = KlippyTelemetryParser()
    rows: list[dict[str, object]] = []
    for line in _tail_lines(path, max_lines=max_lines):
        sample = parser.parse_line(line)
        if sample is not None:
            rows.append(sample.as_payload())
    return rows


def _collect_live_samples(
    moonraker: MoonrakerClient,
    sample_seconds: float,
    sample_interval: float,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    start = time.monotonic()
    while time.monotonic() - start < sample_seconds:
        payload = moonraker.objects_query(["print_stats", "toolhead", "extruder", "heater_bed"])
        status = payload.get("result", {}).get("status", {})
        if not isinstance(status, dict):
            time.sleep(sample_interval)
            continue

        ts = datetime.now(UTC).isoformat()
        extruder = status.get("extruder", {}) if isinstance(status.get("extruder"), dict) else {}
        heater_bed = status.get("heater_bed", {}) if isinstance(status.get("heater_bed"), dict) else {}

        rows.append(
            {
                "ts_utc": ts,
                "heater": "extruder",
                "target_c": float(extruder.get("target", 0.0) or 0.0),
                "temp_c": float(extruder.get("temperature", 0.0) or 0.0),
                "mcu_task_avg": None,
                "mcu_task_stddev": None,
                "stepper": None,
                "stepper_current": None,
                "raw": "moonraker_live_extruder",
            }
        )
        rows.append(
            {
                "ts_utc": ts,
                "heater": "heater_bed",
                "target_c": float(heater_bed.get("target", 0.0) or 0.0),
                "temp_c": float(heater_bed.get("temperature", 0.0) or 0.0),
                "mcu_task_avg": None,
                "mcu_task_stddev": None,
                "stepper": None,
                "stepper_current": None,
                "raw": "moonraker_live_bed",
            }
        )
        time.sleep(sample_interval)
    return rows


def _mesh_points_from_bed_mesh(payload: dict[str, object]) -> tuple[list[ProbePoint], GPRConfig] | None:
    status = payload.get("result", {}).get("status", {})
    if not isinstance(status, dict):
        return None

    bed_mesh = status.get("bed_mesh", {}) if isinstance(status.get("bed_mesh"), dict) else {}
    matrix = bed_mesh.get("mesh_matrix")
    mesh_min = bed_mesh.get("mesh_min", [0.0, 0.0])
    mesh_max = bed_mesh.get("mesh_max", [225.0, 225.0])
    if not isinstance(matrix, list) or not matrix:
        return None
    if not isinstance(mesh_min, list) or not isinstance(mesh_max, list):
        return None
    if len(mesh_min) < 2 or len(mesh_max) < 2:
        return None

    rows = len(matrix)
    cols = len(matrix[0]) if isinstance(matrix[0], list) and matrix[0] else 0
    if rows < 2 or cols < 2:
        return None

    x_min = float(mesh_min[0])
    y_min = float(mesh_min[1])
    x_max = float(mesh_max[0])
    y_max = float(mesh_max[1])
    x_step = (x_max - x_min) / (cols - 1)
    y_step = (y_max - y_min) / (rows - 1)

    points: list[ProbePoint] = []
    for yi in range(rows):
        row = matrix[yi]
        if not isinstance(row, list) or len(row) != cols:
            return None
        y = y_min + yi * y_step
        for xi in range(cols):
            x = x_min + xi * x_step
            points.append(ProbePoint(x=float(x), y=float(y), z=float(row[xi])))

    cfg = GPRConfig(
        x_min=x_min,
        x_max=x_max,
        y_min=y_min,
        y_max=y_max,
        grid_x_points=cols,
        grid_y_points=rows,
        length_scale_x=max(x_step * 2.4, 5.0),
        length_scale_y=max(y_step * 2.4, 5.0),
        signal_variance=0.05,
        noise_variance=1e-6,
        confidence_sigma=3.0,
    )
    return points, cfg


def _build_gpr_predictions(
    points: list[ProbePoint],
    config: GPRConfig,
    sparse_count: int,
) -> tuple[list[object], float]:
    if len(points) < 3:
        return [], 0.0

    full_model = GPRBedMeshModel(config)
    sparse_xy = full_model.select_probe_locations(probe_count=sparse_count, seed=1337)
    lookup = {(round(p.x, 6), round(p.y, 6)): p for p in points}

    train: list[ProbePoint] = []
    for row in sparse_xy:
        key = (round(float(row[0]), 6), round(float(row[1]), 6))
        if key in lookup:
            train.append(lookup[key])

    if len(train) < 2:
        return [], 0.0

    train_keys = {(round(p.x, 6), round(p.y, 6)) for p in train}
    heldout = [p for p in points if (round(p.x, 6), round(p.y, 6)) not in train_keys]

    model = GPRBedMeshModel(config)
    model.fit(train)
    predictions = model.predict_full_mesh(confidence_sigma=3.0)
    coverage = model.confidence_coverage(heldout, confidence_sigma=3.0) if heldout else 1.0
    return predictions, float(coverage)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run OmniForge production certification gates.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=7125)
    parser.add_argument("--timeout", type=float, default=6.0)
    parser.add_argument("--sample-seconds", type=float, default=30.0)
    parser.add_argument("--sample-interval", type=float, default=2.0)
    parser.add_argument("--telemetry-log", default="/home/mks/printer_data/logs/klippy.log")
    parser.add_argument("--telemetry-max-lines", type=int, default=3000)
    parser.add_argument("--output-dir", default="artifacts/certification")

    parser.add_argument("--material", choices=["PLA", "PETG"], default="PLA")
    parser.add_argument("--target", choices=["quality", "balanced", "speed"], default="quality")
    parser.add_argument("--ambient", type=float, default=25.0)
    parser.add_argument("--rh", type=float, default=35.0)
    parser.add_argument("--layer-height", type=float, default=0.2)
    parser.add_argument("--nozzle-diameter", type=float, default=0.4)
    parser.add_argument("--line-width", type=float, default=0.44)

    parser.add_argument("--max-velocity", type=float, default=240.0)
    parser.add_argument("--max-accel", type=float, default=4500.0)
    parser.add_argument("--max-flow", type=float, default=12.0)
    parser.add_argument("--z-max", type=float, default=225.0)
    parser.add_argument("--full-height-mass", type=float, default=0.35)

    parser.add_argument("--sparse-probe-count", type=int, default=10)
    parser.add_argument("--log-level", default="INFO")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    log = logging.getLogger("omniforge.certify")

    moonraker = MoonrakerClient(args.host, args.port, timeout_s=args.timeout)
    snapshot = moonraker.objects_query(["print_stats", "toolhead", "extruder", "heater_bed", "bed_mesh"])
    status = snapshot.get("result", {}).get("status", {})
    if not isinstance(status, dict):
        raise RuntimeError(f"unexpected moonraker payload: {snapshot}")

    extruder = status.get("extruder", {}) if isinstance(status.get("extruder"), dict) else {}
    heater_bed = status.get("heater_bed", {}) if isinstance(status.get("heater_bed"), dict) else {}
    toolhead = status.get("toolhead", {}) if isinstance(status.get("toolhead"), dict) else {}

    nozzle_target = float(extruder.get("target", 0.0) or 0.0)
    bed_target = float(heater_bed.get("target", 0.0) or 0.0)
    nozzle_temp = nozzle_target if nozzle_target > 0.0 else float(extruder.get("temperature", 0.0) or 0.0)
    bed_temp = bed_target if bed_target > 0.0 else float(heater_bed.get("temperature", 0.0) or 0.0)

    test_nozzle, test_bed = MATERIAL_TESTPOINTS[args.material]
    if nozzle_target <= 0.0 and nozzle_temp < 150.0:
        nozzle_temp = test_nozzle
    if bed_target <= 0.0 and bed_temp < 40.0:
        bed_temp = test_bed

    position = toolhead.get("position", [0.0, 0.0, 0.0])
    if isinstance(position, list) and len(position) >= 3:
        z_height = max(0.0, float(position[2]))
    else:
        z_height = 0.0

    optimizer = OmniForgePhysicsOptimizer()
    profile = optimizer.optimize(
        OptimizationInput(
            material=args.material,
            nozzle_temp_c=nozzle_temp,
            bed_temp_c=bed_temp,
            ambient_temp_c=args.ambient,
            humidity_rh=args.rh,
            layer_height_mm=args.layer_height,
            nozzle_diameter_mm=args.nozzle_diameter,
            line_width_mm=args.line_width,
            z_height_mm=z_height,
            target=args.target,
        ),
        limits=MachineLimits(
            max_velocity_mm_s=args.max_velocity,
            max_accel_mm_s2=args.max_accel,
            max_volumetric_flow_mm3_s=args.max_flow,
            z_max_mm=args.z_max,
            estimated_print_mass_at_z_max_kg=args.full_height_mass,
        ),
    )

    log_rows = _parse_telemetry_from_log(Path(args.telemetry_log), max_lines=args.telemetry_max_lines)
    mcu_rows = [row for row in log_rows if row.get("mcu_task_stddev") is not None]
    live_rows = _collect_live_samples(
        moonraker,
        sample_seconds=max(args.sample_seconds, 4.0),
        sample_interval=max(args.sample_interval, 0.2),
    )
    telemetry_rows = mcu_rows + live_rows
    log.info(
        "telemetry assembled mcu_rows=%d live_rows=%d total=%d",
        len(mcu_rows),
        len(live_rows),
        len(telemetry_rows),
    )

    mesh_bundle = _mesh_points_from_bed_mesh(snapshot)
    if mesh_bundle is None:
        predictions = []
        coverage = 0.0
        log.warning("bed_mesh matrix unavailable; mesh gates will fail zero-trust requirements")
    else:
        points, config = mesh_bundle
        sparse_count = int(_clamp(args.sparse_probe_count, 2, max(2, len(points) - 1)))
        predictions, coverage = _build_gpr_predictions(points, config, sparse_count=sparse_count)

    certifier = ZeroTrustProductionCertifier()
    report = certifier.certify(
        profile=profile,
        telemetry_rows=telemetry_rows,
        mesh_predictions=predictions,
        mesh_coverage=coverage,
    )

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    json_path = out_dir / f"production_certification_{stamp}.json"
    md_path = out_dir / f"production_certification_{stamp}.md"

    payload = {
        "args": vars(args),
        "profile": asdict(profile),
        "report": report.as_dict(),
        "mesh_points_used": len(predictions),
        "telemetry_rows": len(telemetry_rows),
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    md_path.write_text(report.to_markdown(), encoding="utf-8")

    log.info("certification report written json=%s markdown=%s", json_path, md_path)
    print(json.dumps({"production_ready": report.production_ready, "json": str(json_path), "md": str(md_path)}))
    return 0 if report.production_ready else 2


if __name__ == "__main__":
    raise SystemExit(main())
