from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal, localcontext
from pathlib import Path
from unittest.mock import patch

from legionforge.bedrock.__main__ import main
from legionforge.bedrock.market import capture_btc
from legionforge.bedrock.paper import Bar, read_bars, replay
from legionforge.bedrock.values import ValidationError, digest, timestamp
from legionforge.brokers.alpaca import AlpacaAdapter
from legionforge.brokers.base import ExecutionStage, OrderIntent
from legionforge.brokers.coinbase_advanced import CoinbaseAdvancedTradeAdapter
from legionforge.brokers.ibkr import IBKRAdapter


def bars(count=10):
    result = []
    first = datetime(2024, 1, 1, tzinfo=UTC)
    for i in range(count):
        opened = timestamp((first + timedelta(days=i)).isoformat())
        closed = timestamp((first + timedelta(days=i+1)).isoformat())
        p = Decimal(100 + i)
        result.append(Bar(opened, closed, closed, p, p+2, p-2, p+1, Decimal("1000")))
    return result


class ReplayTests(unittest.TestCase):
    def test_replay_precision_is_independent_of_callers_context(self):
        sample = bars()
        options = {"lookback": 2, "fee_bps": "10.123456789", "slippage_bps": "5.123456789"}
        expected = replay(sample, **options)
        with localcontext() as ctx:
            ctx.prec = 6
            self.assertEqual(replay(sample, **options), expected)

    def test_replay_is_identical_and_cannot_go_live(self):
        result = replay(bars(), lookback=2)
        self.assertEqual(result, replay(bars(), lookback=2))
        self.assertFalse(result["live_enabled"])
        self.assertFalse(result["production_ready"])
        self.assertTrue(result["fills"])
        self.assertTrue(all(Decimal(row["cash_usd"]) >= 0 for row in result["curve"]))

    def test_signals_are_strictly_earlier_than_execution(self):
        result = replay(bars(), lookback=2)
        for fill in result["fills"]:
            self.assertLess(fill["signal_available_at"], fill["at"])
        self.assertEqual(result["fills"][0]["at"], bars()[3].open_time)

    def test_future_bars_cannot_change_existing_trades(self):
        short = replay(bars(6), lookback=2)
        longer = bars(10)
        longer[8] = replace(longer[8], close=Decimal("1"), low=Decimal("1"))
        full = replay(longer, lookback=2)
        self.assertEqual(short["curve"], full["curve"][:6])
        self.assertEqual(short["fills"], [f for f in full["fills"] if f["at"] < bars(7)[6].open_time])

    def test_current_bar_close_and_volume_do_not_change_its_opening_fill(self):
        original = bars()
        changed = bars()
        changed[3] = replace(changed[3], close=Decimal("999"), high=Decimal("999"), volume=Decimal("0.01"))
        base = replay(original, lookback=2)["fills"][0]
        alternate = replay(changed, lookback=2)["fills"][0]
        self.assertEqual(base, alternate)

    def test_delayed_availability_delays_the_signal(self):
        delayed = [replace(bar, available_at=bars(20)[15].close_time) for bar in bars()]
        self.assertEqual(replay(delayed, lookback=2)["fills"], [])

    def test_gaps_duplicate_bars_and_invalid_ohlc_fail(self):
        bad_cases = [bars()[:3] + bars()[4:], [bars()[0]] + bars(),
                     [replace(bars()[0], low=Decimal("200"))] + bars()[1:]]
        for case in bad_cases:
            with self.subTest(case=case), self.assertRaises(ValidationError):
                replay(case, lookback=2)

    def test_invalid_costs_allocation_and_small_samples_fail(self):
        for kwargs in ({"fee_bps": "-1"}, {"slippage_bps": "10000"},
                       {"max_allocation": "1.01"}, {"lookback": 30}, {"cash": "bad"}):
            if "cash" in kwargs:
                kwargs = {"initial_cash": kwargs["cash"]}
            with self.subTest(kwargs=kwargs), self.assertRaises(ValidationError):
                replay(bars(), **kwargs)

    def test_fees_and_slippage_lower_ending_nav(self):
        free = replay(bars(), lookback=2, fee_bps="0", slippage_bps="0")
        costly = replay(bars(), lookback=2, fee_bps="50", slippage_bps="50")
        self.assertLess(Decimal(costly["ending_nav_usd"]), Decimal(free["ending_nav_usd"]))
        self.assertGreater(Decimal(costly["total_fees_usd"]), 0)


class CaptureTests(unittest.TestCase):
    def response(self):
        return [[1704067200, 98, 103, 100, 102, 500], [1704153600, 99, 105, 102, 104, 500]]

    def test_captured_source_hashes_and_tampering(self):
        raw = json.dumps(self.response()).encode()
        with tempfile.TemporaryDirectory() as root:
            target = Path(root) / "capture"
            with patch("legionforge.bedrock.market.urlopen", return_value=io.BytesIO(raw)):
                result = capture_btc("2024-01-01T00:00:00Z", "2024-01-03T00:00:00Z", target)
            manifest = json.loads((target / "manifest.json").read_bytes())
            data = (target / "bars.csv").read_bytes()
            self.assertEqual(result["raw_sha256"], digest(raw))
            self.assertEqual(len(read_bars(data, manifest)), 2)
            with self.assertRaisesRegex(ValidationError, "hash"):
                read_bars(data + b"\n", manifest)

    def test_missing_candle_does_not_create_a_capture(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root) / "capture"
            with patch("legionforge.bedrock.market.urlopen", return_value=io.BytesIO(b"[]")):
                with self.assertRaisesRegex(ValidationError, "Incomplete"):
                    capture_btc("2024-01-01T00:00:00Z", "2024-01-03T00:00:00Z", target)
            self.assertFalse(target.exists())

    def test_existing_capture_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("legionforge.bedrock.market.urlopen",
                       return_value=io.BytesIO(json.dumps(self.response()).encode())):
                with self.assertRaises(FileExistsError):
                    capture_btc("2024-01-01T00:00:00Z", "2024-01-03T00:00:00Z", Path(root))


class BoundaryTests(unittest.TestCase):
    def test_all_legacy_stubs_reject_live_even_with_credentials(self):
        order = OrderIntent("BTC-USD", "buy", 0.01)
        adapters = [AlpacaAdapter("fixture", "fixture"),
                    CoinbaseAdvancedTradeAdapter("fixture", "fixture"),
                    IBKRAdapter("fixture", "fixture")]
        for adapter in adapters:
            with self.subTest(adapter=adapter.name):
                self.assertFalse(adapter.place_order(order, ExecutionStage.LIVE).accepted)
                result = adapter.place_order(order, ExecutionStage.PAPER)
                self.assertIn("no order sent", result.detail)

    def test_doctor_requires_no_credentials(self):
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["doctor"]), 0)
        self.assertFalse(json.loads(output.getvalue())["live_enabled"])

    def test_cli_error_is_structured_and_nonzero(self):
        with redirect_stderr(io.StringIO()) as error:
            self.assertEqual(main(["benchmark", "--input", "/missing/bedrock-input.json"]), 2)
        self.assertEqual(json.loads(error.getvalue())["status"], "error")


if __name__ == "__main__":
    unittest.main()
