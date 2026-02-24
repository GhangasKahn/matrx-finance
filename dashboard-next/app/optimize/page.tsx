"use client";

/*
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|
*/

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  fetchGprBedMesh,
  fetchOptimizeProfileApply,
  fetchOptimizeProfile,
  type BedMeshRequest,
  type BedMeshResponse,
  type OptimizeProfileApplyResponse,
  type OptimizeProfileRequest,
  type OptimizeProfileResponse,
} from "../../lib/api";

const defaultRequest: OptimizeProfileRequest = {
  material: "PLA",
  nozzle_temp_c: 215,
  bed_temp_c: 60,
  ambient_temp_c: 25,
  humidity_rh: 35,
  layer_height_mm: 0.2,
  nozzle_diameter_mm: 0.4,
  line_width_mm: 0.44,
  z_height_mm: 8,
  target: "balanced",
  machine_max_velocity_mm_s: 500,
  machine_max_accel_mm_s2: 12000,
  machine_max_volumetric_flow_mm3_s: 26,
  z_max_mm: 225,
  estimated_print_mass_at_z_max_kg: 0.35,
};

const defaultBedMeshRequest: BedMeshRequest = {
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

export default function OptimizePage() {
  const [attestation, setAttestation] = useState("");
  const [request, setRequest] = useState<OptimizeProfileRequest>(defaultRequest);
  const [response, setResponse] = useState<OptimizeProfileResponse | null>(null);
  const [applyResponse, setApplyResponse] = useState<OptimizeProfileApplyResponse | null>(null);
  const [bedMesh, setBedMesh] = useState<BedMeshResponse | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [applyLoading, setApplyLoading] = useState(false);
  const [meshLoading, setMeshLoading] = useState(false);
  const apiBase = process.env.NEXT_PUBLIC_LEGIONFORGE_API ?? "http://localhost:9001";
  const moonrakerHost = process.env.NEXT_PUBLIC_MOONRAKER_HOST ?? "127.0.0.1";
  const moonrakerPort = Number(process.env.NEXT_PUBLIC_MOONRAKER_PORT ?? "7125");
  const confidencePct = useMemo(
    () => (response ? Math.round(response.confidence * 10000) / 100 : null),
    [response],
  );

  function update<K extends keyof OptimizeProfileRequest>(key: K, value: OptimizeProfileRequest[K]) {
    setRequest((prev) => ({ ...prev, [key]: value }));
  }

  async function onOptimize() {
    setLoading(true);
    setError("");
    try {
      const data = await fetchOptimizeProfile(apiBase, request, attestation || undefined);
      setResponse(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "unknown error");
    } finally {
      setLoading(false);
    }
  }

  async function onPlanMesh() {
    setMeshLoading(true);
    setError("");
    try {
      const mesh = await fetchGprBedMesh(apiBase, defaultBedMeshRequest, attestation || undefined);
      setBedMesh(mesh);
    } catch (err) {
      setError(err instanceof Error ? err.message : "unknown error");
    } finally {
      setMeshLoading(false);
    }
  }

  async function onApplyLive() {
    setApplyLoading(true);
    setError("");
    try {
      const result = await fetchOptimizeProfileApply(
        apiBase,
        {
          ...request,
          moonraker_host: moonrakerHost,
          moonraker_port: moonrakerPort,
          timeout_s: 6,
          min_quality_score: 65,
          strict_apply: false,
        },
        attestation || undefined,
      );
      setApplyResponse(result);
      setResponse(result.profile);
    } catch (err) {
      setError(err instanceof Error ? err.message : "unknown error");
    } finally {
      setApplyLoading(false);
    }
  }

  return (
    <main
      style={{
        minHeight: "100dvh",
        padding: 24,
        color: "#101215",
        background:
          "radial-gradient(1200px 600px at 100% 0%, #d3ece1 0%, rgba(211,236,225,0) 65%), linear-gradient(180deg, #f7fbf9 0%, #eef5f2 100%)",
        fontFamily: "'IBM Plex Sans', sans-serif",
      }}
    >
      <section
        style={{
          maxWidth: 1080,
          margin: "0 auto",
          background: "#ffffffea",
          border: "1px solid #0d2f27",
          borderRadius: 14,
          padding: 20,
          boxShadow: "0 18px 45px rgba(0, 0, 0, 0.10)",
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
          <h1 style={{ margin: 0 }}>OmniForge Physics Optimizer</h1>
          <div style={{ display: "flex", gap: 12 }}>
            <Link href="/display" style={{ color: "#0d2f27", fontWeight: 700 }}>
              Display Stack
            </Link>
            <Link href="/" style={{ color: "#0d2f27", fontWeight: 700 }}>
              Telemetry
            </Link>
          </div>
        </div>
        <p style={{ marginTop: 8 }}>
          Deterministic profile synthesis from resonance, volumetric flow, thermal expansion, and humidity constraints.
        </p>

        <textarea
          value={attestation}
          onChange={(e) => setAttestation(e.target.value)}
          placeholder="Optional attestation JSON for zero-trust mode"
          style={{ width: "100%", minHeight: 90, padding: 10, borderRadius: 8, border: "1px solid #9fb2ac" }}
        />

        <div
          style={{
            marginTop: 16,
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
            gap: 12,
          }}
        >
          <label>
            Material
            <select value={request.material} onChange={(e) => update("material", e.target.value)}>
              <option value="PLA">PLA</option>
              <option value="PETG">PETG</option>
            </select>
          </label>
          <label>
            Target
            <select
              value={request.target}
              onChange={(e) => update("target", e.target.value as OptimizeProfileRequest["target"])}
            >
              <option value="quality">quality</option>
              <option value="balanced">balanced</option>
              <option value="speed">speed</option>
            </select>
          </label>
          <NumberField label="Nozzle Temp (C)" value={request.nozzle_temp_c} onChange={(v) => update("nozzle_temp_c", v)} />
          <NumberField label="Bed Temp (C)" value={request.bed_temp_c} onChange={(v) => update("bed_temp_c", v)} />
          <NumberField label="Ambient Temp (C)" value={request.ambient_temp_c} onChange={(v) => update("ambient_temp_c", v)} />
          <NumberField label="Humidity RH (%)" value={request.humidity_rh} onChange={(v) => update("humidity_rh", v)} />
          <NumberField label="Layer Height (mm)" value={request.layer_height_mm} onChange={(v) => update("layer_height_mm", v)} />
          <NumberField label="Nozzle Dia (mm)" value={request.nozzle_diameter_mm} onChange={(v) => update("nozzle_diameter_mm", v)} />
          <NumberField label="Line Width (mm)" value={request.line_width_mm ?? 0.44} onChange={(v) => update("line_width_mm", v)} />
          <NumberField label="Current Z (mm)" value={request.z_height_mm} onChange={(v) => update("z_height_mm", v)} />
          <NumberField
            label="Max Velocity (mm/s)"
            value={request.machine_max_velocity_mm_s}
            onChange={(v) => update("machine_max_velocity_mm_s", v)}
          />
          <NumberField
            label="Max Accel (mm/s²)"
            value={request.machine_max_accel_mm_s2}
            onChange={(v) => update("machine_max_accel_mm_s2", v)}
          />
          <NumberField
            label="Max VFlow (mm³/s)"
            value={request.machine_max_volumetric_flow_mm3_s}
            onChange={(v) => update("machine_max_volumetric_flow_mm3_s", v)}
          />
          <NumberField label="Z Max (mm)" value={request.z_max_mm} onChange={(v) => update("z_max_mm", v)} />
          <NumberField
            label="Print Mass @ Zmax (kg)"
            value={request.estimated_print_mass_at_z_max_kg}
            onChange={(v) => update("estimated_print_mass_at_z_max_kg", v)}
          />
        </div>

        <button
          onClick={onOptimize}
          disabled={loading}
          style={{
            marginTop: 18,
            border: "none",
            borderRadius: 10,
            padding: "10px 18px",
            fontWeight: 700,
            background: "#0d2f27",
            color: "#ffffff",
            cursor: "pointer",
          }}
        >
          {loading ? "Synthesizing..." : "Synthesize Profile"}
        </button>
        <button
          onClick={onPlanMesh}
          disabled={meshLoading}
          style={{
            marginTop: 18,
            marginLeft: 10,
            border: "1px solid #0d2f27",
            borderRadius: 10,
            padding: "10px 18px",
            fontWeight: 700,
            background: "#f4faf7",
            color: "#0d2f27",
            cursor: "pointer",
          }}
        >
          {meshLoading ? "Planning..." : "Plan 10-Point GPR Mesh"}
        </button>
        <button
          onClick={onApplyLive}
          disabled={applyLoading}
          style={{
            marginTop: 18,
            marginLeft: 10,
            border: "none",
            borderRadius: 10,
            padding: "10px 18px",
            fontWeight: 700,
            background: "#0f1720",
            color: "#ecfff7",
            cursor: "pointer",
          }}
        >
          {applyLoading ? "Applying..." : "Synthesize + Apply Live"}
        </button>

        {error ? <p style={{ color: "#ab1f1f" }}>{error}</p> : null}

        {response ? (
          <section style={{ marginTop: 20 }}>
            <h2 style={{ marginBottom: 8 }}>Profile Output</h2>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
                gap: 10,
              }}
            >
              <Card title="Quality Score" value={`${response.quality_score.toFixed(2)} / 100`} />
              <Card title="Model Confidence" value={`${confidencePct}%`} />
              <Card title="Risk" value={response.risk_level} />
              <Card title="Print Speed" value={`${response.print_speed_mm_s} mm/s`} />
              <Card title="Print Accel" value={`${response.print_accel_mm_s2} mm/s²`} />
              <Card title="Volumetric Flow" value={`${response.volumetric_flow_mm3_s} mm³/s`} />
              <Card title="Shaper X" value={`${response.input_shaper_freq_x_hz} Hz`} />
              <Card title="Shaper Y" value={`${response.input_shaper_freq_y_hz} Hz`} />
              <Card title="Fan" value={`${response.fan_speed_percent}%`} />
              <Card title="Extrusion Factor" value={response.extrusion_factor.toString()} />
              <Card title="Dynamic Z Offset" value={`${response.dynamic_z_offset_mm} mm`} />
            </div>

            <h3 style={{ marginTop: 14 }}>Generated G-code</h3>
            <pre style={{ background: "#0f1720", color: "#d7f9ef", padding: 12, borderRadius: 8 }}>
{response.set_input_shaper_cmd}
{`\n`}{response.set_flow_cmd}
{`\n`}{response.set_z_offset_cmd}
            </pre>

            <h3>Notes</h3>
            <ul>
              {response.notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          </section>
        ) : null}
        {bedMesh ? (
          <section style={{ marginTop: 16 }}>
            <h2 style={{ marginBottom: 8 }}>GPR Probe Plan</h2>
            <p>
              Planned sparse probes: {bedMesh.planned_probe_points.length} points
              {" | "}Confidence Sigma: {bedMesh.confidence_sigma}
            </p>
            <pre style={{ background: "#f1f8f5", borderRadius: 8, padding: 10 }}>
{JSON.stringify(bedMesh.planned_probe_points, null, 2)}
            </pre>
          </section>
        ) : null}
        {applyResponse ? (
          <section style={{ marginTop: 16 }}>
            <h2 style={{ marginBottom: 8 }}>Live Apply Result</h2>
            <p>
              Status: {applyResponse.apply.status}
              {" | "}Applied Commands: {applyResponse.apply.applied_commands}
              {" | "}Errors: {applyResponse.apply.error_count}
            </p>
            <p>
              Quality Gate: score {applyResponse.quality_gate.quality_score.toFixed(2)}
              {" / "}threshold {applyResponse.quality_gate.min_quality_score.toFixed(2)}
              {" | "}scale {applyResponse.quality_gate.applied_limit_scale.toFixed(2)}
            </p>
            {applyResponse.apply.error_count > 0 ? (
              <pre style={{ background: "#fff5f5", borderRadius: 8, padding: 10 }}>
{JSON.stringify(applyResponse.apply.errors, null, 2)}
              </pre>
            ) : null}
          </section>
        ) : null}
      </section>
    </main>
  );
}

function Card(props: { title: string; value: string }) {
  return (
    <div style={{ border: "1px solid #c4d2cd", borderRadius: 10, padding: 10, background: "#f7fbf8" }}>
      <div style={{ fontSize: 13, color: "#34423f" }}>{props.title}</div>
      <div style={{ fontSize: 19, fontWeight: 700 }}>{props.value}</div>
    </div>
  );
}

function NumberField(props: { label: string; value: number; onChange: (v: number) => void }) {
  return (
    <label style={{ display: "flex", flexDirection: "column", gap: 5 }}>
      <span>{props.label}</span>
      <input
        type="number"
        value={props.value}
        onChange={(e) => props.onChange(Number(e.target.value))}
        style={{ padding: "8px 10px", borderRadius: 8, border: "1px solid #9fb2ac" }}
      />
    </label>
  );
}
