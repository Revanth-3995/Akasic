/* Akasic-Hybrid Console Shell & View Controller (Step 3 + Ready for Step 4) */
(function () {
  "use strict";

  const state = {
    mode: "demo",
    view: "studio",
    theme: localStorage.getItem("akasic_theme") || "dark",
    presentMode: false,
    catalog: { categories: [], commands: [], tours: {} },
    activeCommandId: "hybrid_predictive_safety",
    activeStudioTab: "results",
    lastRun: null,
    crashHistory: [],
    activeTour: null,
    tourIndex: 0,
    demoState: null,
    preflight: null,
  };

  function $(id) {
    return document.getElementById(id);
  }

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showToast(msg, ms = 2800) {
    const el = $("toastBanner");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(el._timer);
    el._timer = setTimeout(() => el.classList.remove("show"), ms);
  }

  async function apiJson(url, opts) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...opts,
    });
    const text = await resp.text();
    let data = {};
    try {
      data = text ? JSON.parse(text) : {};
    } catch (_) {
      throw new Error(`HTTP ${resp.status}: ${text.slice(0, 140)}`);
    }
    if (!resp.ok) {
      throw new Error(data.detail || `HTTP ${resp.status}`);
    }
    return data;
  }

  function applyTheme(t) {
    state.theme = t;
    document.documentElement.setAttribute("data-theme", t);
    localStorage.setItem("akasic_theme", t);
    if ($("btnThemeToggle")) {
      $("btnThemeToggle").textContent = t === "dark" ? "Light" : "Dark";
    }
  }

  function togglePresent() {
    state.presentMode = !state.presentMode;
    document.body.classList.toggle("present-mode", state.presentMode);
    showToast(state.presentMode ? "Presentation mode ON (>=18px)" : "Presentation mode OFF");
  }

  function switchMode(mode) {
    state.mode = mode;
    $("modeBtnDemo").classList.toggle("active", mode === "demo");
    $("modeBtnWorkspace").classList.toggle("active", mode === "workspace");
    $("demoNavGroup").style.display = mode === "demo" ? "" : "none";
    $("workspaceNavGroup").style.display = mode === "workspace" ? "" : "none";
    switchView(mode === "demo" ? "studio" : "workspace");
  }

  function switchView(viewId) {
    state.view = viewId;
    document.querySelectorAll(".view-section").forEach((s) => s.classList.remove("active"));
    const target = $(`view-${viewId}`);
    if (target) target.classList.add("active");

    document.querySelectorAll(".nav-item[data-view]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-view") === viewId);
    });

    const activeBtn = document.querySelector(`.nav-item[data-view="${viewId}"] .nav-label`);
    if ($("activeViewTitle")) {
      $("activeViewTitle").textContent = activeBtn ? activeBtn.textContent : viewId;
    }

    if (viewId === "overview") loadOverview();
    if (viewId === "planner") loadPlannerLab();
    if (viewId === "storage") loadStorageLab();
    if (viewId === "map") loadFleetMap();
    if (viewId === "benchmarks") loadBenchmarks();
    if (viewId === "verification") loadVerification();
    if (viewId === "schema") loadSchema();
  }

  function updateHudAndHealth(st, pf) {
    if (pf) state.preflight = pf;
    if (st) state.demoState = st;

    const ready = pf ? pf.ready : !!(st && st.conventional_status && st.conventional_status.ready);
    const dot = $("healthDot");
    if (dot) {
      dot.classList.remove("ok", "err");
      dot.classList.add(ready ? "ok" : "err");
    }

    const lsn = st ? st.wal_lsn : (pf && pf.akasic ? pf.akasic.wal_lsn : "--");
    if ($("healthText")) $("healthText").textContent = ready ? `READY · LSN ${lsn}` : "CHECK PREFLIGHT";
    const hit = st ? (Number(st.buffer_hit_rate) * 100).toFixed(1) : (pf && pf.akasic ? (Number(pf.akasic.buffer_hit_rate) * 100).toFixed(1) : "--");
    if ($("topHitText")) $("topHitText").textContent = `Hit: ${hit}%`;

    if (st) {
      if ($("hudLsn")) $("hudLsn").textContent = String(st.wal_lsn);
      if ($("hudBuffer")) $("hudBuffer").textContent = `${st.allocated_pages}/${st.pool_size_frames} frames (${hit}%)`;
      const totalRows = Object.values(st.tables || {}).reduce((a, b) => a + Number(b || 0), 0);
      const totalEdges = Object.values(st.graph_topology || {}).reduce((a, g) => a + Number(g.static_edges || 0) + Number(g.delta_edges || 0), 0);
      const totalVecs = Object.values(st.vector_indexes || {}).reduce((a, v) => a + Number(v.total_vectors || 0), 0);
      if ($("hudRows")) $("hudRows").textContent = totalRows.toLocaleString();
      if ($("hudEdges")) $("hudEdges").textContent = totalEdges.toLocaleString();
      if ($("hudVectors")) $("hudVectors").textContent = totalVecs.toLocaleString();

      const cs = st.conventional_status || {};
      const gPid = cs.graph_worker && cs.graph_worker.pid ? `PID ${cs.graph_worker.pid}` : "offline";
      const vPid = cs.vector_worker && cs.vector_worker.pid ? `PID ${cs.vector_worker.pid}` : "offline";
      if ($("hudWorkers")) $("hudWorkers").textContent = `Graph(${gPid}) · Vector(${vPid})`;
      const hw = st.hardware || {};
      if ($("hudHardware")) $("hudHardware").textContent = `${hw.physical_cores || 10}C/${hw.logical_cores || 12}T · ${hw.ram_gb || 15.7} GB`;

      renderConnectedSystems(cs);
      if (st.crash_history && st.crash_history.length && !state.crashHistory.length) {
        state.crashHistory = st.crash_history;
      }
    }
  }

  function renderConnectedSystems(cs) {
    const box = $("connectedSystemsBox");
    if (!box) return;
    const gw = (cs && cs.graph_worker) || {};
    const vw = (cs && cs.vector_worker) || {};
    const sq = (cs && cs.sqlite) || {};
    box.innerHTML = `
      <div class="sys-row"><span><strong>Akasic-Hybrid</strong> (In-Process)</span><span class="prov-badge prov-live">READY</span></div>
      <div class="sys-row"><span><strong>SQLite</strong> v${esc(sq.version || "3")}</span><span class="prov-badge ${sq.connected ? "prov-live" : "prov-projection"}">${sq.connected ? "FILE" : "WAIT"}</span></div>
      <div class="sys-row"><span><strong>Graph Worker</strong> :${esc(gw.port || "-")}</span><span class="mono" style="font-size:10.5px;">PID ${esc(gw.pid || "-")}</span></div>
      <div class="sys-row"><span><strong>Vector Worker</strong> :${esc(vw.port || "-")}</span><span class="mono" style="font-size:10.5px;">PID ${esc(vw.pid || "-")}</span></div>
    `;
  }

  function renderCatalog() {
    const box = $("catalogListBox");
    if (!box) return;
    const cmds = state.catalog.commands || [];
    if ($("catalogCountPill")) $("catalogCountPill").textContent = String(cmds.length);

    let html = "";
    const cats = state.catalog.categories || [];
    for (const cat of cats) {
      const items = cmds.filter((c) => c.category === cat);
      if (!items.length) continue;
      html += `<div class="cat-group-label">${esc(cat)}</div>`;
      for (const c of items) {
        const active = c.id === state.activeCommandId ? "active" : "";
        html += `
          <button class="cmd-btn ${active}" data-cmd-id="${esc(c.id)}">
            <div class="cmd-btn-title">${esc(c.title)}</div>
            <div class="cmd-btn-sub">${esc(c.subtitle)}</div>
          </button>`;
      }
    }
    box.innerHTML = html;
    box.querySelectorAll(".cmd-btn[data-cmd-id]").forEach((btn) => {
      btn.addEventListener("click", () => selectCatalogCommand(btn.getAttribute("data-cmd-id"), true));
    });
  }

  function selectCatalogCommand(cmdId, autoRun) {
    const cmd = (state.catalog.commands || []).find((c) => c.id === cmdId);
    if (!cmd) return;
    state.activeCommandId = cmdId;
    if ($("studioCmdTitle")) $("studioCmdTitle").textContent = cmd.title;
    if ($("studioCmdSub")) $("studioCmdSub").textContent = cmd.subtitle;
    if ($("studioCmdCat")) $("studioCmdCat").textContent = cmd.category;
    if ($("studioSqlEditor")) $("studioSqlEditor").value = cmd.sql;
    if ($("studioRepsSelect") && cmd.recommended_reps) {
      $("studioRepsSelect").value = String(cmd.recommended_reps);
    }
    renderCatalog();
    updateNotesDrawer(cmd);
    if (autoRun) executeStudioCommand();
  }

  function updateNotesDrawer(cmd) {
    const body = $("notesDrawerBody");
    if (!body || !cmd) return;
    body.innerHTML = `
      <div class="card" style="margin-bottom:10px;">
        <div style="font-weight:700;color:var(--text-primary);margin-bottom:4px;">${esc(cmd.title)}</div>
        <p style="margin:0 0 8px 0;">${esc(cmd.talking_points || "")}</p>
        <div style="font-size:11.5px;color:var(--green);"><strong>Expected:</strong> ${esc(cmd.expected_behavior || "")}</div>
      </div>
      <div style="font-size:11.5px;color:var(--text-muted);">
        Shortcuts: <code>P</code> Presentation (&ge;18px) &middot; <code>R</code> Reset (&lt;10s) &middot; <code>N</code> Notes &middot; <code>Ctrl+K</code> Jump.
      </div>
    `;
  }

  async function executeStudioCommand() {
    const sql = $("studioSqlEditor") ? $("studioSqlEditor").value : "";
    const reps = $("studioRepsSelect") ? Number($("studioRepsSelect").value || 1) : 1;
    const rttMs = $("studioRttSlider") ? Number($("studioRttSlider").value || 0) : 0;
    const slowMo = $("studioSlowMoToggle") ? $("studioSlowMoToggle").checked : false;
    const btn = $("btnStudioRun");
    if (btn) btn.disabled = true;

    try {
      const cmd = (state.catalog.commands || []).find((c) => c.id === state.activeCommandId);
      const sendSql = cmd && cmd.sql.trim() === sql.trim() ? null : sql;
      const data = await apiJson("/api/demo/run", {
        method: "POST",
        body: JSON.stringify({
          command_id: sendSql ? null : state.activeCommandId,
          sql: sendSql,
          reps: reps,
          rtt_ms: rttMs,
          run_conventional: true,
        }),
      });
      state.lastRun = data;
      renderRunResult(data, slowMo);
      const st = await apiJson("/api/demo/state");
      updateHudAndHealth(st, null);
    } catch (err) {
      showToast(`Query error: ${err.message}`, 4000);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function renderRunResult(data, slowMo) {
    if (!data) return;
    if (data.fallback_used) {
      showToast("Used cached benchmark fallback (PROVENANCE: CACHED)", 3500);
      $("studioTabContent").innerHTML = `<pre class="code-box">${esc(JSON.stringify(data, null, 2))}</pre>`;
      return;
    }
    const aka = data.akasic || {};
    const conv = data.conventional || {};
    const proj = data.projection || {};
    const match = data.result_match || {};
    const verdict = data.verdict || {};

    $("akaLatencyMs").textContent = `${Number(aka.median_ms || 0).toFixed(2)} ms`;
    $("akaLaneMetrics").innerHTML = `
      <span>min ${Number(aka.min_ms || 0).toFixed(2)}ms</span>
      <span>p95 ${Number(aka.p95_ms || 0).toFixed(2)}ms</span>
      <span>0 wire bytes</span>
      <span>0 IPC hops</span>
      ${aka.plan_record && aka.plan_record.chosen_strategy ? `<span>Strategy <strong>${esc(aka.plan_record.chosen_strategy)}</strong></span>` : ""}
    `;

    $("convLatencyMs").textContent = conv.supported ? `${Number(conv.median_ms || 0).toFixed(2)} ms` : "N/A";
    $("convLaneMetrics").innerHTML = conv.supported
      ? `<span>${Number(conv.bytes_transferred || 0).toLocaleString()} bytes</span><span>${Number(conv.ipc_round_trips || 0)} IPC hops</span><span>${Number(conv.processes_crossed || 1)} proc</span>`
      : `<span>${esc(conv.note || "Unsupported natively")}</span>`;

    $("laneAkasicCard").classList.toggle("winner", verdict.winner === "Akasic-Hybrid");
    $("laneConvCard").classList.toggle("conv-winner", verdict.winner !== "Akasic-Hybrid");

    if (proj.enabled) {
      $("studioProjectionLine").innerHTML = `Projected Conventional latency at <strong>${proj.rtt_ms.toFixed(1)} ms</strong> RTT: <strong class="mono">${proj.conv_projected_total_ms.toFixed(2)} ms</strong> (${esc(proj.formula)}) <span class="prov-badge prov-projection">PROJECTION</span>`;
    } else {
      $("studioProjectionLine").textContent = "Local loopback RTT = 0.0 ms (pure measured LIVE timings). Slide right to project network RTT delay.";
    }

    $("verdictText").textContent = verdict.honest_note || "";
    const mb = $("matchBadge");
    mb.textContent = match.matched ? `MATCH · ${match.summary}` : `CHECK · ${match.summary}`;
    mb.className = `prov-badge ${match.matched ? "prov-live" : "prov-projection"}`;

    if (window.AkasicCharts) {
      window.AkasicCharts.renderPacketFlow($("packetFlowBox"), {
        bytesTransferred: conv.bytes_transferred || 0,
        ipcHops: conv.ipc_round_trips || 0,
        processesCrossed: conv.processes_crossed || 1,
        animated: true,
        slowMo: slowMo,
      });
      window.AkasicCharts.renderWaterfall($("waterfallBox"), aka.stages || [], conv.stages || [], proj.enabled ? proj.conv_projected_total_ms : 0);
    }
    renderStudioTab(state.activeStudioTab);
  }

  function renderStudioTab(tabName) {
    state.activeStudioTab = tabName;
    document.querySelectorAll("[data-studio-tab]").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-studio-tab") === tabName);
    });
    const box = $("studioTabContent");
    if (!box) return;
    if (tabName === "crashlog") {
      if (!state.crashHistory.length) {
        box.innerHTML = `<div style="color:var(--text-muted)">No crashes executed in this session yet. Click "Kill Both Mid-Write" above.</div>`;
        return;
      }
      box.innerHTML = state.crashHistory
        .map(
          (e) => `
          <div class="card" style="margin-bottom:8px;padding:8px 10px;">
            <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
              <strong>Run #${e.run_id} (entity ${e.entity_id}) · ${esc(e.timestamp)}</strong>
              <span class="prov-badge prov-live">LIVE SUBPROCESS KILL</span>
            </div>
            <div class="grid-2" style="gap:8px;font-size:11.5px;">
              <div><strong style="color:var(--green)">Akasic WAL Recovery:</strong> exit=${e.akasic.exit_code}, orphans=${e.akasic.orphans_found}, discarded=${e.akasic.uncommitted_wal_records_discarded} (${esc(e.akasic.status)})</div>
              <div><strong style="color:var(--red)">Conventional Crash:</strong> exit=${e.conventional.exit_code}, sqlite_rows=${e.conventional.sqlite_rows_committed}, graph_edges=${e.conventional.graph_edges_found}, orphans=${e.conventional.orphans_found} (${esc(e.conventional.status)})</div>
            </div>
          </div>`
        )
        .join("");
      return;
    }

    const d = state.lastRun;
    if (!d) return;
    if (tabName === "results") {
      const rows = (d.akasic && d.akasic.rows) || [];
      const cols = (d.akasic && d.akasic.columns) || (rows[0] ? Object.keys(rows[0]) : []);
      if (!rows.length) {
        box.innerHTML = `<div style="color:var(--text-muted)">Query executed cleanly (0 rows returned).</div>`;
        return;
      }
      box.innerHTML = `
        <div class="data-table-wrap">
          <table class="data-table">
            <thead><tr>${cols.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead>
            <tbody>${rows.slice(0, 50).map((r) => `<tr>${cols.map((c) => `<td title="${esc(r[c])}">${esc(r[c])}</td>`).join("")}</tr>`).join("")}</tbody>
          </table>
        </div>`;
    } else if (tabName === "howitran") {
      const pr = (d.akasic && d.akasic.plan_record) || {};
      const exp = (d.akasic && d.akasic.explain_output) || "";
      box.innerHTML = `
        <div class="grid-3" style="margin-bottom:8px;">
          <div class="kpi-tile" style="padding:8px;"><div class="kpi-label">ALQP Strategy</div><div class="kpi-val" style="font-size:15px;">${esc(pr.chosen_strategy || "EXACT")}</div></div>
          <div class="kpi-tile" style="padding:8px;"><div class="kpi-label">sigma_g vs sigma_l_hat</div><div class="kpi-val" style="font-size:14px;">${pr.sigma_g != null ? Number(pr.sigma_g).toFixed(3) : "-"} / ${pr.sigma_l_hat != null ? Number(pr.sigma_l_hat).toFixed(3) : "-"}</div></div>
          <div class="kpi-tile" style="padding:8px;"><div class="kpi-label">GLS &middot; EF &middot; Probe</div><div class="kpi-val" style="font-size:14px;">${pr.gls != null ? Number(pr.gls).toFixed(2) : "-"} &middot; ${(d.akasic.metadata && d.akasic.metadata.ef_search) || "-"} &middot; ${pr.probe_overhead_ms != null ? Number(pr.probe_overhead_ms).toFixed(2) + "ms" : "-"}</div></div>
        </div>
        <pre class="code-box" style="white-space:pre-wrap;">${esc(exp || JSON.stringify(pr, null, 2))}</pre>`;
    } else if (tabName === "codediff") {
      box.innerHTML = `
        <div class="grid-2">
          <div>
            <div style="font-size:11px;font-weight:700;color:var(--green);margin-bottom:4px;">AKASIC-HYBRID (1 UNIFIED STATEMENT)</div>
            <pre class="code-box" style="white-space:pre-wrap;">${esc(d.sql)}</pre>
          </div>
          <div>
            <div style="font-size:11px;font-weight:700;color:var(--amber);margin-bottom:4px;">CONVENTIONAL GLUE REQUIRED</div>
            <pre class="code-box" style="white-space:pre-wrap;">${esc(d.conventional_code || "Multi-service SQL + socket RPCs")}</pre>
          </div>
        </div>`;
    }
  }

  async function triggerCrashTest() {
    const btn = $("btnTriggerCrash");
    if (btn) btn.disabled = true;
    showToast("Spawning real OS crash processes (os._exit(1))...");
    try {
      const data = await apiJson("/api/demo/crash", { method: "POST" });
      state.crashHistory = data.history || [];
      const e = data.entry;
      $("crashSummaryMini").innerHTML = `
        <strong style="color:var(--green)">Akasic orphans: ${e.akasic.orphans_found}</strong> (exit ${e.akasic.exit_code}) &nbsp;|&nbsp;
        <strong style="color:var(--red)">Conventional orphans: ${e.conventional.orphans_found}</strong> (SQLite committed ${e.conventional.sqlite_rows_committed} row, 0 graph/vector)
      `;
      renderStudioTab("crashlog");
      showToast("Crash recovery test complete (see Crash History tab)");
    } catch (err) {
      showToast(`Crash test error: ${err.message}`, 4000);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function triggerResetDemo() {
    const btn = $("btnResetDemo");
    if (btn) btn.disabled = true;
    showToast("Resetting DB to pristine snapshot...");
    try {
      const data = await apiJson("/api/demo/reset", { method: "POST" });
      state.crashHistory = [];
      updateHudAndHealth(data.state, null);
      showToast(`Reset complete in ${data.elapsed_ms.toFixed(0)} ms`);
      await executeStudioCommand();
    } catch (err) {
      showToast(`Reset failed: ${err.message}`, 4000);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  /* Secondary Views (populated dynamically cleanly from live APIs / results) */
  async function loadOverview() {
    const st = state.demoState || await apiJson("/api/demo/state");
    const box = $("overviewContent");
    if (!box) return;
    const hw = st.hardware || {};
    box.innerHTML = `
      <div class="card-header"><div class="card-title">Unified Spatial-Temporal Vector-Relational-Graph Engine <span class="prov-badge prov-design">ARCHITECTURE</span></div></div>
      <div class="grid-4" style="margin-bottom:12px;">
        <div class="kpi-tile"><div class="kpi-label">Active Entities <span class="prov-badge prov-live">LIVE</span></div><div class="kpi-val">${Object.values(st.tables || {}).reduce((a, b) => a + Number(b), 0).toLocaleString()}</div></div>
        <div class="kpi-tile"><div class="kpi-label">WAL Sequence <span class="prov-badge prov-live">LIVE</span></div><div class="kpi-val">${st.wal_lsn}</div></div>
        <div class="kpi-tile"><div class="kpi-label">Buffer Hit Rate <span class="prov-badge prov-live">LIVE</span></div><div class="kpi-val">${(Number(st.buffer_hit_rate) * 100).toFixed(1)}%</div></div>
        <div class="kpi-tile"><div class="kpi-label">Host Hardware <span class="prov-badge prov-cached">CACHED</span></div><div class="kpi-val" style="font-size:16px;">${hw.physical_cores || 10}C / ${hw.logical_cores || 12}T · ${hw.ram_gb || 15.7} GB</div></div>
      </div>
      <div id="overviewPacketSvg"></div>`;
    if (window.AkasicCharts) {
      window.AkasicCharts.renderPacketFlow($("overviewPacketSvg"), { bytesTransferred: 3950, ipcHops: 2, processesCrossed: 3, animated: false });
    }
  }

  async function loadPlannerLab() {
    const box = $("plannerLabContent");
    if (!box) return;
    box.innerHTML = `
      <div class="card-header"><div class="card-title">ALQP Regret Matrix (48 Empirical Regimes) &amp; Live Cost/GBDT Simulator <span class="prov-badge prov-cached">CACHED</span> <span class="prov-badge prov-live">LIVE</span></div></div>
      <div class="grid-2">
        <div>
          <div style="font-size:11.5px;color:var(--text-secondary);margin-bottom:8px;">Click any cell from <code>results/rq1_alqp_comparison.csv</code> to run live ALQP cost/GBDT routing:</div>
          <div id="plannerHeatmapSvg"></div>
        </div>
        <div>
          <div style="display:grid;gap:8px;margin-bottom:10px;">
            <label>Global Selectivity (sigma_g): <strong id="plSgLabel" class="mono">0.10</strong>
              <input id="plSgSlider" type="range" min="0.005" max="0.85" step="0.005" value="0.10" style="width:100%"/>
            </label>
            <label>GLS Local Skew: <strong id="plGlsLabel" class="mono">2.0</strong>
              <input id="plGlsSlider" type="range" min="-2.5" max="2.5" step="0.25" value="2.0" style="width:100%"/>
            </label>
            <label>Target Recall (r*): <strong id="plRecLabel" class="mono">0.95</strong>
              <input id="plRecSlider" type="range" min="0.80" max="0.99" step="0.01" value="0.95" style="width:100%"/>
            </label>
          </div>
          <div id="plannerSimOutput" class="card" style="background:var(--bg-canvas);">Simulating...</div>
        </div>
      </div>`;

    const runPl = async () => {
      const sg = Number($("plSgSlider").value);
      const gls = Number($("plGlsSlider").value);
      const rec = Number($("plRecSlider").value);
      $("plSgLabel").textContent = sg.toFixed(3);
      $("plGlsLabel").textContent = gls.toFixed(2);
      $("plRecLabel").textContent = rec.toFixed(2);
      const res = await apiJson("/api/planner/simulate", {
        method: "POST",
        body: JSON.stringify({ sigma_g: sg, gls: gls, target_recall: rec }),
      });
      $("plannerSimOutput").innerHTML = `
        <div><strong>Chosen Strategy:</strong> <span style="color:var(--accent)">${esc(res.strategy)} (${esc(res.strategy_code)})</span> <span class="prov-badge prov-live">LIVE</span></div>
        <div><strong>Predicted Costs (A / B / C):</strong> <span class="mono">${esc(JSON.stringify(res.predicted_costs))}</span></div>
        <div><strong>Recommended ef_search:</strong> <span class="mono">${res.recommended_ef}</span> · <strong>Static Regret:</strong> <span class="mono">${res.static_decision.regret}x</span></div>
      `;
    };

    ["plSgSlider", "plGlsSlider", "plRecSlider"].forEach((id) => $(id).addEventListener("input", runPl));
    await runPl();

    try {
      const csvTxt = await fetch("/results/rq1_alqp_comparison.csv").then((r) => r.text());
      const lines = csvTxt.trim().split(/\r?\n/);
      const hdr = lines[0].split(",");
      const rows = lines.slice(1).map((line) => {
        const vals = line.split(",");
        const o = {};
        hdr.forEach((h, i) => (o[h] = vals[i]));
        return o;
      });
      window.AkasicCharts.renderPlannerHeatmap($("plannerHeatmapSvg"), rows, (sg, gls) => {
        $("plSgSlider").value = String(sg);
        $("plGlsSlider").value = String(gls);
        runPl();
      });
    } catch (e) {
      $("plannerHeatmapSvg").textContent = "Could not load rq1_alqp_comparison.csv: " + e.message;
    }
  }

  async function loadStorageLab() {
    const [buf, vec, st] = await Promise.all([
      apiJson("/api/stats/buffer"),
      apiJson("/api/stats/vector"),
      apiJson("/api/demo/state"),
    ]);
    const box = $("storageLabContent");
    if (!box) return;
    const frames = (buf.frames || []).slice(0, 64);
    box.innerHTML = `
      <div class="card-header">
        <div class="card-title">Unified 8KB Buffer Pool &amp; HNSW-LSM Segments <span class="prov-badge prov-live">LIVE</span></div>
        <div style="display:flex;gap:8px;">
          <button id="btnStorageCompact" class="btn btn-sm">Run COMPACT</button>
          <button id="btnStorageCheckpoint" class="btn btn-sm">Run CHECKPOINT</button>
        </div>
      </div>
      <div style="font-size:11.5px;color:var(--text-secondary);margin-bottom:8px;">
        WAL LSN: <strong class="mono">${st.wal_lsn}</strong> · Allocated Pages: <strong class="mono">${buf.allocated_pages}</strong> · Pool Capacity: <strong class="mono">${buf.pool_size_frames} frames</strong>
        <span style="margin-left:12px;"><span class="prov-badge prov-cached">BLUE=PINNED</span> <span class="prov-badge prov-projection">AMBER=DIRTY</span> <span class="prov-badge prov-live">GREEN=CACHED</span></span>
      </div>
      <div class="buffer-grid" style="margin-bottom:12px;">
        ${Array.from({ length: 64 }, (_, i) => {
          const f = frames[i];
          const cls = !f ? "" : f.is_dirty ? "dirty" : f.pin_count > 0 ? "pinned" : "occupied";
          const title = f ? `Frame #${i}: Page ${f.page_id} (pins=${f.pin_count}, dirty=${f.is_dirty})` : `Frame #${i}: Empty`;
          return `<div class="buf-cell ${cls}" title="${esc(title)}"></div>`;
        }).join("")}
      </div>
      <div style="font-size:12px;font-weight:700;margin-bottom:6px;">HNSW-LSM Indexes</div>
      <pre class="code-box">${esc(JSON.stringify(vec.vector_indexes, null, 2))}</pre>
    `;
    $("btnStorageCompact").addEventListener("click", async () => {
      await apiJson("/compact", { method: "POST" });
      showToast("Vector compaction completed");
      loadStorageLab();
    });
    $("btnStorageCheckpoint").addEventListener("click", async () => {
      await apiJson("/checkpoint", { method: "POST" });
      showToast("WAL checkpoint flushed");
      loadStorageLab();
    });
  }

  let mapZoom = { scale: 1.0, x: 0, y: 0 };
  async function loadFleetMap() {
    const data = await apiJson("/api/demo/map_data");
    const box = $("mapViewContent");
    if (!box) return;
    box.innerHTML = `
      <div class="card-header">
        <div class="card-title">EV Fleet &amp; Smart-Grid Road Graph (CSR Nodes, Edges, Hubs &amp; Weather) <span class="prov-badge prov-live">LIVE</span></div>
        <div style="display:flex;gap:6px;">
          <button id="btnMapZoomIn" class="btn btn-sm">+</button>
          <button id="btnMapZoomOut" class="btn btn-sm">-</button>
          <button id="btnMapReset" class="btn btn-sm">Reset Zoom</button>
          <button id="btnMapShortest" class="btn btn-sm btn-primary">Highlight Nearest Hub Route (Node 1)</button>
        </div>
      </div>
      <div id="fleetMapSvg"></div>
      <div id="fleetRouteNote" style="margin-top:8px;font-size:12px;color:var(--text-secondary);">Blue squares = Charging Hubs · Green/Red dots = Vehicles (Red SoC &lt; 20%) · Dashed amber = Weather Events.</div>`;
    let hlPath = [];
    const draw = () => window.AkasicCharts.renderRoadMapSVG($("fleetMapSvg"), data, hlPath, mapZoom);
    draw();
    $("btnMapZoomIn").addEventListener("click", () => { mapZoom.scale = Math.min(3, mapZoom.scale * 1.25); draw(); });
    $("btnMapZoomOut").addEventListener("click", () => { mapZoom.scale = Math.max(0.7, mapZoom.scale / 1.25); draw(); });
    $("btnMapReset").addEventListener("click", () => { mapZoom = { scale: 1.0, x: 0, y: 0 }; draw(); });
    $("btnMapShortest").addEventListener("click", async () => {
      const res = await apiJson("/api/demo/run", {
        method: "POST",
        body: JSON.stringify({ command_id: "graph_shortest_path", reps: 1, run_conventional: false }),
      });
      const routes = (res.akasic && res.akasic.metadata && res.akasic.metadata.routes) || [];
      if (routes.length) {
        hlPath = routes[0].path_nodes || [];
        $("fleetRouteNote").textContent = `Shortest path highlighted: ${routes[0].distance_m} m via nodes [${hlPath.join(" -> ")}]`;
        draw();
      }
    });
  }

  async function loadBenchmarks() {
    const box = $("benchmarksContent");
    if (!box) return;
    box.innerHTML = `<div class="card-header"><div class="card-title">Empirical Benchmark Suite (RQ1–RQ5) <span class="prov-badge prov-cached">CACHED</span></div></div><div id="benchGrid" class="grid-2">Loading charts...</div>`;
    try {
      const [rq4, rq5, abl] = await Promise.all([
        fetch("/results/rq4_unified_vs_decoupled.json").then((r) => r.json()),
        fetch("/results/rq5_declarative_recall.json").then((r) => r.json()),
        fetch("/results/gap_alqp_ablation.json").then((r) => r.json()),
      ]);
      const grid = $("benchGrid");
      grid.innerHTML = `
        <div class="card" style="background:var(--bg-canvas);">
          <div style="font-weight:700;margin-bottom:4px;">RQ4: Decoupled Local Sim vs Unified Akasic (ms) <span class="prov-badge prov-cached">results/rq4_unified_vs_decoupled.json</span></div>
          <div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">Honest crossover: Decoupled SQLite leads slightly at N&lt;=2000; Akasic leads 1.05x at N=3000 while eliminating 7,631 wire bytes.</div>
          <div id="chartRq4"></div>
        </div>
        <div class="card" style="background:var(--bg-canvas);">
          <div style="font-weight:700;margin-bottom:4px;">RQ1 Ablation: Median vs Mean Regret <span class="prov-badge prov-cached">results/gap_alqp_ablation.json</span></div>
          <div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">Full ALQP reduces median regret vs static cutoff (1.34x vs 1.79x); probe overhead brings mean close (3.68x vs 3.78x).</div>
          <div id="chartAbl"></div>
        </div>
      `;
      const rq4Rows = Array.isArray(rq4) ? rq4 : (rq4.rows || []);
      if (rq4Rows.length) {
        window.AkasicCharts.renderBarSeriesSVG($("chartRq4"), {
          labels: rq4Rows.map((r) => `N=${r.dataset_size_n}`),
          series: [
            { name: "Akasic Unified", color: "#10b981", values: rq4Rows.map((r) => r.unified_latency_ms) },
            { name: "Decoupled Local Sim", color: "#f59e0b", values: rq4Rows.map((r) => r.decoupled_latency_ms) },
          ],
        });
      }
      const variants = Array.isArray(abl) ? abl : (abl.variants || []);
      if (variants.length) {
        window.AkasicCharts.renderBarSeriesSVG($("chartAbl"), {
          labels: variants.map((v) => v.variant || v.name),
          series: [
            { name: "Median Regret", color: "#38bdf8", values: variants.map((v) => v.median_regret) },
            { name: "Mean Regret", color: "#ef4444", values: variants.map((v) => v.mean_regret) },
          ],
        });
      }
    } catch (e) {
      $("benchGrid").textContent = "Error loading benchmarks: " + e.message;
    }
  }

  async function loadVerification() {
    const box = $("verificationContent");
    if (!box) return;
    const data = await apiJson("/api/evidence/summary");
    box.innerHTML = `
      <div class="card-header"><div class="card-title">Verification &amp; Evidence Artifact Inventory <span class="prov-badge prov-cached">CACHED</span></div></div>
      <div class="grid-2">
        ${(data.evidence_files || []).map((f) => `
          <div class="card" style="background:var(--bg-canvas);">
            <div style="display:flex;justify-content:space-between;margin-bottom:4px;"><strong>${esc(f.name)}</strong><span class="mono">${f.size_bytes} B</span></div>
            <pre class="code-box" style="max-height:140px;overflow:auto;font-size:11px;">${esc(f.preview)}</pre>
          </div>`).join("")}
      </div>`;
  }

  async function loadSchema() {
    const box = $("schemaContent");
    if (!box) return;
    const data = await apiJson("/schema");
    box.innerHTML = `<div class="card-header"><div class="card-title">Unified Schema Catalog (Relational + Graph + Vector) <span class="prov-badge prov-live">LIVE</span></div></div><pre class="code-box" style="max-height:580px;overflow:auto;">${esc(JSON.stringify(data, null, 2))}</pre>`;
  }

  function openPalette() {
    $("paletteBackdrop").classList.add("open");
    $("paletteInput").value = "";
    renderPaletteList("");
    $("paletteInput").focus();
  }

  function closePalette() {
    $("paletteBackdrop").classList.remove("open");
  }

  function renderPaletteList(q) {
    const term = (q || "").toLowerCase();
    const views = [
      { kind: "VIEW", label: "Command Studio", action: () => switchView("studio") },
      { kind: "VIEW", label: "Overview & Architecture", action: () => switchView("overview") },
      { kind: "VIEW", label: "Query Console", action: () => switchView("query") },
      { kind: "VIEW", label: "ALQP Planner Lab", action: () => switchView("planner") },
      { kind: "VIEW", label: "Storage & Crash Lab", action: () => switchView("storage") },
      { kind: "VIEW", label: "EV Fleet Map", action: () => switchView("map") },
      { kind: "VIEW", label: "Benchmarks (RQ1-RQ5)", action: () => switchView("benchmarks") },
      { kind: "VIEW", label: "Verification Gates", action: () => switchView("verification") },
      { kind: "VIEW", label: "Schema & 3NF", action: () => switchView("schema") },
    ];
    const cmds = (state.catalog.commands || []).map((c) => ({
      kind: c.category,
      label: c.title,
      action: () => { switchView("studio"); selectCatalogCommand(c.id, true); },
    }));
    const all = [...views, ...cmds].filter((x) => x.label.toLowerCase().includes(term) || x.kind.toLowerCase().includes(term));
    const listEl = $("paletteList");
    listEl.innerHTML = all.slice(0, 14).map((it, idx) => `
      <div class="palette-item" data-idx="${idx}">
        <span>${esc(it.label)}</span>
        <span class="prov-badge prov-cached">${esc(it.kind)}</span>
      </div>`).join("");
    listEl.querySelectorAll(".palette-item").forEach((node) => {
      node.addEventListener("click", () => {
        const idx = Number(node.getAttribute("data-idx"));
        closePalette();
        all[idx].action();
      });
    });
  }

  function startTour(tourId) {
    const t = state.catalog.tours && state.catalog.tours[tourId];
    if (!t || !t.steps || !t.steps.length) return;
    state.activeTour = t;
    state.tourIndex = 0;
    $("tourModalBackdrop").classList.remove("open");
    switchView("studio");
    showTourStep();
  }

  function showTourStep() {
    const t = state.activeTour;
    const bar = $("tourBanner");
    if (!t) { bar.classList.remove("active"); return; }
    bar.classList.add("active");
    const step = t.steps[state.tourIndex];
    $("tourTitle").textContent = t.title;
    $("tourStepCounter").textContent = `Step ${state.tourIndex + 1}/${t.steps.length}`;
    $("tourCueText").textContent = step.cue;
    selectCatalogCommand(step.command_id, true);
  }

  function bindEvents() {
    applyTheme(state.theme);

    $("btnCollapseRail").addEventListener("click", () => $("navRail").classList.toggle("collapsed"));
    $("modeBtnDemo").addEventListener("click", () => switchMode("demo"));
    $("modeBtnWorkspace").addEventListener("click", () => switchMode("workspace"));
    document.querySelectorAll(".nav-item[data-view]").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.getAttribute("data-view")));
    });

    $("btnThemeToggle").addEventListener("click", () => applyTheme(state.theme === "dark" ? "light" : "dark"));
    $("btnPresentToggle").addEventListener("click", togglePresent);
    $("btnResetDemo").addEventListener("click", triggerResetDemo);
    $("btnNotesToggle").addEventListener("click", () => $("notesDrawer").classList.toggle("open"));
    $("btnCloseNotes").addEventListener("click", () => $("notesDrawer").classList.remove("open"));
    $("btnQuickJump").addEventListener("click", openPalette);
    $("paletteBackdrop").addEventListener("click", (e) => { if (e.target === $("paletteBackdrop")) closePalette(); });
    $("paletteInput").addEventListener("input", (e) => renderPaletteList(e.target.value));

    $("btnTourMenu").addEventListener("click", () => $("tourModalBackdrop").classList.add("open"));
    $("btnCloseTourModal").addEventListener("click", () => $("tourModalBackdrop").classList.remove("open"));
    $("btnStartTour8").addEventListener("click", () => startTour("tour_8min"));
    $("btnStartTour3").addEventListener("click", () => startTour("tour_3min"));
    $("btnTourPrev").addEventListener("click", () => {
      if (state.activeTour && state.tourIndex > 0) { state.tourIndex--; showTourStep(); }
    });
    $("btnTourNext").addEventListener("click", () => {
      if (state.activeTour && state.tourIndex < state.activeTour.steps.length - 1) { state.tourIndex++; showTourStep(); }
      else { state.activeTour = null; showTourStep(); showToast("Guided tour finished"); }
    });
    $("btnTourStop").addEventListener("click", () => { state.activeTour = null; showTourStep(); });

    $("btnStudioRun").addEventListener("click", executeStudioCommand);
    $("btnStudioReplay").addEventListener("click", () => {
      if (state.lastRun) renderRunResult(state.lastRun, $("studioSlowMoToggle").checked);
    });
    $("btnTriggerCrash").addEventListener("click", triggerCrashTest);
    $("studioRttSlider").addEventListener("input", (e) => {
      $("studioRttVal").textContent = `${Number(e.target.value).toFixed(1)} ms`;
      if (state.lastRun) executeStudioCommand();
    });
    document.querySelectorAll("[data-studio-tab]").forEach((btn) => {
      btn.addEventListener("click", () => renderStudioTab(btn.getAttribute("data-studio-tab")));
    });

    $("btnQcRun").addEventListener("click", async () => {
      const sql = $("qcSqlInput").value;
      const res = await apiJson("/query", { method: "POST", body: JSON.stringify({ sql }) });
      $("qcResultsBox").innerHTML = `<div style="margin-bottom:6px;font-size:11.5px;">Returned ${res.total_count} rows in ${Number(res.execution_time_ms).toFixed(2)} ms</div><pre class="code-box">${esc(JSON.stringify(res.rows.slice(0, 20), null, 2))}</pre>`;
    });
    $("btnQcExplain").addEventListener("click", async () => {
      const sql = $("qcSqlInput").value;
      const res = await apiJson("/explain", { method: "POST", body: JSON.stringify({ sql }) });
      $("qcResultsBox").innerHTML = `<pre class="code-box">${esc(res.explain_text || JSON.stringify(res.plan_record, null, 2))}</pre>`;
    });

    // Global Keyboard Shortcuts (Ctrl+K, P, R, N, Esc)
    document.addEventListener("keydown", (e) => {
      const tag = (document.activeElement && document.activeElement.tagName) || "";
      const typing = tag === "TEXTAREA" || tag === "INPUT" || tag === "SELECT";
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        openPalette();
        return;
      }
      if (e.key === "Escape") {
        closePalette();
        $("tourModalBackdrop").classList.remove("open");
        $("notesDrawer").classList.remove("open");
        return;
      }
      if (typing) return;
      if (e.key.toLowerCase() === "p") togglePresent();
      if (e.key.toLowerCase() === "n") $("notesDrawer").classList.toggle("open");
      if (e.key.toLowerCase() === "r") triggerResetDemo();
    });
  }

  async function init() {
    bindEvents();
    try {
      const [pf, cat, st] = await Promise.all([
        apiJson("/api/demo/preflight"),
        apiJson("/api/demo/catalog"),
        apiJson("/api/demo/state"),
      ]);
      state.catalog = cat;
      updateHudAndHealth(st, pf);
      renderCatalog();
      selectCatalogCommand("hybrid_predictive_safety", false);
    } catch (err) {
      showToast(`Startup error: ${err.message}`, 4500);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
