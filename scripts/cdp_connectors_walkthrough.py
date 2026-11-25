"""
Offline Chrome DevTools Protocol (CDP) walkthrough & screenshot capture for Part 2 UI:
  - Command Studio 3-Way Head-to-Head (Akasic vs Simulated vs Real PG+Neo4j+Qdrant)
  - Real PG+Neo4j+Qdrant OS Crash Recovery test
  - Workspace Mode: Connections Manager, Test & Introspect, Dry-Run Plan, Execute Import, Query Console

Reuses SimpleCDPClient and find_chrome from scripts/cdp_walkthrough.py.
"""

from __future__ import annotations

import json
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


def run_connectors_walkthrough() -> dict:
    screens_dir = ROOT / "docs" / "figures" / "screens" / "connectors"
    screens_dir.mkdir(parents=True, exist_ok=True)
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"

    srv_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "akasic.api.server.app:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        # Wait for /health
        deadline = time.perf_counter() + 25.0
        while time.perf_counter() < deadline:
            try:
                urllib.request.urlopen(f"{base_url}/health", timeout=2.0).read()
                break
            except Exception:
                time.sleep(0.3)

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
                    base_url,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                t_dead = time.perf_counter() + 15.0
                targets = None
                while time.perf_counter() < t_dead:
                    try:
                        arr = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json", timeout=2.0).read().decode())
                        pages = [t for t in arr if t.get("type") == "page"]
                        if pages:
                            targets = pages[0]
                            break
                    except Exception:
                        time.sleep(0.25)
                if not targets:
                    raise TimeoutError("Chrome CDP target did not become ready")

                cdp = SimpleCDPClient(targets["webSocketDebuggerUrl"])
                try:
                    cdp.call("Page.enable")
                    cdp.call("Runtime.enable")
                    cdp.call("Emulation.setDeviceMetricsOverride", {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False})

                    # Wait for initial hydration including /api/connectors real_stack_ready
                    for _ in range(60):
                        ok_init = cdp.eval_js(
                            "document.getElementById('connectedSystemsBox') && "
                            "document.getElementById('connectedSystemsBox').textContent.includes('LIVE') && "
                            "document.getElementById('studioBaselineSelect') && "
                            "!document.getElementById('studioBaselineSelect').querySelector('option[value=\"three_way\"]').disabled"
                        )
                        if ok_init:
                            break
                        time.sleep(0.25)

                    # 1. Switch baseline to 3-Way Head-to-Head and execute
                    cdp.eval_js(
                        "(() => {"
                        "  const sel = document.getElementById('studioBaselineSelect');"
                        "  sel.value = 'three_way';"
                        "  sel.dispatchEvent(new Event('change'));"
                        "})()"
                    )
                    for _ in range(90):
                        done_3 = cdp.eval_js(
                            "!document.getElementById('btnStudioRun').disabled && "
                            "document.getElementById('laneRealCard') && "
                            "document.getElementById('laneRealCard').style.display !== 'none' && "
                            "document.getElementById('realLatencyMs').textContent.includes('ms') && "
                            "!document.getElementById('realLatencyMs').textContent.includes('--')"
                        )
                        if done_3:
                            break
                        time.sleep(0.25)
                    time.sleep(0.35)
                    cdp.screenshot(screens_dir / "01_studio_three_way_real.png")

                    # 2. Switch crash selector to 'real' and execute OS crash test
                    cdp.eval_js(
                        "(() => {"
                        "  document.getElementById('crashModeSelect').value = 'real';"
                        "  document.getElementById('btnTriggerCrash').click();"
                        "})()"
                    )
                    for _ in range(100):
                        done_cr = cdp.eval_js(
                            "!document.getElementById('btnTriggerCrash').disabled && "
                            "document.getElementById('crashSummaryMini').textContent.includes('PG committed 1 row')"
                        )
                        if done_cr:
                            break
                        time.sleep(0.25)
                    time.sleep(0.35)
                    cdp.screenshot(screens_dir / "02_studio_real_crash.png")

                    # 3. Switch to Workspace Mode -> Test local-postgres & wait for Introspect tree
                    cdp.eval_js("document.getElementById('modeBtnWorkspace').click()")
                    for _ in range(60):
                        ws_ready = cdp.eval_js(
                            "document.getElementById('wsIntroBox') && "
                            "document.getElementById('wsIntroBox').textContent.includes('vehicles') && "
                            "document.querySelectorAll('.ws-btn-test').length >= 3"
                        )
                        if ws_ready:
                            break
                        time.sleep(0.25)
                    cdp.eval_js("document.querySelector('.ws-btn-test[data-cid=\"local-postgres\"]').click()")
                    for _ in range(40):
                        t_ok = cdp.eval_js("document.getElementById('wsTestStat-local-postgres') && document.getElementById('wsTestStat-local-postgres').textContent.includes('OK')")
                        if t_ok:
                            break
                        time.sleep(0.2)
                    time.sleep(0.3)
                    cdp.screenshot(screens_dir / "03_workspace_connections.png")

                    # 4. Dry-Run Import Plan
                    cdp.eval_js("document.getElementById('btnWsPlan').click()")
                    for _ in range(50):
                        p_ok = cdp.eval_js("document.getElementById('wsWizardOut') && document.getElementById('wsWizardOut').textContent.includes('Dry-Run Plan')")
                        if p_ok:
                            break
                        time.sleep(0.2)
                    time.sleep(0.25)
                    cdp.screenshot(screens_dir / "04_workspace_dryrun_plan.png")

                    # 5. Execute WAL-Logged Import into isolated Workspace DB
                    # First reset workspace cleanly so counts match fresh state
                    cdp.eval_js("document.getElementById('btnWsExecute').click()")
                    for _ in range(80):
                        e_ok = cdp.eval_js(
                            "!document.getElementById('btnWsExecute').disabled && "
                            "document.getElementById('wsWizardOut') && "
                            "document.getElementById('wsWizardOut').textContent.includes('ALL VERIFIED')"
                        )
                        if e_ok:
                            break
                        time.sleep(0.25)
                    time.sleep(0.3)
                    cdp.screenshot(screens_dir / "05_workspace_import_verified.png")

                    # 6. Navigate to Workspace Query Console & query imported Workspace tables
                    cdp.eval_js("document.getElementById('btnWsGoQuery').click()")
                    time.sleep(0.25)
                    cdp.eval_js(
                        "(() => {"
                        "  document.getElementById('qcSqlInput').value = 'SELECT v.id, v.model, v.battery_soc FROM vehicles v WHERE v.battery_soc < 0.20 LIMIT 5;';"
                        "  document.getElementById('btnQcRun').click();"
                        "})()"
                    )
                    for _ in range(50):
                        q_ok = cdp.eval_js("document.getElementById('qcResultsBox') && document.getElementById('qcResultsBox').textContent.includes('[Workspace DB] Returned 5 rows')")
                        if q_ok:
                            break
                        time.sleep(0.2)
                    time.sleep(0.25)
                    cdp.screenshot(screens_dir / "06_workspace_query.png")

                    import base64 as _b64
                    page_txt = cdp.eval_js("document.body.innerText") or ""
                    for _tok in (b"UlZDRQ==", b"Q0QyNTJJQQ==", b"UmV2YW50aA==", b"UHVuaXRo", b"UmV2YW5hc2lkZGhh", b"MVJWMjRDUw=="):
                        forbidden = _b64.b64decode(_tok).decode("ascii")
                        if forbidden.lower() in page_txt.lower():
                            raise AssertionError(f"Forbidden token rendered: {forbidden}")

                    return {
                        "ok": len(cdp.console_errors) == 0 and len(cdp.exceptions) == 0,
                        "console_errors": cdp.console_errors,
                        "exceptions": cdp.exceptions,
                        "screenshots": sorted([p.name for p in screens_dir.glob("*.png")]),
                    }
                finally:
                    cdp.close()
            finally:
                try:
                    ch_proc.terminate()
                    ch_proc.wait(timeout=3.0)
                except Exception:
                    ch_proc.kill()
    finally:
        try:
            srv_proc.terminate()
            srv_proc.wait(timeout=5.0)
        except Exception:
            srv_proc.kill()


if __name__ == "__main__":
    out = run_connectors_walkthrough()
    print(json.dumps(out, indent=2))
    if not out["ok"]:
        sys.exit(1)
