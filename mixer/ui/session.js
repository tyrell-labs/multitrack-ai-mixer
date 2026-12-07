"use strict";
/* mixer/ui/session.js — session state for R-043 (open/save/reopen/export) and
   R-028 (interface state). In-memory only: tracks with levels/pans, master, A/B
   + fine-tune sinks, ui selection, undo/redo stacks. Open/save/export go through
   JSON strings here; file/download/DOM stay with the page. No deps, no external
   URLs, no DOM access at load (Node-safe, like waveform.js/meter.js). Track shape
   matches audio.js engines: {id,name,levelDb,pan,mute,solo}. State:
   {version,name,tracks:[...],master:{levelDb,pan,ab,fineTune:{sinkId:value}},
   ui:{selection},undoStack:[],redoStack:[]}. API: createSession, saveSession,
   loadSession (throws "invalid JSON: ..."/"missing field: ..."), snapshot,
   restore, undo/redo (->false when empty), helpers getTracks/setTracks/
   setTrackLevel/setTrackPan/setMasterLevel/setAB, validate, throwIfInvalid,
   SessionStore. Node guard: typeof module !== "undefined". */
(function (root) {
var SESSION_VERSION = 1;
function _isObj(v) { return v !== null && typeof v === "object" && !Array.isArray(v); }
function _clone(v) { return v === undefined ? undefined : JSON.parse(JSON.stringify(v)); }
function _stacks(s) {
  if (!Array.isArray(s.undoStack)) s.undoStack = [];
  if (!Array.isArray(s.redoStack)) s.redoStack = [];
}
function _track(t, i) {
  var tr = _isObj(t) ? t : {};
  return { id: tr.id !== undefined ? tr.id : "track-" + (i + 1),
    name: typeof tr.name === "string" ? tr.name : "Track " + (i + 1),
    levelDb: Number.isFinite(Number(tr.levelDb)) ? Number(tr.levelDb) : 0,
    pan: Number.isFinite(Number(tr.pan)) ? Number(tr.pan) : 0, mute: Boolean(tr.mute), solo: Boolean(tr.solo) };
}
function _defaultState(tracks, name) {
  var list = Array.isArray(tracks) ? tracks : (tracks && tracks.tracks) ? tracks.tracks : [{ name: "Track 1" }];
  var s = { version: SESSION_VERSION, name: typeof name === "string" ? name : "untitled session",
    tracks: list.map(_track), master: { levelDb: 0, pan: 0, ab: "A", fineTune: {} },
    ui: { selection: list.length ? list[0].name : "" }, undoStack: [], redoStack: [] };
  _stacks(s);
  return s;
}
function createSession(tracks, name) { return _defaultState(tracks, name); }
function snapshot(state) { /* pure: detached data clone, stacks excluded */
  var data = _clone(state);
  delete data.undoStack; delete data.redoStack; delete data.undo; delete data.redo;
  return data;
}
function pushUndo(state) { /* internal checkpoint: next undo() returns to now */
  _stacks(state); state.undoStack.push(snapshot(state)); state.redoStack = [];
  return state;
}
function restore(state, snap) { /* replace state data with snap; record undo */
  if (!_isObj(state)) throw new Error("restore(state, snap): state must be an object");
  if (!_isObj(snap)) throw new Error("restore(state, snap): snapshot must be an object");
  _stacks(state);
  state.undoStack.push(snapshot(state)); state.redoStack = [];
  Object.keys(state).forEach(function (k) { if (!/^(undoStack|redoStack|undo|redo)$/.test(k)) delete state[k]; });
  Object.keys(snap).forEach(function (k) { if (!/^(undoStack|redoStack|undo|redo)$/.test(k)) state[k] = _clone(snap[k]); });
  _stacks(state);
  return state;
}
function _apply(state, snap) { /* swap data for snap, keep both stacks untouched */
  Object.keys(state).forEach(function (k) { if (!/^(undoStack|redoStack)$/.test(k)) delete state[k]; });
  Object.keys(snap).forEach(function (k) { if (!/^(undoStack|redoStack)$/.test(k)) state[k] = _clone(snap[k]); });
}
function undo(state) {
  if (!_isObj(state)) throw new Error("undo(state): state must be an object");
  _stacks(state);
  var snap = state.undoStack.pop();
  if (!snap) return false;
  state.redoStack.push(snapshot(state));
  _apply(state, snap);
  return true;
}
function redo(state) {
  if (!_isObj(state)) throw new Error("redo(state): state must be an object");
  _stacks(state);
  var snap = state.redoStack.pop();
  if (!snap) return false;
  state.undoStack.push(snapshot(state));
  _apply(state, snap);
  return true;
}
function saveSession(state) { /* -> JSON string (the export artefact) */
  if (!_isObj(state)) throw new Error("saveSession: expected a state object with tracks");
  var data = snapshot(state);
  if (!Array.isArray(data.tracks) || !data.tracks.length) throw new Error("missing field: tracks must be a non-empty array");
  data.tracks.forEach(function (t, i) { if (!t || !t.name) throw new Error("missing field: tracks[" + i + "].name"); });
  if (!Number.isFinite(data.version)) data.version = SESSION_VERSION;
  return JSON.stringify(data);
}
function loadSession(json) { /* JSON string -> state (throws on invalid JSON / missing fields) */
  var data;
  try { data = typeof json === "string" ? JSON.parse(json) : json; }
  catch (e) { throw new Error("invalid JSON: " + e.message); }
  if (!_isObj(data)) throw new Error("missing field: tracks (session must be an object)");
  if (!Array.isArray(data.tracks)) throw new Error("missing field: tracks must be an array");
  if (!data.tracks.length) throw new Error("missing field: tracks (must be non-empty)");
  data.tracks.forEach(function (t, i) { if (!t || !t.name) throw new Error("missing field: tracks[" + i + "].name"); });
  if (data.version !== undefined && data.version !== SESSION_VERSION) throw new Error("unsupported session version: " + data.version);
  var state = _defaultState(data.tracks, data.name);
  state.version = SESSION_VERSION;
  Object.keys(data).forEach(function (k) { /* restore every top-level field... */
    if (!/^(tracks|version|undoStack|redoStack|undo|redo)$/.test(k)) state[k] = _clone(data[k]);
  });
  _stacks(state); /* ...and start over with fresh, empty undo/redo stacks */
  return state;
}
function validate(state) { /* friendlier loadSession without parsing */
  try { loadSession(saveSession(state)); return true; }
  catch (e) { return false; }
}
function throwIfInvalid(json) { return loadSession(json); } /* alias: validates/loads */
function getTracks(store) {
  if (!_isObj(store)) return [];
  _stacks(store); return Array.isArray(store.tracks) ? store.tracks : [];
}
function _edit(store, fn) { _stacks(store); pushUndo(store); return fn(store); }
function setTracks(store, tracks) {
  if (!Array.isArray(tracks)) throw new Error("setTracks: tracks must be an array");
  _edit(store, function (st) { st.tracks = tracks.map(_track); });
  return store;
}
function _findTrack(store, id) {
  var t = getTracks(store).filter(function (tr) { return String(tr.id) === String(id); })[0];
  if (!t) throw new Error("setTrack: no track with id " + id);
  return t;
}
function setTrackLevel(store, id, levelDb) {
  var tr = _findTrack(store, id);
  _edit(store, function () { tr.levelDb = Number(levelDb); }); return tr;
}
function setTrackPan(store, id, pan) {
  var tr = _findTrack(store, id);
  _edit(store, function () { tr.pan = Number(pan); }); return tr;
}
function setMasterLevel(store, levelDb) {
  if (!_isObj(store)) throw new Error("setMasterLevel: bad store");
  _edit(store, function (st) {
    st.master = st.master || { levelDb: 0, pan: 0, ab: "A", fineTune: {} };
    st.master.levelDb = Number(levelDb);
  });
  return store.master;
}
function setAB(store, ab) {
  if (ab !== "A" && ab !== "B") throw new Error('setAB: ab must be "A" or "B"');
  _edit(store, function (st) { st.ab = ab; }); return ab;
}
function SessionStore(opts) { return createSession(opts); } /* alias: new SessionStore() */
var Session = { VERSION: SESSION_VERSION, SESSION_VERSION: SESSION_VERSION,
  createSession: createSession, saveSession: saveSession, loadSession: loadSession,
  snapshot: snapshot, restore: restore, undo: undo, redo: redo, getTracks: getTracks,
  setTracks: setTracks, setTrackLevel: setTrackLevel, setTrackPan: setTrackPan,
  setMasterLevel: setMasterLevel, setAB: setAB,
  validate: validate, throwIfInvalid: throwIfInvalid, SessionStore: SessionStore };
if (typeof module !== "undefined" && module.exports) module.exports = Session;
if (typeof window !== "undefined") window.Session = Session;
root.Session = Session; /* engine namespace, mirrors AudioEngine/waveform.js */
})(typeof window !== "undefined" ? window : this);
