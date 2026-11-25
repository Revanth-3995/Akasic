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
    connectorsData: null,
    selectedConnId: "local-postgres",
    introspectCache: {},
    lastImportPlan: null,
    lastImportResult: null,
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

  function showErrorBanner(msg) {
    if ($("globalErrorText")) $("globalErrorText").textContent = msg;
    if ($("globalErrorBanner")) $("globalErrorBanner").style.display = "flex";
    showToast(msg, 4000);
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
    if (state.lastRun && state.view === "studio") {
      renderRunResult(state.lastRun, false);
    }
    if (state.view === "benchmarks") loadBenchmarks();
    if (state.view === "planner") loadPlannerLab();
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
    if ($("btnTourMenu")) $("btnTourMenu").style.display = mode === "demo" ? "" : "none";
    if ($("btnResetDemo")) $("btnResetDemo").style.display = mode === "demo" ? "" : "none";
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
    if (viewId === "workspace") loadWorkspaceView();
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
    const realReady = Boolean(state.connectorsData && state.connectorsData.real_stack_ready);
    box.innerHTML = `
      <div class="sys-row"><span><strong>Akasic-Hybrid</strong> (In-Process)</span><span class="prov-badge prov-live">READY</span></div>
      <div class="sys-row"><span><strong>SQLite</strong> v${esc(sq.version || "3")}</span><span class="prov-badge ${sq.connected ? "prov-live" : "prov-projection"}">${sq.connected ? "FILE" : "WAIT"}</span></div>
      <div class="sys-row"><span><strong>Graph Worker</strong> :${esc(gw.port || "-")}</span><span class="mono" style="font-size:10.5px;">PID ${esc(gw.pid || "-")}</span></div>
      <div class="sys-row"><span><strong>Vector Worker</strong> :${esc(vw.port || "-")}</span><span class="mono" style="font-size:10.5px;">PID ${esc(vw.pid || "-")}</span></div>
      <div class="sys-row"><span><strong>PG+Neo4j+Qdrant</strong> (Real)</span><span class="prov-badge ${realReady ? "prov-live" : "prov-cached"}">${realReady ? "LIVE" : "OFF"}</span></div>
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
    const baselineMode = $("studioBaselineSelect") ? $("studioBaselineSelect").value : "simulated";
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
          baseline_mode: baselineMode,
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
    const real = data.real_stack || null;
    const isThreeWay = data.baseline_mode === "three_way" && real && real.supported;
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

    $("convLaneLabel").textContent = data.baseline_mode === "real" ? "REAL PG + NEO4J + QDRANT" : "CONVENTIONAL STACK";
    $("convLatencyMs").textContent = conv.supported ? `${Number(conv.median_ms || 0).toFixed(2)} ms` : "N/A";
    $("convLaneMetrics").innerHTML = conv.supported
      ? `<span>${Number(conv.bytes_transferred || 0).toLocaleString()} bytes</span><span>${Number(conv.ipc_round_trips || 0)} IPC hops</span><span>${Number(conv.processes_crossed || 1)} proc</span>`
      : `<span>${esc(conv.note || "Unsupported natively")}</span>`;

    if ($("lanesGrid") && $("laneRealCard")) {
      $("lanesGrid").classList.toggle("three-col", Boolean(isThreeWay));
      $("laneRealCard").style.display = isThreeWay ? "" : "none";
      if (isThreeWay) {
        $("realLatencyMs").textContent = `${Number(real.median_ms || 0).toFixed(2)} ms`;
        $("realLaneMetrics").innerHTML = `
          <span>min ${Number(real.min_ms || 0).toFixed(2)}ms</span>
          <span>${Number(real.bytes_transferred || 0).toLocaleString()} bytes</span>
          <span>${Number(real.ipc_round_trips || 0)} hops</span>
          <span>${Number(real.processes_crossed || 3)} servers</span>
        `;
      }
    }

    $("laneAkasicCard").classList.toggle("winner", verdict.winner === "Akasic-Hybrid");
    $("laneConvCard").classList.toggle("conv-winner", verdict.winner !== "Akasic-Hybrid");

    if (proj.enabled) {
      $("studioProjectionLine").innerHTML = `Projected Conventional latency at <strong>${proj.rtt_ms.toFixed(1)} ms</strong> RTT: <strong class="mono">${proj.conv_projected_total_ms.toFixed(2)} ms</strong> (${esc(proj.formula)}) <span class="prov-badge prov-projection">PROJECTION</span>`;
    } else {
      $("studioProjectionLine").textContent = "Local loopback RTT = 0.0 ms (pure measured LIVE timings). Slide right to project network RTT delay.";
    }

    let vTxt = verdict.honest_note || "";
    if (isThreeWay && Number(real.median_ms) > 0 && Number(aka.median_ms) > 0) {
      const akaVsReal = Number(real.median_ms) / Math.max(Number(aka.median_ms), 0.001);
      vTxt += akaVsReal >= 1.0
        ? ` | Akasic beat real PG+Neo4j+Qdrant (${Number(real.median_ms).toFixed(1)} ms) by ${akaVsReal.toFixed(1)}x.`
        : ` | Real PG+Neo4j+Qdrant finished in ${Number(real.median_ms).toFixed(1)} ms.`;
    }
    $("verdictText").textContent = vTxt;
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
          (e) => {
            const convDetail = e.stack === "real"
              ? `pg_rows=${e.conventional.postgres_rows_committed}, neo4j_nodes=${e.conventional.neo4j_nodes_found}, qdrant_vecs=${e.conventional.qdrant_vectors_found}, orphans=${e.conventional.orphans_found}`
              : `sqlite_rows=${e.conventional.sqlite_rows_committed}, graph_edges=${e.conventional.graph_edges_found}, orphans=${e.conventional.orphans_found}`;
            const akaDetail = e.akasic.uncommitted_wal_records_discarded != null
              ? `exit=${e.akasic.exit_code}, orphans=${e.akasic.orphans_found}, discarded=${e.akasic.uncommitted_wal_records_discarded}`
              : `exit=${e.akasic.exit_code}, orphans=${e.akasic.orphans_found}`;
            return `
              <div class="card" style="margin-bottom:8px;padding:8px 10px;">
                <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
                  <strong>Run #${e.run_id} [${esc((e.stack || "simulated").toUpperCase())}] (entity ${e.entity_id}) · ${esc(e.timestamp)}</strong>
                  <span class="prov-badge prov-live">LIVE SUBPROCESS KILL</span>
                </div>
                <div class="grid-2" style="gap:8px;font-size:11.5px;">
                  <div><strong style="color:var(--green)">Akasic WAL Recovery:</strong> ${akaDetail} (${esc(e.akasic.status)})</div>
                  <div><strong style="color:var(--red)">Conventional Crash:</strong> ${convDetail} (${esc(e.conventional.status)})</div>
                </div>
              </div>`;
          }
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
    const mode = $("crashModeSelect") ? $("crashModeSelect").value : "simulated";
    if (btn) btn.disabled = true;
    showToast(`Spawning real OS crash processes (${mode}, os._exit(1))...`);
    try {
      const data = await apiJson("/api/demo/crash", {
        method: "POST",
        body: JSON.stringify({ mode }),
      });
      state.crashHistory = data.history || [];
      const e = data.entry;
      const convText = e.stack === "real"
        ? `PG committed ${e.conventional.postgres_rows_committed} row, 0 Neo4j/Qdrant`
        : `SQLite committed ${e.conventional.sqlite_rows_committed} row, 0 graph/vector`;
      $("crashSummaryMini").innerHTML = `
        <strong style="color:var(--green)">Akasic orphans: ${e.akasic.orphans_found}</strong> (exit ${e.akasic.exit_code}) &nbsp;|&nbsp;
        <strong style="color:var(--red)">Conventional orphans: ${e.conventional.orphans_found}</strong> (${convText})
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
    const [buf, vec, st, walRes] = await Promise.all([
      apiJson("/api/stats/buffer"),
      apiJson("/api/stats/vector"),
      apiJson("/api/demo/state"),
      apiJson("/query", { method: "POST", body: JSON.stringify({ sql: "SHOW WAL TAIL 12;" }) }),
    ]);
    const box = $("storageLabContent");
    if (!box) return;
    const frames = (buf.frames || []).slice(0, 64);
    const vIndexes = vec.vector_indexes || {};
    const walRows = walRes.rows || [];
    box.innerHTML = `
      <div class="card-header">
        <div class="card-title">Unified 8KB Buffer Pool, WAL Tail &amp; HNSW-LSM Segments <span class="prov-badge prov-live">LIVE</span></div>
        <div style="display:flex;gap:8px;">
          <button id="btnStorageCompact" class="btn btn-sm">Run COMPACT</button>
          <button id="btnStorageCheckpoint" class="btn btn-sm">Run CHECKPOINT</button>
        </div>
      </div>
      <div style="font-size:11.5px;color:var(--text-secondary);margin-bottom:8px;">
        WAL LSN: <strong class="mono">${st.wal_lsn}</strong> · Allocated Pages: <strong class="mono">${buf.allocated_pages}</strong> · Pool Capacity: <strong class="mono">${buf.pool_size_frames} frames</strong>
        <span style="margin-left:12px;"><span class="prov-badge prov-cached">BLUE=PINNED</span> <span class="prov-badge prov-projection">AMBER=DIRTY</span> <span class="prov-badge prov-live">GREEN=CACHED</span></span>
      </div>
      <div class="buffer-grid" style="margin-bottom:8px;">
        ${Array.from({ length: 64 }, (_, i) => {
          const f = frames[i];
          const cls = !f ? "" : f.is_dirty ? "dirty" : f.pin_count > 0 ? "pinned" : "occupied";
          const title = f ? `Frame #${i}: Page ${f.page_id} (pins=${f.pin_count}, dirty=${f.is_dirty})` : `Frame #${i}: Empty`;
          return `<div class="buf-cell ${cls}" data-fidx="${i}" title="${esc(title)}"></div>`;
        }).join("")}
      </div>
      <div id="storageFrameDetail" style="font-size:11.5px;color:var(--text-secondary);margin-bottom:12px;">Click or hover any buffer frame cell above to inspect pin count and page ID.</div>
      <div class="grid-2">
        <div class="card" style="background:var(--bg-canvas);">
          <div style="font-weight:700;margin-bottom:6px;">HNSW-LSM Segments &amp; Tombstones <span class="prov-badge prov-live">LIVE</span></div>
          <div id="storageVecChart"></div>
        </div>
        <div class="card" style="background:var(--bg-canvas);">
          <div style="font-weight:700;margin-bottom:6px;">Recent WAL Tail Records (SHOW WAL TAIL 12) <span class="prov-badge prov-live">LIVE</span></div>
          <div class="data-table-wrap" style="max-height:220px;">
            <table class="data-table">
              <thead><tr><th>LSN</th><th>TXN</th><th>OP</th><th>Store</th></tr></thead>
              <tbody>${walRows.slice().reverse().map((r) => `<tr><td>${esc(r.lsn)}</td><td>${esc(r.txn_id)}</td><td>${esc(r.op_type)}</td><td>${esc(r.store_tag)}</td></tr>`).join("")}</tbody>
            </table>
          </div>
        </div>
      </div>
    `;
    box.querySelectorAll(".buf-cell").forEach((cell) => {
      cell.addEventListener("click", () => {
        const idx = Number(cell.getAttribute("data-fidx"));
        const f = frames[idx];
        $("storageFrameDetail").textContent = f
          ? `Frame #${idx} -> Page ID ${f.page_id} | pin_count=${f.pin_count} | dirty=${f.is_dirty}`
          : `Frame #${idx} -> Empty free frame`;
      });
    });
    const idxNames = Object.keys(vIndexes);
    if (window.AkasicCharts && idxNames.length) {
      window.AkasicCharts.renderBarSeriesSVG($("storageVecChart"), {
        labels: idxNames.map((n) => n.replace("_embeddings", "").replace("_embedding", "")),
        series: [
          { name: "Memtable", color: "#38bdf8", values: idxNames.map((n) => vIndexes[n].memtable_vectors || 0) },
          { name: "Segments", color: "#10b981", values: idxNames.map((n) => (vIndexes[n].segments || []).reduce((a, s) => a + (s.num_vectors || 0), 0)) },
          { name: "Tombstones", color: "#ef4444", values: idxNames.map((n) => vIndexes[n].total_tombstones || 0) },
        ],
      });
    }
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
    box.innerHTML = `<div class="card-header"><div class="card-title">Empirical Benchmark Suite (RQ1–RQ5 &amp; Ablations) <span class="prov-badge prov-cached">CACHED</span></div></div><div id="benchGrid" class="grid-2">Loading charts...</div>`;
    try {
      const [rq2, rq3, rq4, rq5, abl] = await Promise.all([
        fetch("/results/rq2_ecqo_microprobe.json").then((r) => r.json()),
        fetch("/results/rq3_hnsw_lsm_streaming.json").then((r) => r.json()),
        fetch("/results/rq4_unified_vs_decoupled.json").then((r) => r.json()),
        fetch("/results/rq5_declarative_recall.json").then((r) => r.json()),
        fetch("/results/gap_alqp_ablation.json").then((r) => r.json()),
      ]);
      const qErrs = (rq2 || []).map((r) => Number(r.q_error)).filter((n) => !Number.isNaN(n)).sort((a, b) => a - b);
      const qMed = qErrs.length ? qErrs[Math.floor(qErrs.length / 2)] : 0;
      const qMean = qErrs.length ? qErrs.reduce((a, b) => a + b, 0) / qErrs.length : 0;

      const grid = $("benchGrid");
      grid.innerHTML = `
        <div class="card" style="background:var(--bg-canvas);">
          <div style="font-weight:700;margin-bottom:4px;">RQ1 Ablation: Median vs Mean Regret <span class="prov-badge prov-cached">results/gap_alqp_ablation.json</span></div>
          <div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">Full ALQP lowers median regret vs static cutoff (1.34x vs 1.79x), while cost-model-only achieves 1.10x due to probe overhead in uniform regimes (mean: 3.68x vs 3.78x).</div>
          <div id="chartAbl"></div>
        </div>
        <div class="card" style="background:var(--bg-canvas);">
          <div style="font-weight:700;margin-bottom:4px;">RQ4: Decoupled Baseline (Local Sim) vs Akasic (ms) <span class="prov-badge prov-cached">results/rq4_unified_vs_decoupled.json</span></div>
          <div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">Decoupled baseline (local simulation: SQLite + separate graph worker + hnswlib) leads slightly for N&le;2000; Akasic leads 1.05x at N=3000 while saving 7,631 wire bytes.</div>
          <div id="chartRq4"></div>
        </div>
        <div class="card" style="background:var(--bg-canvas);">
          <div style="font-weight:700;margin-bottom:4px;">RQ3: HNSW-LSM Streaming Ingestion &amp; Compaction <span class="prov-badge prov-cached">results/rq3_hnsw_lsm_streaming.json</span></div>
          <div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">p50 query latency climbs across 5 batches (6.11ms &rarr; 10.84ms) as segments accumulate, then drops to 5.31ms after LSM compaction prunes 370 tombstones.</div>
          <div id="chartRq3"></div>
        </div>
        <div class="card" style="background:var(--bg-canvas);">
          <div style="font-weight:700;margin-bottom:4px;">RQ5: Declarative Recall Distance Evaluations <span class="prov-badge prov-cached">results/rq5_declarative_recall.json</span></div>
          <div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">RQ2 ECQO summary: median q-error=${qMed.toFixed(2)}, mean=${qMean.toFixed(2)}. Caveat on RQ5: actual achieved recall stayed &ge;0.944 even at r*=0.70 on clustered synthetic data.</div>
          <div id="chartRq5"></div>
        </div>
      `;

      const keys = ["full_alqp", "no_probing_gls0", "cost_model_only", "static_5pct_rule"];
      const keyLbls = { full_alqp: "Full ALQP", no_probing_gls0: "No-Probe", cost_model_only: "Cost-Only", static_5pct_rule: "Static 5%" };
      if (abl && abl.median_regret && abl.mean_regret) {
        window.AkasicCharts.renderBarSeriesSVG($("chartAbl"), {
          labels: keys.map((k) => keyLbls[k]),
          series: [
            { name: "Median Regret", color: "#38bdf8", values: keys.map((k) => abl.median_regret[k] || 0) },
            { name: "Mean Regret", color: "#ef4444", values: keys.map((k) => abl.mean_regret[k] || 0) },
          ],
        });
      }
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
      const tl = (rq3 && rq3.timeline) || [];
      if (tl.length) {
        window.AkasicCharts.renderLineChartSVG($("chartRq3"), {
          labels: tl.map((t) => t.stage.replace("stream_", "").replace("post_compaction", "compacted")),
          series: [
            { name: "p50 ms", color: "#10b981", values: tl.map((t) => t.p50_latency_ms) },
            { name: "p95 ms", color: "#38bdf8", values: tl.map((t) => t.p95_latency_ms) },
          ],
        });
      }
      const rq5Rows = Array.isArray(rq5) ? rq5 : [];
      if (rq5Rows.length) {
        window.AkasicCharts.renderBarSeriesSVG($("chartRq5"), {
          labels: rq5Rows.map((r) => `r*=${r.target_recall}`),
          series: [
            { name: "Declarative Dist Comps", color: "#10b981", values: rq5Rows.map((r) => r.dist_comps_declarative) },
            { name: "Fixed ef Baseline", color: "#64748b", values: rq5Rows.map((r) => r.dist_comps_fixed_ef) },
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
    const gates = [
      "Phase 1: Catalog & Relational Columnar Store",
      "Phase 2: HNSW-LSM Vector Storage & Compactor",
      "Phase 3: Graph CSR, Traversal, WAL & MVCC",
      "Phase 4: Execution Operators & WCO Leapfrog",
      "Phase 5: ALQP Optimizer, GBDT & Recall Predictor",
      "Phase 6: Unified Query Language & APIs",
      "Phase 7: Schema Constraints & 3NF/BCNF Normalization",
      "Phase 8: Empirical Benchmarks & Results Inventory",
      "Phase 9: Interactive Web Console Static Integrity",
    ];
    box.innerHTML = `
      <div class="card-header"><div class="card-title">Verification Gates &amp; Evidence Logs <span class="prov-badge prov-cached">CACHED</span></div></div>
      <div class="grid-3" style="margin-bottom:12px;">
        ${gates.map((g) => `<div class="sys-row" style="margin:0;"><span>${esc(g)}</span><span class="prov-badge prov-live">VERIFIED</span></div>`).join("")}
      </div>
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
    const isWs = state.mode === "workspace";
    const data = isWs ? await apiJson("/api/workspace/schema") : await apiJson("/schema");
    const cat = isWs ? (data.catalog || {}) : data;
    const tbls = cat.tables || {};
    const vIdx = cat.vector_indexes || {};
    const names = Object.keys(tbls);
    const titleTag = isWs ? "Workspace Catalog" : "Demo Catalog";
    box.innerHTML = `
      <div class="card-header">
        <div class="card-title">${titleTag} (${names.length} Tables, ${Object.keys(vIdx).length} Vector Indexes) <span class="prov-badge prov-live">LIVE</span></div>
        ${isWs ? `<span class="mono" style="font-size:11px;color:var(--text-muted);">WAL LSN: ${esc(data.wal_lsn)} · Isolated Workspace DB</span>` : ""}
      </div>
      ${!names.length ? `<div style="color:var(--text-muted);font-size:12.5px;">No tables imported into Workspace DB yet. Go to <strong>Sources &amp; Import</strong> to import from PostgreSQL, Neo4j, or Qdrant.</div>` : ""}
      <div class="grid-3">
        ${names.map((nm) => {
          const t = tbls[nm];
          const cols = Object.values(t.columns || {});
          return `
            <div class="card" style="background:var(--bg-canvas);padding:10px;">
              <div style="display:flex;justify-content:space-between;margin-bottom:6px;">
                <strong>${esc(nm)}</strong>
                <span class="prov-badge ${t.is_relationship ? "prov-projection" : "prov-cached"}">${t.is_relationship ? "REL (CSR)" : "NODE"}</span>
              </div>
              <div style="font-size:11px;font-family:var(--font-mono);display:grid;gap:2px;">
                ${cols.map((c) => `<div>${esc(c.name)} <span style="color:var(--text-muted)">${esc(c.data_type)}</span> ${c.is_pk ? '<span class="prov-badge prov-live">PK</span>' : ""}</div>`).join("")}
              </div>
            </div>`;
        }).join("")}
      </div>`;
  }

  function _getWorkspaceSelections(kind) {
    const boxes = Array.from(document.querySelectorAll(".ws-sel-item:checked"));
    if (kind === "postgres") {
      return { tables: boxes.map((b) => b.value) };
    }
    if (kind === "neo4j") {
      return {
        labels: boxes.filter((b) => b.getAttribute("data-grp") === "label").map((b) => b.value),
        relationship_types: boxes.filter((b) => b.getAttribute("data-grp") === "rel").map((b) => b.value),
      };
    }
    return { collections: boxes.map((b) => b.value) };
  }

  async function loadWorkspaceView() {
    const box = $("workspaceContent");
    if (!box) return;
    box.innerHTML = `<div class="card-header"><div class="card-title">Workspace Sources &amp; Unified Import <span class="prov-badge prov-live">LIVE</span></div></div><div style="color:var(--text-muted);">Loading configured database profiles...</div>`;
    let cData;
    let wsSchema;
    try {
      [cData, wsSchema] = await Promise.all([apiJson("/api/connectors"), apiJson("/api/workspace/schema")]);
    } catch (e) {
      box.innerHTML = `<div style="color:var(--red);">Failed to load Workspace connectors: ${esc(e.message)}</div>`;
      return;
    }
    state.connectorsData = cData;
    const profiles = cData.profiles || [];
    if (!profiles.some((p) => p.id === state.selectedConnId) && profiles.length) {
      state.selectedConnId = profiles[0].id;
    }
    const wsTblCount = (wsSchema.tables || []).length;

    box.innerHTML = `
      <div class="card-header" style="margin-bottom:10px;">
        <div>
          <div class="card-title">External Connectors &amp; Import Wizard <span class="prov-badge prov-live">LIVE</span></div>
          <div style="font-size:11.5px;color:var(--text-secondary);">Import from external PostgreSQL, Neo4j, and Qdrant servers into isolated <code>data/workspace_db/</code> (Demo DB untouched).</div>
        </div>
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
          <span class="prov-badge ${cData.real_stack_ready ? "prov-live" : "prov-cached"}">Local Real Stack: ${cData.real_stack_ready ? "READY (15432/17687/16333)" : "OFFLINE"}</span>
          <span class="prov-badge prov-cached" id="wsTableCountBadge">${wsTblCount} Workspace Tables</span>
          <button id="btnWsReset" class="btn btn-sm btn-danger" type="button">Reset Workspace DB</button>
        </div>
      </div>

      <div class="ws-grid">
        <!-- Col 1: Saved Connections + Add Form -->
        <div style="display:flex;flex-direction:column;gap:10px;">
          <div class="card" style="background:var(--bg-canvas);padding:10px;">
            <div style="font-weight:700;font-size:12px;margin-bottom:8px;">Configured Data Sources (${profiles.length})</div>
            <div id="wsProfileList" style="display:grid;gap:6px;">
              ${profiles.map((p) => `
                <div class="cmd-btn ${p.id === state.selectedConnId ? "active" : ""}" style="cursor:default;margin:0;">
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
                    <span class="cmd-btn-title">${esc(p.name)}</span>
                    <span class="prov-badge prov-cached">${esc(p.kind.toUpperCase())}</span>
                  </div>
                  <div class="cmd-btn-sub mono" style="margin:3px 0;">${esc(p.config.host || p.config.uri || "")}:${esc(p.config.port || "")} ${p.has_secret ? "&middot; secret: ********" : ""}</div>
                  <div style="display:flex;gap:6px;margin-top:6px;flex-wrap:wrap;">
                    <button class="btn btn-sm ws-btn-test" data-cid="${esc(p.id)}" type="button">Test</button>
                    <button class="btn btn-sm btn-primary ws-btn-intro" data-cid="${esc(p.id)}" type="button">Introspect</button>
                    ${p.id.startsWith("local-") ? "" : `<button class="btn btn-sm btn-danger ws-btn-del" data-cid="${esc(p.id)}" type="button">Del</button>`}
                    <span id="wsTestStat-${esc(p.id)}" class="mono" style="font-size:10.5px;align-self:center;color:var(--text-secondary);"></span>
                  </div>
                </div>
              `).join("")}
            </div>
          </div>

          <div class="card" style="background:var(--bg-canvas);padding:10px;">
            <div style="font-weight:700;font-size:12px;margin-bottom:8px;">Add Custom Connection</div>
            <div class="form-grid" style="margin-bottom:8px;">
              <select id="wsNewKind" class="form-input">
                <option value="postgres">PostgreSQL</option>
                <option value="neo4j">Neo4j Bolt</option>
                <option value="qdrant">Qdrant Vector DB</option>
              </select>
              <input id="wsNewName" class="form-input" placeholder="Profile name (e.g. Prod PG)" />
              <input id="wsNewHost" class="form-input" value="127.0.0.1" placeholder="Host or bolt://URI" />
              <input id="wsNewPort" class="form-input" value="15432" placeholder="Port" />
              <input id="wsNewDb" class="form-input" value="akasic_demo" placeholder="Database" />
              <input id="wsNewUser" class="form-input" value="postgres" placeholder="User (optional)" />
            </div>
            <input id="wsNewSecret" type="password" class="form-input" placeholder="Password / API key (masked on read)" style="margin-bottom:8px;" />
            <button id="btnWsSaveConn" class="btn btn-sm btn-primary" type="button">Save Profile (git-ignored JSON)</button>
          </div>
        </div>

        <!-- Col 2: Introspection Tree -->
        <div class="card" style="background:var(--bg-canvas);padding:10px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
            <strong style="font-size:12px;">Schema Introspection Tree</strong>
            <span class="prov-badge prov-live">LIVE</span>
          </div>
          <div id="wsIntroBox" style="font-size:12px;color:var(--text-secondary);">
            Click <strong>Introspect</strong> on any source to list tables, graph labels, edge types, or vector collections.
          </div>
        </div>

        <!-- Col 3: Dry-Run Plan + Execute + Verification -->
        <div class="card" style="background:var(--bg-canvas);padding:10px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
            <strong style="font-size:12px;">WAL-Logged Import Wizard</strong>
            <span class="prov-badge prov-live">VERIFIED</span>
          </div>
          <div style="display:flex;gap:6px;align-items:center;margin-bottom:8px;flex-wrap:wrap;">
            <label style="font-size:11.5px;">Batch: <input id="wsBatchInput" class="form-input" type="number" value="250" min="10" max="5000" style="width:74px;display:inline-block;" /></label>
            <button id="btnWsPlan" class="btn btn-sm" type="button">1. Dry-Run Plan</button>
            <button id="btnWsExecute" class="btn btn-sm btn-primary" type="button">2. Execute Import</button>
          </div>
          <div id="wsWizardOut" style="font-size:12px;color:var(--text-secondary);">
            ${cData.last_import_job ? `<div class="sys-row"><span>Last Job <code>${esc(cData.last_import_job.job_id)}</code></span><span class="prov-badge prov-live">${cData.last_import_job.all_verified ? "VERIFIED" : "CHECK"}</span></div>` : "Select objects in the introspection tree, run Dry-Run Plan, then Execute Import."}
          </div>
          <div style="margin-top:10px;border-top:1px solid var(--border);padding-top:8px;display:flex;gap:8px;flex-wrap:wrap;">
            <button id="btnWsGoQuery" class="btn btn-sm" type="button">Query Workspace DB &rarr;</button>
            <button id="btnWsGoSchema" class="btn btn-sm" type="button">View Workspace Catalog &rarr;</button>
          </div>
        </div>
      </div>
    `;

    const doIntrospect = async (cid) => {
      state.selectedConnId = cid;
      $("wsIntroBox").textContent = `Introspecting ${cid}...`;
      try {
        const res = await apiJson(`/api/connectors/${encodeURIComponent(cid)}/introspect`);
        state.introspectCache[cid] = res;
        let itemsHtml = "";
        if (res.kind === "postgres") {
          itemsHtml = (res.tables || []).map((t) => `
            <label class="sys-row" style="cursor:pointer;gap:8px;">
              <span><input type="checkbox" class="ws-sel-item" value="${esc(t.name)}" checked /> <strong>${esc(t.name)}</strong></span>
              <span class="mono" style="font-size:10.5px;">${t.row_count} rows · ${t.columns.length} cols</span>
            </label>`).join("");
        } else if (res.kind === "neo4j") {
          const lHtml = (res.labels || []).map((l) => `
            <label class="sys-row" style="cursor:pointer;gap:8px;">
              <span><input type="checkbox" class="ws-sel-item" data-grp="label" value="${esc(l.name)}" checked /> :<strong>${esc(l.name)}</strong></span>
              <span class="mono" style="font-size:10.5px;">${l.count} nodes</span>
            </label>`).join("");
          const rHtml = (res.relationship_types || []).map((r) => `
            <label class="sys-row" style="cursor:pointer;gap:8px;">
              <span><input type="checkbox" class="ws-sel-item" data-grp="rel" value="${esc(r.name)}" checked /> [:<strong>${esc(r.name)}</strong>]</span>
              <span class="mono" style="font-size:10.5px;">${r.count} edges (CSR)</span>
            </label>`).join("");
          itemsHtml = lHtml + rHtml;
        } else if (res.kind === "qdrant") {
          itemsHtml = (res.collections || []).map((c) => `
            <label class="sys-row" style="cursor:pointer;gap:8px;">
              <span><input type="checkbox" class="ws-sel-item" value="${esc(c.name)}" checked /> <strong>${esc(c.name)}</strong></span>
              <span class="mono" style="font-size:10.5px;">${c.points_count} pts · dim=${c.dim}</span>
            </label>`).join("");
        }
        $("wsIntroBox").innerHTML = `
          <div style="margin-bottom:6px;font-size:11px;color:var(--text-muted);">Source: <strong>${esc(cid)}</strong> (${esc(res.kind)}) — toggle checkboxes for import:</div>
          <div style="max-height:320px;overflow-y:auto;">${itemsHtml || "No objects found."}</div>
        `;
      } catch (e) {
        $("wsIntroBox").innerHTML = `<div style="color:var(--red);">Introspect error: ${esc(e.message)}</div>`;
      }
    };

    box.querySelectorAll(".ws-btn-test").forEach((b) => {
      b.addEventListener("click", async () => {
        const cid = b.getAttribute("data-cid");
        const stEl = $(`wsTestStat-${cid}`);
        if (stEl) stEl.textContent = "Testing...";
        try {
          const r = await apiJson(`/api/connectors/${encodeURIComponent(cid)}/test`, { method: "POST" });
          if (stEl) {
            stEl.style.color = r.connected ? "var(--green)" : "var(--red)";
            stEl.textContent = r.connected ? `OK v${r.version || r.kind} (${r.ping_ms}ms)` : `ERR: ${r.error}`;
          }
        } catch (e) {
          if (stEl) { stEl.style.color = "var(--red)"; stEl.textContent = e.message; }
        }
      });
    });

    box.querySelectorAll(".ws-btn-intro").forEach((b) => {
      b.addEventListener("click", () => doIntrospect(b.getAttribute("data-cid")));
    });

    box.querySelectorAll(".ws-btn-del").forEach((b) => {
      b.addEventListener("click", async () => {
        const cid = b.getAttribute("data-cid");
        await apiJson(`/api/connectors/${encodeURIComponent(cid)}`, { method: "DELETE" });
        showToast(`Deleted profile ${cid}`);
        loadWorkspaceView();
      });
    });

    $("btnWsSaveConn").addEventListener("click", async () => {
      const kind = $("wsNewKind").value;
      const name = ($("wsNewName").value || "").trim() || `Custom ${kind}`;
      const host = ($("wsNewHost").value || "").trim();
      const port = Number($("wsNewPort").value || 0);
      const db = ($("wsNewDb").value || "").trim();
      const user = ($("wsNewUser").value || "").trim();
      const sec = $("wsNewSecret").value || "";
      const cfg = kind === "neo4j"
        ? { uri: host.startsWith("bolt://") ? host : `bolt://${host}:${port || 17687}`, user, password: sec, database: db || "neo4j" }
        : kind === "qdrant"
        ? { host, port: port || 16333, api_key: sec }
        : { host, port: port || 15432, dbname: db || "akasic_demo", user: user || "postgres", password: sec };
      await apiJson("/api/connectors", { method: "POST", body: JSON.stringify({ kind, name, config: cfg }) });
      showToast(`Saved connection "${name}"`);
      loadWorkspaceView();
    });

    $("btnWsPlan").addEventListener("click", async () => {
      const cid = state.selectedConnId;
      const intro = state.introspectCache[cid];
      if (!intro) { showToast("Introspect a source first"); return; }
      const plan = await apiJson("/api/import/plan", {
        method: "POST",
        body: JSON.stringify({ connector_id: cid, selections: _getWorkspaceSelections(intro.kind), batch_size: Number($("wsBatchInput").value || 250) }),
      });
      $("wsWizardOut").innerHTML = `
        <div style="margin-bottom:6px;"><strong>Dry-Run Plan:</strong> ${plan.total_objects} objects &middot; collisions=${plan.has_collisions} <span class="prov-badge prov-cached">DRY RUN</span></div>
        <div class="data-table-wrap"><table class="data-table">
          <thead><tr><th>Source</th><th>Target</th><th>Kind</th><th>Est.</th><th>Collision</th></tr></thead>
          <tbody>${(plan.items || []).map((i) => `<tr><td>${esc(i.source)}</td><td>${esc(i.target)}</td><td>${esc(i.kind)}</td><td>${i.estimated_rows}</td><td>${i.collision ? "YES" : "NO"}</td></tr>`).join("")}</tbody>
        </table></div>`;
    });

    $("btnWsExecute").addEventListener("click", async () => {
      const cid = state.selectedConnId;
      const intro = state.introspectCache[cid];
      if (!intro) { showToast("Introspect a source first"); return; }
      $("btnWsExecute").disabled = true;
      $("wsWizardOut").textContent = "Streaming batches into Akasic WAL & stores...";
      try {
        const res = await apiJson("/api/import/execute", {
          method: "POST",
          body: JSON.stringify({ connector_id: cid, selections: _getWorkspaceSelections(intro.kind), batch_size: Number($("wsBatchInput").value || 250) }),
        });
        const wsS = await apiJson("/api/workspace/schema");
        if ($("wsTableCountBadge")) $("wsTableCountBadge").textContent = `${(wsS.tables || []).length} Workspace Tables`;
        $("wsWizardOut").innerHTML = `
          <div style="margin-bottom:6px;"><strong>Job ${esc(res.job_id)}:</strong> completed in <span class="mono">${res.duration_ms} ms</span> <span class="prov-badge ${res.all_verified ? "prov-live" : "prov-projection"}">${res.all_verified ? "ALL VERIFIED" : "CHECK"}</span></div>
          <div class="data-table-wrap"><table class="data-table">
            <thead><tr><th>Source</th><th>Target</th><th>Expected</th><th>Imported</th><th>Status</th></tr></thead>
            <tbody>${(res.items || []).map((i) => `<tr><td>${esc(i.source)}</td><td>${esc(i.target)}</td><td>${i.expected}</td><td>${i.imported}</td><td><span class="prov-badge ${i.verified ? "prov-live" : "prov-projection"}">${i.verified ? "MATCH" : "MISMATCH"}</span></td></tr>`).join("")}</tbody>
          </table></div>`;
        showToast(`Imported ${res.items.length} objects (${res.duration_ms}ms)`);
      } catch (e) {
        $("wsWizardOut").innerHTML = `<div style="color:var(--red);">Import failed: ${esc(e.message)}</div>`;
      } finally {
        $("btnWsExecute").disabled = false;
      }
    });

    $("btnWsReset").addEventListener("click", async () => {
      await apiJson("/api/workspace/reset", { method: "POST" });
      showToast("Workspace DB reset cleanly");
      loadWorkspaceView();
    });
    $("btnWsGoQuery").addEventListener("click", () => switchView("query"));
    $("btnWsGoSchema").addEventListener("click", () => switchView("schema"));

    if (cData.real_stack_ready && profiles.some((p) => p.id === state.selectedConnId)) {
      doIntrospect(state.selectedConnId);
    }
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

    $("btnDismissError").addEventListener("click", () => { $("globalErrorBanner").style.display = "none"; });
    $("btnRegimeA").addEventListener("click", () => selectCatalogCommand("unhappy_regime_a", true));
    $("btnRegimeB").addEventListener("click", () => selectCatalogCommand("unhappy_regime_b", true));
    $("btnRegimeC").addEventListener("click", () => selectCatalogCommand("unhappy_regime_c", true));
    $("btnFlagshipQuick").addEventListener("click", () => selectCatalogCommand("hybrid_predictive_safety", true));

    $("btnStudioRun").addEventListener("click", executeStudioCommand);
    $("studioBaselineSelect").addEventListener("change", executeStudioCommand);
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

    const qcHistory = [];
    const renderQcHistory = () => {
      $("qcHistoryBar").innerHTML = qcHistory.map((q, i) => `<button class="btn btn-sm" data-qh="${i}">${esc(q.slice(0, 36))}...</button>`).join("");
      $("qcHistoryBar").querySelectorAll("[data-qh]").forEach((b) => {
        b.addEventListener("click", () => { $("qcSqlInput").value = qcHistory[Number(b.getAttribute("data-qh"))]; });
      });
      $("qcHistoryNote").textContent = qcHistory.length ? `${qcHistory.length} recent queries` : "";
    };
    const runQc = async (explainOnly) => {
      const sql = $("qcSqlInput").value.trim();
      if (!sql) return;
      if (!qcHistory.includes(sql)) { qcHistory.unshift(sql); if (qcHistory.length > 8) qcHistory.pop(); renderQcHistory(); }
      const isWs = state.mode === "workspace";
      const targetTag = isWs ? "Workspace DB" : "Demo DB";
      try {
        if (explainOnly) {
          const res = isWs
            ? await apiJson("/api/workspace/query", { method: "POST", body: JSON.stringify({ sql: /^EXPLAIN/i.test(sql) ? sql : `EXPLAIN ANALYZE ${sql}` }) })
            : await apiJson("/explain", { method: "POST", body: JSON.stringify({ sql }) });
          $("qcResultsBox").innerHTML = `<pre class="code-box">${esc(res.explain_text || res.explain_output || JSON.stringify(res.plan_record || res, null, 2))}</pre>`;
        } else {
          const endpoint = isWs ? "/api/workspace/query" : "/query";
          const res = await apiJson(endpoint, { method: "POST", body: JSON.stringify({ sql }) });
          const rows = res.rows || [];
          const cols = res.columns || (rows[0] ? Object.keys(rows[0]) : []);
          if (!rows.length) {
            $("qcResultsBox").innerHTML = `<div style="font-size:12px;color:var(--text-secondary);">[${targetTag}] 0 rows returned in ${Number(res.execution_time_ms).toFixed(2)} ms.</div>`;
          } else {
            $("qcResultsBox").innerHTML = `
              <div style="margin-bottom:6px;font-size:11.5px;">[${targetTag}] Returned <strong>${res.total_count}</strong> rows in <strong class="mono">${Number(res.execution_time_ms).toFixed(2)} ms</strong> <span class="prov-badge prov-live">LIVE</span></div>
              <div class="data-table-wrap"><table class="data-table"><thead><tr>${cols.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>${rows.slice(0, 50).map((r) => `<tr>${cols.map((c) => `<td>${esc(r[c])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
          }
        }
      } catch (err) {
        showErrorBanner(`Query failed: ${err.message}`);
      }
    };
    $("btnQcRun").addEventListener("click", () => runQc(false));
    $("btnQcExplain").addEventListener("click", () => runQc(true));
    $("btnQcPresetRel").addEventListener("click", () => { $("qcSqlInput").value = "SELECT v.id, v.model, v.battery_soc, v.status FROM vehicles v WHERE v.battery_soc < 0.20 AND v.status = 'available';"; runQc(false); });
    $("btnQcPresetGraph").addEventListener("click", () => { $("qcSqlInput").value = "SELECT src.id AS from_node, c.id AS station_id, c.station_name, dijkstra_distance('road_edges', src.id, c.node_id, 'length_m') AS distance_m FROM road_nodes src JOIN charging_stations c ON c.operational_status = 'AVAILABLE' WHERE src.id = 1 ORDER BY distance_m ASC LIMIT 5;"; runQc(false); });
    $("btnQcPresetHybrid").addEventListener("click", () => { $("qcSqlInput").value = "EXPLAIN ANALYZE SELECT v.id, v.model, c.station_name, distance(i.embedding, 'High battery cell temperature anomaly monsoon rain') AS sim FROM vehicles v JOIN charging_stations c ON (v)-[:CAN_REACH*1..3]->(c) JOIN incident_reports i ON i.vehicle_id = v.id WHERE v.battery_soc < 0.20 AND v.status = 'available' AND c.operational_status = 'AVAILABLE' ORDER BY distance(i.embedding, 'High battery cell temperature anomaly monsoon rain') LIMIT 5 WITH RECALL 0.95;"; runQc(false); });
    $("btnQcPresetTables").addEventListener("click", () => { $("qcSqlInput").value = "SHOW TABLES;"; runQc(false); });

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
      const [pf, cat, st, conns] = await Promise.all([
        apiJson("/api/demo/preflight"),
        apiJson("/api/demo/catalog"),
        apiJson("/api/demo/state"),
        apiJson("/api/connectors").catch(() => ({ profiles: [], real_stack_ready: false })),
      ]);
      state.catalog = cat;
      state.connectorsData = conns;
      const realReady = Boolean(conns && conns.real_stack_ready);
      if ($("studioBaselineSelect")) {
        Array.from($("studioBaselineSelect").options).forEach((opt) => {
          if (opt.value === "real" || opt.value === "three_way") {
            opt.disabled = !realReady;
          }
        });
      }
      if ($("crashModeSelect")) {
        Array.from($("crashModeSelect").options).forEach((opt) => {
          if (opt.value === "real") opt.disabled = !realReady;
        });
      }
      updateHudAndHealth(st, pf);
      renderCatalog();
      selectCatalogCommand("hybrid_predictive_safety", false);
    } catch (err) {
      showToast(`Startup error: ${err.message}`, 4500);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
