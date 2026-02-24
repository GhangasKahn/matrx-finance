from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  FIRMWARE OS :: WINDOWED WATCHDOG
"""

from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class WatchdogEvent:
    failsafe: bool
    reason: str
    elapsed_s: float
    jitter_s: float
    missed_heartbeats: int


class WindowedWatchdog:
    def __init__(
        self,
        expected_interval_s: float = 1.0,
        allowed_jitter_s: float = 0.1,
        miss_limit: int = 2,
    ) -> None:
        if expected_interval_s <= 0.0:
            raise ValueError("expected_interval_s must be > 0")
        if allowed_jitter_s < 0.0:
            raise ValueError("allowed_jitter_s must be >= 0")
        if miss_limit < 1:
            raise ValueError("miss_limit must be >= 1")
        self.expected_interval_s = expected_interval_s
        self.allowed_jitter_s = allowed_jitter_s
        self.miss_limit = miss_limit
        self._last_ping_s: float | None = None

    def ping(self, now_s: float) -> WatchdogEvent:
        if self._last_ping_s is None:
            self._last_ping_s = now_s
            return WatchdogEvent(
                failsafe=False,
                reason="bootstrap",
                elapsed_s=0.0,
                jitter_s=0.0,
                missed_heartbeats=0,
            )

        event = self._evaluate_gap(now_s - self._last_ping_s)
        self._last_ping_s = now_s
        if not event.failsafe and event.missed_heartbeats == 0:
            return WatchdogEvent(
                failsafe=False,
                reason="ok_ping",
                elapsed_s=event.elapsed_s,
                jitter_s=event.jitter_s,
                missed_heartbeats=0,
            )
        return event

    def check(self, now_s: float) -> WatchdogEvent:
        if self._last_ping_s is None:
            return WatchdogEvent(
                failsafe=False,
                reason="uninitialized",
                elapsed_s=0.0,
                jitter_s=0.0,
                missed_heartbeats=0,
            )
        return self._evaluate_gap(now_s - self._last_ping_s)

    def _evaluate_gap(self, elapsed_s: float) -> WatchdogEvent:
        lower = max(0.0, self.expected_interval_s - self.allowed_jitter_s)
        upper = self.expected_interval_s + self.allowed_jitter_s
        if elapsed_s < lower:
            return WatchdogEvent(
                failsafe=False,
                reason="jitter_early",
                elapsed_s=elapsed_s,
                jitter_s=lower - elapsed_s,
                missed_heartbeats=0,
            )
        if elapsed_s <= upper:
            return WatchdogEvent(
                failsafe=False,
                reason="ok",
                elapsed_s=elapsed_s,
                jitter_s=0.0,
                missed_heartbeats=0,
            )

        missed = int((elapsed_s - upper) // self.expected_interval_s) + 1
        return WatchdogEvent(
            failsafe=missed >= self.miss_limit,
            reason="heartbeat_timeout" if missed >= self.miss_limit else "heartbeat_missed",
            elapsed_s=elapsed_s,
            jitter_s=elapsed_s - upper,
            missed_heartbeats=missed,
        )
