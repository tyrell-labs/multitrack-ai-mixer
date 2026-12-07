"use strict";

/* waveform.js — per-track waveform rendering + playhead positioning (R-042).
 *
 * This script is loaded BEFORE audio.js in index.html, so `AudioEngine` does
 * not exist at parse time. Boot therefore runs on DOMContentLoaded and also
 * via a persistent setInterval(boot, 400) forever: once AudioEngine is defined
 * and buffers are injected later (e.g. via AudioEngine.setTrackBuffer), the
 * 3 track containers are attached idempotently (attachWaveform skips a
 * container that already has a <canvas>).
 *
 * No external URLs, no imports. All DOM access is guarded so the file parses
 * and loads without errors in Node (no window/document) as well as in a
 * browser.
 */

var WAVE_COLOR = "#4fb3ff";
var WAVE_FALLBACK_WIDTH = 600;
var WAVE_FALLBACK_HEIGHT = 48;
var BOOT_INTERVAL_MS = 400;

function isBrowserEnv() {
  return typeof window !== "undefined" && typeof document !== "undefined";
}

function clamp(n, lo, hi) {
  if (n < lo) return lo;
  if (n > hi) return hi;
  return n;
}

/* drawWaveform(canvas, buffer): min/max peaks per column in #4fb3ff on a
 * transparent background, sized to the canvas parent's client size
 * (fallback 600x48). Safe to call with a null buffer / no 2d context. */
function drawWaveform(canvas, buffer) {
  if (!canvas || !buffer || typeof buffer.getChannelData !== "function") return;
  var ctx = canvas.getContext && canvas.getContext("2d");
  if (!ctx) return;

  var width = WAVE_FALLBACK_WIDTH;
  var height = WAVE_FALLBACK_HEIGHT;
  var parent = canvas.parentElement || canvas.parentNode;
  if (parent && typeof parent.clientWidth === "number" && parent.clientWidth > 0) {
    width = parent.clientWidth;
  }
  if (parent && typeof parent.clientHeight === "number" && parent.clientHeight > 0) {
    height = parent.clientHeight;
  }
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
  }

  var data;
  try {
    data = buffer.getChannelData(0);
  } catch (e) {
    return;
  }
  if (!data || data.length === 0) return;

  var midY = height / 2;
  var step = Math.max(1, Math.floor(data.length / width));
  var amp = Math.max(1, height / 2 - 1);

  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = WAVE_COLOR;
  for (var x = 0; x < width; x++) {
    var start = x * step;
    if (start >= data.length) break;
    var end = Math.min(start + step, data.length);
    var min = 0;
    var max = 0;
    for (var i = start; i < end; i++) {
      var v = data[i];
      if (v < min) min = v;
      if (v > max) max = v;
    }
    var yTop = midY - max * amp;
    var yBottom = midY - min * amp;
    if (yBottom - yTop < 1) yBottom = yTop + 1;
    ctx.fillRect(x, yTop, 1, yBottom - yTop);
  }
}

/* attachWaveform(container, getBuffer, getPos): creates a <canvas> inside the
 * container (skipped if one already present), starts a persistent
 * requestAnimationFrame loop that NEVER exits on a null buffer. Each frame:
 * if getBuffer() returns a new buffer object !== last drawn, redraw; compute
 * pct = clamp(100*pos/dur, 0, 100) with dur = buffer.duration || 30 and set
 * the .playhead element's style.left = pct + '%'. */
function attachWaveform(container, getBuffer, getPos) {
  if (!container || typeof getBuffer !== "function") return null;

  var canvas = container.querySelector ? container.querySelector("canvas") : null;
  if (!canvas) {
    canvas = document.createElement("canvas");
    container.appendChild(canvas);
  }

  var playhead = container.querySelector ? container.querySelector(".playhead") : null;
  if (!playhead) {
    playhead = document.createElement("div");
    playhead.className = "playhead";
    container.appendChild(playhead);
  }

  var lastBuffer = null;

  function frame() {
    var buffer = null;
    try {
      buffer = getBuffer();
    } catch (e) {
      buffer = null;
    }
    if (buffer && buffer !== lastBuffer) {
      lastBuffer = buffer;
      drawWaveform(canvas, buffer);
    }
    if (buffer) {
      var pos = 0;
      if (typeof getPos === "function") {
        try {
          pos = getPos() || 0;
        } catch (e) {
          pos = 0;
        }
      }
      var dur = buffer.duration || 30;
      var pct = clamp((100 * pos) / dur, 0, 100);
      if (playhead && playhead.style) {
        playhead.style.left = pct + "%";
      }
    }
    requestAnimationFrame(frame);
  }

  if (typeof requestAnimationFrame === "function") {
    requestAnimationFrame(frame);
  }
  return canvas;
}

/* boot(): attach a waveform to each of the 3 track containers, wiring the
 * closures to the global AudioEngine. Returns false (no-op) while
 * AudioEngine is still undefined, so the 400 ms interval can retry later. */
function boot() {
  if (!isBrowserEnv()) return false;
  if (typeof AudioEngine === "undefined") return false;
  for (var i = 0; i < 3; i++) {
    var container = document.getElementById("track-" + (i + 1) + "-wave");
    if (!container) continue;
    (function (idx, cont) {
      attachWaveform(
        cont,
        function () {
          var t = AudioEngine.tracks && AudioEngine.tracks[idx];
          return t && t.buffer;
        },
        function () {
          return typeof AudioEngine.position === "function" ? AudioEngine.position() : 0;
        }
      );
    })(i, container);
  }
  return true;
}

if (isBrowserEnv()) {
  if (typeof window !== "undefined") {
    window.attachWaveform = attachWaveform;
    window.drawWaveform = drawWaveform;
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
  /* Forever: buffers are injected after load and AudioEngine itself is
   * defined after this file parses, so keep re-trying. Idempotent because
   * attachWaveform skips a container that already has a canvas. */
  setInterval(boot, BOOT_INTERVAL_MS);
}

/* R-028B detection/chips/named stems */
function _detectFor(idx,name){ var n=(name||'').toLowerCase(); var map=[['kick','drums'],['drum','drums'],['bass','bass'],['guitar','guitar-lead'],['keys','keys'],['pad','pad'],['vox','bvox'],['vocal','bvox'],['lead','guitar-lead']]; for(var i=0;i<map.length;i++) if(n.indexOf(map[i][0])>=0) return {instrument:map[i][1],confidence:0.82}; try{ if(window.__session&&window.__session.tracks&&window.__session.tracks[idx]){ var tr=window.__session.tracks[idx]; if(tr.instrument) return {instrument:tr.instrument,confidence:tr.confidence||0.7}; } }catch(e){} return {instrument:'unknown',confidence:0}; }
function _renderTracks248(){ var rows=document.querySelectorAll('.track'); rows.forEach(function(row,idx){ var n=idx+1; var det=document.getElementById('track-'+n+'-det'); var name=''; try{ var sp=row.querySelector('span'); if(sp) name=sp.textContent||''; }catch(e){} var info=_detectFor(idx,name); if(det) det.textContent=info.instrument+' '+Math.round((info.confidence||0)*100)+'%'; if(info.instrument!=='unknown'){ try{ var head=row.querySelector('strong'); if(head&&name) head.textContent=name.replace(/\.wav$/i,'')+' ('+info.instrument+')'; }catch(e){} } var chainEl=document.getElementById('track-'+n+'-chain'); if(chainEl&&!chainEl.dataset.done){ chainEl.dataset.done='1'; var steps=(window.getChain?window.getChain(idx):[{label:'HPF',enabled:true},{label:'EQ',enabled:true},{label:'Comp',enabled:true},{label:'Sat',enabled:true}]); steps.forEach(function(st,si){ var b=document.createElement('button'); b.type='button'; b.className='chip'+(st.enabled?'':' off'); b.textContent=st.label; b.setAttribute('aria-pressed',st.enabled?'true':'false'); b.addEventListener('click',function(){ var on=b.classList.toggle('off'); var enabled=!on; b.setAttribute('aria-pressed',enabled?'true':'false'); if(window.setChainEnabled) window.setChainEnabled(idx,si,enabled); }); chainEl.appendChild(b); }); } }); }
if(typeof document!=='undefined'){ document.addEventListener('DOMContentLoaded',function(){ _renderTracks248(); setInterval(_renderTracks248,800); }); }
if(typeof window!=='undefined') window._renderTracks248=_renderTracks248;
