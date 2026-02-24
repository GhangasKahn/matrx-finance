from __future__ import annotations

from fastapi.testclient import TestClient

from legionforge.dashboard import api as dashboard_api


def _client() -> TestClient:
    dashboard_api.settings.attestation_required = False
    return TestClient(dashboard_api.app)


def test_optimize_profile_endpoint_returns_physics_profile() -> None:
    client = _client()
    payload = {
        "material": "PLA",
        "nozzle_temp_c": 215.0,
        "bed_temp_c": 60.0,
        "ambient_temp_c": 25.0,
        "humidity_rh": 35.0,
        "layer_height_mm": 0.2,
        "nozzle_diameter_mm": 0.4,
        "line_width_mm": 0.44,
        "z_height_mm": 8.0,
        "target": "balanced",
        "machine_max_velocity_mm_s": 500.0,
        "machine_max_accel_mm_s2": 12000.0,
        "machine_max_volumetric_flow_mm3_s": 26.0,
        "z_max_mm": 225.0,
        "estimated_print_mass_at_z_max_kg": 0.35,
    }
    res = client.post("/optimize/profile", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["material"] == "PLA"
    assert data["target"] == "balanced"
    assert data["print_speed_mm_s"] > 0.0
    assert data["input_shaper_freq_y_hz"] > 0.0
    assert data["set_input_shaper_cmd"].startswith("SET_INPUT_SHAPER")
    assert data["set_flow_cmd"].startswith("M221 S")
    assert data["set_z_offset_cmd"].startswith("SET_GCODE_OFFSET")


def test_optimize_bed_mesh_endpoint_sparse_and_full_prediction() -> None:
    client = _client()
    base_payload = {
        "probe_count": 10,
        "seed": 1337,
        "confidence_sigma": 3.0,
        "x_min": 0.0,
        "x_max": 225.0,
        "y_min": 0.0,
        "y_max": 225.0,
        "grid_x_points": 10,
        "grid_y_points": 10,
        "length_scale_x": 35.0,
        "length_scale_y": 35.0,
        "signal_variance": 0.05,
        "noise_variance": 1e-6,
        "measured_probes": [],
    }
    sparse = client.post("/optimize/bed_mesh_gpr", json=base_payload)
    assert sparse.status_code == 200
    sparse_data = sparse.json()
    assert len(sparse_data["planned_probe_points"]) == 10

    measured = [
        {
            "x": row["x"],
            "y": row["y"],
            "z": 0.0008 * row["x"] + 0.0011 * row["y"] - 0.02,
        }
        for row in sparse_data["planned_probe_points"]
    ]
    full_payload = dict(base_payload)
    full_payload["measured_probes"] = measured
    full = client.post("/optimize/bed_mesh_gpr", json=full_payload)
    assert full.status_code == 200
    full_data = full.json()
    assert len(full_data["mesh_predictions"]) == 100
    assert full_data["predicted_fraction"] == 0.9


def test_optimize_profile_apply_endpoint_pushes_commands(monkeypatch) -> None:
    sent: list[str] = []

    class FakeMoonrakerClient:
        def __init__(self, host: str, port: int, timeout_s: float = 6.0) -> None:
            assert host == "127.0.0.1"
            assert port == 7125
            assert timeout_s > 0.0

        def send_gcode(self, command: str) -> dict[str, object]:
            sent.append(command)
            return {"result": "ok"}

    monkeypatch.setattr(dashboard_api, "MoonrakerClient", FakeMoonrakerClient)

    client = _client()
    payload = {
        "material": "PLA",
        "nozzle_temp_c": 215.0,
        "bed_temp_c": 60.0,
        "ambient_temp_c": 25.0,
        "humidity_rh": 35.0,
        "layer_height_mm": 0.2,
        "nozzle_diameter_mm": 0.4,
        "line_width_mm": 0.44,
        "z_height_mm": 8.0,
        "target": "balanced",
        "machine_max_velocity_mm_s": 500.0,
        "machine_max_accel_mm_s2": 12000.0,
        "machine_max_volumetric_flow_mm3_s": 26.0,
        "z_max_mm": 225.0,
        "estimated_print_mass_at_z_max_kg": 0.35,
        "moonraker_host": "127.0.0.1",
        "moonraker_port": 7125,
        "timeout_s": 6.0,
        "min_quality_score": 65.0,
        "strict_apply": False,
    }
    res = client.post("/optimize/profile/apply", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["apply"]["status"] == "ok"
    assert data["apply"]["error_count"] == 0
    assert data["apply"]["applied_commands"] == len(data["commands"])
    assert len(sent) == len(data["commands"])
    assert any(cmd.startswith("SET_INPUT_SHAPER") for cmd in sent)


def test_optimize_profile_apply_endpoint_partial_on_command_error(monkeypatch) -> None:
    class FakeMoonrakerClient:
        def __init__(self, host: str, port: int, timeout_s: float = 6.0) -> None:
            _ = (host, port, timeout_s)

        def send_gcode(self, command: str) -> dict[str, object]:
            if command.startswith("SET_INPUT_SHAPER"):
                raise RuntimeError("simulated shaper write error")
            return {"result": "ok"}

    monkeypatch.setattr(dashboard_api, "MoonrakerClient", FakeMoonrakerClient)
    client = _client()
    payload = {
        "material": "PLA",
        "nozzle_temp_c": 215.0,
        "bed_temp_c": 60.0,
        "ambient_temp_c": 25.0,
        "humidity_rh": 35.0,
        "layer_height_mm": 0.2,
        "nozzle_diameter_mm": 0.4,
        "line_width_mm": 0.44,
        "z_height_mm": 8.0,
        "target": "balanced",
        "machine_max_velocity_mm_s": 500.0,
        "machine_max_accel_mm_s2": 12000.0,
        "machine_max_volumetric_flow_mm3_s": 26.0,
        "z_max_mm": 225.0,
        "estimated_print_mass_at_z_max_kg": 0.35,
        "moonraker_host": "127.0.0.1",
        "moonraker_port": 7125,
        "timeout_s": 6.0,
        "min_quality_score": 65.0,
        "strict_apply": False,
    }
    res = client.post("/optimize/profile/apply", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["apply"]["status"] == "partial"
    assert data["apply"]["error_count"] == 1


def _screen_payload() -> dict[str, object]:
    return {
        "material": "PLA",
        "nozzle_temp_c": 215.0,
        "bed_temp_c": 60.0,
        "ambient_temp_c": 25.0,
        "humidity_rh": 35.0,
        "layer_height_mm": 0.2,
        "nozzle_diameter_mm": 0.4,
        "line_width_mm": 0.44,
        "z_height_mm": 0.24,
        "progress_pct": 2.0,
        "target": "balanced",
        "machine_max_velocity_mm_s": 500.0,
        "machine_max_accel_mm_s2": 12000.0,
        "machine_max_volumetric_flow_mm3_s": 26.0,
        "z_max_mm": 225.0,
        "estimated_print_mass_at_z_max_kg": 0.35,
    }


def test_screen_feature_catalog_endpoint() -> None:
    client = _client()
    res = client.get("/screen/feature_catalog")
    assert res.status_code == 200
    data = res.json()
    assert data["stack_name"] == "OmniForge Display Stack"
    assert len(data["modules"]) >= 4

    panel = client.get("/screen/panel_bindings")
    assert panel.status_code == 200
    panel_data = panel.json()
    assert panel_data["model"] == "Neptune4Pro"
    assert len(panel_data["bindings"]) >= 8


def test_screen_cockpit_and_recommendations_endpoints() -> None:
    client = _client()
    cockpit = client.post("/screen/cockpit_state", json=_screen_payload())
    assert cockpit.status_code == 200
    cockpit_data = cockpit.json()
    assert "scores" in cockpit_data
    assert cockpit_data["profile"]["set_input_shaper_cmd"].startswith("SET_INPUT_SHAPER")

    recommendations = client.post("/screen/recommend_actions", json=_screen_payload())
    assert recommendations.status_code == 200
    actions = recommendations.json()["actions"]
    assert len(actions) > 0
    assert any(item["action_id"] == "sync_profile_now" for item in actions)


def test_screen_execute_action_endpoint_and_manual_tune(monkeypatch) -> None:
    class FakeDisplayControl:
        def __init__(self) -> None:
            self.tune_calls = 0

        def execute_commands(
            self,
            *,
            commands: list[str],
            action_id: str,
            source: str,
            moonraker_host: str,
            moonraker_port: int,
            timeout_s: float,
            strict_apply: bool,
        ) -> dict[str, object]:
            _ = (source, moonraker_host, moonraker_port, timeout_s, strict_apply)
            return {
                "action_id": action_id,
                "commands": commands,
                "apply": {
                    "status": "ok",
                    "applied_commands": len(commands),
                    "error_count": 0,
                    "errors": [],
                },
            }

        def build_manual_tune_commands(self, tune) -> list[str]:
            self.tune_calls += 1
            _ = tune
            return ["M220 S95.00", "AETHER_STATUS"]

        def action_history(self, limit: int = 50) -> list[dict[str, object]]:
            _ = limit
            return [
                {
                    "action_id": "manual_tune",
                    "status": "ok",
                    "command_count": 2,
                    "error_count": 0,
                    "commands": ("M220 S95.00", "AETHER_STATUS"),
                    "source": "screen_manual_tune",
                    "ts_utc": "2026-02-24T00:00:00Z",
                }
            ]

    fake = FakeDisplayControl()
    monkeypatch.setattr(dashboard_api, "display_control", fake)

    client = _client()
    exec_payload = dict(_screen_payload())
    exec_payload.update(
        {
            "action_id": "sync_profile_now",
            "moonraker_host": "127.0.0.1",
            "moonraker_port": 7125,
            "timeout_s": 6.0,
            "strict_apply": False,
        }
    )
    exec_res = client.post("/screen/execute_action", json=exec_payload)
    assert exec_res.status_code == 200
    exec_data = exec_res.json()
    assert exec_data["action_id"] == "sync_profile_now"
    assert exec_data["apply"]["status"] == "ok"

    tune_payload = {
        "moonraker_host": "127.0.0.1",
        "moonraker_port": 7125,
        "timeout_s": 6.0,
        "strict_apply": False,
        "speed_percent": 95.0,
    }
    tune_res = client.post("/screen/manual_tune", json=tune_payload)
    assert tune_res.status_code == 200
    tune_data = tune_res.json()
    assert tune_data["action_id"] == "manual_tune"
    assert fake.tune_calls == 1

    history_res = client.get("/screen/action_history?limit=10")
    assert history_res.status_code == 200
    history_data = history_res.json()
    assert len(history_data["history"]) == 1
