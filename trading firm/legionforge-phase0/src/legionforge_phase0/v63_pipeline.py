"""LegionForge v6.3 end-to-end build pipeline across phases 0-8."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from .genesis import generate_batch, to_legion_core_payload
from .obsidian import DailyTelemetry, write_daily_note, write_obsidian_vault
from .phase1_core import CoreLangGraphRuntime, GraphState, ModelEndpoint, ModelRouter
from .phase2_personality import build_warrior_roster, export_warrior_prompts
from .phase3_warroom import SpartanPhalanx, TradeIntent
from .phase4_evolution import PerformanceSnapshot, run_evolution_cycle
from .phase5_execution import BrokerExecutionGateway, ExecutionEngine, SignalFusion, SignalPacket
from .phase6_tax import NYTaxLegion, TaxLot, attested_tax_update, render_tax_markdown
from .phase7_dashboard import DashboardSnapshot, write_dashboard, write_obsidian_index
from .phase8_hardening import (
    HardeningConfig,
    HardeningSuite,
    hardening_pass_rate,
    write_deployment_scripts,
)
from .prestige import PrestigeLedger
from .security import (
    BootEvidence,
    ZeroTrustPolicy,
    build_measurement,
    sign_measurement,
    verify_boot_evidence,
    verify_envelope,
)
from .utils import file_sha256, utc_now_iso


@dataclass(frozen=True)
class PhaseArtifact:
    """Minimal artifact entry inside manifest files."""

    path: str
    sha256: str


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _read_constitution_excerpt(path: Path, max_lines: int = 18) -> str:
    return "\n".join(path.read_text(encoding="utf-8").splitlines()[:max_lines])


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def _write_phase_manifest(
    root: Path,
    phase: int,
    cycle: int,
    artifacts: list[Path],
    extra: dict[str, Any] | None = None,
) -> Path:
    extra = extra or {}
    payload = {
        "phase": phase,
        "cycle": cycle,
        "generated_at_utc": utc_now_iso(),
        "artifacts": [
            PhaseArtifact(path=str(path.relative_to(root)), sha256=file_sha256(path)).__dict__
            for path in artifacts
        ],
        **extra,
    }
    return _write_json(root / "manifests" / f"phase{phase}_manifest.json", payload)


def run_v63_build(root: Path | None = None, cycle: int = 1) -> dict[str, Any]:
    """Run phases 0-8 and return a compact summary."""
    root = root or _project_root()
    artifacts_root = root / "artifacts" / "v63"
    artifacts_root.mkdir(parents=True, exist_ok=True)

    constitution_excerpt = _read_constitution_excerpt(root / "constitution" / "LEGIONFORGE_CONSTITUTION.md")
    ledger = PrestigeLedger()

    # Phase 0 extension: attested genesis + Obsidian brain.
    genesis_profiles, genesis_penalties = generate_batch(
        generator_id="forge-lord",
        generator_prestige=4500,
        count=55,
        cycle=cycle,
    )
    ledger.apply_many(genesis_penalties)
    legion_core_path = artifacts_root / "phase0" / "legion_core.json"
    _write_json(legion_core_path, to_legion_core_payload(genesis_profiles, version="6.3-phase0"))

    boot_policy = ZeroTrustPolicy()
    boot_evidence = BootEvidence(
        runtime="gramine",
        enclave_measurement=build_measurement({"phase": 0, "cycle": cycle}),
        secure_boot=True,
        secrets_sealed=True,
    )
    if not verify_boot_evidence(boot_policy, boot_evidence):
        raise RuntimeError("boot evidence failed zero-trust policy")

    phase0_measurement = build_measurement(
        {
            "phase": 0,
            "cycle": cycle,
            "legion_core_sha256": file_sha256(legion_core_path),
            "agents": len(genesis_profiles),
        }
    )
    phase0_envelope = sign_measurement(
        secret_key="local-dev-attest-key",
        measurement=phase0_measurement,
        nonce=uuid4().hex,
        timestamp_utc=utc_now_iso(),
    )
    if not verify_envelope("local-dev-attest-key", phase0_envelope):
        raise RuntimeError("phase0 envelope signature verification failed")

    telemetry = DailyTelemetry(
        date=phase0_envelope.timestamp_utc[:10],
        pnl_net=0.0,
        pnl_gross=0.0,
        drawdown=0.0,
        evolution_log=[
            "Phase 0 genesis completed",
            f"Generated {len(genesis_profiles)} agents",
            f"Applied {len(genesis_penalties)} penalties",
        ],
    )
    phase0_note = write_daily_note(
        artifacts_root / "phase0" / "obsidian_daily_report.md",
        telemetry=telemetry,
        envelope=phase0_envelope,
    )
    vault_notes = write_obsidian_vault(
        artifacts_root / "obsidian_vault",
        date=telemetry.date,
        key_topics=[
            "Market Thesis",
            "Failure Autopsy",
            "Execution Notes",
            "Risk Ledger",
            "Research Queue",
        ],
        daily_note=phase0_note.read_text(encoding="utf-8"),
    )
    _write_phase_manifest(root, 0, cycle, [legion_core_path, phase0_note, *vault_notes])

    # Phase 1: model routing + deterministic graph runtime.
    router = ModelRouter(
        endpoints=[
            ModelEndpoint("local-ollama", "ollama", "llama3.1:8b", 8192, 4096),
            ModelEndpoint("local-vllm", "vllm", "qwen2.5-14b-instruct", 32768, 8192),
            ModelEndpoint("remote-grok", "grok", "grok-4.20", 128000, 16000, is_remote=True),
        ]
    )
    phase1_decisions = [
        router.route(agent_id=profile.agent_id, role="Signal Cartographer", estimated_tokens=3000, latency_budget_ms=600).to_dict()
        for profile in genesis_profiles[:3]
    ]
    phase1_graph = CoreLangGraphRuntime().run(
        state=GraphState(
            symbol="AAPL",
            signal_strength=0.72,
            confidence=0.67,
            max_loss_usd=1800.0,
        )
    )
    phase1_path = _write_json(artifacts_root / "phase1" / "routing_snapshot.json", {"decisions": phase1_decisions, "graph_result": phase1_graph})
    _write_phase_manifest(root, 1, cycle, [phase1_path])

    # Phase 2: full personality + prompt corpus.
    roster = build_warrior_roster(count=55, cycle=cycle)
    phase2_prompts = export_warrior_prompts(
        roster=roster,
        constitution_excerpt=constitution_excerpt,
        prompts_dir=artifacts_root / "phase2" / "prompts",
    )
    phase2_roster_path = _write_json(
        artifacts_root / "phase2" / "warrior_roster.json",
        {"count": len(roster), "warriors": [warrior.to_dict() for warrior in roster]},
    )
    _write_phase_manifest(root, 2, cycle, [phase2_roster_path, *phase2_prompts[:5]], extra={"prompt_count": len(phase2_prompts)})

    # Phase 3: Spartan Phalanx gate evaluations.
    phalanx = SpartanPhalanx(kill_switch_armed=False)
    verdict = phalanx.evaluate(
        TradeIntent(
            symbol="AAPL",
            venue="ibkr",
            side="BUY",
            quantity=10,
            expected_edge_bps=8.5,
            strategy_confidence=0.74,
            max_loss_usd=1500,
            jurisdiction="US",
            attested_runtime=True,
            policy_hash=file_sha256(phase2_roster_path),
            liquidity_score=0.79,
        )
    )
    phase3_path = _write_json(artifacts_root / "phase3" / "phalanx_verdict.json", verdict.to_dict())
    _write_phase_manifest(root, 3, cycle, [phase3_path], extra={"approved": verdict.approved})

    # Phase 4: evolution + apothecary.
    performances = [
        PerformanceSnapshot(agent_id=warrior.agent_id, pnl_usd=250.0, compliance_breaches=0, drawdown_pct=1.2)
        for warrior in roster[:10]
    ]
    evolution = run_evolution_cycle(roster[:10], performances, cycle=cycle)
    ledger.apply_many(evolution.prestige_events)
    for flag in evolution.apothecary_flags:
        ledger.add_flag(flag)
    phase4_path = _write_json(artifacts_root / "phase4" / "evolution.json", evolution.to_dict())
    _write_phase_manifest(
        root,
        4,
        cycle,
        [phase4_path],
        extra={"spawned_agents": len(evolution.spawned_agents), "culled_generators": evolution.culled_generators},
    )

    # Phase 5: OSINT fusion + execution.
    packets = [
        SignalPacket("edgar", "AAPL", "BUY", 0.82, 0.65, 20),
        SignalPacket("fred", "AAPL", "BUY", 0.71, 0.58, 40),
        SignalPacket("rss", "AAPL", "SELL", 0.41, 0.25, 15),
    ]
    fused = SignalFusion().fuse(packets)
    plan = ExecutionEngine().build_plan(fused)
    receipt = BrokerExecutionGateway(require_vault_evidence=False).submit(plan)
    phase5_path = _write_json(
        artifacts_root / "phase5" / "execution.json",
        {"signal": fused.to_dict(), "plan": asdict(plan), "receipt": receipt.to_dict()},
    )
    _write_phase_manifest(root, 5, cycle, [phase5_path], extra={"receipt_status": receipt.status})

    # Phase 6: NY tax legion + attested update.
    tax_summary = NYTaxLegion(ny_city_rate=0.0).estimate(
        [
            TaxLot("AAPL", 25000, 22000, 120),
            TaxLot("BTC-USD", 14000, 9000, 450),
        ]
    )
    tax_envelope = attested_tax_update("local-dev-attest-key", tax_summary, cycle=cycle)
    tax_note = artifacts_root / "phase6" / "tax_update.md"
    tax_note.parent.mkdir(parents=True, exist_ok=True)
    tax_note.write_text(render_tax_markdown(tax_summary, tax_envelope), encoding="utf-8")
    phase6_path = _write_json(
        artifacts_root / "phase6" / "tax_summary.json",
        {"summary": tax_summary.to_dict(), "attestation": tax_envelope.to_dict()},
    )
    _write_phase_manifest(root, 6, cycle, [phase6_path, tax_note], extra={"total_tax": tax_summary.total_tax})

    # Phase 7: dashboard + obsidian export.
    dashboard_snapshot = DashboardSnapshot(
        generated_at_utc=utc_now_iso(),
        cycle=cycle,
        leaderboard=ledger.leaderboard(limit=10),
        approved_trade_count=1 if verdict.approved else 0,
        total_tax_estimate=tax_summary.total_tax,
        hardening_pass_rate=0.0,
        obsidian_notes=[str(path.relative_to(root)) for path in vault_notes],
    )
    dashboard_files = write_dashboard(artifacts_root / "phase7" / "dashboard", dashboard_snapshot)
    obsidian_index = write_obsidian_index(artifacts_root / "phase7" / "dashboard", vault_notes)
    _write_phase_manifest(root, 7, cycle, [dashboard_files["json"], dashboard_files["html"], obsidian_index])

    # Phase 8: full hardening + deployment scripts.
    hardening_checks = HardeningSuite().run(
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
    pass_rate = hardening_pass_rate(hardening_checks)
    hardening_path = _write_json(
        artifacts_root / "phase8" / "hardening_report.json",
        {"checks": [check.to_dict() for check in hardening_checks], "pass_rate": pass_rate},
    )
    deploy_scripts = write_deployment_scripts(root / "deploy")
    _write_phase_manifest(root, 8, cycle, [hardening_path, deploy_scripts["macbook"], deploy_scripts["rtx5090"]], extra={"pass_rate": pass_rate})

    # Update phase 7 snapshot with hardening pass-rate now that phase 8 completed.
    enriched_snapshot = DashboardSnapshot(
        generated_at_utc=dashboard_snapshot.generated_at_utc,
        cycle=dashboard_snapshot.cycle,
        leaderboard=dashboard_snapshot.leaderboard,
        approved_trade_count=dashboard_snapshot.approved_trade_count,
        total_tax_estimate=dashboard_snapshot.total_tax_estimate,
        hardening_pass_rate=pass_rate,
        obsidian_notes=dashboard_snapshot.obsidian_notes,
    )
    write_dashboard(artifacts_root / "phase7" / "dashboard", enriched_snapshot)

    return {
        "cycle": cycle,
        "agents_generated": len(genesis_profiles),
        "phase2_warriors": len(roster),
        "phase4_spawned": len(evolution.spawned_agents),
        "phase5_receipt": receipt.to_dict(),
        "phase8_pass_rate": pass_rate,
    }


def cli() -> None:
    parser = argparse.ArgumentParser(description="Run LegionForge v6.3 phases 0-8")
    parser.add_argument("--cycle", type=int, default=1, help="Cycle number for manifest generation")
    args = parser.parse_args()
    summary = run_v63_build(cycle=args.cycle)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    cli()
