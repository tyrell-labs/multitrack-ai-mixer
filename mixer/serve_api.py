"""Local serve API for the mixer UI (supports R-028 / R-042 / R-043).

Serves the static UI in mixer/ui/ plus a tiny JSON API, on
127.0.0.1 only. Stdlib only (http.server + json/pathlib), no
external URLs, no CORS headers (nothing is CORS-open).

Rendering is NOT done here: POST /api/render returns 501. The
browser renders client-side via Web Audio (mixer/ui/audio.js);
offline renders go via the CLI: mixer run.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

HOST = "127.0.0.1"
DEFAULT_PORT = 8077
UI_PREFIX = "/mixer/ui/"
UI_DIR = Path(__file__).resolve().parent / "ui"
_UI_ROOT = UI_DIR.resolve()
_CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json",
}


class _Handler(BaseHTTPRequestHandler):
    server_version = "MixerUI/1.0"

    def log_message(self, format, *args):  # silence default stderr logging
        pass

    def _send(self, status, body, content_type):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, obj):
        self._send(status, json.dumps(obj, separators=(",", ":")),
                   "application/json")

    def _not_found(self):
        self._json(404, {"detail": "not found"})

    def _serve_file(self, path):
        ctype = _CONTENT_TYPES.get(path.suffix.lower())
        if ctype is None or not path.is_file():
            return self._not_found()
        self._send(200, path.read_bytes(), ctype)

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path == "/":
            return self._serve_file(_UI_ROOT / "index.html")
        if path == "/api/health":
            return self._json(200, {"status": "ok"})
        if path.startswith(UI_PREFIX):
            target = (_UI_ROOT / path[len(UI_PREFIX):]).resolve()
            try:
                target.relative_to(_UI_ROOT)
            except ValueError:  # path escapes mixer/ui/
                return self._not_found()
            return self._serve_file(target)
        return self._not_found()

    def do_POST(self):
        path = unquote(urlparse(self.path).path)
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)  # drain; body intentionally unused
        if path == "/api/render":
            return self._json(501, {"detail": "render goes via CLI: mixer run"})
        return self._not_found()


def start_server(port=DEFAULT_PORT):
    """Create (but do not start) the HTTP server on 127.0.0.1:port."""
    return HTTPServer((HOST, port), _Handler)


def serve_in_background(port=0):
    """Start the server in a daemon thread; return (server, actual_port)."""
    server = start_server(port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, server.server_address[1]
