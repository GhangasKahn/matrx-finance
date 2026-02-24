/*
  ____  __  __ _   _ ___ _____ ___  ____   ____ _____
 / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
| |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
| |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
 \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|
*/

(function bootOmniForge() {
  "use strict";

  const numericRequestKeys = new Set([
    "nozzle_temp_c",
    "bed_temp_c",
    "ambient_temp_c",
    "humidity_rh",
    "layer_height_mm",
    "nozzle_diameter_mm",
    "line_width_mm",
    "z_height_mm",
    "progress_pct",
    "machine_max_velocity_mm_s",
    "machine_max_accel_mm_s2",
    "machine_max_volumetric_flow_mm3_s",
    "z_max_mm",
    "estimated_print_mass_at_z_max_kg",
  ]);

  const numericTuneKeys = new Set([
    "moonraker_port",
    "timeout_s",
    "speed_percent",
    "flow_percent",
    "fan_percent",
    "nozzle_target_c",
    "bed_target_c",
    "z_offset_delta_mm",
    "velocity_limit_mm_s",
    "accel_limit_mm_s2",
  ]);

  const state = {
    request: {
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
    },
    tune: {
      moonraker_host: "127.0.0.1",
      moonraker_port: 7125,
      timeout_s: 6,
      strict_apply: false,
      speed_percent: 100,
      flow_percent: 100,
      fan_percent: 70,
      z_offset_delta_mm: 0,
      include_outer_bed: false,
    },
    attestation: "",
    autoRefresh: true,
    refreshSeconds: 5,
    profile: null,
    cockpit: null,
    actions: [],
    history: [],
    meshPlan: null,
    catalog: null,
    bindings: null,
    opLog: [],
    running: {
      core: false,
      profile: false,
      apply: false,
      mesh: false,
      tune: false,
      history: false,
      catalog: false,
    },
    timerId: null,
  };

  const linkBase = `http://${window.location.hostname}:81`;
  bindQuickLinks();
  bindInputs();
  bindButtons();
  setStatus("initializing");
  writeOps("OmniForge cockpit boot sequence started.");

  void loadCatalog();
  void loadCore(false);
  void loadHistory();
  startAutoRefresh();

  function q(id) {
    return document.getElementById(id);
  }

  function qa(sel) {
    return Array.from(document.querySelectorAll(sel));
  }

  function toNumber(v, fallback = 0) {
    const n = Number(v);
    return Number.isFinite(n) ? n : fallback;
  }

  function toFixed(value, digits) {
    if (!Number.isFinite(value)) return "--";
    return Number(value).toFixed(digits);
  }

  function clamp(value, low, high) {
    return Math.max(low, Math.min(high, value));
  }

  function bindQuickLinks() {
    q("linkDash").href = `${linkBase}/`;
    q("linkViewer").href = `${linkBase}/viewer`;
    q("linkWebcam").href = `${linkBase}/cam`;
    q("linkConsole").href = `${linkBase}/console`;
    q("linkHistory").href = `${linkBase}/history`;
    q("linkKlipper").href = `${linkBase}/`;
    q("viewerFrame").src = `${linkBase}/viewer`;
    q("webcamFrame").src = `${linkBase}/cam`;
  }

  function bindInputs() {
    qa("[data-key]").forEach((el) => {
      el.addEventListener("input", () => {
        const key = el.dataset.key;
        if (!key) return;
        const raw = el.value;
        state.request[key] = numericRequestKeys.has(key) ? toNumber(raw, 0) : raw;
      });
    });

    qa("[data-tune]").forEach((el) => {
      el.addEventListener("input", () => {
        const key = el.dataset.tune;
        if (!key) return;
        const raw = el.value;
        state.tune[key] = numericTuneKeys.has(key) ? toNumber(raw, 0) : raw;
      });
    });

    q("attestationInput").addEventListener("input", (event) => {
      state.attestation = event.target.value;
    });

    q("refreshSeconds").addEventListener("input", (event) => {
      state.refreshSeconds = clamp(toNumber(event.target.value, 5), 2, 30);
      event.target.value = String(state.refreshSeconds);
      if (state.autoRefresh) {
        restartAutoRefresh();
      }
    });
  }

  function bindButtons() {
    q("refreshBtn").addEventListener("click", () => {
      void loadCore(false);
    });
    q("profileBtn").addEventListener("click", () => {
      void synthesizeProfile();
    });
    q("applyBtn").addEventListener("click", () => {
      void synthesizeAndApply();
    });
    q("gprBtn").addEventListener("click", () => {
      void planMesh();
    });
    q("manualTuneBtn").addEventListener("click", () => {
      void runManualTune();
    });
    q("historyBtn").addEventListener("click", () => {
      void loadHistory();
    });
    q("catalogBtn").addEventListener("click", () => {
      void loadCatalog();
    });
    q("clearAttestationBtn").addEventListener("click", () => {
      state.attestation = "";
      q("attestationInput").value = "";
      writeOps("Attestation token cleared.");
    });
    q("autoBtn").addEventListener("click", () => {
      state.autoRefresh = !state.autoRefresh;
      q("autoBtn").textContent = `Auto Refresh: ${state.autoRefresh ? "ON" : "OFF"}`;
      q("autoBtn").setAttribute("aria-pressed", state.autoRefresh ? "true" : "false");
      if (state.autoRefresh) {
        restartAutoRefresh();
        writeOps(`Auto refresh enabled (${state.refreshSeconds}s).`);
      } else {
        stopAutoRefresh();
        writeOps("Auto refresh disabled.");
      }
    });
    q("outerBedBtn").addEventListener("click", () => {
      state.tune.include_outer_bed = !state.tune.include_outer_bed;
      q("outerBedBtn").textContent = `Outer Bed: ${state.tune.include_outer_bed ? "ON" : "OFF"}`;
    });
    q("estopBtn").addEventListener("click", () => {
      void emergencyStop();
    });
  }

  async function api(path, method = "GET", payload = null) {
    const headers = {};
    if (state.attestation.trim()) {
      headers["x-attestation"] = state.attestation.trim();
    }
    if (payload !== null) {
      headers["content-type"] = "application/json";
    }
    const response = await fetch(`/api${path}`, {
      method,
      headers,
      body: payload === null ? undefined : JSON.stringify(payload),
      cache: "no-store",
    });
    if (!response.ok) {
      const body = await response.text().catch(() => "");
      throw new Error(`${path} failed (${response.status}) ${body.slice(0, 160)}`);
    }
    if (response.status === 204) return null;
    return response.json();
  }

  function writeOps(message) {
    const stamp = new Date().toLocaleTimeString();
    state.opLog.unshift(`${stamp}  ${message}`);
    state.opLog = state.opLog.slice(0, 120);
    renderOpsLog();
  }

  function renderOpsLog() {
    const html = state.opLog.length
      ? state.opLog.map((line) => `<div class="log-line">${escapeHtml(line)}</div>`).join("")
      : `<div class="log-line">No operations yet.</div>`;
    q("opsLog").innerHTML = html;
  }

  function setStatus(text) {
    q("statusBadge").textContent = text;
  }

  function setError(message) {
    const bar = q("errorBar");
    if (!message) {
      bar.textContent = "";
      bar.classList.add("hidden");
      return;
    }
    bar.textContent = `ERROR: ${message}`;
    bar.classList.remove("hidden");
  }

  function collectRequest() {
    return {
      ...state.request,
      line_width_mm: toNumber(state.request.line_width_mm, 0.44),
      z_height_mm: toNumber(state.request.z_height_mm, 0),
      progress_pct: clamp(toNumber(state.request.progress_pct, 0), 0, 100),
    };
  }

  function collectTune() {
    return {
      ...state.tune,
      moonraker_host: String(state.tune.moonraker_host || "127.0.0.1"),
      moonraker_port: toNumber(state.tune.moonraker_port, 7125),
      timeout_s: toNumber(state.tune.timeout_s, 6),
      strict_apply: false,
    };
  }

  async function loadCore(silent) {
    if (state.running.core) return;
    state.running.core = true;
    if (!silent) setStatus("refreshing cockpit");
    setError("");
    try {
      const payload = collectRequest();
      const [cockpit, actionSet] = await Promise.all([
        api("/screen/cockpit_state", "POST", payload),
        api("/screen/recommend_actions", "POST", payload),
      ]);
      state.cockpit = cockpit;
      state.actions = actionSet.actions || [];
      renderCockpit();
      renderActions();
      if (!silent) setStatus("cockpit ready");
      writeOps(`Core refresh completed (${state.actions.length} actions).`);
    } catch (error) {
      const msg = error instanceof Error ? error.message : "core refresh failed";
      setError(msg);
      setStatus("error");
      writeOps(msg);
    } finally {
      state.running.core = false;
    }
  }

  async function loadCatalog() {
    if (state.running.catalog) return;
    state.running.catalog = true;
    setStatus("loading catalog");
    setError("");
    try {
      const [catalog, bindings] = await Promise.all([
        api("/screen/feature_catalog"),
        api("/screen/panel_bindings"),
      ]);
      state.catalog = catalog;
      state.bindings = bindings;
      renderCatalog();
      setStatus("catalog ready");
      writeOps("Feature catalog and panel bindings loaded.");
    } catch (error) {
      const msg = error instanceof Error ? error.message : "catalog load failed";
      setError(msg);
      setStatus("error");
      writeOps(msg);
    } finally {
      state.running.catalog = false;
    }
  }

  async function loadHistory() {
    if (state.running.history) return;
    state.running.history = true;
    setStatus("loading action history");
    setError("");
    try {
      const payload = await api("/screen/action_history?limit=40");
      state.history = payload.history || [];
      renderHistory();
      setStatus("history ready");
      writeOps(`History refreshed (${state.history.length} rows).`);
    } catch (error) {
      const msg = error instanceof Error ? error.message : "history load failed";
      setError(msg);
      setStatus("error");
      writeOps(msg);
    } finally {
      state.running.history = false;
    }
  }

  async function synthesizeProfile() {
    if (state.running.profile) return;
    state.running.profile = true;
    setStatus("synthesizing profile");
    setError("");
    try {
      state.profile = await api("/optimize/profile", "POST", collectRequest());
      renderProfile();
      setStatus("profile ready");
      writeOps(`Profile synthesized: quality=${toFixed(state.profile.quality_score, 2)}.`);
    } catch (error) {
      const msg = error instanceof Error ? error.message : "profile synthesis failed";
      setError(msg);
      setStatus("error");
      writeOps(msg);
    } finally {
      state.running.profile = false;
    }
  }

  async function synthesizeAndApply() {
    if (state.running.apply) return;
    state.running.apply = true;
    setStatus("synthesizing + applying");
    setError("");
    try {
      const payload = {
        ...collectRequest(),
        ...collectTune(),
        min_quality_score: 65,
      };
      const result = await api("/optimize/profile/apply", "POST", payload);
      state.profile = result.profile || null;
      renderProfile(result);
      setStatus("profile applied");
      writeOps(
        `Profile apply ${result.apply.status} (${result.apply.applied_commands} commands, ${result.apply.error_count} errors).`,
      );
      await Promise.all([loadCore(true), loadHistory()]);
    } catch (error) {
      const msg = error instanceof Error ? error.message : "profile apply failed";
      setError(msg);
      setStatus("error");
      writeOps(msg);
    } finally {
      state.running.apply = false;
    }
  }

  async function planMesh() {
    if (state.running.mesh) return;
    state.running.mesh = true;
    setStatus("planning GPR mesh");
    setError("");
    try {
      const meshPayload = {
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
      state.meshPlan = await api("/optimize/bed_mesh_gpr", "POST", meshPayload);
      renderMesh();
      setStatus("mesh ready");
      writeOps(
        `GPR plan built (${state.meshPlan.planned_probe_points.length} sparse probes).`,
      );
    } catch (error) {
      const msg = error instanceof Error ? error.message : "mesh planning failed";
      setError(msg);
      setStatus("error");
      writeOps(msg);
    } finally {
      state.running.mesh = false;
    }
  }

  async function runManualTune() {
    if (state.running.tune) return;
    state.running.tune = true;
    setStatus("applying manual tune");
    setError("");
    try {
      const result = await api("/screen/manual_tune", "POST", collectTune());
      setStatus("manual tune applied");
      writeOps(
        `Manual tune ${result.apply.status} (${result.apply.applied_commands} commands).`,
      );
      await Promise.all([loadCore(true), loadHistory()]);
    } catch (error) {
      const msg = error instanceof Error ? error.message : "manual tune failed";
      setError(msg);
      setStatus("error");
      writeOps(msg);
    } finally {
      state.running.tune = false;
    }
  }

  async function executeAction(actionId) {
    setStatus(`executing ${actionId}`);
    setError("");
    try {
      const payload = {
        ...collectRequest(),
        ...collectTune(),
        action_id: actionId,
      };
      const result = await api("/screen/execute_action", "POST", payload);
      writeOps(
        `Action ${actionId}: ${result.apply.status} (${result.apply.applied_commands} commands).`,
      );
      await Promise.all([loadCore(true), loadHistory()]);
      setStatus("action complete");
    } catch (error) {
      const msg = error instanceof Error ? error.message : `action ${actionId} failed`;
      setError(msg);
      setStatus("error");
      writeOps(msg);
    }
  }

  async function emergencyStop() {
    const ok = window.confirm(
      "Send emergency stop? This will attempt M112 through OmniForge action execution.",
    );
    if (!ok) return;
    setStatus("emergency stop request");
    try {
      await executeAction("emergency_stop");
    } catch (error) {
      const msg = error instanceof Error ? error.message : "emergency stop failed";
      setError(msg);
      writeOps(`Emergency stop fallback required: ${msg}`);
    }
  }

  function renderCockpit() {
    const c = state.cockpit;
    if (!c) return;
    const health = toNumber(c.scores.overall_health, 0);
    const risk = toNumber(c.scores.overall_risk, 0);
    const quality = toNumber(c.scores.quality_score, 0);
    const confidence = state.profile ? toNumber(state.profile.confidence, 0) * 100 : null;

    q("mHealth").textContent = `${toFixed(health, 1)}%`;
    q("mHealthState").textContent = health >= 88 ? "Nominal" : health >= 70 ? "Watch" : "Critical";
    q("mRisk").textContent = toFixed(risk, 2);
    q("mQuality").textContent = toFixed(quality, 2);
    q("mConfidence").textContent = confidence === null ? "--" : `${toFixed(confidence, 1)}%`;
    q("mProgress").textContent = `${toFixed(toNumber(state.request.progress_pct, 0), 1)}%`;

    setRisk("riskOverall", "riskOverallVal", risk);
    setRisk("riskThermal", "riskThermalVal", toNumber(c.scores.thermal_risk, 0));
    setRisk("riskHumidity", "riskHumidityVal", toNumber(c.scores.humidity_risk, 0));
    setRisk("riskResonance", "riskResonanceVal", toNumber(c.scores.resonance_risk, 0));

    const thermal = c.panels.thermal_twin;
    const kin = c.panels.kinematic_envelope;
    q("twinMetrics").innerHTML = [
      chip("Nozzle", `${toFixed(thermal.nozzle_temp_c, 1)} C`),
      chip("Bed", `${toFixed(thermal.bed_temp_c, 1)} C`),
      chip("Fan", `${toFixed(thermal.fan_speed_percent, 0)} %`),
      chip("Dyn Z", `${toFixed(thermal.dynamic_z_offset_mm, 4)} mm`),
      chip("Print Speed", `${toFixed(kin.print_speed_mm_s, 1)} mm/s`),
      chip("Accel", `${toFixed(kin.print_accel_mm_s2, 0)} mm/s2`),
      chip("Shaper X", `${toFixed(kin.shaper_x_hz, 2)} Hz`),
      chip("Shaper Y", `${toFixed(kin.shaper_y_hz, 2)} Hz`),
    ].join("");
  }

  function renderActions() {
    const host = q("actionGrid");
    if (!state.actions.length) {
      host.innerHTML = `<div class="action-card">No recommendations yet. Refresh core state to synthesize action matrix.</div>`;
      return;
    }
    host.innerHTML = state.actions
      .map((action) => {
        const commands = (action.commands || []).map((line) => escapeHtml(line)).join("\n");
        return `
          <article class="action-card">
            <div class="action-head">
              <h3>${escapeHtml(action.title)}</h3>
              <span class="priority">P${escapeHtml(String(action.priority))}</span>
            </div>
            <p>${escapeHtml(action.reason)}</p>
            <pre class="code">${commands}</pre>
            <button class="btn btn-primary" data-action-id="${escapeHtml(action.action_id)}">Execute</button>
          </article>
        `;
      })
      .join("");
    qa("[data-action-id]").forEach((button) => {
      button.addEventListener("click", () => {
        void executeAction(button.dataset.actionId);
      });
    });
  }

  function renderProfile(applyResult = null) {
    if (!state.profile) {
      q("profileMetrics").innerHTML = "";
      q("profileCmds").textContent = "No profile synthesized yet.";
      q("profileNotes").innerHTML = "";
      q("applyResult").textContent = "";
      return;
    }
    const p = state.profile;
    q("profileMetrics").innerHTML = [
      chip("Quality", toFixed(p.quality_score, 2)),
      chip("Confidence", `${toFixed(toNumber(p.confidence, 0) * 100, 1)}%`),
      chip("Risk Level", String(p.risk_level)),
      chip("Flow", toFixed(p.extrusion_factor, 4)),
      chip("VFlow", `${toFixed(p.volumetric_flow_mm3_s, 2)} mm3/s`),
      chip("Dyn Z", `${toFixed(p.dynamic_z_offset_mm, 4)} mm`),
    ].join("");
    q("profileCmds").textContent = [
      p.set_input_shaper_cmd,
      p.set_flow_cmd,
      p.set_z_offset_cmd,
    ].join("\n");
    q("profileNotes").innerHTML = (p.notes || [])
      .map((note) => `<li>${escapeHtml(note)}</li>`)
      .join("");
    if (applyResult) {
      q("applyResult").textContent = `Live Apply: ${applyResult.apply.status} (${applyResult.apply.applied_commands} commands, ${applyResult.apply.error_count} errors)`;
    } else {
      q("applyResult").textContent = "";
    }
  }

  function renderMesh() {
    if (!state.meshPlan) {
      q("meshMetrics").innerHTML = "";
      q("meshPreview").textContent = "No GPR mesh plan generated yet.";
      return;
    }
    const m = state.meshPlan;
    q("meshMetrics").innerHTML = [
      chip("Sparse Probes", String((m.planned_probe_points || []).length)),
      chip("Sigma", String(m.confidence_sigma)),
      chip(
        "Predicted Surface",
        m.predicted_fraction !== undefined
          ? `${toFixed(toNumber(m.predicted_fraction, 0) * 100, 1)}%`
          : "n/a",
      ),
      chip(
        "Predictions",
        m.mesh_predictions ? String(m.mesh_predictions.length) : "n/a",
      ),
    ].join("");
    q("meshPreview").textContent = JSON.stringify(
      (m.planned_probe_points || []).slice(0, 20),
      null,
      2,
    );
  }

  function renderHistory() {
    const host = q("historyLog");
    if (!state.history.length) {
      host.innerHTML = `<div class="log-line">No action history loaded.</div>`;
      return;
    }
    host.innerHTML = state.history
      .map((entry) => {
        const ts = new Date(entry.ts_utc);
        const when = Number.isNaN(ts.valueOf()) ? entry.ts_utc : ts.toLocaleString();
        return `
          <div class="history-row">
            <div><strong>${escapeHtml(entry.action_id)}</strong> · ${escapeHtml(entry.status)}</div>
            <div>${escapeHtml(when)}</div>
            <div>${escapeHtml(String(entry.command_count))} cmds · ${escapeHtml(String(entry.error_count))} errors</div>
          </div>
        `;
      })
      .join("");
  }

  function renderCatalog() {
    const catalogHost = q("catalogView");
    const bindingHost = q("bindingView");
    if (!state.catalog) {
      catalogHost.innerHTML = `<div class="log-line">Catalog not loaded.</div>`;
    } else {
      const moduleTags = (state.catalog.modules || [])
        .map((module) => `<span class="module-tag">${escapeHtml(module.title)}</span>`)
        .join("");
      catalogHost.innerHTML = `
        <div class="log-line"><strong>${escapeHtml(state.catalog.stack_name)}</strong> · ${escapeHtml(state.catalog.mission_mode)}</div>
        <div>${moduleTags}</div>
      `;
    }

    if (!state.bindings || !state.bindings.bindings || !state.bindings.bindings.length) {
      bindingHost.innerHTML = `<div class="log-line">Panel bindings not loaded.</div>`;
    } else {
      bindingHost.innerHTML = state.bindings.bindings
        .slice(0, 40)
        .map(
          (binding) => `
          <div class="binding-row">
            <div>P${escapeHtml(String(binding.page_id))} / C${escapeHtml(String(binding.component_id))}</div>
            <div>${escapeHtml(binding.title)}</div>
            <div>${binding.critical ? "CRITICAL" : "NORMAL"}</div>
          </div>
        `,
        )
        .join("");
    }
  }

  function setRisk(fillId, valId, risk) {
    const pct = Math.round(clamp(toNumber(risk, 0), 0, 1) * 100);
    q(fillId).style.width = `${pct}%`;
    q(valId).textContent = `${pct}%`;
  }

  function chip(label, value) {
    return `<article class="chip"><span>${escapeHtml(label)}</span><strong>${escapeHtml(String(value))}</strong></article>`;
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/\"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function startAutoRefresh() {
    if (!state.autoRefresh) return;
    if (state.timerId !== null) return;
    state.timerId = window.setInterval(() => {
      void loadCore(true);
    }, state.refreshSeconds * 1000);
  }

  function stopAutoRefresh() {
    if (state.timerId !== null) {
      window.clearInterval(state.timerId);
      state.timerId = null;
    }
  }

  function restartAutoRefresh() {
    stopAutoRefresh();
    startAutoRefresh();
  }
})();
