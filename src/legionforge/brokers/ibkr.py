from __future__ import annotations

import uuid

from legionforge.brokers.base import BrokerAdapter, ExecutionStage, OrderIntent, OrderResult


class IBKRAdapter(BrokerAdapter):
    name = "ibkr"

    def __init__(self, gateway_host: str | None, account_id: str | None = None) -> None:
        self.gateway_host = gateway_host
        self.account_id = account_id

    def place_order(self, order: OrderIntent, stage: ExecutionStage) -> OrderResult:
        if stage == ExecutionStage.LIVE and not self.gateway_host:
            return OrderResult(False, self.name, "", "missing IBKR gateway host")
        if stage == ExecutionStage.LIVE and not self.account_id:
            return OrderResult(False, self.name, "", "missing IBKR account id")
        oid = f"ibkr-{uuid.uuid4()}"
        detail = f"{stage} order accepted via {self.gateway_host or 'sim'} account={self.account_id or 'paper'}"
        return OrderResult(True, self.name, oid, detail)
