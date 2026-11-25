/**
 * Akasic-Hybrid Dependency-Free SVG & Canvas Charting Engine
 * 100% Offline, Zero-CDN, Zero-dependency data visualization library.
 */

const AkasicCharts = (() => {

  /**
   * Helper: Create an SVG element with attributes
   */
  function createSvgEl(tag, attrs = {}) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, val] of Object.entries(attrs)) {
      el.setAttribute(key, val);
    }
    return el;
  }

  /**
   * 1. Multi-Series Responsive SVG Line Chart
   * @param {HTMLElement|string} target - Container element or ID
   * @param {Object} options - { series, xMin, xMax, yMin, yMax, xLabel, yLabel, width, height, isLogY }
   */
  function lineChart(target, options = {}) {
    const container = typeof target === "string" ? document.getElementById(target) : target;
    if (!container) return;

    const W = options.width || 600;
    const H = options.height || 280;
    const padL = options.padLeft || 55;
    const padR = options.padRight || 25;
    const padT = options.padTop || 25;
    const padB = options.padBottom || 40;

    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    let xMin = options.xMin !== undefined ? options.xMin : 0;
    let xMax = options.xMax !== undefined ? options.xMax : 1;
    let yMin = options.yMin !== undefined ? options.yMin : 0;
    let yMax = options.yMax !== undefined ? options.yMax : 10;

    // Auto-detect min/max if not explicitly provided
    if (options.series && options.series.length > 0) {
      if (options.xMax === undefined) {
        xMax = Math.max(...options.series.flatMap(s => s.points.map(p => p.x)));
      }
      if (options.yMax === undefined) {
        yMax = Math.max(...options.series.flatMap(s => s.points.map(p => p.y))) * 1.1;
      }
    }

    const svg = createSvgEl("svg", {
      viewBox: `0 0 ${W} ${H}`,
      width: "100%",
      height: "100%",
      style: "display:block; overflow:visible;"
    });

    // Background Grid
    const gridG = createSvgEl("g", { class: "grid" });
    const yTicks = 5;
    for (let i = 0; i <= yTicks; i++) {
      const yVal = yMin + (i / yTicks) * (yMax - yMin);
      const py = padT + plotH - (i / yTicks) * plotH;
      
      const line = createSvgEl("line", {
        x1: padL,
        y1: py,
        x2: padL + plotW,
        y2: py,
        stroke: "var(--border-subtle, rgba(255,255,255,0.08))",
        "stroke-width": "1"
      });
      gridG.appendChild(line);

      const label = createSvgEl("text", {
        x: padL - 8,
        y: py + 4,
        fill: "var(--text-muted, #64748B)",
        "font-size": "10",
        "font-family": "var(--font-mono, monospace)",
        "text-anchor": "end"
      });
      label.textContent = yVal >= 10 ? yVal.toFixed(0) : yVal.toFixed(1);
      gridG.appendChild(label);
    }

    // X Ticks
    const xTicks = 5;
    for (let j = 0; j <= xTicks; j++) {
      const xVal = xMin + (j / xTicks) * (xMax - xMin);
      const px = padL + (j / xTicks) * plotW;

      const label = createSvgEl("text", {
        x: px,
        y: padT + plotH + 18,
        fill: "var(--text-muted, #64748B)",
        "font-size": "10",
        "font-family": "var(--font-mono, monospace)",
        "text-anchor": "middle"
      });
      label.textContent = options.xFormat ? options.xFormat(xVal) : (xVal >= 1 ? xVal.toFixed(1) : xVal.toFixed(2));
      gridG.appendChild(label);
    }
    svg.appendChild(gridG);

    // Axis Labels
    if (options.xLabel) {
      const xLabel = createSvgEl("text", {
        x: padL + plotW / 2,
        y: H - 5,
        fill: "var(--text-secondary, #94A3B8)",
        "font-size": "11",
        "font-weight": "500",
        "text-anchor": "middle"
      });
      xLabel.textContent = options.xLabel;
      svg.appendChild(xLabel);
    }

    if (options.yLabel) {
      const yLabel = createSvgEl("text", {
        x: -(padT + plotH / 2),
        y: 16,
        transform: "rotate(-90)",
        fill: "var(--text-secondary, #94A3B8)",
        "font-size": "11",
        "font-weight": "500",
        "text-anchor": "middle"
      });
      yLabel.textContent = options.yLabel;
      svg.appendChild(yLabel);
    }

    // Series Paths
    if (options.series) {
      options.series.forEach(s => {
        let d = "";
        s.points.forEach((p, idx) => {
          const normX = (p.x - xMin) / (xMax - xMin);
          const normY = Math.min(Math.max((p.y - yMin) / (yMax - yMin), 0), 1);
          const px = padL + normX * plotW;
          const py = padT + plotH - normY * plotH;
          d += `${idx === 0 ? "M" : "L"} ${px.toFixed(1)} ${py.toFixed(1)} `;
        });

        const path = createSvgEl("path", {
          d: d.trim(),
          fill: "none",
          stroke: s.color || "#3b82f6",
          "stroke-width": s.strokeWidth || 2.5,
          "stroke-linecap": "round",
          "stroke-linejoin": "round"
        });
        if (s.dash) path.setAttribute("stroke-dasharray", s.dash);
        svg.appendChild(path);

        // Highlight dots
        if (s.points.length <= 15 || s.showDots) {
          s.points.forEach(p => {
            const normX = (p.x - xMin) / (xMax - xMin);
            const normY = Math.min(Math.max((p.y - yMin) / (yMax - yMin), 0), 1);
            const dot = createSvgEl("circle", {
              cx: padL + normX * plotW,
              cy: padT + plotH - normY * plotH,
              r: 3,
              fill: s.color || "#3b82f6",
              stroke: "var(--bg-surface, #11161D)",
              "stroke-width": 1.5
            });
            svg.appendChild(dot);
          });
        }
      });
    }

    // Optional Vertical Cursor / Marker
    if (options.cursorX !== undefined) {
      const normX = (options.cursorX - xMin) / (xMax - xMin);
      const cx = padL + normX * plotW;
      const marker = createSvgEl("line", {
        x1: cx,
        y1: padT,
        x2: cx,
        y2: padT + plotH,
        stroke: options.cursorColor || "#f59e0b",
        "stroke-width": "2",
        "stroke-dasharray": "4 4"
      });
      svg.appendChild(marker);
    }

    container.innerHTML = "";
    container.appendChild(svg);
  }

  /**
   * 2. Comparative Horizontal or Vertical Bar Chart
   * @param {HTMLElement|string} target
   * @param {Array} items - [{ label, value, color, secondaryText, benchmarkLabel }]
   * @param {Object} options - { height, maxValue, unit, isHorizontal }
   */
  function barChart(target, items = [], options = {}) {
    const container = typeof target === "string" ? document.getElementById(target) : target;
    if (!container) return;

    const maxVal = options.maxValue || Math.max(...items.map(it => it.value)) * 1.15;
    const isHoriz = options.isHorizontal !== false;

    if (isHoriz) {
      let html = `<div style="display:flex; flex-direction:column; gap:0.65rem;">`;
      items.forEach(it => {
        const pct = Math.min(Math.max((it.value / maxVal) * 100, 2), 100);
        html += `
          <div>
            <div style="display:flex; justify-content:space-between; font-size:0.75rem; margin-bottom:0.25rem;">
              <span style="font-weight:600; color:var(--text-primary);">${it.label}</span>
              <span style="font-family:var(--font-mono); font-weight:700; color:${it.color || 'var(--color-brand)'};">
                ${it.value} ${options.unit || 'ms'} ${it.secondaryText ? `<small style="color:var(--text-muted);font-weight:normal;">(${it.secondaryText})</small>` : ''}
              </span>
            </div>
            <div style="height:10px; background:var(--bg-surface-raised, #171E27); border-radius:4px; overflow:hidden; border:1px solid var(--border-subtle);">
              <div style="height:100%; width:${pct}%; background:${it.color || 'var(--color-brand)'}; border-radius:3px; transition:width 0.4s ease-out;"></div>
            </div>
            ${it.subnote ? `<div style="font-size:0.68rem; color:var(--text-muted); margin-top:0.15rem;">${it.subnote}</div>` : ''}
          </div>
        `;
      });
      html += `</div>`;
      container.innerHTML = html;
    }
  }

  /**
   * 3. Empirical Regret Heatmap Grid (e.g. sigma_g x GLS)
   */
  function heatmap(target, matrixData, options = {}) {
    const container = typeof target === "string" ? document.getElementById(target) : target;
    if (!container) return;

    const xLabels = options.xLabels || ["0.1%", "0.5%", "1%", "5%", "10%", "20%", "50%"];
    const yLabels = options.yLabels || ["GLS -2.0", "GLS -1.0", "GLS 0.0", "GLS +1.0", "GLS +2.0"];

    let html = `<div style="overflow-x:auto;">`;
    html += `<table style="border-collapse:collapse; width:100%; font-size:0.72rem; text-align:center;">`;
    html += `<thead><tr><th style="padding:0.4rem; color:var(--text-muted);">GLS \\ \\sigma_g</th>`;
    xLabels.forEach(x => {
      html += `<th style="padding:0.4rem; color:var(--text-muted); font-family:var(--font-mono);">${x}</th>`;
    });
    html += `</tr></thead><tbody>`;

    yLabels.forEach((y, rowIdx) => {
      html += `<tr><td style="padding:0.4rem; font-weight:600; color:var(--text-secondary); text-align:right;">${y}</td>`;
      xLabels.forEach((x, colIdx) => {
        const item = (matrixData && matrixData[rowIdx] && matrixData[rowIdx][colIdx]) ? matrixData[rowIdx][colIdx] : { regret: 1.0, strategy: "B" };
        const regret = item.regret || 1.0;
        
        // Color mapping based on regret
        let bg = "rgba(16, 185, 129, 0.25)";
        let textCol = "#10b981";
        if (regret > 2.0) {
          bg = "rgba(244, 63, 94, 0.35)";
          textCol = "#f43f5e";
        } else if (regret > 1.3) {
          bg = "rgba(245, 158, 11, 0.30)";
          textCol = "#f59e0b";
        }

        html += `
          <td style="padding:0.5rem 0.3rem;">
            <div style="background:${bg}; color:${textCol}; border-radius:4px; padding:0.35rem 0.2rem; font-family:var(--font-mono); font-weight:700; border:1px solid ${textCol}44;" title="${y}, \\sigma_g=${x}: Regret=${regret.toFixed(2)}x (Routed to Strategy ${item.strategy})">
              ${regret.toFixed(2)}x
              <div style="font-size:0.60rem; opacity:0.85; font-weight:normal;">Strat ${item.strategy}</div>
            </div>
          </td>
        `;
      });
      html += `</tr>`;
    });

    html += `</tbody></table></div>`;
    container.innerHTML = html;
  }

  /**
   * 4. Query Execution Waterfall / Timeline Gantt
   */
  function waterfall(target, stages = []) {
    const container = typeof target === "string" ? document.getElementById(target) : target;
    if (!container) return;

    const totalMs = stages.reduce((acc, st) => acc + (st.durationMs || 0), 0);

    let html = `<div style="display:flex; flex-direction:column; gap:0.55rem;">`;
    let currentOffset = 0;

    stages.forEach(st => {
      const offsetPct = (currentOffset / totalMs) * 100;
      const widthPct = Math.max((st.durationMs / totalMs) * 100, 1.5);
      currentOffset += st.durationMs;

      html += `
        <div>
          <div style="display:flex; justify-content:space-between; font-size:0.75rem; margin-bottom:0.2rem;">
            <span style="color:var(--text-primary); font-weight:500;">${st.name}</span>
            <span style="font-family:var(--font-mono); font-weight:600; color:${st.color || 'var(--color-brand)'};">
              ${st.durationMs.toFixed(2)} ms <span style="color:var(--text-muted); font-size:0.70rem;">(${((st.durationMs / totalMs) * 100).toFixed(0)}%)</span>
            </span>
          </div>
          <div style="height:12px; background:var(--bg-surface-raised, #171E27); border-radius:4px; overflow:hidden; position:relative; border:1px solid var(--border-subtle);">
            <div style="position:absolute; left:${offsetPct}%; width:${widthPct}%; height:100%; background:${st.color || 'var(--color-brand)'}; border-radius:3px;"></div>
          </div>
        </div>
      `;
    });

    html += `
      <div style="margin-top:0.4rem; padding-top:0.4rem; border-top:1px solid var(--border-subtle); display:flex; justify-content:space-between; font-size:0.78rem;">
        <span style="font-weight:600; color:var(--text-secondary);">Total End-to-End Latency:</span>
        <span style="font-family:var(--font-mono); font-weight:700; color:var(--color-info);">${totalMs.toFixed(2)} ms</span>
      </div>
    </div>`;

    container.innerHTML = html;
  }

  /**
   * 5. Inline Sparkline for Stat Tiles
   */
  function sparkline(target, values = [], color = "#3b82f6") {
    const container = typeof target === "string" ? document.getElementById(target) : target;
    if (!container || values.length < 2) return;

    const W = 80;
    const H = 24;
    const min = Math.min(...values);
    const max = Math.max(...values);
    const range = max - min || 1;

    let points = "";
    values.forEach((v, i) => {
      const x = (i / (values.length - 1)) * W;
      const y = H - ((v - min) / range) * (H - 4) - 2;
      points += `${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)} `;
    });

    const svg = createSvgEl("svg", {
      width: W,
      height: H,
      viewBox: `0 0 ${W} ${H}`,
      style: "display:inline-block; vertical-align:middle;"
    });

    const path = createSvgEl("path", {
      d: points.trim(),
      fill: "none",
      stroke: color,
      "stroke-width": "1.8",
      "stroke-linecap": "round",
      "stroke-linejoin": "round"
    });
    svg.appendChild(path);

    container.innerHTML = "";
    container.appendChild(svg);
  }

  /**
   * 6. Benchmark Suite Specialized Dark SVG Renderers
   */
  function renderAllBenchmarkCharts() {
    renderRQ1Chart("chart-rq1");
    renderRQ2Chart("chart-rq2");
    renderRQ3Chart("chart-rq3");
    renderRQ4Chart("chart-rq4");
    renderRQ5Chart("chart-rq5");
    renderWCOChart("chart-wco");
  }

  function renderRQ1Chart(targetId) {
    const el = document.getElementById(targetId);
    if (!el) return;
    const items = [
      { label: "Cost-Model-Only (Ablation)", value: 1.10, color: "#06b6d4", secondaryText: "Mean 3.06x", subnote: "No online probe; lowest median regret" },
      { label: "No-Probing GLS=0 (Ablation)", value: 1.16, color: "#3b82f6", secondaryText: "Mean 3.12x", subnote: "Assumes uniform local density" },
      { label: "Full ALQP (ECQO + GBDT)", value: 1.34, color: "#10b981", secondaryText: "Mean 3.68x", subnote: "Online probe eliminates Unhappy Middle (>3.8x)" },
      { label: "Static 5% Rule (Baseline)", value: 1.79, color: "#f43f5e", secondaryText: "Mean 3.78x", subnote: "Fails when GLS > 0 (catastrophic regret)" },
    ];
    barChart(el, items, { maxValue: 2.2, unit: "x Regret" });
  }

  function renderRQ2Chart(targetId) {
    const el = document.getElementById(targetId);
    if (!el) return;
    const items = [
      { label: "k_probe = 5 (Fastest)", value: 0.42, color: "#10b981", secondaryText: "q-error 1.45", subnote: "Sub-millisecond local cluster sample" },
      { label: "k_probe = 10 (Default)", value: 0.78, color: "#06b6d4", secondaryText: "q-error 1.28", subnote: "Optimal trade-off for online query routing" },
      { label: "k_probe = 20 (Deep)", value: 1.18, color: "#f59e0b", secondaryText: "q-error 1.18", subnote: "Bounded overhead under 1.5 ms target" },
      { label: "k_probe = 50 (High Accuracy)", value: 2.34, color: "#f43f5e", secondaryText: "q-error 1.12", subnote: "High overhead; not recommended for live OLTP" },
    ];
    barChart(el, items, { maxValue: 2.8, unit: "ms Probe Overhead" });
  }

  function renderRQ3Chart(targetId) {
    const el = document.getElementById(targetId);
    if (!el) return;
    const items = [
      { label: "Stage 0: Cold Ingestion", value: 441.5, color: "#10b981", secondaryText: "p50: 6.11 ms", subnote: "L0 MemTable mutable append; zero lock contention" },
      { label: "Stage 1: Concurrent Querying", value: 336.5, color: "#06b6d4", secondaryText: "p50: 7.85 ms", subnote: "Readers query immutable snapshot + MemTable" },
      { label: "Stage 2: Segment Flush", value: 315.2, color: "#f59e0b", secondaryText: "p50: 8.12 ms", subnote: "Background HNSW graph construction to disk" },
      { label: "Stage 3: Post-Compaction Steady", value: 420.0, color: "#3b82f6", secondaryText: "p50: 6.30 ms", subnote: "Geometric consolidation purges 100% tombstones" },
    ];
    barChart(el, items, { maxValue: 500, unit: "Vectors/sec" });
  }

  function renderRQ4Chart(targetId) {
    const el = document.getElementById(targetId);
    if (!el) return;
    // Renders side-by-side grouped SVG comparison of Decoupled vs Unified
    const svg = `
      <svg viewBox="0 0 460 210" width="100%" height="210" style="display:block;font-family:var(--font-sans);">
        <text x="20" y="22" fill="#94a3b8" font-size="11" font-weight="600">END-TO-END LATENCY (ms) ACROSS SCALE N</text>
        <!-- Legend -->
        <rect x="250" y="12" width="10" height="10" fill="#f43f5e" rx="2" />
        <text x="265" y="21" fill="#f43f5e" font-size="10">Decoupled Baseline</text>
        <rect x="370" y="12" width="10" height="10" fill="#10b981" rx="2" />
        <text x="385" y="21" fill="#10b981" font-size="10">Akasic Unified</text>

        <!-- N=500 -->
        <text x="50" y="50" fill="#cbd5e1" font-size="11" font-weight="600">N = 500</text>
        <rect x="50" y="58" width="65" height="12" fill="#f43f5e" rx="2" />
        <text x="122" y="68" fill="#f43f5e" font-size="10" font-family="var(--font-mono)">5.07 ms (Win)</text>
        <rect x="50" y="74" width="74" height="12" fill="#10b981" rx="2" />
        <text x="131" y="84" fill="#10b981" font-size="10" font-family="var(--font-mono)">5.77 ms</text>

        <!-- N=1,000 -->
        <text x="50" y="105" fill="#cbd5e1" font-size="11" font-weight="600">N = 1,000</text>
        <rect x="50" y="113" width="118" height="12" fill="#f43f5e" rx="2" />
        <text x="175" y="123" fill="#f43f5e" font-size="10" font-family="var(--font-mono)">9.24 ms (Win)</text>
        <rect x="50" y="129" width="136" height="12" fill="#10b981" rx="2" />
        <text x="193" y="139" fill="#10b981" font-size="10" font-family="var(--font-mono)">10.62 ms</text>

        <!-- N=3,000 (Crossover) -->
        <text x="50" y="160" fill="#cbd5e1" font-size="11" font-weight="600">N = 3,000 (Crossover)</text>
        <rect x="50" y="168" width="343" height="12" fill="#f43f5e" rx="2" />
        <text x="400" y="178" fill="#f43f5e" font-size="10" font-family="var(--font-mono)">26.8 ms</text>
        <rect x="50" y="184" width="326" height="12" fill="#10b981" rx="2" />
        <text x="383" y="194" fill="#10b981" font-size="10" font-family="var(--font-mono);font-weight:700;">25.5 ms (Akasic Win &bull; Zero IPC)</text>
      </svg>
    `;
    el.innerHTML = svg;
  }

  function renderRQ5Chart(targetId) {
    const el = document.getElementById(targetId);
    if (!el) return;
    const items = [
      { label: "Target r* = 0.70", value: 61.6, color: "#10b981", secondaryText: "Achieved 0.944", subnote: "Dynamic efSearch=23 vs fixed ef=50; saves 61.6% comps" },
      { label: "Target r* = 0.85", value: 54.5, color: "#06b6d4", secondaryText: "Achieved 0.968", subnote: "Dynamic efSearch=30 vs fixed ef=50" },
      { label: "Target r* = 0.90", value: 49.7, color: "#3b82f6", secondaryText: "Achieved 0.972", subnote: "Dynamic efSearch=35 vs fixed ef=50" },
      { label: "Target r* = 0.95", value: 43.7, color: "#a855f7", secondaryText: "Achieved 0.984", subnote: "Dynamic efSearch=42 vs fixed ef=50" },
      { label: "Target r* = 0.99", value: 0.0, color: "#64748b", secondaryText: "Achieved 0.998", subnote: "Dynamic efSearch=50 (Full beam exploration)" },
    ];
    barChart(el, items, { maxValue: 70, unit: "% Distance Comps Saved" });
  }

  function renderWCOChart(targetId) {
    const el = document.getElementById(targetId);
    if (!el) return;
    const items = [
      { label: "|V|=40 (137 Triangles)", value: 7.81, color: "#f59e0b", secondaryText: "Naive 0.38 ms", subnote: "Python Triejoin loop overhead on small graphs" },
      { label: "|V|=80 (869 Triangles)", value: 45.54, color: "#f59e0b", secondaryText: "Naive 2.17 ms", subnote: "Speedup factor: 0.05x (Naive set intersection faster)" },
      { label: "|V|=140 (4,572 Triangles)", value: 202.65, color: "#f59e0b", secondaryText: "Naive 10.99 ms", subnote: "Leapfrog Triejoin respects AGM bound O(E^{3/2})" },
      { label: "|V|=220 (17,848 Triangles)", value: 1058.38, color: "#f59e0b", secondaryText: "Naive 53.04 ms", subnote: "Provably eliminates intermediate Cartesian product" },
    ];
    barChart(el, items, { maxValue: 1200, unit: "ms WCO Latency" });
  }

  return {
    lineChart,
    barChart,
    heatmap,
    waterfall,
    sparkline,
    renderAllBenchmarkCharts,
    renderRQ1Chart,
    renderRQ2Chart,
    renderRQ3Chart,
    renderRQ4Chart,
    renderRQ5Chart,
    renderWCOChart
  };
})();

// Export globally for web dashboard
window.AkasicCharts = AkasicCharts;
