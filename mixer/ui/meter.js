"use strict";
/* mixer/ui/meter.js — level meters for mixer/ui/index.html.
   Meter elements: div#track-1-meter, div#master-meter,
   div#master-meter-l, div#master-meter-r, each with a child div fill.
   Engine shape (see mixer/ui/audio.js): engine.tracks[0].analyser for
   page Track 1 (engine track 0), engine.analyser for the master bus.
   No deps, no external URLs. No DOM access at load time in Node. */

var _timer = null;
var _raf = 0;
var _running = false;

function rmsFromAnalyser(analyser) {
  if (!analyser || typeof analyser.getFloatTimeDomainData !== "function") return 0;
  var size = analyser.fftSize > 0 && isFinite(analyser.fftSize) ? analyser.fftSize | 0 : 512;
  var buf;
  try {
    buf = new Float32Array(size);
    analyser.getFloatTimeDomainData(buf);
  } catch (e) { return 0; }
  var sum = 0;
  for (var i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
  var rms = Math.sqrt(sum / (buf.length || 1));
  return isFinite(rms) ? rms : 0;
}

function peakHold(values) {
  if (values == null) return 0;
  if (typeof values === "number") return isFinite(values) ? values : 0;
  var max = -Infinity, seen = false, i, v;
  try {
    if (typeof values.length === "number") {
      for (i = 0; i < values.length; i++) {
        v = Number(values[i]);
        if (isFinite(v)) { seen = true; if (v > max) max = v; }
      }
    } else if (typeof values[Symbol.iterator] === "function") {
      for (var it = values[Symbol.iterator](), step; !(step = it.next()).done;) {
        v = Number(step.value);
        if (isFinite(v)) { seen = true; if (v > max) max = v; }
      }
    }
  } catch (e) { return seen ? max : 0; }
  return seen ? max : 0;
}

function _firstTrackAnalyser(engine) {
  try {
    if (!engine || !engine.tracks) return null;
    var t = engine.tracks[0] != null ? engine.tracks[0] : engine.tracks["0"];
    if (!t) return null;
    return t.analyser || t; // t may itself be an analyser in minimal fakes
  } catch (e) { return null; }
}

function _setFill(id, rms) {
  if (typeof document === "undefined" || !document.getElementById) return;
  var el = document.getElementById(id);
  if (!el) return;
  var fill = el.firstElementChild || (el.querySelector && el.querySelector("div")) ||
    (el.children && el.children[0]) || el;
  if (!fill || !fill.style) return;
  var r = isFinite(rms) && rms > 0 ? rms : 0;
  fill.style.width = Math.round(Math.min(1, r * 2) * 100) + "%";
}

function updateMeters(engine) {
  var zero = { track: 0, master: 0, left: 0, right: 0 };
  if (!engine) return zero;
  var trackRms = rmsFromAnalyser(_firstTrackAnalyser(engine));
  var masterAnalyser = engine.analyser || engine.masterAnalyser || null;
  var masterRms = rmsFromAnalyser(masterAnalyser);
  // Stereo split: use per-channel analysers if the engine provides them,
  // otherwise a documented approximation of the mono master RMS.
  var lAn = engine.analyserL || engine.leftAnalyser || engine.masterL || null;
  var rAn = engine.analyserR || engine.rightAnalyser || engine.masterR || null;
  var leftRms = lAn ? rmsFromAnalyser(lAn) : masterRms * 0.9;
  var rightRms = rAn ? rmsFromAnalyser(rAn) : masterRms * 0.8;
  if (typeof document !== "undefined") {
    _setFill("track-1-meter", trackRms);
    _setFill("master-meter", masterRms);
    _setFill("master-meter-l", leftRms);
    _setFill("master-meter-r", rightRms);
  }
  return { track: trackRms, master: masterRms, left: leftRms, right: rightRms };
}

function startMeterLoop(engine, intervalMs) {
  if (typeof document === "undefined") return null; // no DOM in Node
  stopMeterLoop();
  var tick = function () { try { updateMeters(engine); } catch (e) {} };
  tick();
  if (typeof intervalMs === "number" && isFinite(intervalMs) && intervalMs > 0 &&
      typeof setInterval !== "undefined") {
    _timer = setInterval(tick, intervalMs);
    _running = true;
    return _timer;
  }
  if (typeof requestAnimationFrame === "function") {
    _running = true;
    var loop = function () { if (!_running) return; tick(); _raf = requestAnimationFrame(loop); };
    _raf = requestAnimationFrame(loop);
    return _raf;
  }
  if (typeof setInterval !== "undefined") {
    _timer = setInterval(tick, 100);
    _running = true;
    return _timer;
  }
  return null;
}

function stopMeterLoop() {
  _running = false;
  if (_timer !== null && typeof clearInterval !== "undefined") {
    try { clearInterval(_timer); } catch (e) {}
    _timer = null;
  }
  if (_raf && typeof cancelAnimationFrame !== "undefined") {
    try { cancelAnimationFrame(_raf); } catch (e) {}
  }
  _raf = 0;
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { rmsFromAnalyser: rmsFromAnalyser, peakHold: peakHold,
    updateMeters: updateMeters, startMeterLoop: startMeterLoop, stopMeterLoop: stopMeterLoop };
}
