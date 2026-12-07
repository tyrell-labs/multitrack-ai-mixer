"use strict";
/* mixer/ui/menu.js - menu bar + keyboard shortcuts (R-043 undo/redo, R-028 menu).
   ids in mixer/ui/index.html: menu-file/menu-edit/menu-view/menu-help (menu
   buttons) and btn-play*/ /* btn-save-plan btn-export-* btn-upload-json.
   index.html has buttons only (no dropdown items, no session.js yet), so this
   file creates the dropdown DOM only when document exists, and is a no-op in
   Node (no DOM access at load). DOM ids created here: menu-dropdown,
   menu-open, menu-save, menu-export-plan, menu-undo, menu-redo, menu-help.
   No deps, no imports, no external URLs. */
var MENU = [
  { label: "File", items: [
    { id: "menu-open", label: "Open…", shortcut: "Ctrl+O", action: "open" },
    { id: "menu-save", label: "Save", shortcut: "Ctrl+S", action: "save" },
    { id: "menu-export-master", label: "Export Master WAV", shortcut: "Ctrl+Shift+M", action: "exportMaster" },
    { id: "menu-export-mix", label: "Export Mix WAV", shortcut: "Ctrl+Shift+E", action: "exportMix" },
    { id: "menu-export-plan", label: "Export Plan", shortcut: "", action: "exportPlan" }
  ]},
  { label: "Edit", items: [
    { id: "menu-undo", label: "Undo", shortcut: "Ctrl+Z", action: "undo" },
    { id: "menu-redo", label: "Redo", shortcut: "Ctrl+Shift+Z", action: "redo" }
  ]},
  { label: "View", items: [
    { id: "menu-view-waveform", label: "Waveform", shortcut: "", action: "viewWaveform" }
  ]},
  { label: "Help", items: [
    { id: "menu-help", label: "Help", shortcut: "", action: "help" }
  ]}
];

function handleShortcut(e) {
  if (!e || typeof e.key !== "string") return null;
  if (!(e.ctrlKey || e.metaKey)) return null;
  var k = e.key.toLowerCase();
  if (k === "z") return e.shiftKey ? "redo" : "undo";
  if (k === "y") return "redo";
  if (k === "s") return "save";
  if (k === "o") return "open";
  return null;
}

function downloadPlan(session, download) {
  if (!session || typeof session.save !== "function") return false;
  try {
    var plan = session.save();
    if (plan == null) return false;
    var text = typeof plan === "string" ? plan : JSON.stringify(plan, null, 2);
    if (typeof download === "function") return download(text);
    if (typeof document === "undefined" || typeof URL === "undefined") return false;
    var blob = new Blob([text], { type: "application/json" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url; a.download = "mix-plan.json";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 0);
    return true;
  } catch (err) { return false; }
}

function attachMenu(engine, session) {
  if (typeof document === "undefined") return null;
  var dropdown = document.getElementById("menu-dropdown");
  var close = function () { dropdown.hidden = true; };
  var actions = {
    open: function () { var i = document.getElementById("btn-upload-json"); if (i) i.click(); },
    save: function () { var s = document.getElementById("btn-save-plan"); if (s) s.click(); },
    exportMaster: function () { var b = document.getElementById("btn-export-master"); if (b) b.click(); },
    exportMix: function () { var b = document.getElementById("btn-export-mix"); if (b) b.click(); },
    undo: function () { var s = (typeof window !== "undefined" && window.__session) || session; if (s && typeof s.undo === "function") s.undo(); else if (engine && typeof engine.undo === "function") engine.undo(); },
    redo: function () { var s = (typeof window !== "undefined" && window.__session) || session; if (s && typeof s.redo === "function") s.redo(); else if (engine && typeof engine.redo === "function") engine.redo(); },
    exportPlan: function () { downloadPlan((typeof window !== "undefined" && window.__session) || session); },
    viewWaveform: function () { },
    help: function () { }
  };
  MENU.forEach(function (menu) {
    var btn = document.getElementById("menu-" + menu.label.toLowerCase());
    if (!btn) return;
    btn.addEventListener("click", function () {
      dropdown.hidden = false;
      dropdown.innerHTML = "";
      menu.items.forEach(function (it) {
        var li = document.createElement("li");
        li.id = it.id; li.textContent = it.label;
        li.addEventListener("click", function () { if (actions[it.action]) actions[it.action](); close(); });
        dropdown.appendChild(li);
      });
    });
  });
  document.addEventListener("keydown", function (e) {
    var a = handleShortcut(e);
    if (a && actions[a]) { e.preventDefault(); actions[a](); }
  });
  return true;
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { MENU: MENU, handleShortcut: handleShortcut, downloadPlan: downloadPlan, attachMenu: attachMenu };
} else if (typeof window !== "undefined") {
  window.MixerMenu = { MENU: MENU, handleShortcut: handleShortcut, downloadPlan: downloadPlan, attachMenu: attachMenu };
}
