#!/usr/bin/env python3
from __future__ import annotations

r"""
  ___  __  __ _   _ ___ _____ ___  ____   ____ _____
 / _ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
| | | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
| |_| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
 \___/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

 RUNTIME DAEMON ENTRYPOINT
"""

import argparse
import logging
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from legionforge.printer.runtime_stack_daemon import OmniForgeRuntimeConfig, OmniForgeRuntimeDaemon


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="OmniForge autonomous runtime daemon.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=7125)
    parser.add_argument("--interval", type=float, default=3.0)
    parser.add_argument("--min-apply-interval", type=float, default=5.0)
    parser.add_argument("--material", choices=["PLA", "PETG"], default="PLA")
    parser.add_argument("--target", choices=["quality", "balanced", "speed"], default="balanced")
    parser.add_argument("--ambient", type=float, default=25.0)
    parser.add_argument("--rh", type=float, default=45.0)
    parser.add_argument("--layer-height", type=float, default=0.2)
    parser.add_argument("--nozzle-diameter", type=float, default=0.4)
    parser.add_argument("--line-width", type=float, default=0.44)
    parser.add_argument("--z-max", type=float, default=225.0)
    parser.add_argument("--full-height-mass", type=float, default=0.35)
    parser.add_argument("--max-velocity", type=float, default=500.0)
    parser.add_argument("--max-accel", type=float, default=12000.0)
    parser.add_argument("--max-flow", type=float, default=26.0)
    parser.add_argument("--min-quality-score", type=float, default=65.0)
    parser.add_argument("--apply-when-idle", action="store_true")
    parser.add_argument("--timeout", type=float, default=6.0)
    parser.add_argument("--log-level", default="INFO")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    cfg = OmniForgeRuntimeConfig(
        host=args.host,
        port=args.port,
        interval_s=args.interval,
        min_apply_interval_s=args.min_apply_interval,
        material=args.material,
        target=args.target,
        ambient_temp_c=args.ambient,
        humidity_rh=args.rh,
        layer_height_mm=args.layer_height,
        nozzle_diameter_mm=args.nozzle_diameter,
        line_width_mm=args.line_width,
        z_max_mm=args.z_max,
        full_height_mass_kg=args.full_height_mass,
        max_velocity_mm_s=args.max_velocity,
        max_accel_mm_s2=args.max_accel,
        max_volumetric_flow_mm3_s=args.max_flow,
        min_quality_score=args.min_quality_score,
        apply_when_idle=args.apply_when_idle,
        request_timeout_s=args.timeout,
    )
    daemon = OmniForgeRuntimeDaemon(cfg)
    daemon.run_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
