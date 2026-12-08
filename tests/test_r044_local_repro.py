"""R-044 local repro: CI launch smoke against the source server.

Without PyInstaller and without network (loopback only). Launches
``python -m mixer.app_main`` as a subprocess on an ephemeral port,
checks ``/`` and ``/api/session``, then SIGTERMs it and asserts 0.

Stdlib + urllib only (plus pytest fixtures).
"""

import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
READY_WAIT_S = 30
TERM_WAIT_S = 5
HTTP_TIMEOUT_S = 5


def _read_log(log_path):
    try:
        return log_path.read_text(errors="replace")
    except OSError:
        return "<server log unreadable>"


def _fail(message, log_path):
    log = _read_log(log_path)
    print(f"--- server log ({log_path}) ---\n{log}\n--- end server log ---")
    raise AssertionError(f"{message}\n--- server log ---\n{log}")


def _parse_port(text):
    text = text.strip()
    if not text:
        return None
    # JSON ready-file, e.g. {"port": 12345}
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if isinstance(data, dict):
        for key in ("port", "Port", "PORT"):
            try:
                port = int(data[key])
            except (KeyError, TypeError, ValueError):
                continue
            if 1 <= port <= 65535:
                return port
    elif isinstance(data, int) and 1 <= data <= 65535:
        return data
    # "port=12345" / "port: 12345" style
    match = re.search(r"port[^0-9]*(\d{1,5})", text, re.IGNORECASE)
    if match and 1 <= int(match.group(1)) <= 65535:
        return int(match.group(1))
    # Bare integer (first token)
    for token in re.findall(r"\d{1,5}", text):
        if 1 <= int(token) <= 65535:
            return int(token)
    return None


def _get(port, path):
    url = f"http://127.0.0.1:{port}{path}"
    try:
        with urllib.request.urlopen(url, timeout=HTTP_TIMEOUT_S) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:  # non-200 still returns body
        return exc.code, exc.read()
    except urllib.error.URLError as exc:
        return None, f"URLError: {exc}".encode()


def _wait_ready(proc, ready_file, log_path):
    deadline = time.monotonic() + READY_WAIT_S
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            _fail(
                f"server exited early with code {proc.returncode} "
                f"before writing ready-file {ready_file}",
                log_path,
            )
        if ready_file.exists():
            port = _parse_port(ready_file.read_text(errors="replace"))
            if port is not None:
                return port
        time.sleep(0.1)
    _fail(f"ready-file {ready_file} not usable within {READY_WAIT_S}s", log_path)


def _terminate_and_assert_zero(proc, log_path):
    if proc.poll() is None:
        try:
            proc.send_signal(signal.SIGTERM)
        except (OSError, ValueError):
            proc.terminate()
        try:
            returncode = proc.wait(timeout=TERM_WAIT_S)
        except subprocess.TimeoutExpired:
            proc.kill()  # cleanup fallback only
            proc.wait(timeout=TERM_WAIT_S)
            _fail(
                f"server did not exit within {TERM_WAIT_S}s of SIGTERM "
                f"(killed with SIGKILL, exit code {proc.returncode})",
                log_path,
            )
    else:
        returncode = proc.returncode
    if returncode != 0:
        _fail(f"server exit code {returncode} != 0 after SIGTERM", log_path)


def _cleanup(proc):
    if proc is not None and proc.poll() is None:
        try:
            proc.kill()
        except OSError:
            pass
        try:
            proc.wait(timeout=TERM_WAIT_S)
        except subprocess.TimeoutExpired:
            pass


def test_r044_local_launch_smoke(tmp_path):
    ready_file = tmp_path / "ready.txt"
    log_path = tmp_path / "server.log"
    cmd = [
        sys.executable,
        "-m",
        "mixer.app_main",
        "--headless",
        "--no-open",
        "--host",
        "127.0.0.1",
        "--port",
        "0",
        "--ready-file",
        str(ready_file),
    ]
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    proc = None
    try:
        with open(log_path, "wb") as log_fh:
            proc = subprocess.Popen(
                cmd,
                cwd=str(REPO_ROOT),
                stdout=log_fh,
                stderr=subprocess.STDOUT,
                env=env,
            )
        port = _wait_ready(proc, ready_file, log_path)

        status, body = _get(port, "/")
        if status != 200:
            _fail(f"GET / returned {status}, expected 200 (body[:500]={body[:500]!r})", log_path)
        if b"<title>Multitrack AI Mixer</title>" not in body:
            _fail("GET / body missing b'<title>Multitrack AI Mixer</title>'", log_path)

        status, body = _get(port, "/api/session")
        if status != 200:
            _fail(
                f"GET /api/session returned {status}, expected 200 (body[:500]={body[:500]!r})",
                log_path,
            )
        try:
            data = json.loads(body)
        except ValueError as exc:
            _fail(f"GET /api/session body is not JSON: {exc} (body[:500]={body[:500]!r})", log_path)
        if not isinstance(data, dict) or ("session" not in data and "tracks" not in data):
            _fail(
                f"GET /api/session JSON lacks 'session'/'tracks' keys: {body[:500]!r}",
                log_path,
            )

        _terminate_and_assert_zero(proc, log_path)
        proc = None  # already terminated cleanly; nothing left to clean up
    except AssertionError:
        _cleanup(proc)
        raise
    except Exception as exc:  # attach server log to any other failure too
        _cleanup(proc)
        _fail(f"{type(exc).__name__}: {exc}", log_path)
