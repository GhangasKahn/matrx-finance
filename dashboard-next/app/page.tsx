"use client";

import { useEffect, useMemo, useState } from "react";
import {
  fetchDailyUpdate,
  fetchHealth,
  fetchObsidianExportInfo,
  fetchTelemetry,
  type DailyUpdate,
  type Health,
  type ObsidianExportInfo,
  type Telemetry,
} from "../lib/api";

export default function HomePage() {
  const apiBase = process.env.NEXT_PUBLIC_LEGIONFORGE_API ?? "http://localhost:9001";
  const [attestation, setAttestation] = useState("");
  const [health, setHealth] = useState<Health | null>(null);
  const [telemetry, setTelemetry] = useState<Telemetry | null>(null);
  const [dailyUpdate, setDailyUpdate] = useState<DailyUpdate | null>(null);
  const [obsidianInfo, setObsidianInfo] = useState<ObsidianExportInfo | null>(null);
  const [error, setError] = useState("");
  const [refreshSeconds, setRefreshSeconds] = useState(10);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [loading, setLoading] = useState(false);

  const equityLatest = useMemo(() => {
    const curve = telemetry?.equity_curve ?? [];
    return curve.length > 0 ? curve[curve.length - 1] : null;
  }, [telemetry]);

  async function loadAll(): Promise<void> {
    setLoading(true);
    setError("");
    try {
      const att = attestation.trim() || undefined;
      const [healthPayload, telemetryPayload, dailyPayload, obsidianPayload] = await Promise.all([
        fetchHealth(apiBase),
        fetchTelemetry(apiBase, att),
        fetchDailyUpdate(apiBase, att),
        fetchObsidianExportInfo(apiBase, att),
      ]);
      setHealth(healthPayload);
      setTelemetry(telemetryPayload);
      setDailyUpdate(dailyPayload);
      setObsidianInfo(obsidianPayload);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!autoRefresh) {
      return;
    }
    const intervalMs = Math.max(2, refreshSeconds) * 1000;
    const id = setInterval(() => {
      void loadAll();
    }, intervalMs);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoRefresh, refreshSeconds, attestation, apiBase]);

  return (
    <main style={{ maxWidth: 1120, margin: "0 auto", padding: "24px 16px", fontFamily: "system-ui" }}>
      <h1 style={{ marginBottom: 8 }}>LegionForge Trading Telemetry</h1>
      <p style={{ marginTop: 0, color: "#666" }}>
        Read-only attested dashboard for strategy evolution and portfolio state.
      </p>

      <section style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", marginBottom: 16 }}>
        <div style={{ border: "1px solid #ddd", borderRadius: 10, padding: 12 }}>
          <div style={{ color: "#666", fontSize: 12 }}>API Base</div>
          <div>{apiBase}</div>
        </div>
        <div style={{ border: "1px solid #ddd", borderRadius: 10, padding: 12 }}>
          <div style={{ color: "#666", fontSize: 12 }}>Enclave</div>
          <div>{health?.enclave ?? "-"}</div>
        </div>
        <div style={{ border: "1px solid #ddd", borderRadius: 10, padding: 12 }}>
          <div style={{ color: "#666", fontSize: 12 }}>Service Health</div>
          <div>{health?.status ?? "-"}</div>
        </div>
        <div style={{ border: "1px solid #ddd", borderRadius: 10, padding: 12 }}>
          <div style={{ color: "#666", fontSize: 12 }}>Latest Equity</div>
          <div>{equityLatest ?? "-"}</div>
        </div>
      </section>

      <section style={{ border: "1px solid #ddd", borderRadius: 10, padding: 12, marginBottom: 16 }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
          <input
            value={attestation}
            onChange={(e) => setAttestation(e.target.value)}
            placeholder="Attestation token (optional in dev)"
            style={{ flex: "1 1 420px", minWidth: 260, padding: 8, borderRadius: 6, border: "1px solid #ccc" }}
          />
          <label style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
            />
            Auto-refresh
          </label>
          <input
            type="number"
            min={2}
            step={1}
            value={refreshSeconds}
            onChange={(e) => setRefreshSeconds(Number(e.target.value) || 10)}
            style={{ width: 92, padding: 8, borderRadius: 6, border: "1px solid #ccc" }}
          />
          <button onClick={() => void loadAll()} style={{ padding: "8px 12px", borderRadius: 6 }}>
            {loading ? "Loading..." : "Refresh"}
          </button>
        </div>
        {error ? <p style={{ color: "#b00020", marginBottom: 0 }}>{error}</p> : null}
      </section>

      <section style={{ display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))" }}>
        <article style={{ border: "1px solid #ddd", borderRadius: 10, padding: 12 }}>
          <h2 style={{ marginTop: 0 }}>Telemetry</h2>
          <pre style={{ whiteSpace: "pre-wrap", wordBreak: "break-word" }}>
            {JSON.stringify(telemetry ?? { status: "pending" }, null, 2)}
          </pre>
        </article>

        <article style={{ border: "1px solid #ddd", borderRadius: 10, padding: 12 }}>
          <h2 style={{ marginTop: 0 }}>Daily Update</h2>
          <pre style={{ whiteSpace: "pre-wrap", wordBreak: "break-word" }}>
            {JSON.stringify(dailyUpdate ?? { status: "pending" }, null, 2)}
          </pre>
        </article>

        <article style={{ border: "1px solid #ddd", borderRadius: 10, padding: 12 }}>
          <h2 style={{ marginTop: 0 }}>Obsidian Export</h2>
          <pre style={{ whiteSpace: "pre-wrap", wordBreak: "break-word" }}>
            {JSON.stringify(obsidianInfo ?? { status: "pending" }, null, 2)}
          </pre>
        </article>
      </section>
    </main>
  );
}
