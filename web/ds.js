/**
 * Akasic-Hybrid Design System Toolkit (ds.js)
 * Light-theme SVG charts, hand-crafted SVG icon set, toast system,
 * modal manager, count-up animations, and scroll reveal.
 * Zero external dependencies. 100% offline.
 */

const DS = (() => {
  // Respect user preference for reduced motion
  const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // --------------------------------------------------------------------------
  // 1. INLINE SVG ICONS (stroke 1.5 - 1.75, round caps, neutral palette)
  // --------------------------------------------------------------------------
  const Icons = {
    database: (size = 20, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
        <ellipse cx="12" cy="5" rx="9" ry="3"></ellipse>
        <path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"></path>
        <path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"></path>
      </svg>`,
    table: (size = 20, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
        <path d="M12 3v18"></path>
        <rect width="18" height="18" x="3" y="3" rx="2"></rect>
        <path d="M3 9h18"></path>
        <path d="M3 15h18"></path>
      </svg>`,
    graph: (size = 20, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="18" cy="5" r="3"></circle>
        <circle cx="6" cy="12" r="3"></circle>
        <circle cx="18" cy="19" r="3"></circle>
        <line x1="8.59" y1="13.51" x2="15.42" y2="17.49"></line>
        <line x1="15.41" y1="6.51" x2="8.59" y2="10.49"></line>
      </svg>`,
    vector: (size = 20, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="10"></circle>
        <polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"></polygon>
      </svg>`,
    play: (size = 18, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="currentColor">
        <polygon points="5 3 19 12 5 21 5 3"></polygon>
      </svg>`,
    check: (size = 18, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <polyline points="20 6 9 17 4 12"></polyline>
      </svg>`,
    cross: (size = 18, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <line x1="18" y1="6" x2="6" y2="18"></line>
        <line x1="6" y1="6" x2="18" y2="18"></line>
      </svg>`,
    arrowRight: (size = 18, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <line x1="5" y1="12" x2="19" y2="12"></line>
        <polyline points="12 5 19 12 12 19"></polyline>
      </svg>`,
    chevronDown: (size = 18, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <polyline points="6 9 12 15 18 9"></polyline>
      </svg>`,
    copy: (size = 16, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
        <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
        <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
      </svg>`,
    refresh: (size = 18, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <polyline points="23 4 23 10 17 10"></polyline>
        <polyline points="1 20 1 14 7 14"></polyline>
        <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"></path>
      </svg>`,
    zap: (size = 18, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>
      </svg>`,
    shield: (size = 18, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path>
      </svg>`,
    info: (size = 18, cls = '') => `
      <svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="10"></circle>
        <line x1="12" y1="16" x2="12" y2="12"></line>
        <line x1="12" y1="8" x2="12.01" y2="8"></line>
      </svg>`,
  };

  // --------------------------------------------------------------------------
  // 2. TOAST NOTIFICATIONS
  // --------------------------------------------------------------------------
  function showToast(message, type = 'info', duration = 3500) {
    let container = document.getElementById('ds-toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'ds-toast-container';
      container.className = 'toast-container';
      document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = 'toast';
    
    let iconSvg = Icons.info(20, 'text-primary');
    let borderCol = 'var(--border-subtle)';
    if (type === 'success') {
      iconSvg = Icons.check(20, 'text-success');
      borderCol = 'var(--color-success-border)';
    } else if (type === 'error') {
      iconSvg = Icons.cross(20, 'text-danger');
      borderCol = 'var(--color-danger-border)';
    } else if (type === 'warning') {
      iconSvg = Icons.zap(20, 'text-warning');
      borderCol = 'var(--color-warning-border)';
    }

    toast.style.borderColor = borderCol;
    toast.innerHTML = `
      <div style="flex-shrink: 0; margin-top: 1px;">${iconSvg}</div>
      <div style="flex: 1; font-size: 0.875rem; color: var(--text-primary);">${message}</div>
    `;

    container.appendChild(toast);

    setTimeout(() => {
      toast.style.transition = 'all 200ms ease-out';
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(10px)';
      setTimeout(() => toast.remove(), 250);
    }, duration);
  }

  // --------------------------------------------------------------------------
  // 3. COUNT-UP ANIMATION (Reveals actual numbers on scroll)
  // --------------------------------------------------------------------------
  function countUp(el, endVal, suffix = '', decimals = 1, duration = 1200) {
    if (prefersReducedMotion) {
      el.textContent = `${endVal.toFixed(decimals)}${suffix}`;
      return;
    }
    const start = performance.now();
    function tick(now) {
      const elapsed = now - start;
      const progress = Math.min(elapsed / duration, 1);
      // Ease out expo
      const ease = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
      const current = endVal * ease;
      el.textContent = `${current.toFixed(decimals)}${suffix}`;
      if (progress < 1) {
        requestAnimationFrame(tick);
      } else {
        el.textContent = `${endVal.toFixed(decimals)}${suffix}`;
      }
    }
    requestAnimationFrame(tick);
  }

  // --------------------------------------------------------------------------
  // 4. SCROLL REVEAL OBSERVER
  // --------------------------------------------------------------------------
  function initScrollReveal() {
    if (prefersReducedMotion) return;
    const elements = document.querySelectorAll('.reveal-on-scroll');
    const observer = new IntersectionObserver((entries, obs) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('revealed');
          // If has countup children, trigger them
          const counts = entry.target.querySelectorAll('[data-countup]');
          counts.forEach(c => {
            const val = parseFloat(c.getAttribute('data-countup'));
            const suffix = c.getAttribute('data-suffix') || '';
            const dec = parseInt(c.getAttribute('data-decimals') || '1', 10);
            countUp(c, val, suffix, dec);
          });
          obs.unobserve(entry.target);
        }
      });
    }, { threshold: 0.15 });

    elements.forEach(el => observer.observe(el));
  }

  // --------------------------------------------------------------------------
  // 5. ACCORDION CONTROLLER
  // --------------------------------------------------------------------------
  function initAccordions() {
    document.querySelectorAll('.accordion-header').forEach(header => {
      header.addEventListener('click', () => {
        const item = header.closest('.accordion-item');
        const isOpen = item.classList.contains('open');
        // Close siblings if inside same accordion
        const parent = item.closest('.accordion');
        if (parent) {
          parent.querySelectorAll('.accordion-item').forEach(sibling => {
            if (sibling !== item) sibling.classList.remove('open');
          });
        }
        item.classList.toggle('open', !isOpen);
      });
    });
  }

  // --------------------------------------------------------------------------
  // 6. STICKY NAV BLUR & SHADOW
  // --------------------------------------------------------------------------
  function initStickyNav() {
    const nav = document.querySelector('.site-nav');
    if (!nav) return;
    window.addEventListener('scroll', () => {
      if (window.scrollY > 20) {
        nav.classList.add('scrolled');
      } else {
        nav.classList.remove('scrolled');
      }
    }, { passive: true });
  }

  // --------------------------------------------------------------------------
  // 7. LIGHT THEME SVG CHARTS (Zero CDN)
  // --------------------------------------------------------------------------
  const Charts = {
    /**
     * Grouped bar chart for 3-way comparison (Akasic vs Simulated vs Real Stack)
     */
    groupedBar({ containerId, data, height = 320, title = '', yAxisTitle = 'Latency (ms, log scale)' }) {
      const container = document.getElementById(containerId);
      if (!container) return;

      const w = container.clientWidth || 700;
      const h = height;
      const margin = { top: 40, right: 30, bottom: 65, left: 60 };
      const innerW = w - margin.left - margin.right;
      const innerH = h - margin.top - margin.bottom;

      // Group categories
      const groups = data.map(d => d.group);
      const seriesKeys = ['akasic', 'simulated', 'real'];
      const seriesColors = {
        akasic: 'var(--accent-blue)',
        simulated: 'var(--color-simulated)',
        real: 'var(--color-real-stack)'
      };
      const seriesLabels = {
        akasic: 'Akasic-Hybrid (1 Process)',
        simulated: 'Decoupled Simulation (SQLite)',
        real: 'PostgreSQL + Neo4j + Qdrant (Real)'
      };

      // Max value for log scale
      let maxVal = 1;
      data.forEach(d => {
        seriesKeys.forEach(k => {
          if (d[k] && d[k] > maxVal) maxVal = d[k];
        });
      });
      maxVal = Math.max(maxVal * 1.5, 1000);

      const groupBand = innerW / groups.length;
      const barW = Math.min((groupBand - 18) / seriesKeys.length, 26);

      // Log Y mapping (from 0.1 to maxVal)
      const minLog = 0.1;
      function logScaleY(val) {
        const clamped = Math.max(val || minLog, minLog);
        const logMin = Math.log10(minLog);
        const logMax = Math.log10(maxVal);
        const norm = (Math.log10(clamped) - logMin) / (logMax - logMin);
        return innerH - norm * innerH;
      }

      // Y-axis grid lines (powers of 10)
      const yTicks = [0.1, 1, 10, 100, 1000];
      let yGridSvg = '';
      yTicks.forEach(tick => {
        if (tick <= maxVal) {
          const yPos = logScaleY(tick);
          yGridSvg += `
            <line x1="0" y1="${yPos}" x2="${innerW}" y2="${yPos}" stroke="var(--border-subtle)" stroke-dasharray="3,3" />
            <text x="-10" y="${yPos + 4}" fill="var(--text-muted)" font-size="11" text-anchor="end" font-family="var(--font-mono)">${tick} ms</text>
          `;
        }
      });

      // Bars SVG
      let barsSvg = '';
      data.forEach((d, i) => {
        const groupX = i * groupBand + (groupBand - barW * seriesKeys.length) / 2;
        
        seriesKeys.forEach((key, j) => {
          const val = d[key];
          if (val === undefined || val === null) return;
          const barX = groupX + j * barW;
          const barY = logScaleY(val);
          const barH = Math.max(innerH - barY, 3);
          const fill = seriesColors[key];

          barsSvg += `
            <rect x="${barX}" y="${barY}" width="${barW - 3}" height="${barH}" fill="${fill}" rx="3" opacity="0.9">
              <title>${seriesLabels[key]}: ${val.toFixed(2)} ms</title>
            </rect>
          `;
        });

        // X-axis label
        const centerX = i * groupBand + groupBand / 2;
        barsSvg += `
          <text x="${centerX}" y="${innerH + 20}" fill="var(--text-secondary)" font-size="11.5" font-weight="500" text-anchor="middle">
            ${d.label || d.group}
          </text>
        `;
      });

      // Legend SVG
      let legendSvg = `
        <g transform="translate(0, -25)">
          <rect x="0" y="0" width="12" height="12" rx="2" fill="${seriesColors.akasic}" />
          <text x="18" y="10" font-size="11.5" font-weight="600" fill="var(--text-primary)">Akasic-Hybrid</text>
          
          <rect x="140" y="0" width="12" height="12" rx="2" fill="${seriesColors.simulated}" />
          <text x="158" y="10" font-size="11.5" fill="var(--text-secondary)">Decoupled Simulation</text>
          
          <rect x="310" y="0" width="12" height="12" rx="2" fill="${seriesColors.real}" />
          <text x="328" y="10" font-size="11.5" fill="var(--text-secondary)">PostgreSQL + Neo4j + Qdrant (Real)</text>
        </g>
      `;

      container.innerHTML = `
        <svg width="100%" height="${h}" viewBox="0 0 ${w} ${h}" style="overflow: visible;">
          <g transform="translate(${margin.left}, ${margin.top})">
            ${legendSvg}
            ${yGridSvg}
            <line x1="0" y1="${innerH}" x2="${innerW}" y2="${innerH}" stroke="var(--border-strong)" />
            ${barsSvg}
          </g>
        </svg>
      `;
    },

    /**
     * Latency breakdown waterfall chart
     */
    waterfall({ containerId, stages, height = 240 }) {
      const container = document.getElementById(containerId);
      if (!container) return;

      const w = container.clientWidth || 550;
      const h = height;
      const margin = { top: 25, right: 30, bottom: 45, left: 140 };
      const innerW = w - margin.left - margin.right;
      const innerH = h - margin.top - margin.bottom;

      const totalTime = stages.reduce((acc, s) => acc + s.latency_ms, 0) || 1;
      const barH = Math.min(innerH / stages.length - 8, 22);

      let runningX = 0;
      let barsSvg = '';

      stages.forEach((s, idx) => {
        const y = idx * (innerH / stages.length);
        const wPct = (s.latency_ms / totalTime) * innerW;
        const xPos = runningX;
        runningX += wPct;

        barsSvg += `
          <text x="-12" y="${y + barH/2 + 4}" fill="var(--text-primary)" font-size="11.5" font-weight="500" text-anchor="end">
            ${s.name}
          </text>
          <rect x="${xPos}" y="${y}" width="${Math.max(wPct, 2)}" height="${barH}" fill="${s.color || 'var(--accent-blue)'}" rx="3">
            <title>${s.name}: ${s.latency_ms.toFixed(2)} ms</title>
          </rect>
          <text x="${xPos + wPct + 8}" y="${y + barH/2 + 4}" fill="var(--text-secondary)" font-size="11" font-family="var(--font-mono)">
            ${s.latency_ms.toFixed(2)} ms
          </text>
        `;
      });

      container.innerHTML = `
        <svg width="100%" height="${h}" viewBox="0 0 ${w} ${h}">
          <g transform="translate(${margin.left}, ${margin.top})">
            ${barsSvg}
          </g>
        </svg>
      `;
    }
  };

  return {
    Icons,
    Charts,
    showToast,
    countUp,
    initScrollReveal,
    initAccordions,
    initStickyNav,
  };
})();
