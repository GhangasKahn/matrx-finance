from __future__ import annotations

from dataclasses import dataclass

from fredapi import Fred


@dataclass(slots=True)
class FredSeriesPoint:
    date: str
    value: float


class FREDSource:
    def __init__(self, api_key: str | None = None) -> None:
        self.fred = Fred(api_key=api_key)

    def fetch_series(self, series_id: str, limit: int = 500) -> list[FredSeriesPoint]:
        series = self.fred.get_series(series_id).dropna().tail(limit)
        out: list[FredSeriesPoint] = []
        for idx, value in series.items():
            out.append(FredSeriesPoint(date=str(idx.date()), value=float(value)))
        return out
