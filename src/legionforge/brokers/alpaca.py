from __future__ import annotations

import uuid

from legionforge.brokers.base import BrokerAdapter, ExecutionStage, OrderIntent, OrderResult


class AlpacaAdapter(BrokerAdapter):
    name = "alpaca"

    def __init__(self, api_key: str | None, api_secret: str | None) -> None:
        self.api_key = api_key
        self.api_secret = api_secret

    def place_order(self, order: OrderIntent, stage: ExecutionStage) -> OrderResult:
        if stage == ExecutionStage.LIVE and (not self.api_key or not self.api_secret):
            return OrderResult(False, self.name, "", "missing Alpaca credentials")
        oid = f"alpaca-{uuid.uuid4()}"
        return OrderResult(True, self.name, oid, f"{stage} order accepted")
