"use strict";
/* mixer/ui/waveform.js — per-track waveform canvas + playhead.
   Container: div#track-1-wave (index.html). Buffer source:
   AudioEngine.tracks[0].buffer, position: AudioEngine.position() (sec).
   No deps, no external URLs, no DOM access at load in Node. */

function _channelData(buffer) {
  if (!buffer || typeof buffer.getChannelData !== "function") return null;
  var n = buffer.numberOfChannels || 1;
  var data = null;
  try { data = buffer.getChannelData(0); } catch (e) { data = null; }
  if ((!data || !data.length) && n > 1) {
    try { data = buffer.getChannelData(1); } catch (e) { data = null; }
  }
  return data && data.length ? data : null;
}

function drawWaveform(canvas, buffer, posSec) {
  if (!canvas || typeof canvas.getContext !== "function") return 0;
  var w = canvas.width || canvas.clientWidth || 0;
  var h = canvas.height || canvas.clientHeight || 0;
  if (!w || !h) return 0;
  var ctx = null;
  try { ctx = canvas.getContext("2d"); } catch (e) { ctx = null; }
  if (!ctx || typeof ctx.fillRect !== "function") return 0;

  ctx.fillStyle = "#22262e";
  ctx.fillRect(0, 0, w, h);

  var data = _channelData(buffer);
  if (!data) return 0;

  var len = data.length;
  var mid = h / 2;
  ctx.fillStyle = "#4fb3ff";
  for (var x = 0; x < w; x++) {
    var start = Math.floor((x / w) * len);
    var end = Math.floor(((x + 1) / w) * len);
    if (end <= start) end = Math.min(len, start + 1);
    var min = 1, max = -1;
    for (var i = start; i < end; i++) {
      var v = data[i];
      if (v < min) min = v;
      if (v > max) max = v;
    }
    if (max < -1) max = -1;
    if (min > 1) min = 1;
    var top = (1 - Math.max(min, max)) * mid; // placeholder, refined below
    // peaks span from max (top) to min (bottom) around the centre line
    var yTop = mid - max * mid;
    var yBot = mid - min * mid;
    if (yBot < yTop) { var t = yTop; yTop = yBot; yBot = t; }
    var hh = Math.max(1, yBot - yTop);
    ctx.fillRect(x, yTop, 1, hh);
    void top;
  }

  var duration = (buffer && buffer.duration) || 0;
  var pos = Number(posSec) || 0;
  var px = duration > 0 ? Math.max(0, Math.min(1, pos / duration)) * w : 0;
  ctx.fillStyle = "#ffffff";
  if (typeof ctx.beginPath === "function" && typeof ctx.moveTo === "function" &&
      typeof ctx.lineTo === "function" && typeof ctx.stroke === "function") {
    ctx.beginPath();
    ctx.moveTo(px, 0);
    ctx.lineTo(px, h);
    ctx.stroke();
  }
  ctx.fillRect(px, 0, 1, h);
  return w;
}

function _call(fn, fallback) {
  if (typeof fn === "function") {
    try { return fn(); } catch (e) { return fallback; }
  }
  return fn === undefined || fn === null ? fallback : fn;
}

function attachWaveform(container, getBuffer, getPos) {
  if (typeof document === "undefined" || !container) return null;
  var canvas = document.createElement("canvas");
  canvas.width = container.clientWidth || 300;
  canvas.height = container.clientHeight || 48;
  canvas.style.width = "100%";
  canvas.style.height = "100%";
  canvas.style.display = "block";
  if (typeof container.appendChild === "function") container.appendChild(canvas);

  var raf = 0;
  var stopped = false;
  function draw() {
    if (container.clientWidth && canvas.width !== container.clientWidth) {
      canvas.width = container.clientWidth;
    }
    if (container.clientHeight && canvas.height !== container.clientHeight) {
      canvas.height = container.clientHeight;
    }
    drawWaveform(canvas, _call(getBuffer, null), _call(getPos, 0));
  }
  function tick() {
    if (stopped) return;
    draw();
    if (typeof requestAnimationFrame !== "undefined") {
      raf = requestAnimationFrame(tick);
    }
  }
  draw();
  if (typeof requestAnimationFrame !== "undefined") raf = requestAnimationFrame(tick);
  canvas.stop = function () {
    stopped = true;
    if (typeof cancelAnimationFrame !== "undefined" && raf) cancelAnimationFrame(raf);
  };
  canvas.destroy = canvas.stop;
  canvas.draw = draw;
  return canvas;
}


/* R-042: bind every AudioEngine track to its #track-N-wave container.
   Page Track 1 is engine track 0, so container index is track index + 1.
   Redraws when the track buffer object changes (setTrackBuffer swaps it).
   No-op without DOM/AudioEngine (Node/tests): no DOM access at load. */
function attachAllWaveforms(engine) {
  if (typeof document === "undefined" || typeof window === "undefined") return [];
  var eng = engine || (typeof AudioEngine !== "undefined" ? AudioEngine : null);
  if (!eng || !eng.tracks) return [];
  var handles = [];
  /* AudioEngine.tracks is a sparse object keyed by track index (0,1,2,...),
     not an array — iterate its own keys, sorted, and map engine index i
     to page container #track-(i+1)-wave (Page Track 1 is engine track 0).
     Track 1 is already bound by index.html's inline script, so skip any
     container that already has a canvas (avoids a second playhead/canvas). */
  /* Tracks are sparse; fall back to 0..2 (the three .track rows) so
     containers are bound before any buffer is injected. Missing engine
     track objects are tolerated by attachWaveform (buffer = null). */
  var keys = Object.keys(eng.tracks);
  if (keys.length === 0) keys = ["0", "1", "2"];
  for (var k = 0; k < keys.length; k++) {
    var idx = Number(keys[k]);
    if (!isFinite(idx)) continue;
    var container = document.getElementById("track-" + (idx + 1) + "-wave");
    if (!container) continue;
    if (container.querySelector && container.querySelector("canvas")) continue;
    var handle = attachWaveform(
      container,
      function (i) { return function () { var t = eng.tracks[i]; return t && t.buffer; }; }(idx),
      function () { return typeof eng.position === "function" ? eng.position() : 0; }
    );
    if (handle) handles.push(handle);
  }
  return handles;
}

if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
  document.addEventListener("DOMContentLoaded", function () {
    try {
      /* waveform.js loads before audio.js, so AudioEngine may not exist yet;
         index.html assigns window.AudioEngine in its own listener. Poll
         briefly until the engine is present, then bind tracks 2..n. */
      var tries = 0;
      (function boot() {
        if (typeof AudioEngine !== "undefined") { attachAllWaveforms(AudioEngine); return; }
        if (++tries < 50 && typeof setTimeout === "function") setTimeout(boot, 50);
      })();
    } catch (e) { /* never surface console errors from waveform boot */ }
  });
}

if (typeof window !== "undefined") {
  window.drawWaveform = drawWaveform;
  window.attachWaveform = attachWaveform;
  window.attachAllWaveforms = attachAllWaveforms;
}
if (typeof module !== "undefined" && module.exports) {
  module.exports = { drawWaveform: drawWaveform, attachWaveform: attachWaveform, attachAllWaveforms: attachAllWaveforms };
}
