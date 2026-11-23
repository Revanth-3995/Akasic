import subprocess
import tempfile
import time
import json
import urllib.request
import socket
import base64
import os
import sys

PORT = 9334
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

    def send_cdp(cmd_id, method, params=None):
        msg = json.dumps({"id": cmd_id, "method": method, "params": params or {}})
        payload = msg.encode("utf-8")
        mask_key = os.urandom(4)
        masked_payload = bytearray(len(payload))
        for i in range(len(payload)):
            masked_payload[i] = payload[i] ^ mask_key[i % 4]
        frame = bytearray([0x81, 0x80 | len(payload)])
        frame.extend(mask_key)
        frame.extend(masked_payload)
        s.sendall(frame)

    def read_cdp():
        s.settimeout(2.0)
        try:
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
            return json.loads(data.decode("utf-8"))
        except socket.timeout:
            return None

    send_cdp(1, "Runtime.enable")
    send_cdp(2, "Log.enable")

    # Read events for 2 seconds to capture any exceptions
    start = time.time()
    events = []
    while time.time() - start < 2.0:
        msg = read_cdp()
        if msg:
            events.append(msg)
            if "exceptionDetails" in msg.get("params", {}):
                print("EXCEPTION FOUND:", msg["params"]["exceptionDetails"])
            if msg.get("method") == "Runtime.exceptionThrown":
                print("RUNTIME EXCEPTION THROWN:", msg["params"])

    print(f"Captured {len(events)} events.")
    for ev in events:
        if ev.get("method") in ("Runtime.consoleAPICalled", "Runtime.exceptionThrown", "Log.entryAdded"):
            print("EVENT:", ev)

finally:
    proc.kill()
