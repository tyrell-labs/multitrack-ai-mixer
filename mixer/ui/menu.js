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

/* Collect mono Float32 channel data of each track (A side) and its level/mute/solo. */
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
    out.push({ buffer: t.buffer, gain: gain });
  }
  return out;
}
/* Mix tracks into one mono Float32Array. Returns {data, rate}. */
function renderMix(masterDb) {
  var inputs = _trackMixInputs();
  var rate = 44100, len = 0, i, j;
  for (i = 0; i < inputs.length; i++) {
    rate = inputs[i].buffer.sampleRate || rate;
    len = Math.max(len, inputs[i].buffer.length);
  }
  if (!len) { rate = 44100; len = rate; } /* 1 s silence fallback */
  var mg = Math.pow(10, (Number(masterDb) || 0) / 20);
  var out = new Float32Array(len);
  for (i = 0; i < inputs.length; i++) {
    var b = inputs[i].buffer, g = inputs[i].gain * mg;
    var ch = b.numberOfChannels || 1;
    for (j = 0; j < b.length; j++) {
      var v = 0, c;
      for (c = 0; c < ch; c++) v += b.getChannelData(c)[j];
      out[j] += (v / ch) * g;
    }
  }
  for (j = 0; j < len; j++) out[j] = Math.max(-1, Math.min(1, out[j]));
  return { data: out, rate: rate };
}
/* 16-bit PCM mono WAV encoder. */
function encodeWav(samples, rate) {
  var n = samples.length, buf = new ArrayBuffer(44 + n * 2), v = new DataView(buf), i;
  function str(off, s) { for (var k = 0; k < s.length; k++) v.setUint8(off + k, s.charCodeAt(k)); }
  str(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); str(8, "WAVE");
  str(12, "fmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true);
  v.setUint16(34, 16, true); str(36, "data"); v.setUint32(40, n * 2, true);
  for (i = 0; i < n; i++) {
    var x = Math.max(-1, Math.min(1, samples[i]));
    v.setInt16(44 + i * 2, x < 0 ? x * 32768 : x * 32767, true);
  }
  return new Blob([buf], { type: "audio/wav" });
}
function _masterDb() {
  var s = _sess();
  return (s && s.master && typeof s.master.levelDb === "number") ? s.master.levelDb : 0;
}
function downloadWav(filename, masterDb) {
  var m = renderMix(masterDb);
  return triggerDownload(encodeWav(m.data, m.rate), filename);
}

/* ---- actions ---- */
function runAction(action, engine) {
  var s = _sess();
  switch (action) {
    case "undo": return doUndo();
    case "redo": return doRedo();
    case "save": return downloadPlan(s);
    case "exportPlan": return downloadPlan(s);
    case "exportMix": return downloadWav("mix.wav", 0);
    case "exportMaster": return downloadWav("master.wav", _masterDb());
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

function attachMenu(engine, session) {
  if (typeof document === "undefined") return;
  var dd = _buildDropdown();
  MENU.forEach(function (g) {
    var btn = document.getElementById(g.group);
    if (!btn) return;
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      if (dd.style.display === "block" && dd.getAttribute("data-open") === g.group) {
        _hide(dd); dd.removeAttribute("data-open");
      } else {
        _showGroup(dd, g.group, btn); dd.setAttribute("data-open", g.group);
      }
    });
  });
  dd.addEventListener("click", function (e) {
    var t = e.target;
    if (!t || !t.getAttribute || !t.getAttribute("data-action")) return;
    e.stopPropagation();
    _hide(dd); dd.removeAttribute("data-open");
    runAction(t.getAttribute("data-action"), engine);
  });
  document.addEventListener("click", function () { _hide(dd); dd.removeAttribute("data-open"); });
  document.addEventListener("keydown", function (e) {
    var act = handleShortcut(e);
    if (!act) return;
    e.preventDefault();
    runAction(act, engine);
  });
  var inp = document.getElementById("btn-upload-json");
  if (inp && !inp.__menuBound) {
    inp.__menuBound = true;
    inp.addEventListener("change", function () {
      var f = inp.files && inp.files[0];
      if (!f) return;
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
  module.exports = { MENU: MENU, handleShortcut: handleShortcut, encodeWav: encodeWav, renderMix: renderMix, attachMenu: attachMenu };
}
