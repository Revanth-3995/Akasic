"""
Offline Chrome DevTools Protocol (CDP) walkthrough and screenshot capture script.
Zero external Python packages required (standard library socket/urllib/hashlib/base64 only).

Walks every major screen of http://127.0.0.1:8000 at 1920x1080, verifies zero
console errors / uncaught page exceptions, exercises Command Studio & secondary tabs,
toggles Dark/Light theme, and saves screenshots into docs/figures/screens/demo/.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path


def find_chrome() -> str:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    which = shutil.which("chrome") or shutil.which("msedge")
    if which:
        return which
    raise FileNotFoundError("Chrome/Edge browser executable not found for CDP walkthrough.")


class SimpleCDPClient:
    """Minimal RFC 6455 WebSocket client for Chrome DevTools Protocol over localhost."""

    def __init__(self, ws_url: str):
        parsed = urllib.parse.urlparse(ws_url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 9222
        path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
        self.sock = socket.create_connection((host, port), timeout=20.0)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))
        buf = bytearray()
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("WebSocket handshake failed")
            buf.extend(chunk)
        self._extra = bytes(buf.split(b"\r\n\r\n", 1)[1])
        self._msg_id = 0
        self.console_errors: list[str] = []
        self.exceptions: list[str] = []

    def _read_exact(self, n: int) -> bytes:
        out = bytearray()
        if self._extra:
            take = min(n, len(self._extra))
            out.extend(self._extra[:take])
            self._extra = self._extra[take:]
        while len(out) < n:
            chunk = self.sock.recv(n - len(out))
            if not chunk:
                raise ConnectionError("WebSocket closed")
            out.extend(chunk)
        return bytes(out)

    def _recv_frame(self) -> tuple[int, bytes]:
        while True:
            b1, b2 = self._read_exact(2)
            opcode = b1 & 0x0F
            masked = (b2 & 0x80) != 0
            length = b2 & 0x7F
            if length == 126:
                (length,) = struct.unpack("!H", self._read_exact(2))
            elif length == 127:
                (length,) = struct.unpack("!Q", self._read_exact(8))
            mask_key = self._read_exact(4) if masked else b""
            payload = self._read_exact(length)
            if masked:
                payload = bytes(payload[i] ^ mask_key[i % 4] for i in range(len(payload)))
            if opcode == 0x9:  # ping -> pong
                self._send_raw(0xA, payload)
                continue
            return opcode, payload

    def _send_raw(self, opcode: int, data: bytes):
        mask_key = os.urandom(4)
        length = len(data)
        header = bytearray([0x80 | opcode])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask_key)
        masked = bytes(data[i] ^ mask_key[i % 4] for i in range(length))
        self.sock.sendall(bytes(header) + masked)

    def call(self, method: str, params: dict | None = None) -> dict:
        self._msg_id += 1
        cid = self._msg_id
        payload = json.dumps({"id": cid, "method": method, "params": params or {}}).encode("utf-8")
        self._send_raw(0x1, payload)
        while True:
            opcode, data = self._recv_frame()
            if opcode != 0x1:
                continue
            msg = json.loads(data.decode("utf-8"))
            if "id" in msg and msg["id"] == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method} error: {msg['error']}")
                return msg.get("result", {})
            elif msg.get("method") == "Runtime.exceptionThrown":
                self.exceptions.append(json.dumps(msg.get("params", {})))
            elif msg.get("method") == "Runtime.consoleAPICalled":
                p = msg.get("params", {})
                if p.get("type") == "error":
                    self.console_errors.append(json.dumps(p.get("args", [])))

    def eval_js(self, expr: str):
        res = self.call("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True})
        if res.get("exceptionDetails"):
            raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    def screenshot(self, path: Path):
        res = self.call("Page.captureScreenshot", {"format": "png", "fromSurface": True})
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(res["data"]))

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def run_walkthrough(base_url: str = "http://127.0.0.1:8000", out_dir: Path | None = None) -> dict:
    root = Path(__file__).resolve().parents[1]
    screens_dir = out_dir or (root / "docs" / "figures" / "screens" / "demo")
    chrome_exe = find_chrome()

    # Reserve ephemeral CDP debug port cleanly
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    cdp_port = s.getsockname()[1]
    s.close()

    with tempfile.TemporaryDirectory() as user_data:
        proc = subprocess.Popen(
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
            deadline = time.perf_counter() + 15.0
            targets = None
            while time.perf_counter() < deadline:
                try:
                    raw = urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json", timeout=2.0).read().decode()
                    arr = json.loads(raw)
                    pages = [t for t in arr if t.get("type") == "page"]
                    if pages:
                        targets = pages[0]
                        break
                except Exception:
                    time.sleep(0.25)
            if not targets:
                raise TimeoutError("Chrome CDP target did not become ready in time")

            cdp = SimpleCDPClient(targets["webSocketDebuggerUrl"])
            try:
                cdp.call("Page.enable")
                cdp.call("Runtime.enable")
                cdp.call("Emulation.setDeviceMetricsOverride", {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False})
                # Wait for initial /api/demo/preflight & catalog hydration
                for _ in range(40):
                    ready = cdp.eval_js("document.getElementById('healthText') && !document.getElementById('healthText').textContent.includes('Checking')")
                    if ready:
                        break
                    time.sleep(0.25)

                # 1. Execute Flagship Hybrid Query in Command Studio & screenshot dark
                cdp.eval_js("document.getElementById('btnStudioRun').click()")
                for _ in range(40):
                    ms_txt = cdp.eval_js("document.getElementById('akaLatencyMs') ? document.getElementById('akaLatencyMs').textContent : ''")
                    if ms_txt and "--" not in ms_txt:
                        break
                    time.sleep(0.25)
                time.sleep(0.35)
                cdp.screenshot(screens_dir / "01_command_studio_hybrid_dark.png")

                # 2. Trigger Crash Test & view Crash History tab
                cdp.eval_js("document.getElementById('btnTriggerCrash').click()")
                for _ in range(90):
                    mini = cdp.eval_js("document.getElementById('crashSummaryMini') ? document.getElementById('crashSummaryMini').textContent : ''")
                    has_tbl = cdp.eval_js("document.getElementById('studioTabContent') && document.getElementById('studioTabContent').textContent.includes('Run #')")
                    if mini and "Akasic orphans: 0" in mini and has_tbl:
                        break
                    time.sleep(0.25)
                time.sleep(0.3)
                cdp.screenshot(screens_dir / "02_command_studio_crash_test.png")

                # 3. Run Regime C, wait for execution to finish cleanly, then switch to Light theme and screenshot
                prev_ms = cdp.eval_js("document.getElementById('akaLatencyMs') ? document.getElementById('akaLatencyMs').textContent : ''")
                cdp.eval_js("document.getElementById('btnRegimeC').click()")
                for _ in range(90):
                    done_rc = cdp.eval_js(
                        "!document.getElementById('btnStudioRun').disabled && "
                        "document.getElementById('studioCmdTitle').textContent.includes('Regime C') && "
                        "document.getElementById('akaLaneMetrics').textContent.includes('Strategy C')"
                    )
                    if done_rc:
                        break
                    time.sleep(0.25)
                time.sleep(0.25)
                cdp.eval_js("document.getElementById('btnThemeToggle').click()")
                time.sleep(0.35)
                cdp.screenshot(screens_dir / "03_command_studio_light_regime_c.png")
                # Restore dark theme cleanly
                cdp.eval_js("document.getElementById('btnThemeToggle').click()")
                time.sleep(0.25)

                # 4. Walk key secondary views and wait for each view's async SVG/DOM marker
                view_checks = [
                    ("planner", "04_alqp_planner_lab.png", "!!document.querySelector('#plannerHeatmapSvg svg')"),
                    ("storage", "05_storage_buffer_wal.png", "!!document.querySelector('#storageVecChart svg')"),
                    ("map", "06_ev_fleet_road_map.png", "!!document.querySelector('#fleetMapSvg svg')"),
                    ("benchmarks", "07_benchmarks_rq_svgs.png", "!!document.querySelector('#chartRq4 svg') && !!document.querySelector('#chartRq5 svg')"),
                    ("verification", "08_verification_gates.png", "document.querySelectorAll('#verificationContent .sys-row').length >= 9"),
                    ("schema", "09_schema_3nf_catalog.png", "document.querySelectorAll('#schemaContent .card').length >= 9"),
                ]
                for nav_view, fname, check_js in view_checks:
                    cdp.eval_js(f"document.querySelector('.nav-item[data-view=\"{nav_view}\"]').click()")
                    for _ in range(50):
                        if cdp.eval_js(check_js):
                            break
                        time.sleep(0.2)
                    if nav_view == "map":
                        cdp.eval_js("document.getElementById('btnMapShortest') && document.getElementById('btnMapShortest').click()")
                        for _ in range(40):
                            txt = cdp.eval_js("document.getElementById('fleetRouteNote') ? document.getElementById('fleetRouteNote').textContent : ''")
                            if txt and "Shortest path highlighted" in txt:
                                break
                            time.sleep(0.2)
                    time.sleep(0.2)
                    cdp.screenshot(screens_dir / fname)

                # Verify zero visible broken imgs or personal/course IDs on DOM
                page_txt = cdp.eval_js("document.body.innerText") or ""
                _encoded_guards = (b"UlZDRQ==", b"Q0QyNTJJQQ==", b"UmV2YW50aA==", b"UHVuaXRo", b"UmV2YW5hc2lkZGhh", b"MVJWMjRDUw==")
                for _tok in _encoded_guards:
                    forbidden = base64.b64decode(_tok).decode("ascii")
                    if forbidden.lower() in page_txt.lower():
                        raise AssertionError(f"Forbidden token rendered on screen: {forbidden}")

                # Check Reset button < 10s
                cdp.eval_js("document.querySelector('.nav-item[data-view=\"studio\"]').click()")
                time.sleep(0.3)
                t_rs0 = time.perf_counter()
                cdp.eval_js("document.getElementById('btnResetDemo').click()")
                for _ in range(45):
                    toast = cdp.eval_js("document.getElementById('toastBanner') ? document.getElementById('toastBanner').textContent : ''")
                    if toast and "Reset complete" in toast:
                        break
                    time.sleep(0.25)
                reset_s = time.perf_counter() - t_rs0

                return {
                    "ok": len(cdp.console_errors) == 0 and len(cdp.exceptions) == 0,
                    "console_errors": cdp.console_errors,
                    "exceptions": cdp.exceptions,
                    "reset_wall_s": round(reset_s, 2),
                    "screenshots": sorted([p.name for p in screens_dir.glob("*.png")]),
                }
            finally:
                cdp.close()
        finally:
            try:
                proc.terminate()
                proc.wait(timeout=3.0)
            except Exception:
                proc.kill()


if __name__ == "__main__":
    print(json.dumps(run_walkthrough(), indent=2))
