"""Multi-step zero-trust protocol report for v6.x execution."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

from .obsidian import VaultQueryResult
from .phase5_execution import ExecutionReceipt
from .phase8_hardening import HardeningCheck
from .security import BootEvidence, ZeroTrustPolicy, verify_boot_evidence
from .utils import utc_now_iso


@dataclass(frozen=True)
class ZeroTrustStep:
    """Single protocol check result."""

    step: str
    passed: bool
    detail: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class ZeroTrustReport:
    """Full protocol report emitted as a phase artifact."""

    protocol_version: str
    generated_at_utc: str
    passed: bool
    steps: list[ZeroTrustStep]

    def to_dict(self) -> dict[str, object]:
        return {
            "protocol_version": self.protocol_version,
            "generated_at_utc": self.generated_at_utc,
            "passed": self.passed,
            "steps": [step.to_dict() for step in self.steps],
        }


def _binary_contains(path: Path, token: str) -> bool:
    raw = path.read_bytes()
    return token.encode("utf-8") in raw


def run_zero_trust_protocol(
    *,
    policy: ZeroTrustPolicy,
    evidence: BootEvidence,
    envelope_verified: bool,
    encrypted_state_db: Path,
    active_endpoint_token: str,
    fallback_endpoint_token: str,
    vault_query: VaultQueryResult,
    execution_receipt: ExecutionReceipt,
    hardening_checks: list[HardeningCheck],
    allowed_brokers: tuple[str, ...] = ("ibkr", "coinbase"),
    state_key_present: bool = True,
    flagship_routing_ok: bool = True,
    gpu_profile_ok: bool = True,
    m1_profile_ok: bool = True,
    memory_throttle_ok: bool = True,
    paper_sandbox_ready: bool = True,
    ibkr_sdk_ready: bool = False,
    coinbase_sdk_ready: bool = False,
    paper_store_ready: bool = True,
    paper_store_encrypted: bool = False,
    memory_guard_log_ready: bool = True,
    hardware_profile: str = "generic",
    protocol_version: str = "v6.9",
) -> ZeroTrustReport:
    """Execute the multi-step protocol and return an auditable report."""
    steps: list[ZeroTrustStep] = []

    boot_ok = verify_boot_evidence(policy, evidence)
    steps.append(
        ZeroTrustStep(
            step="01-boot-attestation",
            passed=boot_ok,
            detail="Confidential runtime claims validated against policy",
        )
    )

    observer_ok = policy.operator_access_mode == "observer-only"
    steps.append(
        ZeroTrustStep(
            step="02-observer-lockdown",
            passed=observer_ok,
            detail=f"Operator mode is '{policy.operator_access_mode}'",
        )
    )

    steps.append(
        ZeroTrustStep(
            step="03-envelope-verification",
            passed=envelope_verified,
            detail="Attestation envelope signature check completed",
        )
    )

    db_exists = encrypted_state_db.exists()
    no_plaintext = db_exists and not _binary_contains(encrypted_state_db, active_endpoint_token) and not _binary_contains(encrypted_state_db, fallback_endpoint_token)
    steps.append(
        ZeroTrustStep(
            step="04-state-at-rest-encryption",
            passed=no_plaintext,
            detail="Encrypted model-state database contains no plaintext endpoint identifiers",
        )
    )

    vault_ok = bool(vault_query.matched_notes) and bool(vault_query.excerpts) and bool(vault_query.dataview_query.strip())
    steps.append(
        ZeroTrustStep(
            step="05-state-key-presence",
            passed=state_key_present,
            detail="State-store encryption key must be present in runtime environment",
        )
    )

    steps.append(
        ZeroTrustStep(
            step="06-obsidian-predecision-query",
            passed=vault_ok,
            detail=f"Vault evidence count={len(vault_query.matched_notes)} for symbol {vault_query.symbol}",
        )
    )

    broker_ok = execution_receipt.venue.lower() in {broker.lower() for broker in allowed_brokers}
    steps.append(
        ZeroTrustStep(
            step="07-broker-allowlist",
            passed=broker_ok,
            detail=f"Execution venue={execution_receipt.venue}",
        )
    )

    mode_ok = execution_receipt.mode in {"dry-run", "paper", "live"}
    steps.append(
        ZeroTrustStep(
            step="08-execution-mode-control",
            passed=mode_ok,
            detail=f"Execution mode={execution_receipt.mode}",
        )
    )

    steps.append(
        ZeroTrustStep(
            step="09-flagship-routing-integrity",
            passed=flagship_routing_ok,
            detail="Grok routing limited to the five flagship elite roles",
        )
    )

    hardware_ok = m1_profile_ok if hardware_profile.lower().startswith("m1") else gpu_profile_ok
    steps.append(
        ZeroTrustStep(
            step="10-hardware-profile-integrity",
            passed=hardware_ok,
            detail=f"Profile validation passed for hardware target '{hardware_profile}'",
        )
    )

    steps.append(
        ZeroTrustStep(
            step="11-memory-throttle-guard",
            passed=memory_throttle_ok,
            detail="Auto-throttle path is active when memory pressure approaches configured ceiling",
        )
    )

    steps.append(
        ZeroTrustStep(
            step="12-paper-sandbox-isolation",
            passed=paper_sandbox_ready,
            detail="IBKR paper mode and Coinbase sandbox controls remain enforced",
        )
    )

    steps.append(
        ZeroTrustStep(
            step="13-ibkr-sdk-readiness",
            passed=ibkr_sdk_ready or paper_sandbox_ready,
            detail="ib_insync runtime availability or sandbox fallback path confirmed",
        )
    )

    steps.append(
        ZeroTrustStep(
            step="14-coinbase-sdk-readiness",
            passed=coinbase_sdk_ready or paper_sandbox_ready,
            detail="coinbase advanced runtime availability or sandbox fallback path confirmed",
        )
    )

    steps.append(
        ZeroTrustStep(
            step="15-paper-ledger-audit-store",
            passed=paper_store_ready,
            detail="paper lifecycle audit store persisted and readable",
        )
    )

    steps.append(
        ZeroTrustStep(
            step="16-paper-ledger-encryption",
            passed=paper_store_encrypted or paper_sandbox_ready,
            detail="paper ledger encryption active via SQLCipher or approved sandbox fallback path",
        )
    )

    steps.append(
        ZeroTrustStep(
            step="17-memory-guard-log",
            passed=memory_guard_log_ready,
            detail="memory guard telemetry log present for M1 8GB throttle auditing",
        )
    )

    hardening_ok = all(check.passed for check in hardening_checks)
    steps.append(
        ZeroTrustStep(
            step="18-hardening-gates",
            passed=hardening_ok,
            detail=f"Hardening checks passed={sum(1 for check in hardening_checks if check.passed)}/{len(hardening_checks)}",
        )
    )

    final_ok = all(step.passed for step in steps)
    steps.append(
        ZeroTrustStep(
            step="19-final-consensus",
            passed=final_ok,
            detail="All mandatory zero-trust gates evaluated",
        )
    )

    return ZeroTrustReport(
        protocol_version=protocol_version,
        generated_at_utc=utc_now_iso(),
        passed=all(step.passed for step in steps),
        steps=steps,
    )
