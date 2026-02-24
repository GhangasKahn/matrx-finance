from __future__ import annotations

import httpx


class OPAClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def allow_trade(self, payload: dict[str, object]) -> tuple[bool, list[str]]:
        url = f"{self.base_url}/v1/data/legionforge/authz"
        response = httpx.post(url, json={"input": payload}, timeout=10.0)
        response.raise_for_status()
        result = response.json().get("result", {})
        return bool(result.get("allow", False)), list(result.get("denied_reasons", []))
