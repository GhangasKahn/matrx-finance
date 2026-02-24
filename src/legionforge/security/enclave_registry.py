from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class EnclaveIdentity:
    enclave_id: str
    platform: str
    measurement: str


class EnclaveRegistry:
    def __init__(self, measurements: dict[str, set[str]], allowed_platforms: set[str]) -> None:
        self.measurements = measurements
        self.allowed_platforms = {p.lower() for p in allowed_platforms}

    def is_trusted(self, identity: EnclaveIdentity) -> bool:
        if identity.platform.lower() not in self.allowed_platforms:
            return False
        known_measurements = self.measurements.get(identity.enclave_id, set())
        return identity.measurement in known_measurements
