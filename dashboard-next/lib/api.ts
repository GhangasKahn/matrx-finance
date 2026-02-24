export type Telemetry = {
  timestamp?: string;
  status?: string;
  equity_curve?: number[];
  position_map?: Record<string, number>;
  evolution_log?: string[];
};

export type OptimizeProfileRequest = {
  material: string;
  nozzle_temp_c: number;
  bed_temp_c: number;
  ambient_temp_c: number;
  humidity_rh: number;
  layer_height_mm: number;
  nozzle_diameter_mm: number;
  line_width_mm?: number;
  z_height_mm: number;
  target: "quality" | "balanced" | "speed";
  machine_max_velocity_mm_s: number;
  machine_max_accel_mm_s2: number;
  machine_max_volumetric_flow_mm3_s: number;
  z_max_mm: number;
  estimated_print_mass_at_z_max_kg: number;
};

export type OptimizeProfileResponse = {
  material: string;
  target: string;
  quality_score: number;
  confidence: number;
  risk_level: string;
  print_speed_mm_s: number;
  outer_wall_speed_mm_s: number;
  inner_wall_speed_mm_s: number;
  infill_speed_mm_s: number;
  travel_speed_mm_s: number;
  print_accel_mm_s2: number;
  wall_accel_mm_s2: number;
  input_shaper_freq_x_hz: number;
  input_shaper_freq_y_hz: number;
  volumetric_flow_mm3_s: number;
  extrusion_factor: number;
  fan_speed_percent: number;
  dynamic_z_offset_mm: number;
  set_input_shaper_cmd: string;
  set_flow_cmd: string;
  set_z_offset_cmd: string;
  notes: string[];
};

export type BedMeshProbe = { x: number; y: number; z: number };

export type BedMeshRequest = {
  probe_count: number;
  seed: number;
  confidence_sigma: number;
  x_min: number;
  x_max: number;
  y_min: number;
  y_max: number;
  grid_x_points: number;
  grid_y_points: number;
  length_scale_x: number;
  length_scale_y: number;
  signal_variance: number;
  noise_variance: number;
  measured_probes: BedMeshProbe[];
};

export type BedMeshResponse = {
  planned_probe_points: Array<{ x: number; y: number }>;
  confidence_sigma: number;
  predicted_fraction?: number;
  mesh_predictions?: Array<{
    x: number;
    y: number;
    mean_z: number;
    stddev_z: number;
    lower: number;
    upper: number;
    observed: boolean;
  }>;
};

export type ScreenFeatureCatalog = {
  stack_name: string;
  mission_mode: string;
  modules: Array<{
    id: string;
    title: string;
    capability: string;
  }>;
  operator_panels: string[];
};

export type ScreenPanelBindings = {
  model: string;
  bindings: Array<{
    page_id: number;
    component_id: number;
    action_id: string;
    title: string;
    critical: boolean;
  }>;
};

export type ScreenCockpitRequest = OptimizeProfileRequest & {
  progress_pct: number;
};

export type ScreenCockpitResponse = {
  profile: OptimizeProfileResponse;
  phase: string;
  scores: {
    quality_score: number;
    humidity_risk: number;
    thermal_risk: number;
    resonance_risk: number;
    overall_risk: number;
    overall_health: number;
  };
  panels: {
    mission_control: {
      target_mode: string;
      material: string;
      progress_pct: number;
      phase: string;
    };
    thermal_twin: {
      nozzle_temp_c: number;
      bed_temp_c: number;
      ambient_temp_c: number;
      fan_speed_percent: number;
      dynamic_z_offset_mm: number;
    };
    kinematic_envelope: {
      print_speed_mm_s: number;
      print_accel_mm_s2: number;
      shaper_x_hz: number;
      shaper_y_hz: number;
    };
    material_advisor: {
      humidity_rh: number;
      extrusion_factor: number;
      volumetric_flow_mm3_s: number;
    };
  };
};

export type ScreenAction = {
  action_id: string;
  title: string;
  priority: number;
  reason: string;
  commands: string[];
};

export type ScreenExecuteActionRequest = ScreenCockpitRequest & {
  action_id: string;
  moonraker_host: string;
  moonraker_port: number;
  timeout_s: number;
  strict_apply: boolean;
};

export type ScreenExecuteActionResponse = {
  action_id: string;
  commands: string[];
  apply: {
    status: "ok" | "partial";
    applied_commands: number;
    error_count: number;
    errors: Array<{
      command: string;
      error: string;
    }>;
  };
};

export type ScreenManualTuneRequest = {
  moonraker_host: string;
  moonraker_port: number;
  timeout_s: number;
  strict_apply: boolean;
  speed_percent?: number;
  flow_percent?: number;
  fan_percent?: number;
  nozzle_target_c?: number;
  bed_target_c?: number;
  z_offset_delta_mm?: number;
  velocity_limit_mm_s?: number;
  accel_limit_mm_s2?: number;
  include_outer_bed?: boolean;
};

export type ScreenActionHistoryResponse = {
  history: Array<{
    ts_utc: string;
    action_id: string;
    source: string;
    status: string;
    command_count: number;
    error_count: number;
    commands: string[];
  }>;
};

export type OptimizeProfileApplyRequest = OptimizeProfileRequest & {
  moonraker_host: string;
  moonraker_port: number;
  timeout_s: number;
  min_quality_score: number;
  strict_apply: boolean;
};

export type OptimizeProfileApplyResponse = {
  profile: OptimizeProfileResponse;
  quality_gate: {
    min_quality_score: number;
    applied_limit_scale: number;
    passed: boolean;
    quality_score: number;
  };
  commands: string[];
  apply: {
    status: "ok" | "partial";
    applied_commands: number;
    error_count: number;
    errors: Array<{
      command: string;
      error: string;
    }>;
  };
};

export type PhysicsAuditResponse = {
  profile: OptimizeProfileResponse;
  scores: {
    quality_score: number;
    humidity_risk: number;
    thermal_risk: number;
    resonance_risk: number;
    overall_risk: number;
    overall_health: number;
  };
  limits_headroom_pct: {
    velocity: number;
    accel: number;
    volumetric_flow: number;
  };
  physics_decomposition: {
    line_width_mm: number;
    line_section_mm2: number;
    nozzle_area_mm2: number;
    extrusion_area_ratio: number;
    target_speed_mm_s: number;
    target_accel_mm_s2: number;
    target_vflow_mm3_s: number;
    min_shaper_freq_hz: number;
    resonance_guard_band_hz: number;
  };
  recommended_actions: ScreenAction[];
};

export type ScreenCalibrationPrograms = {
  programs: Array<{
    program_id: string;
    title: string;
    description: string;
    commands_preview: string[];
  }>;
};

export type ScreenRunProgramRequest = {
  program_id: string;
  moonraker_host: string;
  moonraker_port: number;
  timeout_s: number;
  strict_apply: boolean;
  bed_temp_c?: number;
  nozzle_temp_c?: number;
};

export async function fetchTelemetry(baseUrl: string, attestation: string): Promise<Telemetry> {
  const res = await fetch(`${baseUrl}/telemetry`, {
    headers: {
      "x-attestation": attestation,
    },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Telemetry request failed (${res.status})`);
  }
  return (await res.json()) as Telemetry;
}

export async function fetchPhysicsAudit(
  baseUrl: string,
  request: OptimizeProfileRequest,
  attestation?: string,
): Promise<PhysicsAuditResponse> {
  const headers: Record<string, string> = {
    "content-type": "application/json",
  };
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  const res = await fetch(`${baseUrl}/optimize/physics_audit`, {
    method: "POST",
    headers,
    body: JSON.stringify(request),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Physics audit request failed (${res.status})`);
  }
  return (await res.json()) as PhysicsAuditResponse;
}

export async function fetchOptimizeProfile(
  baseUrl: string,
  request: OptimizeProfileRequest,
  attestation?: string,
): Promise<OptimizeProfileResponse> {
  const headers: Record<string, string> = {
    "content-type": "application/json",
  };
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  const res = await fetch(`${baseUrl}/optimize/profile`, {
    method: "POST",
    headers,
    body: JSON.stringify(request),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Optimize profile request failed (${res.status})`);
  }
  return (await res.json()) as OptimizeProfileResponse;
}

export async function fetchGprBedMesh(
  baseUrl: string,
  request: BedMeshRequest,
  attestation?: string,
): Promise<BedMeshResponse> {
  const headers: Record<string, string> = {
    "content-type": "application/json",
  };
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  const res = await fetch(`${baseUrl}/optimize/bed_mesh_gpr`, {
    method: "POST",
    headers,
    body: JSON.stringify(request),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`GPR bed mesh request failed (${res.status})`);
  }
  return (await res.json()) as BedMeshResponse;
}

export async function fetchOptimizeProfileApply(
  baseUrl: string,
  request: OptimizeProfileApplyRequest,
  attestation?: string,
): Promise<OptimizeProfileApplyResponse> {
  const headers: Record<string, string> = {
    "content-type": "application/json",
  };
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  const res = await fetch(`${baseUrl}/optimize/profile/apply`, {
    method: "POST",
    headers,
    body: JSON.stringify(request),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Optimize profile apply request failed (${res.status})`);
  }
  return (await res.json()) as OptimizeProfileApplyResponse;
}

export async function fetchScreenFeatureCatalog(
  baseUrl: string,
  attestation?: string,
): Promise<ScreenFeatureCatalog> {
  const headers: Record<string, string> = {};
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  const res = await fetch(`${baseUrl}/screen/feature_catalog`, {
    method: "GET",
    headers,
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Screen feature catalog request failed (${res.status})`);
  }
  return (await res.json()) as ScreenFeatureCatalog;
}

export async function fetchScreenPanelBindings(
  baseUrl: string,
  attestation?: string,
): Promise<ScreenPanelBindings> {
  const headers: Record<string, string> = {};
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  const res = await fetch(`${baseUrl}/screen/panel_bindings`, {
    method: "GET",
    headers,
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Screen panel bindings request failed (${res.status})`);
  }
  return (await res.json()) as ScreenPanelBindings;
}

export async function fetchScreenCalibrationPrograms(
  baseUrl: string,
  attestation?: string,
): Promise<ScreenCalibrationPrograms> {
  const headers: Record<string, string> = {};
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  const res = await fetch(`${baseUrl}/screen/calibration_programs`, {
    method: "GET",
    headers,
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Screen calibration programs request failed (${res.status})`);
  }
  return (await res.json()) as ScreenCalibrationPrograms;
}

export async function fetchScreenCockpitState(
  baseUrl: string,
  request: ScreenCockpitRequest,
  attestation?: string,
): Promise<ScreenCockpitResponse> {
  const headers: Record<string, string> = {
    "content-type": "application/json",
  };
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  const res = await fetch(`${baseUrl}/screen/cockpit_state`, {
    method: "POST",
    headers,
    body: JSON.stringify(request),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Screen cockpit request failed (${res.status})`);
  }
  return (await res.json()) as ScreenCockpitResponse;
}

export async function fetchScreenRunProgram(
  baseUrl: string,
  request: ScreenRunProgramRequest,
  attestation?: string,
): Promise<ScreenExecuteActionResponse> {
  const headers: Record<string, string> = {
    "content-type": "application/json",
  };
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  const res = await fetch(`${baseUrl}/screen/run_program`, {
    method: "POST",
    headers,
    body: JSON.stringify(request),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Screen run program request failed (${res.status})`);
  }
  return (await res.json()) as ScreenExecuteActionResponse;
}

export async function fetchScreenRecommendActions(
  baseUrl: string,
  request: ScreenCockpitRequest,
  attestation?: string,
): Promise<{ actions: ScreenAction[] }> {
  const headers: Record<string, string> = {
    "content-type": "application/json",
  };
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  const res = await fetch(`${baseUrl}/screen/recommend_actions`, {
    method: "POST",
    headers,
    body: JSON.stringify(request),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Screen recommendations request failed (${res.status})`);
  }
  return (await res.json()) as { actions: ScreenAction[] };
}

export async function fetchScreenExecuteAction(
  baseUrl: string,
  request: ScreenExecuteActionRequest,
  attestation?: string,
): Promise<ScreenExecuteActionResponse> {
  const headers: Record<string, string> = {
    "content-type": "application/json",
  };
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  const res = await fetch(`${baseUrl}/screen/execute_action`, {
    method: "POST",
    headers,
    body: JSON.stringify(request),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Screen execute action request failed (${res.status})`);
  }
  return (await res.json()) as ScreenExecuteActionResponse;
}

export async function fetchScreenManualTune(
  baseUrl: string,
  request: ScreenManualTuneRequest,
  attestation?: string,
): Promise<ScreenExecuteActionResponse> {
  const headers: Record<string, string> = {
    "content-type": "application/json",
  };
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  const res = await fetch(`${baseUrl}/screen/manual_tune`, {
    method: "POST",
    headers,
    body: JSON.stringify(request),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Screen manual tune request failed (${res.status})`);
  }
  return (await res.json()) as ScreenExecuteActionResponse;
}

export async function fetchScreenActionHistory(
  baseUrl: string,
  limit: number,
  attestation?: string,
): Promise<ScreenActionHistoryResponse> {
  const headers: Record<string, string> = {};
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  const res = await fetch(`${baseUrl}/screen/action_history?limit=${limit}`, {
    method: "GET",
    headers,
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Screen action history request failed (${res.status})`);
  }
  return (await res.json()) as ScreenActionHistoryResponse;
}
