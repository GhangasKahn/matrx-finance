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
                control="gpu-target",
                passed="5090" in config.gpu_target,
                detail="deployment target must reference RTX 5090 rig profile",
            ),
        ]
        return checks


def hardening_pass_rate(checks: list[HardeningCheck]) -> float:
    if not checks:
        return 0.0
    passed = sum(1 for check in checks if check.passed)
    return passed / len(checks)


def write_deployment_scripts(deploy_dir: Path) -> dict[str, Path]:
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
            "pip install -e .[dev]\n"
            "legionforge-v63-build --cycle 1\n"
        ),
        encoding="utf-8",
    )
    rtx_path.write_text(
        (
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            "rsync -av --delete ./ user@rtx5090:/srv/legionforge-phase0/\n"
            "ssh user@rtx5090 'cd /srv/legionforge-phase0 && source .venv/bin/activate && legionforge-v63-build --cycle 1'\n"
        ),
        encoding="utf-8",
    )
    mac_path.chmod(0o755)
    rtx_path.chmod(0o755)
    return {"macbook": mac_path, "rtx5090": rtx_path}

