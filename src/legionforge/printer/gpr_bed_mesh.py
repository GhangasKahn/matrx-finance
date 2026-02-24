from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import numpy as np


@dataclass(slots=True, frozen=True)
class ProbePoint:
    x: float
    y: float
    z: float


@dataclass(slots=True, frozen=True)
class GPRConfig:
    x_min: float = 0.0
    x_max: float = 225.0
    y_min: float = 0.0
    y_max: float = 225.0
    grid_x_points: int = 10
    grid_y_points: int = 10
    length_scale_x: float = 35.0
    length_scale_y: float = 35.0
    signal_variance: float = 0.05
    noise_variance: float = 1e-6
    jitter: float = 1e-9
    confidence_sigma: float = 3.0


@dataclass(slots=True, frozen=True)
class GPRPrediction:
    x: float
    y: float
    mean_z: float
    stddev_z: float
    lower: float
    upper: float
    observed: bool


class GPRBedMeshModel:
    """
    Deterministic Gaussian Process bed topology estimator.

    Kernel:
        k(x, x') = sigma^2 * exp(-0.5 * [((dx/lx)^2 + (dy/ly)^2)])
    """

    def __init__(self, config: GPRConfig | None = None) -> None:
        self.config = config or GPRConfig()
        self._validate_config()
        self._x_train: np.ndarray | None = None
        self._y_train: np.ndarray | None = None
        self._chol: np.ndarray | None = None
        self._alpha: np.ndarray | None = None
        self._observed_lookup: dict[tuple[float, float], float] = {}

    def _validate_config(self) -> None:
        cfg = self.config
        if cfg.x_max <= cfg.x_min or cfg.y_max <= cfg.y_min:
            raise ValueError("invalid bed bounds: max must be greater than min")
        if cfg.grid_x_points < 2 or cfg.grid_y_points < 2:
            raise ValueError("grid resolution must be at least 2x2")
        if cfg.length_scale_x <= 0.0 or cfg.length_scale_y <= 0.0:
            raise ValueError("length scales must be positive")
        if cfg.signal_variance <= 0.0:
            raise ValueError("signal_variance must be positive")
        if cfg.noise_variance < 0.0 or cfg.jitter <= 0.0:
            raise ValueError("noise_variance/jitter out of range")
        if cfg.confidence_sigma <= 0.0:
            raise ValueError("confidence_sigma must be positive")

    def grid_points(self) -> np.ndarray:
        xs = np.linspace(self.config.x_min, self.config.x_max, self.config.grid_x_points)
        ys = np.linspace(self.config.y_min, self.config.y_max, self.config.grid_y_points)
        xx, yy = np.meshgrid(xs, ys, indexing="xy")
        return np.column_stack((xx.ravel(), yy.ravel()))

    def select_probe_locations(self, probe_count: int = 10, seed: int = 1337) -> np.ndarray:
        points = self.grid_points()
        if probe_count <= 0:
            raise ValueError("probe_count must be > 0")
        if probe_count > len(points):
            raise ValueError("probe_count exceeds available grid points")
        rng = np.random.RandomState(seed)
        chosen = rng.choice(len(points), size=probe_count, replace=False)
        chosen.sort()
        return points[chosen]

    def fit(self, probes: Iterable[ProbePoint]) -> None:
        data = np.array([(p.x, p.y, p.z) for p in probes], dtype=float)
        if data.ndim != 2 or data.shape[0] < 2 or data.shape[1] != 3:
            raise ValueError("at least two ProbePoint values are required")

        x_train = data[:, 0:2]
        y_train = data[:, 2]

        k_train = self._kernel(x_train, x_train)
        diag = np.diag_indices_from(k_train)
        k_train[diag] += self.config.noise_variance + self.config.jitter

        chol = np.linalg.cholesky(k_train)
        alpha = np.linalg.solve(chol.T, np.linalg.solve(chol, y_train))

        self._x_train = x_train
        self._y_train = y_train
        self._chol = chol
        self._alpha = alpha
        self._observed_lookup = {
            (round(float(row[0]), 6), round(float(row[1]), 6)): float(z)
            for row, z in zip(x_train, y_train, strict=True)
        }

    def predict(
        self,
        query_xy: np.ndarray,
        confidence_sigma: float | None = None,
    ) -> list[GPRPrediction]:
        if self._x_train is None or self._chol is None or self._alpha is None:
            raise RuntimeError("model is not fit")
        q = np.asarray(query_xy, dtype=float)
        if q.ndim != 2 or q.shape[1] != 2:
            raise ValueError("query_xy must have shape (n, 2)")

        sigma = confidence_sigma if confidence_sigma is not None else self.config.confidence_sigma
        if sigma <= 0.0:
            raise ValueError("confidence_sigma must be positive")

        k_star = self._kernel(self._x_train, q)
        mean = k_star.T @ self._alpha

        v = np.linalg.solve(self._chol, k_star)
        prior_diag = np.diag(self._kernel(q, q))
        var = np.maximum(prior_diag - np.sum(v * v, axis=0), 0.0)
        std = np.sqrt(var)

        out: list[GPRPrediction] = []
        for idx in range(len(q)):
            x = float(q[idx, 0])
            y = float(q[idx, 1])
            m = float(mean[idx])
            s = float(std[idx])
            key = (round(x, 6), round(y, 6))
            observed = key in self._observed_lookup
            out.append(
                GPRPrediction(
                    x=x,
                    y=y,
                    mean_z=m,
                    stddev_z=s,
                    lower=m - sigma * s,
                    upper=m + sigma * s,
                    observed=observed,
                )
            )
        return out

    def predict_full_mesh(self, confidence_sigma: float | None = None) -> list[GPRPrediction]:
        return self.predict(self.grid_points(), confidence_sigma=confidence_sigma)

    def confidence_coverage(
        self,
        heldout: Iterable[ProbePoint],
        confidence_sigma: float | None = None,
    ) -> float:
        held = [p for p in heldout]
        if not held:
            raise ValueError("heldout points are required")
        q = np.array([(p.x, p.y) for p in held], dtype=float)
        preds = self.predict(q, confidence_sigma=confidence_sigma)
        inside = 0
        for p, truth in zip(preds, held, strict=True):
            if p.lower <= truth.z <= p.upper:
                inside += 1
        return inside / len(held)

    def _kernel(self, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        lx = self.config.length_scale_x
        ly = self.config.length_scale_y
        sig2 = self.config.signal_variance
        dx = (a[:, None, 0] - b[None, :, 0]) / lx
        dy = (a[:, None, 1] - b[None, :, 1]) / ly
        sq_dist = dx * dx + dy * dy
        return sig2 * np.exp(-0.5 * sq_dist)
