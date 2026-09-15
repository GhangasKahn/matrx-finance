"""Causal, deterministic BTC spot bar replay. No broker or account dependency."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal, localcontext

from .values import ValidationError, amount, decimal_text, digest, timestamp


@dataclass(frozen=True)
class Bar:
    open_time: str
    close_time: str
    available_at: str
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal


def read_bars(raw: bytes, manifest: dict) -> list[Bar]:
    if manifest.get("schema_version") != 1 or manifest.get("instrument_id") != "crypto:bitcoin":
        raise ValidationError("This baseline supports schema 1 and crypto:bitcoin only")
    if manifest.get("data_mode") not in ("historical_market", "contract_fixture"):
        raise ValidationError("Explicit historical_market or contract_fixture data_mode required")
    if not manifest.get("source_ref") or not manifest.get("availability_rule"):
        raise ValidationError("Source and availability convention are required")
    if manifest.get("sha256") != digest(raw):
        raise ValidationError("Market data hash does not match manifest")
    bars = []
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8"))):
        bar = Bar(
            timestamp(row["open_time"]), timestamp(row["close_time"]),
            timestamp(row["available_at"]), amount(row["open"], positive=True),
            amount(row["high"], positive=True), amount(row["low"], positive=True),
            amount(row["close"], positive=True), amount(row["volume"]),
        )
        bars.append(bar)
    validate_bars(bars)
    return bars


def validate_bars(bars: list[Bar]) -> None:
    if len(bars) < 2:
        raise ValidationError("At least two closed bars are required")
    previous = None
    for bar in bars:
        times = (bar.open_time, bar.close_time, bar.available_at)
        if tuple(timestamp(t) for t in times) != times:
            raise ValidationError("Bar timestamps must be canonical UTC; use read_bars for CSV")
        if not all(isinstance(v, Decimal) and v.is_finite() for v in (
            bar.open, bar.high, bar.low, bar.close, bar.volume
        )):
            raise ValidationError("Bar values must be finite Decimals")
        if min(bar.open, bar.high, bar.low, bar.close) <= 0 or bar.volume < 0:
            raise ValidationError("Prices must be positive and volume nonnegative")
        if not bar.low <= min(bar.open, bar.close) <= max(bar.open, bar.close) <= bar.high:
            raise ValidationError("OHLC prices are inconsistent")
        if bar.open_time >= bar.close_time or bar.available_at < bar.close_time:
            raise ValidationError("Bar cannot be available before closing")
        if previous is not None and previous.close_time != bar.open_time:
            raise ValidationError("Duplicate, missing or overlapping bar; gaps cannot be forward-filled")
        previous = bar


def replay(bars: list[Bar], *, initial_cash: str = "10000", lookback: int = 20,
           max_allocation: str = "0.5", fee_bps: str = "10", slippage_bps: str = "5") -> dict:
    validate_bars(bars)
    if type(lookback) is not int or lookback < 2 or len(bars) < lookback + 2:
        raise ValidationError("Lookback must be >=2 with at least lookback+2 bars")
    cash = initial = amount(initial_cash, positive=True)
    allocation, fee_input, slip_input = amount(max_allocation), amount(fee_bps), amount(slippage_bps)
    if not 0 < allocation <= 1 or not 0 <= fee_input < 10000 or not 0 <= slip_input < 10000:
        raise ValidationError("Allocation must be in (0,1]; costs must be in [0,10000) bps")
    quantity, total_fees = Decimal(0), Decimal(0)
    curve, fills = [], []
    step = Decimal("0.00000001")
    with localcontext() as ctx:
        ctx.prec = 60
        fee, slip = fee_input / 10000, slip_input / 10000
        for index, bar in enumerate(bars):
            # Strictly earlier availability prevents a same-boundary close-to-open fill.
            visible = [p for p in bars[:index] if p.available_at < bar.open_time]
            signal_bar = None
            target = Decimal(0)
            if len(visible) >= lookback:
                signal_bar = visible[-1]
                mean = sum((p.close for p in visible[-lookback:]), Decimal(0)) / lookback
                target = allocation if signal_bar.close > mean else Decimal(0)
            nav_at_open = cash + quantity * bar.open
            desired = (nav_at_open * target / bar.open).quantize(step, rounding=ROUND_DOWN)
            delta = desired - quantity
            volume_cap = visible[-1].volume * Decimal("0.01") if visible else Decimal(0)
            if delta != 0 and volume_cap > 0:
                side = "buy" if delta > 0 else "sell"
                price = bar.open * (1 + slip if delta > 0 else 1 - slip)
                capacity = cash / (price * (1 + fee)) if delta > 0 else quantity
                # Only previously available volume can constrain an opening fill.
                # This is a coarse liquidity proxy, not a real exchange queue.
                size = min(abs(delta), capacity, volume_cap)
                size = size.quantize(step, rounding=ROUND_DOWN)
                if size > 0:
                    notional = size * price
                    cost = notional * fee
                    cash += -(notional + cost) if delta > 0 else notional - cost
                    quantity += size if delta > 0 else -size
                    total_fees += cost
                    fills.append({
                        "at": bar.open_time, "side": side, "quantity": decimal_text(size),
                        "price_usd": decimal_text(price), "fee_usd": decimal_text(cost),
                        "signal_available_at": signal_bar.available_at if signal_bar else None,
                        "fill_model": "open_plus_costs_with_prior_bar_volume_proxy",
                    })
            if cash < 0 or quantity < 0:
                raise AssertionError("Spot replay must never borrow cash or inventory")
            nav = cash + quantity * bar.close
            curve.append({"at": bar.close_time, "cash_usd": decimal_text(cash),
                          "btc_quantity": decimal_text(quantity), "nav_usd": decimal_text(nav),
                          "target_weight": decimal_text(target)})
        ending = cash + quantity * bars[-1].close
        btc_growth = bars[-1].close / bars[0].open
        return {
            "schema_version": 1, "mode": "historical_paper_replay", "live_enabled": False,
            "production_ready": False, "strategy": "btc_trailing_mean_v1",
            "parameters": {"lookback": lookback, "initial_cash_usd": initial_cash,
                           "max_allocation": max_allocation, "fee_bps": fee_bps,
                           "slippage_bps": slippage_bps},
            "ending_nav_usd": decimal_text(ending), "total_fees_usd": decimal_text(total_fees),
            "strategy_return": decimal_text(ending / initial - 1),
            "btc_buy_hold_gross_return": decimal_text(btc_growth - 1),
            "btc_relative_return": decimal_text((ending / initial) / btc_growth - 1),
            "fills": fills, "curve": curve,
            "limitations": ["Historical simulation, not forward paper or observed execution",
                            "BTC benchmark is gross; strategy includes configured hypothetical costs",
                            "No spread history, queue, latency calibration, tax, or market impact model",
                            "Fill cap is 1% of prior available bar volume; not an intrabar model",
                            "Maximum allocation is a rebalance target, not a continuous exposure limit",
                            "No holdout validation, parameter search, or alpha claim"],
        }
