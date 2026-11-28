"""
Layout Audit Script for Akasic-Hybrid.
Evaluates responsive layout fidelity, text clipping, navigation stability,
horizontal scroll, heading orphans, and empty space across routes and viewports.
Uses headless Chrome CDP tooling with zero external packages.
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


ROUTES = [
    ("#/", "landing"),
    ("#/app", "app_home"),
    ("#/app/connect", "app_connect"),
    ("#/app/import", "app_import"),
    ("#/app/data", "app_data"),
    ("#/app/ask", "app_ask"),
    ("#/app/compare", "app_compare"),
    ("#/demo", "demo_overlay"),
]

VIEWPORT_CONFIGS = [
    # (width, height, dsf, label)
    (1024, 768, 1.0, "1024x768"),
    (1280, 800, 1.0, "1280x800"),
    (1366, 768, 1.0, "1366x768"),
    (1440, 900, 1.0, "1440x900"),
    (1536, 864, 1.0, "1536x864"),
    (1920, 1080, 1.0, "1920x1080"),
    (2560, 1440, 1.0, "2560x1440"),
    (1280, 800, 1.25, "1280_scale125"),
    (1536, 864, 1.25, "1536_scale125"),
    (1536, 864, 1.5, "1536_scale150"),
    (1920, 1080, 1.5, "1920_scale150"),
]


AUDIT_JS = """
(() => {
    const res = {
        viewportWidth: window.innerWidth,
        viewportHeight: window.innerHeight,
        scrollWidth: document.documentElement.scrollWidth,
        hasHorizontalScroll: false,
        overflowingElements: [],
        navAudit: {
            headerHeight: 0,
            headerHeightOk: true,
            wordmarkSingleLine: true,
            taglineSingleLine: true,
            itemsIntersecting: false,
            clippedItems: [],
        },
        orphanHeadings: [],
        firstScreenEmptyBottomPx: 0,
        firstScreenHasExcessEmpty: false,
        issues: []
    };

    // 1. Horizontal scroll check
    res.hasHorizontalScroll = document.documentElement.scrollWidth > window.innerWidth;
    if (res.hasHorizontalScroll) {
        res.issues.push(`Document scrollWidth (${res.scrollWidth}px) exceeds window.innerWidth (${window.innerWidth}px)`);
    }

    // 2. Elements extending beyond viewport (excluding marquee)
    const allEls = document.querySelectorAll('body *');
    for (const el of allEls) {
        if (!el.offsetParent) continue; // hidden
        if (el.closest('.marquee, .marquee-track, .marquee-strip')) continue;
        const rect = el.getBoundingClientRect();
        if (rect.right > window.innerWidth + 2 && rect.width > 0 && rect.height > 0) {
            // Check if parent clips overflow
            let parent = el.parentElement;
            let clipped = false;
            while (parent && parent !== document.body) {
                const s = window.getComputedStyle(parent);
                if (s.overflowX === 'hidden' || s.overflowX === 'clip') {
                    clipped = true;
                    break;
                }
                parent = parent.parentElement;
            }
            if (!clipped) {
                const desc = `${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''}${el.className ? '.' + el.className.split(' ').join('.') : ''}`;
                res.overflowingElements.push({ desc, right: Math.round(rect.right), width: Math.round(rect.width) });
            }
        }
    }
    if (res.overflowingElements.length > 0) {
        res.issues.push(`${res.overflowingElements.length} elements extend beyond viewport right boundary`);
    }

    // 3. Nav Audit
    const header = document.querySelector('header.header');
    if (header && window.getComputedStyle(header).display !== 'none') {
        const hRect = header.getBoundingClientRect();
        res.navAudit.headerHeight = Math.round(hRect.height);
        res.navAudit.headerHeightOk = Math.abs(hRect.height - 72) <= 2;
        if (!res.navAudit.headerHeightOk) {
            res.issues.push(`Nav header height is ${res.navAudit.headerHeight}px instead of 72px`);
        }

        // Wordmark
        const wordmark = header.querySelector('.brand-name');
        if (wordmark) {
            const wmRect = wordmark.getBoundingClientRect();
            // line height ~22-26px, if height > 34px it wrapped
            res.navAudit.wordmarkSingleLine = wmRect.height <= 32;
            if (!res.navAudit.wordmarkSingleLine) {
                res.issues.push(`Brand wordmark wrapped to multiple lines (height: ${Math.round(wmRect.height)}px)`);
            }
        }

        // Tagline
        const tagline = header.querySelector('.brand-tagline');
        if (tagline && window.getComputedStyle(tagline).display !== 'none') {
            const tlRect = tagline.getBoundingClientRect();
            res.navAudit.taglineSingleLine = tlRect.height <= 24;
            if (!res.navAudit.taglineSingleLine) {
                res.issues.push(`Brand tagline wrapped to multiple lines (height: ${Math.round(tlRect.height)}px)`);
            }
        }

        // Nav items clipping and intersection
        const links = Array.from(header.querySelectorAll('nav a, nav .nav-link')).filter(a => a.offsetParent !== null);
        for (let i = 0; i < links.length; i++) {
            const a = links[i];
            if (a.scrollWidth > a.clientWidth + 2) {
                res.navAudit.clippedItems.push(a.textContent.trim());
            }
            // Check intersection with other links
            const r1 = a.getBoundingClientRect();
            for (let j = i + 1; j < links.length; j++) {
                const b = links[j];
                const r2 = b.getBoundingClientRect();
                const intersects = !(r1.right < r2.left || r1.left > r2.right || r1.bottom < r2.top || r1.top > r2.bottom);
                if (intersects) {
                    res.navAudit.itemsIntersecting = true;
                    res.issues.push(`Nav items intersect: '${a.textContent.trim()}' and '${b.textContent.trim()}'`);
                }
            }
        }
        if (res.navAudit.clippedItems.length > 0) {
            res.issues.push(`Nav items clipped: ${res.navAudit.clippedItems.join(', ')}`);
        }
    }

    // 4. Heading Orphans Check
    // A last line has an orphan if the last word wraps alone
    const visibleHeadings = Array.from(document.querySelectorAll('h1, h2, h3')).filter(h => h.offsetParent !== null);
    for (const h of visibleHeadings) {
        const text = h.innerText.trim();
        const words = text.split(/\\s+/);
        if (words.length >= 2) {
            // Measure range for last word vs second-to-last word
            try {
                // Wrap words in temporary range to compare rects
                const walker = document.createTreeWalker(h, NodeFilter.SHOW_TEXT, null, false);
                const textNodes = [];
                let node;
                while (node = walker.nextNode()) textNodes.push(node);
                if (textNodes.length > 0) {
                    const lastNode = textNodes[textNodes.length - 1];
                    const val = lastNode.nodeValue.trim();
                    const lastWord = words[words.length - 1];
                    const secondLastWord = words[words.length - 2];
                    const lastIdx = val.lastIndexOf(lastWord);
                    if (lastIdx !== -1) {
                        const rLast = document.createRange();
                        rLast.setStart(lastNode, lastIdx);
                        rLast.setEnd(lastNode, lastIdx + lastWord.length);
                        const rectLast = rLast.getBoundingClientRect();

                        // Find second last word
                        let rPrev = null;
                        const prevIdx = val.lastIndexOf(secondLastWord, lastIdx);
                        if (prevIdx !== -1) {
                            const r2 = document.createRange();
                            r2.setStart(lastNode, prevIdx);
                            r2.setEnd(lastNode, prevIdx + secondLastWord.length);
                            rPrev = r2.getBoundingClientRect();
                        }
                        if (rPrev && rectLast.top > rPrev.top + 4) {
                            // Last word is on a new line! Check if it's the ONLY word on that line
                            // If rPrev is on previous line, rectLast represents the last line
                            res.orphanHeadings.push({
                                tag: h.tagName.toLowerCase(),
                                text: text.substring(0, 50),
                                orphanWord: lastWord
                            });
                        }
                    }
                }
            } catch (_) {}
        }
    }
    if (res.orphanHeadings.length > 0) {
        res.issues.push(`${res.orphanHeadings.length} headings have single-word orphan line: ${res.orphanHeadings.map(o => `'${o.orphanWord}' in <${o.tag}>`).join(', ')}`);
    }

    // 5. First screen empty region check (100vh)
    // Find maximum bottom of visible content inside the first viewport height
    const heroSec = document.querySelector('#route-landing > section:first-child') || document.querySelector('#route-app > div') || document.querySelector('.container-hero') || document.querySelector('main > section:first-child');
    if (heroSec && heroSec.offsetParent !== null) {
        let maxBottom = 0;
        const heroDescendants = heroSec.querySelectorAll('h1, h2, p, button, a, .card, .btn, input, textarea, svg');
        for (const el of heroDescendants) {
            if (!el.offsetParent) continue;
            const r = el.getBoundingClientRect();
            if (r.top < window.innerHeight && r.height > 0) {
                if (r.bottom > maxBottom) maxBottom = r.bottom;
            }
        }
        const emptyBottom = Math.max(0, window.innerHeight - maxBottom);
        res.firstScreenEmptyBottomPx = Math.round(emptyBottom);
        res.firstScreenHasExcessEmpty = emptyBottom > 280;
        if (res.firstScreenHasExcessEmpty) {
            res.issues.push(`First screen has ${res.firstScreenEmptyBottomPx}px empty space at bottom (> 280px)`);
        }
    }

    return res;
})();
"""


def run_audit(phase: str = "before") -> dict:
    base_url = "http://127.0.0.1:8000"
    out_dir = ROOT / "docs" / "figures" / "screens" / f"fx_{phase}"
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = ROOT / "docs" / "evidence" / f"layout_audit_{phase}.json"
    json_path.parent.mkdir(parents=True, exist_ok=True)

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

                for width, height, dsf, vp_label in VIEWPORT_CONFIGS:
                    cdp.call("Emulation.setDeviceMetricsOverride", {
                        "width": width,
                        "height": height,
                        "deviceScaleFactor": dsf,
                        "mobile": False
                    })
                    time.sleep(0.3)

                    for hash_route, route_name in ROUTES:
                        # Navigate
                        if hash_route == "#/demo":
                            cdp.eval_js("window.location.hash = '#/demo';")
                        elif hash_route.startswith("#/app/"):
                            sub_tab = hash_route.split("/")[2]
                            cdp.eval_js(f"window.location.hash = '#/app';")
                            time.sleep(0.15)
                            cdp.eval_js(f"if (typeof switchAppTab === 'function') switchAppTab('{sub_tab}'); else document.querySelector('[data-app-tab=\"{sub_tab}\"]')?.click();")
                        elif hash_route == "#/app":
                            cdp.eval_js("window.location.hash = '#/app';")
                            time.sleep(0.15)
                            cdp.eval_js("if (typeof switchAppTab === 'function') switchAppTab('home'); else document.querySelector('[data-app-tab=\"home\"]')?.click();")
                        else:
                            cdp.eval_js("window.location.hash = '#/';")

                        time.sleep(0.4)
                        cdp.eval_js("window.scrollTo(0, 0);")

                        # Capture screenshot
                        shot_name = f"{route_name}_{vp_label}.png"
                        shot_path = out_dir / shot_name
                        cdp.screenshot(shot_path)

                        # Run audit JS
                        audit_data = cdp.eval_js(AUDIT_JS)
                        entry = {
                            "route": hash_route,
                            "routeName": route_name,
                            "width": width,
                            "height": height,
                            "deviceScaleFactor": dsf,
                            "viewportLabel": vp_label,
                            "screenshot": str(shot_path.relative_to(ROOT)),
                            "audit": audit_data
                        }
                        results.append(entry)

                        status = "PASS" if not audit_data["issues"] else f"FAIL ({len(audit_data['issues'])} issues)"
                        print(f"[{status}] {route_name} @ {vp_label}: {', '.join(audit_data['issues']) if audit_data['issues'] else 'Clean'}")

            finally:
                cdp.close()
        finally:
            ch_proc.terminate()
            try:
                ch_proc.wait(timeout=3.0)
            except Exception:
                ch_proc.kill()

    summary = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "phase": phase,
        "totalRuns": len(results),
        "failingRuns": sum(1 for r in results if r["audit"]["issues"]),
        "results": results
    }
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n[AUDIT {phase.upper()} COMPLETE] Total: {len(results)}, Failed: {summary['failingRuns']}. Written to {json_path.relative_to(ROOT)}")
    return summary


if __name__ == "__main__":
    phase = sys.argv[1] if len(sys.argv) > 1 else "before"
    res = run_audit(phase)
    sys.exit(0 if res["failingRuns"] == 0 else 1)
