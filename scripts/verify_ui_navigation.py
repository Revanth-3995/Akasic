import subprocess
import tempfile
import time
import json
import urllib.request
import socket
import base64
import os
import sys

PORT = 9335
CHROME_BIN = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
tmp_dir = tempfile.mkdtemp()

proc = subprocess.Popen([
    CHROME_BIN,
    "--headless=new",
    "--disable-gpu",
    f"--remote-debugging-port={PORT}",
    f"--user-data-dir={tmp_dir}",
    "http://127.0.0.1:8000/"
])

time.sleep(2)

try:
    res = urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list").read()
    targets = json.loads(res.decode("utf-8"))
    target = None
    for t in targets:
        if "127.0.0.1:8000" in t.get("url", ""):
            target = t
            break
    if not target:
        target = targets[0]
    ws_url = target["webSocketDebuggerUrl"]

    parts = ws_url.replace("ws://", "").split("/")
    host_port = parts[0].split(":")
    host = host_port[0]
    port = int(host_port[1])
    path = "/" + "/".join(parts[1:])

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((host, port))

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
    resp = s.recv(4096).decode("utf-8")
    if "101" not in resp:
        print("Handshake failed:", resp)
        sys.exit(1)

    cmd_seq = 0
    def send_cdp(method, params=None):
        global cmd_seq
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
        s.settimeout(5.0)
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

    def eval_js(expression):
        cid = send_cdp("Runtime.evaluate", {"expression": expression, "returnByValue": True})
        msg = read_cdp(cid)
        return msg.get("result", {}).get("result", {}).get("value")

    print("\n--- TEST 1: Initial Page State ---")
    state = eval_js("JSON.stringify({ activeTab: state.activeTab, activeScene: state.activeDemoScene, visibleTab: Array.from(document.querySelectorAll('.tab-pane')).find(p => p.style.display !== 'none')?.id, visibleScene: Array.from(document.querySelectorAll('.demo-scene')).find(s => s.style.display !== 'none')?.id })")
    print("Initial State:", state)

    print("\n--- TEST 2: Tab Switching (Testing all 9 tabs) ---")
    tabs = [
        ("demo", "tab-demo"),
        ("overview", "tab-overview"),
        ("query-console", "tab-query-console"),
        ("planner-lab", "tab-planner-lab"),
        ("storage-lab", "tab-storage-lab"),
        ("fleet-map", "tab-fleet-map"),
        ("benchmarks", "tab-benchmarks"),
        ("verification", "tab-verification"),
        ("schema", "tab-schema"),
    ]

    for tab_id, expected_pane in tabs:
        # Click the nav item for this tab
        eval_js(f"document.querySelector('.nav-item[data-tab=\"{tab_id}\"]').click()")
        time.sleep(0.1)
        res = json.loads(eval_js("JSON.stringify({ activeTab: state.activeTab, hash: window.location.hash, visiblePane: Array.from(document.querySelectorAll('.tab-pane')).find(p => p.style.display !== 'none')?.id })"))
        assert res["activeTab"] == tab_id, f"Failed for tab {tab_id}: got {res['activeTab']}"
        assert res["visiblePane"] == expected_pane, f"Visible pane mismatch for {tab_id}: got {res['visiblePane']}"
        print(f"✓ Tab '{tab_id}' -> visible pane: {res['visiblePane']} (hash: {res['hash']})")

    print("\n--- TEST 3: Demo Studio Scene Navigation (1 through 9) ---")
    # Return to demo tab
    eval_js("document.querySelector('.nav-item[data-tab=\"demo\"]').click()")
    time.sleep(0.1)

    for target_scene in range(1, 10):
        # Click via dropdown select change
        eval_js(f"changeDemoScene({target_scene})")
        time.sleep(0.05)
        res = json.loads(eval_js("JSON.stringify({ activeScene: state.activeDemoScene, visibleScene: Array.from(document.querySelectorAll('.demo-scene')).find(s => s.style.display !== 'none')?.id, selectVal: document.getElementById('demoSceneSelect').value, indicator: document.getElementById('sceneStepIndicator').textContent })"))
        assert res["activeScene"] == target_scene, f"Scene state mismatch: {res}"
        assert res["visibleScene"] == f"sceneContainer-{target_scene}", f"Visible container mismatch: {res}"
        print(f"✓ Scene {target_scene} -> visible container: {res['visibleScene']} (indicator: {res['indicator']})")

    print("\n--- TEST 4: Next and Prev Buttons ---")
    # Click Prev from 1 -> should wrap to 9
    eval_js("changeDemoScene(1)")
    eval_js("document.getElementById('btnPrevScene').click()")
    time.sleep(0.05)
    s_prev = eval_js("state.activeDemoScene")
    print(f"✓ Prev from Scene 1 wrapped to Scene: {s_prev}")
    assert s_prev == 9

    # Click Next from 9 -> should wrap to 1
    eval_js("document.getElementById('btnNextScene').click()")
    time.sleep(0.05)
    s_next = eval_js("state.activeDemoScene")
    print(f"✓ Next from Scene 9 wrapped to Scene: {s_next}")
    assert s_next == 1

    print("\nALL VERIFICATIONS PASSED GREEN! Tab navigation and scene switching work cleanly.")

finally:
    proc.kill()
