from __future__ import annotations

import uuid

from legionforge.brokers.base import BrokerAdapter, ExecutionStage, OrderIntent, OrderResult


class IBKRAdapter(BrokerAdapter):
    name = "ibkr"

    def __init__(self, gateway_host: str | None, account_id: str | None = None) -> None:
        self.gateway_host = gateway_host
        self.account_id = account_id

    def place_order(self, order: OrderIntent, stage: ExecutionStage) -> OrderResult:
        if stage == ExecutionStage.LIVE:
            return OrderResult(False, self.name, "", "live execution unavailable: adapter is a stub")
        oid = f"ibkr-{uuid.uuid4()}"
        detail = f"{stage} contract simulation; no order sent"
        return OrderResult(True, self.name, oid, detail)
