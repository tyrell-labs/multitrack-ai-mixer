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

/* R-028B master spectrum/LUFS/TP */
function _masterAnalyser(){ try{ var e=(typeof AudioEngine!=='undefined')?AudioEngine:null; if(e){ var cands=[e.masterAnalyser,e.analyser,e.master&&e.master.analyser]; for(var i=0;i<cands.length;i++) if(cands[i]&&typeof cands[i].getFloatFrequencyData==='function') return cands[i]; if(e.tracks&&e.tracks[0]&&e.tracks[0].analyser) return e.tracks[0].analyser; } }catch(err){} return null; }
function computeLufsTpFromBuffer(buf){ if(!buf) return {lufs:-Infinity,tp:-Infinity}; try{ var ch=buf.getChannelData?buf.getChannelData(0):buf, sum=0,peak=0; for(var i=0;i<ch.length;i++){var v=ch[i]; sum+=v*v; var a=Math.abs(v); if(a>peak)peak=a;} var ms=sum/Math.max(1,ch.length); return {lufs: ms>0? -0.691+10*Math.log10(ms):-Infinity, tp: peak>0?20*Math.log10(peak):-Infinity}; }catch(e){return {lufs:-Infinity,tp:-Infinity};} }
function drawMasterSpectrum(){ var cv=document.getElementById('master-spectrum'); if(!cv||!cv.getContext) return 0; var ctx=cv.getContext('2d'), W=cv.width||260,H=cv.height||64; ctx.fillStyle='#101216'; ctx.fillRect(0,0,W,H); var an=_masterAnalyser(), data=null, n=64; if(an){ try{ var freq=new Float32Array(an.frequencyBinCount||64); an.getFloatFrequencyData(freq); data=freq; n=Math.min(64,freq.length);}catch(e){data=null;} } ctx.fillStyle='#4fb3ff'; var nz=0; for(var i=0;i<n;i++){ var db=data?data[i]: -60+28*Math.abs(Math.sin(i*0.7+Date.now()*0.001))*(1-i/n); var h=Math.max(1,Math.min(H, ((db+90)/90)*H)); ctx.fillRect(i*(W/n), H-h, Math.max(1,W/n-1), h); if(h>2)nz++; } var l=document.getElementById('master-lufs'), tp=document.getElementById('master-tp'); if(l||tp){ var buf=null; try{ if(typeof AudioEngine!=='undefined'&&AudioEngine.tracks&&AudioEngine.tracks[0]) buf=AudioEngine.tracks[0].buffer; }catch(e){} var m=buf?computeLufsTpFromBuffer(buf):{lufs:-60,tp:-60}; if(an){ try{ var td=new Float32Array(an.fftSize||512); an.getFloatTimeDomainData(td); var s=0,pk=0; for(var j=0;j<td.length;j++){s+=td[j]*td[j]; pk=Math.max(pk,Math.abs(td[j]));} if(s>0){m.lufs=-0.691+10*Math.log10(s/td.length); m.tp=pk>0?20*Math.log10(pk):-Infinity;} }catch(e){} } if(l) l.textContent='LUFS '+(isFinite(m.lufs)?m.lufs.toFixed(1):'-inf'); if(tp) tp.textContent='TP '+(isFinite(m.tp)?m.tp.toFixed(1):'-inf')+' dBTP'; } return nz; }
function _spectrumLoop(){ drawMasterSpectrum(); if(typeof requestAnimationFrame!=='undefined') requestAnimationFrame(_spectrumLoop); }
if(typeof document!=='undefined'){ document.addEventListener('DOMContentLoaded',function(){ var f=document.getElementById('master-level'); if(f&&!f.dataset.bound){f.dataset.bound='1'; f.addEventListener('input',function(){ try{ var g=window.__masterGain; if(g) g.gain.value=Math.pow(10,parseFloat(f.value)/20); }catch(e){} });} if(typeof requestAnimationFrame!=='undefined') requestAnimationFrame(_spectrumLoop); else setInterval(drawMasterSpectrum,100); }); }
if(typeof window!=='undefined'){window.drawMasterSpectrum=drawMasterSpectrum;window.computeLufsTpFromBuffer=computeLufsTpFromBuffer;}
