from __future__ import annotations

import numpy as np

from legionforge.printer.gpr_bed_mesh import GPRBedMeshModel, ProbePoint


def _surface_height(x: float, y: float) -> float:
    # Smooth synthetic bed surface with low curvature.
    return 0.02 * np.sin(x / 45.0) + 0.015 * np.cos(y / 60.0) + 0.001 * (x - y) / 225.0


def test_probe_selection_is_seed_deterministic() -> None:
    model = GPRBedMeshModel()
    a = model.select_probe_locations(probe_count=10, seed=42)
    b = model.select_probe_locations(probe_count=10, seed=42)
    c = model.select_probe_locations(probe_count=10, seed=43)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)


def test_predictions_include_confidence_bands() -> None:
    model = GPRBedMeshModel()
    probes_xy = model.select_probe_locations(probe_count=10, seed=7)
    probes = [ProbePoint(x=float(x), y=float(y), z=float(_surface_height(x, y))) for x, y in probes_xy]

    model.fit(probes)
    pred = model.predict_full_mesh()

    assert len(pred) == model.config.grid_x_points * model.config.grid_y_points
    assert all(p.stddev_z >= 0.0 for p in pred)
    assert all(p.lower <= p.mean_z <= p.upper for p in pred)


def test_gpr_recovers_observed_points_tightly() -> None:
    model = GPRBedMeshModel()
    probes_xy = model.select_probe_locations(probe_count=10, seed=11)
    probes = [ProbePoint(x=float(x), y=float(y), z=float(_surface_height(x, y))) for x, y in probes_xy]

    model.fit(probes)
    q = np.array([(p.x, p.y) for p in probes], dtype=float)
    pred = model.predict(q)

    max_abs_err = max(abs(p.mean_z - z.z) for p, z in zip(pred, probes, strict=True))
    # Near-interpolation behavior at observed points with tiny noise.
    assert max_abs_err < 1e-3


def test_three_sigma_coverage_for_heldout_points() -> None:
    model = GPRBedMeshModel()
    grid = model.grid_points()

    # deterministically choose 10 probes and use the remainder as held-out set.
    probe_xy = model.select_probe_locations(probe_count=10, seed=99)
    probe_set = {(float(x), float(y)) for x, y in probe_xy}

    probes: list[ProbePoint] = []
    heldout: list[ProbePoint] = []
    for x, y in grid:
        z = float(_surface_height(float(x), float(y)))
        point = ProbePoint(x=float(x), y=float(y), z=z)
        if (float(x), float(y)) in probe_set:
            probes.append(point)
        else:
            heldout.append(point)

    model.fit(probes)
    coverage = model.confidence_coverage(heldout)
    assert coverage >= 0.9
