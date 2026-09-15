"""Dependency-free CLI for the BEDROCK accounting and research foundation."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import sqlite3
import sys
from pathlib import Path
from urllib.error import URLError

from .benchmark import benchmark
from .cockpit import render_report
from .ledger import Ledger
from .market import capture_btc
from .paper import read_bars, replay
from .planning import phase_one_report
from .statements import reconcile_package
from .values import ValidationError, canonical, digest, load_json


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="BEDROCK read-only accounting and offline research"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="Report available development tools without reading secrets")
    for name in ("check-package", "import-package"):
        package = commands.add_parser(name, help="Reconcile a BEDROCK activity CSV package")
        package.add_argument("--package", required=True, type=Path)
        package.add_argument("--db", required=name == "import-package", type=Path)
    report = commands.add_parser(
        "phase-one-report", help="Build the read-only account and capital report"
    )
    report.add_argument("--db", required=True, type=Path)
    report.add_argument("--observations", required=True, type=Path)
    report.add_argument("--policy", required=True, type=Path)
    report.add_argument("--known-at", required=True)
    report.add_argument("--html", type=Path)
    ingest = commands.add_parser("import-statement", help="Atomically import normalized JSON")
    ingest.add_argument("--db", required=True, type=Path)
    ingest.add_argument("--input", required=True, type=Path)
    snapshot = commands.add_parser(
        "snapshot", help="Value the known journal with explicit coverage"
    )
    snapshot.add_argument("--db", required=True, type=Path)
    snapshot.add_argument("--at", required=True)
    snapshot.add_argument("--known-at")
    snapshot.add_argument("--marks", required=True, type=Path)
    snapshot.add_argument("--max-price-age-seconds", type=int, default=300)
    performance = commands.add_parser(
        "benchmark", help="Calculate cash-flow-neutral USD/BTC returns"
    )
    performance.add_argument("--input", required=True, type=Path)
    capture = commands.add_parser(
        "capture-btc", help="Capture 2–299 closed daily BTC-USD bars (GET only)"
    )
    capture.add_argument("--start", required=True)
    capture.add_argument("--end", required=True)
    capture.add_argument("--directory", required=True, type=Path)
    paper = commands.add_parser("paper-replay", help="Run a causal historical BTC trend baseline")
    paper.add_argument("--bars", required=True, type=Path)
    paper.add_argument("--manifest", required=True, type=Path)
    paper.add_argument("--cash", default="10000")
    paper.add_argument("--lookback", type=int, default=20)
    paper.add_argument("--max-allocation", default="0.5")
    paper.add_argument("--fee-bps", default="10")
    paper.add_argument("--slippage-bps", default="5")
    args = parser.parse_args(argv)
    try:
        if args.command == "doctor":
            result = {
                "python": sys.version.split()[0],
                "sqlite": sqlite3.sqlite_version,
                "tools": {
                    name: shutil.which(name)
                    for name in ("git", "cursor", "cursor-agent", "agent", "grok")
                },
                "authentication": "not_checked",
                "live_enabled": False,
                "broker_connections": "none in BEDROCK",
                "note": "Verify the vendor of agent if both Cursor and Grok are installed",
            }
        elif args.command in ("check-package", "import-package"):
            result = reconcile_package(
                args.package,
                Ledger(args.db) if args.db else None,
                commit=args.command == "import-package",
            )
        elif args.command == "phase-one-report":
            result = phase_one_report(
                Ledger(args.db),
                load_json(args.observations.read_bytes()),
                load_json(args.policy.read_bytes()),
                args.known_at,
            )
            if args.html:
                args.html.parent.mkdir(parents=True, exist_ok=True)
                args.html.write_text(render_report(result), encoding="utf-8")
        elif args.command == "import-statement":
            result = Ledger(args.db).import_bytes(args.input.read_bytes())
        elif args.command == "snapshot":
            marks = args.marks.read_bytes()
            result = Ledger(args.db).snapshot(
                args.at,
                load_json(marks),
                known_at=args.known_at,
                max_price_age_seconds=args.max_price_age_seconds,
            )
            result["marks_sha256"] = digest(marks)
        elif args.command == "benchmark":
            raw = args.input.read_bytes()
            result = benchmark(load_json(raw))
            result["input_sha256"] = digest(raw)
        elif args.command == "capture-btc":
            result = capture_btc(args.start, args.end, args.directory)
        else:
            raw, manifest_raw = args.bars.read_bytes(), args.manifest.read_bytes()
            manifest = load_json(manifest_raw)
            result = replay(
                read_bars(raw, manifest),
                initial_cash=args.cash,
                lookback=args.lookback,
                max_allocation=args.max_allocation,
                fee_bps=args.fee_bps,
                slippage_bps=args.slippage_bps,
            )
            result["dataset"] = manifest
            result["data_mode"] = manifest["data_mode"]
            if manifest["data_mode"] == "contract_fixture":
                result["mode"] = "contract_fixture_replay"
            result["manifest_sha256"] = digest(manifest_raw)
            source_paths = ("values.py", "paper.py", "__main__.py")
            result["implementation_sha256"] = digest(
                b"".join(
                    name.encode() + b"\0" + Path(__file__).with_name(name).read_bytes()
                    for name in source_paths
                )
            )
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
        return 2 if result.get("status") in ("blocked", "incomplete") else 0
    except (
        ValidationError,
        OSError,
        URLError,
        sqlite3.Error,
        KeyError,
        TypeError,
        AttributeError,
        ValueError,
        csv.Error,
    ) as exc:
        print(
            canonical({"status": "error", "error": str(exc), "live_enabled": False}),
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
