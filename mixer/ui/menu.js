"use strict";
/* mixer/ui/menu.js - menu bar + keyboard shortcuts (R-043 undo/redo + export, R-028 menu).
   Creates #menu-dropdown next to the existing #menu-file/#menu-edit/#menu-view/#menu-help
   buttons in index.html (no index.html change needed).
   Undo/redo: window.Session.undo(window.__session) / redo(...) resolved at CALL time.
   Export: real downloads through Blob + <a download>:
     exportPlan   -> mix-plan.json   (Session.saveSession JSON)
     exportMix    -> mix.wav         (16-bit PCM WAV, sum of AudioEngine track buffers)
     exportMaster -> master.wav      (same mix, master level applied; 1 s silence if no buffers)
   Dependency-free. Node-safe: no DOM access at load time. */

var MENU = [
  { group: "menu-file", items: [
    { id: "menu-open", label: "Open...", shortcut: "Ctrl+O", action: "open" },
    { id: "menu-save", label: "Save", shortcut: "Ctrl+S", action: "save" },
    { id: "menu-export-master", label: "Export Master WAV", shortcut: "Ctrl+Shift+M", action: "exportMaster" },
    { id: "menu-export-mix", label: "Export Mix WAV", shortcut: "Ctrl+Shift+E", action: "exportMix" },
    { id: "menu-export-plan", label: "Export Plan", shortcut: "", action: "exportPlan" }
  ] },
  { group: "menu-edit", items: [
    { id: "menu-undo", label: "Undo", shortcut: "Ctrl+Z", action: "undo" },
    { id: "menu-redo", label: "Redo", shortcut: "Ctrl+Shift+Z", action: "redo" }
  ] },
  { group: "menu-view", items: [
    { id: "menu-view-waveform", label: "Waveform", shortcut: "", action: "viewWaveform" }
  ] },
  { group: "menu-help", items: [
    { id: "menu-help-about", label: "Help", shortcut: "", action: "help" }
  ] }
];

/* ---- session access, resolved at call time (never a captured copy) ---- */
function _sess() { return (typeof window !== "undefined") ? window.__session : null; }
function _S() { return (typeof window !== "undefined" && window.Session) ? window.Session : null; }

/* Export feedback (R-046 rerun fix, defect 3): best-effort toast text only.
   Uses the existing #toast element; a missing element or DOM failure must
   never break the export that triggered it. */
function _toast(msg) {
  try {
    if (typeof document === "undefined") return false;
    var el = document.getElementById("toast");
    if (!el) return false;
    el.textContent = msg;
    return true;
  } catch (err) { return false; }
}

function doUndo() {
  var S = _S(); var s = _sess();
  if (!S || typeof S.undo !== "function" || !s) return false;
  var ok = !!S.undo(s); _refresh(); return ok;
}
function doRedo() {
  var S = _S(); var s = _sess();
  if (!S || typeof S.redo !== "function" || !s) return false;
  var ok = !!S.redo(s); _refresh(); return ok;
}
function _refresh() {
  if (typeof document === "undefined") return;
  try { document.dispatchEvent(new CustomEvent("session-changed", { detail: { source: "menu" } })); }
  catch (e) { /* ignore */ }
}

/* ---- shortcuts ---- */
function handleShortcut(e) {
  if (!e || typeof e.key !== "string") return null;
  if (!(e.ctrlKey || e.metaKey)) return null;
  var k = e.key.toLowerCase();
  if (k === "z") return e.shiftKey ? "redo" : "undo";
  if (k === "y") return "redo";
  if (k === "s") return "save";
  if (k === "o") return "open";
  if (k === "m" && e.shiftKey) return "exportMaster";
  if (k === "e" && e.shiftKey) return "exportMix";
  return null;
}

/* ---- downloads ---- */
function triggerDownload(blob, filename) {
  if (typeof document === "undefined" || typeof URL === "undefined") return false;
  try {
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
    return true;
  } catch (err) { return false; }
}
function downloadPlan(state) {
  var S = _S();
  if (!S || typeof S.saveSession !== "function" || !state) return false;
  var json = S.saveSession(state);
  return triggerDownload(new Blob([json], { type: "application/json" }), "mix-plan.json");
}

function _panOf(t, i) {
  var pv = (t && typeof t.pan === "number" && isFinite(t.pan)) ? t.pan : NaN;
  if (!isFinite(pv)) {
    var ss = _sess();
    if (ss && Array.isArray(ss.tracks) && ss.tracks[i] && typeof ss.tracks[i].pan === "number") pv = ss.tracks[i].pan;
  }
  if (!isFinite(pv)) pv = 0;
  return Math.max(-1, Math.min(1, pv));
}
/* Collect Float32 channel data of each track (A side) and its level/pan/mute/solo. */
function _trackMixInputs() {
  var out = [];
  if (typeof AudioEngine === "undefined" || !AudioEngine.tracks) return out;
  var tracks = AudioEngine.tracks;
  var anySolo = false, i;
  for (i = 0; i < tracks.length; i++) if (tracks[i] && tracks[i].solo) anySolo = true;
  for (i = 0; i < tracks.length; i++) {
    var t = tracks[i];
    if (!t || !t.buffer) continue;
    if (t.mute) continue;
    if (anySolo && !t.solo) continue;
    var gain = Math.pow(10, (Number(t.levelDb) || 0) / 20);
    out.push({ buffer: t.buffer, gain: gain, pan: _panOf(t, i) });
  }
  return out;
}
/* Mix tracks into one stereo (equal-power pan) interleaved Float32Array.
   Pan law: angle = (pan+1) * pi/4, L = cos, R = sin (pan -1..1). Mono sources are
   downmixed then panned; stereo sources keep their L/R pair, then track pan gains
   apply. Final samples are hard-clipped to [-1, 1] (same end-stage as before).
   Returns {data (interleaved L/R), left, right, rate, frames, channels: 2}. */
function renderMix(masterDb) {
  var inputs = _trackMixInputs();
  var rate = 44100, len = 0, i, j;
  for (i = 0; i < inputs.length; i++) {
    rate = inputs[i].buffer.sampleRate || rate;
    len = Math.max(len, inputs[i].buffer.length);
  }
  if (!len) { rate = 44100; len = rate; } /* 1 s silence fallback */
  var mg = Math.pow(10, (Number(masterDb) || 0) / 20);
  var left = new Float32Array(len), right = new Float32Array(len);
  for (i = 0; i < inputs.length; i++) {
    var b = inputs[i].buffer, g = inputs[i].gain * mg;
    var ang = (inputs[i].pan + 1) * Math.PI / 4, gL = Math.cos(ang), gR = Math.sin(ang);
    var ch = b.numberOfChannels || 1;
    for (j = 0; j < b.length; j++) {
      var l, r, c, v;
      if (ch >= 2) { l = b.getChannelData(0)[j]; r = b.getChannelData(1)[j]; }
      else {
        v = 0; for (c = 0; c < ch; c++) v += b.getChannelData(c)[j];
        l = r = v / ch;
      }
      left[j] += l * g * gL; right[j] += r * g * gR;
    }
  }
  var out = new Float32Array(len * 2);
  for (j = 0; j < len; j++) {
    out[j * 2] = Math.max(-1, Math.min(1, left[j]));
    out[j * 2 + 1] = Math.max(-1, Math.min(1, right[j]));
  }
  return { data: out, left: left, right: right, rate: rate, frames: len, channels: 2 };
}
/* 16-bit PCM stereo WAV encoder: interleaved L/R frames, channels=2,
   byte rate = rate*4, block align = 4, data size = frames*4. Default ch=2. */
function encodeWav(samples, rate, channels) {
  var ch = channels || 2; if (ch < 1) ch = 2;
  var n = Math.floor(samples.length / ch), buf = new ArrayBuffer(44 + n * ch * 2), v = new DataView(buf), i, c;
  function str(off, s) { for (var k = 0; k < s.length; k++) v.setUint8(off + k, s.charCodeAt(k)); }
  str(0, "RIFF"); v.setUint32(4, 36 + n * ch * 2, true); str(8, "WAVE");
  str(12, "fmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, ch, true);
  v.setUint32(24, rate, true); v.setUint32(28, rate * ch * 2, true); v.setUint16(32, ch * 2, true);
  v.setUint16(34, 16, true); str(36, "data"); v.setUint32(40, n * ch * 2, true);
  for (i = 0; i < n; i++) for (c = 0; c < ch; c++) {
    var x = Math.max(-1, Math.min(1, samples[i * ch + c]));
    v.setInt16(44 + (i * ch + c) * 2, x < 0 ? x * 32768 : x * 32767, true);
  }
  return new Blob([buf], { type: "audio/wav" });
}
/* Master normalize (master.wav only): LUFS approximated from RMS with the
   documented offset (-0.691 + 10*log10(mean-square)); gain to -14 LUFS, then
   cap sample peak at -1 dBTP approx (10^(-1/20)). If both conflict, the peak
   cap wins and peakCapped is true (loudness then stays below -14 LUFS). */
function estimateLufs(samples) {
  var ms = 0, i;
  for (i = 0; i < samples.length; i++) ms += samples[i] * samples[i];
  ms /= Math.max(1, samples.length);
  return ms > 0 ? -0.691 + 10 * Math.log10(ms) : -Infinity;
}
function normalizeMaster(samples) {
  var out = new Float32Array(samples), lufs = estimateLufs(samples), i, peak = 0;
  var gainDb = isFinite(lufs) ? (-14 - lufs) : 0, g = Math.pow(10, gainDb / 20), capped = false;
  for (i = 0; i < out.length; i++) { out[i] *= g; peak = Math.max(peak, Math.abs(out[i])); }
  var cap = Math.pow(10, -1 / 20);
  if (peak > cap) { var s2 = cap / peak; for (i = 0; i < out.length; i++) out[i] *= s2; capped = true; peak = cap; }
  return { data: out, lufsBefore: lufs, gainDb: gainDb, peakCapped: capped, peak: peak };
}
function _masterDb() {
  var s = _sess();
  return (s && s.master && typeof s.master.levelDb === "number") ? s.master.levelDb : 0;
}
function downloadWav(filename, masterDb) {
  var m = renderMix(masterDb);
  return triggerDownload(encodeWav(m.data, m.rate, 2), filename);
}
function downloadMasterWav() {
  var m = renderMix(_masterDb());
  var nm = normalizeMaster(m.data);
  return triggerDownload(encodeWav(nm.data, m.rate, 2), "master.wav");
}

/* ---- actions ---- */
function runAction(action, engine) {
  var s = _sess();
  switch (action) {
    case "undo": return doUndo();
    case "redo": return doRedo();
    case "save": return downloadPlan(s);
    case "exportPlan": return downloadPlan(s);
    case "exportMix": { var ok = downloadWav("mix.wav", 0); if (ok) _toast("Exported mix.wav"); return ok; }
    case "exportMaster": return downloadMasterWav();
    case "open": {
      var inp = document.getElementById("btn-upload-json");
      if (inp) inp.click();
      return !!inp;
    }
    default: return null;
  }
}

/* ---- DOM ---- */
function _buildDropdown() {
  var dd = document.getElementById("menu-dropdown");
  if (dd && dd.querySelector("button[data-action]")) return dd;
  if (!dd) { dd = document.createElement("div"); dd.id = "menu-dropdown"; document.body.appendChild(dd); }
  dd.removeAttribute("hidden");
  dd.setAttribute("role", "menu");
  dd.style.cssText = "position:absolute;display:none;z-index:1000;background:#1b1e24;" +
    "border:1px solid #2d323c;border-radius:6px;padding:4px 0;min-width:220px;" +
    "box-shadow:0 6px 18px rgba(0,0,0,.45);";
  MENU.forEach(function (g) {
    g.items.forEach(function (it) {
      var b = document.createElement("button");
      b.type = "button"; b.id = it.id; b.setAttribute("data-group", g.group);
      b.setAttribute("data-action", it.action);
      b.style.cssText = "display:none;width:100%;text-align:left;background:none;border:0;" +
        "color:#e7e9ee;padding:6px 14px;cursor:pointer;font:inherit;";
      b.textContent = it.label + (it.shortcut ? "   " + it.shortcut : "");
      dd.appendChild(b);
    });
  });
  return dd;
}
function _showGroup(dd, group, anchor) {
  var items = dd.querySelectorAll("button[data-group]");
  for (var i = 0; i < items.length; i++) {
    items[i].style.display = items[i].getAttribute("data-group") === group ? "block" : "none";
  }
  var r = anchor.getBoundingClientRect();
  dd.style.left = (r.left + window.scrollX) + "px";
  dd.style.top = (r.bottom + window.scrollY) + "px";
  dd.style.display = "block";
}
function _hide(dd) { if (dd) dd.style.display = "none"; }
function _setExpanded(openGroup) {
  MENU.forEach(function (g) {
    var btn = document.getElementById(g.group);
    if (btn && btn.setAttribute) btn.setAttribute("aria-expanded", openGroup === g.group ? "true" : "false");
  });
}
function _closeMenu(dd) { _hide(dd); dd.removeAttribute("data-open"); _setExpanded(null); }

/* Session / profile / analysis status lines (guarded: missing elements never throw). */
function updateSessionLines(session) {
  var s = session || _sess();
  function set(id, v) { try { var el = document.getElementById(id); if (el) el.textContent = v; } catch (e) { /* ignore */ } }
  try {
    var n = (s && Array.isArray(s.tracks)) ? s.tracks.length : 0;
    var name = (s && typeof s.name === "string") ? s.name : "untitled session";
    set("session-meta", name + " \u00b7 " + n + " track" + (n === 1 ? "" : "s"));
    var prof = s && (s.profile || s.profileLine || s.ui && s.ui.profile);
    set("profile-line", "profile: " + (typeof prof === "string" && prof ? prof : "-14 LUFS / -1 dBTP"));
    var an = s && (s.analysis || s.analysisStatus);
    set("analysis-status", "analysis: " + (typeof an === "string" && an ? an : "not run"));
  } catch (e) { /* ignore */ }
}

function _wire(id, fn) {
  try {
    var el = document.getElementById(id);
    if (!el || el.__menuBound) return false;
    el.__menuBound = true;
    el.addEventListener("click", function (e) { if (e && e.stopPropagation) e.stopPropagation(); fn(); });
    return true;
  } catch (e) { return false; }
}
function _wireNewButtons(engine) {
  _wire("btn-undo", function () { doUndo(); });
  _wire("btn-redo", function () { doRedo(); });
  _wire("btn-load-ref", function () {
    try {
      if (engine && typeof engine.loadReference === "function") { engine.loadReference(); return; }
      if (engine && typeof engine.loadRef === "function") { engine.loadRef(); return; }
      var inp = document.getElementById("ref-file-input") || document.getElementById("file-input") || document.getElementById("btn-upload-json");
      if (inp && typeof inp.click === "function") inp.click();
    } catch (e) { /* guarded no-op */ }
  });
  _wire("btn-export-plan", function () { runAction("exportPlan", engine); });
  _wire("btn-export-mix", function () { runAction("exportMix", engine); });
  _wire("btn-export-master", function () { runAction("exportMaster", engine); });
  try {
    var note = document.getElementById("export-note");
    if (note) note.textContent = "exports: plan (JSON) \u00b7 mix.wav (stereo, no master normalize) \u00b7 master.wav (-14 LUFS, -1 dBTP)";
  } catch (e) { /* ignore */ }
}

function attachMenu(engine, session) {
  if (typeof document === "undefined") return;
  var dd = _buildDropdown();
  MENU.forEach(function (g) {
    var btn = document.getElementById(g.group);
    if (!btn) return;
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      if (dd.style.display === "block" && dd.getAttribute("data-open") === g.group) {
        _closeMenu(dd);
      } else {
        _showGroup(dd, g.group, btn); dd.setAttribute("data-open", g.group); _setExpanded(g.group);
      }
    });
  });
  dd.addEventListener("click", function (e) {
    var t = e.target;
    if (!t || !t.getAttribute || !t.getAttribute("data-action")) return;
    e.stopPropagation();
    _closeMenu(dd);
    runAction(t.getAttribute("data-action"), engine);
  });
  document.addEventListener("click", function () { _closeMenu(dd); });
  document.addEventListener("keydown", function (e) {
    if (e && e.key === "Escape") { _closeMenu(dd); return; }
    var act = handleShortcut(e);
    if (!act) return;
    e.preventDefault();
    runAction(act, engine);
  });
  try { document.addEventListener("session-changed", function () { updateSessionLines(_sess()); }); } catch (e) { /* ignore */ }
  updateSessionLines(session || _sess());
  _wireNewButtons(engine);
  var inp = document.getElementById("btn-upload-json");
  if (inp && !inp.__menuBound) {
    inp.__menuBound = true;
    inp.addEventListener("change", function () {
      var f = inp.files && inp.files[0];
      if (!f) return;
      /* R-046: route audio files to window.loadAudioFile, keep JSON path untouched */
      try {
        var _name = (f && f.name) || "";
        var _type = (f && f.type) || "";
        var _isAudio = /\.(wav|mp3|flac|ogg|m4a|aif|aiff)$/i.test(_name) ||
          (typeof _type === "string" && _type.toLowerCase().indexOf("audio/") === 0);
        if (_isAudio && typeof window !== "undefined" && typeof window.loadAudioFile === "function") {
          try {
            var _t = document.getElementById("toast");
            if (_t) _t.textContent = "Loading audio: " + _name;
          } catch (_e) { /* ignore */ }
          window.loadAudioFile(f);
          return;
        }
      } catch (_err) { /* fall through to JSON path */ }
      var rd = new FileReader();
      rd.onload = function () {
        try {
          var S = _S();
          if (S && S.loadSession) { window.__session = S.loadSession(String(rd.result)); }
        } catch (err) { console.warn("open failed", err); }
      };
      rd.readAsText(f);
    });
  }
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { MENU: MENU, handleShortcut: handleShortcut, encodeWav: encodeWav, renderMix: renderMix, attachMenu: attachMenu, estimateLufs: estimateLufs, normalizeMaster: normalizeMaster, updateSessionLines: updateSessionLines, runAction: runAction };
}
