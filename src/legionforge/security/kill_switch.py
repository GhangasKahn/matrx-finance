from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class KillSwitchState:
    active: bool
    reason: str
    triggered_by: str


class AttestedKillSwitch:
    def __init__(self) -> None:
        self.state = KillSwitchState(active=False, reason="", triggered_by="")

    def evaluate(
        self,
        attested: bool,
        policy_allow: bool,
        entropy_ok: bool,
        override_requested: bool = False,
        key_authenticated: bool = False,
    ) -> KillSwitchState:
        if override_requested and key_authenticated:
            self.state = KillSwitchState(True, "physical-key emergency override", "human-physical-key")
            return self.state

        if override_requested and not key_authenticated:
            self.state = KillSwitchState(True, "unauthorized override attempt", "unknown")
            return self.state

        if not attested:
            self.state = KillSwitchState(True, "attestation invalid", "runtime")
            return self.state

        if not policy_allow:
            self.state = KillSwitchState(True, "policy denied", "policy")
            return self.state

        if not entropy_ok:
            self.state = KillSwitchState(True, "entropy/drift bounds violated", "runtime")
            return self.state

        self.state = KillSwitchState(False, "", "")
        return self.state
