#!/usr/bin/env python3
"""Minimal demo application deployed by the `application` Ansible role.

Uses only the Python standard library so no packaging step is required.
Configuration comes from the environment file written by the role
(/etc/default/<app_name>).

Endpoints:
    GET /health   -> JSON health payload (used by the role's smoke test)
    GET /         -> JSON info payload (proxied by nginx)
"""

import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BIND = os.environ.get("APP_BIND", "127.0.0.1")
PORT = int(os.environ.get("APP_PORT", "8080"))
APP_ENV = os.environ.get("APP_ENV", "dev")
VERSION = os.environ.get("APP_VERSION", "0.0.0")
HOSTNAME = os.environ.get("APP_HOSTNAME", socket.gethostname())


class Handler(BaseHTTPRequestHandler):
    server_version = "ce-lab-app/" + VERSION

    def _respond(self, status, payload):
        body = json.dumps(payload, indent=2).encode() + b"\n"
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802 - name fixed by BaseHTTPRequestHandler
        if self.path == "/health":
            self._respond(
                200,
                {
                    "status": "healthy",
                    "host": HOSTNAME,
                    "version": VERSION,
                    "environment": APP_ENV,
                },
            )
        elif self.path == "/":
            self._respond(
                200,
                {
                    "application": "ce-lab-app",
                    "version": VERSION,
                    "environment": APP_ENV,
                    "host": HOSTNAME,
                    "message": "Configured with Ansible",
                },
            )
        else:
            self._respond(404, {"error": "not found", "path": self.path})

    def log_message(self, fmt, *args):
        # Keep the systemd journal readable: one line per request.
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    print(f"Starting ce-lab-app {VERSION} ({APP_ENV}) on {BIND}:{PORT}", flush=True)
    ThreadingHTTPServer((BIND, PORT), Handler).serve_forever()
