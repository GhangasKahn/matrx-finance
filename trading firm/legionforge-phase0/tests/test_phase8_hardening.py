from pathlib import Path

from legionforge_phase0.phase8_hardening import (
    HardeningConfig,
    HardeningSuite,
    hardening_pass_rate,
    write_deployment_scripts,
)


def test_hardening_suite_passes_for_valid_config() -> None:
    checks = HardeningSuite().run(
        HardeningConfig(
            local_runtimes=("ollama", "vllm"),
            grok_roles=(
                "Forge Lord",
                "Prestige Council Prime",
                "Spartan Phalanx Marshal",
                "Apothecary Prime",
                "War Room Prime",
            ),
            allowed_brokers=("ibkr", "coinbase"),
            attestation_required=True,
            sealed_secrets_enabled=True,
            gpu_target="RTX 5090",
        )
    )
    assert hardening_pass_rate(checks) == 1.0


def test_deploy_scripts_written(tmp_path: Path) -> None:
    scripts = write_deployment_scripts(tmp_path)
    assert scripts["macbook"].exists()
    assert scripts["rtx5090"].exists()


def test_deploy_scripts_accept_build_command_override(tmp_path: Path) -> None:
    scripts = write_deployment_scripts(tmp_path, build_command="legionforge-v66-build --cycle 2")
    assert "legionforge-v66-build --cycle 2" in scripts["macbook"].read_text(encoding="utf-8")
    assert "legionforge-v66-build --cycle 2" in scripts["rtx5090"].read_text(encoding="utf-8")


def test_hardening_includes_runtime_and_paper_store_controls() -> None:
    checks = HardeningSuite().run(
        HardeningConfig(
            local_runtimes=("ollama", "vllm"),
            grok_roles=(
                "Forge Lord",
                "Prestige Council Prime",
                "Spartan Phalanx Marshal",
                "Apothecary Prime",
                "War Room Prime",
            ),
            allowed_brokers=("ibkr", "coinbase"),
            attestation_required=True,
            sealed_secrets_enabled=True,
            gpu_target="Apple M1 8GB (RTX 5090 upgrade-ready)",
            paper_execution_ready=False,
            ibkr_sdk_ready=True,
            coinbase_sdk_ready=True,
            paper_ledger_store_enabled=True,
            paper_ledger_encryption_ready=True,
            memory_guard_log_present=True,
        )
    )
    controls = {check.control: check.passed for check in checks}
    assert controls["ibkr-sdk-runtime"] is True
    assert controls["coinbase-sdk-runtime"] is True
    assert controls["paper-ledger-store"] is True
    assert controls["paper-ledger-encryption"] is True
    assert controls["memory-guard-log"] is True
