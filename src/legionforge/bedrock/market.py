"""Read-only capture of public Coinbase Exchange BTC-USD daily candles."""

from __future__ import annotations

import csv
import io
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .paper import read_bars
from .values import ValidationError, canonical, decimal_text, digest, timestamp


def capture_btc(start: str, end: str, directory: Path) -> dict:
    start, end = timestamp(start), timestamp(end)
    first, last = datetime.fromisoformat(start), datetime.fromisoformat(end)
    now = datetime.now(UTC)
    if first.time().isoformat() != "00:00:00" or last.time().isoformat() != "00:00:00":
        raise ValidationError("Daily capture boundaries must be UTC midnight")
    count = (last - first).days
    if not 2 <= count <= 299 or last > now:
        raise ValidationError("Capture requires 2–299 completed days, with end exclusive")
    query = urlencode({"start": start, "end": end, "granularity": "86400"})
    url = "https://api.exchange.coinbase.com/products/BTC-USD/candles?" + query
    request = Request(url, headers={"User-Agent": "BEDROCK-research/0.1", "Accept": "application/json"})
    with urlopen(request, timeout=30) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValidationError("Market response too large")
    payload = json.loads(raw, parse_float=Decimal)
    if not isinstance(payload, list):
        raise ValidationError("Expected candle array from Coinbase")
    rows = {}
    for item in payload:
        if not isinstance(item, list) or len(item) != 6 or type(item[0]) is not int:
            raise ValidationError("Unexpected Coinbase candle schema")
        opened = datetime.fromtimestamp(item[0], UTC)
        if not first <= opened < last:
            continue  # Coinbase may include candles outside the requested window.
        if opened in rows:
            raise ValidationError("Duplicate candle received")
        closed = opened + timedelta(days=1)
        low, high, opening, close, volume = [Decimal(str(x)) for x in item[1:]]
        rows[opened] = [timestamp(opened.isoformat()), timestamp(closed.isoformat()),
                        timestamp(closed.isoformat()), *map(decimal_text, (opening, high, low, close, volume))]
    expected = [first + timedelta(days=i) for i in range(count)]
    if sorted(rows) != expected:
        raise ValidationError("Incomplete candle window; missing bars are not synthesized")
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["open_time", "close_time", "available_at", "open", "high", "low", "close", "volume"])
    writer.writerows(rows[at] for at in expected)
    data = stream.getvalue().encode()
    manifest = {
        "schema_version": 1, "instrument_id": "crypto:bitcoin", "venue_product": "BTC-USD",
        "data_mode": "historical_market", "source_ref": url, "sha256": digest(data),
        "raw_sha256": digest(raw), "retrieved_at": timestamp(datetime.now(UTC).isoformat()),
        "availability_rule": "Assumed available at bucket close; exact publication times unverified",
        "revision_policy": "Frozen response at retrieval; not a historical point-in-time archive",
        "start": start, "end_exclusive": end, "rows": count,
        "usage": "Local research capture; verify applicable data terms before redistribution",
    }
    read_bars(data, manifest)  # Validate before publishing the capture directory.
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "raw.json").write_bytes(raw)
    (directory / "bars.csv").write_bytes(data)
    (directory / "manifest.json").write_text(canonical(manifest) + "\n", encoding="utf-8")
    return {"status": "captured", "directory": str(directory), **manifest}
