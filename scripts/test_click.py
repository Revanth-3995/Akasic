import subprocess
import tempfile
import time
import json
import urllib.request
import socket
import base64
import os

PORT = 9333
CHROME_BIN = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
tmp_dir = tempfile.mkdtemp()

# 1. Start Chrome with remote debugging on PORT 9333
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
    # 2. Get webSocketDebuggerUrl from http://127.0.0.1:9333/json/list
    res = urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list").read()
    targets = json.loads(res.decode("utf-8"))
    print("Found targets:", len(targets))
    target = None
    for t in targets:
        if "127.0.0.1:8000" in t.get("url", ""):
            target = t
            break
    if not target:
        target = targets[0]
    ws_url = target["webSocketDebuggerUrl"]
    print("WS URL:", ws_url)

    # 3. Connect raw TCP socket and perform WebSocket handshake
    # ws://127.0.0.1:9333/devtools/page/...
    parts = ws_url.replace("ws://", "").split("/")
    host_port = parts[0].split(":")
    host = host_port[0]
    port = int(host_port[1])
    path = "/" + "/".join(parts[1:])

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((host, port))

    # Handshake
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

    # Read handshake response
    resp = s.recv(4096).decode("utf-8")
    if "101" not in resp:
        print("Handshake failed:", resp)
        sys.exit(1)
    print("WebSocket Connected!")

    def send_cdp(cmd_id, method, params=None):
        msg = json.dumps({"id": cmd_id, "method": method, "params": params or {}})
        payload = msg.encode("utf-8")
        # Format unmasked/masked frame (client must mask according to RFC 6455)
        mask_key = os.urandom(4)
        masked_payload = bytearray(len(payload))
        for i in range(len(payload)):
            masked_payload[i] = payload[i] ^ mask_key[i % 4]

        frame = bytearray()
        frame.append(0x81) # FIN + text opcode
        length = len(payload)
        if length <= 125:
            frame.append(0x80 | length) # Masked + len
        elif length <= 65535:
            frame.append(0x80 | 126)
            frame.extend(length.to_bytes(2, "big"))
        else:
            frame.append(0x80 | 127)
            frame.extend(length.to_bytes(8, "big"))
        frame.extend(mask_key)
        frame.extend(masked_payload)
        s.sendall(frame)

    def read_cdp():
        # Read header
        head = s.recv(2)
        if not head:
            return None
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
        return json.loads(data.decode("utf-8"))

    # Enable console
    send_cdp(1, "Console.enable")
    send_cdp(2, "Runtime.enable")

    # Evaluate JS to see initial state
    send_cdp(3, "Runtime.evaluate", {
        "expression": "JSON.stringify({ activeTab: state.activeTab, activePane: document.querySelector('.tab-pane.active')?.id })"
    })

    while True:
        msg = read_cdp()
        if not msg: break
        if msg.get("id") == 3:
            print("Initial state in browser:", msg["result"]["result"]["value"])
            break

    # Now simulate click on Overview tab
    send_cdp(4, "Runtime.evaluate", {
        "expression": "document.querySelectorAll('.nav-item')[1].click()"
    })
    read_cdp()

    time.sleep(0.5)

    # Check state after click
    send_cdp(5, "Runtime.evaluate", {
        "expression": "JSON.stringify({ activeTab: state.activeTab, activePane: document.querySelector('.tab-pane.active')?.id, hash: window.location.hash })"
    })
    while True:
        msg = read_cdp()
        if not msg: break
        if msg.get("id") == 5:
            print("State after clicking Overview nav item:", msg["result"]["result"]["value"])
            break

    # Now simulate scene change: Next Scene button
    send_cdp(6, "Runtime.evaluate", {
        "expression": "document.getElementById('btnNextScene').click()"
    })
    read_cdp()

    time.sleep(0.5)

    # Check state after Next Scene
    send_cdp(7, "Runtime.evaluate", {
        "expression": "JSON.stringify({ activeScene: state.activeDemoScene, visibleScene: Array.from(document.querySelectorAll('.demo-scene')).find(el => el.style.display !== 'none')?.id })"
    })
    while True:
        msg = read_cdp()
        if not msg: break
        if msg.get("id") == 7:
            print("State after clicking Next Scene:", msg["result"]["result"]["value"])
            break

finally:
    proc.kill()
