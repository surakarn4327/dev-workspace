"""USB bridge for esp-midi.

Serves the same control page as the ESP32 (taken from firmware/index_html.h) on
http://localhost:<port> and forwards /api/<name>?k=v to the ESP32 as "!<name> k=v"
over USB serial. The ESP32 answers each command with one "@<json>" line; every other
line it prints is a log line, kept here and returned with /api/status.

The serial port is opened with DTR/RTS low so the ESP32 is not reset.
"""

import argparse
import collections
import json
import queue
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlparse

import serial

INDEX_H = Path(__file__).resolve().parent.parent / "firmware" / "index_html.h"
REPLY_TIMEOUT_S = 2.0
SAFE_ARG = re.compile(r"[\w.-]+")


def load_page() -> bytes:
    text = INDEX_H.read_text(encoding="utf-8")
    match = re.search(r'R"HTML\((.*)\)HTML"', text, re.S)
    if not match:
        raise RuntimeError(f"page not found in {INDEX_H}")
    return match.group(1).encode("utf-8")


class Esp:
    def __init__(self, port: str):
        self.ser = serial.Serial()
        self.ser.port = port
        self.ser.baudrate = 115200
        self.ser.timeout = 0.1
        self.ser.dtr = False
        self.ser.rts = False
        self.ser.open()
        self.replies: queue.Queue[str] = queue.Queue()
        self.log: collections.deque[str] = collections.deque(maxlen=60)
        self.lock = threading.Lock()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        buf = b""
        while True:
            buf += self.ser.read(256)
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                line = raw.decode("utf-8", "replace").rstrip("\r")
                if line.startswith("@"):
                    self.replies.put(line[1:])
                elif line and not line.startswith("  seen:"):  # scan dump is too noisy for the page
                    self.log.append(time.strftime("%H:%M:%S ") + line)

    def call(self, name: str, args: dict[str, str]) -> dict | None:
        cmd = "!" + name + "".join(f" {k}={v}" for k, v in args.items() if SAFE_ARG.fullmatch(k + v))
        with self.lock:
            while not self.replies.empty():  # drop late replies from a timed-out call
                self.replies.get_nowait()
            self.ser.write((cmd + "\n").encode())
            try:
                return json.loads(self.replies.get(timeout=REPLY_TIMEOUT_S))
            except (queue.Empty, json.JSONDecodeError):
                return None


def make_handler(esp: Esp):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _route(self) -> None:
            url = urlparse(self.path)
            if url.path == "/":
                return self._send(200, load_page(), "text/html; charset=utf-8")
            if not url.path.startswith("/api/"):
                return self._send(404, b"not found", "text/plain")
            name = url.path[len("/api/"):]
            reply = esp.call(name, dict(parse_qsl(url.query)))
            if reply is None:
                reply, code = {"ok": False, "error": "no reply from ESP32"}, 504
            else:
                code = 200 if reply.get("ok", True) else 409
            if name == "status" and code == 200:
                reply["log"] = list(esp.log)
            self._send(code, json.dumps(reply).encode("utf-8"), "application/json")

        do_GET = _route
        do_POST = _route

        def log_message(self, *args) -> None:  # the page polls status every second
            pass

    return Handler


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    # COM3 on this PC is the pc-controller ESP32 — never point the bridge at it.
    ap.add_argument("--com", default="COM4", help="esp-midi ESP32 serial port (default COM4)")
    ap.add_argument("--port", type=int, default=8000, help="HTTP port (default 8000)")
    args = ap.parse_args()

    esp = Esp(args.com)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(esp))
    print(f"esp-midi bridge: {args.com} -> http://localhost:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
