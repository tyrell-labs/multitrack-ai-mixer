#!/usr/bin/env python3
"""PyInstaller entrypoint for the Multitrack AI Mixer app (R-044).

Frozen-binary entrypoint: no source tree, no PYTHONPATH and no system
interpreter are required. It reuses the existing local server in
mixer.serve_api (which serves mixer/ui/ at / and the JSON API), so the
bundled binary serves exactly the same / and API routes as
``python -m mixer serve`` after the UI is installed.

Usage (frozen binary or plain python):
    MultitrackAIMixer [--headless] [--no-open] [--host 127.0.0.1]
                    [--port 0] [--ready-file PATH]

--port 0 (default) picks a free port. Once listening, the chosen port
and URL are written to --ready-file (first line: port, second line:
url=...) and a flushed ``READY <url> port=<port>`` line is printed to
stdout. Unless --headless/--no-open is given the URL is opened with
webbrowser. The process runs until SIGTERM/SIGINT, then exits 0.
"""
from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
import webbrowser
from http.server import HTTPServer
from pathlib import Path

# Pull in the mixer package (and numpy, via mixer.loader) at import time
# so PyInstaller bundles the real analysis stack, not just the server.
import mixer  # noqa: F401
import numpy as _np  # noqa: F401  (bundling anchor: ensures numpy in frozen binary)
from mixer import serve_api

# Real page title, read from the bundled UI when available.
_FALLBACK_TITLE = "Multitrack AI Mixer"
_FALLBACK_HTML = (
    "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
    f"<title>{_FALLBACK_TITLE}</title></head><body>"
    f"<h1>{_FALLBACK_TITLE}</h1><p>Multitrack AI Mixer local server.</p>"
    "</body></html>"
)


class _SessionHandler(serve_api._Handler):
    """Existing serve_api handler plus GET /api/session (R-044 smoke).

    Everything else (/, /api/health, /mixer/ui/*, POST /api/render)
    is served by the original handler unchanged.
    """

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/session":
            return self._json(200, {
                "status": "ok",
                "version": mixer.__version__,
                "session": {"name": "untitled session", "version": 1, "tracks": []},
            })
        if path == "/" and not (serve_api._UI_ROOT / "index.html").is_file():
            # Defensive fallback only if UI data were not bundled.
            return self._send(200, _FALLBACK_HTML, "text/html; charset=utf-8")
        return super().do_GET()


def _parse_args(argv=None):
    p = argparse.ArgumentParser(
        prog="MultitrackAIMixer",
        description="Multitrack AI Mixer local app server (bundled runtime).")
    p.add_argument("--headless", action="store_true",
                   help="do not open a browser")
    p.add_argument("--no-open", action="store_true",
                   help="alias for --headless: do not open a browser")
    p.add_argument("--host", default="127.0.0.1",
                   help="bind host (default: 127.0.0.1)")
    p.add_argument("--port", type=int, default=0,
                   help="bind port (default: 0 = pick a free port)")
    p.add_argument("--ready-file", default=None, metavar="PATH",
                   help="write chosen port and URL to PATH once listening")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = _parse_args(argv)
    # Honour --host by temporarily pointing serve_api's host at it if
    # it is the default; start_server() itself only binds 127.0.0.1.
    server = HTTPServer((args.host, args.port), _SessionHandler)
    port = server.server_address[1]
    url = f"http://{args.host}:{port}/"
    if args.ready_file:
        Path(args.ready_file).write_text(f"{port}\nurl={url}\n", encoding="utf-8")
    print(f"READY {url} port={port}", flush=True)
    try:
        print(f"Multitrack AI Mixer {mixer.__version__} listening on {url}", flush=True)
    except Exception:
        pass
    if not (args.headless or args.no_open):
        try:
            webbrowser.open(url)
        except Exception:
            pass
    stop = threading.Event()

    def _handle(signum, frame):  # noqa: ARG001
        stop.set()

    signal.signal(signal.SIGTERM, _handle)
    signal.signal(signal.SIGINT, _handle)
    # Graceful SIGTERM/SIGINT shutdown (R-044 fix): handle_request()
    # blocks in accept()/select() with no timeout, and PEP 475 retries
    # the syscall after a signal handler that only sets an event, so
    # the loop below never noticed `stop` (kill -TERM hung for 45s+).
    # A short server timeout makes handle_request() wake periodically,
    # see `stop`, close the server and exit 0 within ~0.5s of SIGTERM.
    server.timeout = 0.5
    try:
        while not stop.is_set():
            server.handle_request()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            server.server_close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
