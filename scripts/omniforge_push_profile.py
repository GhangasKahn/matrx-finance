#!/usr/bin/env python3
from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  PROFILE PUSHER :: PHYSICS MODEL -> LIVE KLIPPER COMMANDS
"""

import argparse
import json
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from legionforge.printer.omniforge_optimizer import (
    MachineLimits,
    OmniForgePhysicsOptimizer,
    OptimizationInput,
)


def _moonraker_send(base_url: str, command: str, timeout_s: float) -> None:
    url = f"{base_url.rstrip('/')}/printer/gcode/script"
    response = requests.post(url, params={"script": command}, timeout=timeout_s)
    payload = {}
    try:
        payload = response.json()
    except Exception:
        payload = {"raw": response.text}
    if response.status_code >= 400:
        raise RuntimeError(f"http={response.status_code} command={command} payload={payload}")
    if payload.get("result") != "ok":
        raise RuntimeError(f"moonraker command failed: {command} -> {payload}")


def _optimize_with_quality_gate(
    optimizer: OmniForgePhysicsOptimizer,
    request: OptimizationInput,
    limits: MachineLimits,
    min_quality_score: float,
) -> tuple[dict[str, object], float]:
    scales = [1.0, 0.94, 0.88, 0.82, 0.76, 0.70, 0.64, 0.58]
    best = None
    best_scale = 1.0
    for scale in scales:
        prof = optimizer.optimize(
            request,
            limits=MachineLimits(
                max_velocity_mm_s=limits.max_velocity_mm_s * scale,
                max_accel_mm_s2=limits.max_accel_mm_s2 * scale,
                max_volumetric_flow_mm3_s=limits.max_volumetric_flow_mm3_s * scale,
                z_max_mm=limits.z_max_mm,
                estimated_print_mass_at_z_max_kg=limits.estimated_print_mass_at_z_max_kg,
            ),
        )
        best = asdict(prof)
        best_scale = scale
        if prof.quality_score >= min_quality_score:
            return best, best_scale
    assert best is not None
    return best, best_scale


def _build_commands(profile: dict[str, object], rh: float, ambient: float, mass_kg: float) -> list[str]:
    fan_ratio = float(profile["fan_speed_percent"]) / 100.0
    fan_pwm = int(round(fan_ratio * 255.0))
    z_cmd = str(profile["set_z_offset_cmd"]).replace(" MOVE=1", " MOVE=0")
    return [
        f"SET_GCODE_VARIABLE MACRO=AETHER_STATE VARIABLE=ambient_rh VALUE={rh:.2f}",
        f"SET_GCODE_VARIABLE MACRO=AETHER_STATE VARIABLE=ambient_temp VALUE={ambient:.2f}",
        f"OMNIFORGE_SHAPER_MASS MASS={mass_kg:.4f}",
        f"SET_VELOCITY_LIMIT VELOCITY={float(profile['print_speed_mm_s']):.3f} "
        f"ACCEL={float(profile['print_accel_mm_s2']):.3f}",
        str(profile["set_input_shaper_cmd"]),
        str(profile["set_flow_cmd"]),
        z_cmd,
        f"M106 S{fan_pwm}",
        "OMNIFORGE_SHAPER_STATUS",
        "AETHER_STATUS",
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute and push OmniForge profile to Moonraker.")
    parser.add_argument("--host", default="192.168.1.178", help="Moonraker host/IP")
    parser.add_argument("--port", type=int, default=7125, help="Moonraker HTTP port")
    parser.add_argument("--material", choices=["PLA", "PETG"], default="PLA")
    parser.add_argument("--target", choices=["quality", "balanced", "speed"], default="balanced")
    parser.add_argument("--nozzle", type=float, default=218.0, help="Nozzle temp C")
    parser.add_argument("--bed", type=float, default=20.0, help="Bed temp C")
    parser.add_argument("--ambient", type=float, default=25.0, help="Ambient temp C")
    parser.add_argument("--rh", type=float, default=45.0, help="Relative humidity percent")
    parser.add_argument("--layer-height", type=float, default=0.2)
    parser.add_argument("--nozzle-diameter", type=float, default=0.4)
    parser.add_argument("--line-width", type=float, default=0.44)
    parser.add_argument("--z-height", type=float, default=0.0)
    parser.add_argument("--max-velocity", type=float, default=500.0)
    parser.add_argument("--max-accel", type=float, default=12000.0)
    parser.add_argument("--max-flow", type=float, default=26.0)
    parser.add_argument("--z-max", type=float, default=225.0)
    parser.add_argument("--full-height-mass", type=float, default=0.35)
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--min-quality-score", type=float, default=65.0)
    parser.add_argument("--apply", action="store_true", help="Send commands to Moonraker")
    parser.add_argument(
        "--strict-apply",
        action="store_true",
        help="Fail on first command apply error instead of continuing.",
    )
    parser.add_argument(
        "--out",
        default="artifacts/printer_profiles",
        help="Directory for saved profile snapshots",
    )
    args = parser.parse_args()

    optimizer = OmniForgePhysicsOptimizer()
    request = OptimizationInput(
        material=args.material,
        nozzle_temp_c=args.nozzle,
        bed_temp_c=args.bed,
        ambient_temp_c=args.ambient,
        humidity_rh=args.rh,
        layer_height_mm=args.layer_height,
        nozzle_diameter_mm=args.nozzle_diameter,
        line_width_mm=args.line_width,
        z_height_mm=args.z_height,
        target=args.target,
    )
    limits = MachineLimits(
        max_velocity_mm_s=args.max_velocity,
        max_accel_mm_s2=args.max_accel,
        max_volumetric_flow_mm3_s=args.max_flow,
        z_max_mm=args.z_max,
        estimated_print_mass_at_z_max_kg=args.full_height_mass,
    )
    profile_dict, applied_scale = _optimize_with_quality_gate(
        optimizer=optimizer,
        request=request,
        limits=limits,
        min_quality_score=args.min_quality_score,
    )
    quality_score = float(profile_dict["quality_score"])
    commands = _build_commands(profile_dict, rh=args.rh, ambient=args.ambient, mass_kg=args.full_height_mass)
    profile_dict["command_batch"] = commands
    profile_dict["quality_gate"] = {
        "min_quality_score": args.min_quality_score,
        "applied_limit_scale": round(applied_scale, 4),
        "passed": quality_score >= args.min_quality_score,
    }
    profile_dict["source"] = {
        "host": args.host,
        "port": args.port,
        "material": args.material,
        "target": args.target,
    }

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out_path = out_dir / f"omniforge_profile_{args.material.lower()}_{args.target}_{stamp}.json"
    out_path.write_text(json.dumps(profile_dict, indent=2), encoding="utf-8")

    print(f"PROFILE={out_path}")
    print(
        "SUMMARY "
        f"quality_score={quality_score:.2f} "
        f"print_speed_mm_s={float(profile_dict['print_speed_mm_s']):.2f} "
        f"accel_mm_s2={float(profile_dict['print_accel_mm_s2']):.2f} "
        f"flow_mm3_s={float(profile_dict['volumetric_flow_mm3_s']):.2f} "
        f"risk={profile_dict['risk_level']} "
        f"limit_scale={applied_scale:.2f} "
        f"quality_gate_pass={quality_score >= args.min_quality_score}"
    )
    print("COMMANDS")
    for item in commands:
        print(item)

    if args.apply:
        base_url = f"http://{args.host}:{args.port}"
        errors: list[tuple[str, str]] = []
        for cmd in commands:
            try:
                _moonraker_send(base_url=base_url, command=cmd, timeout_s=args.timeout)
            except Exception as exc:  # pragma: no cover - hardware transport path
                if args.strict_apply:
                    raise
                errors.append((cmd, str(exc)))
        if errors:
            print(f"APPLY=partial errors={len(errors)}")
            for cmd, err in errors:
                print(f"APPLY_ERROR cmd={cmd} err={err}")
        else:
            print("APPLY=ok")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
