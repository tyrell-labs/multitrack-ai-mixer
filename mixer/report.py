"""Static HTML report + interactive local interface (R-028).

Generates a single offline HTML file from a mix-plan JSON (the dict
produced by ``mixer run``): inline <style> and <script> only, no
external URLs, no CDNs, no fonts, no images -- it works opened as a
file:// URL with no network. Stdlib only; no numpy needed here.

Commands (see mixer/__main__.py):
    mixer report --plan mix-plan.json --out mix-report.html [--title T]
    mixer serve  --plan mix-plan.json --port 8000   (localhost only)
"""
from __future__ import annotations

import html
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

DEFAULT_TITLE = "Multitrack AI Mixer report"
OFFLINE_NOTE = "Generated offline by multitrack-ai-mixer"

# Chain keys in display order (from mixer/engine.py CHAIN_RANGES);
# any extra keys present in a plan are shown after these, sorted.
_CHAIN_ORDER = [
    "hpf_freq_hz",
    "low_shelf_freq_hz", "low_shelf_gain_db",
    "peak_freq_hz", "peak_gain_db", "peak_q",
    "high_shelf_freq_hz", "high_shelf_gain_db",
    "comp_threshold_db", "comp_ratio", "comp_attack_ms", "comp_release_ms",
    "gain_db",
]

_CSS = """
:root{--bg:#14161a;--panel:#1b1e24;--panel2:#22262e;--line:#2d323c;
--ink:#e7e9ee;--mute:#8b93a3;--amber:#f2b34a;--teal:#4cc9b0;--red:#e5594f;--blue:#6aa6ff;
--mono:ui-monospace,"SF Mono",Menlo,Consolas,monospace}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
font:13px/1.45 -apple-system,"Segoe UI",Roboto,sans-serif}
header{padding:14px 18px;border-bottom:1px solid var(--line);background:var(--panel)}
header h1{margin:0 0 4px;font-size:18px;letter-spacing:.04em}
header .sub{color:var(--mute);font-family:var(--mono);font-size:11.5px}
main{padding:14px 18px;max-width:1080px;margin:0 auto;display:flex;flex-direction:column;gap:14px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:6px}
.card h2{margin:0;padding:9px 12px;font-size:11px;letter-spacing:.14em;
text-transform:uppercase;color:var(--mute);border-bottom:1px solid var(--line)}
.card .body{padding:10px 12px}
table.tracks{width:100%;border-collapse:collapse}
table.tracks th{text-align:left;font-weight:500;font-size:10px;letter-spacing:.1em;
text-transform:uppercase;color:var(--mute);padding:7px 8px;border-bottom:1px solid var(--line)}
table.tracks td{padding:8px;border-bottom:1px solid #23272f;vertical-align:top}
.tn{font-weight:600}.tf{color:var(--mute);font-family:var(--mono);font-size:10.5px}
.inst{font-family:var(--mono);font-size:11px;color:var(--teal)}
.ctl{display:flex;align-items:center;gap:6px}
.ctl input[type=range]{width:104px;accent-color:var(--amber)}
.ctl.pan input[type=range]{accent-color:var(--teal)}
.ctl input[type=number]{width:58px;background:var(--panel2);color:var(--ink);
border:1px solid var(--line);border-radius:4px;padding:2px 4px;
font-family:var(--mono);font-size:11px}
.val{font-family:var(--mono);font-size:11px;color:var(--amber);min-width:52px}
.ctl.pan .val{color:var(--teal)}
.fx{display:flex;flex-wrap:wrap;gap:4px;max-width:340px}
.fx span{background:var(--panel2);border:1px solid var(--line);border-radius:3px;
padding:1px 6px;font-family:var(--mono);font-size:10.5px}
.fx span i{font-style:normal;color:var(--amber)}
.master{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.stat{background:var(--panel2);border:1px solid var(--line);border-radius:5px;padding:8px 10px}
.stat .k{font-size:10px;letter-spacing:.1em;text-transform:uppercase;color:var(--mute)}
.stat .v{font-family:var(--mono);font-size:16px;color:var(--ink)}
.stat .v em{font-style:normal;font-size:11px;color:var(--mute)}
.warns{border-color:#6b5420}
.warns h2{color:var(--amber)}
.warns ul{margin:4px 0;padding-left:18px;color:var(--amber)}
.none{color:var(--mute);font-family:var(--mono);font-size:11px}
.empty{color:var(--mute);font-family:var(--mono);font-size:12px}
footer{padding:10px 18px 20px;text-align:center;color:var(--mute);
font-family:var(--mono);font-size:11px}
@media(max-width:760px){table.tracks th:nth-child(5),table.tracks td:nth-child(5){display:none}}
"""

_JS = """
function fmtDb(v){return parseFloat(v).toFixed(1)+' dB';}
function panLabel(v){v=parseFloat(v);
  if(v===0)return 'C';
  return (v<0?'L':'R')+Math.round(Math.abs(v)*100);}
function sync(row,slider,num,out,text){
  if(slider)slider.value=num.value;
  out.textContent=text;}
function setNum(num,v){num.value=v;}
document.querySelectorAll('input.level').forEach(function(el){
  el.addEventListener('input',function(){
    var row=el.closest('tr[data-track]');
    var out=row.querySelector('.level-val');
    setNum(row.querySelector('.level-num'), parseFloat(el.value).toFixed(1));
    out.textContent=fmtDb(el.value);});});
document.querySelectorAll('input.pan').forEach(function(el){
  el.addEventListener('input',function(){
    var row=el.closest('tr[data-track]');
    var out=row.querySelector('.pan-val');
    setNum(row.querySelector('.pan-num'), parseFloat(el.value).toFixed(2));
    out.textContent=panLabel(el.value);});});
document.querySelectorAll('input.level-num').forEach(function(el){
  el.addEventListener('input',function(){
    var row=el.closest('tr[data-track]');
    sync(row,row.querySelector('input.level'),el,
         row.querySelector('.level-val'),fmtDb(el.value));});});
document.querySelectorAll('input.pan-num').forEach(function(el){
  el.addEventListener('input',function(){
    var row=el.closest('tr[data-track]');
    sync(row,row.querySelector('input.pan'),el,
         row.querySelector('.pan-val'),panLabel(el.value));});});
"""


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _num(value, digits: int = 1):
    """Float value or None (for graceful missing/odd plan values)."""
    try:
        if value is None or isinstance(value, bool):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _fmt(value, digits: int = 1, suffix: str = "") -> str:
    v = _num(value, digits)
    return "n/a" if v is None else f"{v:.{digits}f}{suffix}"


def _pan_label(value) -> str:
    v = _num(value)
    if v is None:
        return "n/a"
    if v == 0:
        return "C"
    return ("L" if v < 0 else "R") + str(round(abs(v) * 100))


def _chain_chips(chain: dict) -> str:
    """One chip per chain value present, in engine order."""
    if not isinstance(chain, dict) or not chain:
        return '<span class="none">no chain</span>'
    chips = []

    def add(label, key, fmt):
        if isinstance(chain, dict) and key in chain:
            chips.append(f"<span>{_esc(label)} <i>{_esc(fmt(chain[key]))}</i></span>")

    add("HPF", "hpf_freq_hz", lambda v: _fmt(v, 0, " Hz"))
    add("Low shelf", "low_shelf_freq_hz", lambda v: _fmt(v, 0, " Hz"))
    add("Low shelf", "low_shelf_gain_db", lambda v: _fmt(v, 1, " dB"))
    add("Peak", "peak_freq_hz", lambda v: _fmt(v, 0, " Hz"))
    add("Peak", "peak_gain_db", lambda v: _fmt(v, 1, " dB"))
    add("Peak Q", "peak_q", lambda v: _fmt(v, 2))
    add("High shelf", "high_shelf_freq_hz", lambda v: _fmt(v, 0, " Hz"))
    add("High shelf", "high_shelf_gain_db", lambda v: _fmt(v, 1, " dB"))
    add("Comp", "comp_threshold_db", lambda v: _fmt(v, 1, " dB"))
    add("Comp ratio", "comp_ratio", lambda v: _fmt(v, 1, ":1"))
    add("Comp attack", "comp_attack_ms", lambda v: _fmt(v, 1, " ms"))
    add("Comp release", "comp_release_ms", lambda v: _fmt(v, 0, " ms"))
    add("Chain gain", "gain_db", lambda v: _fmt(v, 1, " dB"))
    seen = set(_CHAIN_ORDER)
    for key in sorted(k for k in chain if k not in seen):
        chips.append(f"<span>{_esc(key)} <i>{_esc(_fmt(chain[key], 2))}</i></span>")
    return "".join(chips)


def _balance_gains(plan: dict) -> dict:
    """Map track name -> balance gain (dB) if the plan carries one."""
    bal = plan.get("balance") or {}
    names = bal.get("names") or []
    gains = bal.get("gains_db") or []
    out = {}
    for name, gain in zip(names, gains):
        v = _num(gain)
        if isinstance(name, str) and v is not None:
            out[name] = v
    return out


def _track_row(track: dict, balance: dict) -> str:
    name = str(track.get("name", "?"))
    gain = _num(track.get("gain_db"))
    gain = 0.0 if gain is None else gain
    pan = _num(track.get("pan", track.get("pan_db", 0.0)))
    pan = 0.0 if pan is None else max(-1.0, min(1.0, pan))
    inst = track.get("detected_label") or track.get("instrument") or ""
    source = track.get("source") or ""
    bal = balance.get(name)
    bal_html = (
        f'<div class="tf">balance {_fmt(bal, 1, " dB")}</div>' if bal is not None else ""
    )
    return (
        f'<tr data-track="{_esc(name)}">'
        f'<td><span class="tn">{_esc(name)}</span>'
        f'<div class="tf">{_esc(source)}</div>{bal_html}</td>'
        f'<td><span class="inst">{_esc(inst) if inst else "n/a"}</span></td>'
        f'<td><div class="ctl"><input type="range" class="level" data-track="{_esc(name)}" '
        f'min="-24" max="12" step="0.1" value="{gain:.1f}" aria-label="level {_esc(name)}">'
        f'<input type="number" class="level-num" min="-24" max="12" step="0.1" '
        f'value="{gain:.1f}" aria-label="level dB {_esc(name)}">'
        f'<span class="val level-val">{gain:.1f} dB</span></div></td>'
        f'<td><div class="ctl pan"><input type="range" class="pan" data-track="{_esc(name)}" '
        f'min="-1" max="1" step="0.05" value="{pan:.2f}" aria-label="pan {_esc(name)}">'
        f'<input type="number" class="pan-num" min="-1" max="1" step="0.05" '
        f'value="{pan:.2f}" aria-label="pan {_esc(name)}">'
        f'<span class="val pan-val">{_esc(_pan_label(pan))}</span></div></td>'
        f'<td><div class="fx">{_chain_chips(track.get("chain") or {})}</div></td>'
        f"</tr>"
    )


def _stat(label: str, value_html: str) -> str:
    return f'<div class="stat"><div class="k">{_esc(label)}</div><div class="v">{value_html}</div></div>'


def generate_html(plan: dict, title: str | None = None) -> str:
    """Render the full offline HTML document for a mix-plan dict."""
    if not isinstance(plan, dict):
        raise ValueError("plan must be a dict")
    title = title or plan.get("title") or plan.get("song") or DEFAULT_TITLE
    tracks = plan.get("tracks") or []
    master = plan.get("master") or {}
    warnings = plan.get("warnings") or []
    balance = _balance_gains(plan)

    if tracks:
        rows = "".join(_track_row(t, balance) for t in tracks if isinstance(t, dict))
        tracks_html = (
            '<table class="tracks"><thead><tr><th>Track</th><th>Instrument</th>'
            "<th>Level</th><th>Pan</th><th>Chain / EQ</th></tr></thead>"
            f"<tbody>{rows}</tbody></table>"
        )
    else:
        tracks_html = '<p class="empty">No tracks in this plan.</p>'

    def stat_val(key, digits, unit):
        v = _num(master.get(key))
        return "n/a" if v is None else f"{v:.{digits}f} <em>{unit}</em>"

    master_html = "".join([
        _stat("Target loudness", stat_val("target_lufs", 1, "LUFS")),
        _stat("Achieved loudness", stat_val("achieved_lufs", 1, "LUFS")),
        _stat("Target true peak", stat_val("max_true_peak_db", 1, "dBTP")),
        _stat("Achieved true peak", stat_val("achieved_true_peak_dbtp", 1, "dBTP")),
    ])
    model = master.get("loudness_model") or plan.get("loudness_model")
    if model:
        master_html += f'<p class="none">Loudness model: {_esc(model)}</p>'

    if warnings:
        items = "".join(f"<li>{_esc(w)}</li>" for w in warnings)
        warns_html = f'<section class="card warns"><h2>Warnings</h2><div class="body"><ul>{items}</ul></div></section>'
    else:
        warns_html = ('<section class="card"><h2>Warnings</h2>'
                      '<div class="body"><span class="none">Warnings: none.</span></div></section>')

    meta = []
    if plan.get("version"):
        meta.append(f"plan version {_esc(plan['version'])}")
    if plan.get("sample_rate"):
        meta.append(f"{_esc(plan['sample_rate'])} Hz")
    meta.append(f"{len([t for t in tracks if isinstance(t, dict)])} track(s)")
    sub = " &middot; ".join(meta)

    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{_esc(title)}</title>\n"
        f"<style>{_CSS}</style>\n</head>\n<body>\n"
        f"<header><h1>{_esc(title)}</h1><div class=\"sub\">{sub}</div></header>\n"
        "<main>\n"
        f'<section class="card"><h2>Master</h2><div class="body"><div class="master">{master_html}</div></div></section>\n'
        f'<section class="card"><h2>Tracks</h2><div class="body">{tracks_html}</div></section>\n'
        f"{warns_html}\n"
        "</main>\n"
        f"<footer>{OFFLINE_NOTE}</footer>\n"
        f"<script>{_JS}</script>\n</body>\n</html>\n"
    )


def write_report(plan_path, out_path, title: str | None = None) -> Path:
    """Load a mix-plan JSON file and write the offline HTML report."""
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(generate_html(plan, title=title), encoding="utf-8")
    return out


def make_server(html_text: str, host: str = "127.0.0.1", port: int = 0) -> HTTPServer:
    """HTTPServer on localhost serving the exact generated HTML at /."""
    body = html_text.encode("utf-8")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 (stdlib handler API)
            if self.path in ("/", "/index.html"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, *args):  # keep test/CLI output quiet
            pass

    return HTTPServer((host, port), Handler)


def serve(plan_path, host: str = "127.0.0.1", port: int = 8000,
          title: str | None = None) -> int:
    """Serve the generated report on localhost until interrupted."""
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    server = make_server(generate_html(plan, title=title), host=host, port=port)
    print(f"Serving report on {host}:{server.server_address[1]} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
