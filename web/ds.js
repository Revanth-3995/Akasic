/* ==========================================================================
   AKASIC-HYBRID DESIGN SYSTEM TOOLKIT (ds.js)
   Thin Line SVG Icons • Paper SVG Charts • Motion Observers • Stepper Controller
   100% Offline • Zero External Dependencies • Pure Vanilla JavaScript
   ========================================================================== */

(function(global) {
  "use strict";

  const DS = {};

  // ------------------------------------------------------------------------
  // 1. HAND-WRITTEN INLINE SVG ICON SET (1.5px stroke, rounded caps, 24x24)
  // Matching LiveEver's minimalist, elegant thin-line aesthetic
  // ------------------------------------------------------------------------
  DS.icons = {
    dashboard: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <rect x="3" y="3" width="7" height="9" rx="1.5"></rect>
        <rect x="14" y="3" width="7" height="5" rx="1.5"></rect>
        <rect x="14" y="12" width="7" height="9" rx="1.5"></rect>
        <rect x="3" y="16" width="7" height="5" rx="1.5"></rect>
      </svg>`,

    database: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <ellipse cx="12" cy="5" rx="9" ry="3"></ellipse>
        <path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"></path>
        <path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"></path>
      </svg>`,

    graph: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="18" cy="5" r="3"></circle>
        <circle cx="6" cy="12" r="3"></circle>
        <circle cx="18" cy="19" r="3"></circle>
        <line x1="8.59" y1="13.51" x2="15.42" y2="17.49"></line>
        <line x1="15.41" y1="6.51" x2="8.59" y2="10.49"></line>
      </svg>`,

    vector: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="2"></circle>
        <circle cx="12" cy="4" r="2"></circle>
        <circle cx="19" cy="8" r="2"></circle>
        <circle cx="19" cy="16" r="2"></circle>
        <circle cx="12" cy="20" r="2"></circle>
        <circle cx="5" cy="16" r="2"></circle>
        <circle cx="5" cy="8" r="2"></circle>
        <line x1="12" y1="6" x2="12" y2="10"></line>
        <line x1="17.27" y1="9" x2="13.73" y2="11"></line>
      </svg>`,

    play: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <polygon points="5 3 19 12 5 21 5 3"></polygon>
      </svg>`,

    shieldCheck: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path>
        <path d="M9 12l2 2 4-4"></path>
      </svg>`,

    history: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="10"></circle>
        <polyline points="12 6 12 12 16 14"></polyline>
      </svg>`,

    settings: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="3"></circle>
        <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path>
      </svg>`,

    help: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="10"></circle>
        <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"></path>
        <line x1="12" y1="17" x2="12.01" y2="17"></line>
      </svg>`,

    info: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="10"></circle>
        <line x1="12" y1="16" x2="12" y2="12"></line>
        <line x1="12" y1="8" x2="12.01" y2="8"></line>
      </svg>`,

    arrowCircle: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="10"></circle>
        <polyline points="12 16 16 12 12 8"></polyline>
        <line x1="8" y1="12" x2="16" y2="12"></line>
      </svg>`,

    linkChain: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"></path>
        <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"></path>
      </svg>`,

    check: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <polyline points="20 6 9 17 4 12"></polyline>
      </svg>`,

    cross: (w = 20, h = 20) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <line x1="18" y1="6" x2="6" y2="18"></line>
        <line x1="6" y1="6" x2="18" y2="18"></line>
      </svg>`,

    starGlyph: (w = 18, h = 18) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"></polygon>
      </svg>`,

    arrowRight: (w = 18, h = 18) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <line x1="5" y1="12" x2="19" y2="12"></line>
        <polyline points="12 5 19 12 12 19"></polyline>
      </svg>`,

    zap: (w = 18, h = 18) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>
      </svg>`,

    chevronDown: (w = 18, h = 18) => `
      <svg width="${w}" height="${h}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <polyline points="6 9 12 15 18 9"></polyline>
      </svg>`
  };

  // ------------------------------------------------------------------------
  // 2. TOAST NOTIFICATION MANAGER
  // ------------------------------------------------------------------------
  DS.toast = function(message, type = "info", duration = 3500) {
    let container = document.getElementById("ds-toast-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "ds-toast-container";
      container.className = "toast-container";
      document.body.appendChild(container);
    }

    const toast = document.createElement("div");
    toast.className = "toast";

    let icon = DS.icons.info(18, 18);
    if (type === "success") icon = DS.icons.check(18, 18);
    if (type === "error") icon = DS.icons.cross(18, 18);
    if (type === "warning") icon = DS.icons.zap(18, 18);

    toast.innerHTML = `<span style="color:var(--green);">${icon}</span><span>${message}</span>`;
    container.appendChild(toast);

    requestAnimationFrame(() => {
      toast.classList.add("show");
    });

    setTimeout(() => {
      toast.classList.remove("show");
      setTimeout(() => toast.remove(), 350);
    }, duration);
  };

  // ------------------------------------------------------------------------
  // 3. NUMERIC COUNT-UP ANIMATION
  // ------------------------------------------------------------------------
  DS.countUp = function(el, target, duration = 900, suffix = "", prefix = "") {
    if (!el) return;
    const start = 0;
    const startTime = performance.now();
    const isFloat = String(target).includes(".");
    const decimals = isFloat ? String(target).split(".")[1].length : 0;
    const targetVal = parseFloat(target);

    function update(now) {
      const elapsed = now - startTime;
      const progress = Math.min(elapsed / duration, 1);
      // Ease-out cubic
      const ease = 1 - Math.pow(1 - progress, 3);
      const current = start + (targetVal - start) * ease;

      el.textContent = prefix + (isFloat ? current.toFixed(decimals) : Math.round(current).toLocaleString()) + suffix;

      if (progress < 1) {
        requestAnimationFrame(update);
      } else {
        el.textContent = prefix + (isFloat ? targetVal.toFixed(decimals) : targetVal.toLocaleString()) + suffix;
      }
    }

    requestAnimationFrame(update);
  };

  // ------------------------------------------------------------------------
  // 4. SCROLL & MOTION OBSERVERS
  // ------------------------------------------------------------------------
  DS.initScrollObserver = function() {
    // Top scroll progress hairline
    const progress = document.getElementById("scroll-progress-bar");
    const nav = document.querySelector(".top-nav");

    window.addEventListener("scroll", () => {
      const scrollY = window.scrollY;
      const docHeight = document.documentElement.scrollHeight - window.innerHeight;
      if (progress && docHeight > 0) {
        const pct = (scrollY / docHeight) * 100;
        progress.style.width = pct + "%";
      }

      if (nav) {
        if (scrollY > 24) {
          nav.classList.add("scrolled");
        } else {
          nav.classList.remove("scrolled");
        }
      }
    }, { passive: true });

    // Scroll reveal observer
    const revealEls = document.querySelectorAll(".reveal-on-scroll");
    if ("IntersectionObserver" in window) {
      const obs = new IntersectionObserver((entries, observer) => {
        entries.forEach(entry => {
          if (entry.isIntersecting) {
            entry.target.classList.add("revealed");
            // If element has data-count-target, trigger countUp
            const countTarget = entry.target.getAttribute("data-count-target");
            if (countTarget !== null) {
              const suffix = entry.target.getAttribute("data-count-suffix") || "";
              const prefix = entry.target.getAttribute("data-count-prefix") || "";
              DS.countUp(entry.target, countTarget, 900, suffix, prefix);
            }
            observer.unobserve(entry.target);
          }
        });
      }, { threshold: 0.15 });

      revealEls.forEach(el => obs.observe(el));
    } else {
      revealEls.forEach(el => el.classList.add("revealed"));
    }
  };

  // ------------------------------------------------------------------------
  // 5. FIRST PAINT SPLASH REVEAL
  // ------------------------------------------------------------------------
  DS.initSplash = function() {
    const splash = document.getElementById("splash-overlay");
    if (!splash) return;

    if (sessionStorage.getItem("akasic_splash_seen")) {
      splash.style.display = "none";
      return;
    }

    setTimeout(() => {
      splash.classList.add("hidden");
      sessionStorage.setItem("akasic_splash_seen", "true");
      setTimeout(() => splash.remove(), 450);
    }, 750);
  };

  // ------------------------------------------------------------------------
  // 6. THE LOOP STEPPER CONTROLLER ("Step 01 of 04")
  // ------------------------------------------------------------------------
  DS.initStepper = function(containerId, options = {}) {
    const root = document.getElementById(containerId);
    if (!root) return;

    const steps = root.querySelectorAll(".stepper-tab-btn");
    const panels = root.querySelectorAll(".stepper-panel");
    const fill = root.querySelector(".stepper-progress-fill");
    const stepLabel = root.querySelector(".stepper-indicator-label");

    let current = 0;
    let timer = null;
    let isPaused = false;
    const intervalMs = options.interval || 6000;

    function goTo(idx) {
      current = idx % steps.length;
      steps.forEach((btn, i) => btn.classList.toggle("active", i === current));
      panels.forEach((p, i) => {
        p.style.display = i === current ? "block" : "none";
      });
      if (fill) fill.style.width = ((current + 1) / steps.length * 100) + "%";
      if (stepLabel) stepLabel.textContent = `Step 0${current + 1} of 0${steps.length}`;
    }

    steps.forEach((btn, i) => {
      btn.addEventListener("click", () => {
        goTo(i);
        restartTimer();
      });
    });

    root.addEventListener("mouseenter", () => { isPaused = true; });
    root.addEventListener("mouseleave", () => { isPaused = false; });

    function tick() {
      if (!isPaused) {
        goTo(current + 1);
      }
    }

    function restartTimer() {
      if (timer) clearInterval(timer);
      timer = setInterval(tick, intervalMs);
    }

    goTo(0);
    restartTimer();
  };

  // ------------------------------------------------------------------------
  // 7. SEGMENTED MORPH TOGGLE [The usual way | With Akasic]
  // ------------------------------------------------------------------------
  DS.initMorphToggle = function(toggleContainerId, onToggleCallback) {
    const root = document.getElementById(toggleContainerId);
    if (!root) return;

    const btns = root.querySelectorAll("button");
    btns.forEach(b => {
      b.addEventListener("click", () => {
        btns.forEach(x => x.classList.remove("active"));
        b.classList.add("active");
        const val = b.getAttribute("data-val");
        if (typeof onToggleCallback === "function") {
          onToggleCallback(val);
        }
      });
    });
  };

  // ------------------------------------------------------------------------
  // 8. FAQ ACCORDION CONTROLLER
  // ------------------------------------------------------------------------
  DS.initAccordion = function(containerId) {
    const root = document.getElementById(containerId);
    if (!root) return;

    const items = root.querySelectorAll(".faq-item");
    items.forEach(item => {
      const trigger = item.querySelector(".faq-trigger");
      if (trigger) {
        trigger.addEventListener("click", () => {
          const isOpen = item.classList.contains("open");
          items.forEach(it => it.classList.remove("open"));
          if (!isOpen) item.classList.add("open");
        });
      }
    });
  };

  // ------------------------------------------------------------------------
  // 9. PAPER-THEMED SVG BENCHMARK CHART (GROUPED BAR & HONEST WATERFALL)
  // ------------------------------------------------------------------------
  DS.Charts = {
    groupedBar: function(opts) {
      const container = document.getElementById(opts.containerId);
      if (!container) return;

      const data = opts.data || [];
      const showSimulation = opts.showSimulation !== false;
      const W = opts.width || container.clientWidth || 700;
      const H = opts.height || 360;
      const padLeft = 140;
      const padRight = 40;
      const padTop = 30;
      const padBottom = 40;
      const chartW = W - padLeft - padRight;
      const chartH = H - padTop - padBottom;

      // Colors
      const colAka = "#2f6f4f";
      const colSim = "#6f7467";
      const colReal = "#a43b2d";

      // Max value for log scale or linear scale
      const maxVal = Math.max(...data.map(d => Math.max(d.akasic, d.real, showSimulation ? d.sim : 0)));
      const groupCount = data.length;
      const groupH = chartH / groupCount;
      const barH = showSimulation ? groupH * 0.22 : groupH * 0.32;

      let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" style="font-family:var(--font-mono); font-size:11px;">`;

      // Hairline Gridlines
      const ticks = [0.1, 1, 10, 100, 1000];
      ticks.forEach(t => {
        if (t <= maxVal * 1.5) {
          // Log scale projection
          const norm = Math.log10(Math.max(t, 0.05)) / Math.log10(maxVal * 1.2);
          const x = padLeft + Math.max(0, norm) * chartW;
          svg += `<line x1="${x}" y1="${padTop}" x2="${x}" y2="${H - padBottom}" stroke="#c7c3b4" stroke-dasharray="3,3" stroke-width="1"/>`;
          svg += `<text x="${x}" y="${H - padBottom + 16}" fill="#6f7467" text-anchor="middle">${t}ms</text>`;
        }
      });

      // Render Groups
      data.forEach((d, i) => {
        const yBase = padTop + i * groupH + groupH * 0.15;

        // Label
        svg += `<text x="${padLeft - 12}" y="${yBase + groupH * 0.4}" fill="#17191d" font-weight="600" text-anchor="end" font-family="var(--font-body)">${d.name}</text>`;

        // 1. Akasic Bar
        const akaNorm = Math.log10(Math.max(d.akasic, 0.05)) / Math.log10(maxVal * 1.2);
        const akaW = Math.max(8, akaNorm * chartW);
        const yAka = yBase;
        svg += `<rect x="${padLeft}" y="${yAka}" width="${akaW}" height="${barH}" rx="3" fill="${colAka}"><title>Akasic: ${d.akasic} ms</title></rect>`;
        svg += `<text x="${padLeft + akaW + 6}" y="${yAka + barH * 0.75}" fill="${colAka}" font-weight="600">${d.akasic}ms</text>`;

        // 2. Simulated Bar (Optional)
        if (showSimulation) {
          const simNorm = Math.log10(Math.max(d.sim, 0.05)) / Math.log10(maxVal * 1.2);
          const simW = Math.max(8, simNorm * chartW);
          const ySim = yBase + barH + 4;
          svg += `<rect x="${padLeft}" y="${ySim}" width="${simW}" height="${barH}" rx="3" fill="${colSim}" opacity="0.85"><title>Simulation: ${d.sim} ms</title></rect>`;
          svg += `<text x="${padLeft + simW + 6}" y="${ySim + barH * 0.75}" fill="${colSim}">${d.sim}ms</text>`;
        }

        // 3. Real Stack Bar
        const realNorm = Math.log10(Math.max(d.real, 0.05)) / Math.log10(maxVal * 1.2);
        const realW = Math.max(8, realNorm * chartW);
        const yReal = showSimulation ? yBase + (barH + 4) * 2 : yBase + barH + 4;
        svg += `<rect x="${padLeft}" y="${yReal}" width="${realW}" height="${barH}" rx="3" fill="${colReal}"><title>Real Stack: ${d.real} ms</title></rect>`;
        svg += `<text x="${padLeft + realW + 6}" y="${yReal + barH * 0.75}" fill="${colReal}" font-weight="600">${d.real}ms</text>`;
      });

      svg += `</svg>`;
      container.innerHTML = svg;
    }
  };

  global.DS = DS;
})(window);
