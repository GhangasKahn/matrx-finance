from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(slots=True)
class TimeGANSyntheticConfig:
    rows: int = 10_000
    seed: int = 17


class TimeGANSyntheticGenerator:
    """Deterministic synthetic OHLCV stream approximating TimeGAN outputs."""

    def __init__(self, cfg: TimeGANSyntheticConfig) -> None:
        self.cfg = cfg

    def generate(self) -> pd.DataFrame:
        rng = np.random.default_rng(self.cfg.seed)
        returns = rng.normal(0.0002, 0.01, self.cfg.rows)
        close = 100 * np.exp(np.cumsum(returns))
        high = close * (1 + rng.uniform(0.0, 0.01, self.cfg.rows))
        low = close * (1 - rng.uniform(0.0, 0.01, self.cfg.rows))
        open_ = close * (1 + rng.normal(0.0, 0.002, self.cfg.rows))
        volume = rng.lognormal(12, 0.5, self.cfg.rows)
        return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": volume})
