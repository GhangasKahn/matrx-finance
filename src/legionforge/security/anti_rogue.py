from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class CapabilityRule:
    enclave_id: str
    capabilities: set[str]


class CapabilityGate:
    """Capability-based least privilege gate for multi-enclave isolation."""

    DEFAULT_RULES = {
        "core": {"TRADE_EXECUTE", "MARKET_DATA", "TELEMETRY_WRITE", "CONSENSUS"},
        "tax": {"TAX_SIMULATE", "TAX_REPORT", "TELEMETRY_WRITE"},
        "procurement": {"PROCURE_HARDWARE", "MAILBOX_FORWARD", "TELEMETRY_WRITE"},
    }

    def __init__(self, rules: dict[str, set[str]] | None = None) -> None:
        self.rules = rules or self.DEFAULT_RULES

    def allow(self, enclave_id: str, capability: str) -> bool:
        cap = capability.upper()
        return cap in self.rules.get(enclave_id, set())

    def assert_allowed(self, enclave_id: str, capability: str) -> None:
        if not self.allow(enclave_id, capability):
            raise PermissionError(f"capability denied enclave={enclave_id} capability={capability}")
