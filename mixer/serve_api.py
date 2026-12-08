"""Local serve API for the mixer UI (supports R-028 / R-042 / R-043).

Serves the static UI in mixer/ui/ plus a tiny JSON API, on
127.0.0.1 only. Stdlib only (http.server + json/pathlib), no
external URLs, no CORS headers (nothing is CORS-open).

POST /api/render renders stems with the same pipeline as the CLI
(mixer.__main__:run_render), so a later client step can fetch
CLI-identical WAVs. Request JSON: {"stems":[{"name":"drums.wav",
"data_b64":"<base64 audio>"}, ...], "sr":22050, "master_lufs":-14.0,
"plan":{...optional mix plan...}} (sr/master_lufs/plan optional;
stems may also sit under "session": {"session":{"stems":[...]}}).
Response 200: {"mix_wav":"<b64>", "master_wav":"<b64>",
"plan":{...mix-plan.json...}}. Failures: 4xx/5xx JSON
{"error": msg, "detail": msg} (never a 200 with placeholder data).
The browser also still renders client-side via Web Audio
(mixer/ui/audio.js); offline renders go via the CLI: mixer run.
"""
from __future__ import annotations

import base64
import binascii
import json
import tempfile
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
# Same suffixes mixer.__main__._stem_files accepts for a stems dir.
_STEM_SUFFIXES = {".wav", ".flac", ".aif", ".aiff", ".aifc"}
_MAX_RENDER_BODY = 128 * 1024 * 1024  # 128 MiB guard on /api/render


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

    def _render_error(self, status, msg):
        # "detail" matches the other endpoints' shape; "error" is
        # what the /api/render contract promises.
        self._json(status, {"error": msg, "detail": msg})

    def _serve_file(self, path):
        ctype = _CONTENT_TYPES.get(path.suffix.lower())
        if ctype is None or not path.is_file():
            return self._not_found()
        self._send(200, path.read_bytes(), ctype)

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path == "/":
            return self._serve_file(_UI_ROOT / "index.html")
        if path == "/api/session":
            return self._json(200, {"status": "ok",
                "session": {"name": "Multitrack AI Mixer", "tracks": []},
                "tracks": [], "version": "0.2.0"})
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
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            return self._render_error(400, "invalid Content-Length") \
                if path == "/api/render" else self._not_found()
        raw = self.rfile.read(length) if length else b""
        if path == "/api/render":
            return self._render(raw)
        return self._not_found()

    def _render(self, raw):
        if not raw:
            return self._render_error(
                400, 'empty body: expected JSON {"stems": [...]}')
        if len(raw) > _MAX_RENDER_BODY:
            return self._render_error(413, "request body too large")
        try:
            payload = json.loads(raw)
        except (ValueError, UnicodeDecodeError) as e:
            return self._render_error(400, f"invalid JSON: {e}")
        if not isinstance(payload, dict):
            return self._render_error(400, "request body must be a JSON object")
        session = payload.get("session")
        if not isinstance(session, dict):
            session = {}
        stems = payload.get("stems", session.get("stems"))
        if not isinstance(stems, list) or not stems:
            return self._render_error(
                400, 'missing or empty "stems": expected a non-empty list of '
                     '{"name": "drums.wav", "data_b64": "<base64 audio>"}')
        plan = payload.get("plan", session.get("plan"))
        if plan is not None and not isinstance(plan, dict):
            return self._render_error(400, '"plan" must be a mix-plan object')
        sr = payload.get("sr", 22050)
        master_lufs = payload.get("master_lufs", -14.0)
        if isinstance(sr, bool) or not isinstance(sr, int) or sr <= 0:
            return self._render_error(400, '"sr" must be a positive integer')
        if isinstance(master_lufs, bool) or \
                not isinstance(master_lufs, (int, float)):
            return self._render_error(400, '"master_lufs" must be a number')
        prepared, seen = [], set()
        for i, item in enumerate(stems):
            if not isinstance(item, dict):
                return self._render_error(
                    400, f"stems[{i}] must be an object with name and data_b64")
            name, data = item.get("name"), item.get("data_b64")
            if not isinstance(name, str) or not isinstance(data, str):
                return self._render_error(
                    400, f"stems[{i}] must have string name and data_b64")
            if name != Path(name).name or name in (".", "..") or \
                    "/" in name or "\\" in name:
                return self._render_error(
                    400, f"stems[{i}] name must be a plain file name: {name!r}")
            if Path(name).suffix.lower() not in _STEM_SUFFIXES:
                return self._render_error(
                    400, f"stems[{i}] name must end in "
                         f"{sorted(_STEM_SUFFIXES)}: {name!r}")
            if name in seen:
                return self._render_error(400, f"duplicate stem name: {name!r}")
            seen.add(name)
            try:
                audio = base64.b64decode(data, validate=True)
            except (binascii.Error, ValueError):
                return self._render_error(
                    400, f"stems[{i}] data_b64 is not valid base64")
            if not audio:
                return self._render_error(400, f"stems[{i}] decoded to 0 bytes")
            prepared.append((name, audio))
        try:  # deferred so importing this module never pulls in the CLI
            from mixer.__main__ import LoaderError, MixerError, run_render
        except Exception as e:
            return self._render_error(500, f"render unavailable: {e}")
        try:
            with tempfile.TemporaryDirectory(prefix="mixer-render-") as td:
                root = Path(td)
                stems_dir, out_dir = root / "stems", root / "out"
                stems_dir.mkdir()
                for name, audio in prepared:
                    (stems_dir / name).write_bytes(audio)
                plan_path = None
                if plan is not None:
                    plan_path = root / "plan.json"
                    plan_path.write_text(json.dumps(plan))
                run_render(str(stems_dir), str(out_dir), sr=sr,
                           plan_path=str(plan_path) if plan_path else None,
                           master_lufs=float(master_lufs))
                try:
                    mix = (out_dir / "mix.wav").read_bytes()
                    master = (out_dir / "master.wav").read_bytes()
                except FileNotFoundError as e:
                    return self._render_error(
                        500, f"render produced no WAV output: {e}")
                plan_obj = None
                plan_file = out_dir / "mix-plan.json"
                if plan_file.is_file():
                    plan_obj = json.loads(plan_file.read_text())
        except (MixerError, LoaderError) as e:  # bad stems / bad plan
            return self._render_error(400, str(e))
        except Exception as e:
            return self._render_error(500, f"render failed: {e}")
        return self._json(200, {
            "mix_wav": base64.b64encode(mix).decode("ascii"),
            "master_wav": base64.b64encode(master).decode("ascii"),
            "plan": plan_obj})


def start_server(port=DEFAULT_PORT):
    """Create (but do not start) the HTTP server on 127.0.0.1:port."""
    return HTTPServer((HOST, port), _Handler)


def serve_in_background(port=0):
    """Start the server in a daemon thread; return (server, actual_port)."""
    server = start_server(port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, server.server_address[1]


def install_signal_handlers(server, poll_interval=0.5):
    """Install a SIGTERM/SIGINT handler that raises SystemExit.

    Raising inside the handler makes a PEP 475-retried blocking call
    (accept()/select() inside handle_request()) unwind to the caller
    instead of resuming forever, so the process exits promptly on
    SIGTERM even while idle in the accept loop. Returns the
    (previous SIGTERM, previous SIGINT) handlers for test teardown.
    Raises SystemExit on signal; KeyboardInterrupt is unraised in
    threaded mode. Main-thread only (signal module restriction).
    """
    import signal as _signal

    def _raise(signum, frame):  # noqa: ARG001
        raise SystemExit(0)

    prev_term = _signal.signal(_signal.SIGTERM, _raise)
    prev_int = _signal.signal(_signal.SIGINT, _raise)
    server.timeout = poll_interval
    return prev_term, prev_int
