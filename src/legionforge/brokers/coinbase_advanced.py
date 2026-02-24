from __future__ import annotations

import uuid

from legionforge.brokers.base import BrokerAdapter, ExecutionStage, OrderIntent, OrderResult


class CoinbaseAdvancedTradeAdapter(BrokerAdapter):
    """Coinbase Advanced Trade adapter for NY-compliant crypto execution path."""

    name = "coinbase"

    def __init__(self, api_key: str | None, api_secret: str | None) -> None:
        self.api_key = api_key
        self.api_secret = api_secret

    def place_order(self, order: OrderIntent, stage: ExecutionStage) -> OrderResult:
        if stage == ExecutionStage.LIVE and (not self.api_key or not self.api_secret):
            return OrderResult(False, self.name, "", "missing Coinbase credentials")
        if "-USD" not in order.symbol and stage == ExecutionStage.LIVE:
            return OrderResult(False, self.name, "", "symbol not allowed for Coinbase Advanced Trade route")
        oid = f"coinbase-{uuid.uuid4()}"
        return OrderResult(True, self.name, oid, f"{stage} order accepted")
