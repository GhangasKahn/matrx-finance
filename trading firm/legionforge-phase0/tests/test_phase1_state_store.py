from pathlib import Path

from legionforge_phase0.phase1_state_store import EncryptedModelStateStore


def test_encrypted_state_store_roundtrip(tmp_path: Path) -> None:
    store = EncryptedModelStateStore(
        db_path=tmp_path / "state.db",
        state_key="unit-test-state-key",
    )
    snapshot = store.build_snapshot(
        state_id="router-primary",
        active_endpoint="local-vllm",
        fallback_endpoint="local-ollama",
        swap_count=2,
        history=["local-ollama", "local-vllm"],
        cycle=3,
    )
    store.upsert(snapshot)
    restored = store.read("router-primary")
    assert restored is not None
    assert restored.active_endpoint == "local-vllm"
    assert restored.swap_count == 2
