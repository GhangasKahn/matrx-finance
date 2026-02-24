from __future__ import annotations

from dataclasses import dataclass

from legionforge.firmware.protocol import HMACSigner, MotionCommand, SensorFrame
from legionforge.firmware.zero_trust import (
    ChannelQuorumPolicy,
    ReplayGuard,
    SensorFusionEngine,
    ZeroTrustGateway,
)
from legionforge.printer.dynamic_z_expansion import DynamicZExpansionCompensator
from legionforge.printer.resonance_control import DynamicInputShaperController, DynamicShaperConfig


@dataclass(slots=True, frozen=True)
class FirmwareKernelConfig:
    shared_hmac_key: str
    required_channels: tuple[str, ...] = ("nozzle_temp_c", "z_height_mm")
    max_clock_skew_ms: int = 5_000


@dataclass(slots=True, frozen=True)
class KernelCycleOutput:
    trusted_channels: tuple[str, ...]
    commands: tuple[MotionCommand, ...]
    failsafe: bool
    reason: str


class FirmwareKernel:
    """
    Deterministic zero-trust control cycle kernel.

    Responsibilities:
    - Validate sensor signatures + replay/timestamp integrity.
    - Quorum-fuse redundant channels.
    - Emit ordered control commands (dynamic Z and dynamic shaper).
    - Enter failsafe if required channels are missing.
    """

    def __init__(
        self,
        config: FirmwareKernelConfig,
        shaper_controller: DynamicInputShaperController,
        z_compensator: DynamicZExpansionCompensator,
    ) -> None:
        self.config = config
        self.shaper_controller = shaper_controller
        self.z_compensator = z_compensator

        policies = [
            ChannelQuorumPolicy(channel="nozzle_temp_c", min_sources=2, max_abs_delta=1.5),
            ChannelQuorumPolicy(channel="z_height_mm", min_sources=1, max_abs_delta=0.3),
        ]
        self.gateway = ZeroTrustGateway(
            signer=HMACSigner(config.shared_hmac_key),
            replay_guard=ReplayGuard(max_clock_skew_ms=config.max_clock_skew_ms),
            fusion_engine=SensorFusionEngine(policies),
        )

    @classmethod
    def with_defaults(
        cls,
        shared_hmac_key: str,
        shaper_cfg: DynamicShaperConfig,
    ) -> "FirmwareKernel":
        return cls(
            config=FirmwareKernelConfig(shared_hmac_key=shared_hmac_key),
            shaper_controller=DynamicInputShaperController(shaper_cfg),
            z_compensator=DynamicZExpansionCompensator(),
        )

    def process_cycle(self, frames: list[SensorFrame], now_ms: int) -> KernelCycleOutput:
        fused = self.gateway.validate_and_fuse(frames, now_ms=now_ms)
        trusted_channels = tuple(sorted(fused.keys()))

        missing_required = [c for c in self.config.required_channels if c not in fused]
        if missing_required:
            return KernelCycleOutput(
                trusted_channels=trusted_channels,
                commands=(
                    MotionCommand(
                        command_type="failsafe",
                        channel="system",
                        value=1.0,
                        unit="bool",
                        ts_ms=now_ms,
                        reason=f"missing_required_channels:{','.join(missing_required)}",
                    ),
                ),
                failsafe=True,
                reason=f"Missing required channels: {', '.join(missing_required)}",
            )

        nozzle_temp = fused["nozzle_temp_c"].fused_value
        z_height = fused["z_height_mm"].fused_value
        now_s = now_ms / 1000.0
        x_freq, y_freq = self.shaper_controller.step(now_s=now_s, z_height_mm=z_height)
        z_adjust = self.z_compensator.compensated_z_offset_mm(nozzle_temp)

        commands: list[MotionCommand] = []
        commands.append(
            MotionCommand(
                command_type="gcode",
                channel="z_offset",
                value=z_adjust,
                unit="mm",
                ts_ms=now_ms,
                reason="thermal_expansion_compensation",
            )
        )
        if x_freq is not None:
            commands.append(
                MotionCommand(
                    command_type="set_input_shaper",
                    channel="x",
                    value=x_freq,
                    unit="hz",
                    ts_ms=now_ms,
                    reason="dynamic_resonance_compensation",
                )
            )
        if y_freq is not None:
            commands.append(
                MotionCommand(
                    command_type="set_input_shaper",
                    channel="y",
                    value=y_freq,
                    unit="hz",
                    ts_ms=now_ms,
                    reason="dynamic_resonance_compensation",
                )
            )

        # Stable deterministic command ordering by (type, channel).
        commands = sorted(commands, key=lambda c: c.key())
        return KernelCycleOutput(
            trusted_channels=trusted_channels,
            commands=tuple(commands),
            failsafe=False,
            reason="ok",
        )
