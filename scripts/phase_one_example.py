"""Generate a labeled offline example from public, synthetic contract fixtures."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))

from legionforge.bedrock.cockpit import render_report
from legionforge.bedrock.ledger import Ledger
from legionforge.bedrock.planning import phase_one_report
from legionforge.bedrock.statements import reconcile_package
from legionforge.bedrock.values import load_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir", type=Path, default=root / "artifacts/bedrock/phase-one-example"
    )
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    fixture = root / "examples/bedrock/phase-one"
    ledger = Ledger(args.output_dir / "journal.db")
    receipt = reconcile_package(fixture / "package", ledger, commit=True)
    if receipt["status"] != "reconciled":
        raise SystemExit(json.dumps(receipt, indent=2))
    report = phase_one_report(
        ledger,
        load_json((fixture / "observations.fixture.json").read_bytes()),
        load_json((fixture / "policy.fixture.json").read_bytes()),
        "2024-02-01T00:00:00Z",
    )
    if report["status"] != "complete":
        raise SystemExit(json.dumps(report, indent=2))
    for name, value in (("reconciliation.json", receipt), ("report.json", report)):
        (args.output_dir / name).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    html = args.output_dir / "report.html"
    html.write_text(render_report(report), encoding="utf-8")
    print(
        json.dumps(
            {
                "data_mode": "contract_fixture",
                "status": report["status"],
                "report_id": report["report_id"],
                "html": str(html.resolve()),
                "json": str((args.output_dir / "report.json").resolve()),
                "live_enabled": False,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
