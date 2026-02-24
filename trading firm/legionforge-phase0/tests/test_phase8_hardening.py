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
