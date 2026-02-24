from __future__ import annotations

from pathlib import Path

from legionforge.firmware_os import (
    ServiceNode,
    WindowedWatchdog,
    create_snapshot,
    resolve_start_order,
)
from legionforge.firmware_os.rollback import verify_snapshot_hash


def test_resolve_start_order_is_deterministic() -> None:
    order = resolve_start_order(
        [
            ServiceNode(name="moonraker", depends_on=("klipper",)),
            ServiceNode(name="redis", depends_on=()),
            ServiceNode(name="telemetry", depends_on=("redis", "moonraker")),
            ServiceNode(name="klipper", depends_on=()),
        ]
    )
    assert order == ("klipper", "moonraker", "redis", "telemetry")


def test_resolve_start_order_rejects_missing_dependency() -> None:
    try:
        resolve_start_order([ServiceNode(name="a", depends_on=("b",))])
    except ValueError as exc:
        assert "missing" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected ValueError for missing dependency")


def test_resolve_start_order_rejects_cycle() -> None:
    try:
        resolve_start_order(
            [
                ServiceNode(name="a", depends_on=("b",)),
                ServiceNode(name="b", depends_on=("a",)),
            ]
        )
    except ValueError as exc:
        assert "cyclic" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected ValueError for cycle")


def test_windowed_watchdog_detects_missed_heartbeats() -> None:
    watchdog = WindowedWatchdog(expected_interval_s=1.0, allowed_jitter_s=0.1, miss_limit=2)
    bootstrap = watchdog.ping(0.0)
    ok = watchdog.check(1.05)
    danger = watchdog.check(3.25)
    assert bootstrap.reason == "bootstrap"
    assert ok.reason == "ok"
    assert danger.failsafe
    assert danger.reason == "heartbeat_timeout"
    assert danger.missed_heartbeats >= 2


def test_windowed_watchdog_ping_resets_after_late_cycle() -> None:
    watchdog = WindowedWatchdog(expected_interval_s=1.0, allowed_jitter_s=0.1, miss_limit=3)
    watchdog.ping(0.0)
    late = watchdog.ping(2.3)
    reset = watchdog.ping(3.3)
    assert late.reason in {"heartbeat_missed", "heartbeat_timeout"}
    assert not reset.failsafe
    assert reset.reason == "ok_ping"


def test_create_snapshot_writes_archive_and_verifies_hash(tmp_path: Path) -> None:
    source_a = tmp_path / "config"
    source_b = tmp_path / "klipper"
    source_a.mkdir(parents=True)
    source_b.mkdir(parents=True)
    (source_a / "printer.cfg").write_text("[printer]\nmax_velocity: 250\n", encoding="utf-8")
    (source_b / "README.txt").write_text("omniforge stack", encoding="utf-8")

    result = create_snapshot([source_a, source_b], output_dir=tmp_path / "snapshots")
    assert result.verified
    assert result.source_count == 2
    assert result.archive_path.exists()
    sidecar = result.archive_path.with_suffix(result.archive_path.suffix + ".sha256")
    assert sidecar.exists()
    assert verify_snapshot_hash(result.archive_path, result.sha256)
    assert not verify_snapshot_hash(result.archive_path, "deadbeef")
