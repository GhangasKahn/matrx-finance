from __future__ import annotations

import copy
import csv
import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from decimal import Decimal, localcontext
from pathlib import Path
from unittest.mock import patch

from legionforge.bedrock.__main__ import main
from legionforge.bedrock.cockpit import render_report
from legionforge.bedrock.ledger import Ledger
from legionforge.bedrock.planning import capital_plan, journal_performance, phase_one_report
from legionforge.bedrock.statements import COLUMNS, event_id, reconcile_package, resolve_symbol
from legionforge.bedrock.values import ValidationError, digest

START = "2024-01-01T00:00:00Z"
FLOW = "2024-01-03T12:00:00Z"
END = "2024-01-31T23:59:59Z"
KNOWN = "2024-02-01T00:00:00Z"


def row(
    tx,
    account,
    at,
    kind,
    cash,
    qty="0",
    symbol="",
    fee="0",
    status="settled",
    transfer="",
    reverses="",
):
    return dict(
        zip(
            COLUMNS, (tx, account, at, at, status, kind, symbol, qty, cash, fee, transfer, reverses)
        )
    )


def example():
    manifest = {
        "schema_version": 1,
        "format": "bedrock_activity_csv_v1",
        "data_mode": "contract_fixture",
        "source_ref": "test:synthetic-monthly-statements",
        "period_start": START,
        "period_end": END,
        "available_at": KNOWN,
        "coverage": "complete",
        "files": [],
        "accounts": [
            {
                "account_id": "bank",
                "provider_scope": "synthetic checking only",
                "opening": {"cash:USD": "1000"},
                "closing": {"cash:USD": "898"},
                "settled_cash_usd": "898",
                "cash_holds_usd": "0",
            },
            {
                "account_id": "broker",
                "provider_scope": "synthetic crypto account only",
                "opening": {"cash:USD": "0", "crypto:bitcoin": "0"},
                "closing": {"cash:USD": "103", "crypto:bitcoin": "0.004"},
                "settled_cash_usd": "83",
                "cash_holds_usd": "51",
            },
            {
                "account_id": "card",
                "provider_scope": "synthetic card liability only",
                "opening": {"cash:USD": "-100"},
                "closing": {"cash:USD": "-100"},
                "settled_cash_usd": "0",
                "cash_holds_usd": "0",
            },
        ],
        "instruments": [
            {
                "symbol": "BTC",
                "instrument_id": "crypto:bitcoin",
                "valid_from": "2020-01-01T00:00:00Z",
                "valid_to": None,
                "source_ref": "test:explicit-identity-fixture",
            }
        ],
    }
    activity = [
        row("income", "bank", FLOW, "deposit", "200"),
        row("move-out", "bank", "2024-01-05T00:00:00Z", "transfer", "-300", transfer="move-1"),
        row("move-in", "broker", "2024-01-06T00:00:00Z", "transfer", "300", transfer="move-1"),
        row("fee", "bank", "2024-01-09T00:00:00Z", "fee", "-2", fee="2"),
        row(
            "buy",
            "broker",
            "2024-01-10T00:00:00Z",
            "trade",
            "-202",
            qty="0.004",
            symbol="BTC",
            fee="2",
        ),
        row("dividend", "broker", "2024-01-12T00:00:00Z", "dividend", "5"),
        row(
            "pending-buy",
            "broker",
            "2024-01-20T00:00:00Z",
            "trade",
            "-51",
            qty="0.001",
            symbol="BTC",
            fee="1",
            status="pending",
        ),
        row(
            "expected-deposit", "bank", "2024-01-25T00:00:00Z", "deposit", "5000", status="pending"
        ),
    ]
    return manifest, activity


def write_package(directory, manifest, activity):
    directory.mkdir(parents=True, exist_ok=True)
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(activity)
    raw = stream.getvalue().encode()
    manifest = copy.deepcopy(manifest)
    manifest["files"] = [{"name": "activity.csv", "sha256": digest(raw), "rows": len(activity)}]
    (directory / "activity.csv").write_bytes(raw)
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def observations():
    return [
        {
            "at": at,
            "marks": [
                {
                    "instrument_id": "crypto:bitcoin",
                    "event_time": at,
                    "available_at": at,
                    "price_usd": price,
                    "source_ref": "test:synthetic-price",
                }
            ],
        }
        for at, price in ((START, "50000"), (FLOW, "51000"), (END, "55000"))
    ]


def policy():
    return {
        "schema_version": 1,
        "as_of": END,
        "planning_month": "2024-02",
        "reserve_usd": "600",
        "bills_usd": "200",
        "research_usd": "30",
        "max_new_capital_usd": "80",
        "expected_income_usd": "5000",
        "allocation_weights": {"core": "0.75", "tactical": "0.25"},
    }


class PhaseOneTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.package = self.root / "package"
        self.ledger = Ledger(self.root / "book.db")
        self.manifest, self.activity = example()

    def ingest(self, commit=True):
        write_package(self.package, self.manifest, self.activity)
        return reconcile_package(self.package, self.ledger, commit=commit)

    def test_reconciliation_and_capital_waterfall(self):
        result = self.ingest()
        self.assertEqual(result["status"], "reconciled")
        self.assertEqual(result["settled_rows"], 6)
        self.assertEqual(result["pending_rows"], 2)
        report = phase_one_report(self.ledger, observations(), policy(), KNOWN)
        self.assertEqual(report["status"], "complete")
        self.assertEqual(Decimal(report["snapshot"]["nav_usd"]), 1121)
        plan = report["capital_plan"]
        self.assertEqual(Decimal(plan["free_settled_cash_usd"]), 930)
        self.assertEqual(plan["capital_proposal_usd"], "80.00")
        self.assertEqual(plan["allocation_proposal"], {"core": "60.00", "tactical": "20.00"})
        self.assertFalse(plan["transfers_authorized"])

    def test_cash_flows_and_fees_not_double_counted(self):
        self.ingest()
        flows = self.ledger.external_flows(START, END, KNOWN)
        self.assertEqual(list(flows.values()), ["200"])
        result = journal_performance(self.ledger, observations(), KNOWN)
        final = result["performance"]["points"][-1]
        self.assertAlmostEqual(float(final["usd_time_weighted_return"]), 21 / 1100)
        self.assertAlmostEqual(
            float(final["btc_shadow_nav_usd"]), (900 / 50000 + 200 / 51000) * 55000
        )
        self.assertLess(Decimal(final["btc_relative_return"]), 0)

    def test_pending_money_never_funds_the_plan(self):
        self.ingest()
        report = phase_one_report(self.ledger, observations(), policy(), KNOWN)
        alternate = policy()
        alternate["expected_income_usd"] = "99999999"
        second = capital_plan(self.ledger, report["snapshot"], alternate)
        self.assertEqual(
            report["capital_plan"]["capital_proposal_usd"], second["capital_proposal_usd"]
        )
        self.assertFalse(second["expected_income_included_in_funding"])
        with self.ledger.connection() as conn:
            self.assertIsNone(
                conn.execute(
                    "SELECT 1 FROM events WHERE event_id=?", (event_id("broker", "pending-buy"),)
                ).fetchone()
            )

    def test_missing_flow_timestamp_blocks_performance(self):
        self.ingest()
        points = [observations()[0], observations()[-1]]
        result = journal_performance(self.ledger, points, KNOWN)
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(len(result["missing_flow_observations"]), 1)
        self.assertIsNone(result["performance"])

    def test_btc_mark_must_match_the_flow_timestamp(self):
        self.ingest()
        points = observations()
        points[1]["marks"][0].update(
            event_time="2024-01-03T11:59:59Z", available_at="2024-01-03T11:59:59Z"
        )
        self.assertIsNone(journal_performance(self.ledger, points, KNOWN)["performance"])

    def test_original_files_and_external_ids_are_preserved(self):
        result = self.ingest()
        with self.ledger.connection() as conn:
            saved = dict(conn.execute("SELECT name,raw FROM source_files"))
            self.assertEqual(saved["activity.csv"], (self.package / "activity.csv").read_bytes())
            self.assertEqual(saved["manifest.json"], (self.package / "manifest.json").read_bytes())
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("UPDATE source_files SET raw='changed'")
        self.assertEqual(len(result["external_transaction_ids"]), 8)

    def test_duplicate_rows_and_packages_commit_once(self):
        self.activity.append(self.activity[0].copy())
        first = self.ingest()
        state = self.ledger.state_id()
        self.assertEqual(first["duplicate_rows"], 1)
        self.assertEqual(
            reconcile_package(self.package, self.ledger, commit=True)["import_status"],
            "already_imported",
        )
        self.assertEqual(self.ledger.state_id(), state)

    def test_conflicting_id_is_reported_and_nothing_is_committed(self):
        self.activity.append({**self.activity[0], "cash_delta_usd": "201"})
        state = self.ledger.state_id()
        result = self.ingest()
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(any("Conflicting transaction ID" in i["error"] for i in result["issues"]))
        self.assertEqual(self.ledger.state_id(), state)

    def test_balance_difference_blocks_complete_coverage(self):
        self.manifest["accounts"][0]["closing"]["cash:USD"] = "899"
        result = self.ingest()
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(any(Decimal(d["difference"]) == -1 for d in result["differences"]))
        self.assertEqual(self.ledger.snapshot(END, [], known_at=KNOWN)["coverage"], {})

    def test_unmatched_internal_transfer_is_not_a_deposit(self):
        self.activity = [r for r in self.activity if r["transaction_id"] != "move-out"]
        result = self.ingest()
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(any("two equal" in i["error"] for i in result["issues"]))

    def test_transfer_in_transit_preserves_total_capital(self):
        self.ingest()
        at = "2024-01-05T12:00:00Z"
        snapshot = self.ledger.snapshot(at, [], known_at=KNOWN)
        self.assertEqual(Decimal(snapshot["nav_usd"]), 1100)
        transit = next(p for p in snapshot["positions"] if p["account_id"] == "bedrock:transit")
        self.assertEqual(Decimal(transit["quantity"]), 300)

    def test_future_statement_coverage_does_not_leak_backwards(self):
        self.ingest()
        snapshot = self.ledger.snapshot(START, observations()[0]["marks"])
        self.assertIsNone(snapshot["nav_usd"])
        self.assertEqual(snapshot["positions"], [])

    def test_hash_rowcount_inventory_and_partial_sources_fail(self):
        write_package(self.package, self.manifest, self.activity)
        (self.package / "activity.csv").write_bytes(b"modified")
        with self.assertRaisesRegex(ValidationError, "hash"):
            reconcile_package(self.package, self.ledger, commit=True)
        write_package(self.package, self.manifest, self.activity)
        data = json.loads((self.package / "manifest.json").read_text())
        data["files"][0]["rows"] += 1
        (self.package / "manifest.json").write_text(json.dumps(data))
        self.assertEqual(reconcile_package(self.package)["status"], "blocked")
        self.manifest["coverage"] = "partial"
        self.assertEqual(self.ingest()["status"], "blocked")

    def test_missing_page_is_not_synthesized(self):
        write_package(self.package, self.manifest, self.activity)
        data = json.loads((self.package / "manifest.json").read_text())
        data["files"].append({"name": "missing.csv", "sha256": "0" * 64, "rows": 1})
        (self.package / "manifest.json").write_text(json.dumps(data))
        with self.assertRaises(FileNotFoundError):
            reconcile_package(self.package, self.ledger, commit=True)

    def test_unknown_transaction_and_identity_are_visible_errors(self):
        self.activity[0]["kind"] = "unrecognized"
        self.manifest["instruments"][0]["valid_from"] = "2025-01-01T00:00:00Z"
        result = self.ingest()
        errors = " ".join(i["error"] for i in result["issues"])
        self.assertIn("Unsupported transaction", errors)
        self.assertIn("Unresolved or ambiguous", errors)

    def test_ambiguous_symbol_mapping_fails(self):
        self.manifest["instruments"].append(copy.deepcopy(self.manifest["instruments"][0]))
        result = self.ingest()
        self.assertTrue(any("ambiguous" in i["error"] for i in result["issues"]))

    def test_exact_reversal_preserves_old_event(self):
        self.activity.append(
            row(
                "undo-buy",
                "broker",
                "2024-01-11T00:00:00Z",
                "correction",
                "202",
                qty="-0.004",
                symbol="BTC",
                fee="-2",
                reverses="buy",
            )
        )
        self.manifest["accounts"][1]["closing"].update({"cash:USD": "305", "crypto:bitcoin": "0"})
        self.assertEqual(self.ingest()["status"], "reconciled")
        with self.ledger.connection() as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM event_reversals").fetchone()[0], 1)
            self.assertIsNotNone(
                conn.execute(
                    "SELECT 1 FROM events WHERE event_id=?", (event_id("broker", "buy"),)
                ).fetchone()
            )

    def test_external_flow_reversal_retains_cashflow_classification(self):
        self.activity.append(
            row(
                "undo-income",
                "bank",
                "2024-01-04T00:00:00Z",
                "correction",
                "-200",
                reverses="income",
            )
        )
        self.manifest["accounts"][0]["closing"]["cash:USD"] = "698"
        self.manifest["accounts"][0]["settled_cash_usd"] = "698"
        self.assertEqual(self.ingest()["status"], "reconciled")
        self.assertEqual(
            list(self.ledger.external_flows(START, END, KNOWN).values()), ["200", "-200"]
        )

    def test_nonexact_and_repeated_reversals_are_blocked(self):
        self.activity.append(
            row(
                "bad-reversal",
                "bank",
                "2024-01-04T00:00:00Z",
                "correction",
                "-199",
                reverses="income",
            )
        )
        self.assertEqual(self.ingest()["status"], "blocked")
        self.activity[-1]["cash_delta_usd"] = "-200"
        self.activity.append({**self.activity[-1], "transaction_id": "second-reversal"})
        self.assertTrue(any("exactly reverse" in i["error"] for i in self.ingest()["issues"]))

    def test_split_quantity_delta_uses_stable_identity(self):
        self.manifest["instruments"].append(
            {
                "symbol": "EXAMPLE",
                "instrument_id": "equity:example",
                "valid_from": START,
                "valid_to": None,
                "source_ref": "test:synthetic-stock",
            }
        )
        self.manifest["accounts"][1]["opening"]["equity:example"] = "2"
        self.manifest["accounts"][1]["closing"]["equity:example"] = "4"
        self.activity.append(
            row("split", "broker", "2024-01-14T00:00:00Z", "split", "0", qty="2", symbol="EXAMPLE")
        )
        self.assertEqual(self.ingest()["status"], "reconciled")

    def test_unknown_cash_and_policy_keep_capital_unknown(self):
        self.manifest["accounts"][0]["settled_cash_usd"] = None
        self.assertEqual(self.ingest()["status"], "reconciled")
        p = policy()
        p["reserve_usd"] = None
        report = phase_one_report(self.ledger, observations(), p, KNOWN)
        self.assertEqual(report["capital_plan"]["status"], "blocked")
        self.assertIsNone(report["capital_plan"]["capital_proposal_usd"])

    def test_understated_holds_and_overstated_settled_cash_block_import(self):
        self.manifest["accounts"][1]["cash_holds_usd"] = "50"
        self.manifest["accounts"][0]["settled_cash_usd"] = "899"
        errors = " ".join(i["error"] for i in self.ingest()["issues"])
        self.assertIn("holds omit", errors)
        self.assertIn("Settled cash exceeds", errors)

    def test_shortfall_and_fractional_allocations_cannot_create_money(self):
        self.ingest()
        p = policy()
        p.update(reserve_usd="1000", max_new_capital_usd="1000")
        report = phase_one_report(self.ledger, observations(), p, KNOWN)
        self.assertEqual(report["capital_plan"]["capital_proposal_usd"], "0.00")
        self.assertEqual(Decimal(report["capital_plan"]["shortfall_usd"]), 300)
        p.update(
            reserve_usd="600",
            max_new_capital_usd="0.01",
            allocation_weights={"a": "0.5", "b": "0.5"},
        )
        result = phase_one_report(self.ledger, observations(), p, KNOWN)["capital_plan"]
        self.assertEqual(sum(Decimal(v) for v in result["allocation_proposal"].values()), 0)
        self.assertEqual(result["unallocated_rounding_cash_usd"], "0.01")

    def test_report_is_deterministic_and_html_escapes_source_text(self):
        self.manifest["accounts"][0]["provider_scope"] = '<script>alert("fixture")</script>'
        self.ingest()
        report = phase_one_report(self.ledger, observations(), policy(), KNOWN)
        self.assertEqual(report, phase_one_report(self.ledger, observations(), policy(), KNOWN))
        with localcontext() as ctx:
            ctx.prec = 6
            self.assertEqual(report, phase_one_report(self.ledger, observations(), policy(), KNOWN))
        html = render_report(report)
        self.assertIn("SYNTHETIC TEST FIXTURE", html)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_journal_change_mid_report_is_rejected(self):
        self.ingest()
        with (
            patch.object(self.ledger, "state_id", side_effect=["first", "second"]),
            self.assertRaisesRegex(ValidationError, "changed"),
        ):
            journal_performance(self.ledger, observations(), KNOWN)

    def test_zero_nav_keeps_cash_report_usable_without_inventing_returns(self):
        self.activity = []
        for account in self.manifest["accounts"]:
            account.update(
                opening={"cash:USD": "0"},
                closing={"cash:USD": "0"},
                settled_cash_usd="0",
                cash_holds_usd="0",
            )
        self.ingest()
        p = policy()
        p.update(reserve_usd="0", bills_usd="0", research_usd="0")
        report = phase_one_report(self.ledger, observations(), p, KNOWN)
        self.assertEqual(report["status"], "incomplete")
        self.assertIsNone(report["performance"]["performance"])
        self.assertEqual(report["capital_plan"]["capital_proposal_usd"], "0.00")

    def test_nonpositive_pre_flow_nav_does_not_invent_a_unit_price(self):
        for account in self.manifest["accounts"]:
            account.update(
                opening={"cash:USD": "0"},
                closing={"cash:USD": "0"},
                settled_cash_usd="0",
                cash_holds_usd="0",
            )
        self.manifest["accounts"][0].update(
            opening={"cash:USD": "100"}, closing={"cash:USD": "150"}, settled_cash_usd="150"
        )
        self.activity = [
            row("loss", "bank", "2024-01-02T00:00:00Z", "fee", "-150", fee="150"),
            row("recapitalization", "bank", FLOW, "deposit", "200"),
        ]
        self.assertEqual(self.ingest()["status"], "reconciled")
        report = phase_one_report(self.ledger, observations(), policy(), KNOWN)
        self.assertEqual(report["status"], "incomplete")
        self.assertIsNone(report["performance"]["performance"])
        self.assertTrue(
            any("before flow" in issue["error"] for issue in report["performance"]["issues"])
        )
        self.assertIn("before flow", render_report(report))

    def test_cli_checks_and_imports_a_package(self):
        write_package(self.package, self.manifest, self.activity)
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["check-package", "--package", str(self.package)]), 0)
        self.assertEqual(json.loads(output.getvalue())["import_status"], "not_imported")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                main(
                    [
                        "import-package",
                        "--package",
                        str(self.package),
                        "--db",
                        str(self.ledger.path),
                    ]
                ),
                0,
            )

    def next_period(self):
        self.manifest["period_start"] = END
        self.manifest["period_end"] = "2024-02-02T00:00:00Z"
        self.manifest["available_at"] = "2024-02-03T00:00:00Z"
        for account in self.manifest["accounts"]:
            account["opening"] = account["closing"].copy()
        self.activity = []

    def test_pending_transaction_can_settle_in_the_next_period(self):
        self.ingest()
        self.next_period()
        self.activity.append(
            row(
                "pending-buy",
                "broker",
                "2024-02-01T12:00:00Z",
                "trade",
                "-51",
                qty="0.001",
                symbol="BTC",
                fee="1",
            )
        )
        account = self.manifest["accounts"][1]
        account["closing"].update({"cash:USD": "52", "crypto:bitcoin": "0.005"})
        account.update(settled_cash_usd="52", cash_holds_usd="0")
        self.assertEqual(self.ingest()["status"], "reconciled")
        at = self.manifest["period_end"]
        mark = {**observations()[-1]["marks"][0], "event_time": at, "available_at": at}
        snapshot = self.ledger.snapshot(at, [mark], known_at=self.manifest["available_at"])
        self.assertEqual(snapshot["status"], "complete")
        self.assertEqual(Decimal(snapshot["nav_usd"]), 1125)
        self.assertEqual(
            list(self.ledger.external_flows(START, at, self.manifest["available_at"]).values()),
            ["200"],
        )

    def test_settled_transaction_cannot_regress_to_pending(self):
        self.ingest()
        self.next_period()
        self.activity.append(
            row(
                "buy",
                "broker",
                "2024-02-01T12:00:00Z",
                "trade",
                "-51",
                qty="0.001",
                symbol="BTC",
                fee="1",
                status="pending",
            )
        )
        self.assertTrue(any("regress" in i["error"] for i in self.ingest()["issues"]))

    def test_later_statement_cannot_reseed_existing_balances(self):
        self.ingest()
        self.next_period()
        self.manifest["accounts"][0]["opening"]["cash:USD"] = "1000"
        self.manifest["accounts"][0]["closing"]["cash:USD"] = "1000"
        before = self.ledger.state_id()
        self.assertEqual(self.ingest()["status"], "blocked")
        self.assertEqual(before, self.ledger.state_id())

    def test_in_transaction_closing_check_rolls_back_the_entire_import(self):
        original = self.ledger.import_bytes

        def altered(raw, *, evidence):
            closing = copy.deepcopy(evidence.closing)
            closing["bank"]["cash:USD"] = "899"
            return original(raw, evidence=replace(evidence, closing=closing))

        state = self.ledger.state_id()
        with (
            patch.object(self.ledger, "import_bytes", side_effect=altered),
            self.assertRaisesRegex(ValidationError, "balance differs"),
        ):
            self.ingest()
        self.assertEqual(self.ledger.state_id(), state)
        with self.ledger.connection() as conn:
            for table in (
                "events",
                "accounts",
                "source_files",
                "reconciliations",
                "coverage_windows",
            ):
                self.assertEqual(conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)

    def test_reused_symbol_resolves_by_date_without_joining_issuers(self):
        mappings = [
            {
                "symbol": "REUSED",
                "instrument_id": "equity:first",
                "valid_from": "2023-01-01T00:00:00Z",
                "valid_to": "2024-01-10T00:00:00Z",
            },
            {
                "symbol": "REUSED",
                "instrument_id": "equity:second",
                "valid_from": "2024-01-10T00:00:00Z",
                "valid_to": None,
            },
        ]
        self.assertEqual(resolve_symbol("REUSED", "2024-01-09T00:00:00Z", mappings), "equity:first")
        self.assertEqual(
            resolve_symbol("REUSED", "2024-01-10T00:00:00Z", mappings), "equity:second"
        )

    def test_same_original_cannot_be_reversed_again_in_another_package(self):
        self.activity.append(
            row(
                "undo-income",
                "bank",
                "2024-01-04T00:00:00Z",
                "correction",
                "-200",
                reverses="income",
            )
        )
        self.manifest["accounts"][0]["closing"]["cash:USD"] = "698"
        self.manifest["accounts"][0]["settled_cash_usd"] = "698"
        self.assertEqual(self.ingest()["status"], "reconciled")
        self.next_period()
        self.activity.append(
            row(
                "undo-again",
                "bank",
                "2024-02-01T12:00:00Z",
                "correction",
                "-200",
                reverses="income",
            )
        )
        self.manifest["accounts"][0]["closing"]["cash:USD"] = "498"
        self.manifest["accounts"][0]["settled_cash_usd"] = "498"
        self.assertEqual(self.ingest()["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
