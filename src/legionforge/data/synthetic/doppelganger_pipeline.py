from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(slots=True)
class DoppelGANgerConfig:
    rows: int = 10_000
    seed: int = 23


class DoppelGANgerGenerator:
    """Synthetic limit-order-book style panel for self-play stress tests."""

    def __init__(self, cfg: DoppelGANgerConfig) -> None:
        self.cfg = cfg

    def generate_lob(self) -> pd.DataFrame:
        rng = np.random.default_rng(self.cfg.seed)
        mid = 100 + np.cumsum(rng.normal(0.0, 0.03, self.cfg.rows))
        spread = np.clip(rng.normal(0.02, 0.01, self.cfg.rows), 0.005, 0.08)
        bid = mid - spread / 2
        ask = mid + spread / 2
        imbalance = rng.uniform(-1, 1, self.cfg.rows)
        return pd.DataFrame(
            {
                "bid": bid,
                "ask": ask,
                "mid": mid,
                "spread": spread,
                "imbalance": imbalance,
            }
        )
