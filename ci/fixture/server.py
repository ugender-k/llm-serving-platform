#!/usr/bin/env python3
"""Disposable kind test double. Never serves model answers."""
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# The disposable CI pod has a 128 MiB memory limit.
if os.getenv("FIXTURE_SCENARIO") == "startup-failure":
    raise SystemExit(42)
if os.getenv("FIXTURE_SCENARIO") == "oom":
    pressure = bytearray(180 * 1024 * 1024)
    raise SystemExit("Expected the container memory limit to terminate the process")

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
        if self.path == "/metrics":
            # Synthetic monotonic counters isolate the PromQL decision from model speed.
            ticks = int(time.monotonic())
            scenario = os.getenv("FIXTURE_SCENARIO")
            latency = 90 if scenario == "slow" else 1
            errors = ticks if scenario == "errors" else 0
            self.wfile.write((
                f'vllm:e2e_request_latency_seconds_count {ticks}\n'
                f'vllm:e2e_request_latency_seconds_sum {ticks * latency}\n'
                f'vllm:request_success_total{{finished_reason="error"}} {errors}\n'
            ).encode())


threading.Thread(target=load, daemon=True).start()
ThreadingHTTPServer(("0.0.0.0",8000), Handler).serve_forever()
