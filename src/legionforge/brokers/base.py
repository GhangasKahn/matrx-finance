from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ExecutionStage(StrEnum):
    SHADOW = "shadow"
    PAPER = "paper"
    LIVE = "live"


@dataclass(slots=True)
class OrderIntent:
    symbol: str
    side: str
    qty: float
    order_type: str = "market"


@dataclass(slots=True)
class OrderResult:
    accepted: bool
    broker: str
    order_id: str
    detail: str


class BrokerAdapter:
    name = "base"

    def place_order(self, order: OrderIntent, stage: ExecutionStage) -> OrderResult:
        raise NotImplementedError
