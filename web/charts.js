/* Native Dark/Light Theme SVG Charting & Animated Architecture Visualizers */
(function (global) {
  "use strict";

  const LIGHT_VARS = {
    "--bg-canvas": "#f5f7fa",
    "--bg-surface": "#ffffff",
    "--bg-elevated": "#eef2f6",
    "--border": "rgba(15, 23, 42, 0.12)",
    "--border-strong": "rgba(15, 23, 42, 0.22)",
    "--text-primary": "#0f172a",
    "--text-secondary": "#475569",
    "--text-muted": "#64748b",
    "--accent": "#0284c7",
    "--green": "#059669",
    "--amber": "#d97706",
  };

  function cssVar(name, fallback) {
    try {
      const theme = document.documentElement.getAttribute("data-theme");
      if (theme === "light" && LIGHT_VARS[name]) {
        return LIGHT_VARS[name];
      }
      const val = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
      return val || fallback;
    } catch (_) {
      return fallback;
    }
  }

  function esc(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function renderWaterfall(el, akaStages, convStages, projectionMs) {
    if (!el) return;
    const allAka = akaStages || [];
    const allConv = convStages || [];
    const totalAka = allAka.reduce((s, x) => s + Number(x.ms || 0), 0);
    const totalConv = allConv.reduce((s, x) => s + Number(x.ms || 0), 0);
    const maxVal = Math.max(totalAka, totalConv, Number(projectionMs || 0), 0.5);

    const colors = {
      "SQLite": "#60a5fa",
      "Graph Worker": "#f59e0b",
      "Vector Worker": "#ef4444",
      "App Layer": "#a78bfa",
      "Conventional Stack": "#f97316",
    };

    const rowSvg = (label, stages, yOffset, isAkasic) => {
      let x = 140;
      const barW = 460;
      let total = 0;
      let segments = "";
      if (!stages.length) {
        segments = `<rect x="${x}" y="${yOffset}" width="4" height="18" rx="3" fill="${cssVar("--text-muted", "#6c798a")}"></rect>`;
      } else {
        for (const st of stages) {
          const ms = Math.max(0.01, Number(st.ms || 0));
          total += ms;
          const w = Math.max(3, (ms / maxVal) * barW);
          const fill = isAkasic ? cssVar("--green", "#10b981") : (colors[st.system] || "#f59e0b");
          segments += `
            <rect x="${x.toFixed(1)}" y="${yOffset}" width="${w.toFixed(1)}" height="18" rx="2" fill="${fill}" opacity="0.9">
              <title>${esc(st.stage)}: ${ms.toFixed(3)} ms (${esc(st.detail || "")})</title>
            </rect>`;
          x += w + 1;
        }
      }
      if (!isAkasic && projectionMs > total) {
        const extraMs = projectionMs - total;
        const wExt = Math.max(4, (extraMs / maxVal) * barW);
        segments += `
          <rect x="${x.toFixed(1)}" y="${yOffset}" width="${wExt.toFixed(1)}" height="18" rx="2"
                fill="none" stroke="${cssVar("--amber", "#f59e0b")}" stroke-dasharray="3,2" stroke-width="1.5">
            <title>PROJECTION network delay: +${extraMs.toFixed(2)} ms</title>
          </rect>`;
      }
      return `
        <text x="8" y="${yOffset + 13}" fill="${cssVar("--text-primary", "#edf2f7")}" font-size="11" font-weight="600">${esc(label)}</text>
        ${segments}
        <text x="615" y="${yOffset + 13}" fill="${cssVar("--text-secondary", "#9aa7b8")}" font-size="11" font-family="monospace">${total.toFixed(2)} ms</text>
      `;
    };

    el.innerHTML = `
      <svg viewBox="0 0 700 84" width="100%" height="84" role="img" aria-label="Stage Latency Waterfall">
        ${rowSvg("Akasic (1 Process)", allAka, 10, true)}
        ${rowSvg("Conventional (IPC)", allConv, 44, false)}
      </svg>`;
  }

  function renderPacketFlow(el, opts) {
    if (!el) return;
    const wireBytes = Number(opts.bytesTransferred || 0);
    const hops = Number(opts.ipcHops || 0);
    const procs = Number(opts.processesCrossed || 1);
    const active = !!opts.animated;
    const bgElev = cssVar("--bg-elevated", "#171d26");
    const border = cssVar("--border-strong", "rgba(255,255,255,0.16)");
    const txt = cssVar("--text-primary", "#edf2f7");
    const muted = cssVar("--text-muted", "#6c798a");
    const green = cssVar("--green", "#10b981");
    const amber = cssVar("--amber", "#f59e0b");
    const accent = cssVar("--accent", "#38bdf8");

    const dur = opts.slowMo ? "2.8s" : "0.85s";
    const pulseA = active ? `<circle r="4.5" fill="${green}"><animateMotion dur="${dur}" repeatCount="2" path="M 123 45 L 180 45"/></circle><circle r="4.5" fill="${green}"><animateMotion dur="${dur}" repeatCount="2" path="M 395 45 L 455 45"/></circle>` : "";
    const pulseC1 = (active && hops >= 1)
      ? `<circle r="4.5" fill="${amber}"><animateMotion dur="${dur}" repeatCount="2" path="M 128 122 L 215 122"/></circle>`
      : "";
    const pulseC2 = (active && hops >= 2)
      ? `<circle r="4.5" fill="#ef4444"><animateMotion dur="${dur}" begin="${opts.slowMo ? "0.9s" : "0.2s"}" repeatCount="2" path="M 345 122 L 430 122"/></circle>`
      : "";

    el.innerHTML = `
      <svg viewBox="0 0 680 156" width="100%" height="156" role="img" aria-label="Execution Packet Flow Comparison">
        <!-- Lane 1: Akasic Zero-Copy -->
        <rect x="6" y="8" width="668" height="62" rx="8" fill="${bgElev}" stroke="${green}" stroke-opacity="0.45"/>
        <text x="18" y="25" fill="${green}" font-size="10.5" font-weight="700">AKASIC-HYBRID (1 PROCESS · ZERO WIRE SERIALIZATION)</text>
        <rect x="18" y="32" width="105" height="26" rx="4" fill="${cssVar("--bg-canvas","#0b0f14")}" stroke="${border}"/>
        <text x="70" y="49" text-anchor="middle" fill="${txt}" font-size="10.5">Parser + ALQP</text>
        <line x1="123" y1="45" x2="180" y2="45" stroke="${green}" stroke-width="1.8"/>
        <rect x="180" y="32" width="215" height="26" rx="4" fill="${cssVar("--bg-canvas","#0b0f14")}" stroke="${green}" stroke-opacity="0.5"/>
        <text x="287" y="49" text-anchor="middle" fill="${txt}" font-size="10.5">64-bit Ptr: Columnar + CSR + HNSW</text>
        <line x1="395" y1="45" x2="455" y2="45" stroke="${green}" stroke-width="1.8"/>
        <rect x="455" y="32" width="120" height="26" rx="4" fill="${cssVar("--bg-canvas","#0b0f14")}" stroke="${border}"/>
        <text x="515" y="49" text-anchor="middle" fill="${txt}" font-size="10.5">3 Graph Hops (In-Memory) · 0 IPC Hops</text>
        ${pulseA}

        <!-- Lane 2: Conventional Stack -->
        <rect x="6" y="82" width="668" height="66" rx="8" fill="${bgElev}" stroke="${border}"/>
        <text x="18" y="99" fill="${amber}" font-size="10.5" font-weight="700">CONVENTIONAL STACK (${procs} PROCESSES · ${hops} IPC HOPS · ${wireBytes.toLocaleString()} WIRE BYTES)</text>
        <rect x="18" y="108" width="110" height="28" rx="4" fill="${cssVar("--bg-canvas","#0b0f14")}" stroke="${accent}" stroke-opacity="0.55"/>
        <text x="73" y="126" text-anchor="middle" fill="${txt}" font-size="10.5">SQLite (File)</text>

        <line x1="128" y1="122" x2="215" y2="122" stroke="${hops >= 1 ? amber : muted}" stroke-width="1.8" stroke-dasharray="${hops >= 1 ? "0" : "4,3"}"/>
        <text x="171" y="116" text-anchor="middle" fill="${muted}" font-size="9">TCP pickle</text>

        <rect x="215" y="108" width="130" height="28" rx="4" fill="${cssVar("--bg-canvas","#0b0f14")}" stroke="${hops >= 1 ? amber : border}"/>
        <text x="280" y="126" text-anchor="middle" fill="${txt}" font-size="10.5">Graph Worker (TCP)</text>

        <line x1="345" y1="122" x2="430" y2="122" stroke="${hops >= 2 ? "#ef4444" : muted}" stroke-width="1.8" stroke-dasharray="${hops >= 2 ? "0" : "4,3"}"/>
        <text x="387" y="116" text-anchor="middle" fill="${muted}" font-size="9">IDs + vec</text>

        <rect x="430" y="108" width="135" height="28" rx="4" fill="${cssVar("--bg-canvas","#0b0f14")}" stroke="${hops >= 2 ? "#ef4444" : border}"/>
        <text x="497" y="126" text-anchor="middle" fill="${txt}" font-size="10.5">Vector Worker (TCP)</text>

        <rect x="578" y="108" width="84" height="28" rx="4" fill="${cssVar("--bg-canvas","#0b0f14")}" stroke="${border}"/>
        <text x="620" y="126" text-anchor="middle" fill="${txt}" font-size="10">App Glue</text>
        ${pulseC1}
        ${pulseC2}
      </svg>`;
  }

  function renderPlannerHeatmap(el, rows, onCellClick) {
    if (!el || !rows || !rows.length) return;
    const sgVals = Array.from(new Set(rows.map((r) => Number(r.sigma_g)))).sort((a, b) => a - b);
    const glsVals = Array.from(new Set(rows.map((r) => Number(r.target_gls ?? r.measured_gls)))).sort((a, b) => a - b);

    const cellMap = new Map();
    for (const r of rows) {
      const k = `${Number(r.sigma_g)}|${Number(r.target_gls ?? r.measured_gls)}`;
      cellMap.set(k, r);
    }

    const padL = 78;
    const padT = 26;
    const cellW = 74;
    const cellH = 34;
    const width = padL + glsVals.length * cellW + 18;
    const height = padT + sgVals.length * cellH + 34;

    const stratColor = { A: "#38bdf8", B: "#10b981", C: "#f59e0b" };
    let body = `<text x="${padL + (glsVals.length * cellW) / 2}" y="14" text-anchor="middle" fill="${cssVar("--text-secondary", "#9aa7b8")}" font-size="11" font-weight="600">Target GLS (Local vs Global Selectivity Skew)</text>`;

    glsVals.forEach((g, gi) => {
      body += `<text x="${padL + gi * cellW + cellW / 2}" y="${height - 10}" text-anchor="middle" fill="${cssVar("--text-secondary", "#9aa7b8")}" font-size="10.5" font-family="monospace">GLS ${g}</text>`;
    });

    sgVals.forEach((sg, si) => {
      const y = padT + si * cellH;
      body += `<text x="${padL - 8}" y="${y + 21}" text-anchor="end" fill="${cssVar("--text-secondary", "#9aa7b8")}" font-size="10.5" font-family="monospace">sg=${(sg * 100).toFixed(1)}%</text>`;
      glsVals.forEach((g, gi) => {
        const x = padL + gi * cellW;
        const row = cellMap.get(`${sg}|${g}`);
        const strat = row ? String(row.alqp_strategy || row.oracle_strategy || "B").trim() : "B";
        const reg = row ? Number(row.alqp_regret || 1.0) : 1.0;
        const opacity = Math.max(0.28, Math.min(0.92, 1.0 - (reg - 1.0) * 0.16));
        const fill = stratColor[strat] || "#64748b";
        body += `
          <g class="hm-cell" data-sg="${sg}" data-gls="${g}">
            <rect x="${x + 2}" y="${y + 2}" width="${cellW - 4}" height="${cellH - 4}" rx="4" fill="${fill}" fill-opacity="${opacity.toFixed(2)}" stroke="${cssVar("--border", "rgba(255,255,255,0.1)")}">
              <title>sigma_g=${sg}, GLS=${g} | ALQP=${strat} (regret=${reg.toFixed(2)}x) vs Static=${row ? Number(row.static_regret).toFixed(2) : "-"}x</title>
            </rect>
            <text x="${x + cellW / 2}" y="${y + 16}" text-anchor="middle" fill="#06121c" font-size="11" font-weight="700">${esc(strat)} ${reg.toFixed(2)}x</text>
            <text x="${x + cellW / 2}" y="${y + 28}" text-anchor="middle" fill="#06121c" font-size="9" font-family="monospace">st:${row ? Number(row.static_regret).toFixed(2) : "-"}x</text>
          </g>`;
      });
    });

    el.innerHTML = `<svg viewBox="0 0 ${width} ${height}" width="100%" style="max-height:360px;">${body}</svg>`;
    if (onCellClick) {
      el.querySelectorAll(".hm-cell").forEach((node) => {
        node.addEventListener("click", () => {
          const sg = Number(node.getAttribute("data-sg"));
          const gls = Number(node.getAttribute("data-gls"));
          onCellClick(sg, gls, cellMap.get(`${sg}|${gls}`));
        });
      });
    }
  }

  function renderBarSeriesSVG(el, cfg) {
    if (!el) return;
    const labels = cfg.labels || [];
    const series = cfg.series || [];
    const w = 520;
    const h = 220;
    const padL = 52;
    const padR = 16;
    const padT = 22;
    const padB = 34;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;

    let maxY = 0.001;
    series.forEach((s) => s.values.forEach((v) => { if (Number(v) > maxY) maxY = Number(v); }));
    maxY *= 1.15;

    let svg = "";
    const gridN = 4;
    for (let i = 0; i <= gridN; i++) {
      const yVal = (maxY * i) / gridN;
      const y = padT + plotH - (yVal / maxY) * plotH;
      svg += `<line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="${cssVar("--border", "rgba(255,255,255,0.08)")}"/>`;
      svg += `<text x="${padL - 6}" y="${y + 3}" text-anchor="end" fill="${cssVar("--text-muted", "#6c798a")}" font-size="9.5" font-family="monospace">${yVal >= 100 ? yVal.toFixed(0) : yVal.toFixed(1)}</text>`;
    }

    const groupW = plotW / Math.max(1, labels.length);
    const barW = Math.max(8, (groupW - 12) / Math.max(1, series.length));
    labels.forEach((lbl, li) => {
      const gx = padL + li * groupW + 6;
      series.forEach((s, si) => {
        const val = Number(s.values[li] || 0);
        const bh = (val / maxY) * plotH;
        const bx = gx + si * barW;
        const by = padT + plotH - bh;
        svg += `
          <rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${(barW - 2).toFixed(1)}" height="${Math.max(2, bh).toFixed(1)}" rx="2" fill="${s.color}">
            <title>${esc(s.name)} @ ${esc(lbl)}: ${val}</title>
          </rect>`;
      });
      svg += `<text x="${(gx + (barW * series.length) / 2).toFixed(1)}" y="${h - 10}" text-anchor="middle" fill="${cssVar("--text-secondary", "#9aa7b8")}" font-size="10">${esc(lbl)}</text>`;
    });

    // Legend
    let lx = padL;
    series.forEach((s) => {
      svg += `<rect x="${lx}" y="6" width="10" height="8" rx="2" fill="${s.color}"/>`;
      svg += `<text x="${lx + 14}" y="13" fill="${cssVar("--text-secondary", "#9aa7b8")}" font-size="10">${esc(s.name)}</text>`;
      lx += 140;
    });

    el.innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="220">${svg}</svg>`;
  }

  function renderLineChartSVG(el, cfg) {
    if (!el) return;
    const labels = cfg.labels || [];
    const series = cfg.series || [];
    const w = 520;
    const h = 220;
    const padL = 52;
    const padR = 18;
    const padT = 24;
    const padB = 34;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;

    let maxY = 0.001;
    series.forEach((s) => s.values.forEach((v) => { if (Number(v) > maxY) maxY = Number(v); }));
    maxY *= 1.15;

    let svg = "";
    for (let i = 0; i <= 4; i++) {
      const yVal = (maxY * i) / 4;
      const y = padT + plotH - (yVal / maxY) * plotH;
      svg += `<line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="${cssVar("--border", "rgba(255,255,255,0.08)")}"/>`;
      svg += `<text x="${padL - 6}" y="${y + 3}" text-anchor="end" fill="${cssVar("--text-muted", "#6c798a")}" font-size="9.5" font-family="monospace">${yVal >= 100 ? yVal.toFixed(0) : yVal.toFixed(1)}</text>`;
    }

    const stepX = plotW / Math.max(1, labels.length - 1);
    series.forEach((s) => {
      const pts = s.values.map((v, idx) => {
        const x = padL + idx * stepX;
        const y = padT + plotH - (Number(v) / maxY) * plotH;
        return [x, y, Number(v)];
      });
      const poly = pts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
      svg += `<polyline fill="none" stroke="${s.color}" stroke-width="2.2" points="${poly}"/>`;
      pts.forEach((p, idx) => {
        svg += `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="3.6" fill="${s.color}"><title>${esc(s.name)} @ ${esc(labels[idx])}: ${p[2]}</title></circle>`;
      });
    });

    labels.forEach((lbl, idx) => {
      const x = padL + idx * stepX;
      svg += `<text x="${x.toFixed(1)}" y="${h - 10}" text-anchor="middle" fill="${cssVar("--text-secondary", "#9aa7b8")}" font-size="9.5">${esc(lbl)}</text>`;
    });

    let lx = padL;
    series.forEach((s) => {
      svg += `<rect x="${lx}" y="6" width="10" height="8" rx="2" fill="${s.color}"/>`;
      svg += `<text x="${lx + 14}" y="13" fill="${cssVar("--text-secondary", "#9aa7b8")}" font-size="10">${esc(s.name)}</text>`;
      lx += 165;
    });

    el.innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="220">${svg}</svg>`;
  }

  function renderRoadMapSVG(el, mapData, highlightPath, zoomState) {
    if (!el || !mapData) return;
    const nodes = mapData.road_nodes || [];
    const edges = mapData.road_edges || [];
    const stations = mapData.charging_stations || [];
    const vehicles = mapData.vehicles || [];
    const weather = mapData.weather_events || [];

    if (!nodes.length) {
      el.innerHTML = `<div style="padding:20px;color:var(--text-muted)">No spatial coordinates loaded.</div>`;
      return;
    }

    let minLat = Infinity, maxLat = -Infinity, minLon = Infinity, maxLon = -Infinity;
    nodes.forEach((n) => {
      if (n.latitude < minLat) minLat = n.latitude;
      if (n.latitude > maxLat) maxLat = n.latitude;
      if (n.longitude < minLon) minLon = n.longitude;
      if (n.longitude > maxLon) maxLon = n.longitude;
    });
    const spanLat = Math.max(0.005, maxLat - minLat);
    const spanLon = Math.max(0.005, maxLon - minLon);

    const W = 760, H = 440, pad = 34;
    const scale = (zoomState && zoomState.scale) || 1.0;
    const panX = (zoomState && zoomState.x) || 0;
    const panY = (zoomState && zoomState.y) || 0;

    const projX = (lon) => pad + ((lon - minLon) / spanLon) * (W - 2 * pad);
    const projY = (lat) => H - pad - ((lat - minLat) / spanLat) * (H - 2 * pad);

    const nodeById = new Map(nodes.map((n) => [Number(n.id), n]));
    const hlSet = new Set();
    if (highlightPath && highlightPath.length > 1) {
      for (let i = 0; i < highlightPath.length - 1; i++) {
        hlSet.add(`${highlightPath[i]}-${highlightPath[i + 1]}`);
        hlSet.add(`${highlightPath[i + 1]}-${highlightPath[i]}`);
      }
    }

    let g = `<g transform="translate(${panX}, ${panY}) scale(${scale})">`;

    // Weather semi-transparent alert radii anchored around key grid nodes
    weather.forEach((w, idx) => {
      const n = nodes[(idx * 17 + 5) % nodes.length];
      if (!n) return;
      g += `<circle cx="${projX(n.longitude).toFixed(1)}" cy="${projY(n.latitude).toFixed(1)}" r="${28 + w.severity * 6}" fill="#f59e0b" fill-opacity="0.08" stroke="#f59e0b" stroke-opacity="0.35" stroke-dasharray="4,3"><title>${esc(w.event_type)} (Severity ${w.severity})</title></circle>`;
    });

    // Road Edges
    edges.forEach(([u, v]) => {
      const nu = nodeById.get(Number(u));
      const nv = nodeById.get(Number(v));
      if (!nu || !nv) return;
      const isHl = hlSet.has(`${u}-${v}`);
      g += `<line x1="${projX(nu.longitude).toFixed(1)}" y1="${projY(nu.latitude).toFixed(1)}" x2="${projX(nv.longitude).toFixed(1)}" y2="${projY(nv.latitude).toFixed(1)}" stroke="${isHl ? "#38bdf8" : "rgba(148,163,184,0.28)"}" stroke-width="${isHl ? 3.2 : 1.1}"/>`;
    });

    // Vehicles
    vehicles.forEach((v) => {
      const low = Number(v.battery_soc) < 0.2;
      const col = low ? "#ef4444" : "#10b981";
      g += `<circle cx="${projX(v.longitude).toFixed(1)}" cy="${projY(v.latitude).toFixed(1)}" r="${low ? 3.8 : 2.6}" fill="${col}" opacity="0.88"><title>Vehicle #${v.id} (${esc(v.model)}) SoC=${(Number(v.battery_soc)*100).toFixed(0)}% [${esc(v.status)}]</title></circle>`;
    });

    // Charging Stations
    stations.forEach((s) => {
      const avail = s.operational_status === "AVAILABLE";
      const col = avail ? "#38bdf8" : "#64748b";
      const x = projX(s.longitude);
      const y = projY(s.latitude);
      g += `<rect x="${(x - 5).toFixed(1)}" y="${(y - 5).toFixed(1)}" width="10" height="10" rx="2" fill="${col}" stroke="#0b0f14" stroke-width="1.5"><title>${esc(s.station_name)} (${esc(s.operational_status)}, ${s.capacity_kw}kW)</title></rect>`;
    });

    g += "</g>";
    el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="440" style="background:var(--bg-code);border-radius:8px;border:1px solid var(--border);">${g}</svg>`;
  }

  global.AkasicCharts = {
    renderWaterfall,
    renderPacketFlow,
    renderPlannerHeatmap,
    renderBarSeriesSVG,
    renderLineChartSVG,
    renderRoadMapSVG,
  };
})(window);
