"""
Offline Chrome DevTools Protocol (CDP) walkthrough and screenshot capture script for
v2.2-specific Pixel-Specific Redesign (LiveEver + Namma Mentors aesthetic).
Zero external Python packages required (standard library socket/urllib/base64 only).

Captures:
  1. docs/figures/screens/sp_after/01_landing_hero.png
  2. docs/figures/screens/sp_after/02_landing_benchmarks.png
  3. docs/figures/screens/sp_after/03_app_onboarding_stepper.png
  4. docs/figures/screens/sp_after/04_app_query_workspace.png
  5. docs/figures/screens/sp_after/05_app_data_browser.png
  6. docs/figures/screens/sp_after/06_demo_presenter_studio.png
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


def run_sp_walkthrough() -> bool:
    screens_dir = ROOT / "docs" / "figures" / "screens" / "sp_after"
    screens_dir.mkdir(parents=True, exist_ok=True)
    base_url = "http://127.0.0.1:8000"

    # Verify server is reachable
    try:
        urllib.request.urlopen(f"{base_url}/health", timeout=3.0).read()
    except Exception as e:
        print(f"[FAIL] Server not reachable at {base_url}: {e}")
        return False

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
                cdp.call("Emulation.setDeviceMetricsOverride", {
                    "width": 1920,
                    "height": 1080,
                    "deviceScaleFactor": 1,
                    "mobile": False
                })

                time.sleep(1.5)

                def save_shot(name: str):
                    res = cdp.call("Page.captureScreenshot", {"format": "png"})
                    data = base64.b64decode(res.get("data", ""))
                    path = screens_dir / name
                    path.write_bytes(data)
                    print(f"[SAVED] {path.relative_to(ROOT)} ({len(data)} bytes)")

                # 1. Landing Hero
                print("[CDP] Capturing 01_landing_hero.png...")
                cdp.eval_js("window.scrollTo(0, 0);")
                time.sleep(0.5)
                save_shot("01_landing_hero.png")

                # 2. Landing Benchmarks
                print("[CDP] Capturing 02_landing_benchmarks.png...")
                cdp.eval_js("document.getElementById('benchmarks')?.scrollIntoView({behavior: 'instant', block: 'start'});")
                time.sleep(0.8)
                save_shot("02_landing_benchmarks.png")

                # 3. Product App Onboarding Stepper
                print("[CDP] Navigating to #/app (Connect & Ingest)...")
                cdp.eval_js("window.location.hash = '#/app';")
                time.sleep(1.0)
                cdp.eval_js("document.querySelector('[data-app-tab=\"connect\"]')?.click();")
                time.sleep(0.5)
                save_shot("03_app_onboarding_stepper.png")

                # 4. Product App Query Workspace
                print("[CDP] Switching to Query Workspace & Running Query...")
                cdp.eval_js("document.querySelector('[data-app-tab=\"ask\"]')?.click();")
                time.sleep(0.5)
                cdp.eval_js("document.getElementById('btn-run-workspace-query')?.click();")
                time.sleep(1.5)
                save_shot("04_app_query_workspace.png")

                # 5. Product App Data Browser
                print("[CDP] Switching to Data Browser...")
                cdp.eval_js("document.querySelector('[data-app-tab=\"data\"]')?.click();")
                time.sleep(1.0)
                save_shot("05_app_data_browser.png")

                # 6. Presenter Demo Studio Overlay
                print("[CDP] Launching Presenter Demo Overlay...")
                cdp.eval_js("window.location.hash = '#/demo';")
                time.sleep(1.0)
                cdp.eval_js("document.getElementById('demo-btn-execute')?.click();")
                time.sleep(1.5)
                save_shot("06_demo_presenter_studio.png")

                # Check console errors
                print(f"[CDP] Total console errors: {len(cdp.console_errors)}")
                for err in cdp.console_errors:
                    print(f"  Console Error: {err}")
                print(f"[CDP] Total uncaught exceptions: {len(cdp.exceptions)}")
                for exc in cdp.exceptions:
                    print(f"  Exception: {exc}")

                return len(cdp.exceptions) == 0

            finally:
                cdp.close()
        finally:
            ch_proc.terminate()
            try:
                ch_proc.wait(timeout=3.0)
            except Exception:
                ch_proc.kill()


if __name__ == "__main__":
    success = run_sp_walkthrough()
    sys.exit(0 if success else 1)
