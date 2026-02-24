export type Telemetry = {
  timestamp?: string;
  status?: string;
  equity_curve?: number[];
  position_map?: Record<string, number>;
  evolution_log?: string[];
  daily_update?: Record<string, unknown>;
  obsidian_export?: string;
};

export type Health = {
  status: string;
  enclave: string;
};

export type DailyUpdate = Record<string, unknown>;
export type ObsidianExportInfo = Record<string, unknown>;

function attestedHeaders(attestation?: string): Record<string, string> {
  const headers: Record<string, string> = {};
  if (attestation) {
    headers["x-attestation"] = attestation;
  }
  return headers;
}

export async function fetchHealth(baseUrl: string): Promise<Health> {
  const res = await fetch(`${baseUrl}/health`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Health request failed (${res.status})`);
  }
  return (await res.json()) as Health;
}

export async function fetchTelemetry(baseUrl: string, attestation?: string): Promise<Telemetry> {
  const res = await fetch(`${baseUrl}/telemetry`, {
    headers: attestedHeaders(attestation),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Telemetry request failed (${res.status})`);
  }
  return (await res.json()) as Telemetry;
}

export async function fetchDailyUpdate(
  baseUrl: string,
  attestation?: string,
): Promise<DailyUpdate> {
  const res = await fetch(`${baseUrl}/daily-update`, {
    headers: attestedHeaders(attestation),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Daily update request failed (${res.status})`);
  }
  return (await res.json()) as DailyUpdate;
}

export async function fetchObsidianExportInfo(
  baseUrl: string,
  attestation?: string,
): Promise<ObsidianExportInfo> {
  const res = await fetch(`${baseUrl}/obsidian-export-info`, {
    headers: attestedHeaders(attestation),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Obsidian export request failed (${res.status})`);
  }
  return (await res.json()) as ObsidianExportInfo;
}
