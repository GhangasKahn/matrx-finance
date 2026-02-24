from __future__ import annotations

r"""
  _    ___ ___ _ ___  ___  _  _  ___ ___ ___
 | |  | __/ __| |_ _|/ _ \| \| |/ __| __/ __|
 | |__| _| (_ | || || (_) | .` | (_ | _|\__ \
 |____|___\___|_|___|\___/|_|\_|\___|___|___/
"""

import json
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, WebSocket
from pydantic import BaseModel, Field

from legionforge.config import get_settings
from legionforge.dashboard.telemetry import load_redacted_telemetry
from legionforge.dashboard.screen_stack import CockpitRequest, OmniForgeScreenStack
from legionforge.display.control_plane import DisplayControlPlane, ManualTuneEnvelope
from legionforge.display.panel_profile import Neptune4ProPanelProfile
from legionforge.printer.first_layer_vision import FirstLayerVisionAnalyzer, FirstLayerVisionConfig
from legionforge.printer.gpr_bed_mesh import GPRBedMeshModel, GPRConfig, ProbePoint
from legionforge.printer.omniforge_optimizer import (
    MachineLimits,
    OmniForgePhysicsOptimizer,
    OptimizationInput,
)
from legionforge.printer.production_certification import ZeroTrustProductionCertifier
from legionforge.printer.runtime_stack_daemon import MoonrakerClient
from legionforge.printer.telemetry_daemon import KlippyTelemetryParser
from legionforge.security.attestation import (
    AttestationBundle,
    AttestationVerifier,
    decode_measurement_policy,
    parse_attestation,
)
from legionforge.security.anti_rogue import CapabilityGate

settings = get_settings()
app = FastAPI(title="LegionForge Attested Telemetry API")

allowed_platforms = {
    item.strip().lower()
    for item in settings.attestation_allowed_platforms.split(",")
    if item.strip()
}
verifier = AttestationVerifier(
    shared_key=settings.telemetry_key,
    allowed_platforms=allowed_platforms,
    allowed_measurements=decode_measurement_policy(settings.attestation_measurements_json),
)
capability_gate = CapabilityGate()
telemetry_path = Path("artifacts/hud/telemetry.json")
daily_update_path = Path("artifacts/v6/daily_update.json")
obsidian_manifest_path = Path("artifacts/v6/obsidian_manifest.json")
daily_update_path_v61 = Path("artifacts/v61/daily_update.json")
obsidian_manifest_path_v61 = Path("artifacts/v61/obsidian_manifest.json")
daily_update_path_v61_1 = Path("artifacts/v61_1/daily_update.json")
obsidian_manifest_path_v61_1 = Path("artifacts/v61_1/obsidian_manifest.json")
optimizer = OmniForgePhysicsOptimizer()
screen_stack = OmniForgeScreenStack(optimizer=optimizer)
display_control = DisplayControlPlane()
panel_profile = Neptune4ProPanelProfile()
certifier = ZeroTrustProductionCertifier()
klippy_parser = KlippyTelemetryParser()

DEFAULT_KLIPPY_LOG_PATHS = (
    Path("/home/mks/printer_data/logs/klippy.log"),
    Path("/home/mks/klippy.log"),
    Path("logs/klippy.log"),
)


class OptimizeProfileRequest(BaseModel):
    material: str = Field(min_length=2, max_length=16)
    nozzle_temp_c: float = Field(gt=0.0, lt=400.0)
    bed_temp_c: float = Field(gt=0.0, lt=150.0)
    ambient_temp_c: float = Field(gt=-40.0, lt=80.0)
    humidity_rh: float = Field(ge=0.0, le=100.0)
    layer_height_mm: float = Field(gt=0.01, lt=1.0)
    nozzle_diameter_mm: float = Field(default=0.4, gt=0.1, lt=1.5)
    line_width_mm: float | None = Field(default=None, gt=0.1, lt=2.0)
    z_height_mm: float = Field(default=0.0, ge=0.0, lt=500.0)
    target: str = Field(default="balanced", min_length=4, max_length=16)
    machine_max_velocity_mm_s: float = Field(default=500.0, gt=10.0, lt=1200.0)
    machine_max_accel_mm_s2: float = Field(default=12000.0, gt=100.0, lt=100000.0)
    machine_max_volumetric_flow_mm3_s: float = Field(default=26.0, gt=1.0, lt=100.0)
    z_max_mm: float = Field(default=225.0, gt=50.0, lt=800.0)
    estimated_print_mass_at_z_max_kg: float = Field(default=0.35, ge=0.0, lt=5.0)


class GPRProbe(BaseModel):
    x: float
    y: float
    z: float


class OptimizeBedMeshRequest(BaseModel):
    probe_count: int = Field(default=10, ge=2, le=100)
    seed: int = Field(default=1337, ge=0, le=1_000_000_000)
    confidence_sigma: float = Field(default=3.0, gt=0.0, le=6.0)
    x_min: float = Field(default=0.0)
    x_max: float = Field(default=225.0)
    y_min: float = Field(default=0.0)
    y_max: float = Field(default=225.0)
    grid_x_points: int = Field(default=10, ge=2, le=100)
    grid_y_points: int = Field(default=10, ge=2, le=100)
    length_scale_x: float = Field(default=35.0, gt=0.01)
    length_scale_y: float = Field(default=35.0, gt=0.01)
    signal_variance: float = Field(default=0.05, gt=0.0)
    noise_variance: float = Field(default=1e-6, ge=0.0)
    measured_probes: list[GPRProbe] = Field(default_factory=list)


class OptimizeProfileApplyRequest(OptimizeProfileRequest):
    moonraker_host: str = Field(default="127.0.0.1", min_length=1, max_length=255)
    moonraker_port: int = Field(default=7125, ge=1, le=65535)
    timeout_s: float = Field(default=6.0, gt=0.1, lt=60.0)
    min_quality_score: float = Field(default=65.0, ge=0.0, le=100.0)
    strict_apply: bool = Field(default=False)


class ScreenCockpitRequest(OptimizeProfileRequest):
    progress_pct: float = Field(default=0.0, ge=0.0, le=100.0)


class ScreenExecuteActionRequest(ScreenCockpitRequest):
    action_id: str = Field(min_length=3, max_length=64)
    moonraker_host: str = Field(default="127.0.0.1", min_length=1, max_length=255)
    moonraker_port: int = Field(default=7125, ge=1, le=65535)
    timeout_s: float = Field(default=6.0, gt=0.1, lt=60.0)
    strict_apply: bool = Field(default=False)


class ScreenManualTuneRequest(BaseModel):
    moonraker_host: str = Field(default="127.0.0.1", min_length=1, max_length=255)
    moonraker_port: int = Field(default=7125, ge=1, le=65535)
    timeout_s: float = Field(default=6.0, gt=0.1, lt=60.0)
    strict_apply: bool = Field(default=False)
    speed_percent: float | None = Field(default=None, ge=10.0, le=300.0)
    flow_percent: float | None = Field(default=None, ge=50.0, le=200.0)
    fan_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    nozzle_target_c: float | None = Field(default=None, ge=0.0, le=350.0)
    bed_target_c: float | None = Field(default=None, ge=0.0, le=130.0)
    z_offset_delta_mm: float | None = Field(default=None, ge=-1.0, le=1.0)
    velocity_limit_mm_s: float | None = Field(default=None, ge=10.0, le=1200.0)
    accel_limit_mm_s2: float | None = Field(default=None, ge=100.0, le=100000.0)
    include_outer_bed: bool = Field(default=False)


class ScreenProgramRunRequest(BaseModel):
    program_id: str = Field(min_length=3, max_length=64)
    moonraker_host: str = Field(default="127.0.0.1", min_length=1, max_length=255)
    moonraker_port: int = Field(default=7125, ge=1, le=65535)
    timeout_s: float = Field(default=6.0, gt=0.1, lt=60.0)
    strict_apply: bool = Field(default=False)
    bed_temp_c: float | None = Field(default=None, ge=20.0, le=130.0)
    nozzle_temp_c: float | None = Field(default=None, ge=150.0, le=340.0)


class TelemetryRow(BaseModel):
    heater: str | None = Field(default=None, min_length=1, max_length=64)
    temp_c: float | None = None
    target_c: float | None = None
    mcu_task_stddev: float | None = None
    stepper: str | None = Field(default=None, min_length=1, max_length=64)
    stepper_current: float | None = None


class OptimizeProductionCertifyRequest(OptimizeProfileRequest):
    probe_count: int = Field(default=10, ge=2, le=100)
    seed: int = Field(default=1337, ge=0, le=1_000_000_000)
    confidence_sigma: float = Field(default=3.0, gt=0.0, le=6.0)
    x_min: float = Field(default=0.0)
    x_max: float = Field(default=225.0)
    y_min: float = Field(default=0.0)
    y_max: float = Field(default=225.0)
    grid_x_points: int = Field(default=10, ge=2, le=100)
    grid_y_points: int = Field(default=10, ge=2, le=100)
    length_scale_x: float = Field(default=35.0, gt=0.01)
    length_scale_y: float = Field(default=35.0, gt=0.01)
    signal_variance: float = Field(default=0.05, gt=0.0)
    noise_variance: float = Field(default=1e-6, ge=0.0)
    measured_probes: list[GPRProbe] = Field(default_factory=list)
    heldout_probes: list[GPRProbe] = Field(default_factory=list)
    telemetry_rows: list[TelemetryRow] = Field(default_factory=list)
    telemetry_log_path: str | None = Field(default=None, min_length=1, max_length=1024)
    telemetry_tail_lines: int = Field(default=2500, ge=100, le=50000)
    telemetry_tail_bytes: int = Field(default=5_000_000, ge=100_000, le=50_000_000)
    first_layer_success_rate: float | None = Field(default=None, ge=0.0, le=100.0)
    dimensional_error_mm: float | None = Field(default=None, ge=0.0, le=1.0)


class VisionFirstLayerAnalyzeRequest(BaseModel):
    image_base64: str | None = Field(default=None, min_length=64, max_length=20_000_000)
    image_path: str | None = Field(default=None, min_length=1, max_length=1024)
    pixel_to_mm: float = Field(default=0.020, gt=0.0001, lt=1.0)
    target_line_width_mm: float = Field(default=0.440, gt=0.05, lt=3.0)
    canny_low: int = Field(default=60, ge=1, le=1000)
    canny_high: int = Field(default=150, ge=1, le=1000)
    require_cv: bool = Field(default=False)


class VisionFirstLayerApplyRequest(VisionFirstLayerAnalyzeRequest):
    moonraker_host: str = Field(default="127.0.0.1", min_length=1, max_length=255)
    moonraker_port: int = Field(default=7125, ge=1, le=65535)
    timeout_s: float = Field(default=6.0, gt=0.1, lt=60.0)
    strict_apply: bool = Field(default=False)


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


def _build_opt_input(request: OptimizeProfileRequest) -> OptimizationInput:
    return OptimizationInput(
        material=request.material,
        nozzle_temp_c=request.nozzle_temp_c,
        bed_temp_c=request.bed_temp_c,
        ambient_temp_c=request.ambient_temp_c,
        humidity_rh=request.humidity_rh,
        layer_height_mm=request.layer_height_mm,
        nozzle_diameter_mm=request.nozzle_diameter_mm,
        line_width_mm=request.line_width_mm,
        z_height_mm=request.z_height_mm,
        target=request.target.strip().lower(),
    )


def _build_limits(request: OptimizeProfileRequest, scale: float = 1.0) -> MachineLimits:
    return MachineLimits(
        max_velocity_mm_s=request.machine_max_velocity_mm_s * scale,
        max_accel_mm_s2=request.machine_max_accel_mm_s2 * scale,
        max_volumetric_flow_mm3_s=request.machine_max_volumetric_flow_mm3_s * scale,
        z_max_mm=request.z_max_mm,
        estimated_print_mass_at_z_max_kg=request.estimated_print_mass_at_z_max_kg,
    )


def _optimize_profile_dict(
    request: OptimizeProfileRequest,
    scale: float = 1.0,
) -> dict[str, object]:
    profile = optimizer.optimize(
        _build_opt_input(request),
        limits=_build_limits(request, scale=scale),
    )
    return asdict(profile)


def _quality_gated_profile(
    request: OptimizeProfileRequest,
    min_quality_score: float,
) -> tuple[dict[str, object], float]:
    scales = [1.0, 0.94, 0.88, 0.82, 0.76, 0.70, 0.64, 0.58]
    best_profile: dict[str, object] | None = None
    best_scale = 1.0
    for scale in scales:
        profile = _optimize_profile_dict(request, scale=scale)
        best_profile = profile
        best_scale = scale
        if float(profile["quality_score"]) >= min_quality_score:
            return profile, scale
    assert best_profile is not None
    return best_profile, best_scale


def _build_apply_commands(
    profile: dict[str, object],
    ambient_temp_c: float,
    humidity_rh: float,
    full_height_mass_kg: float,
) -> list[str]:
    fan_ratio = _clamp(float(profile["fan_speed_percent"]) / 100.0, 0.0, 1.0)
    fan_pwm = int(round(fan_ratio * 255.0))
    z_cmd = str(profile["set_z_offset_cmd"]).replace(" MOVE=1", " MOVE=0")
    return [
        f"SET_GCODE_VARIABLE MACRO=AETHER_STATE VARIABLE=ambient_rh VALUE={humidity_rh:.2f}",
        f"SET_GCODE_VARIABLE MACRO=AETHER_STATE VARIABLE=ambient_temp VALUE={ambient_temp_c:.2f}",
        f"OMNIFORGE_SHAPER_MASS MASS={full_height_mass_kg:.4f}",
        f"SET_VELOCITY_LIMIT VELOCITY={float(profile['print_speed_mm_s']):.3f} "
        f"ACCEL={float(profile['print_accel_mm_s2']):.3f}",
        str(profile["set_input_shaper_cmd"]),
        str(profile["set_flow_cmd"]),
        z_cmd,
        f"M106 S{fan_pwm}",
        "OMNIFORGE_SHAPER_STATUS",
        "AETHER_STATUS",
    ]


def _to_cockpit_request(request: ScreenCockpitRequest) -> CockpitRequest:
    return CockpitRequest(
        material=request.material,
        nozzle_temp_c=request.nozzle_temp_c,
        bed_temp_c=request.bed_temp_c,
        ambient_temp_c=request.ambient_temp_c,
        humidity_rh=request.humidity_rh,
        layer_height_mm=request.layer_height_mm,
        nozzle_diameter_mm=request.nozzle_diameter_mm,
        line_width_mm=request.line_width_mm,
        z_height_mm=request.z_height_mm,
        progress_pct=request.progress_pct,
        target=request.target.strip().lower(),
        machine_max_velocity_mm_s=request.machine_max_velocity_mm_s,
        machine_max_accel_mm_s2=request.machine_max_accel_mm_s2,
        machine_max_volumetric_flow_mm3_s=request.machine_max_volumetric_flow_mm3_s,
        z_max_mm=request.z_max_mm,
        estimated_print_mass_at_z_max_kg=request.estimated_print_mass_at_z_max_kg,
    )


def _build_screen_program_catalog() -> list[dict[str, object]]:
    return [
        {
            "program_id": "zt_audit_fast",
            "title": "Zero-Trust Audit",
            "description": "Validate shaper + thermal guardrails before tuning or print start",
            "commands_preview": ["OMNIFORGE_ZERO_TRUST_AUDIT"],
        },
        {
            "program_id": "calibrate_mesh_fast",
            "title": "Adaptive Mesh Calibrate",
            "description": "Run deterministic calibration suite without PID retune",
            "commands_preview": ["AETHER_CALIBRATE_SUITE BED={bed} HOTEND={hot} PID=0"],
        },
        {
            "program_id": "calibrate_pid_full",
            "title": "Full PID + Mesh",
            "description": "Execute full calibration suite including PID loops",
            "commands_preview": ["AETHER_CALIBRATE_SUITE BED={bed} HOTEND={hot} PID=1"],
        },
        {
            "program_id": "production_warmup",
            "title": "Production Warmup",
            "description": "Heat, assert, and enter deterministic production start state",
            "commands_preview": ["OMNIFORGE_PRODUCTION_START BED={bed} HOTEND={hot}"],
        },
        {
            "program_id": "production_shutdown",
            "title": "Production Shutdown",
            "description": "Safe park + heaters off end-state for cycle completion",
            "commands_preview": ["OMNIFORGE_PRODUCTION_END"],
        },
    ]


def _build_screen_program_commands(
    *,
    program_id: str,
    bed_temp_c: float | None,
    nozzle_temp_c: float | None,
) -> list[str]:
    bed = _clamp(float(bed_temp_c if bed_temp_c is not None else 60.0), 20.0, 130.0)
    hot = _clamp(float(nozzle_temp_c if nozzle_temp_c is not None else 220.0), 150.0, 340.0)
    program = program_id.strip().lower()

    if program == "zt_audit_fast":
        return ["OMNIFORGE_ZERO_TRUST_AUDIT", "OMNIFORGE_SHAPER_STATUS", "AETHER_STATUS"]
    if program == "calibrate_mesh_fast":
        return [f"AETHER_CALIBRATE_SUITE BED={bed:.1f} HOTEND={hot:.1f} PID=0"]
    if program == "calibrate_pid_full":
        return [f"AETHER_CALIBRATE_SUITE BED={bed:.1f} HOTEND={hot:.1f} PID=1"]
    if program == "production_warmup":
        return [f"OMNIFORGE_PRODUCTION_START BED={bed:.1f} HOTEND={hot:.1f}"]
    if program == "production_shutdown":
        return ["OMNIFORGE_PRODUCTION_END"]
    raise ValueError(f"unknown program_id: {program_id}")


def _tail_lines(path: Path, max_lines: int, max_bytes: int) -> list[str]:
    if max_lines <= 0 or max_bytes <= 0:
        return []
    with path.open("rb") as handle:
        handle.seek(0, 2)
        size = handle.tell()
        start = max(0, size - max_bytes)
        handle.seek(start, 0)
        raw = handle.read()
    if start > 0:
        new_line = raw.find(b"\n")
        if new_line >= 0:
            raw = raw[new_line + 1 :]
    text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    if len(lines) > max_lines:
        lines = lines[-max_lines:]
    return lines


def _parse_telemetry_rows_from_log(path: Path, max_lines: int, max_bytes: int) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for line in _tail_lines(path=path, max_lines=max_lines, max_bytes=max_bytes):
        sample = klippy_parser.parse_line(line)
        if sample is not None:
            rows.append(sample.as_payload())
    return rows


def _collect_telemetry_rows(
    request: OptimizeProductionCertifyRequest,
) -> tuple[list[dict[str, object]], str]:
    if request.telemetry_rows:
        return [row.model_dump(exclude_none=True) for row in request.telemetry_rows], "request.telemetry_rows"

    candidates: list[Path] = []
    if request.telemetry_log_path:
        candidates.append(Path(request.telemetry_log_path).expanduser())
    candidates.extend(DEFAULT_KLIPPY_LOG_PATHS)
    for path in candidates:
        if not path.exists() or not path.is_file():
            continue
        rows = _parse_telemetry_rows_from_log(
            path=path,
            max_lines=request.telemetry_tail_lines,
            max_bytes=request.telemetry_tail_bytes,
        )
        if rows:
            return rows, str(path)
    return [], "none"


def _mesh_coverage_from_probes(
    *,
    measured_probes: list[ProbePoint],
    heldout_probes: list[ProbePoint],
    confidence_sigma: float,
    config: GPRConfig,
) -> tuple[float, str]:
    if heldout_probes and len(measured_probes) >= 2:
        model = GPRBedMeshModel(config)
        model.fit(measured_probes)
        coverage = model.confidence_coverage(heldout_probes, confidence_sigma=confidence_sigma)
        return float(coverage), "explicit_holdout"

    if len(measured_probes) >= 6:
        auto_holdout = [probe for idx, probe in enumerate(measured_probes) if idx % 5 == 0]
        auto_train = [probe for idx, probe in enumerate(measured_probes) if idx % 5 != 0]
        if auto_holdout and len(auto_train) >= 2:
            model = GPRBedMeshModel(config)
            model.fit(auto_train)
            coverage = model.confidence_coverage(auto_holdout, confidence_sigma=confidence_sigma)
            return float(coverage), "auto_holdout"

    return 0.0, "unavailable"


def _validate_vision_edges(low: int, high: int) -> None:
    if high <= low:
        raise ValueError("canny_high must be greater than canny_low")


def _run_vision_analysis(request: VisionFirstLayerAnalyzeRequest):
    _validate_vision_edges(request.canny_low, request.canny_high)
    analyzer = FirstLayerVisionAnalyzer(
        FirstLayerVisionConfig(
            pixel_to_mm=request.pixel_to_mm,
            target_line_width_mm=request.target_line_width_mm,
            canny_low=request.canny_low,
            canny_high=request.canny_high,
        )
    )
    if request.image_base64:
        result = analyzer.analyze_base64(request.image_base64)
    elif request.image_path:
        result = analyzer.analyze_path(request.image_path)
    else:
        raise ValueError("either image_base64 or image_path is required")
    return result


def _verify_attestation(attestation_header: str | None) -> AttestationBundle:
    if not settings.attestation_required:
        return AttestationBundle(
            quote="dev",
            nonce="dev",
            timestamp="1970-01-01T00:00:00+00:00",
            platform="dev",
            measurement="dev",
            signature="dev",
            enclave_id=settings.enclave_id,
        )

    if not attestation_header:
        raise HTTPException(status_code=401, detail="missing attestation header")

    try:
        bundle = parse_attestation(attestation_header)
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=401, detail="invalid attestation payload") from exc

    if not verifier.verify(bundle):
        raise HTTPException(status_code=401, detail="attestation verification failed")

    return bundle


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "enclave": settings.enclave_id}


@app.get("/telemetry")
def telemetry(x_attestation: str | None = Header(default=None)) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")
    return load_redacted_telemetry(telemetry_path)


@app.get("/daily-update")
def daily_update(x_attestation: str | None = Header(default=None)) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")
    if daily_update_path_v61_1.exists():
        return json.loads(daily_update_path_v61_1.read_text(encoding="utf-8"))
    if daily_update_path_v61.exists():
        return json.loads(daily_update_path_v61.read_text(encoding="utf-8"))
    if daily_update_path.exists():
        return json.loads(daily_update_path.read_text(encoding="utf-8"))
    return {"status": "pending"}


@app.get("/obsidian-export-info")
def obsidian_export_info(x_attestation: str | None = Header(default=None)) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")
    if obsidian_manifest_path_v61_1.exists():
        return json.loads(obsidian_manifest_path_v61_1.read_text(encoding="utf-8"))
    if obsidian_manifest_path_v61.exists():
        return json.loads(obsidian_manifest_path_v61.read_text(encoding="utf-8"))
    if obsidian_manifest_path.exists():
        return json.loads(obsidian_manifest_path.read_text(encoding="utf-8"))
    return {"status": "pending"}


@app.post("/optimize/profile")
def optimize_profile(
    request: OptimizeProfileRequest,
    x_attestation: str | None = Header(default=None),
) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")

    try:
        profile = _optimize_profile_dict(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return profile


@app.post("/optimize/physics_audit")
def optimize_physics_audit(
    request: OptimizeProfileRequest,
    x_attestation: str | None = Header(default=None),
) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")

    try:
        profile = _optimize_profile_dict(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    cockpit_request = ScreenCockpitRequest(**request.model_dump(), progress_pct=0.0)
    try:
        cockpit_state = screen_stack.cockpit_state(_to_cockpit_request(cockpit_request))
        recommendations = screen_stack.recommend_actions(_to_cockpit_request(cockpit_request))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    limits = _build_limits(request)
    speed = float(profile["print_speed_mm_s"])
    accel = float(profile["print_accel_mm_s2"])
    vflow = float(profile["volumetric_flow_mm3_s"])
    line_width = request.line_width_mm or (request.nozzle_diameter_mm * 1.10)
    section_mm2 = line_width * request.layer_height_mm
    nozzle_area_mm2 = 3.141592653589793 * (request.nozzle_diameter_mm / 2.0) ** 2

    velocity_headroom = _clamp(
        (limits.max_velocity_mm_s - speed) / max(limits.max_velocity_mm_s, 1e-6) * 100.0,
        0.0,
        100.0,
    )
    accel_headroom = _clamp(
        (limits.max_accel_mm_s2 - accel) / max(limits.max_accel_mm_s2, 1e-6) * 100.0,
        0.0,
        100.0,
    )
    flow_headroom = _clamp(
        (limits.max_volumetric_flow_mm3_s - vflow)
        / max(limits.max_volumetric_flow_mm3_s, 1e-6)
        * 100.0,
        0.0,
        100.0,
    )
    shaper_min_hz = min(float(profile["input_shaper_freq_x_hz"]), float(profile["input_shaper_freq_y_hz"]))

    return {
        "profile": profile,
        "scores": cockpit_state["scores"],
        "limits_headroom_pct": {
            "velocity": round(velocity_headroom, 3),
            "accel": round(accel_headroom, 3),
            "volumetric_flow": round(flow_headroom, 3),
        },
        "physics_decomposition": {
            "line_width_mm": round(line_width, 6),
            "line_section_mm2": round(section_mm2, 6),
            "nozzle_area_mm2": round(nozzle_area_mm2, 6),
            "extrusion_area_ratio": round(section_mm2 / max(nozzle_area_mm2, 1e-6), 6),
            "target_speed_mm_s": round(speed, 6),
            "target_accel_mm_s2": round(accel, 6),
            "target_vflow_mm3_s": round(vflow, 6),
            "min_shaper_freq_hz": round(shaper_min_hz, 6),
            "resonance_guard_band_hz": round(shaper_min_hz - 25.0, 6),
        },
        "recommended_actions": recommendations,
    }


@app.post("/optimize/production_certify")
def optimize_production_certify(
    request: OptimizeProductionCertifyRequest,
    x_attestation: str | None = Header(default=None),
) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")

    try:
        profile = optimizer.optimize(
            _build_opt_input(request),
            limits=_build_limits(request),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    gpr_config = GPRConfig(
        x_min=request.x_min,
        x_max=request.x_max,
        y_min=request.y_min,
        y_max=request.y_max,
        grid_x_points=request.grid_x_points,
        grid_y_points=request.grid_y_points,
        length_scale_x=request.length_scale_x,
        length_scale_y=request.length_scale_y,
        signal_variance=request.signal_variance,
        noise_variance=request.noise_variance,
        confidence_sigma=request.confidence_sigma,
    )

    planned_probe_points = optimizer.plan_gpr_probe_points(
        probe_count=request.probe_count,
        seed=request.seed,
        config=gpr_config,
    )
    measured = [ProbePoint(x=row.x, y=row.y, z=row.z) for row in request.measured_probes]
    heldout = [ProbePoint(x=row.x, y=row.y, z=row.z) for row in request.heldout_probes]

    mesh_predictions = []
    mesh_coverage = 0.0
    coverage_source = "unavailable"
    if len(measured) >= 2:
        try:
            mesh_predictions = optimizer.predict_gpr_mesh(
                probes=measured,
                confidence_sigma=request.confidence_sigma,
                config=gpr_config,
            )
            mesh_coverage, coverage_source = _mesh_coverage_from_probes(
                measured_probes=measured,
                heldout_probes=heldout,
                confidence_sigma=request.confidence_sigma,
                config=gpr_config,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    telemetry_rows, telemetry_source = _collect_telemetry_rows(request)
    report = certifier.certify(
        profile=profile,
        telemetry_rows=telemetry_rows,
        mesh_predictions=mesh_predictions,
        mesh_coverage=mesh_coverage,
        first_layer_success_rate=request.first_layer_success_rate,
        dimensional_error_mm=request.dimensional_error_mm,
    )

    warnings: list[str] = []
    if len(telemetry_rows) < 20:
        warnings.append("Telemetry sample count is low. Run longer warmup print for tighter confidence.")
    if len(measured) < 2:
        warnings.append("Measured probes missing. Certification mesh gates will fail until probe data is supplied.")
    if coverage_source == "unavailable":
        warnings.append("Mesh coverage unavailable. Provide heldout probes for explicit confidence coverage.")

    mesh_std_max = max((float(item.stddev_z) for item in mesh_predictions), default=0.0)
    mesh_span_max = max((float(item.upper - item.lower) for item in mesh_predictions), default=0.0)
    return {
        "profile": asdict(profile),
        "report": report.as_dict(),
        "report_markdown": report.to_markdown(),
        "telemetry": {
            "source": telemetry_source,
            "row_count": len(telemetry_rows),
        },
        "mesh": {
            "planned_probe_points": [
                {"x": round(item[0], 6), "y": round(item[1], 6)} for item in planned_probe_points
            ],
            "measured_probe_count": len(measured),
            "heldout_probe_count": len(heldout),
            "prediction_count": len(mesh_predictions),
            "mesh_coverage": round(mesh_coverage, 6),
            "coverage_source": coverage_source,
            "max_stddev_mm": round(mesh_std_max, 6),
            "max_span_mm": round(mesh_span_max, 6),
        },
        "warnings": warnings,
    }


@app.post("/optimize/profile/apply")
def optimize_profile_apply(
    request: OptimizeProfileApplyRequest,
    x_attestation: str | None = Header(default=None),
) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")

    try:
        profile, applied_scale = _quality_gated_profile(
            request=request,
            min_quality_score=request.min_quality_score,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    commands = _build_apply_commands(
        profile=profile,
        ambient_temp_c=request.ambient_temp_c,
        humidity_rh=request.humidity_rh,
        full_height_mass_kg=request.estimated_print_mass_at_z_max_kg,
    )
    moonraker = MoonrakerClient(
        host=request.moonraker_host,
        port=request.moonraker_port,
        timeout_s=request.timeout_s,
    )
    errors: list[dict[str, str]] = []
    applied_count = 0
    for command in commands:
        try:
            response = moonraker.send_gcode(command)
            if response.get("result") != "ok":
                raise RuntimeError(f"non-ok response: {response}")
            applied_count += 1
        except Exception as exc:
            errors.append({"command": command, "error": str(exc)})
            if request.strict_apply:
                raise HTTPException(
                    status_code=502,
                    detail=f"moonraker apply failed command={command} err={exc}",
                ) from exc

    quality_score = float(profile["quality_score"])
    return {
        "profile": profile,
        "quality_gate": {
            "min_quality_score": request.min_quality_score,
            "applied_limit_scale": round(applied_scale, 4),
            "passed": quality_score >= request.min_quality_score,
            "quality_score": quality_score,
        },
        "commands": commands,
        "apply": {
            "status": "ok" if not errors else "partial",
            "applied_commands": applied_count,
            "error_count": len(errors),
            "errors": errors,
        },
    }


@app.post("/optimize/bed_mesh_gpr")
def optimize_bed_mesh(
    request: OptimizeBedMeshRequest,
    x_attestation: str | None = Header(default=None),
) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")

    config = GPRConfig(
        x_min=request.x_min,
        x_max=request.x_max,
        y_min=request.y_min,
        y_max=request.y_max,
        grid_x_points=request.grid_x_points,
        grid_y_points=request.grid_y_points,
        length_scale_x=request.length_scale_x,
        length_scale_y=request.length_scale_y,
        signal_variance=request.signal_variance,
        noise_variance=request.noise_variance,
        confidence_sigma=request.confidence_sigma,
    )
    planned = optimizer.plan_gpr_probe_points(
        probe_count=request.probe_count,
        seed=request.seed,
        config=config,
    )
    response: dict[str, object] = {
        "planned_probe_points": [
            {"x": round(point[0], 6), "y": round(point[1], 6)} for point in planned
        ],
        "confidence_sigma": request.confidence_sigma,
    }

    if not request.measured_probes:
        return response

    probes = [ProbePoint(x=p.x, y=p.y, z=p.z) for p in request.measured_probes]
    if len(probes) < 2:
        raise HTTPException(status_code=422, detail="at least two measured_probes are required")
    predictions = optimizer.predict_gpr_mesh(
        probes=probes,
        confidence_sigma=request.confidence_sigma,
        config=config,
    )
    predicted_count = sum(0 if p.observed else 1 for p in predictions)
    response["mesh_predictions"] = [asdict(row) for row in predictions]
    response["predicted_fraction"] = round(predicted_count / len(predictions), 4)
    return response


@app.post("/vision/first_layer/analyze")
def vision_first_layer_analyze(
    request: VisionFirstLayerAnalyzeRequest,
    x_attestation: str | None = Header(default=None),
) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")
    try:
        result = _run_vision_analysis(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if request.require_cv and not result.available:
        raise HTTPException(status_code=503, detail="vision stack unavailable (opencv/numpy missing)")
    return {"analysis": result.as_dict()}


@app.post("/vision/first_layer/apply")
def vision_first_layer_apply(
    request: VisionFirstLayerApplyRequest,
    x_attestation: str | None = Header(default=None),
) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")
    try:
        result = _run_vision_analysis(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if request.require_cv and not result.available:
        raise HTTPException(status_code=503, detail="vision stack unavailable (opencv/numpy missing)")
    commands = list(result.recommended_commands)
    if not commands:
        return {
            "analysis": result.as_dict(),
            "commands": [],
            "apply": {
                "status": "skipped",
                "applied_commands": 0,
                "error_count": 0,
                "errors": [],
            },
        }
    try:
        execution = display_control.execute_commands(
            commands=commands,
            action_id="vision_first_layer_correction",
            source="vision_first_layer_apply",
            moonraker_host=request.moonraker_host,
            moonraker_port=request.moonraker_port,
            timeout_s=request.timeout_s,
            strict_apply=request.strict_apply,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "analysis": result.as_dict(),
        **execution,
    }


@app.get("/screen/feature_catalog")
def screen_feature_catalog(x_attestation: str | None = Header(default=None)) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")
    return screen_stack.feature_catalog()


@app.get("/screen/panel_bindings")
def screen_panel_bindings(x_attestation: str | None = Header(default=None)) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")
    return {"model": "Neptune4Pro", "bindings": panel_profile.as_rows()}


@app.get("/screen/calibration_programs")
def screen_calibration_programs(x_attestation: str | None = Header(default=None)) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")
    return {"programs": _build_screen_program_catalog()}


@app.post("/screen/cockpit_state")
def screen_cockpit_state(
    request: ScreenCockpitRequest,
    x_attestation: str | None = Header(default=None),
) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")
    try:
        return screen_stack.cockpit_state(_to_cockpit_request(request))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/screen/recommend_actions")
def screen_recommend_actions(
    request: ScreenCockpitRequest,
    x_attestation: str | None = Header(default=None),
) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")
    try:
        actions = screen_stack.recommend_actions(_to_cockpit_request(request))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"actions": actions}


@app.post("/screen/execute_action")
def screen_execute_action(
    request: ScreenExecuteActionRequest,
    x_attestation: str | None = Header(default=None),
) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")

    try:
        commands = screen_stack.action_commands(_to_cockpit_request(request), request.action_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        return display_control.execute_commands(
            commands=commands,
            action_id=request.action_id,
            source="screen_execute_action",
            moonraker_host=request.moonraker_host,
            moonraker_port=request.moonraker_port,
            timeout_s=request.timeout_s,
            strict_apply=request.strict_apply,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/screen/manual_tune")
def screen_manual_tune(
    request: ScreenManualTuneRequest,
    x_attestation: str | None = Header(default=None),
) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")

    tune = ManualTuneEnvelope(
        speed_percent=request.speed_percent,
        flow_percent=request.flow_percent,
        fan_percent=request.fan_percent,
        nozzle_target_c=request.nozzle_target_c,
        bed_target_c=request.bed_target_c,
        z_offset_delta_mm=request.z_offset_delta_mm,
        velocity_limit_mm_s=request.velocity_limit_mm_s,
        accel_limit_mm_s2=request.accel_limit_mm_s2,
        include_outer_bed=request.include_outer_bed,
    )
    try:
        commands = display_control.build_manual_tune_commands(tune)
        return display_control.execute_commands(
            commands=commands,
            action_id="manual_tune",
            source="screen_manual_tune",
            moonraker_host=request.moonraker_host,
            moonraker_port=request.moonraker_port,
            timeout_s=request.timeout_s,
            strict_apply=request.strict_apply,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/screen/run_program")
def screen_run_program(
    request: ScreenProgramRunRequest,
    x_attestation: str | None = Header(default=None),
) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")
    try:
        commands = _build_screen_program_commands(
            program_id=request.program_id,
            bed_temp_c=request.bed_temp_c,
            nozzle_temp_c=request.nozzle_temp_c,
        )
        return display_control.execute_commands(
            commands=commands,
            action_id=f"program_{request.program_id}",
            source="screen_run_program",
            moonraker_host=request.moonraker_host,
            moonraker_port=request.moonraker_port,
            timeout_s=request.timeout_s,
            strict_apply=request.strict_apply,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/screen/action_history")
def screen_action_history(
    limit: int = 50,
    x_attestation: str | None = Header(default=None),
) -> dict[str, object]:
    bundle = _verify_attestation(x_attestation)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")
    return {"history": display_control.action_history(limit=limit)}


@app.websocket("/ws/telemetry")
async def ws_telemetry(websocket: WebSocket) -> None:
    await websocket.accept()
    raw = websocket.headers.get("x-attestation")
    try:
        bundle = _verify_attestation(raw)
    except HTTPException:
        await websocket.send_text(json.dumps({"error": "attestation failed"}))
        await websocket.close(code=4401)
        return

    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        await websocket.send_text(json.dumps({"error": "capability denied"}))
        await websocket.close(code=4403)
        return

    await websocket.send_text(json.dumps(load_redacted_telemetry(telemetry_path)))
    await websocket.close(code=1000)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("legionforge.dashboard.api:app", host="0.0.0.0", port=9001, reload=False)
