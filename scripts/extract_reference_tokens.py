"""
Token and screenshot extraction script for Reference A (LiveEver) and Reference B (Namma Mentors).
Zero external dependencies (uses standard library + headless Chrome via CDP).
"""

from __future__ import annotations

import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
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


EXTRACT_JS = """
(() => {
    function getStyles(el, props) {
        if (!el) return null;
        const cs = window.getComputedStyle(el);
        const res = {};
        for (const p of props) {
            res[p] = cs.getPropertyValue(p);
        }
        return res;
    }

    const stdProps = [
        'font-family', 'font-size', 'font-weight', 'line-height', 'letter-spacing',
        'color', 'background-color', 'background', 'border', 'border-color',
        'border-width', 'border-style', 'border-radius', 'box-shadow',
        'padding', 'padding-top', 'padding-bottom', 'padding-left', 'padding-right',
        'margin', 'margin-top', 'margin-bottom', 'margin-left', 'margin-right',
        'max-width', 'width', 'height', 'gap', 'display', 'flex-direction',
        'align-items', 'justify-content', 'transition', 'text-transform'
    ];

    // Root CSS variables
    const rootVars = {};
    const rootCS = window.getComputedStyle(document.documentElement);
    // Iterate document stylesheets for css rules
    try {
        for (const sheet of document.styleSheets) {
            try {
                for (const rule of sheet.cssRules) {
                    if (rule.selectorText === ':root' || rule.selectorText === 'html') {
                        for (let i = 0; i < rule.style.length; i++) {
                            const name = rule.style[i];
                            if (name.startsWith('--')) {
                                rootVars[name] = rootCS.getPropertyValue(name).trim();
                            }
                        }
                    }
                }
            } catch (_) {}
        }
    } catch (_) {}

    // Fonts detected
    const fontFaces = [];
    try {
        document.fonts.forEach(f => {
            fontFaces.push({
                family: f.family,
                status: f.status,
                weight: f.weight,
                style: f.style
            });
        });
    } catch (_) {}

    // Section backgrounds
    const sectionBgs = [];
    document.querySelectorAll('header, nav, section, footer, main, div').forEach(el => {
        const cs = window.getComputedStyle(el);
        const bg = cs.backgroundColor;
        const rect = el.getBoundingClientRect();
        if (rect.width > 300 && rect.height > 60 && bg && bg !== 'rgba(0, 0, 0, 0)' && bg !== 'transparent') {
            sectionBgs.push({
                tag: el.tagName.toLowerCase(),
                id: el.id,
                className: el.className,
                bgColor: bg,
                height: rect.height,
                width: rect.width
            });
        }
    });

    return {
        url: window.location.href,
        title: document.title,
        rootVars: rootVars,
        fonts: fontFaces,
        body: getStyles(document.body, stdProps),
        nav: getStyles(document.querySelector('nav, header'), stdProps),
        h1: getStyles(document.querySelector('h1'), stdProps),
        h2: getStyles(document.querySelector('h2'), stdProps),
        h3: getStyles(document.querySelector('h3'), stdProps),
        p: getStyles(document.querySelector('p'), stdProps),
        eyebrow: getStyles(document.querySelector('.eyebrow, [class*="eyebrow"], [class*="mono"], [class*="label"], [class*="badge"]'), stdProps),
        primaryBtn: getStyles(document.querySelector('button.primary, button[class*="primary"], a[class*="primary"], button, .btn'), stdProps),
        secondaryBtn: getStyles(document.querySelector('button.secondary, button[class*="secondary"], a[class*="secondary"]'), stdProps),
        card: getStyles(document.querySelector('.card, [class*="card"], [class*="control"]'), stdProps),
        chip: getStyles(document.querySelector('.chip, [class*="chip"], [class*="badge"], [class*="pill"]'), stdProps),
        input: getStyles(document.querySelector('input, select, textarea'), stdProps),
        footer: getStyles(document.querySelector('footer'), stdProps),
        container: getStyles(document.querySelector('.container, [class*="container"], [class*="wrapper"]'), stdProps),
        sectionBgs: sectionBgs.slice(0, 20)
    };
})()
"""


def extract_site(url: str, name: str, out_dir: Path) -> dict:
    print(f"\n[EXTRACT] Launching headless Chrome for {name} ({url})...")
    chrome_exe = find_chrome()
    cdp_port = _free_port()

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
                url,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        try:
            t_dead = time.perf_counter() + 45.0
            target = None
            while time.perf_counter() < t_dead:
                try:
                    arr = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json", timeout=2.0).read().decode())
                    pages = [t for t in arr if t.get("type") == "page"]
                    if pages:
                        target = pages[0]
                        break
                except Exception:
                    time.sleep(0.5)

            if not target:
                raise TimeoutError(f"Chrome CDP target for {url} did not become ready.")

            cdp = SimpleCDPClient(target["webSocketDebuggerUrl"])
            try:
                cdp.call("Page.enable")
                cdp.call("Runtime.enable")
                cdp.call("Emulation.setDeviceMetricsOverride", {
                    "width": 1920,
                    "height": 1080,
                    "deviceScaleFactor": 1,
                    "mobile": False
                })

                # Wait for load and network idle
                print(f"[EXTRACT] Waiting for page load on {url}...")
                time.sleep(6.0)

                # Execute extraction JS
                print("[EXTRACT] Extracting computed styles and design tokens...")
                tokens = cdp.eval_js(EXTRACT_JS)

                # Save token JSON
                json_path = out_dir / f"{name}_tokens.json"
                json_path.write_text(json.dumps(tokens, indent=2), encoding="utf-8")
                print(f"[EXTRACT] Tokens saved to {json_path}")

                # Capture full-page screenshot
                print("[EXTRACT] Capturing full-page screenshot...")
                try:
                    # Get scroll height
                    layout_metrics = cdp.call("Page.getLayoutMetrics")
                    content_size = layout_metrics.get("contentSize", {})
                    full_height = int(content_size.get("height", 2500))
                    full_width = int(content_size.get("width", 1920))

                    shot_res = cdp.call("Page.captureScreenshot", {
                        "format": "png",
                        "fromSurface": True,
                        "captureBeyondViewport": True,
                        "clip": {
                            "x": 0,
                            "y": 0,
                            "width": full_width,
                            "height": min(full_height, 6000),
                            "scale": 1
                        }
                    })
                    shot_data = base64.b64decode(shot_res.get("data", ""))
                    shot_path = out_dir / f"{name}_full.png"
                    shot_path.write_bytes(shot_data)
                    print(f"[EXTRACT] Full screenshot saved to {shot_path} ({len(shot_data)} bytes)")
                except Exception as e:
                    print(f"[WARN] Full screenshot failed, falling back to viewport: {e}")
                    cdp.screenshot(out_dir / f"{name}_viewport.png")

                return tokens

            finally:
                cdp.close()
        finally:
            ch_proc.terminate()
            try:
                ch_proc.wait(timeout=3.0)
            except Exception:
                ch_proc.kill()


def main():
    out_dir = ROOT / "docs" / "design"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Reference A: LiveEver
    liveever_url = "https://google-account-migration.onrender.com/"
    try:
        extract_site(liveever_url, "liveever", out_dir)
    except Exception as e:
        print(f"[ERROR] LiveEver extraction failed: {e}")

    # 2. Reference B: Namma Mentors
    namma_url = "https://nammamentors.com/"
    try:
        extract_site(namma_url, "nammamentors", out_dir)
    except Exception as e:
        print(f"[ERROR] Namma Mentors extraction failed: {e}")


if __name__ == "__main__":
    main()
