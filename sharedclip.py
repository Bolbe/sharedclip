#!/usr/bin/env python3
"""Handmade shared clipboard.

  sharedclip.py daemon   run the daemon (keeps the clipboard text in memory)
  sharedclip.py push     F5: system clipboard -> local daemon memory
  sharedclip.py pull     F6: remote daemon memory -> system clipboard
"""
import configparser
import json
import os
import shutil
import socketserver
import subprocess
import sys
import threading

CONFIG_PATH = os.environ.get(
    "SHAREDCLIP_CONFIG",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "sharedclip.ini"),
)
MAX_SIZE = 50 * 1024 * 1024
TIMEOUT = 5


def load_config():
    cp = configparser.ConfigParser()
    if not cp.read(CONFIG_PATH):
        sys.exit(f"Config file not found: {CONFIG_PATH}")
    s = cp["sharedclip"]
    return {
        "remote_host": s.get("remote_host", "").strip(),
        "port": s.getint("port", 5599),
        "listen_host": s.get("listen_host", "0.0.0.0"),
        "token": s.get("token", ""),
    }


# ---------- clipboard backends ----------

def is_wayland():
    return bool(os.environ.get("WAYLAND_DISPLAY")) or \
        os.environ.get("XDG_SESSION_TYPE") == "wayland"


def clipboard_get():
    if is_wayland():
        cmd = ["wl-paste", "--no-newline"]
    elif shutil.which("xclip"):
        cmd = ["xclip", "-selection", "clipboard", "-o"]
    else:
        cmd = ["xsel", "--clipboard", "--output"]
    r = subprocess.run(cmd, capture_output=True, timeout=TIMEOUT)
    return r.stdout if r.returncode == 0 else b""


def clipboard_set(data):
    if is_wayland():
        cmd = ["wl-copy"]
    elif shutil.which("xclip"):
        cmd = ["xclip", "-selection", "clipboard", "-i"]
    else:
        cmd = ["xsel", "--clipboard", "--input"]
    # The tool stays alive in background to serve the selection, so don't
    # wait on its output pipes.
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    p.stdin.write(data)
    p.stdin.close()


def notify(msg):
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-t", "1500", "SharedClip", msg])


# ---------- protocol: JSON header line, then raw payload ----------

def send_msg(sock, header, payload=b""):
    header = dict(header, size=len(payload))
    sock.sendall(json.dumps(header).encode() + b"\n" + payload)


def recv_msg(sock):
    f = sock.makefile("rb")
    header = json.loads(f.readline(65536))
    size = int(header.get("size", 0))
    if size > MAX_SIZE:
        raise ValueError("payload too large")
    payload = f.read(size) if size else b""
    return header, payload


# ---------- daemon ----------

def run_daemon(cfg):
    state = {"data": b""}
    lock = threading.Lock()

    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            self.request.settimeout(TIMEOUT)
            try:
                header, payload = recv_msg(self.request)
            except Exception:
                return
            if header.get("token", "") != cfg["token"]:
                send_msg(self.request, {"ok": False, "error": "bad token"})
                return
            if header.get("cmd") == "set":
                with lock:
                    state["data"] = payload
                send_msg(self.request, {"ok": True})
                print(f"Data set : {payload}")
            elif header.get("cmd") == "get":
                with lock:
                    data = state["data"]
                send_msg(self.request, {"ok": True}, data)
                print(f"Data fetched: {data}")

    class Server(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True

    with Server((cfg["listen_host"], cfg["port"]), Handler) as srv:
        print(f"sharedclip daemon listening on {cfg['listen_host']}:{cfg['port']}",
              flush=True)
        srv.serve_forever()


# ---------- client ----------

def request(host, cfg, cmd, payload=b""):
    import socket
    with socket.create_connection((host, cfg["port"]), timeout=TIMEOUT) as s:
        send_msg(s, {"cmd": cmd, "token": cfg["token"]}, payload)
        header, data = recv_msg(s)
    if not header.get("ok"):
        raise RuntimeError(header.get("error", "request failed"))
    return data


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("daemon", "push", "pull"):
        sys.exit(__doc__)
    cmd = sys.argv[1]
    cfg = load_config()
    if cmd == "daemon":
        run_daemon(cfg)
        return
    try:
        if cmd == "push":
            data = clipboard_get()
            request("127.0.0.1", cfg, "set", data)
            notify(f"Copied {len(data)} bytes to daemon")
        else:
            if not cfg["remote_host"]:
                raise RuntimeError("remote_host not set in config")
            data = request(cfg["remote_host"], cfg, "get")
            clipboard_set(data)
            notify(f"Fetched {len(data)} bytes from {cfg['remote_host']}")
    except Exception as e:
        notify(f"Error: {e}")
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
