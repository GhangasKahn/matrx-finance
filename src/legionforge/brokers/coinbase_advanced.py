from __future__ import annotations

import uuid

from legionforge.brokers.base import BrokerAdapter, ExecutionStage, OrderIntent, OrderResult


class CoinbaseAdvancedTradeAdapter(BrokerAdapter):
    """Contract simulation only; no Coinbase network integration is implemented."""

    name = "coinbase"

    def __init__(self, api_key: str | None, api_secret: str | None) -> None:
        self.api_key = api_key
        self.api_secret = api_secret

    def place_order(self, order: OrderIntent, stage: ExecutionStage) -> OrderResult:
        if stage == ExecutionStage.LIVE:
            return OrderResult(False, self.name, "", "live execution unavailable: adapter is a stub")
        oid = f"coinbase-{uuid.uuid4()}"
        return OrderResult(True, self.name, oid, f"{stage} contract simulation; no order sent")
