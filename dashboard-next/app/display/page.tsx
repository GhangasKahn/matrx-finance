"use client";

/*
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  OMNIFORGE OPERATOR COCKPIT
  Dense, dark, high-signal workflow UI for Neptune 4 Pro
*/

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  fetchGprBedMesh,
  fetchOptimizeProfile,
  fetchOptimizeProfileApply,
  fetchScreenActionHistory,
  fetchScreenCockpitState,
  fetchScreenExecuteAction,
  fetchScreenFeatureCatalog,
  fetchScreenManualTune,
  fetchScreenPanelBindings,
  fetchScreenRecommendActions,
  type BedMeshRequest,
  type BedMeshResponse,
  type OptimizeProfileApplyResponse,
  type OptimizeProfileRequest,
  type OptimizeProfileResponse,
  type ScreenAction,
  type ScreenActionHistoryResponse,
  type ScreenCockpitRequest,
  type ScreenCockpitResponse,
  type ScreenFeatureCatalog,
  type ScreenManualTuneRequest,
  type ScreenPanelBindings,
} from "../../lib/api";
import styles from "./page.module.css";

const defaultRequest: ScreenCockpitRequest = {
  material: "PLA",
  nozzle_temp_c: 218,
  bed_temp_c: 60,
  ambient_temp_c: 24,
  humidity_rh: 35,
  layer_height_mm: 0.2,
  nozzle_diameter_mm: 0.4,
  line_width_mm: 0.44,
  z_height_mm: 0.24,
  progress_pct: 0,
  target: "balanced",
  machine_max_velocity_mm_s: 500,
  machine_max_accel_mm_s2: 12000,
  machine_max_volumetric_flow_mm3_s: 26,
  z_max_mm: 225,
  estimated_print_mass_at_z_max_kg: 0.35,
};

const defaultMeshRequest: BedMeshRequest = {
  probe_count: 10,
  seed: 1337,
  confidence_sigma: 3,
  x_min: 0,
  x_max: 225,
  y_min: 0,
  y_max: 225,
  grid_x_points: 10,
  grid_y_points: 10,
  length_scale_x: 35,
  length_scale_y: 35,
  signal_variance: 0.05,
  noise_variance: 0.000001,
  measured_probes: [],
};

const defaultTune: ScreenManualTuneRequest = {
  moonraker_host: "127.0.0.1",
  moonraker_port: 7125,
  timeout_s: 6,
  strict_apply: false,
  speed_percent: 100,
  flow_percent: 100,
  fan_percent: 70,
  z_offset_delta_mm: 0,
};

function toOptimizeRequest(input: ScreenCockpitRequest): OptimizeProfileRequest {
  return {
    material: input.material,
    nozzle_temp_c: input.nozzle_temp_c,
    bed_temp_c: input.bed_temp_c,
    ambient_temp_c: input.ambient_temp_c,
    humidity_rh: input.humidity_rh,
    layer_height_mm: input.layer_height_mm,
    nozzle_diameter_mm: input.nozzle_diameter_mm,
    line_width_mm: input.line_width_mm,
    z_height_mm: input.z_height_mm,
    target: input.target,
    machine_max_velocity_mm_s: input.machine_max_velocity_mm_s,
    machine_max_accel_mm_s2: input.machine_max_accel_mm_s2,
    machine_max_volumetric_flow_mm3_s: input.machine_max_volumetric_flow_mm3_s,
    z_max_mm: input.z_max_mm,
    estimated_print_mass_at_z_max_kg: input.estimated_print_mass_at_z_max_kg,
  };
}

function toLocalTime(tsUtc: string): string {
  const date = new Date(tsUtc);
  if (Number.isNaN(date.valueOf())) {
    return tsUtc;
  }
  return date.toLocaleString();
}

function clamp(value: number, low: number, high: number): number {
  return Math.max(low, Math.min(high, value));
}

export default function DisplayPage() {
  const apiBase = process.env.NEXT_PUBLIC_LEGIONFORGE_API ?? "http://localhost:9001";
  const moonrakerHost = process.env.NEXT_PUBLIC_MOONRAKER_HOST ?? "127.0.0.1";
  const moonrakerPort = Number(process.env.NEXT_PUBLIC_MOONRAKER_PORT ?? "7125");

  const [attestation, setAttestation] = useState("");
  const [request, setRequest] = useState<ScreenCockpitRequest>(defaultRequest);
  const [tune, setTune] = useState<ScreenManualTuneRequest>({
    ...defaultTune,
    moonraker_host: moonrakerHost,
    moonraker_port: moonrakerPort,
  });

  const [catalog, setCatalog] = useState<ScreenFeatureCatalog | null>(null);
  const [bindings, setBindings] = useState<ScreenPanelBindings | null>(null);
  const [cockpit, setCockpit] = useState<ScreenCockpitResponse | null>(null);
  const [actions, setActions] = useState<ScreenAction[]>([]);
  const [history, setHistory] = useState<ScreenActionHistoryResponse | null>(null);
  const [profile, setProfile] = useState<OptimizeProfileResponse | null>(null);
  const [applyResult, setApplyResult] = useState<OptimizeProfileApplyResponse | null>(null);
  const [meshPlan, setMeshPlan] = useState<BedMeshResponse | null>(null);

  const [loadingCore, setLoadingCore] = useState(false);
  const [loadingCatalog, setLoadingCatalog] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [loadingProfile, setLoadingProfile] = useState(false);
  const [loadingApply, setLoadingApply] = useState(false);
  const [loadingTune, setLoadingTune] = useState(false);
  const [loadingMesh, setLoadingMesh] = useState(false);
  const [executingActionId, setExecutingActionId] = useState("");

  const [autoRefresh, setAutoRefresh] = useState(true);
  const [refreshSeconds, setRefreshSeconds] = useState(5);
  const [statusText, setStatusText] = useState("idle");
  const [errorText, setErrorText] = useState("");
  const [opsLog, setOpsLog] = useState<string[]>([]);
  const [browserHost, setBrowserHost] = useState("127.0.0.1");

  const health = cockpit?.scores.overall_health ?? 0;
  const risk = cockpit?.scores.overall_risk ?? 0;
  const quality = cockpit?.scores.quality_score ?? 0;
  const confidencePct = profile ? (profile.confidence * 100).toFixed(1) : "--";

  const healthLevel = useMemo(() => {
    if (health >= 88) return "Nominal";
    if (health >= 70) return "Watch";
    return "Critical";
  }, [health]);

  const klipperBase = useMemo(() => `http://${browserHost}:81`, [browserHost]);

  function pushLog(message: string): void {
    const stamp = new Date().toLocaleTimeString();
    setOpsLog((prev) => [`${stamp}  ${message}`, ...prev].slice(0, 80));
  }

  function updateRequest<K extends keyof ScreenCockpitRequest>(
    key: K,
    value: ScreenCockpitRequest[K],
  ): void {
    setRequest((prev) => ({ ...prev, [key]: value }));
  }

  function updateTune<K extends keyof ScreenManualTuneRequest>(
    key: K,
    value: ScreenManualTuneRequest[K],
  ): void {
    setTune((prev) => ({ ...prev, [key]: value }));
  }

  async function loadCore(silent: boolean = false): Promise<void> {
    if (!silent) {
      setLoadingCore(true);
      setStatusText("refreshing cockpit + action matrix");
    }
    setErrorText("");
    try {
      const [cockpitPayload, actionsPayload] = await Promise.all([
        fetchScreenCockpitState(apiBase, request, attestation || undefined),
        fetchScreenRecommendActions(apiBase, request, attestation || undefined),
      ]);
      setCockpit(cockpitPayload);
      setActions(actionsPayload.actions);
      pushLog("Cockpit and recommended actions refreshed.");
      if (!silent) {
        setStatusText("cockpit ready");
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "unknown core load error";
      setErrorText(message);
      pushLog(`Core refresh failed: ${message}`);
      setStatusText("error");
    } finally {
      if (!silent) {
        setLoadingCore(false);
      }
    }
  }

  async function loadCatalogAndBindings(): Promise<void> {
    setLoadingCatalog(true);
    setStatusText("loading feature catalog");
    setErrorText("");
    try {
      const [catalogPayload, bindingPayload] = await Promise.all([
        fetchScreenFeatureCatalog(apiBase, attestation || undefined),
        fetchScreenPanelBindings(apiBase, attestation || undefined),
      ]);
      setCatalog(catalogPayload);
      setBindings(bindingPayload);
      pushLog("Feature catalog and panel bindings loaded.");
      setStatusText("catalog ready");
    } catch (error) {
      const message = error instanceof Error ? error.message : "unknown catalog load error";
      setErrorText(message);
      pushLog(`Catalog load failed: ${message}`);
      setStatusText("error");
    } finally {
      setLoadingCatalog(false);
    }
  }

  async function loadHistory(): Promise<void> {
    setLoadingHistory(true);
    setStatusText("loading action history");
    setErrorText("");
    try {
      const payload = await fetchScreenActionHistory(apiBase, 40, attestation || undefined);
      setHistory(payload);
      pushLog(`Action history refreshed (${payload.history.length} rows).`);
      setStatusText("history ready");
    } catch (error) {
      const message = error instanceof Error ? error.message : "unknown history error";
      setErrorText(message);
      pushLog(`History load failed: ${message}`);
      setStatusText("error");
    } finally {
      setLoadingHistory(false);
    }
  }

  async function synthesizeProfile(): Promise<void> {
    setLoadingProfile(true);
    setStatusText("synthesizing profile");
    setErrorText("");
    try {
      const payload = await fetchOptimizeProfile(
        apiBase,
        toOptimizeRequest(request),
        attestation || undefined,
      );
      setProfile(payload);
      pushLog(
        `Profile synthesized (Q=${payload.quality_score.toFixed(2)} risk=${payload.risk_level}).`,
      );
      setStatusText("profile ready");
    } catch (error) {
      const message = error instanceof Error ? error.message : "unknown profile error";
      setErrorText(message);
      pushLog(`Profile synth failed: ${message}`);
      setStatusText("error");
    } finally {
      setLoadingProfile(false);
    }
  }

  async function synthesizeAndApply(): Promise<void> {
    setLoadingApply(true);
    setStatusText("synthesizing + applying profile");
    setErrorText("");
    try {
      const payload = await fetchOptimizeProfileApply(
        apiBase,
        {
          ...toOptimizeRequest(request),
          moonraker_host: tune.moonraker_host ?? moonrakerHost,
          moonraker_port: tune.moonraker_port ?? moonrakerPort,
          timeout_s: tune.timeout_s ?? 6,
          min_quality_score: 65,
          strict_apply: false,
        },
        attestation || undefined,
      );
      setApplyResult(payload);
      setProfile(payload.profile);
      pushLog(
        `Live profile apply ${payload.apply.status} (${payload.apply.applied_commands} commands).`,
      );
      setStatusText("live profile applied");
      await loadCore(true);
      await loadHistory();
    } catch (error) {
      const message = error instanceof Error ? error.message : "unknown apply error";
      setErrorText(message);
      pushLog(`Live apply failed: ${message}`);
      setStatusText("error");
    } finally {
      setLoadingApply(false);
    }
  }

  async function runManualTune(): Promise<void> {
    setLoadingTune(true);
    setStatusText("executing manual tune");
    setErrorText("");
    try {
      const payload = await fetchScreenManualTune(apiBase, tune, attestation || undefined);
      pushLog(
        `Manual tune ${payload.apply.status} (${payload.apply.applied_commands} commands).`,
      );
      setStatusText("manual tune applied");
      await loadCore(true);
      await loadHistory();
    } catch (error) {
      const message = error instanceof Error ? error.message : "unknown manual tune error";
      setErrorText(message);
      pushLog(`Manual tune failed: ${message}`);
      setStatusText("error");
    } finally {
      setLoadingTune(false);
    }
  }

  async function executeAction(actionId: string): Promise<void> {
    setExecutingActionId(actionId);
    setStatusText(`executing action ${actionId}`);
    setErrorText("");
    try {
      const payload = await fetchScreenExecuteAction(
        apiBase,
        {
          ...request,
          action_id: actionId,
          moonraker_host: tune.moonraker_host ?? moonrakerHost,
          moonraker_port: tune.moonraker_port ?? moonrakerPort,
          timeout_s: tune.timeout_s ?? 6,
          strict_apply: false,
        },
        attestation || undefined,
      );
      pushLog(
        `Action ${payload.action_id}: ${payload.apply.status} (${payload.apply.applied_commands} commands).`,
      );
      setStatusText(`action ${actionId} completed`);
      await loadCore(true);
      await loadHistory();
    } catch (error) {
      const message = error instanceof Error ? error.message : "unknown execute action error";
      setErrorText(message);
      pushLog(`Action ${actionId} failed: ${message}`);
      setStatusText("error");
    } finally {
      setExecutingActionId("");
    }
  }

  async function planMesh(): Promise<void> {
    setLoadingMesh(true);
    setStatusText("planning GPR mesh");
    setErrorText("");
    try {
      const payload = await fetchGprBedMesh(apiBase, defaultMeshRequest, attestation || undefined);
      setMeshPlan(payload);
      pushLog(
        `GPR mesh plan ready (${payload.planned_probe_points.length} sparse probes).`,
      );
      setStatusText("mesh plan ready");
    } catch (error) {
      const message = error instanceof Error ? error.message : "unknown mesh plan error";
      setErrorText(message);
      pushLog(`GPR mesh planning failed: ${message}`);
      setStatusText("error");
    } finally {
      setLoadingMesh(false);
    }
  }

  useEffect(() => {
    if (typeof window !== "undefined") {
      setBrowserHost(window.location.hostname || "127.0.0.1");
    }
  }, []);

  useEffect(() => {
    void loadCatalogAndBindings();
    void loadCore();
    void loadHistory();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!autoRefresh) {
      return;
    }
    const intervalSeconds = clamp(Math.round(refreshSeconds), 2, 30);
    const timer = window.setInterval(() => {
      void loadCore(true);
    }, intervalSeconds * 1000);
    return () => {
      window.clearInterval(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoRefresh, refreshSeconds, attestation, request]);

  return (
    <main className={styles.shell}>
      <header className={styles.topBar}>
        <div className={styles.brandBlock}>
          <div className={styles.brandSig}>OMNIFORGE</div>
          <h1 className={styles.title}>Neptune 4 Pro Operations Cockpit</h1>
          <p className={styles.subtitle}>
            Zero-trust, physics-aware print control with calibration, tuning, and live risk telemetry.
          </p>
        </div>
        <div className={styles.topControls}>
          <span className={styles.statusBadge}>{statusText}</span>
          <button className={styles.primaryBtn} onClick={() => void loadCore()} disabled={loadingCore}>
            {loadingCore ? "Refreshing..." : "Refresh Cockpit"}
          </button>
          <button
            className={styles.ghostBtn}
            onClick={() => setAutoRefresh((prev) => !prev)}
            aria-pressed={autoRefresh}
          >
            Auto Refresh: {autoRefresh ? "ON" : "OFF"}
          </button>
        </div>
      </header>

      <section className={styles.quickLinks}>
        <a href={`${klipperBase}/`} target="_blank" rel="noreferrer" className={styles.linkPill}>
          Mainsail Dashboard
        </a>
        <a href={`${klipperBase}/viewer`} target="_blank" rel="noreferrer" className={styles.linkPill}>
          3D G-code Viewer
        </a>
        <a href={`${klipperBase}/cam`} target="_blank" rel="noreferrer" className={styles.linkPill}>
          Webcam Monitor
        </a>
        <a href={`${klipperBase}/console`} target="_blank" rel="noreferrer" className={styles.linkPill}>
          Live Console
        </a>
        <a href={`${klipperBase}/history`} target="_blank" rel="noreferrer" className={styles.linkPill}>
          Print History
        </a>
        <a href="/api/docs" target="_blank" rel="noreferrer" className={styles.linkPill}>
          API Docs
        </a>
        <Link href="/optimize" className={styles.linkPill}>
          Optimizer Lab
        </Link>
      </section>

      <section className={styles.missionStrip}>
        <Metric title="Overall Health" value={`${health.toFixed(1)}%`} tone={health >= 88 ? "good" : health >= 70 ? "warn" : "bad"} />
        <Metric title="Health State" value={healthLevel} tone={health >= 88 ? "good" : health >= 70 ? "warn" : "bad"} />
        <Metric title="Risk" value={risk.toFixed(2)} tone={risk < 0.35 ? "good" : risk < 0.6 ? "warn" : "bad"} />
        <Metric title="Quality" value={quality.toFixed(2)} tone={quality >= 80 ? "good" : quality >= 65 ? "warn" : "bad"} />
        <Metric title="Model Confidence" value={profile ? `${confidencePct}%` : "--"} tone="neutral" />
        <Metric title="Progress" value={`${request.progress_pct.toFixed(1)}%`} tone="neutral" />
      </section>

      <div className={styles.commandGrid}>
        <section className={styles.panelWide}>
          <PanelTitle
            title="Mission Inputs"
            detail="Core thermal, material, and kinematic constraints that drive all recommendations."
          />
          <div className={styles.formGrid}>
            <TextField label="Material" value={request.material} onChange={(value) => updateRequest("material", value)} />
            <SelectField
              label="Target"
              value={request.target}
              options={["quality", "balanced", "speed"]}
              onChange={(value) => updateRequest("target", value as ScreenCockpitRequest["target"])}
            />
            <NumericField label="Nozzle C" value={request.nozzle_temp_c} onChange={(value) => updateRequest("nozzle_temp_c", value)} />
            <NumericField label="Bed C" value={request.bed_temp_c} onChange={(value) => updateRequest("bed_temp_c", value)} />
            <NumericField label="Ambient C" value={request.ambient_temp_c} onChange={(value) => updateRequest("ambient_temp_c", value)} />
            <NumericField label="Humidity %" value={request.humidity_rh} onChange={(value) => updateRequest("humidity_rh", value)} />
            <NumericField label="Layer mm" value={request.layer_height_mm} step={0.01} onChange={(value) => updateRequest("layer_height_mm", value)} />
            <NumericField label="Line Width mm" value={request.line_width_mm ?? 0.44} step={0.01} onChange={(value) => updateRequest("line_width_mm", value)} />
            <NumericField label="Current Z mm" value={request.z_height_mm} step={0.01} onChange={(value) => updateRequest("z_height_mm", value)} />
            <NumericField label="Progress %" value={request.progress_pct} step={0.1} onChange={(value) => updateRequest("progress_pct", value)} />
            <NumericField label="Max Vel mm/s" value={request.machine_max_velocity_mm_s} onChange={(value) => updateRequest("machine_max_velocity_mm_s", value)} />
            <NumericField label="Max Accel mm/s²" value={request.machine_max_accel_mm_s2} onChange={(value) => updateRequest("machine_max_accel_mm_s2", value)} />
            <NumericField
              label="Max VFlow mm³/s"
              value={request.machine_max_volumetric_flow_mm3_s}
              step={0.1}
              onChange={(value) => updateRequest("machine_max_volumetric_flow_mm3_s", value)}
            />
          </div>
          <div className={styles.buttonRow}>
            <button className={styles.primaryBtn} onClick={() => void synthesizeProfile()} disabled={loadingProfile}>
              {loadingProfile ? "Synthesizing..." : "Synthesize Profile"}
            </button>
            <button className={styles.primaryBtn} onClick={() => void synthesizeAndApply()} disabled={loadingApply}>
              {loadingApply ? "Applying..." : "Synthesize + Apply Live"}
            </button>
            <button className={styles.ghostBtn} onClick={() => void planMesh()} disabled={loadingMesh}>
              {loadingMesh ? "Planning..." : "Plan 10-Point GPR Mesh"}
            </button>
            <button className={styles.ghostBtn} onClick={() => void loadCatalogAndBindings()} disabled={loadingCatalog}>
              {loadingCatalog ? "Loading..." : "Reload Catalog"}
            </button>
          </div>
        </section>

        <section className={styles.panelTall}>
          <PanelTitle title="Thermal + Kinematic Twin" detail="Immediate system state inferred from cockpit model." />
          <div className={styles.miniGrid}>
            <Metric title="Nozzle" value={cockpit ? `${cockpit.panels.thermal_twin.nozzle_temp_c.toFixed(1)} C` : "--"} tone="neutral" compact />
            <Metric title="Bed" value={cockpit ? `${cockpit.panels.thermal_twin.bed_temp_c.toFixed(1)} C` : "--"} tone="neutral" compact />
            <Metric title="Fan" value={cockpit ? `${cockpit.panels.thermal_twin.fan_speed_percent.toFixed(0)}%` : "--"} tone="neutral" compact />
            <Metric
              title="Dyn Z"
              value={cockpit ? `${cockpit.panels.thermal_twin.dynamic_z_offset_mm.toFixed(4)} mm` : "--"}
              tone="neutral"
              compact
            />
            <Metric title="Print Speed" value={cockpit ? `${cockpit.panels.kinematic_envelope.print_speed_mm_s.toFixed(1)} mm/s` : "--"} tone="neutral" compact />
            <Metric title="Accel" value={cockpit ? `${cockpit.panels.kinematic_envelope.print_accel_mm_s2.toFixed(0)} mm/s²` : "--"} tone="neutral" compact />
            <Metric title="Shaper X" value={cockpit ? `${cockpit.panels.kinematic_envelope.shaper_x_hz.toFixed(2)} Hz` : "--"} tone="neutral" compact />
            <Metric title="Shaper Y" value={cockpit ? `${cockpit.panels.kinematic_envelope.shaper_y_hz.toFixed(2)} Hz` : "--"} tone="neutral" compact />
          </div>

          <div className={styles.riskBlock}>
            <RiskBar label="Overall Risk" value={risk} />
            <RiskBar label="Thermal Risk" value={cockpit?.scores.thermal_risk ?? 0} />
            <RiskBar label="Humidity Risk" value={cockpit?.scores.humidity_risk ?? 0} />
            <RiskBar label="Resonance Risk" value={cockpit?.scores.resonance_risk ?? 0} />
          </div>
        </section>

        <section className={styles.panelTall}>
          <PanelTitle title="Micro Tune Deck" detail="Sub-layer control for live tuning without leaving cockpit." />
          <div className={styles.formGridCompact}>
            <NumericField label="Speed %" value={tune.speed_percent ?? 100} onChange={(value) => updateTune("speed_percent", value)} />
            <NumericField label="Flow %" value={tune.flow_percent ?? 100} onChange={(value) => updateTune("flow_percent", value)} />
            <NumericField label="Fan %" value={tune.fan_percent ?? 0} onChange={(value) => updateTune("fan_percent", value)} />
            <NumericField label="Nozzle Target C" value={tune.nozzle_target_c ?? 0} onChange={(value) => updateTune("nozzle_target_c", value)} />
            <NumericField label="Bed Target C" value={tune.bed_target_c ?? 0} onChange={(value) => updateTune("bed_target_c", value)} />
            <NumericField label="Z Delta mm" value={tune.z_offset_delta_mm ?? 0} step={0.005} onChange={(value) => updateTune("z_offset_delta_mm", value)} />
            <NumericField label="Velocity Limit" value={tune.velocity_limit_mm_s ?? 0} onChange={(value) => updateTune("velocity_limit_mm_s", value)} />
            <NumericField label="Accel Limit" value={tune.accel_limit_mm_s2 ?? 0} onChange={(value) => updateTune("accel_limit_mm_s2", value)} />
            <NumericField label="Moonraker Port" value={tune.moonraker_port ?? moonrakerPort} onChange={(value) => updateTune("moonraker_port", value)} />
            <TextField
              label="Moonraker Host"
              value={tune.moonraker_host ?? moonrakerHost}
              onChange={(value) => updateTune("moonraker_host", value)}
            />
          </div>
          <div className={styles.buttonRow}>
            <button className={styles.primaryBtn} onClick={() => void runManualTune()} disabled={loadingTune}>
              {loadingTune ? "Applying Tune..." : "Apply Manual Tune"}
            </button>
            <button className={styles.ghostBtn} onClick={() => updateTune("include_outer_bed", !(tune.include_outer_bed ?? false))}>
              Outer Bed: {tune.include_outer_bed ? "ON" : "OFF"}
            </button>
          </div>
        </section>

        <section className={styles.panelWide}>
          <PanelTitle title="Recommended Action Matrix" detail="High-priority machine interventions from current state model." />
          <div className={styles.actionGrid}>
            {actions.length === 0 ? (
              <div className={styles.emptyState}>No recommendations yet. Refresh cockpit to generate actions.</div>
            ) : (
              actions.map((action) => (
                <article key={action.action_id} className={styles.actionCard}>
                  <div className={styles.actionHead}>
                    <h3>{action.title}</h3>
                    <span className={styles.priority}>P{action.priority}</span>
                  </div>
                  <p>{action.reason}</p>
                  <pre>{action.commands.join("\n")}</pre>
                  <button
                    className={styles.primaryBtn}
                    disabled={executingActionId === action.action_id}
                    onClick={() => void executeAction(action.action_id)}
                  >
                    {executingActionId === action.action_id ? "Executing..." : "Execute"}
                  </button>
                </article>
              ))
            )}
          </div>
        </section>

        <section className={styles.panelTall}>
          <PanelTitle title="Profile Output" detail="Physics profile and generated deterministic command sequence." />
          {!profile ? (
            <div className={styles.emptyState}>No profile synthesized yet.</div>
          ) : (
            <>
              <div className={styles.formGridCompact}>
                <Metric title="Quality" value={profile.quality_score.toFixed(2)} tone={profile.quality_score >= 80 ? "good" : profile.quality_score >= 65 ? "warn" : "bad"} compact />
                <Metric title="Confidence" value={`${(profile.confidence * 100).toFixed(1)}%`} tone="neutral" compact />
                <Metric title="Risk Level" value={profile.risk_level} tone={profile.risk_level === "low" ? "good" : profile.risk_level === "medium" ? "warn" : "bad"} compact />
                <Metric title="Flow" value={profile.extrusion_factor.toFixed(4)} tone="neutral" compact />
                <Metric title="VFlow" value={`${profile.volumetric_flow_mm3_s.toFixed(2)} mm³/s`} tone="neutral" compact />
                <Metric title="Dyn Z" value={`${profile.dynamic_z_offset_mm.toFixed(4)} mm`} tone="neutral" compact />
              </div>
              <pre className={styles.commandPreview}>
{profile.set_input_shaper_cmd}
{"\n"}
{profile.set_flow_cmd}
{"\n"}
{profile.set_z_offset_cmd}
              </pre>
              <ul className={styles.noteList}>
                {profile.notes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </>
          )}

          {applyResult ? (
            <div className={styles.applyResult}>
              <strong>Live Apply:</strong> {applyResult.apply.status} ({applyResult.apply.applied_commands} cmds)
            </div>
          ) : null}
        </section>

        <section className={styles.panelTall}>
          <PanelTitle title="GPR Mesh Planner" detail="Sparse probe strategy and confidence-driven bed topology planning." />
          {!meshPlan ? (
            <div className={styles.emptyState}>No mesh plan generated yet.</div>
          ) : (
            <>
              <div className={styles.miniGrid}>
                <Metric title="Sparse Probes" value={`${meshPlan.planned_probe_points.length}`} tone="neutral" compact />
                <Metric title="Sigma" value={`${meshPlan.confidence_sigma}`} tone="neutral" compact />
                <Metric
                  title="Predicted Surface"
                  value={meshPlan.predicted_fraction ? `${(meshPlan.predicted_fraction * 100).toFixed(1)}%` : "n/a"}
                  tone="neutral"
                  compact
                />
              </div>
              <pre className={styles.commandPreview}>
{JSON.stringify(meshPlan.planned_probe_points.slice(0, 20), null, 2)}
              </pre>
            </>
          )}
        </section>

        <section className={styles.panelWide}>
          <PanelTitle title="Operations Log + Action History" detail="Command evidence, execution trail, and timing for forensic traceability." />
          <div className={styles.logSplit}>
            <div>
              <h4 className={styles.subhead}>Operations Log</h4>
              <div className={styles.logBox}>
                {opsLog.length === 0 ? <div className={styles.emptyState}>No operations yet.</div> : opsLog.map((line) => <div key={line}>{line}</div>)}
              </div>
            </div>
            <div>
              <div className={styles.historyHead}>
                <h4 className={styles.subhead}>Action History</h4>
                <button className={styles.ghostBtn} onClick={() => void loadHistory()} disabled={loadingHistory}>
                  {loadingHistory ? "Loading..." : "Refresh History"}
                </button>
              </div>
              <div className={styles.logBox}>
                {!history || history.history.length === 0 ? (
                  <div className={styles.emptyState}>No action history loaded.</div>
                ) : (
                  history.history.map((entry) => (
                    <div key={`${entry.ts_utc}-${entry.action_id}`} className={styles.historyRow}>
                      <div>
                        <strong>{entry.action_id}</strong> · {entry.status}
                      </div>
                      <div>{toLocalTime(entry.ts_utc)}</div>
                      <div>
                        {entry.command_count} cmds · {entry.error_count} errors
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </section>

        <section className={styles.panelTall}>
          <PanelTitle title="Stack Catalog" detail="Feature modules and touch-binding map currently loaded." />
          <div className={styles.logBox}>
            {!catalog ? (
              <div className={styles.emptyState}>Catalog not loaded.</div>
            ) : (
              <>
                <div className={styles.catalogMeta}>
                  {catalog.stack_name} · {catalog.mission_mode}
                </div>
                <div className={styles.catalogTags}>
                  {catalog.modules.map((module) => (
                    <span key={module.id} className={styles.catalogTag}>
                      {module.title}
                    </span>
                  ))}
                </div>
              </>
            )}
          </div>
          <div className={styles.logBox}>
            {!bindings ? (
              <div className={styles.emptyState}>Panel bindings not loaded.</div>
            ) : (
              bindings.bindings.slice(0, 24).map((binding) => (
                <div key={`${binding.page_id}-${binding.component_id}-${binding.action_id}`} className={styles.historyRow}>
                  <div>
                    P{binding.page_id} / C{binding.component_id}
                  </div>
                  <div>{binding.title}</div>
                  <div>{binding.critical ? "CRITICAL" : "NORMAL"}</div>
                </div>
              ))
            )}
          </div>
        </section>
      </div>

      <section className={styles.attestationBlock}>
        <PanelTitle title="Zero-Trust Attestation Context" detail="Optional attestation token for strict API verification modes." />
        <textarea
          className={styles.attestationInput}
          value={attestation}
          onChange={(event) => setAttestation(event.target.value)}
          placeholder="Paste attestation payload here for strict mode..."
        />
        <div className={styles.attestationControls}>
          <label className={styles.inlineControl}>
            Refresh Interval (s)
            <input
              type="number"
              min={2}
              max={30}
              value={refreshSeconds}
              onChange={(event) => setRefreshSeconds(clamp(Number(event.target.value) || 5, 2, 30))}
            />
          </label>
          <label className={styles.inlineControl}>
            Auto Refresh
            <input type="checkbox" checked={autoRefresh} onChange={() => setAutoRefresh((prev) => !prev)} />
          </label>
        </div>
      </section>

      {errorText ? <div className={styles.errorBar}>ERROR: {errorText}</div> : null}
    </main>
  );
}

function PanelTitle(props: { title: string; detail: string }) {
  return (
    <header className={styles.panelHeader}>
      <h2>{props.title}</h2>
      <p>{props.detail}</p>
    </header>
  );
}

function Metric(props: {
  title: string;
  value: string;
  tone: "good" | "warn" | "bad" | "neutral";
  compact?: boolean;
}) {
  return (
    <article className={`${styles.metric} ${styles[`tone_${props.tone}`]} ${props.compact ? styles.metricCompact : ""}`}>
      <span>{props.title}</span>
      <strong>{props.value}</strong>
    </article>
  );
}

function RiskBar(props: { label: string; value: number }) {
  const normalized = clamp(props.value, 0, 1);
  const pct = Math.round(normalized * 100);
  const tone = pct < 35 ? styles.riskGood : pct < 60 ? styles.riskWarn : styles.riskBad;
  return (
    <div className={styles.riskRow}>
      <div className={styles.riskLabel}>{props.label}</div>
      <div className={styles.riskTrack}>
        <div className={`${styles.riskFill} ${tone}`} style={{ width: `${pct}%` }} />
      </div>
      <div className={styles.riskValue}>{pct}%</div>
    </div>
  );
}

function NumericField(props: {
  label: string;
  value: number;
  onChange: (value: number) => void;
  step?: number;
}) {
  return (
    <label className={styles.field}>
      <span>{props.label}</span>
      <input
        type="number"
        value={Number.isFinite(props.value) ? props.value : 0}
        step={props.step ?? 1}
        onChange={(event) => props.onChange(Number(event.target.value))}
      />
    </label>
  );
}

function TextField(props: { label: string; value: string; onChange: (value: string) => void }) {
  return (
    <label className={styles.field}>
      <span>{props.label}</span>
      <input type="text" value={props.value} onChange={(event) => props.onChange(event.target.value)} />
    </label>
  );
}

function SelectField(props: {
  label: string;
  value: string;
  options: string[];
  onChange: (value: string) => void;
}) {
  return (
    <label className={styles.field}>
      <span>{props.label}</span>
      <select value={props.value} onChange={(event) => props.onChange(event.target.value)}>
        {props.options.map((option) => (
          <option key={option} value={option}>
            {option}
          </option>
        ))}
      </select>
    </label>
  );
}
