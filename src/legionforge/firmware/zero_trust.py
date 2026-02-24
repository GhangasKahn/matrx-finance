from __future__ import annotations

from dataclasses import dataclass
from statistics import median

from legionforge.firmware.protocol import HMACSigner, SensorFrame


@dataclass(slots=True, frozen=True)
class ChannelQuorumPolicy:
    channel: str
    min_sources: int
    max_abs_delta: float
    required: bool = True


@dataclass(slots=True, frozen=True)
class FusedChannelValue:
    channel: str
    fused_value: float
    confidence: float
    accepted_sources: tuple[str, ...]
    rejected_sources: tuple[str, ...]


class ReplayGuard:
    def __init__(self, max_clock_skew_ms: int = 5_000) -> None:
        if max_clock_skew_ms < 0:
            raise ValueError("max_clock_skew_ms must be >= 0")
        self.max_clock_skew_ms = max_clock_skew_ms
        self._last_seq_by_source: dict[str, int] = {}

    def allow(self, source_id: str, seq: int, ts_ms: int, now_ms: int) -> bool:
        if abs(now_ms - ts_ms) > self.max_clock_skew_ms:
            return False
        last = self._last_seq_by_source.get(source_id)
        if last is not None and seq <= last:
            return False
        self._last_seq_by_source[source_id] = seq
        return True


class SensorFusionEngine:
    def __init__(self, policies: list[ChannelQuorumPolicy]) -> None:
        if not policies:
            raise ValueError("at least one channel policy is required")
        self.policies = {p.channel: p for p in policies}

    def fuse(self, frames: list[SensorFrame]) -> dict[str, FusedChannelValue]:
        grouped: dict[str, list[SensorFrame]] = {}
        for f in frames:
            grouped.setdefault(f.channel, []).append(f)

        out: dict[str, FusedChannelValue] = {}
        for channel, policy in self.policies.items():
            channel_frames = grouped.get(channel, [])
            if not channel_frames:
                continue
            values = [float(f.value) for f in channel_frames]
            center = median(values)

            accepted: list[SensorFrame] = []
            rejected: list[SensorFrame] = []
            for frame in channel_frames:
                if abs(frame.value - center) <= policy.max_abs_delta:
                    accepted.append(frame)
                else:
                    rejected.append(frame)

            if len(accepted) < policy.min_sources:
                # Not enough corroboration: reject whole channel.
                continue

            fused = median([x.value for x in accepted])
            confidence = min(1.0, len(accepted) / max(1, len(channel_frames)))
            out[channel] = FusedChannelValue(
                channel=channel,
                fused_value=float(fused),
                confidence=float(confidence),
                accepted_sources=tuple(sorted(x.source_id for x in accepted)),
                rejected_sources=tuple(sorted(x.source_id for x in rejected)),
            )
        return out


class ZeroTrustGateway:
    def __init__(
        self,
        signer: HMACSigner,
        replay_guard: ReplayGuard,
        fusion_engine: SensorFusionEngine,
    ) -> None:
        self.signer = signer
        self.replay_guard = replay_guard
        self.fusion_engine = fusion_engine

    def validate_and_fuse(self, frames: list[SensorFrame], now_ms: int) -> dict[str, FusedChannelValue]:
        trusted: list[SensorFrame] = []
        for frame in frames:
            if not self.signer.verify(frame.canonical_payload(), frame.signature):
                continue
            if not self.replay_guard.allow(frame.source_id, frame.seq, frame.ts_ms, now_ms):
                continue
            trusted.append(frame)
        return self.fusion_engine.fuse(trusted)
