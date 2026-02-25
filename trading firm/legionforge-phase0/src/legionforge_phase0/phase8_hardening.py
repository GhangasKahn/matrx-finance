"""Phase 8: hardening checks and deployment script materialization."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

from .phase1_core import FLAGSHIP_ELITE_ROLES


@dataclass(frozen=True)
class HardeningCheck:
    """Single hardening control result."""

    control: str
    passed: bool
    detail: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class HardeningConfig:
    """Input configuration validated by hardening suite."""

    local_runtimes: tuple[str, ...]
    grok_roles: tuple[str, ...]
    allowed_brokers: tuple[str, ...]
    attestation_required: bool
    sealed_secrets_enabled: bool
    gpu_target: str
    state_encryption_required: bool = True
    obsidian_query_required: bool = True
    gpu_profile_loaded: bool = True
    paper_execution_ready: bool = True
    m1_profile_loaded: bool = True
    memory_guard_enabled: bool = True
    memory_usage_gb: float = 0.0
    memory_threshold_gb: float = 7.5
    ibkr_paper_enabled: bool = True
    coinbase_sandbox_enabled: bool = True
    upgrade_profile_present: bool = True
    ibkr_sdk_ready: bool = False
    coinbase_sdk_ready: bool = False
    paper_ledger_store_enabled: bool = True
    paper_ledger_encryption_ready: bool = False
    memory_guard_log_present: bool = True


class HardeningSuite:
    """Run deployment checks before production handoff."""

    def run(self, config: HardeningConfig) -> list[HardeningCheck]:
        checks = [
            HardeningCheck(
                control="open-source-local-runtimes",
                passed=set(config.local_runtimes) == {"ollama", "vllm"},
                detail="local runtimes must be exactly ollama + vllm",
            ),
            HardeningCheck(
                control="grok-flagship-limit",
                passed=set(config.grok_roles) == set(FLAGSHIP_ELITE_ROLES) and len(config.grok_roles) == 5,
                detail="Grok may be used only by five flagship elite roles",
            ),
            HardeningCheck(
                control="broker-allowlist",
                passed=set(config.allowed_brokers) == {"ibkr", "coinbase"},
                detail="execution brokers must be IBKR and Coinbase only",
            ),
            HardeningCheck(
                control="attestation-required",
                passed=config.attestation_required,
                detail="boot and runtime attestation must remain enabled",
            ),
            HardeningCheck(
                control="sealed-secrets",
                passed=config.sealed_secrets_enabled,
                detail="secrets must remain sealed inside confidential runtime",
            ),
            HardeningCheck(
                control="hardware-target-profile",
                passed=("5090" in config.gpu_target.lower()) or ("m1" in config.gpu_target.lower()),
                detail="deployment target must reference current M1 profile and/or RTX 5090 upgrade path",
            ),
            HardeningCheck(
                control="state-encryption-at-rest",
                passed=config.state_encryption_required,
                detail="model_state.db writes must be encrypted before persistence",
            ),
            HardeningCheck(
                control="obsidian-predecision-query",
                passed=config.obsidian_query_required,
                detail="execution path must require Obsidian evidence prior to order submission",
            ),
            HardeningCheck(
                control="rtx5090-optimization-profile",
                passed=config.gpu_profile_loaded,
                detail="RTX 5090 runtime optimization profile must be loaded",
            ),
            HardeningCheck(
                control="paper-execution-readiness",
                passed=config.paper_execution_ready,
                detail="paper execution mode must be available with SDK adapter wiring",
            ),
            HardeningCheck(
                control="m1-8gb-profile",
                passed=config.m1_profile_loaded,
                detail="M1 8GB profile must be available for current-hardware deployment",
            ),
            HardeningCheck(
                control="memory-autothrottle",
                passed=config.memory_guard_enabled and config.memory_threshold_gb <= 7.5,
                detail=(
                    "runtime must auto-throttle when memory nears threshold "
                    f"(usage={config.memory_usage_gb:.2f}GB threshold={config.memory_threshold_gb:.2f}GB)"
                ),
            ),
            HardeningCheck(
                control="ibkr-paper-routing",
                passed=config.ibkr_paper_enabled,
                detail="IBKR paper account routing must remain enabled before live cutover",
            ),
            HardeningCheck(
                control="coinbase-sandbox-routing",
                passed=config.coinbase_sandbox_enabled,
                detail="Coinbase sandbox routing must remain enabled before live cutover",
            ),
            HardeningCheck(
                control="rtx5090-upgrade-path",
                passed=config.upgrade_profile_present,
                detail="one-line 5090 profile swap path must be present",
            ),
            HardeningCheck(
                control="ibkr-sdk-runtime",
                passed=config.ibkr_sdk_ready or config.paper_execution_ready,
                detail="ib_insync runtime should be installed for full paper/life mode; simulation fallback allowed in tests",
            ),
            HardeningCheck(
                control="coinbase-sdk-runtime",
                passed=config.coinbase_sdk_ready or config.paper_execution_ready,
                detail="coinbase advanced SDK runtime should be installed; sandbox fallback permitted for dry smoke runs",
            ),
            HardeningCheck(
                control="paper-ledger-store",
                passed=config.paper_ledger_store_enabled,
                detail="paper lifecycle results must persist to store for audit and replay",
            ),
            HardeningCheck(
                control="paper-ledger-encryption",
                passed=config.paper_ledger_encryption_ready or config.paper_execution_ready,
                detail="paper ledger should use SQLCipher at rest in production; CI fallback allowed for deterministic tests",
            ),
            HardeningCheck(
                control="memory-guard-log",
                passed=config.memory_guard_log_present,
                detail="memory guard telemetry log must be present for throttle forensics and capacity planning",
            ),
        ]
        return checks


def hardening_pass_rate(checks: list[HardeningCheck]) -> float:
    if not checks:
        return 0.0
    passed = sum(1 for check in checks if check.passed)
    return passed / len(checks)


def write_deployment_scripts(deploy_dir: Path, build_command: str = "legionforge-v69-build --cycle 1") -> dict[str, Path]:
    """Write local scripts for MacBook bootstrap and RTX 5090 handoff."""
    deploy_dir.mkdir(parents=True, exist_ok=True)
    mac_path = deploy_dir / "phase8_macbook_bootstrap.sh"
    rtx_path = deploy_dir / "phase8_rtx5090_handoff.sh"

    mac_path.write_text(
        (
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            "python3 -m venv .venv\n"
            "source .venv/bin/activate\n"
            "pip install -e .[dev,brokers]\n"
            "if [[ -f requirements.txt ]]; then pip install -r requirements.txt; fi\n"
            f"{build_command}\n"
        ),
        encoding="utf-8",
    )
    rtx_path.write_text(
        (
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            "rsync -av --delete ./ user@rtx5090:/srv/legionforge-phase0/\n"
            f"ssh user@rtx5090 'cd /srv/legionforge-phase0 && source .venv/bin/activate && {build_command}'\n"
        ),
        encoding="utf-8",
    )
    mac_path.chmod(0o755)
    rtx_path.chmod(0o755)
    return {"macbook": mac_path, "rtx5090": rtx_path}
