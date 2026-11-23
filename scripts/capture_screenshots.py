import subprocess
import tempfile
import time
import json
import urllib.request
import socket
import base64
import os
import sys

def capture_all(output_dir="docs/figures/screens/before2"):
    os.makedirs(output_dir, exist_ok=True)
    PORT = 9336
    CHROME_BIN = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    tmp_dir = tempfile.mkdtemp()

    proc = subprocess.Popen([
        CHROME_BIN,
        "--headless=new",
        "--disable-gpu",
        f"--remote-debugging-port={PORT}",
        f"--user-data-dir={tmp_dir}",
        "--window-size=1600,1000",
        "http://127.0.0.1:8000/"
    ])

    time.sleep(2.5)

    try:
        res = urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list").read()
        targets = json.loads(res.decode("utf-8"))
        target = targets[0]
        ws_url = target["webSocketDebuggerUrl"]

        parts = ws_url.replace("ws://", "").split("/")
        host, port = parts[0].split(":")
        path = "/" + "/".join(parts[1:])

        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.connect((host, int(port)))

        key = base64.b64encode(os.urandom(16)).decode("utf-8")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        s.sendall(req.encode("utf-8"))
        s.recv(4096)

        cmd_seq = 0
        def send_cdp(method, params=None):
            nonlocal cmd_seq
            cmd_seq += 1
            msg = json.dumps({"id": cmd_seq, "method": method, "params": params or {}})
            payload = msg.encode("utf-8")
            mask_key = os.urandom(4)
            masked_payload = bytearray(len(payload))
            for i in range(len(payload)):
                masked_payload[i] = payload[i] ^ mask_key[i % 4]

            length = len(payload)
            frame = bytearray()
            frame.append(0x81)
            if length <= 125:
                frame.append(0x80 | length)
            elif length <= 65535:
                frame.append(0x80 | 126)
                frame.extend(length.to_bytes(2, "big"))
            else:
                frame.append(0x80 | 127)
                frame.extend(length.to_bytes(8, "big"))
            frame.extend(mask_key)
            frame.extend(masked_payload)
            s.sendall(frame)
            return cmd_seq

        def read_cdp(expected_id=None):
            s.settimeout(8.0)
            while True:
                head = s.recv(2)
                if not head: return None
                masked = (head[1] & 0x80) != 0
                length = head[1] & 0x7F
                if length == 126:
                    length = int.from_bytes(s.recv(2), "big")
                elif length == 127:
                    length = int.from_bytes(s.recv(8), "big")
                mask = s.recv(4) if masked else None
                data = bytearray()
                while len(data) < length:
                    chunk = s.recv(length - len(data))
                    if not chunk: break
                    data.extend(chunk)
                if masked:
                    for i in range(len(data)):
                        data[i] ^= mask[i % 4]
                msg = json.loads(data.decode("utf-8"))
                if expected_id is None or msg.get("id") == expected_id:
                    return msg

        send_cdp("Runtime.enable")
        read_cdp(1)
        send_cdp("Page.enable")
        read_cdp(2)

        def eval_js(expression):
            cid = send_cdp("Runtime.evaluate", {"expression": expression, "returnByValue": True})
            msg = read_cdp(cid)
            return msg.get("result", {}).get("result", {}).get("value")

        def take_screenshot(filename):
            time.sleep(0.3)
            cid = send_cdp("Page.captureScreenshot", {"format": "png"})
            msg = read_cdp(cid)
            b64_data = msg.get("result", {}).get("data", "")
            if b64_data:
                filepath = os.path.join(output_dir, filename)
                with open(filepath, "wb") as f:
                    f.write(base64.b64decode(b64_data))
                print(f"Saved: {filepath}")

        # Capture Scenes 1 through 9
        eval_js("switchTab('demo', true)")
        for s_idx in range(1, 10):
            eval_js(f"changeDemoScene({s_idx})")
            take_screenshot(f"scene_{s_idx}.png")

        # Capture Other Tabs
        tabs = [
            ("overview", "tab_overview.png"),
            ("query-console", "tab_query_console.png"),
            ("planner-lab", "tab_planner_lab.png"),
            ("storage-lab", "tab_storage_lab.png"),
            ("fleet-map", "tab_fleet_map.png"),
            ("benchmarks", "tab_benchmarks.png"),
            ("verification", "tab_verification.png"),
            ("schema", "tab_schema.png"),
        ]

        for tab_id, filename in tabs:
            eval_js(f"switchTab('{tab_id}', true)")
            take_screenshot(filename)

        print("All screenshots taken successfully!")

    finally:
        proc.kill()

if __name__ == "__main__":
    target_dir = sys.argv[1] if len(sys.argv) > 1 else "docs/figures/screens/before2"
    capture_all(target_dir)
