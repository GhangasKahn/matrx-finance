from __future__ import annotations

import time
from dataclasses import dataclass

from legionforge.security.audit import AuditRecord, ImmutableAuditLog
from legionforge.security.entropy_monitor import EntropyMonitor
from legionforge.security.kill_switch import AttestedKillSwitch


@dataclass(slots=True)
class SupervisorConfig:
    restart_backoff_sec: int = 3
    max_restarts: int = 5


class RuntimeSupervisor:
    """Production runtime guard: monitors health and performs bounded restarts."""

    def __init__(self, audit_log: ImmutableAuditLog, cfg: SupervisorConfig | None = None) -> None:
        self.audit_log = audit_log
        self.cfg = cfg or SupervisorConfig()
        self.entropy = EntropyMonitor()
        self.kill_switch = AttestedKillSwitch()

    def run(self, worker: callable, health_probe: callable) -> None:
        restarts = 0
        while True:
            try:
                worker()
                ok, details = health_probe()
                snapshot = self.entropy.evaluate(details.get("probabilities", [0.5, 0.5]), details.get("drift", 0.0))
                ks = self.kill_switch.evaluate(
                    attested=details.get("attested", False),
                    policy_allow=details.get("policy_allow", False),
                    entropy_ok=snapshot.within_bounds,
                )
                self.audit_log.append(
                    AuditRecord(
                        event_type="health_probe",
                        body={
                            "ok": ok,
                            "details": details,
                            "entropy": snapshot.entropy,
                            "drift": snapshot.drift_score,
                            "kill_switch": ks.active,
                            "reason": ks.reason,
                        },
                    )
                )
                if ks.active:
                    raise RuntimeError(f"kill-switch active: {ks.reason}")
                time.sleep(1)
            except Exception as exc:
                restarts += 1
                self.audit_log.append(
                    AuditRecord(
                        event_type="runtime_restart",
                        body={"restarts": restarts, "error": str(exc)},
                    )
                )
                if restarts > self.cfg.max_restarts:
                    raise RuntimeError("max restarts exceeded") from exc
                time.sleep(self.cfg.restart_backoff_sec)
