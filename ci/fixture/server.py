#!/usr/bin/env python3
"""Disposable kind test double. Never serves model answers."""
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

busy_until = 0


def load():
    while True:
        if time.monotonic() >= busy_until:
            time.sleep(.1)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        global busy_until
        if self.path == "/load":
            busy_until = time.monotonic() + 90
        elif self.path == "/metrics":
            if os.getenv("FIXTURE_FAIL") == "yes":
                self.send_error(503)
                return
        elif self.path != "/health":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.end_headers()
        self.wfile.write(b"fixture_ready 1\n")


threading.Thread(target=load, daemon=True).start()
ThreadingHTTPServer(("0.0.0.0",8000), Handler).serve_forever()
