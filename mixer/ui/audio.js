"use strict";
/* mixer/ui/audio.js — Web Audio playback bound to index.html ids:
   btn-play, btn-pause, btn-stop, ab-a, ab-b, track-1-level, track-1-pan,
   track-1-mute, track-1-solo, track-1-meter, master-meter, time-display,
   load-audio, toast (R-046).
   Page Track 1 is engine track 0. No deps, no imports. */
const AudioEngine = {
  ctx: null, master: null, analyser: null, tracks: {},
  sources: [], isPlaying: false, _pos: 0, _startCtx: 0, _raf: 0, _ab: "A",
  ensureCtx() {
    if (this.ctx) return this.ctx;
    const AC = typeof AudioContext !== "undefined" ? AudioContext
      : typeof webkitAudioContext !== "undefined" ? webkitAudioContext : null;
    if (!AC) return null;
    this.ctx = new AC();
    this.master = this.ctx.createGain();
    this.analyser = this.ctx.createAnalyser(); this.analyser.fftSize = 512;
    this.master.connect(this.analyser); this.analyser.connect(this.ctx.destination);
    return this.ctx;
  },
  _track(i) {
    return this.tracks[i] || (this.tracks[i] = { buffer: null, bufferB: null, gain: null, pan: null,
      analyser: null, levelDb: -6, panVal: 0, mute: false, solo: false, ab: "A", source: null });
  },
  _ensureChain(i) {
    const t = this._track(i);
    if (this.ctx && !t.gain) {
      t.gain = this.ctx.createGain();
      t.chainEnabled = t.chainEnabled !== false;
      t.chainFilter = null;
      try { if (this.ctx.createBiquadFilter) {
        t.chainFilter = this.ctx.createBiquadFilter();
        t.chainFilter.type = "peaking";
        t.chainFilter.frequency.value = 3000;
        t.chainFilter.Q.value = 1.0;
        t.chainFilter.gain.value = t.chainEnabled ? 6 : 0;
      } } catch (e) { t.chainFilter = null; }
      t.pan = this.ctx.createStereoPanner ? this.ctx.createStereoPanner() : this.ctx.createGain();
      t.analyser = this.ctx.createAnalyser(); t.analyser.fftSize = 256;
      if (t.chainFilter) { t.gain.connect(t.chainFilter); t.chainFilter.connect(t.pan); }
      else t.gain.connect(t.pan);
      t.pan.connect(t.analyser); t.analyser.connect(this.master);
    }
    if (t.gain) t.gain.gain.value = this._gainValue(t);
    if (t.pan && this.ctx.createStereoPanner) t.pan.pan.value = t.panVal;
    return t;
  },
  _gainValue(t) {
    if (this.audible().indexOf(t) === -1) return 0;
    return Math.pow(10, Math.max(-60, Math.min(6, t.levelDb)) / 20);
  },
  _apply(i) { return this._ensureChain(i); },
  _applyAll() { Object.keys(this.tracks).forEach(k => this._apply(Number(k))); },
  setTrackBuffer(i, buffer) { this._track(i).buffer = buffer || null; if (this.ctx) this._apply(i); },
  setChainEnabled(i, step, enabled) { const t = this._track(i); t.chainEnabled = !!enabled; this._ensureChain(i); if (t.chainFilter) t.chainFilter.gain.value = t.chainEnabled ? 6 : 0; return t.chainEnabled; },
  getChain(i) { const t = this._track(i); const on = t.chainEnabled !== false; return [{label:"EQ",enabled:on},{label:"Comp",enabled:on},{label:"Sat",enabled:on}]; },
  setTrackBufferB(i, b) {
    this._track(i).bufferB = b || null;
    if (this.ctx && this.isPlaying) this._restartSources();
  },
  setLevel(t, db) { this._track(t).levelDb = Number(db) || 0; this._applyAll(); },
  setPan(t, v) { this._track(t).panVal = Math.max(-1, Math.min(1, Number(v) || 0)); this._applyAll(); },
  setMute(t, b) { this._track(t).mute = !!b; this._applyAll(); },
  setSolo(t, b) { this._track(t).solo = !!b; this._applyAll(); },
  setAB(which) {
    this._ab = which === "B" ? "B" : "A";
    Object.keys(this.tracks).forEach(k => { this.tracks[k].ab = this._ab; this._apply(Number(k)); });
    if (this.ctx && this.isPlaying) this._restartSources();
  },
  audible() { // solo overrides mute: any solo -> only solo tracks heard
    const list = Object.keys(this.tracks).map(Number).sort((a, b) => a - b).map(k => this.tracks[k]);
    const anySolo = list.some(t => t.solo);
    return list.filter(t => (anySolo ? t.solo : !t.mute));
  },
  _duration() { // longest loaded buffer (A or B) across tracks, seconds
    return Object.values(this.tracks).reduce((m, t) => Math.max(m,
      t.buffer ? t.buffer.duration : 0, t.bufferB ? t.bufferB.duration : 0), 0);
  },
  position() { // clamped to [0, duration]
    const raw = this.ctx && this.isPlaying ? this._pos + (this.ctx.currentTime - this._startCtx) : this._pos;
    const dur = this._duration();
    return dur > 0 ? Math.max(0, Math.min(dur, raw)) : Math.max(0, raw);
  },
  _startSources() {
    Object.keys(this.tracks).forEach(k => {
      const t = this.tracks[k]; if (!t.buffer && !t.bufferB) return;
      const buffer = (t.ab === "B" && t.bufferB) ? t.bufferB : t.buffer;
      if (!buffer) return;
      this._ensureChain(Number(k));
      let src; try { src = this.ctx.createBufferSource(); } catch (e) { return; }
      src.buffer = buffer; src.connect(t.gain);
      src.start(0, Math.max(0, Math.min(this._pos, buffer.duration - 0.001)));
      t.source = src; this.sources.push(src);
    });
  },
  _stopSources() {
    this.sources.forEach(s => { try { s.stop(); } catch (e) {} });
    this.sources = []; Object.values(this.tracks).forEach(t => { t.source = null; });
  },
  _restartSources() { // re-create sources from the current playhead (live A/B switch, buffer swap)
    this._pos = this.position(); this._startCtx = this.ctx.currentTime;
    const dur = this._duration();
    if (dur > 0 && this._pos >= dur) this._pos = 0; // at end: restart instead of starting silent past end
    this._stopSources(); this._startSources();
  },
  play() {
    if (this.isPlaying || !this.ensureCtx()) return;
    const done = () => {
      if (this.isPlaying) return;
      this._startCtx = this.ctx.currentTime; this._startSources();
      this.isPlaying = true; this._loop();
    };
    const r = this.ctx.resume ? this.ctx.resume() : null;
    if (r && r.then) r.then(done, done); else done();
  },
  pause() {
    if (!this.isPlaying) return;
    this._pos = this.position(); this._stopSources(); this.isPlaying = false;
    if (this.ctx && this.ctx.suspend) this.ctx.suspend();
    cancelAnimationFrame(this._raf); this._updateUI();
  },
  stop() {
    this._stopSources(); this.isPlaying = false; this._pos = 0;
    if (this.ctx && this.ctx.suspend) this.ctx.suspend();
    cancelAnimationFrame(this._raf); this._updateUI();
  },
  _rms(a) {
    if (!a || !a.getFloatTimeDomainData) return 0;
    const buf = new Float32Array(a.fftSize || 512); a.getFloatTimeDomainData(buf);
    let sum = 0; for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
    return Math.sqrt(sum / (buf.length || 1));
  },
  _setMeter(id, rms) {
    if (typeof document === "undefined") return;
    const el = document.getElementById(id), fill = el && el.firstElementChild;
    if (fill) fill.style.width = Math.round(Math.min(1, rms * 2) * 100) + "%";
  },
  _updateUI() {
    if (typeof document === "undefined") return;
    const td = document.getElementById("time-display");
    if (td) {
      const s = Math.floor(this.position());
      td.textContent = Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
    }
    this._setMeter("track-1-meter", this._rms(this.tracks[0] && this.tracks[0].analyser));
    this._setMeter("master-meter", this._rms(this.analyser));
  },
  _loop() {
    if (!this.isPlaying) return;
    const dur = this._duration();
    if (dur > 0 && this.position() >= dur) { // reached end: stop, keep position at duration
      this._pos = dur; this._stopSources(); this.isPlaying = false;
      cancelAnimationFrame(this._raf); this._updateUI(); return;
    }
    this._updateUI(); this._raf = requestAnimationFrame(() => this._loop());
  },
};
/* Session sync helpers (R-046 rerun fixes, defect 1-2):
   page Track 1 is engine track 0, but session tracks are addressed by real id
   ("track-1"), never by number. Every helper is a no-op without a session and
   can never throw into the engine call that precedes it. */
function _track1Id() {
  var s = (typeof window !== "undefined") ? window.__session : null;
  if (s && s.tracks && s.tracks[0] && s.tracks[0].id) return s.tracks[0].id;
  return "track-1";
}
function syncSessionAB(which) {
  try {
    var s = (typeof window !== "undefined") ? window.__session : null;
    var S = (typeof window !== "undefined" && window.Session) ? window.Session : null;
    if (!s) return;
    if (S && typeof S.setAB === "function") S.setAB(s, which); /* sets state.ab + undo */
    if (!s.master) s.master = { levelDb: 0, pan: 0, ab: which, fineTune: {} };
    s.master.ab = which;
  } catch (err) {}
}
if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", () => {
  const $ = id => document.getElementById(id);
  const on = (id, ev, fn) => { const el = $(id); if (el) el.addEventListener(ev, fn); };
  on("btn-play", "click", () => AudioEngine.play());
  on("btn-pause", "click", () => AudioEngine.pause());
  on("btn-stop", "click", () => AudioEngine.stop());
  on("ab-a", "click", () => { AudioEngine.setAB("A"); syncSessionAB("A"); });
  on("ab-b", "click", () => { AudioEngine.setAB("B"); syncSessionAB("B"); });
  on("track-1-level", "input", e => {
    const db = (Number(e.target.value) - 100) / 5;
    AudioEngine.setLevel(0, db);
    if (typeof window !== "undefined" && window.__session && window.Session) try { window.Session.setTrackLevel(window.__session, _track1Id(), db); } catch (err) {}
  });
  on("track-1-pan", "input", e => {
    const pan = Number(e.target.value) / 100;
    AudioEngine.setPan(0, pan);
    if (typeof window !== "undefined" && window.__session && window.Session) try { window.Session.setTrackPan(window.__session, _track1Id(), pan); } catch (err) {}
  });
  on("track-1-mute", "click", () => { const t = AudioEngine._track(0); AudioEngine.setMute(0, !t.mute); });
  on("track-1-solo", "click", () => { const t = AudioEngine._track(0); AudioEngine.setSolo(0, !t.solo); });
  async function loadAudioFile(file) {
    const toast = $("toast");
    const setToast = text => { if (toast) toast.textContent = text; };
    if (!file) return;
    const name = file.name || "audio";
    try {
      const ctx = AudioEngine.ensureCtx();
      if (!ctx) { setToast("Audio not supported"); return; }
      const buffer = await ctx.decodeAudioData(await file.arrayBuffer());
      AudioEngine.setTrackBuffer(0, buffer);
      const sn = $("session-name");
      if (sn) sn.textContent = "session: " + name;
      setToast("Loaded " + name + ", " + buffer.duration.toFixed(1) + "s");
    } catch (e) { setToast("Could not load " + name); }
  }
  if (typeof window !== "undefined") window.loadAudioFile = loadAudioFile;
  on("load-audio", "change", e => {
    const file = e.target.files && e.target.files[0];
    if (file) loadAudioFile(file);
  });
  AudioEngine._updateUI();
});
// R-028: expose chain globals for waveform.js (loaded before audio.js; guards use them at runtime)
if (typeof window !== "undefined") {
  window.setChainEnabled = (i, step, enabled) => AudioEngine.setChainEnabled(i, step, enabled);
  window.getChain = (i) => AudioEngine.getChain(i);
}
if (typeof module !== "undefined" && module.exports) module.exports = { AudioEngine };
