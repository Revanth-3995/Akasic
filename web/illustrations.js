/* ==========================================================================
   AKASIC-HYBRID BRAND, IMAGERY & ILLUSTRATION SUITE (illustrations.js)
   Borromean 3-Ring Glossy Knot Mark • Pure SVG Line Art • 100% Offline
   ========================================================================== */

(function(global) {
  "use strict";

  const Illus = {};

  // ------------------------------------------------------------------------
  // 1. BORROMEAN 3-RING BRAND MARK (Glossy Ink with Specular Highlight)
  // Three interlocked rings: Relational, Graph, Vector bound as one
  // ------------------------------------------------------------------------
  Illus.borromeanMark = function(size = 48, idPrefix = "bm") {
    return `
      <svg width="${size}" height="${size}" viewBox="0 0 100 100" fill="none" class="borromean-mark" style="overflow:visible;">
        <defs>
          <filter id="${idPrefix}-shadow" x="-20%" y="-20%" width="150%" height="150%">
            <feDropShadow dx="0" dy="4" stdDeviation="4" flood-color="#17191d" flood-opacity="0.18"/>
          </filter>
          <linearGradient id="${idPrefix}-ink-grad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#2a2e36"/>
            <stop offset="50%" stop-color="#17191d"/>
            <stop offset="100%" stop-color="#0d0e11"/>
          </linearGradient>
          <linearGradient id="${idPrefix}-specular" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="0.45"/>
            <stop offset="35%" stop-color="#ffffff" stop-opacity="0"/>
          </linearGradient>
        </defs>

        <!-- Base Ring 1: Top (Relational Columnar) -->
        <circle cx="50" cy="36" r="24" stroke="url(#${idPrefix}-ink-grad)" stroke-width="7" filter="url(#${idPrefix}-shadow)"/>
        <!-- Base Ring 2: Bottom-Left (Graph CSR) -->
        <circle cx="36" cy="62" r="24" stroke="url(#${idPrefix}-ink-grad)" stroke-width="7" filter="url(#${idPrefix}-shadow)"/>
        <!-- Base Ring 3: Bottom-Right (Vector HNSW-LSM) -->
        <circle cx="64" cy="62" r="24" stroke="url(#${idPrefix}-ink-grad)" stroke-width="7" filter="url(#${idPrefix}-shadow)"/>

        <!-- Interlocked Interweave Arcs to create Borromean link -->
        <path d="M 50 12 A 24 24 0 0 1 74 36" stroke="url(#${idPrefix}-ink-grad)" stroke-width="7" stroke-linecap="round"/>
        <path d="M 36 38 A 24 24 0 0 1 60 62" stroke="url(#${idPrefix}-ink-grad)" stroke-width="7" stroke-linecap="round"/>
        <path d="M 64 62 A 24 24 0 0 1 40 86" stroke="url(#${idPrefix}-ink-grad)" stroke-width="7" stroke-linecap="round"/>
        <path d="M 12 62 A 24 24 0 0 1 36 38" stroke="url(#${idPrefix}-ink-grad)" stroke-width="7" stroke-linecap="round"/>

        <!-- Glossy Specular Highlights -->
        <path d="M 38 18 A 24 24 0 0 1 62 18" stroke="url(#${idPrefix}-specular)" stroke-width="2.5" stroke-linecap="round"/>
        <path d="M 18 52 A 24 24 0 0 1 32 42" stroke="url(#${idPrefix}-specular)" stroke-width="2.2" stroke-linecap="round"/>
        <path d="M 68 42 A 24 24 0 0 1 82 52" stroke="url(#${idPrefix}-specular)" stroke-width="2.2" stroke-linecap="round"/>
      </svg>`;
  };

  // ------------------------------------------------------------------------
  // 2. HERO ROTATING OBJECT (260px rotating Borromean Mark + Orbiting Chips)
  // ------------------------------------------------------------------------
  Illus.heroObject = function(size = 260) {
    return `
      <div style="position:relative; width:${size}px; height:${size}px; display:flex; align-items:center; justify-content:center;">
        <!-- Orbit Ring 1 -->
        <div style="position:absolute; inset:10px; border:1px dashed #c7c3b4; border-radius:50%; pointer-events:none;"></div>
        <!-- Orbit Ring 2 -->
        <div style="position:absolute; inset:-24px; border:1px solid rgba(199, 195, 180, 0.45); border-radius:50%; pointer-events:none;"></div>

        <!-- Ambient Rotating Mark -->
        <div class="rotating-mark" style="width:${size * 0.72}px; height:${size * 0.72}px; display:flex; align-items:center; justify-content:center;">
          ${Illus.borromeanMark(size * 0.72, "hero-knot")}
        </div>

        <!-- Orbit Chip 1: TABLES (Top) -->
        <div style="position:absolute; top:-12px; left:50%; transform:translateX(-50%); z-index:2;">
          <span class="chip chip-live" style="font-size:0.68rem; padding:3px 8px; box-shadow:var(--shadow-subtle);">
            <span class="chip-dot"></span>TABLES
          </span>
        </div>

        <!-- Orbit Chip 2: GRAPHS (Bottom-Left) -->
        <div style="position:absolute; bottom:12px; left:-8px; z-index:2;">
          <span class="chip chip-live" style="font-size:0.68rem; padding:3px 8px; box-shadow:var(--shadow-subtle);">
            <span class="chip-dot"></span>GRAPHS
          </span>
        </div>

        <!-- Orbit Chip 3: VECTORS (Bottom-Right) -->
        <div style="position:absolute; bottom:12px; right:-8px; z-index:2;">
          <span class="chip chip-live" style="font-size:0.68rem; padding:3px 8px; box-shadow:var(--shadow-subtle);">
            <span class="chip-dot"></span>VECTORS
          </span>
        </div>
      </div>`;
  };

  // ------------------------------------------------------------------------
  // 2b. QUESTIONS SECTION CENTERPIECE (Tripartite Silos Conundrum)
  // ------------------------------------------------------------------------
  Illus.questionsCenterpiece = function(size = 340) {
    return `
      <div style="position:relative; width:${size}px; height:${size}px; display:flex; align-items:center; justify-content:center;">
        <svg viewBox="0 0 340 340" width="${size}" height="${size}" style="position:absolute; inset:0; font-family:var(--font-mono); overflow:visible;">
          <!-- Outer Orbit Dash -->
          <circle cx="170" cy="170" r="150" fill="none" stroke="#c7c3b4" stroke-width="1.5" stroke-dasharray="5,5" opacity="0.65"/>
          <!-- Middle Sage Radar Zone -->
          <circle cx="170" cy="170" r="114" fill="rgba(226, 236, 228, 0.45)" stroke="rgba(47, 111, 79, 0.3)" stroke-width="1.2"/>
          <!-- Inner Core Platform -->
          <circle cx="170" cy="170" r="62" fill="#f5f3ea" stroke="#c7c3b4" stroke-width="1.5"/>

          <!-- Tension Arc 1: Tables -> Graphs -->
          <path d="M 95 75 Q 170 35 245 75" fill="none" stroke="#a43b2d" stroke-width="1.6" stroke-dasharray="4,3" opacity="0.75"/>
          <!-- Tension Arc 2: Graphs -> Vectors -->
          <path d="M 255 90 Q 255 205 175 265" fill="none" stroke="#a43b2d" stroke-width="1.6" stroke-dasharray="4,3" opacity="0.75"/>
          <!-- Tension Arc 3: Vectors -> Tables -->
          <path d="M 165 265 Q 85 205 85 90" fill="none" stroke="#a43b2d" stroke-width="1.6" stroke-dasharray="4,3" opacity="0.75"/>

          <!-- Tension Badges along the arcs -->
          <rect x="135" y="38" width="70" height="18" rx="4" fill="#f5e0da" stroke="#a43b2d" stroke-width="0.8"/>
          <text x="170" y="50" text-anchor="middle" fill="#a43b2d" font-size="8.5" font-weight="700">TCP HOP</text>

          <rect x="230" y="158" width="74" height="18" rx="4" fill="#f5e0da" stroke="#a43b2d" stroke-width="0.8"/>
          <text x="267" y="170" text-anchor="middle" fill="#a43b2d" font-size="8.5" font-weight="700">SYNC LAG</text>

          <rect x="36" y="158" width="76" height="18" rx="4" fill="#f5e0da" stroke="#a43b2d" stroke-width="0.8"/>
          <text x="74" y="170" text-anchor="middle" fill="#a43b2d" font-size="8.5" font-weight="700">SPLIT WAL</text>

          <!-- Central Warning Badge -->
          <rect x="108" y="206" width="124" height="20" rx="10" fill="#f5e0da" stroke="#a43b2d" stroke-width="1"/>
          <text x="170" y="220" text-anchor="middle" fill="#a43b2d" font-size="9" font-weight="700" letter-spacing="0.05em">3 SEPARATE SILOS</text>

          <!-- Satellite Node 1: TABLES (Top-Left) -->
          <g transform="translate(38, 62)">
            <rect width="96" height="28" rx="14" fill="#f5f3ea" stroke="#c7c3b4" stroke-width="1.5"/>
            <circle cx="16" cy="14" r="4.5" fill="#2f6f4f"/>
            <text x="54" y="18" text-anchor="middle" font-weight="700" font-size="10" fill="#17191d">TABLES</text>
          </g>

          <!-- Satellite Node 2: GRAPHS (Top-Right) -->
          <g transform="translate(206, 62)">
            <rect width="96" height="28" rx="14" fill="#f5f3ea" stroke="#c7c3b4" stroke-width="1.5"/>
            <circle cx="16" cy="14" r="4.5" fill="#b8860b"/>
            <text x="54" y="18" text-anchor="middle" font-weight="700" font-size="10" fill="#17191d">GRAPHS</text>
          </g>

          <!-- Satellite Node 3: VECTORS (Bottom-Center) -->
          <g transform="translate(122, 255)">
            <rect width="96" height="28" rx="14" fill="#f5f3ea" stroke="#c7c3b4" stroke-width="1.5"/>
            <circle cx="16" cy="14" r="4.5" fill="#a43b2d"/>
            <text x="54" y="18" text-anchor="middle" font-weight="700" font-size="10" fill="#17191d">VECTORS</text>
          </g>
        </svg>

        <!-- Ambient Rotating Borromean Mark in Center Core -->
        <div class="rotating-mark" style="position:relative; z-index:2; width:76px; height:76px; display:flex; align-items:center; justify-content:center;">
          ${Illus.borromeanMark(72, "questions-core-knot")}
        </div>
      </div>`;
  };

  // ------------------------------------------------------------------------
  // 3. ILLUSTRATION 1: "THREE ISLANDS" (The Problem: Disconnected Silos)
  // ------------------------------------------------------------------------
  Illus.threeIslands = function(w = 620, h = 360) {
    return `
      <svg viewBox="0 0 620 360" width="100%" height="auto" style="background:var(--paper-2); border-radius:12px; border:1px solid var(--line); font-family:var(--font-mono); font-size:11px; display:block; max-width:100%;">
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#a43b2d"/>
          </marker>
        </defs>

        <!-- Island 1: Relational Database (Top Left) -->
        <g transform="translate(35, 30)">
          <rect width="145" height="115" rx="8" fill="#f5f3ea" stroke="#c7c3b4" stroke-width="1.5"/>
          <rect width="145" height="28" rx="8" fill="#e0ddd0" stroke="#c7c3b4" stroke-width="1.5"/>
          <text x="72" y="19" text-anchor="middle" font-weight="600" fill="#17191d">RELATIONAL DB</text>
          <!-- Grid lines -->
          <line x1="15" y1="50" x2="130" y2="50" stroke="#c7c3b4" stroke-width="1"/>
          <line x1="15" y1="72" x2="130" y2="72" stroke="#c7c3b4" stroke-width="1"/>
          <line x1="15" y1="94" x2="130" y2="94" stroke="#c7c3b4" stroke-width="1"/>
          <line x1="55" y1="28" x2="55" y2="105" stroke="#c7c3b4" stroke-width="1"/>
          <line x1="95" y1="28" x2="95" y2="105" stroke="#c7c3b4" stroke-width="1"/>
          <text x="72" y="132" text-anchor="middle" fill="#6f7467" font-size="10">SQLite / PostgreSQL</text>
        </g>

        <!-- Island 2: Graph Database (Top Right) -->
        <g transform="translate(440, 30)">
          <rect width="145" height="115" rx="8" fill="#f5f3ea" stroke="#c7c3b4" stroke-width="1.5"/>
          <rect width="145" height="28" rx="8" fill="#e0ddd0" stroke="#c7c3b4" stroke-width="1.5"/>
          <text x="72" y="19" text-anchor="middle" font-weight="600" fill="#17191d">GRAPH STORE</text>
          <!-- Node-link graph -->
          <circle cx="45" cy="55" r="7" fill="#6f7467"/>
          <circle cx="100" cy="55" r="7" fill="#6f7467"/>
          <circle cx="72" cy="88" r="7" fill="#6f7467"/>
          <line x1="52" y1="55" x2="93" y2="55" stroke="#6f7467" stroke-width="1.5"/>
          <line x1="49" y1="61" x2="67" y2="83" stroke="#6f7467" stroke-width="1.5"/>
          <line x1="96" y1="61" x2="77" y2="83" stroke="#6f7467" stroke-width="1.5"/>
          <text x="72" y="132" text-anchor="middle" fill="#6f7467" font-size="10">Neo4j (Bolt)</text>
        </g>

        <!-- Island 3: Vector Database (Bottom Center) -->
        <g transform="translate(237, 175)">
          <rect width="145" height="110" rx="8" fill="#f5f3ea" stroke="#c7c3b4" stroke-width="1.5"/>
          <rect width="145" height="28" rx="8" fill="#e0ddd0" stroke="#c7c3b4" stroke-width="1.5"/>
          <text x="72" y="19" text-anchor="middle" font-weight="600" fill="#17191d">VECTOR DB</text>
          <!-- Vector scatter -->
          <circle cx="40" cy="52" r="3.5" fill="#6f7467"/>
          <circle cx="68" cy="46" r="3.5" fill="#6f7467"/>
          <circle cx="102" cy="55" r="3.5" fill="#6f7467"/>
          <circle cx="50" cy="78" r="3.5" fill="#6f7467"/>
          <circle cx="88" cy="74" r="3.5" fill="#6f7467"/>
          <circle cx="115" cy="84" r="3.5" fill="#6f7467"/>
          <text x="72" y="128" text-anchor="middle" fill="#6f7467" font-size="10">Qdrant (gRPC / HTTP)</text>
        </g>

        <!-- Network Pipes & Labels -->
        <!-- Pipe 1: Relational -> Graph -->
        <path d="M 180 85 L 440 85" stroke="#a43b2d" stroke-width="2" stroke-dasharray="5,4" marker-end="url(#arrow)"/>
        <rect x="240" y="72" width="140" height="25" rx="5" fill="#f5e0da" stroke="#a43b2d"/>
        <text x="310" y="88" text-anchor="middle" fill="#a43b2d" font-weight="600" font-size="10.5">TCP Hop 1 (SQL → Bolt)</text>

        <!-- Pipe 2: Graph -> Vector -->
        <path d="M 440 135 L 382 185" stroke="#a43b2d" stroke-width="2" stroke-dasharray="5,4" marker-end="url(#arrow)"/>
        <rect x="385" y="145" width="125" height="25" rx="5" fill="#f5e0da" stroke="#a43b2d"/>
        <text x="447" y="161" text-anchor="middle" fill="#a43b2d" font-weight="600" font-size="10.5">TCP Hop 2 (Bolt → HTTP)</text>

        <!-- Pipe 3: Vector -> Relational Client -->
        <path d="M 237 205 L 175 145" stroke="#a43b2d" stroke-width="2" stroke-dasharray="5,4" marker-end="url(#arrow)"/>
        <rect x="105" y="165" width="125" height="25" rx="5" fill="#f5e0da" stroke="#a43b2d"/>
        <text x="167" y="181" text-anchor="middle" fill="#a43b2d" font-weight="600" font-size="10.5">2,281 Wire Bytes</text>

        <!-- Bottom Warning Banner (Full width, zero clip) -->
        <rect x="55" y="308" width="510" height="32" rx="6" fill="#f5e0da" stroke="#a43b2d" stroke-width="1.2"/>
        <text x="310" y="328" text-anchor="middle" fill="#a43b2d" font-weight="700" font-size="11" letter-spacing="0.05em">
          3 ISOLATED PROCESSES • 4 NETWORK HOPS • NO ATOMIC WAL
        </text>
      </svg>`;
  };

  // ------------------------------------------------------------------------
  // 4. ILLUSTRATION 2: "ONE ENGINE" (The Solution: Unified Memory Substrate)
  // ------------------------------------------------------------------------
  Illus.oneEngine = function(w = 680, h = 340) {
    return `
      <svg viewBox="0 0 680 340" width="100%" height="auto" style="background:var(--paper-2); border-radius:12px; border:1.5px solid var(--green); font-family:var(--font-mono); font-size:11px; display:block; max-width:100%;">
        <!-- Unified Engine Outer Hull -->
        <rect x="20" y="15" width="640" height="310" rx="14" fill="#f5f3ea" stroke="#2f6f4f" stroke-width="2"/>
        <rect x="20" y="15" width="640" height="38" rx="14" fill="#e2ece4" stroke="#2f6f4f" stroke-width="2"/>
        <text x="340" y="40" text-anchor="middle" font-family="var(--font-display)" font-size="15" font-weight="600" fill="#2f6f4f">AKASIC-HYBRID UNIFIED MEMORY SUBSTRATE</text>

        <!-- Shared 64-bit ID Spine (Roomy, zero text clip) -->
        <rect x="40" y="68" width="600" height="34" rx="6" fill="#17191d"/>
        <text x="340" y="90" text-anchor="middle" fill="#ecebe2" font-weight="600" font-size="11" letter-spacing="0.04em">
          SHARED 64-BIT ENTITY ID: [ TABLE_ID: 16-BIT | ROW_OFFSET: 48-BIT ]
        </text>

        <!-- Three Storage Layers bound directly to the Spine -->
        <!-- Layer 1: Columnar Store -->
        <g transform="translate(40, 116)">
          <rect width="186" height="122" rx="6" fill="#f5f3ea" stroke="#c7c3b4" stroke-width="1.5"/>
          <text x="93" y="22" text-anchor="middle" font-weight="600" fill="#17191d">COLUMNAR STORE</text>
          <text x="93" y="44" text-anchor="middle" fill="#6f7467" font-size="10.5">Zone-Map Pruning</text>
          <text x="93" y="64" text-anchor="middle" fill="#6f7467" font-size="10.5">Bitpacked Encodings</text>
          <rect x="28" y="85" width="130" height="22" rx="4" fill="#e2ece4"/>
          <text x="93" y="100" text-anchor="middle" fill="#2f6f4f" font-weight="700" font-size="10.5">ZERO IPC</text>
        </g>

        <!-- Layer 2: Graph CSR -->
        <g transform="translate(247, 116)">
          <rect width="186" height="122" rx="6" fill="#f5f3ea" stroke="#c7c3b4" stroke-width="1.5"/>
          <text x="93" y="22" text-anchor="middle" font-weight="600" fill="#17191d">CSR GRAPH STORE</text>
          <text x="93" y="44" text-anchor="middle" fill="#6f7467" font-size="10.5">Pointer-Swizzled Hops</text>
          <text x="93" y="64" text-anchor="middle" fill="#6f7467" font-size="10.5">Leapfrog WCO Join</text>
          <rect x="28" y="85" width="130" height="22" rx="4" fill="#e2ece4"/>
          <text x="93" y="100" text-anchor="middle" fill="#2f6f4f" font-weight="700" font-size="10.5">DIRECT DEREF</text>
        </g>

        <!-- Layer 3: Vector HNSW-LSM -->
        <g transform="translate(454, 116)">
          <rect width="186" height="122" rx="6" fill="#f5f3ea" stroke="#c7c3b4" stroke-width="1.5"/>
          <text x="93" y="22" text-anchor="middle" font-weight="600" fill="#17191d">HNSW-LSM VECTORS</text>
          <text x="93" y="44" text-anchor="middle" fill="#6f7467" font-size="10.5">Online Micro-Probing</text>
          <text x="93" y="64" text-anchor="middle" fill="#6f7467" font-size="10.5">WITH RECALL Pruning</text>
          <rect x="28" y="85" width="130" height="22" rx="4" fill="#e2ece4"/>
          <text x="93" y="100" text-anchor="middle" fill="#2f6f4f" font-weight="700" font-size="10.5">ZERO-COPY</text>
        </g>

        <!-- Bottom Spine: Single WAL & Single Buffer Pool -->
        <rect x="40" y="252" width="600" height="42" rx="6" fill="#e0ddd0" stroke="#c7c3b4" stroke-width="1.5"/>
        <text x="340" y="278" text-anchor="middle" fill="#17191d" font-weight="600" font-size="11">
          ONE WRITE-AHEAD LOG (CRC32 ATOMICS) • ONE 8KB BUFFER POOL (256 FRAMES)
        </text>
      </svg>`;
  };

  // ------------------------------------------------------------------------
  // 5. LOOP STEP GLYPHS (01 Connect, 02 Ask, 03 Plan, 04 Crash-Safe)
  // ------------------------------------------------------------------------
  Illus.loopGlyphs = {
    connect: () => `
      <svg width="96" height="96" viewBox="0 0 96 96" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <rect x="16" y="24" width="28" height="48" rx="6" fill="#f5f3ea" stroke="#17191d"/>
        <line x1="44" y1="40" x2="60" y2="40" stroke="#2f6f4f" stroke-width="2.5"/>
        <line x1="44" y1="56" x2="60" y2="56" stroke="#2f6f4f" stroke-width="2.5"/>
        <rect x="60" y="32" width="20" height="32" rx="4" fill="#e2ece4" stroke="#2f6f4f"/>
        <circle cx="30" cy="48" r="4" fill="#17191d"/>
      </svg>`,

    ask: () => `
      <svg width="96" height="96" viewBox="0 0 96 96" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <rect x="18" y="18" width="60" height="60" rx="8" fill="#f5f3ea" stroke="#17191d"/>
        <path d="M30 36h36" stroke="#17191d"/>
        <path d="M30 48h24" stroke="#2f6f4f" stroke-width="2"/>
        <path d="M30 60h30" stroke="#6f7467"/>
        <circle cx="70" cy="62" r="8" fill="#e2ece4" stroke="#2f6f4f"/>
        <polyline points="67 62 69 64 73 60" stroke="#2f6f4f" stroke-width="1.8"/>
      </svg>`,

    plan: () => `
      <svg width="96" height="96" viewBox="0 0 96 96" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <path d="M48 18v60" stroke="#c7c3b4" stroke-width="1.5"/>
        <path d="M48 48L24 74" stroke="#0f766e" stroke-width="2"/>
        <path d="M48 48l24 26" stroke="#1d4ed8" stroke-width="2"/>
        <circle cx="48" cy="48" r="8" fill="#e0ddd0" stroke="#17191d"/>
        <circle cx="24" cy="74" r="6" fill="#f5f3ea" stroke="#0f766e"/>
        <circle cx="72" cy="74" r="6" fill="#f5f3ea" stroke="#1d4ed8"/>
        <circle cx="48" cy="18" r="6" fill="#e2ece4" stroke="#2f6f4f"/>
      </svg>`,

    crashSafe: () => `
      <svg width="96" height="96" viewBox="0 0 96 96" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <path d="M48 14l28 14v22c0 20-28 32-28 32S20 70 20 50V28l28-14z" fill="#f5f3ea" stroke="#2f6f4f" stroke-width="2"/>
        <polyline points="38 48 45 55 58 41" stroke="#2f6f4f" stroke-width="2.5"/>
      </svg>`
  };

  // ------------------------------------------------------------------------
  // 6. CRASH SCENE (Lightning Cut mid-transaction, WAL Atomic Rollback)
  // ------------------------------------------------------------------------
  Illus.crashScene = function(w = 540, h = 260) {
    return `
      <svg viewBox="0 0 540 260" width="100%" height="${h}" style="background:var(--paper-2); border-radius:12px; border:1px solid var(--line); font-family:var(--font-mono); font-size:11px;">
        <!-- Left: Akasic Single WAL -->
        <g transform="translate(30, 30)">
          <rect width="215" height="200" rx="8" fill="#f5f3ea" stroke="#2f6f4f" stroke-width="1.5"/>
          <text x="107" y="24" text-anchor="middle" font-weight="600" fill="#2f6f4f">AKASIC-HYBRID WAL</text>
          <line x1="15" y1="36" x2="200" y2="36" stroke="#c7c3b4"/>
          <!-- Lightning break -->
          <polygon points="107 45 92 85 110 85 96 130 125 75 107 75" fill="#a43b2d"/>
          <text x="107" y="152" text-anchor="middle" fill="#17191d" font-weight="600">os._exit(1) Mid-Write</text>
          <rect x="25" y="165" width="165" height="24" rx="4" fill="#e2ece4"/>
          <text x="107" y="181" text-anchor="middle" fill="#2f6f4f" font-weight="600">0 ORPHANS (CRC32 ROLLBACK)</text>
        </g>

        <!-- Right: Decoupled Multi-Store Stack -->
        <g transform="translate(295, 30)">
          <rect width="215" height="200" rx="8" fill="#f5f3ea" stroke="#a43b2d" stroke-width="1.5"/>
          <text x="107" y="24" text-anchor="middle" font-weight="600" fill="#a43b2d">DECOUPLED STACK</text>
          <line x1="15" y1="36" x2="200" y2="36" stroke="#c7c3b4"/>
          <!-- Partial write status -->
          <text x="30" y="65" fill="#2f6f4f">✔ SQLite/PG: COMMITTED</text>
          <text x="30" y="95" fill="#a43b2d">✖ Graph: CRASHED BEFORE WRITE</text>
          <text x="30" y="125" fill="#a43b2d">✖ Vector: UNTOUCHED</text>
          <rect x="25" y="165" width="165" height="24" rx="4" fill="#f5e0da"/>
          <text x="107" y="181" text-anchor="middle" fill="#a43b2d" font-weight="600">1 ORPHAN (INCONSISTENT)</text>
        </g>
      </svg>`;
  };

  // ------------------------------------------------------------------------
  // 7. EMPTY STATES
  // ------------------------------------------------------------------------
  Illus.emptyStates = {
    emptyTable: () => `
      <svg width="64" height="64" viewBox="0 0 64 64" fill="none" stroke="#6f7467" stroke-width="1.5">
        <rect x="12" y="16" width="40" height="32" rx="4"/>
        <line x1="12" y1="28" x2="52" y2="28"/>
        <line x1="26" y1="28" x2="26" y2="48"/>
      </svg>`,

    unpluggedConnector: () => `
      <svg width="64" height="64" viewBox="0 0 64 64" fill="none" stroke="#6f7467" stroke-width="1.5">
        <path d="M20 28h12v8H20z"/>
        <path d="M32 32h12"/>
        <circle cx="48" cy="32" r="4"/>
      </svg>`,

    noResults: () => `
      <svg width="64" height="64" viewBox="0 0 64 64" fill="none" stroke="#6f7467" stroke-width="1.5">
        <circle cx="30" cy="30" r="14"/>
        <line x1="40" y1="40" x2="50" y2="50"/>
        <line x1="24" y1="24" x2="36" y2="36" stroke="#a43b2d"/>
      </svg>`
  };

  global.Illus = Illus;
})(window);
