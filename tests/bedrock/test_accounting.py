from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, localcontext
from pathlib import Path

from legionforge.bedrock.benchmark import benchmark
from legionforge.bedrock.ledger import Ledger
from legionforge.bedrock.values import ValidationError, timestamp

AT = "2024-01-01T00:00:00Z"
LATER = "2024-01-02T00:00:00Z"


def event(key, postings, kind="opening", at=AT, available=AT):
    return {"event_id": key, "kind": kind, "event_time": at, "available_at": available,
            "postings": [{"account_id": a, "instrument_id": i, "quantity": q}
                         for a, i, q in postings]}


def statement():
    return {
        "schema_version": 1, "data_mode": "contract_fixture", "source_ref": "test:synthetic-journal",
        "accounts": [{"account_id": "bank", "in_scope": True},
                     {"account_id": "broker", "in_scope": True},
                     {"account_id": "outside", "in_scope": False}],
        "coverage": [{"account_id": a, "as_of": AT, "available_at": AT, "status": "complete"}
                     for a in ("bank", "broker")],
        "events": [event("open", [("bank", "cash:USD", "1000"),
                                  ("outside", "cash:USD", "-1000"),
                                  ("broker", "crypto:bitcoin", "0.01"),
                                  ("outside", "crypto:bitcoin", "-0.01")])],
    }


def marks(at=AT, price="50000"):
    return [{"instrument_id": "crypto:bitcoin", "event_time": at, "available_at": at,
             "price_usd": price, "source_ref": "test:synthetic-mark"}]


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.ledger = Ledger(Path(self.temp.name) / "journal.db")

    def ingest(self, payload):
        return self.ledger.import_bytes(json.dumps(payload).encode())

    def test_empty_inventory_is_unknown_not_zero(self):
        result = self.ledger.snapshot(AT, [])
        self.assertEqual(result["status"], "incomplete")
        self.assertIsNone(result["nav_usd"])

    def test_balanced_opening_and_btc_valuation(self):
        self.ingest(statement())
        result = self.ledger.snapshot(AT, marks())
        self.assertEqual(Decimal(result["nav_usd"]), Decimal("1500"))
        self.assertEqual(Decimal(result["nav_btc"]), Decimal("0.03"))
        self.assertEqual(result["net_external_flow_usd_since_inception"], "0")

    def test_raw_source_and_event_deduplication(self):
        payload = statement()
        first = self.ingest(payload)
        self.assertEqual(self.ingest(payload)["status"], "already_imported")
        payload["source_ref"] = "test:second-export"
        self.assertEqual(self.ingest(payload)["new_events"], 0)
        with self.ledger.connection() as conn:
            raw = conn.execute("SELECT raw FROM sources WHERE sha256=?",
                               (first["source_sha256"],)).fetchone()[0]
        self.assertEqual(json.loads(raw), statement())
        self.assertEqual(Decimal(self.ledger.snapshot(AT, marks())["nav_usd"]), 1500)

    def test_concurrent_duplicate_imports_commit_once(self):
        raw = json.dumps(statement()).encode()
        def worker(_):
            return Ledger(self.ledger.path).import_bytes(raw)["new_events"]
        with ThreadPoolExecutor(max_workers=4) as workers:
            self.assertEqual(sum(workers.map(worker, range(8))), 1)
        self.assertEqual(Decimal(self.ledger.snapshot(AT, marks())["nav_usd"]), 1500)

    def test_conflicting_event_rolls_back_entire_import(self):
        self.ingest(statement())
        payload = statement()
        payload["accounts"].append({"account_id": "new", "in_scope": True})
        payload["events"][0]["postings"][0]["quantity"] = "1200"
        payload["events"][0]["postings"][1]["quantity"] = "-1200"
        with self.assertRaisesRegex(ValidationError, "Conflicting event_id"):
            self.ingest(payload)
        with self.ledger.connection() as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM sources").fetchone()[0], 1)
            self.assertIsNone(conn.execute("SELECT 1 FROM accounts WHERE account_id='new'").fetchone())

    def test_unbalanced_and_float_inputs_fail_atomically(self):
        for quantity in ("999", 1000.0, "NaN", "1e3"):
            with self.subTest(quantity=quantity):
                payload = statement()
                payload["events"][0]["postings"][0]["quantity"] = quantity
                with self.assertRaises(ValidationError):
                    self.ingest(payload)
        self.assertIsNone(self.ledger.snapshot(AT, marks())["nav_usd"])

    def test_internal_transfer_does_not_create_income_or_nav(self):
        payload = statement()
        payload["events"].append(event("move", [("bank", "cash:USD", "-100"),
                                                ("broker", "cash:USD", "100")], "transfer"))
        self.ingest(payload)
        result = self.ledger.snapshot(AT, marks())
        self.assertEqual(Decimal(result["nav_usd"]), 1500)
        self.assertEqual(result["net_external_flow_usd_since_inception"], "0")

    def test_mislabeled_external_transfer_is_rejected(self):
        payload = statement()
        payload["events"].append(event("bad", [("bank", "cash:USD", "-100"),
                                               ("outside", "cash:USD", "100")], "transfer"))
        with self.assertRaisesRegex(ValidationError, "within portfolio scope"):
            self.ingest(payload)

    def test_deposit_and_fee_have_distinct_performance_treatment(self):
        payload = statement()
        payload["events"] += [
            event("deposit", [("bank", "cash:USD", "100"), ("outside", "cash:USD", "-100")], "deposit"),
            event("fee", [("broker", "cash:USD", "-2"), ("outside", "cash:USD", "2")], "fee"),
        ]
        self.ingest(payload)
        result = self.ledger.snapshot(AT, marks())
        self.assertEqual(Decimal(result["nav_usd"]), 1598)
        self.assertEqual(result["net_external_flow_usd_since_inception"], "100")

    def test_late_fact_is_hidden_until_its_availability(self):
        payload = statement()
        payload["events"][0]["available_at"] = LATER
        # The importer must not assert complete coverage before the event arrived.
        payload["coverage"] = [{**x, "available_at": LATER} for x in payload["coverage"]]
        self.ingest(payload)
        before = self.ledger.snapshot(AT, marks())
        self.assertIsNone(before["nav_usd"])
        self.assertEqual(before["positions"], [])
        after = self.ledger.snapshot(AT, marks(), known_at=LATER)
        self.assertEqual(Decimal(after["nav_usd"]), 1500)

    def test_partial_and_stale_coverage_do_not_produce_total_nav(self):
        payload = statement()
        payload["coverage"][1]["status"] = "partial"
        self.ingest(payload)
        result = self.ledger.snapshot(AT, marks())
        self.assertIsNone(result["nav_usd"])
        self.assertEqual(Decimal(result["known_positions_subtotal_usd"]), 1500)
        self.assertIsNone(self.ledger.snapshot(LATER, marks(LATER))["nav_usd"])

    def test_missing_stale_and_future_marks_block_valuation(self):
        self.ingest(statement())
        for price_marks in ([], marks(LATER), marks("2023-12-31T00:00:00Z")):
            with self.subTest(marks=price_marks):
                result = self.ledger.snapshot(AT, price_marks)
                self.assertIsNone(result["nav_usd"])
                self.assertEqual(result["missing_or_stale_marks"], ["crypto:bitcoin"])

    def test_conflicting_marks_are_not_arbitrarily_selected(self):
        self.ingest(statement())
        with self.assertRaisesRegex(ValidationError, "Conflicting marks"):
            self.ledger.snapshot(AT, marks() + marks(price="60000"))

    def test_stable_instrument_id_does_not_alias_by_ticker(self):
        self.ingest(statement())
        wrong = marks()
        wrong[0]["instrument_id"] = "BTC"
        self.assertIsNone(self.ledger.snapshot(AT, wrong)["nav_usd"])

    def test_fixture_data_cannot_enter_statement_database(self):
        self.ingest(statement())
        payload = statement()
        payload["data_mode"] = "statement"
        with self.assertRaisesRegex(ValidationError, "separate databases"):
            self.ingest(payload)

    def test_append_only_tables_reject_rewrite(self):
        self.ingest(statement())
        with self.ledger.connection() as conn:
            for query in ("DELETE FROM events", "UPDATE postings SET quantity='999'"):
                with self.assertRaisesRegex(sqlite3.IntegrityError, "append-only"):
                    conn.execute(query)

    def test_duplicate_json_keys_and_local_times_are_rejected(self):
        with self.assertRaisesRegex(ValidationError, "Duplicate JSON key"):
            self.ledger.import_bytes(b'{"schema_version":1,"schema_version":2}')
        with self.assertRaises(ValidationError):
            timestamp("2024-01-01T00:00:00")
        self.assertEqual(timestamp(AT), timestamp("2024-01-01T00:00:00+00:00"))

    def test_misspelled_fields_cannot_be_silently_dropped(self):
        payload = statement()
        payload["eventz"] = payload.pop("events")
        with self.assertRaisesRegex(ValidationError, "Expected exactly"):
            self.ingest(payload)
        self.assertIsNone(self.ledger.snapshot(AT, marks())["nav_usd"])

    def test_liability_and_correcting_split_preserve_economic_value(self):
        payload = statement()
        for posting in payload["events"][0]["postings"]:
            if posting["instrument_id"] == "crypto:bitcoin":
                posting["instrument_id"] = "equity:fixture-share"
                posting["quantity"] = "1" if posting["account_id"] == "broker" else "-1"
        payload["accounts"].append({"account_id": "loan", "in_scope": True})
        payload["coverage"].append({"account_id": "loan", "as_of": AT,
                                    "available_at": AT, "status": "complete"})
        payload["events"] += [
            event("liability", [("loan", "cash:USD", "-100"), ("outside", "cash:USD", "100")], "opening"),
            event("split", [("broker", "equity:fixture-share", "1"),
                            ("outside", "equity:fixture-share", "-1")], "split"),
        ]
        self.ingest(payload)
        prices = [{**marks(price="250")[0], "instrument_id": "equity:fixture-share"}]
        result = self.ledger.snapshot(AT, prices)
        self.assertEqual(Decimal(result["nav_usd"]), 1400)
        debt = next(p for p in result["positions"] if p["account_id"] == "loan")
        self.assertEqual(Decimal(debt["value_usd"]), -100)
        self.assertEqual(result["net_external_flow_usd_since_inception"], "0")


class BenchmarkTests(unittest.TestCase):
    def point(self, at=AT, nav="100", btc="50", flow="0"):
        return {"at": at, "nav_usd": nav, "btc_usd": btc, "external_flow_usd": flow}

    def test_deposit_does_not_inflate_return(self):
        result = benchmark([self.point(), self.point(LATER, "150", flow="50")])["points"][-1]
        self.assertEqual(Decimal(result["usd_time_weighted_return"]), 0)
        self.assertEqual(Decimal(result["btc_shadow_nav_usd"]), 150)

    def test_withdrawal_issues_fewer_units_without_changing_return(self):
        result = benchmark([self.point(), self.point(LATER, "60", "55", "-50")])["points"][-1]
        self.assertEqual(Decimal(result["usd_time_weighted_return"]), Decimal("0.1"))
        self.assertEqual(Decimal(result["btc_relative_return"]), 0)

    def test_outperforming_usd_can_underperform_bitcoin(self):
        result = benchmark([self.point(), self.point(LATER, "110", "60")])["points"][-1]
        self.assertGreater(Decimal(result["usd_time_weighted_return"]), 0)
        self.assertLess(Decimal(result["btc_relative_return"]), 0)

    def test_shadow_exhaustion_never_creates_a_borrowed_btc_position(self):
        result = benchmark([self.point(), self.point(LATER, "100", "10", "-100")])["points"][-1]
        self.assertEqual(result["btc_shadow_status"], "exhausted")
        self.assertIsNone(result["btc_shadow_nav_usd"])

    def test_invalid_cashflow_and_time_order_rejected(self):
        for points in ([self.point(flow="100")], [self.point(), self.point()],
                       [self.point(), self.point(LATER, "10", flow="20")]):
            with self.subTest(points=points), self.assertRaises(ValidationError):
                benchmark(points)

    def test_decimal_precision_is_local_and_reproducible(self):
        points = [self.point(), self.point(LATER, "113.123456789", "57.123456789", "1.2")]
        expected = benchmark(points)
        with localcontext() as ctx:
            ctx.prec = 6
            self.assertEqual(benchmark(points), expected)


if __name__ == "__main__":
    unittest.main()
