# Akasic-Hybrid Pixel-Specific Design Specification

Derived from empirical headless Chrome CDP token extraction:
- **Reference A (LiveEver)**: `https://google-account-migration.onrender.com/` (Design Language, Tone, Paper Theme, Navigation, Typography, Card Architecture)
- **Reference B (Namma Mentors)**: `https://nammamentors.com/` (Structural Beats, Tension Framing, Stepper Pattern, Speech Bubbles, Feature Tags)

---

## 1. Extracted Token Dictionary vs Default Estimates

Where computed styles extracted from Reference A differed from the initial estimates, the extracted values from `docs/design/liveever_tokens.json` take strict precedence:

| Token Category | Initial Estimate | Extracted Token (LiveEver) | Final Specification CSS Variable | Description / Usage |
| :--- | :--- | :--- | :--- | :--- |
| **Page Background** | `#EBE9E1` | `#ecebe2` | `var(--paper)` | Primary warm beige paper background |
| **Card Surface** | `#F4F2EA` | `#f5f3ea` | `var(--paper-2)` | Elevated card surface (subtle linear gradient to `#efede0`) |
| **Darker Paper / Section**| `#EEECE4` | `#e0ddd0` | `var(--paper-3)` | Subtle section background alternating for rhythm |
| **Primary Ink** | `#1B1B19` | `#17191d` | `var(--ink)` | Headings, primary button backgrounds, brand mark |
| **Soft Ink (Body)** | `#3A3A35` | `#474c42` | `var(--ink-soft)` | Paragraph text, secondary labels, high readability |
| **Muted Ink** | `#6B6A60` | `#6f7467` | `var(--muted)` | Subheadings, descriptions, footnote copy |
| **Hairline Border** | `#CFCBBE` | `#c7c3b4` | `var(--line)` | Hairline dividers, subtle card borders (1px) |
| **Strong Border** | `#D8D4C8` | `#9ca190` | `var(--line-strong)` | Active borders, interactive input focus, chip borders |
| **Brand Accent (Green)** | `#2F6B52` | `#2f6f4f` | `var(--green)` | Primary brand accent, verified badges, active states |
| **Green Tint Background**| `#E1EDE5` | `#e2ece4` | `var(--green-bg)` | Chip background for `LIVE`, `DONE`, `MATCH` |
| **Amber Signal** | `#9A6A14` | `#9c6b22` | `var(--amber)` | Warning / `SETUP REQUIRED` text |
| **Amber Tint Background**| `#F5E8CC` | `#f0e5cd` | `var(--amber-bg)` | `SETUP REQUIRED` status badge background |
| **Red Alert** | `#A93A2F` | `#a43b2d` | `var(--red)` | Error text, crash state indicators, cross icons |
| **Red Tint Background** | `#F5DCDA` | `#f5e0da` | `var(--red-bg)` | Error badge and alert panel backgrounds |
| **Strategy A (Teal)** | `#0F766E` | `#0f766e` | `var(--strat-a)` | Filter-First Inline strategy token |
| **Strategy B (Blue)** | `#1D4ED8` | `#1d4ed8` | `var(--strat-b)` | Graph-Guided Multi-hop strategy token |
| **Strategy C (Orange)** | `#C2410C` | `#c2410c` | `var(--strat-c)` | Post-Filter Top-K strategy token |
| **Card Shadow** | `0 14px 40px ...` | `0 14px 40px rgba(23, 25, 29, .05)` | `var(--shadow)` | Subtle deep elevation without harsh drop shadows |
| **Card Lift Shadow** | `0 18px 40px ...` | `0 18px 40px -24px rgba(40, 36, 24, .25)` | `var(--shadow-hover)` | Interactive card hover lift state |

---

## 2. Typography Specification

1. **Display Serif**:
   - Primary: `Newsreader` (OFL, vendored locally in `web/fonts/`).
   - Fallback Stack: `"Iowan Old Style", "Palatino Linotype", "URW Palladio L", P052, Georgia, serif`.
   - Scale:
     - `H1`: `clamp(48px, 6vw, 88px)`, weight `450`, line-height `1.04`, letter-spacing `-0.02em`.
     - `H2`: `clamp(36px, 4vw, 56px)`, weight `450`, line-height `1.1`, letter-spacing `-0.015em`.
     - `H3`: `28px`, weight `450`, line-height `1.2`.
     - Italic Accent: Display serif *italic* in `var(--green)` for emotional contrast (e.g. *"databases"*, *"Four steps.*", *"Real experience."*).

2. **Body Sans**:
   - Primary: `Inter` (OFL, vendored locally in `web/fonts/`).
   - Fallback Stack: `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif`.
   - Scale:
     - Body: `18px`, line-height `1.6`, weight `400`.
     - Card Titles: `20px - 22px`, weight `600`, line-height `1.3`.
     - Small: `14px`, line-height `1.5`, color `var(--muted)`.

3. **Technical Monospace**:
   - Primary: `JetBrains Mono` (OFL, vendored locally in `web/fonts/`).
   - Fallback Stack: `ui-monospace, "SF Mono", "Cascadia Mono", "Roboto Mono", Menlo, Consolas, monospace`.
   - Scale:
     - Eyebrow: `12.5px`, UPPERCASE, letter-spacing `0.14em`, weight `500`, color `var(--muted)`.
     - Provenance Badges: `11.5px`, UPPERCASE, letter-spacing `0.12em`, height `24px - 28px`.
     - Code / Numerics: `14px`, tabular numbers, line-height `1.5`.

---

## 3. Structural Analysis of Reference B (Namma Mentors Adaptations)

The following behavioral and narrative beats are adapted from Reference B without copying any copyrighted copy, assets, or pricing:

1. **Imperative Contrast Headline**:
   - Replaces vague slogans with sharp reality: *"Your data is connected. Your databases aren't."*
2. **Questions Band (Speech Bubbles)**:
   - 5 visitor worry bubbles floating in an arc around the central brand mark, popping in with 60ms stagger.
3. **Stakes Section ("The Real Problem")**:
   - *"One stitched-together stack can cost you months."* with a side-by-side comparison: left illustration ("Three islands") and right red-cross problem list with `DESIGN` badges.
4. **"One Engine" Section (Morphing Toggle)**:
   - Interactive segmented toggle `[The usual way | With Akasic]` morphing decoupled islands into a unified engine substrate.
   - Three feature cards with chips: `ONE QUERY` (MOST USED), `SMART PLANNER` (SMART), `ONE LOG` (NEW).
5. **The Loop (4-Step Stepper)**:
   - Eyebrow `★ HOW IT WORKS`, headline *"One loop. Four steps. Your answer."*
   - Interactive stepper with `"Step 01 of 04"` auto-advancing every 6s and pausing on hover.
6. **Proof Section (Honest Measurements)**:
   - Replaces fake testimonials with real measured benchmarks from `results/` and verified DoD gates from `run.py verify`.
7. **Choose Your Path (3 Cards + Marquee)**:
   - 3 clean path cards (`WATCH` [2 MIN], `TRY` [RECOMMENDED], `CONNECT` [LOCAL SERVERS]) and plain text technology marquee strip (PostgreSQL / Neo4j / Qdrant / CSV / SQLite / NumPy).
8. **Closing Band & Paper Footer**:
   - Full-width deep ink container (`#17191d`) followed by serene paper footer with `"RESEARCH PROTOTYPE"`.

---

## 4. Component Geometry & Elevation

- **Nav Bar**: Height `72px`, background `#ecebe2`, 1px bottom hairline `#c7c3b4`, sticky blur.
- **Container**: Max width `1200px` (hero up to `1320px`), `8px` spacing grid, section padding `120px` top/bottom (`80px` on mobile).
- **Cards**: Background `#f5f3ea`, border `1px solid #c7c3b4`, border-radius `16px` (`--radius-lg`), box shadow `0 14px 40px rgba(23, 25, 29, .05)`.
- **Buttons**:
  - Primary: Height `48px - 52px`, pill radius `999px`, background `#17191d`, text `#ecebe2`, trailing arrow sliding `4px` right on hover, subtle lift `translateY(-1px)`.
  - Secondary: Height `48px - 52px`, pill radius `999px`, background `#f5f3ea`, border `1px solid #c7c3b4`, text `#17191d`.
- **Chips**: Height `24px - 28px`, pill radius `999px`, monospace tracking `0.12em`, `1px` border.
