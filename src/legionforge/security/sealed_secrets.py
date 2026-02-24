from __future__ import annotations

import base64
import os
from dataclasses import dataclass


@dataclass(slots=True)
class BrokerSecrets:
    alpaca_key: str | None
    alpaca_secret: str | None
    ibkr_host: str | None
    ibkr_account_id: str | None
    bybit_key: str | None
    bybit_secret: str | None
    coinbase_key: str | None
    coinbase_secret: str | None
    bank_api_base_url: str | None
    grok_api_key: str | None


class SealedSecretLoader:
    """Loads sealed secret payload injected at enclave boot time."""

    ENV_KEY = "LEGIONFORGE_SEALED_SECRET_B64"

    @classmethod
    def load(cls) -> BrokerSecrets:
        payload = os.environ.get(cls.ENV_KEY, "")
        if not payload:
            return BrokerSecrets(None, None, None, None, None, None, None, None, None, None)
        decoded = base64.b64decode(payload).decode("utf-8")
        parts = dict(item.split("=", 1) for item in decoded.split(";") if "=" in item)
        return BrokerSecrets(
            alpaca_key=parts.get("ALPACA_API_KEY"),
            alpaca_secret=parts.get("ALPACA_API_SECRET"),
            ibkr_host=parts.get("IBKR_GATEWAY_HOST"),
            ibkr_account_id=parts.get("IBKR_ACCOUNT_ID"),
            bybit_key=parts.get("BYBIT_API_KEY"),
            bybit_secret=parts.get("BYBIT_API_SECRET"),
            coinbase_key=parts.get("COINBASE_API_KEY"),
            coinbase_secret=parts.get("COINBASE_API_SECRET"),
            bank_api_base_url=parts.get("BANK_API_BASE_URL"),
            grok_api_key=parts.get("GROK_API_KEY"),
        )
