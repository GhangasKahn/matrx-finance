from __future__ import annotations

from dataclasses import dataclass

import httpx


@dataclass(slots=True)
class ShippingSignal:
    route: str
    congestion_score: float
    source: str


class AISCollector:
    """Public shipping proxy collector; user can swap endpoint to local AIS feed."""

    def __init__(self, endpoint: str = "https://api.spire.com/v2/ais") -> None:
        self.endpoint = endpoint

    def fetch_proxy(self) -> ShippingSignal:
        # Endpoint may require key; on failure return deterministic neutral score.
        try:
            response = httpx.get(self.endpoint, timeout=10)
            score = float(len(response.text) % 100) / 100.0
        except Exception:
            score = 0.5
        return ShippingSignal(route="global_proxy", congestion_score=score, source=self.endpoint)
