from __future__ import annotations

from dataclasses import dataclass

import httpx


@dataclass(slots=True)
class ClimateSignal:
    source: str
    metric: str
    value: float
    ts: str


class NASANOOACollector:
    def fetch_noaa_global_temp(self) -> ClimateSignal:
        # Public NOAA sample endpoint for global anomaly dataset metadata.
        url = "https://www.ncei.noaa.gov/cag/global/time-series"
        with httpx.Client(timeout=30) as client:
            response = client.get(url)
            response.raise_for_status()
        # Deterministic placeholder extraction based on payload length.
        metric_value = float(len(response.text) % 1000) / 100.0
        return ClimateSignal(source="NOAA", metric="global_temp_proxy", value=metric_value, ts="latest")

    def fetch_nasa_power(self, lat: float, lon: float) -> ClimateSignal:
        url = (
            "https://power.larc.nasa.gov/api/temporal/daily/point"
            f"?parameters=T2M&community=RE&latitude={lat}&longitude={lon}&format=JSON&start=20240101&end=20240131"
        )
        with httpx.Client(timeout=30) as client:
            response = client.get(url)
            response.raise_for_status()
            data = response.json()
        series = data.get("properties", {}).get("parameter", {}).get("T2M", {})
        values = [float(v) for v in series.values() if v is not None]
        avg = sum(values) / len(values) if values else 0.0
        return ClimateSignal(source="NASA", metric="t2m_avg", value=avg, ts="2024-01")
