from pathlib import Path

from legionforge_phase0.obsidian import VaultQueryResult
from legionforge_phase0.phase5_execution import ExecutionReceipt
from legionforge_phase0.phase8_hardening import HardeningCheck
from legionforge_phase0.security import BootEvidence, ZeroTrustPolicy
from legionforge_phase0.zero_trust_protocol import run_zero_trust_protocol


def test_zero_trust_protocol_passes_with_valid_inputs(tmp_path: Path) -> None:
    db_path = tmp_path / "state.db"
    db_path.write_bytes(b"encrypted-binary-content")

    report = run_zero_trust_protocol(
        policy=ZeroTrustPolicy(),
        evidence=BootEvidence(
            runtime="gramine",
            enclave_measurement="abc123",
            secure_boot=True,
            secrets_sealed=True,
        ),
        envelope_verified=True,
        encrypted_state_db=db_path,
        active_endpoint_token="local-vllm",
        fallback_endpoint_token="local-ollama",
        vault_query=VaultQueryResult(
            decision_id="d1",
            symbol="AAPL",
            matched_notes=["/tmp/note.md"],
            excerpts=["AAPL setup"],
            dataview_query="LIST FROM \"\"",
        ),
        execution_receipt=ExecutionReceipt(
            order_id="o1",
            venue="ibkr",
            symbol="AAPL",
            status="accepted",
            filled_quantity=1.0,
            timestamp_utc="2026-02-24T00:00:00Z",
            mode="dry-run",
            broker_order_id="b1",
        ),
        hardening_checks=[HardeningCheck(control="x", passed=True, detail="ok")],
        ibkr_sdk_ready=True,
        coinbase_sdk_ready=True,
        paper_store_ready=True,
        paper_store_encrypted=True,
        memory_guard_log_ready=True,
    )
    assert report.passed
    assert len(report.steps) >= 19
    steps = {step.step for step in report.steps}
    assert "13-ibkr-sdk-readiness" in steps
    assert "14-coinbase-sdk-readiness" in steps
    assert "15-paper-ledger-audit-store" in steps
    assert "16-paper-ledger-encryption" in steps
    assert "17-memory-guard-log" in steps
