"""LegionForge v6.9 end-to-end build pipeline across phases 0-8."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
from typing import Any
from uuid import uuid4

from .genesis import generate_batch, to_legion_core_payload
from .obsidian import (
    DailyTelemetry,
    query_vault_for_symbol,
    write_daily_note,
    write_decision_trace,
    write_obsidian_vault,
)
from .phase1_core import CoreLangGraphRuntime, GraphState, ModelRouter
from .phase1_gpu_5090 import default_5090_profile, validate_5090_profile
from .phase1_m1_profile import (
    build_memory_sample,
    default_m1_8gb_profile,
    evaluate_autothrottle,
    profile_endpoints,
    validate_m1_8gb_profile,
    write_memory_guard_log,
)
from .phase1_state_store import EncryptedModelStateStore
from .phase2_personality import (
    build_uniqueness_audit,
    build_warrior_roster,
    export_agent_naming_section,
    export_warrior_prompts,
)
from .phase3_warroom import SpartanPhalanx, TradeIntent
from .phase4_evolution import PerformanceSnapshot
from .phase4_governance import run_governed_genesis_cycle
from .phase5_execution import BrokerExecutionGateway, ExecutionEngine, PaperLedgerStore, SignalFusion, SignalPacket
from .phase6_tax import NYTaxLegion, TaxLot, attested_tax_update, render_tax_markdown
from .phase7_dashboard import (
    DashboardSnapshot,
    query_obsidian_index,
    write_dashboard,
    write_obsidian_index,
    write_query_interface,
)
from .phase8_hardening import HardeningConfig, HardeningSuite, hardening_pass_rate, write_deployment_scripts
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
from .zero_trust_protocol import run_zero_trust_protocol


@dataclass(frozen=True)
class PhaseArtifact:
    """Minimal artifact entry inside manifest files."""

    path: str
    sha256: str


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _read_constitution_excerpt(path: Path, max_lines: int = 20) -> str:
    return "\n".join(path.read_text(encoding="utf-8").splitlines()[:max_lines])


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def _write_internal_audit(path: Path) -> Path:
    """Write the mandatory pre-build internal audit for v6.9."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        (
            "# LegionForge v6.9 Internal Audit\n\n"
            "## Confirmed Gaps Before Extension\n"
            "- PR #11 is open upstream; v6.9 continues from that head branch until merge.\n"
            "- Requirements list is not yet materialized as `requirements.txt` for workstation bootstrap parity.\n"
            "- Memory guard currently emits JSON snapshots but no append-only operational log for trend forensics.\n"
            "- Paper ledger store exists but does not yet report SQLCipher readiness in phase artifacts.\n"
            "- Zero-trust protocol should explicitly gate memory-log evidence and paper-store encryption posture.\n"
            "- Deployment stack does not yet include v6.9 profile manifest and model-pull helper script.\n"
            "- Pipeline version metadata still references v6.8 in a few payload fields.\n\n"
            "## v6.9 Remediation Plan\n"
            "- Add `requirements.txt` with runtime, broker, memory, vector, and tax dependencies.\n"
            "- Append JSONL memory-guard logs each cycle and surface them in manifests/hardening checks.\n"
            "- Extend paper store runtime status with backend + encryption fields.\n"
            "- Enforce Dataview query evidence on every execution submit path.\n"
            "- Expand hardening and zero-trust steps with encryption + memory log gates.\n"
            "- Emit v6.9 docs, stack manifest, and deployment helper scripts.\n"
        ),
        encoding="utf-8",
    )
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


def run_v69_build(root: Path | None = None, cycle: int = 1) -> dict[str, Any]:
    """Run phases 0-8 and return a compact summary for v6.9."""
    root = root or _project_root()
    artifacts_root = root / "artifacts" / "v69"
    artifacts_root.mkdir(parents=True, exist_ok=True)

    constitution_excerpt = _read_constitution_excerpt(root / "constitution" / "LEGIONFORGE_CONSTITUTION.md")
    ledger = PrestigeLedger()
    attestation_secret = os.getenv("LEGIONFORGE_ATTEST_KEY", "local-dev-attest-key")
    state_key = os.getenv("LEGIONFORGE_STATE_KEY", "local-dev-model-state-key")

    # Phase 0 extension: attested genesis + Obsidian central brain.
    genesis_profiles, genesis_penalties = generate_batch(
        generator_id="forge-lord",
        generator_prestige=4500,
        count=55,
        cycle=cycle,
    )
    ledger.apply_many(genesis_penalties)
    legion_core_path = artifacts_root / "phase0" / "legion_core.json"
    _write_json(legion_core_path, to_legion_core_payload(genesis_profiles, version="6.9-phase0"))

    boot_policy = ZeroTrustPolicy()
    boot_evidence = BootEvidence(
        runtime="gramine",
        enclave_measurement=build_measurement({"phase": 0, "cycle": cycle, "version": "6.9"}),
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
        secret_key=attestation_secret,
        measurement=phase0_measurement,
        nonce=uuid4().hex,
        timestamp_utc=utc_now_iso(),
    )
    envelope_verified = verify_envelope(attestation_secret, phase0_envelope)
    if not envelope_verified:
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
            "Obsidian vault is mandatory query source before every major decision",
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

    market_thesis = artifacts_root / "obsidian_vault" / telemetry.date / "Market Thesis.md"
    market_thesis.write_text(
        market_thesis.read_text(encoding="utf-8")
        + "\n\n## Active Watchlist\n- AAPL: US equities momentum + earnings resilience\n- BTC-USD: crypto liquidity divergence monitor\n",
        encoding="utf-8",
    )
    phase0_audit = _write_internal_audit(artifacts_root / "phase0" / "internal_audit.md")
    _write_phase_manifest(root, 0, cycle, [legion_core_path, phase0_note, phase0_audit, *vault_notes])

    # Phase 1: M1 8GB profile routing + memory guard + encrypted model-state.
    m1_profile = default_m1_8gb_profile()
    m1_profile_ok, m1_findings = validate_m1_8gb_profile(m1_profile)
    if not m1_profile_ok:
        raise RuntimeError(f"M1 profile validation failed: {m1_findings}")

    router = ModelRouter(endpoints=profile_endpoints(m1_profile))
    phase1_decisions = [
        router.route(agent_id=profile.agent_id, role="Signal Cartographer", estimated_tokens=3000, latency_budget_ms=500).to_dict()
        for profile in genesis_profiles[:3]
    ]
    flagship_probe = router.route(agent_id=genesis_profiles[0].agent_id, role="Forge Lord", estimated_tokens=8000, latency_budget_ms=250).to_dict()
    phase1_graph = CoreLangGraphRuntime().run(
        state=GraphState(
            symbol="AAPL",
            signal_strength=0.72,
            confidence=0.67,
            max_loss_usd=1800.0,
        )
    )

    memory_sample = build_memory_sample(m1_profile)
    throttle_decision = evaluate_autothrottle(m1_profile, memory_sample)

    m1_profile_path = _write_json(
        artifacts_root / "phase1" / "m1_8gb_profile.json",
        {"profile": m1_profile.to_dict(), "valid": m1_profile_ok, "findings": m1_findings},
    )
    memory_guard_path = _write_json(
        artifacts_root / "phase1" / "memory_guard.json",
        {"sample": memory_sample.to_dict(), "decision": throttle_decision.to_dict()},
    )
    memory_guard_log_path = write_memory_guard_log(
        artifacts_root / "phase1" / "memory_guard.log",
        sample=memory_sample,
        decision=throttle_decision,
        profile=m1_profile,
        extra={"cycle": cycle},
    )

    # Keep the 5090 profile alongside M1 output so one-line hardware swap remains available.
    upgrade_profile = default_5090_profile()
    upgrade_profile_ok, upgrade_profile_findings = validate_5090_profile(upgrade_profile)
    upgrade_profile_path = _write_json(
        artifacts_root / "phase1" / "rtx5090_upgrade_profile.json",
        {"profile": upgrade_profile.to_dict(), "valid": upgrade_profile_ok, "findings": upgrade_profile_findings},
    )

    state_store = EncryptedModelStateStore(
        db_path=artifacts_root / "phase1" / "model_state.db",
        state_key=state_key,
    )
    state_snapshot = state_store.build_snapshot(
        state_id="router-primary",
        active_endpoint="local-vllm" if not throttle_decision.throttled else "local-ollama",
        fallback_endpoint="local-ollama" if not throttle_decision.throttled else "local-vllm",
        swap_count=1,
        history=["local-ollama", "local-vllm"],
        cycle=cycle,
    )
    state_store.upsert(state_snapshot)
    restored_state = state_store.read("router-primary")
    if restored_state is None:
        raise RuntimeError("encrypted model state failed persistence roundtrip")

    phase1_path = _write_json(
        artifacts_root / "phase1" / "routing_snapshot.json",
        {
            "decisions": phase1_decisions,
            "flagship_probe": flagship_probe,
            "graph_result": phase1_graph,
            "m1_profile_valid": m1_profile_ok,
            "memory_guard": {"sample": memory_sample.to_dict(), "decision": throttle_decision.to_dict()},
            "encrypted_state": restored_state.to_dict(),
        },
    )
    _write_phase_manifest(
        root,
        1,
        cycle,
        [
            phase1_path,
            m1_profile_path,
            memory_guard_path,
            memory_guard_log_path,
            upgrade_profile_path,
            artifacts_root / "phase1" / "model_state.db",
        ],
        extra={
            "state_encrypted": True,
            "m1_profile_valid": m1_profile_ok,
            "throttled": throttle_decision.throttled,
            "upgrade_profile_valid": upgrade_profile_ok,
        },
    )

    # Phase 2: personality + uniqueness audit + full naming section artifact.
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
    uniqueness_audit_path = _write_json(
        artifacts_root / "phase2" / "warrior_uniqueness_audit.json",
        build_uniqueness_audit([warrior.name for warrior in roster]),
    )
    naming_section_path = export_agent_naming_section(
        roster=roster,
        constitution_excerpt=constitution_excerpt,
        output_path=artifacts_root / "phase2" / "agent_naming_section.md",
    )
    _write_phase_manifest(
        root,
        2,
        cycle,
        [phase2_roster_path, uniqueness_audit_path, naming_section_path, *phase2_prompts[:5]],
        extra={"prompt_count": len(phase2_prompts)},
    )

    # Phase 3: Spartan Phalanx gating with Obsidian evidence.
    phase3_query = query_vault_for_symbol(
        artifacts_root / "obsidian_vault",
        symbol="AAPL",
        required_topics=["Risk Ledger"],
    )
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
    phase3_trace = write_decision_trace(
        artifacts_root / "obsidian_vault",
        telemetry.date,
        query_result=phase3_query,
        decision_summary=f"Phalanx gate verdict approved={verdict.approved} for AAPL",
    )
    phase3_path = _write_json(artifacts_root / "phase3" / "phalanx_verdict.json", verdict.to_dict())
    _write_phase_manifest(root, 3, cycle, [phase3_path, phase3_trace], extra={"approved": verdict.approved})

    # Phase 4: governed hyper-evolution through Forge Lord/Prestige Council/Apothecary.
    performances = [
        PerformanceSnapshot(agent_id=warrior.agent_id, pnl_usd=250.0, compliance_breaches=0, drawdown_pct=1.2)
        for warrior in roster
    ]
    governed = run_governed_genesis_cycle(roster, performances, cycle=cycle)
    ledger.apply_many(governed.evolution.prestige_events)
    for flag in governed.evolution.apothecary_flags:
        ledger.add_flag(flag)
    phase4_path = _write_json(artifacts_root / "phase4" / "evolution.json", governed.evolution.to_dict())
    phase4_governance_path = _write_json(artifacts_root / "phase4" / "governance.json", governed.to_dict())
    _write_phase_manifest(
        root,
        4,
        cycle,
        [phase4_path, phase4_governance_path],
        extra={"spawned_agents": len(governed.evolution.spawned_agents), "culled_generators": governed.evolution.culled_generators},
    )

    # Phase 5: OSINT fusion + broker-paper lifecycle with mandatory Obsidian query.
    packets = [
        SignalPacket("edgar", "AAPL", "BUY", 0.82, 0.65, 20),
        SignalPacket("fred", "AAPL", "BUY", 0.71, 0.58, 40),
        SignalPacket("rss", "AAPL", "SELL", 0.41, 0.25, 15),
    ]
    fused = SignalFusion().fuse(packets)
    plan = ExecutionEngine().build_plan(fused)
    vault_query = query_vault_for_symbol(
        artifacts_root / "obsidian_vault",
        symbol=plan.symbol,
        required_topics=["Market Thesis"],
    )
    execution_mode = os.getenv("LEGIONFORGE_EXECUTION_MODE", m1_profile.paper_mode_default)
    paper_store = PaperLedgerStore(
        artifacts_root / "phase5" / "paper_ledger.db",
        encryption_key=os.getenv("LEGIONFORGE_PAPER_DB_KEY", state_key),
    )
    gateway = BrokerExecutionGateway(
        mode=execution_mode,
        ibkr_paper_port=m1_profile.ibkr_paper_port,
        coinbase_sandbox=m1_profile.coinbase_sandbox,
        require_vault_evidence=True,
        simulate_paper_lifecycle=True,
        paper_store=paper_store,
    )
    validation = gateway.dry_run_validate(plan)
    runtime_status = gateway.runtime_status()
    receipt, lifecycle, position, quote = gateway.submit_with_lifecycle(
        plan,
        decision_id=vault_query.decision_id,
        decision_evidence=vault_query.excerpts,
        decision_dataview_query=vault_query.dataview_query,
    )
    decision_trace = write_decision_trace(
        artifacts_root / "obsidian_vault",
        telemetry.date,
        query_result=vault_query,
        decision_summary=f"{plan.side} {plan.symbol} via {plan.venue} in mode={execution_mode}",
    )
    phase5_path = _write_json(
        artifacts_root / "phase5" / "execution.json",
        {
            "signal": fused.to_dict(),
            "plan": asdict(plan),
            "vault_query": vault_query.to_dict(),
            "dry_run_validation": validation,
            "receipt": receipt.to_dict(),
            "quote": quote.to_dict() if quote else None,
            "lifecycle": lifecycle.to_dict() if lifecycle else None,
            "position": position.to_dict() if position else None,
            "execution_controls": {
                "ibkr_paper_port": m1_profile.ibkr_paper_port,
                "coinbase_sandbox": m1_profile.coinbase_sandbox,
                "mode": execution_mode,
            },
        },
    )
    latest_position = paper_store.latest_position(plan.symbol)
    runtime_path = _write_json(
        artifacts_root / "phase5" / "broker_runtime_status.json",
        {
            "ibkr": runtime_status["ibkr"].to_dict(),
            "coinbase": runtime_status["coinbase"].to_dict(),
            "paper_store": paper_store.store_status(),
            "paper_store_db": str((artifacts_root / "phase5" / "paper_ledger.db").relative_to(root)),
            "latest_position": latest_position.to_dict() if latest_position else None,
        },
    )
    _write_phase_manifest(
        root,
        5,
        cycle,
        [phase5_path, runtime_path, artifacts_root / "phase5" / "paper_ledger.db", decision_trace],
        extra={
            "receipt_status": receipt.status,
            "execution_mode": execution_mode,
            "paper_lifecycle": lifecycle is not None,
        },
    )

    # Phase 6: NY tax + §475 MTM + QBI + quarterly estimates + draft return package.
    tax_legion = NYTaxLegion(ny_city_rate=0.0)
    tax_summary = tax_legion.estimate(
        [
            TaxLot("AAPL", 25000, 22000, 120),
            TaxLot("BTC-USD", 14000, 9000, 450),
        ]
    )
    tts = tax_legion.evaluate_tts(trading_days=220, avg_holding_days=8.4, trades_per_day=5.6)
    mtm = tax_legion.estimate_mtm(
        [
            TaxLot("AAPL", 25000, 22000, 120),
            TaxLot("BTC-USD", 14000, 9000, 450),
        ],
        unrealized_mtm_pnl=1250.0,
        tts=tts,
        elected_475_mtm=True,
    )
    tax_envelope = attested_tax_update(attestation_secret, mtm, cycle=cycle)
    tax_note = artifacts_root / "phase6" / "tax_update.md"
    tax_note.parent.mkdir(parents=True, exist_ok=True)
    tax_note.write_text(render_tax_markdown(mtm, tax_envelope), encoding="utf-8")
    phase6_path = _write_json(
        artifacts_root / "phase6" / "tax_summary.json",
        {
            "summary": tax_summary.to_dict(),
            "tts": tts.to_dict(),
            "mtm": mtm.to_dict(),
            "attestation": tax_envelope.to_dict(),
        },
    )
    _write_phase_manifest(root, 6, cycle, [phase6_path, tax_note], extra={"total_tax": mtm.total_tax})

    # Phase 7: dashboard export + Obsidian query interface.
    dashboard_snapshot = DashboardSnapshot(
        generated_at_utc=utc_now_iso(),
        cycle=cycle,
        leaderboard=ledger.leaderboard(limit=10),
        approved_trade_count=1 if verdict.approved else 0,
        total_tax_estimate=mtm.total_tax,
        hardening_pass_rate=0.0,
        obsidian_notes=[str(path.relative_to(root)) for path in vault_notes] + [str(decision_trace.relative_to(root)), str(phase3_trace.relative_to(root))],
    )
    dashboard_files = write_dashboard(artifacts_root / "phase7" / "dashboard", dashboard_snapshot)
    obsidian_index = write_obsidian_index(artifacts_root / "phase7" / "dashboard", vault_notes + [decision_trace, phase3_trace])
    query_interface = write_query_interface(artifacts_root / "phase7" / "dashboard", obsidian_index)
    sample_query_results = _write_json(
        artifacts_root / "phase7" / "dashboard" / "sample_query_results.json",
        {"query": "AAPL", "matches": query_obsidian_index(obsidian_index, "AAPL")},
    )
    _write_phase_manifest(root, 7, cycle, [dashboard_files["json"], dashboard_files["html"], obsidian_index, query_interface, sample_query_results])

    # Phase 8: hardening + multi-step zero-trust protocol.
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
            gpu_target="Apple M1 8GB (RTX 5090 upgrade-ready)",
            state_encryption_required=True,
            obsidian_query_required=True,
            gpu_profile_loaded=upgrade_profile_ok,
            paper_execution_ready=execution_mode in {"paper", "live", "dry-run"},
            m1_profile_loaded=m1_profile_ok,
            memory_guard_enabled=True,
            memory_usage_gb=memory_sample.usage_gb,
            memory_threshold_gb=m1_profile.throttle_threshold_gb,
            ibkr_paper_enabled=m1_profile.ibkr_paper_port == 7497,
            coinbase_sandbox_enabled=m1_profile.coinbase_sandbox,
            upgrade_profile_present=upgrade_profile_ok,
            ibkr_sdk_ready=runtime_status["ibkr"].sdk_available,
            coinbase_sdk_ready=runtime_status["coinbase"].sdk_available,
            paper_ledger_store_enabled=(artifacts_root / "phase5" / "paper_ledger.db").exists(),
            paper_ledger_encryption_ready=paper_store.encryption_active,
            memory_guard_log_present=memory_guard_log_path.exists(),
        )
    )
    pass_rate = hardening_pass_rate(hardening_checks)
    hardening_path = _write_json(
        artifacts_root / "phase8" / "hardening_report.json",
        {"checks": [check.to_dict() for check in hardening_checks], "pass_rate": pass_rate},
    )
    deploy_scripts = write_deployment_scripts(root / "deploy", build_command="legionforge-v69-build --cycle 1")
    model_pull_script = root / "deploy" / "v69_model_pulls.sh"
    if not model_pull_script.exists():
        model_pull_script.write_text(
            (
                "#!/usr/bin/env bash\n"
                "set -euo pipefail\n\n"
                "ollama pull qwen2.5:7b-instruct-q4_K_M\n"
                "ollama pull deepseek-r1:8b-instruct-q4_K_M\n"
                "ollama pull qwen2.5-coder:7b-instruct-q4_K_M\n"
            ),
            encoding="utf-8",
        )
        model_pull_script.chmod(0o755)

    zero_trust_report = run_zero_trust_protocol(
        policy=boot_policy,
        evidence=boot_evidence,
        envelope_verified=envelope_verified,
        encrypted_state_db=artifacts_root / "phase1" / "model_state.db",
        active_endpoint_token=restored_state.active_endpoint,
        fallback_endpoint_token=restored_state.fallback_endpoint,
        vault_query=vault_query,
        execution_receipt=receipt,
        hardening_checks=hardening_checks,
        allowed_brokers=("ibkr", "coinbase"),
        state_key_present=bool(state_key),
        flagship_routing_ok=flagship_probe["endpoint_id"] == "remote-grok",
        gpu_profile_ok=upgrade_profile_ok,
        m1_profile_ok=m1_profile_ok,
        memory_throttle_ok=(not throttle_decision.throttled) or throttle_decision.target_batch_tokens < m1_profile.base_batch_tokens,
        paper_sandbox_ready=(execution_mode == "paper" and m1_profile.coinbase_sandbox and m1_profile.ibkr_paper_port == 7497),
        ibkr_sdk_ready=runtime_status["ibkr"].sdk_available,
        coinbase_sdk_ready=runtime_status["coinbase"].sdk_available,
        paper_store_ready=(artifacts_root / "phase5" / "paper_ledger.db").exists(),
        paper_store_encrypted=paper_store.encryption_active,
        memory_guard_log_ready=memory_guard_log_path.exists(),
        hardware_profile="m1-8gb",
        protocol_version="v6.9",
    )
    zero_trust_path = _write_json(
        artifacts_root / "phase8" / "zero_trust_protocol.json",
        zero_trust_report.to_dict(),
    )

    _write_phase_manifest(
        root,
        8,
        cycle,
        [hardening_path, zero_trust_path, deploy_scripts["macbook"], deploy_scripts["rtx5090"], model_pull_script],
        extra={"pass_rate": pass_rate, "zero_trust_passed": zero_trust_report.passed},
    )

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
        "version": "6.9",
        "agents_generated": len(genesis_profiles),
        "phase2_warriors": len(roster),
        "phase4_spawned": len(governed.evolution.spawned_agents),
        "phase5_receipt": receipt.to_dict(),
        "phase5_runtime": {
            "ibkr_sdk_available": runtime_status["ibkr"].sdk_available,
            "coinbase_sdk_available": runtime_status["coinbase"].sdk_available,
            "paper_store_encryption_active": paper_store.encryption_active,
            "paper_store_backend": paper_store.backend,
        },
        "phase1_memory_usage_gb": memory_sample.usage_gb,
        "phase1_throttled": throttle_decision.throttled,
        "phase8_pass_rate": pass_rate,
        "zero_trust_passed": zero_trust_report.passed,
    }


def cli() -> None:
    parser = argparse.ArgumentParser(description="Run LegionForge v6.9 phases 0-8")
    parser.add_argument("--cycle", type=int, default=1, help="Cycle number for manifest generation")
    args = parser.parse_args()
    summary = run_v69_build(cycle=args.cycle)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    cli()
