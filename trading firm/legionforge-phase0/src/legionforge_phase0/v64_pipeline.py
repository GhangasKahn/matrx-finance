"""Compatibility wrapper for historical v6.4 entrypoint."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .v67_pipeline import run_v67_build


def run_v64_build(root: Path | None = None, cycle: int = 1) -> dict[str, object]:
    summary = run_v67_build(root=root, cycle=cycle)
    summary = dict(summary)
    summary["version"] = "6.4-compat"
    return summary


def cli() -> None:
    parser = argparse.ArgumentParser(description="Run LegionForge v6.4 compatibility build")
    parser.add_argument("--cycle", type=int, default=1)
    args = parser.parse_args()
    print(json.dumps(run_v64_build(cycle=args.cycle), indent=2))


if __name__ == "__main__":
    cli()
