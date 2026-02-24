from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(slots=True)
class FinRLEnvConfig:
    symbols: list[str]
    lookback: int = 30
    initial_cash: float = 100_000.0


class FinRLEnvAdapter:
    """Minimal FinRL-compatible environment wrapper used by LangGraph cycles."""

    def __init__(self, cfg: FinRLEnvConfig) -> None:
        self.cfg = cfg
        self.cash = cfg.initial_cash
        self.positions = {symbol: 0.0 for symbol in cfg.symbols}
        self._step = 0

    @property
    def observation_space(self) -> tuple[int, ...]:
        return (self.cfg.lookback, len(self.cfg.symbols), 5)

    @property
    def action_space(self) -> int:
        return len(self.cfg.symbols) * 3

    def reset(self) -> np.ndarray:
        self.cash = self.cfg.initial_cash
        self.positions = {symbol: 0.0 for symbol in self.cfg.symbols}
        self._step = 0
        return np.zeros(self.observation_space, dtype=np.float32)

    def step(self, action: int) -> tuple[np.ndarray, float, bool, dict[str, object]]:
        self._step += 1
        reward = float(np.random.normal(0.0, 0.01))
        done = self._step >= 512
        obs = np.random.normal(size=self.observation_space).astype(np.float32)
        info = {"step": self._step, "cash": self.cash, "positions": self.positions}
        return obs, reward, done, info
