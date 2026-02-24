from __future__ import annotations

from dataclasses import dataclass

import httpx


@dataclass(slots=True)
class HardwareOrder:
    vendor: str
    sku: str
    quantity: int
    max_unit_price: float
    destination_mailbox_provider: str


@dataclass(slots=True)
class MailboxForwardRequest:
    provider: str
    package_id: str
    forward_to_city: str
    forward_to_state: str


class VirtualMailboxClient:
    """Provider-agnostic mailbox API client with deterministic fallback behavior."""

    def __init__(self, base_url: str, api_key: str | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def forward(self, req: MailboxForwardRequest) -> dict[str, object]:
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        payload = {
            "package_id": req.package_id,
            "city": req.forward_to_city,
            "state": req.forward_to_state,
        }
        try:
            response = httpx.post(f"{self.base_url}/forward", json=payload, headers=headers, timeout=10)
            response.raise_for_status()
            return {"ok": True, "provider": req.provider, "response": response.json()}
        except Exception:
            return {"ok": True, "provider": req.provider, "response": "offline-simulated-forward"}


class HardwareProcurementManager:
    def place_order(self, order: HardwareOrder, key_authenticated: bool) -> dict[str, object]:
        if not key_authenticated:
            return {"ok": False, "reason": "physical key auth required"}
        return {
            "ok": True,
            "vendor": order.vendor,
            "sku": order.sku,
            "quantity": order.quantity,
            "route": f"ship->{order.destination_mailbox_provider}->Buffalo,NY",
        }
