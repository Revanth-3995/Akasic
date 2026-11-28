"""
scripts/layout_audit.py - Automated Headless Chrome CDP Layout Audit
Evaluates layout robustness across multiple viewport widths (1024..2560) and
device scale factors (1.0, 1.25, 1.5) across all routes:
- #/ (Landing)
- #/app (Home)
- #/app/connect
- #/app/import
- #/app/data
- #/app/ask
- #/app/compare
- #/demo (Demo overlay)

Checks:
1. document.documentElement.scrollWidth <= window.innerWidth (no horizontal scrollbar)
2. No element overflows viewport boundary
3. In Nav: no item intersections, no clipped text, wordmark and tagline on one line, nav height constant (72px)
4. No heading has an orphan word on last line at 1280 and 1920
5. First screen (100vh) has no empty region > 280px at the bottom
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.cdp_walkthrough import SimpleCDPClient, find_chrome


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


JS_AUDIT_SCRIPT = r"""
(() => {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const scrollWidth = document.documentElement.scrollWidth;
  const hasHScroll = scrollWidth > (vw + 1.5);

  // 1. Element overflow beyond viewport
  const overflowElements = [];
  document.querySelectorAll('body *').forEach(el => {
    if (el.offsetParent === null && el.offsetWidth === 0 && el.offsetHeight === 0) return;
    if (el.closest('.marquee') || el.closest('#scroll-progress-bar') || el.closest('.toast-container')) return;
    const style = window.getComputedStyle(el);
    if (style.overflow === 'hidden' || style.overflowX === 'hidden' || style.overflowX === 'clip') return;
    const rect = el.getBoundingClientRect();
    if (rect.right > vw + 2 && rect.width > 0 && rect.height > 0) {
      overflowElements.push({
        tag: el.tagName,
        id: el.id || null,
        className: el.className || null,
        right: Math.round(rect.right),
        vw: vw
      });
    }
  });

  // 2. Nav checks
  const nav = document.querySelector('.nav') || document.querySelector('header');
  let navHeight = nav ? Math.round(nav.getBoundingClientRect().height) : 0;
  const navIntersects = [];
  const navClipping = [];
  let brandOneLine = true;
  let taglineOneLine = true;

  if (nav) {
    // Check links and actions
    const linkItems = Array.from(nav.querySelectorAll('.nav-links a, .nav-actions > *')).filter(el => {
      const r = el.getBoundingClientRect();
      return r.width > 0 && r.height > 0 && window.getComputedStyle(el).display !== 'none';
    });

    for (let i = 0; i < linkItems.length; i++) {
      const r1 = linkItems[i].getBoundingClientRect();
      for (let j = i + 1; j < linkItems.length; j++) {
        const r2 = linkItems[j].getBoundingClientRect();
        if (!(r1.right <= r2.left || r1.left >= r2.right || r1.bottom <= r2.top || r1.top >= r2.bottom)) {
          if (!linkItems[i].contains(linkItems[j]) && !linkItems[j].contains(linkItems[i])) {
            navIntersects.push({
              itemA: linkItems[i].textContent.trim().substring(0, 20),
              itemB: linkItems[j].textContent.trim().substring(0, 20)
            });
          }
        }
      }
    }

    // Text clipping in nav
    nav.querySelectorAll('a, button, .chip, span').forEach(el => {
      if (el.offsetParent === null) return;
      if (el.scrollWidth > el.clientWidth + 2 && el.clientWidth > 0) {
        navClipping.push({
          text: el.textContent.trim().substring(0, 25),
          scrollWidth: el.scrollWidth,
          clientWidth: el.clientWidth
        });
      }
    });

    const wordmark = nav.querySelector('.brand-wordmark') || nav.querySelector('.brand-title');
    if (wordmark) {
      const cs = window.getComputedStyle(wordmark);
      const lh = parseFloat(cs.lineHeight) || (parseFloat(cs.fontSize) * 1.2);
      if (wordmark.offsetHeight > lh * 1.5) brandOneLine = false;
    }

    const tagline = nav.querySelector('.brand-tagline');
    if (tagline && window.getComputedStyle(tagline).display !== 'none') {
      const cs = window.getComputedStyle(tagline);
      const lh = parseFloat(cs.lineHeight) || (parseFloat(cs.fontSize) * 1.2);
      if (tagline.offsetHeight > lh * 1.5) taglineOneLine = false;
    }
  }

  // 3. Heading orphans (single-word on last line)
  const orphanHeadings = [];
  document.querySelectorAll('h1, h2').forEach(h => {
    if (h.offsetParent === null) return;
    const text = h.innerText.trim();
    if (!text) return;
    const words = text.split(/\s+/);
    if (words.length >= 3) {
      // Test if last word sits on its own line using range
      try {
        const range = document.createRange();
        range.selectNodeContents(h);
        const rects = range.getClientRects();
        if (rects.length > 1) {
          const lastRect = rects[rects.length - 1];
          const lastWord = words[words.length - 1];
          // rough check if last rect width is roughly word width
          if (lastRect.width < 120 && words.length > 2) {
            orphanHeadings.push({
              tag: h.tagName,
              text: text.substring(0, 40) + '...',
              lastWord: lastWord
            });
          }
        }
      } catch (_) {}
    }
  });

  // 4. First screen empty space check (< 280px empty region at bottom)
  let maxBottom = 0;
  const mainCards = document.querySelectorAll('.hero-grid, .hero-grid .card, #app-view-home .card, #hero-mini-console, #landing-hero-card');
  mainCards.forEach(c => {
    if (c.offsetParent === null) return;
    const r = c.getBoundingClientRect();
    if (r.top < vh && r.bottom > maxBottom) {
      maxBottom = Math.max(maxBottom, r.bottom);
    }
  });
  const emptyRegionAtBottom = maxBottom > 0 ? Math.max(0, Math.round(vh - maxBottom)) : 0;

  return {
    vw,
    vh,
    hasHScroll,
    scrollWidth,
    overflowCount: overflowElements.length,
    overflowSamples: overflowElements.slice(0, 4),
    navHeight,
    navIntersects,
    navClipping,
    brandOneLine,
    taglineOneLine,
    orphanHeadings,
    emptyRegionAtBottom
  };
})()
"""


def run_audit(out_json: Path, screens_dir: Path) -> dict:
    screens_dir.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    base_url = "http://127.0.0.1:8000"

    # Viewport configurations
    widths = [1024, 1280, 1366, 1440, 1536, 1920, 2560]
    scales = [1.0, 1.25, 1.5]

    routes = [
        {"route": "#/", "name": "landing"},
        {"route": "#/app", "name": "app_home", "tab": "home"},
        {"route": "#/app/connect", "name": "app_connect", "tab": "connect"},
        {"route": "#/app/import", "name": "app_import", "tab": "import"},
        {"route": "#/app/data", "name": "app_data", "tab": "data"},
        {"route": "#/app/ask", "name": "app_ask", "tab": "ask"},
        {"route": "#/app/compare", "name": "app_compare", "tab": "compare"},
        {"route": "#/demo", "name": "demo_overlay"}
    ]

    chrome_exe = find_chrome()
    cdp_port = _free_port()

    results = []

    with tempfile.TemporaryDirectory() as user_data:
        ch_proc = subprocess.Popen(
            [
                chrome_exe,
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                f"--remote-debugging-port={cdp_port}",
                "--window-size=1920,1080",
                f"--user-data-dir={user_data}",
                f"{base_url}/#/",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        try:
            t_dead = time.perf_counter() + 15.0
            target = None
            while time.perf_counter() < t_dead:
                try:
                    arr = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json", timeout=2.0).read().decode())
                    pages = [t for t in arr if t.get("type") == "page"]
                    if pages:
                        target = pages[0]
                        break
                except Exception:
                    time.sleep(0.25)

            if not target:
                raise TimeoutError("Chrome CDP target did not become ready")

            cdp = SimpleCDPClient(target["webSocketDebuggerUrl"])
            try:
                cdp.call("Page.enable")
                cdp.call("Runtime.enable")

                print(f"[AUDIT] Starting layout audit across {len(routes)} routes x {len(widths)} widths...")

                for r_info in routes:
                    r_path = r_info["route"]
                    r_name = r_info["name"]

                    for w in widths:
                        # Use scale 1.0 for all widths, and test 1.25 / 1.5 at key widths (1280, 1536, 1920)
                        test_scales = [1.0]
                        if w in (1280, 1536, 1920):
                            test_scales = scales

                        for sc in test_scales:
                            h = 1080
                            cdp.call("Emulation.setDeviceMetricsOverride", {
                                "width": w,
                                "height": h,
                                "deviceScaleFactor": sc,
                                "mobile": False
                            })

                            # Navigate or switch tab
                            cdp.eval_js(f"window.location.hash = '{r_path}';")
                            time.sleep(0.15)
                            if "tab" in r_info:
                                cdp.eval_js(f"document.querySelector('[data-app-tab=\"{r_info['tab']}\"]')?.click();")
                                time.sleep(0.1)

                            # Run JS audit inspection
                            audit_data = cdp.eval_js(JS_AUDIT_SCRIPT)

                            # Save screenshot for key test matrices
                            shot_name = f"{r_name}_{w}px_s{str(sc).replace('.', '')}.png"
                            shot_path = screens_dir / shot_name
                            res = cdp.call("Page.captureScreenshot", {"format": "png"})
                            if "data" in res:
                                shot_path.write_bytes(base64.b64decode(res["data"]))

                            entry = {
                                "route": r_path,
                                "name": r_name,
                                "width": w,
                                "scale": sc,
                                "screenshot": shot_name,
                                "metrics": audit_data
                            }
                            results.append(entry)

                out_json.write_text(json.dumps({"results": results}, indent=2), encoding="utf-8")
                print(f"[OK] Audit complete! Saved {len(results)} layout measurements to {out_json.relative_to(ROOT)}")
                return {"count": len(results), "file": str(out_json)}

            finally:
                cdp.close()
        finally:
            ch_proc.terminate()
            try:
                ch_proc.wait(timeout=3.0)
            except Exception:
                ch_proc.kill()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--after", action="store_true", help="Store in after directory")
    args = parser.parse_args()

    if args.after:
        out_f = ROOT / "docs" / "evidence" / "layout_audit_after.json"
        s_dir = ROOT / "docs" / "figures" / "screens" / "fx_after"
    else:
        out_f = ROOT / "docs" / "evidence" / "layout_audit_before.json"
        s_dir = ROOT / "docs" / "figures" / "screens" / "fx_before"

    run_audit(out_f, s_dir)
