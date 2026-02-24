from __future__ import annotations

import ccxt
import pandas as pd


class CCXTSource:
    def __init__(self, exchange_id: str = "binance") -> None:
        exchange_cls = getattr(ccxt, exchange_id)
        self.exchange = exchange_cls({"enableRateLimit": True})

    def fetch_ohlcv(self, symbol: str, timeframe: str = "1h", limit: int = 1000) -> pd.DataFrame:
        rows = self.exchange.fetch_ohlcv(symbol=symbol, timeframe=timeframe, limit=limit)
        if not rows:
            raise ValueError(f"no data for symbol={symbol}")
        return pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume"])
