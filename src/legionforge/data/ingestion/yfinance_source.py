from __future__ import annotations

import pandas as pd
import yfinance as yf


class YFinanceSource:
    def fetch_ohlcv(self, symbol: str, period: str = "5y", interval: str = "1d") -> pd.DataFrame:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period, interval=interval, auto_adjust=False)
        if df.empty:
            raise ValueError(f"no data for symbol={symbol}")
        return df.reset_index()
