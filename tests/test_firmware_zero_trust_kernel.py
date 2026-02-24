from __future__ import annotations

from legionforge.firmware.kernel import FirmwareKernel
from legionforge.firmware.protocol import HMACSigner, SensorFrame
from legionforge.printer.resonance_control import Neptune4ProStockModel
from legionforge.printer.resonance_control import DynamicShaperConfig


def _signed_frame(
    signer: HMACSigner,
    source_id: str,
    channel: str,
    value: float,
    ts_ms: int,
    seq: int,
) -> SensorFrame:
    unsigned = SensorFrame(
        source_id=source_id,
        channel=channel,
        value=value,
        unit="native",
        ts_ms=ts_ms,
        seq=seq,
        signature="",
    )
    sig = signer.sign(unsigned.canonical_payload())
    return SensorFrame(
        source_id=source_id,
        channel=channel,
        value=value,
        unit="native",
        ts_ms=ts_ms,
        seq=seq,
        signature=sig,
    )


def test_kernel_failsafe_on_missing_required_channel() -> None:
    key = "omni-key"
    signer = HMACSigner(key)
    _, y_axis = Neptune4ProStockModel().to_axis_profiles()
    kernel = FirmwareKernel.with_defaults(shared_hmac_key=key, shaper_cfg=DynamicShaperConfig(y_axis=y_axis))

    frames = [
        _signed_frame(signer, "temp_a", "nozzle_temp_c", 220.0, ts_ms=1000, seq=1),
        _signed_frame(signer, "temp_b", "nozzle_temp_c", 220.2, ts_ms=1000, seq=1),
        # z_height_mm intentionally omitted.
    ]
    out = kernel.process_cycle(frames, now_ms=1000)
    assert out.failsafe
    assert len(out.commands) == 1
    assert out.commands[0].command_type == "failsafe"


def test_kernel_rejects_outlier_and_emits_deterministic_commands() -> None:
    key = "omni-key"
    signer = HMACSigner(key)
    x_axis, y_axis = Neptune4ProStockModel().to_axis_profiles()
    kernel = FirmwareKernel.with_defaults(
        shared_hmac_key=key,
        shaper_cfg=DynamicShaperConfig(y_axis=y_axis, x_axis=x_axis),
    )

    frames = [
        _signed_frame(signer, "temp_a", "nozzle_temp_c", 220.0, ts_ms=2000, seq=1),
        _signed_frame(signer, "temp_b", "nozzle_temp_c", 220.3, ts_ms=2000, seq=1),
        _signed_frame(signer, "temp_bad", "nozzle_temp_c", 260.0, ts_ms=2000, seq=1),
        _signed_frame(signer, "z_a", "z_height_mm", 10.0, ts_ms=2000, seq=1),
    ]
    out = kernel.process_cycle(frames, now_ms=2000)
    assert not out.failsafe
    assert out.reason == "ok"
    # expected stable ordering by (command_type, channel)
    assert tuple((c.command_type, c.channel) for c in out.commands) == (
        ("gcode", "z_offset"),
        ("set_input_shaper", "x"),
        ("set_input_shaper", "y"),
    )


def test_replay_guard_blocks_reused_sequence() -> None:
    key = "omni-key"
    signer = HMACSigner(key)
    _, y_axis = Neptune4ProStockModel().to_axis_profiles()
    kernel = FirmwareKernel.with_defaults(shared_hmac_key=key, shaper_cfg=DynamicShaperConfig(y_axis=y_axis))

    first_frames = [
        _signed_frame(signer, "temp_a", "nozzle_temp_c", 220.0, ts_ms=3000, seq=1),
        _signed_frame(signer, "temp_b", "nozzle_temp_c", 220.1, ts_ms=3000, seq=1),
        _signed_frame(signer, "z_a", "z_height_mm", 20.0, ts_ms=3000, seq=1),
    ]
    second_frames = [
        # Replay same sequence values from same sources -> should be rejected.
        _signed_frame(signer, "temp_a", "nozzle_temp_c", 220.0, ts_ms=3200, seq=1),
        _signed_frame(signer, "temp_b", "nozzle_temp_c", 220.1, ts_ms=3200, seq=1),
        _signed_frame(signer, "z_a", "z_height_mm", 20.0, ts_ms=3200, seq=1),
    ]
    first = kernel.process_cycle(first_frames, now_ms=3000)
    second = kernel.process_cycle(second_frames, now_ms=3200)
    assert not first.failsafe
    assert second.failsafe
