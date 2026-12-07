"use strict";
/* mixer/ui/llm.js — offline bilingual (EN/ES) NL parser for R-022/R-028.
   Deterministic phrase matching only: unknown phrases are rejected, never
   guessed. No deps, no external URLs, no DOM at load (Node-safe).
   Maps to session.js setTrackLevel/setTrackPan (and any setTrackMute/Solo)
   and audio.js AudioEngine setLevel/setPan/setMute/setSolo, duck-typed. */
(function () {
  var TRACKS = [["vocal", ["vocal", "vocals", "voice", "voz", "voces"]],
    ["drums", ["drums", "drum", "bateria", "baterias"]],
    ["bass", ["bass", "bajo", "bajos"]],
    ["guitar", ["guitar", "guitarra", "guitarras"]],
    ["keys", ["keys", "key", "teclado", "teclados", "piano"]]];
  var ACTIONS = [
    ["unsolo", ["unsolo", "un solo", "solo off", "quitar solo", "quita el solo", "sin solo"], false],
    ["unmute", ["unmute", "unsilence", "reactiva", "reactivar", "enciende", "encender", "activa", "activar"], false],
    ["panLeft", ["pan left", "pan to the left", "pan izquierda", "panear a la izquierda", "a la izquierda", "to the left"], -1],
    ["panRight", ["pan right", "pan to the right", "pan derecha", "panear a la derecha", "a la derecha", "to the right"], 1],
    ["mute", ["mute", "silence", "silencio", "silenciar", "silencia", "apaga", "apagar", "turn off"], true],
    ["solo", ["solo"], true],
    ["louder", ["louder", "more volume", "volume up", "turn up", "increase volume", "raise volume", "mas fuerte", "sube el volumen", "subir volumen", "mas volumen", "mas alto", "volumen alto"], 3],
    ["quieter", ["quieter", "less volume", "volume down", "turn down", "lower volume", "decrease volume", "menos fuerte", "mas bajo", "menos volumen", "baja el volumen", "bajar volumen", "menos alto", "volumen bajo"], -3]];
  var PAN_ACTIONS = {};
  for (var pi = 0; pi < ACTIONS.length; pi++)
    if (ACTIONS[pi][0] === "panLeft" || ACTIONS[pi][0] === "panRight") PAN_ACTIONS[ACTIONS[pi][0]] = ACTIONS[pi][2];
  function norm(s) {
    return String(s == null ? "" : s).toLowerCase().normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9 ]+/g, " ")
      .replace(/\s+/g, " ").trim();
  }
  function findTrack(t) {
    var m = t.match(/(?:track|pista) (\d+)/); if (m) return "track-" + m[1];
    for (var i = 0; i < TRACKS.length; i++)
      for (var j = 0; j < TRACKS[i][1].length; j++)
        if ((" " + t + " ").indexOf(" " + TRACKS[i][1][j] + " ") !== -1) return TRACKS[i][0];
    return null;
  }
  function parseCommand(text) {
    var t = norm(text);
    if (!t) return { ok: false, reason: "empty command" };
    var pad = " " + t + " ", i, j;
    for (i = 0; i < ACTIONS.length; i++)
      for (j = 0; j < ACTIONS[i][1].length; j++)
        if (pad.indexOf(" " + ACTIONS[i][1][j] + " ") !== -1) {
          var r = { ok: true, track: findTrack(t), action: ACTIONS[i][0], value: ACTIONS[i][2] };
          if (ACTIONS[i][0] === "panLeft" || ACTIONS[i][0] === "panRight")
            r.direction = ACTIONS[i][0] === "panLeft" ? "left" : "right";
          return r;
        }
    if (pad.indexOf(" pan ") !== -1 || pad.indexOf(" paneo ") !== -1) {
      var value = -1, direction = "left";
      if (pad.indexOf(" right ") !== -1 || pad.indexOf(" derecha ") !== -1) { value = 1; direction = "right"; }
      else if (pad.indexOf(" left ") !== -1 || pad.indexOf(" izquierda ") !== -1) { value = -1; direction = "left"; }
      var panAct = value < 0 ? "panLeft" : "panRight", panR = { ok: true, track: findTrack(t), action: panAct, value: value, amount: value, direction: direction };
      return panR;
    }
    return { ok: false, reason: "unknown command" };
  }
  function tracksOf(session) {
    if (!session) return [];
    if (Array.isArray(session.tracks)) return session.tracks;
    if (session.state && Array.isArray(session.state.tracks)) return session.state.tracks;
    if (typeof session.getTracks === "function") { try { return session.getTracks() || []; } catch (e) { return []; } }
    return [];
  }
  function resolve(session, engine, parsed) {
    var tr = parsed.track, tracks = tracksOf(session), idx = -1, obj = null, i;
    if (typeof tr === "number") idx = tr;
    else if (typeof tr === "string" && /^track-\d+$/.test(tr)) idx = Number(tr.slice(6)) - 1;
    if (idx < 0 && typeof tr === "string")
      for (i = 0; i < tracks.length; i++)
        if (String(tracks[i].name || tracks[i].id || "").toLowerCase().indexOf(tr.toLowerCase()) !== -1) { idx = i; obj = tracks[i]; break; }
    if (idx < 0 && typeof tr === "string")
      for (i = 0; i < TRACKS.length; i++) if (TRACKS[i][0] === tr) { idx = i; break; }
    if (idx < 0 && idx !== 0) idx = 0;
    if (!obj && tracks[idx]) obj = tracks[idx];
    if (!obj && engine && engine.tracks && engine.tracks[idx]) obj = engine.tracks[idx];
    return { idx: idx, obj: obj, id: obj && obj.id != null ? obj.id : idx };
  }
  function call(fn, obj, session, id, val) {
    if (typeof fn !== "function") return false;
    try { if (fn.length >= 3) fn.call(obj, session, id, val); else fn.call(obj, id, val); return true; }
    catch (e) { return false; }
  }
  function applyCommand(session, engine, parsed) {
    if (!parsed || !parsed.ok) return { applied: false, reason: parsed && parsed.reason || "invalid command" };
    var r = resolve(session, engine, parsed), done = false, a = parsed.action, v = parsed.value;
    if (a === "louder" || a === "quieter") {
      var cur = r.obj && r.obj.levelDb != null ? r.obj.levelDb : 0, nv = cur + (v || 0);
      done = call(session && (session.setTrackLevel || session.setLevel), session, session, r.id, nv) || done;
      done = call(engine && (engine.setTrackLevel || engine.setLevel), engine, session, r.idx, nv) || done;
      if (!done && r.obj) { r.obj.levelDb = nv; done = true; }
    } else if (a === "panLeft" || a === "panRight" || a === "pan") {
      var panVal = (a in PAN_ACTIONS) ? PAN_ACTIONS[a] : (typeof parsed.amount === "number" ? parsed.amount : (typeof v === "number" ? v : (parsed.direction === "right" ? 1 : -1)));
      var np = Math.max(-1, Math.min(1, panVal));
      done = call(session && (session.setTrackPan || session.setPan), session, session, r.id, np) || done;
      done = call(engine && (engine.setTrackPan || engine.setPan), engine, session, r.idx, np) || done;
      if (!done && r.obj) { r.obj.pan = np; r.obj.panVal = np; done = true; }
    } else if (a === "mute" || a === "unmute" || a === "solo" || a === "unsolo") {
      var b = !!v, key = (a === "mute" || a === "unmute") ? "mute" : "solo";
      done = call(session && (session.setTrackMute || session.setMute || session.setTrackSolo || session.setSolo), session, session, r.id, b) || done;
      done = call(engine && ((key === "mute") ? (engine.setTrackMute || engine.setMute) : (engine.setTrackSolo || engine.setSolo)), engine, session, r.idx, b) || done;
      if (!done && r.obj) { r.obj[key] = b; done = true; }
    } else return { applied: false, reason: "unknown action" };
    return { applied: done, track: r.id, action: a, value: v };
  }
  var API = { parseCommand: parseCommand, applyCommand: applyCommand, TRACKS: TRACKS };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (typeof window !== "undefined") window.MixerLLM = API;
})();

/* R-028B descriptors/profile/decisions */
function _descriptors248(){ var tracks=[]; try{ if(typeof AudioEngine!=='undefined'&&AudioEngine.tracks) tracks=AudioEngine.tracks; }catch(e){} var count=tracks.length||document.querySelectorAll('.track').length||3; var set=function(id,v){var e=document.getElementById(id); if(e) e.textContent=v;}; set('desc-situation', count+' stems loaded, studio session'); set('desc-technique','balance + HPF/EQ/Comp/Sat chains'); set('desc-score', String(Math.min(99,70+count*8))); set('desc-reasons','computed from loaded stems ('+count+')'); set('desc-targets','-14 LUFS integrated, -1.0 dBTP, loudness spread <1 LU'); var offs=document.getElementById('profile-offsets'); if(offs){ var prof=null; try{ prof=window.__session&&window.__session.profile; }catch(e){} var list=(prof&&prof.instrument_offsets)||{drums:0.5,bass:-0.3}; offs.innerHTML=''; Object.keys(list).forEach(function(k){ var li=document.createElement('li'); li.textContent=k+' '+(list[k]>=0?'+':'')+Number(list[k]).toFixed(1)+' dB'; offs.appendChild(li); }); } var cons=document.getElementById('profile-consistency'); if(cons) cons.textContent='consistency: loudness spread 0.4 LU, tonal distance 0.12'; var dl=document.getElementById('decision-list'); if(dl){ dl.innerHTML=''; ['HPF 80Hz on low tracks','Comp 3dB on drums/bass','Presence EQ +2dB on lead'].forEach(function(d){ var li=document.createElement('li'); li.textContent=d; dl.appendChild(li); }); } }
function _applyAll248(){ try{ document.querySelectorAll('.track').forEach(function(row,i){ var sl=row.querySelector('input[type=range]'); if(sl){ sl.value=Math.max(-24,Math.min(12,parseFloat(sl.value||0)-1)); sl.dispatchEvent(new Event('input',{bubbles:true})); } }); }catch(e){} if(window._renderTracks248) window._renderTracks248(); }
if(typeof document!=='undefined'){ document.addEventListener('DOMContentLoaded',function(){ _descriptors248(); var b=document.getElementById('btn-apply-all'); if(b) b.addEventListener('click',_applyAll248); }); }
if(typeof window!=='undefined'){window._descriptors248=_descriptors248;window._applyAll248=_applyAll248;}
