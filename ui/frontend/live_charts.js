/*
 * Jet Engine Test Cell: live charts inside the engine component (SPEC 14.6).
 *
 * Every chart follows the same playback clock as the engine animation and gauges
 * (ui/engine_diagram.js calls LiveCharts.frame on every animation frame), so the
 * charts change while the engine spools up or runs a time history, with no
 * Streamlit reruns:
 *  - T-s and P-v diagrams: the cycle grows inside fixed axes as T4 rises.
 *  - Temperature and pressure through the engine, station by station.
 *  - Energy split: where the fuel's energy goes (it closes exactly, ui/plots.py).
 *  - Data recorder: thrust, T4 (with the dashed command), fuel and air flow
 *    scrolling over the last 30 s, continuous across throttle changes.
 *  - Performance maps with a "you are here" marker: specific thrust and TSFC against
 *    pressure ratio for a family of T4, and the operating line against throttle.
 *  - A live numbers strip.
 * After a setting changes, points, lines and axes animate from the previous state,
 * except the T-s and P-v diagrams and the through-the-engine lanes, which are drawn
 * point to point like a lecture sketch (SPEC 16.5). Each time the steady target cycle
 * (where the spool-up ends) changes: wait until the changes stop (250 ms), fix the axes
 * so they fit the previous cycle and the new one, fade the previous cycle to a ghost,
 * and draw the new one at a steady pace, process by process in air order, each state
 * appearing as the pen reaches it. The axes never move during a drawing, nothing
 * morphs, and a rerun with the same target (or a return to the page) leaves the
 * drawing alone. During a spool-up the live states are hollow dots moving toward the
 * drawn cycle. "Replay drawing" and the speed buttons restart or pace the pen;
 * reduced-motion settings draw it at once unless "Animate drawing" is on.
 *
 * All numbers come from Python (run_cycle); this script only draws and interpolates.
 * Charts redraw at most 30 times a second, and only while something changes; the
 * recorder scrolls about 10 times a second. window.__charts exposes the state for
 * the browser checks.
 */
window.TC_MODULES = window.TC_MODULES || {};
// Run by ui/frontend/host.js each time a new payload arrives (see host.js).
window.TC_MODULES.charts = function () {
  "use strict";

  var DATA = window.ENGINE_PAYLOAD;
  var COLORS = DATA.colors;
  var TC = window.TC;
  var isNumber = TC.isNumber;

  var CHART_H = 250; // px, one chart panel
  var LANE_CHART_H = 270; // px, a two-lane chart
  var RECORDER_H = 300; // px
  var REDRAW_MS = 1000 / 30; // ms, minimum time between redraws while charts change
  var RECORDER_MS = 100; // ms, recorder scroll interval
  var LIVE_RECORD_MS = 100; // ms, interval of points the browser adds to the recorder
  var HOVER_RADIUS = 12; // px
  var MARKER_RADIUS = 7; // px
  var LABEL_GAP = 11; // px, closest two curve labels may sit
  var ENERGY_ZERO = 1e-6; // kW, flows smaller than this are round-off
  var STATIONS = ["0", "2", "3", "4", "5", "6"];
  var PATH_NAMES = ["diffuser", "compressor", "combustor", "turbine", "nozzle"];
  var IDEAL_FROM = { "3s": "2", "5s": "4", "6s": "5" };
  var SECTIONS_BETWEEN = [["0", "2", "inlet"], ["2", "3", "compressor"], ["3", "4", "combustor"],
    ["4", "5", "turbine"], ["5", "6", "nozzle"]];
  var SERIES = COLORS.series;
  var ENERGY_PARTS = [ // sample field, label, color
    ["energy_jet_kinetic", "Jet kinetic energy (useful)", SERIES[2]],
    ["energy_exhaust_heat", "Exhaust heat", "#7d7b75"],
    ["energy_combustion_loss", "Unburned fuel", "#5a5955"],
    ["energy_shaft_loss", "Shaft friction", "#a9a79f"],
  ];

  var panels = [];
  var lastDraw = -1e9;
  var lastRecorderDraw = -1e9;
  var lastLiveRecord = -1e9;
  var dirty = true;
  var draws = 0;
  var liveRecord = [];
  var state = { panels: [], draws: 0, draw: {} };
  window.__charts = state;

  var PREVIOUS = DATA.running && DATA.previous ? DATA.previous : null;

  // --- Point-to-point drawing of the cycle (SPEC 16.5) -------------------------------------------------
  // Phases: "idle" (no cycle), "tracing" (the pen is drawing trace.target), "done" (drawn). A new target
  // waits in trace.pending until no newer one has arrived for TRACE_DEBOUNCE_MS; then the axes are fixed
  // to fit the last finished cycle (the ghost) and the new one, and the pen starts. Only info.target, the
  // steady state the playback ends on, is ever drawn as a cycle; playback states are dots.
  var TRACE_SECONDS = 2.5; // s for the whole cycle at 1x
  var TRACE_SPEEDS = [0.5, 1, 2];
  var TRACE_DEBOUNCE_MS = 250; // ms of quiet after the last change before the pen starts
  var GHOST_ALPHA = 0.22;
  var LABEL_ROOM = 20; // px above a cycle chart, so the label of its hottest station is not cut off
  var AXIS_PAD = 0.06; // -, span added beyond a cycle that sticks out of the axes (as ui/live_data.py LINEAR_PAD)
  var AXIS_LOG_PAD = 1.25; // -, factor beyond such a cycle on a log axis (as LOG_PAD)
  var AXIS_SPARE = 1.5; // -, current axes are kept while they fit both cycles and are at most this much too wide
  var SHARE_BOX = [1.6, 1]; // width, height of the reference box that sets each process's share of the time
  var SIG_DIGITS = 6; // significant digits hashed into a cycle's signature
  var STORE_KEY = "tc_trace_v1"; // sessionStorage: the finished drawing, so a return to the page keeps it
  var ANIMATE_KEY = "tc_trace_animate"; // sessionStorage: the "Animate drawing" choice
  var REDUCED_MOTION = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  var trace = window.TC_KEEP.trace || (window.TC_KEEP.trace = restoreTrace());
  var traceButtons = [];
  var animateButtons = [];
  var signatureCache = { target: undefined, sig: null };

  function readStore(key) {
    try {
      var raw = window.sessionStorage.getItem(key);
      return raw ? JSON.parse(raw) : null;
    } catch (error) {
      return null; // storage blocked or empty: start fresh
    }
  }

  function writeStore(key, value) {
    try {
      window.sessionStorage.setItem(key, JSON.stringify(value));
    } catch (error) {
      // storage blocked: the drawing simply starts again on the next page
    }
  }

  // A new frame (the first payload, or another page or level) starts empty but remembers the last finished
  // drawing of this browser tab; if its first cycle is that same cycle, the drawing is kept as it was.
  function restoreTrace() {
    var saved = readStore(STORE_KEY);
    return { sig: null, target: null, ghost: null, axes: null, shares: null, start: -1e9, speed: (saved && saved.speed) || 1,
             phase: "idle", run: 0, completed: null, pending: null, pendingSig: null, pendingSince: 0,
             animate: readStore(ANIMATE_KEY), saved: saved && saved.target && saved.axes ? saved : null };
  }

  function adoptSaved(saved) {
    trace.sig = saved.sig;
    trace.target = saved.target;
    trace.ghost = saved.ghost;
    trace.axes = saved.axes;
    trace.shares = saved.shares;
    trace.phase = "done";
    trace.completed = { sig: saved.sig, target: saved.target };
    dirty = true;
  }

  function saveTrace() {
    writeStore(STORE_KEY, { sig: trace.sig, target: trace.target, ghost: trace.ghost, axes: trace.axes,
                            shares: trace.shares, speed: trace.speed });
  }

  // A hash of the cycle's path data (stations, process paths and ideal points), so a rerun that sends the
  // same cycle is recognized and does not restart the drawing.
  function cycleSignature(target) {
    if (!target || !target.stations) return "none";
    var hash = 2166136261; // FNV-1a
    function add(value) {
      var text = isNumber(value) ? value.toPrecision(SIG_DIGITS) : "-";
      for (var i = 0; i <= text.length; i++) {
        hash ^= i < text.length ? text.charCodeAt(i) : 59;
        hash = Math.imul(hash, 16777619);
      }
    }
    STATIONS.forEach(function (id) {
      var station = target.stations[id];
      add(station.T); add(station.P); add(station.s); add(station.v);
    });
    PATH_NAMES.forEach(function (name) {
      var path = target.paths && target.paths[name];
      if (path) ["T", "P", "s", "v"].forEach(function (field) { (path[field] || []).forEach(add); });
    });
    Object.keys(IDEAL_FROM).forEach(function (id) {
      var point = target.ideal && target.ideal[id];
      if (point) { add(point.T); add(point.P); add(point.s); add(point.v); }
    });
    return (hash >>> 0).toString(16);
  }

  function signatureOf(target) {
    if (target !== signatureCache.target) {
      signatureCache.target = target;
      signatureCache.sig = cycleSignature(target);
    }
    return signatureCache.sig;
  }

  function animateOn() {
    return trace.animate === true || trace.animate === false ? trace.animate : !REDUCED_MOTION;
  }

  // Every frame: an unchanged target leaves the drawing alone; a new one waits for the changes to stop.
  function updateTrace(target) {
    var now = performance.now();
    var sig = signatureOf(target);
    if (trace.saved) { // the first cycle in this frame: keep the finished drawing if it is the same cycle
      var saved = trace.saved;
      trace.saved = null;
      if (saved.sig === sig) {
        adoptSaved(saved);
        return;
      }
    }
    if (sig === trace.sig) { // the same cycle (a rerun for another reason, or a change undone in time)
      trace.pending = null;
      trace.pendingSig = null;
      return;
    }
    if (sig !== trace.pendingSig) { // a newer target: start the quiet period again
      trace.pending = target;
      trace.pendingSig = sig;
      trace.pendingSince = now;
      dirty = true;
    }
    if (now - trace.pendingSince >= TRACE_DEBOUNCE_MS) beginTrace(now);
  }

  // Fix the axes for the last finished cycle and the new one, then start the pen at station 0.
  function beginTrace(now) {
    var next = trace.pending;
    var sig = trace.pendingSig;
    trace.waited = now - trace.pendingSince; // ms from the newest target's arrival to the pen start
    trace.pending = null;
    trace.pendingSig = null;
    trace.target = next;
    trace.sig = sig;
    dirty = true;
    if (!next) { // engine stopped
      trace.phase = "idle";
      return;
    }
    trace.ghost = trace.completed && trace.completed.sig !== sig ? trace.completed.target : null;
    var fitted = fitAxes(DATA.ranges, [trace.ghost, next]);
    trace.axes = trace.axes && fitted && axesStillFit(trace.axes, fitted, [trace.ghost, next]) ? trace.axes : fitted;
    trace.shares = trace.axes ? processShares(next, trace.axes) : null;
    trace.start = now;
    trace.phase = "tracing";
    trace.run += 1;
  }

  function finishTrace() {
    trace.phase = "done";
    trace.completed = { sig: trace.sig, target: trace.target };
    saveTrace();
  }

  function traceProgress(now) {
    if (trace.phase !== "tracing" || !animateOn()) return 1;
    return TC.clamp((now - trace.start) / 1000 * trace.speed / TRACE_SECONDS, 0, 1);
  }

  // Pen position in process units: k + f is fraction f of process k (0 diffuser .. 4 nozzle), from each
  // process's share of the drawing time; a process with no length (the diffuser at V0 = 0) takes none.
  function penPosition(progress) {
    var shares = trace.shares;
    if (progress >= 1) return PATH_NAMES.length;
    if (!shares) return progress * PATH_NAMES.length;
    var used = 0;
    for (var k = 0; k < shares.length; k++) {
      if (shares[k] > 0 && progress <= used + shares[k]) return k + (progress - used) / shares[k];
      used += shares[k];
    }
    return PATH_NAMES.length;
  }

  // Each process's share of the drawing time: its length on screen, averaged over T-s and P-v, so both
  // diagrams reach each state together and the pen moves at a steady pace.
  function processShares(target, ranges) {
    var shares = PATH_NAMES.map(function () { return 0; });
    [["s", "T", ranges.ts.s, ranges.ts.T, false], ["v", "P", ranges.pv.v, ranges.pv.P, true]].forEach(function (chart) {
      var ax = { X: mapper(chart[2], 0, SHARE_BOX[0], chart[4]), Y: mapper(chart[3], SHARE_BOX[1], 0, chart[4]) };
      var lengths = PATH_NAMES.map(function (name) {
        var path = target.paths && target.paths[name];
        return path && path.T ? pathGeometry(path, chart[0], chart[1], ax).total : 0;
      });
      var sum = lengths.reduce(function (a, b) { return a + b; }, 0);
      lengths.forEach(function (length, k) { shares[k] += (sum > 0 ? length / sum : 1 / PATH_NAMES.length) / 2; });
    });
    return shares;
  }

  // Every value of a field in a cycle (stations, ideal points and paths).
  function cycleValues(cycle, field, stationsOnly) {
    var values = [];
    if (!cycle || !cycle.stations) return values;
    STATIONS.forEach(function (id) { values.push(cycle.stations[id][field]); });
    if (!stationsOnly) {
      Object.keys(cycle.ideal || {}).forEach(function (id) { values.push(cycle.ideal[id][field]); });
      PATH_NAMES.forEach(function (name) {
        var path = cycle.paths && cycle.paths[name];
        if (path && path[field]) values = values.concat(path[field]);
      });
    }
    return values.filter(isNumber);
  }

  // The envelope range, widened only if a cycle sticks out of it.
  function widen(range, values, log, floor) {
    var low = range[0];
    var high = range[1];
    if (log) values = values.filter(function (value) { return value > 0; });
    if (!values.length) return [low, high];
    var lowest = Math.min.apply(null, values);
    var highest = Math.max.apply(null, values);
    if (log) {
      if (lowest < low) low = lowest / AXIS_LOG_PAD;
      if (highest > high) high = highest * AXIS_LOG_PAD;
      return [low, high];
    }
    var span = (Math.max(high, highest) - Math.min(low, lowest)) || 1;
    if (lowest < low) low = lowest - AXIS_PAD * span;
    if (highest > high) high = highest + AXIS_PAD * span;
    if (floor !== undefined) low = Math.max(low, floor);
    return [low, high];
  }

  // Axes for the cycle charts: the design's idle-to-full-throttle envelope (DATA.ranges), widened to fit
  // every given cycle. Fixed when a drawing starts and kept until the next one starts.
  function fitAxes(ranges, cycles) {
    if (!ranges) return null;
    function values(field, stationsOnly) {
      return cycles.reduce(function (all, cycle) { return all.concat(cycleValues(cycle, field, stationsOnly)); }, []);
    }
    return {
      ts: { s: widen(ranges.ts.s, values("s"), false), T: widen(ranges.ts.T, values("T"), false, 0) },
      pv: { v: widen(ranges.pv.v, values("v"), true), P: widen(ranges.pv.P, values("P"), true) },
      along: { T: widen(ranges.along.T, values("T", true), false, 0), P: widen(ranges.along.P, values("P", true), false, 0) },
    };
  }

  // Keep the axes already on screen if both cycles fit inside them and they are not much wider than
  // needed, so a throttle change does not move the axes at all.
  function axesStillFit(axes, fitted, cycles) {
    return [["ts", "s", false, false], ["ts", "T", false, false], ["pv", "v", true, false], ["pv", "P", true, false],
            ["along", "T", false, true], ["along", "P", false, true]].every(function (item) {
      var range = axes[item[0]][item[1]];
      var need = fitted[item[0]][item[1]];
      var log = item[2];
      var values = cycles.reduce(function (all, cycle) { return all.concat(cycleValues(cycle, item[1], item[3])); }, []);
      var inside = values.every(function (value) { return (log && value <= 0) || (value >= range[0] && value <= range[1]); });
      var span = log ? Math.log(range[1] / range[0]) : range[1] - range[0];
      var needed = log ? Math.log(need[1] / need[0]) : need[1] - need[0];
      return inside && span <= AXIS_SPARE * needed;
    });
  }

  function chartAxes() {
    return trace.axes || fitAxes(DATA.ranges, []);
  }

  function replayTrace() {
    if (!trace.target) return;
    trace.waited = null; // started by the button, not by a change
    trace.start = performance.now();
    trace.phase = "tracing";
    trace.run += 1;
    dirty = true;
  }

  function setTraceSpeed(speed) {
    // keep the pen where it is: rescale the start time to the new speed
    var now = performance.now();
    if (trace.phase === "tracing") {
      var done = traceProgress(now) * TRACE_SECONDS;
      trace.start = now - done / speed * 1000;
    }
    trace.speed = speed;
    traceButtons.forEach(function (button) {
      button.setAttribute("aria-pressed", Number(button.getAttribute("data-speed")) === speed ? "true" : "false");
    });
    dirty = true;
  }

  // "Animate drawing" overrides the reduced-motion setting (on: always draw with the pen).
  function setAnimate(on) {
    trace.animate = on;
    writeStore(ANIMATE_KEY, on);
    animateButtons.forEach(function (button) { button.setAttribute("aria-pressed", on ? "true" : "false"); });
    dirty = true;
  }

  // --- Styles and layout ------------------------------------------------------------------------
  var style = document.createElement("style");
  style.textContent = [
    "#charts { display: grid; grid-template-columns: repeat(auto-fit, minmax(330px, 1fr)); gap: 10px; margin-top: 6px; }",
    ".chart-card { position: relative; background: " + COLORS.page + "; border: 1px solid " + COLORS.axis + ";",
    "  border-radius: 8px; padding: 6px 8px 4px; min-width: 0; }",
    ".chart-card.wide { grid-column: 1 / -1; }",
    ".chart-tabs { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 2px; border-bottom: 1px solid " + COLORS.grid + "; }",
    ".chart-tabs button { min-height: 44px; padding: 0 16px; border: 0; background: transparent; color: " + COLORS.ink_secondary + ";",
    "  font: 600 15px " + COLORS.font + "; cursor: pointer; border-bottom: 3px solid transparent; }",
    ".chart-tabs button:hover { background: " + COLORS.surface_raised + "; }",
    ".chart-tabs button[aria-selected='true'] { color: " + COLORS.ink_primary + "; border-bottom-color: " + COLORS.gold + "; }",
    ".chart-tabs button:focus-visible { outline: 3px solid " + COLORS.gold + "; outline-offset: -3px; }",
    ".chart-title { font-size: 12px; font-weight: 600; color: " + COLORS.ink_secondary + "; margin: 0 0 2px; }",
    ".chart-card canvas { display: block; }",
    ".chart-tip { position: absolute; display: none; pointer-events: none; background: " + COLORS.surface_raised + ";",
    "  border: 1px solid " + COLORS.axis + "; border-radius: 6px; padding: 5px 8px; font-size: 11px; line-height: 1.45;",
    "  color: " + COLORS.ink_primary + "; white-space: nowrap; z-index: 5; font-variant-numeric: tabular-nums; }",
    ".numbers { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 4px 14px; }",
    ".numbers div { font-size: 11px; color: " + COLORS.ink_muted + "; }",
    ".trace-bar { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin: 2px 0 4px; }",
    ".trace-bar button { min-height: 32px; min-width: 44px; padding: 4px 10px; border-radius: 16px; cursor: pointer;",
    "  border: 1px solid " + COLORS.axis + "; background: " + COLORS.surface_raised + "; color: " + COLORS.ink_primary + ";",
    "  font: 600 11px " + COLORS.font + "; }",
    ".trace-bar button[aria-pressed='true'] { border-color: " + COLORS.ink_primary + "; }",
    ".trace-bar button:focus-visible { outline: 2px solid " + COLORS.ink_primary + "; outline-offset: 2px; }",
    ".numbers b { display: block; font-size: 16px; font-weight: 600; color: " + COLORS.ink_primary + ";",
    "  font-variant-numeric: tabular-nums; }",
  ].join("\n");
  document.head.appendChild(style);

  function createPanel(container, spec) {
    var card = document.createElement("div");
    card.className = "chart-card" + (spec.id === "recorder" || spec.id === "numbers" ? " wide" : "");
    card.setAttribute("data-panel", spec.id);
    var title = document.createElement("div");
    title.className = "chart-title";
    title.textContent = spec.title;
    card.appendChild(title);
    var panel = { id: spec.id, card: card, hover: null };
    if (spec.id === "ts" || spec.id === "pv" || spec.id === "along") {
      var bar = document.createElement("div");
      bar.className = "trace-bar";
      var replay = document.createElement("button");
      replay.type = "button";
      replay.textContent = "\u21bb Replay drawing";
      replay.setAttribute("data-trace", "replay");
      replay.addEventListener("click", replayTrace);
      bar.appendChild(replay);
      var animate = document.createElement("button");
      animate.type = "button";
      animate.textContent = "Animate drawing";
      animate.setAttribute("data-trace", "animate");
      animate.setAttribute("aria-pressed", animateOn() ? "true" : "false");
      animate.title = "On: always draw with the pen, even if the system asks for reduced motion.";
      animate.addEventListener("click", function () { setAnimate(!animateOn()); });
      animateButtons.push(animate);
      bar.appendChild(animate);
      TRACE_SPEEDS.forEach(function (speed) {
        var button = document.createElement("button");
        button.type = "button";
        button.textContent = speed + "\u00d7";
        button.setAttribute("data-speed", String(speed));
        button.setAttribute("aria-label", "Drawing speed " + speed + " times");
        button.setAttribute("aria-pressed", speed === trace.speed ? "true" : "false");
        button.addEventListener("click", function () { setTraceSpeed(speed); });
        traceButtons.push(button);
        bar.appendChild(button);
      });
      card.appendChild(bar);
    }
    if (spec.id === "numbers") {
      panel.box = document.createElement("div");
      panel.box.className = "numbers";
      card.appendChild(panel.box);
    } else {
      panel.canvas = document.createElement("canvas");
      panel.context = panel.canvas.getContext("2d");
      panel.height = spec.id === "recorder" ? RECORDER_H
        : spec.id === "along" || spec.id === "operating_line" ? LANE_CHART_H : CHART_H;
      card.appendChild(panel.canvas);
      panel.tip = document.createElement("div");
      panel.tip.className = "chart-tip";
      card.appendChild(panel.tip);
      panel.canvas.addEventListener("mousemove", function (event) {
        var box = panel.canvas.getBoundingClientRect();
        panel.hover = { x: event.clientX - box.left, y: event.clientY - box.top };
        dirty = true;
      });
      panel.canvas.addEventListener("mouseleave", function () {
        panel.hover = null;
        dirty = true;
      });
    }
    container.appendChild(card);
    return panel;
  }

  // The charts in tabs: the cycle first, then the recorder, then the maps (SPEC 18.3). The numbers stay in view.
  var GROUPS = [
    { key: "cycle", title: "Cycle", ids: ["part", "ts", "pv", "along", "energy"] },
    { key: "recorder", title: "Data recorder", ids: ["recorder"] },
    { key: "maps", title: "Performance maps", ids: ["map_thrust", "map_tsfc", "operating_line"] },
  ];
  var groupButtons = {};

  function showGroup(key) {
    var group = GROUPS.filter(function (item) { return item.key === key; })[0];
    window.TC_KEEP.chart_group = key;
    Object.keys(groupButtons).forEach(function (name) {
      groupButtons[name].setAttribute("aria-selected", name === key ? "true" : "false");
      groupButtons[name].tabIndex = name === key ? 0 : -1;
    });
    panels.forEach(function (panel) {
      panel.hidden = panel.id !== "numbers" && group.ids.indexOf(panel.id) < 0;
      panel.card.style.display = panel.hidden ? "none" : "";
    });
    layout();
  }

  function createTabs(container) {
    var present = GROUPS.filter(function (group) {
      return DATA.panels.some(function (spec) { return group.ids.indexOf(spec.id) >= 0; });
    });
    if (present.length < 2 || DATA.panels.length < 5) return; // few charts: all of them stay in view
    var list = document.createElement("div");
    list.className = "chart-tabs";
    list.setAttribute("role", "tablist");
    list.setAttribute("aria-label", "Live charts");
    present.forEach(function (group, n) {
      var button = document.createElement("button");
      button.type = "button";
      button.textContent = group.title;
      button.setAttribute("role", "tab");
      button.setAttribute("data-group", group.key);
      button.addEventListener("click", function () { showGroup(group.key); });
      button.addEventListener("keydown", function (event) {
        var step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
        if (!step) return;
        var next = present[(n + step + present.length) % present.length].key;
        showGroup(next);
        groupButtons[next].focus();
        event.preventDefault();
      });
      groupButtons[group.key] = button;
      list.appendChild(button);
    });
    var numbers = panels.filter(function (panel) { return panel.id === "numbers"; })[0];
    container.insertBefore(list, numbers ? numbers.card.nextSibling : container.firstChild);
    var kept = window.TC_KEEP.chart_group;
    showGroup(groupButtons[kept] ? kept : present[0].key);
  }

  function layout() {
    panels.forEach(function (panel) {
      if (!panel.canvas || panel.hidden) return;
      var width = Math.max(panel.card.clientWidth - 16, 160);
      var ratio = window.devicePixelRatio || 1;
      panel.width = width;
      panel.canvas.style.width = width + "px";
      panel.canvas.style.height = panel.height + "px";
      panel.canvas.width = Math.round(width * ratio);
      panel.canvas.height = Math.round(panel.height * ratio);
      panel.context.setTransform(ratio, 0, 0, ratio, 0, 0);
    });
    dirty = true;
  }

  // --- Drawing helpers --------------------------------------------------------------------------
  function mapper(range, p0, p1, log) {
    var low = log ? Math.log(range[0]) : range[0];
    var high = log ? Math.log(range[1]) : range[1];
    var span = high - low || 1;
    return function (value) {
      if (!isNumber(value) || (log && value <= 0)) return null;
      return p0 + ((log ? Math.log(value) : value) - low) / span * (p1 - p0);
    };
  }

  function area(panel, margin, top, bottom) {
    return {
      x0: margin.l,
      x1: panel.width - margin.r,
      y0: top === undefined ? margin.t : top,
      y1: bottom === undefined ? panel.height - margin.b : bottom,
    };
  }

  // Grid, ticks and axis titles; returns the value-to-pixel mappers.
  function axes(context, box, xRange, yRange, options) {
    var X = mapper(xRange, box.x0, box.x1, options.xLog);
    var Y = mapper(yRange, box.y1, box.y0, options.yLog);
    var xTicks = options.xTicks || (options.xLog ? TC.logTicks(xRange[0], xRange[1]) : TC.niceTicks(xRange[0], xRange[1], 6));
    var yTicks = options.yTicks || (options.yLog ? TC.logTicks(yRange[0], yRange[1]) : TC.niceTicks(yRange[0], yRange[1], 4));
    context.lineWidth = 1;
    context.font = "10px " + COLORS.font;
    context.fillStyle = COLORS.ink_muted;
    context.strokeStyle = COLORS.grid;
    context.textAlign = "right";
    yTicks.forEach(function (value) {
      var y = Y(value);
      if (y === null) return;
      context.beginPath();
      context.moveTo(box.x0, y);
      context.lineTo(box.x1, y);
      context.stroke();
      context.fillText(TC.tickLabel(value), box.x0 - 5, y + 3);
    });
    context.textAlign = "center";
    if (!options.noXLabels) {
      xTicks.forEach(function (value) {
        var x = X(value);
        if (x === null) return;
        context.beginPath();
        context.moveTo(x, box.y0);
        context.lineTo(x, box.y1);
        context.stroke();
        context.fillText(options.xFormat ? options.xFormat(value) : TC.tickLabel(value), x, box.y1 + 13);
      });
    }
    context.strokeStyle = COLORS.axis;
    context.strokeRect(box.x0, box.y0, box.x1 - box.x0, box.y1 - box.y0);
    context.fillStyle = COLORS.ink_secondary;
    context.font = "11px " + COLORS.font;
    if (options.xTitle) context.fillText(options.xTitle, (box.x0 + box.x1) / 2, box.y1 + 27);
    if (options.yTitle) {
      context.save();
      context.translate(12, (box.y0 + box.y1) / 2);
      context.rotate(-Math.PI / 2);
      context.fillText(options.yTitle, 0, 0);
      context.restore();
    }
    return { X: X, Y: Y };
  }

  function clip(context, box) {
    context.save();
    context.beginPath();
    context.rect(box.x0, box.y0, box.x1 - box.x0, box.y1 - box.y0);
    context.clip();
  }

  function note(context, box, text) {
    context.fillStyle = COLORS.ink_muted;
    context.font = "12px " + COLORS.font;
    context.textAlign = "center";
    context.fillText(text, (box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2);
  }

  function heat(T, alpha) {
    return TC.rgba(TC.heatRgb(T), alpha === undefined ? 1 : alpha);
  }

  // A polyline; points with missing values break the line.
  function polyline(context, xs, ys, X, Y) {
    var drawing = false;
    context.beginPath();
    for (var i = 0; i < xs.length; i++) {
      var x = X(xs[i]);
      var y = Y(ys[i]);
      if (x === null || y === null) {
        drawing = false;
        continue;
      }
      if (drawing) context.lineTo(x, y); else context.moveTo(x, y);
      drawing = true;
    }
    context.stroke();
  }

  function marker(context, x, y, fill, radius, hollow) {
    context.beginPath();
    context.arc(x, y, radius, 0, 2 * Math.PI);
    if (hollow) {
      context.strokeStyle = fill;
      context.lineWidth = 2;
      context.stroke();
    } else {
      context.fillStyle = fill;
      context.fill();
      context.strokeStyle = COLORS.surface;
      context.lineWidth = 2;
      context.stroke();
    }
  }

  function showTip(panel, html, x, y) {
    if (!html) {
      panel.tip.style.display = "none";
      return;
    }
    panel.tip.innerHTML = html;
    panel.tip.style.display = "block";
    var left = Math.min(Math.max(x + 14, 0), panel.width - panel.tip.offsetWidth);
    panel.tip.style.left = left + "px";
    panel.tip.style.top = Math.max(y - 10, 20) + "px";
  }

  // The nearest of a set of [x, y, html] points to the mouse, within HOVER_RADIUS.
  function nearest(panel, candidates) {
    if (!panel.hover) return null;
    var best = null;
    var bestDistance = HOVER_RADIUS;
    candidates.forEach(function (candidate) {
      if (candidate[0] === null || candidate[1] === null) return;
      var distance = Math.hypot(candidate[0] - panel.hover.x, candidate[1] - panel.hover.y);
      if (distance < bestDistance) {
        best = candidate;
        bestDistance = distance;
      }
    });
    return best;
  }

  function stationName(id) {
    return DATA.vocab.stations[id].name;
  }

  // --- Interpolated chart inputs (animated after a setting change) ---------------------------------
  function current(field, info) {
    var value = DATA[field];
    if (PREVIOUS && PREVIOUS[field] && value && info.tween < 1) return TC.blend(PREVIOUS[field], value, TC.ease(info.tween));
    return value;
  }

  // --- T-s and P-v diagrams (drawn point to point, SPEC 16.5) -----------------------------------------
  // Where the pen is: process k (0 diffuser .. 4 nozzle) and the fraction of it drawn.
  var STATION_AT = { "0": 0, "2": 1, "3": 2, "4": 3, "5": 4, "6": 5 }; // pen position where each state appears
  var IDEAL_AT = { "3s": 2, "5s": 4, "6s": 5 };

  // A process path on screen: its points in pixels and the length along it up to each point.
  function pathGeometry(path, x, y, ax) {
    var points = [];
    var along = [0];
    for (var i = 0; i < path.T.length; i++) {
      var px = ax.X(path[x][i]);
      var py = ax.Y(path[y][i]);
      points.push(px === null || py === null ? null : [px, py]);
      if (i > 0) {
        var a = points[i - 1], b = points[i];
        along.push(along[i - 1] + (a && b ? Math.hypot(b[0] - a[0], b[1] - a[1]) : 0));
      }
    }
    return { points: points, along: along, total: along[along.length - 1] };
  }

  // Draw the first fraction upTo of a path, measured along its length on screen (so the pen moves at a
  // steady pace); returns the length drawn [px].
  function drawPath(context, path, x, y, ax, upTo, alpha, width) {
    var shape = pathGeometry(path, x, y, ax);
    var goal = shape.total * upTo;
    var drawn = 0;
    var tip = null;
    context.lineWidth = width;
    for (var i = 1; i < shape.points.length; i++) {
      var a = shape.points[i - 1], b = shape.points[i];
      var length = shape.along[i] - shape.along[i - 1];
      if (upTo < 1 && shape.along[i - 1] >= goal) break;
      if (!a || !b) continue;
      var w = upTo >= 1 || length <= 0 ? 1 : Math.min((goal - shape.along[i - 1]) / length, 1);
      var end = [a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w];
      context.strokeStyle = alpha === null ? heat((path.T[i - 1] + path.T[i]) / 2) : "rgba(160,158,150," + alpha + ")";
      context.beginPath();
      context.moveTo(a[0], a[1]);
      context.lineTo(end[0], end[1]);
      context.stroke();
      drawn += length * w;
      tip = end;
      if (w < 1) break;
    }
    if (upTo > 0 && upTo < 1 && alpha === null && tip) marker(context, tip[0], tip[1], COLORS.ink_primary, 3); // the pen tip
    return drawn;
  }

  // The playback state while it is still moving toward the target (a spool-up): drawn as hollow dots
  // only. It is the playback sample itself, not blended with the previous payload, so it never morphs.
  function spoolingSample(info) {
    var live = info.recorded;
    return live && live.stations && isNumber(info.t) && info.t < DATA.t_end - 1e-9 ? live : null;
  }

  function drawCycle(panel, info, kind) {
    var context = panel.context;
    context.clearRect(0, 0, panel.width, panel.height);
    var ranges = chartAxes(); // fixed for the whole drawing, never animated
    if (!ranges) return;
    var ts = kind === "ts";
    var x = ts ? "s" : "v";
    var y = ts ? "T" : "P";
    var box = area(panel, { l: 56, r: 12, t: LABEL_ROOM, b: 38 });
    var ax = axes(context, box, ts ? ranges.ts.s : ranges.pv.v, ts ? ranges.ts.T : ranges.pv.P, {
      xLog: !ts,
      yLog: !ts,
      xTitle: ts ? "s - s0 [kJ/(kg K)]" : "v [m\u00b3/kg]",
      yTitle: ts ? "T [K]" : "P [kPa]",
    });
    var target = trace.target;
    var stats = { drawn: 0, total: 0, markers: 0 };
    state.draw[kind] = stats;
    if (!info.sample) {
      note(context, box, "Engine stopped");
      return;
    }
    if (!target || !target.paths) return; // the first drawing has not started yet
    clip(context, box);
    var ghost = trace.ghost;
    if (ghost && ghost.paths) { // the previous cycle, faded
      PATH_NAMES.forEach(function (name) {
        if (ghost.paths[name] && ghost.paths[name].T) drawPath(context, ghost.paths[name], x, y, ax, 1, GHOST_ALPHA, 1.6);
      });
    }
    stats.progress = traceProgress(performance.now());
    stats.run = trace.run;
    var pen = penPosition(stats.progress); // 0 .. 5, process by process
    var points = 0;
    PATH_NAMES.forEach(function (name, k) {
      var path = target.paths[name];
      if (!path || !path.T || path.T.length < 2) return;
      stats.total += pathGeometry(path, x, y, ax).total;
      if (pen <= k) return;
      stats.drawn += drawPath(context, path, x, y, ax, Math.min(pen - k, 1), null, 2.6);
      points += path.T.length - 1;
    });
    var hoverables = [];
    if (ts && target.ideal) { // isentropes to the ideal points, as each is reached
      context.setLineDash([2, 3]);
      context.strokeStyle = COLORS.ink_muted;
      context.lineWidth = 1;
      Object.keys(IDEAL_FROM).forEach(function (id) {
        if (pen < IDEAL_AT[id]) return;
        var inlet = target.stations[IDEAL_FROM[id]];
        polyline(context, [inlet.s, target.ideal[id].s], [inlet.T, target.ideal[id].T], ax.X, ax.Y);
      });
      context.setLineDash([]);
    }
    if (target.ideal) {
      Object.keys(IDEAL_FROM).forEach(function (id) {
        if (pen < IDEAL_AT[id]) return;
        var point = target.ideal[id];
        var px = ax.X(point[x]);
        var py = ax.Y(point[y]);
        if (px === null || py === null) return;
        marker(context, px, py, COLORS.ink_secondary, 4, true);
        context.fillStyle = COLORS.ink_secondary;
        context.font = "10px " + COLORS.font;
        context.textAlign = "left";
        context.fillText(id, px + 6, py + 11);
        hoverables.push([px, py, "<b>Ideal point " + id + "</b> (isentropic from station " + IDEAL_FROM[id] + ")<br>T = "
          + TC.format(point.T, 1) + " K, P = " + TC.format(point.P, 2) + " kPa"]);
      });
    }
    context.restore(); // labels may reach over the edge of the chart
    STATIONS.forEach(function (id) {
      if (pen < STATION_AT[id] - 1e-9) return;
      var station = target.stations[id];
      var px = ax.X(station[x]);
      var py = ax.Y(station[y]);
      if (px === null || py === null) return;
      stats.markers += 1;
      marker(context, px, py, heat(station.T), 5);
      context.fillStyle = COLORS.ink_primary;
      context.font = "600 11px " + COLORS.font;
      var falling = id === "5" || id === "6"; // the expansion comes from the upper left, so these labels go to the right
      context.textAlign = falling ? "left" : "right";
      context.fillText(id, px + (falling ? 7 : -6), py - 6);
      stats.labels = stats.labels || {};
      stats.labels[id] = py - 6 - 11; // px, the top of the label, for the checks
      hoverables.push([px, py, "<b>Station " + id + "</b> &middot; " + stationName(id) + "<br>T = "
        + TC.format(station.T, 1) + " K<br>P = " + TC.format(station.P, 2) + " kPa<br>s - s0 = "
        + TC.format(station.s, 4) + " kJ/(kg K)<br>v = " + TC.format(station.v, 4) + " m\u00b3/kg"]);
    });
    clip(context, box);
    // live states during the spool-up: hollow dots moving toward the drawn cycle
    var live = spoolingSample(info);
    if (live) {
      STATIONS.forEach(function (id) {
        var station = live.stations[id];
        var px = ax.X(station[x]);
        var py = ax.Y(station[y]);
        if (px !== null && py !== null) marker(context, px, py, heat(station.T), 4, true);
      });
    }
    context.restore();
    var hit = nearest(panel, hoverables);
    showTip(panel, hit && hit[2], hit ? hit[0] : 0, hit ? hit[1] : 0);
    state[kind + "_segments"] = points;
  }

  // Length of a polyline on screen [px].
  function polylineLength(xs, ys, X, Y) {
    var length = 0;
    for (var i = 1; i < xs.length; i++) {
      var x0 = X(xs[i - 1]), y0 = Y(ys[i - 1]), x1 = X(xs[i]), y1 = Y(ys[i]);
      if (x0 !== null && y0 !== null && x1 !== null && y1 !== null) length += Math.hypot(x1 - x0, y1 - y0);
    }
    return length;
  }

  // --- Temperature and pressure through the engine ----------------------------------------------------
  function drawAlong(panel, info) {
    var context = panel.context;
    context.clearRect(0, 0, panel.width, panel.height);
    var ranges = chartAxes(); // fixed for the whole drawing, never animated
    if (!ranges) return;
    var unit = DATA.chart_units.T;
    var middle = Math.round(panel.height * 0.52);
    var upper = area(panel, { l: 56, r: 12, t: 30, b: 0 }, 30, middle - 8);
    var lower = area(panel, { l: 56, r: 12, t: 0, b: 26 }, middle + 8, panel.height - 26);
    var xRange = [-0.5, STATIONS.length - 0.5];
    var ticks = STATIONS.map(function (_, i) { return i; });
    var Trange = [TC.convert(unit, ranges.along.T[0]), TC.convert(unit, ranges.along.T[1])];
    var top = axes(context, upper, xRange, Trange, { xTicks: ticks, noXLabels: true, yTitle: "T [" + unit.label + "]" });
    var bottom = axes(context, lower, xRange, ranges.along.P, {
      xTicks: ticks,
      xFormat: function (i) { return STATIONS[i]; },
      yTitle: "P [kPa]",
    });
    context.fillStyle = COLORS.ink_muted;
    context.font = "10px " + COLORS.font;
    context.textAlign = "center";
    SECTIONS_BETWEEN.forEach(function (section) {
      var i = STATIONS.indexOf(section[0]);
      var words = DATA.vocab.sections[section[2]] || { name: section[2] };
      context.fillText(words.name, top.X(i + 0.5), 14);
    });
    var sample = trace.target;
    var stats = { drawn: 0, total: 0, markers: 0 };
    state.draw.along = stats;
    if (!info.sample) {
      note(context, upper, "Engine stopped");
      return;
    }
    if (!sample || !sample.stations) return; // the first drawing has not started yet
    var temperatures = STATIONS.map(function (id) { return TC.convert(unit, sample.stations[id].T); });
    var pressures = STATIONS.map(function (id) { return sample.stations[id].P; });
    stats.progress = traceProgress(performance.now());
    stats.run = trace.run;
    var pen = penPosition(stats.progress); // 0 .. 5, station by station, in step with T-s and P-v
    var ghost = trace.ghost;
    if (ghost && ghost.stations) {
      context.strokeStyle = "rgba(160,158,150," + GHOST_ALPHA + ")";
      context.lineWidth = 1.2;
      polyline(context, ticks, STATIONS.map(function (id) { return TC.convert(unit, ghost.stations[id].T); }), top.X, top.Y);
      polyline(context, ticks, STATIONS.map(function (id) { return ghost.stations[id].P; }), bottom.X, bottom.Y);
    }
    context.strokeStyle = COLORS.ink_muted;
    context.lineWidth = 1.5;
    var shown = Math.floor(pen);
    var fraction = pen - shown;
    function partial(values) {
      var xs = ticks.slice(0, shown + 1), ys = values.slice(0, shown + 1);
      if (shown < STATIONS.length - 1 && fraction > 0) {
        xs.push(shown + fraction);
        ys.push(values[shown] + (values[shown + 1] - values[shown]) * fraction);
      }
      return [xs, ys];
    }
    var tLine = partial(temperatures), pLine = partial(pressures);
    polyline(context, tLine[0], tLine[1], top.X, top.Y);
    polyline(context, pLine[0], pLine[1], bottom.X, bottom.Y);
    stats.drawn = polylineLength(tLine[0], tLine[1], top.X, top.Y) + polylineLength(pLine[0], pLine[1], bottom.X, bottom.Y);
    stats.total = polylineLength(ticks, temperatures, top.X, top.Y) + polylineLength(ticks, pressures, bottom.X, bottom.Y);
    var live = spoolingSample(info);
    if (live) { // live states during the spool-up
      STATIONS.forEach(function (id, i) {
        var lt = top.Y(TC.convert(unit, live.stations[id].T)), lp = bottom.Y(live.stations[id].P);
        if (lt !== null) marker(context, top.X(i), lt, heat(live.stations[id].T), 4, true);
        if (lp !== null) marker(context, top.X(i), lp, SERIES[0], 3, true);
      });
    }
    var hoverables = [];
    STATIONS.forEach(function (id, i) {
      if (i > pen + 1e-9) return;
      stats.markers += 1;
      var station = sample.stations[id];
      var px = top.X(i);
      var ty = top.Y(temperatures[i]);
      var py = bottom.Y(pressures[i]);
      context.textAlign = "center";
      context.font = "10px " + COLORS.font;
      if (ty !== null) {
        marker(context, px, ty, heat(station.T), 5);
        context.fillStyle = COLORS.ink_primary;
        context.fillText(TC.format(temperatures[i], 0), px, ty - 9);
      }
      if (py !== null) {
        marker(context, px, py, SERIES[0], 4);
        context.fillStyle = COLORS.ink_primary;
        context.fillText(TC.format(pressures[i], 0), px, py - 8);
      }
      var html = "<b>Station " + id + "</b> &middot; " + stationName(id) + "<br>T = " + TC.format(temperatures[i], 1)
        + " " + unit.label + "<br>P = " + TC.format(pressures[i], 2) + " kPa";
      hoverables.push([px, ty, html], [px, py, html]);
    });
    var hit = nearest(panel, hoverables);
    showTip(panel, hit && hit[2], hit ? hit[0] : 0, hit ? hit[1] : 0);
    state.along = { T4: sample.stations["4"].T, P3: sample.stations["3"].P };
  }

  // --- Energy split ---------------------------------------------------------------------------------------
  function energyText(kW) {
    if (!isNumber(kW)) return "n/a";
    return Math.abs(kW) >= 10000 ? TC.format(kW / 1000, 1) + " MW" : TC.formatGrouped(kW, 0) + " kW";
  }

  function drawEnergy(panel, info) {
    var context = panel.context;
    context.clearRect(0, 0, panel.width, panel.height);
    var ranges = current("ranges", info);
    var box = area(panel, { l: 12, r: 12, t: 6, b: 8 });
    var sample = info.sample;
    if (!sample || !ranges) {
      note(context, box, "Engine stopped");
      return;
    }
    var fuel = sample.energy_fuel;
    var parts = ENERGY_PARTS.map(function (part) { // round-off below ENERGY_ZERO kW shows as 0, not -0
      var value = sample[part[0]];
      return isNumber(value) && Math.abs(value) < ENERGY_ZERO ? 0 : value;
    });
    var negative = !isNumber(fuel) || parts.some(function (value) { return !isNumber(value) || value < -1e-6; });
    if (negative) {
      note(context, box, "A flow is negative here (the jet is slower than the flight): no split drawn");
      return;
    }
    var full = Math.max(ranges.energy.max, fuel, 1);
    var width = box.x1 - box.x0;
    var barH = 26;
    var y = box.y0 + 18;
    context.fillStyle = COLORS.ink_secondary;
    context.font = "11px " + COLORS.font;
    context.textAlign = "left";
    context.fillText("Fuel energy " + energyText(fuel) + " (bar length to scale with full throttle)", box.x0, y - 5);
    var x = box.x0;
    parts.forEach(function (value, k) {
      var w = width * Math.max(value, 0) / full;
      context.fillStyle = ENERGY_PARTS[k][2];
      context.fillRect(x, y, w, barH);
      if (w > 36) {
        context.fillStyle = k === 0 ? "#0b0b0b" : COLORS.ink_primary;
        context.font = "600 11px " + COLORS.font;
        context.textAlign = "center";
        context.fillText(TC.format(100 * value / fuel, 0) + " %", x + w / 2, y + 17);
      }
      x += w;
    });
    context.strokeStyle = COLORS.axis;
    context.strokeRect(box.x0, y, width, barH);
    var y2 = y + barH + 30;
    var compressor = sample.energy_compressor_work;
    context.fillStyle = COLORS.ink_secondary;
    context.font = "11px " + COLORS.font;
    context.textAlign = "left";
    context.fillText("Compressor work " + energyText(compressor) + " (circulates: turbine, shaft, compressor)",
      box.x0, y2 - 5);
    context.fillStyle = SERIES[0];
    context.fillRect(box.x0, y2, width * Math.max(compressor, 0) / full, 14);
    var legendY = y2 + 34;
    ENERGY_PARTS.forEach(function (part, k) {
      var ly = legendY + k * 18;
      context.fillStyle = part[2];
      context.fillRect(box.x0, ly - 9, 10, 10);
      context.fillStyle = COLORS.ink_primary;
      context.font = "11px " + COLORS.font;
      context.fillText(part[1] + ": " + energyText(parts[k]) + " (" + TC.format(100 * parts[k] / fuel, 1) + " %)",
        box.x0 + 15, ly);
    });
    state.energy = { fuel: fuel, jet: parts[0], closure: fuel - parts.reduce(function (a, b) { return a + b; }, 0) };
  }

  // --- Data recorder -----------------------------------------------------------------------------------------
  function engineTime(info) {
    var recorder = DATA.recorder;
    if (!recorder) return 0;
    return recorder.t_now + (DATA.paused ? 0 : info.elapsed);
  }

  function recordLive(info, now) {
    if (!DATA.recorder || !info.recorded || now - lastLiveRecord < LIVE_RECORD_MS) return;
    lastLiveRecord = now;
    var sample = info.recorded;
    var point = { t: engineTime(info), thrust: sample.thrust, T4: sample.stations["4"].T, T4_cmd: sample.T4_cmd,
      m_dot_f: sample.m_dot_f, m_dot_a: sample.m_dot_a };
    var last = liveRecord[liveRecord.length - 1];
    if (!last || point.t > last.t) liveRecord.push(point);
    var keep = point.t - DATA.recorder.window - 1;
    while (liveRecord.length && liveRecord[0].t < keep) liveRecord.shift();
  }

  function recorderSeries(field) {
    var history = DATA.recorder.history;
    var t = history.t.slice();
    var values = history[field].slice();
    liveRecord.forEach(function (point) {
      t.push(point.t);
      values.push(point[field]);
    });
    return { t: t, values: values };
  }

  function drawRecorder(panel, info) {
    var context = panel.context;
    context.clearRect(0, 0, panel.width, panel.height);
    var box = area(panel, { l: 56, r: 76, t: 4, b: 26 });
    if (!DATA.recorder) {
      note(context, box, "Start the engine to record");
      return;
    }
    var lanes = DATA.recorder.lanes;
    var now = engineTime(info);
    var windowStart = now - DATA.recorder.window;
    var laneH = (box.y1 - box.y0) / lanes.length;
    var xRange = [windowStart, now];
    var points = 0;
    lanes.forEach(function (lane, k) {
      var laneBox = { x0: box.x0, x1: box.x1, y0: box.y0 + k * laneH + 4, y1: box.y0 + (k + 1) * laneH - 4 };
      var last = k === lanes.length - 1;
      var ticks = TC.niceTicks(Math.max(windowStart, 0), now, 6);
      var ax = axes(context, laneBox, xRange, lane.range, {
        xTicks: ticks,
        noXLabels: !last,
        yTicks: [lane.range[0], lane.range[1]],
        xFormat: function (value) { return TC.format(value, 0) + " s"; },
      });
      context.fillStyle = COLORS.ink_secondary;
      context.font = "10px " + COLORS.font;
      context.textAlign = "left";
      context.fillText(lane.title, laneBox.x0 + 4, laneBox.y0 + 11);
      clip(context, laneBox);
      if (lane.command) {
        var command = recorderSeries("T4_cmd");
        context.setLineDash([5, 4]);
        context.strokeStyle = COLORS.ink_muted;
        context.lineWidth = 1.2;
        polyline(context, command.t, command.values.map(function (v) { return TC.convert(lane, v); }), ax.X, ax.Y);
        context.setLineDash([]);
      }
      var series = recorderSeries(lane.source);
      var shown = series.values.map(function (v) { return TC.convert(lane, v); });
      context.strokeStyle = SERIES[0];
      context.lineWidth = 1.8;
      polyline(context, series.t, shown, ax.X, ax.Y);
      context.restore();
      points += series.t.length;
      var latest = shown[shown.length - 1];
      context.fillStyle = COLORS.ink_primary;
      context.font = "600 12px " + COLORS.font;
      context.textAlign = "left";
      context.fillText(TC.formatGrouped(latest, lane.digits), laneBox.x1 + 6, (laneBox.y0 + laneBox.y1) / 2 + 4);
    });
    context.fillStyle = COLORS.ink_muted;
    context.font = "10px " + COLORS.font;
    context.textAlign = "right";
    context.fillText("engine time since START", box.x1, panel.height - 2);
    state.recorder = { points: points, t: now, live: liveRecord.length };
  }

  // --- Performance maps ------------------------------------------------------------------------------------
  function drawMap(panel, info, field) {
    var context = panel.context;
    context.clearRect(0, 0, panel.width, panel.height);
    var maps = current("maps", info);
    if (!maps) return;
    var map = maps.map;
    var box = area(panel, { l: 56, r: 50, t: 8, b: 38 });
    var ax = axes(context, box, [map.r_p[0], map.r_p[map.r_p.length - 1]], map.ranges[field], {
      xTitle: "Compressor pressure ratio r_p",
      yTitle: field === "tsfc" ? "TSFC [g/(kN s)]" : "Specific thrust [N s/kg]",
    });
    clip(context, box);
    map.T4.forEach(function (T4, k) {
      var highlight = k === map.highlight;
      context.strokeStyle = heat(T4, highlight ? 1 : 0.55);
      context.lineWidth = highlight ? 2.8 : 1.3;
      polyline(context, map.r_p, map[field][k], ax.X, ax.Y);
    });
    context.restore();
    context.font = "10px " + COLORS.font;
    context.textAlign = "left";
    var labels = [];
    map.T4.forEach(function (T4, k) { // label each curve at its right end, if that end is on the chart
      var values = map[field][k];
      for (var i = values.length - 1; i >= 0; i--) {
        if (isNumber(values[i])) {
          var y = ax.Y(values[i]);
          if (y !== null && y >= box.y0 && y <= box.y1) labels.push({ T4: T4, x: ax.X(map.r_p[i]), y: y, k: k });
          break;
        }
      }
    });
    labels.sort(function (a, b) { return a.y - b.y; });
    var lastY = -1e9;
    labels.forEach(function (label) { // skip labels that would overlap the one above
      if (label.y - lastY < LABEL_GAP && label.k !== map.highlight) return;
      context.fillStyle = heat(label.T4);
      context.fillText(TC.format(label.T4, 0) + " K", Math.min(label.x, box.x1) + 4, label.y + 3);
      lastY = label.y;
    });
    var sample = info.sample;
    if (!sample) {
      note(context, box, "Start the engine to see where it runs");
      return;
    }
    var value = field === "tsfc" ? sample.tsfc : sample.specific_thrust;
    youAreHere(context, panel, ax.X(DATA.design.r_p), ax.Y(value), sample.stations["4"].T, box,
      "r_p " + TC.format(DATA.design.r_p, 1) + ", T4 " + TC.format(sample.stations["4"].T, 0) + " K: "
      + TC.format(value, field === "tsfc" ? 2 : 0) + (field === "tsfc" ? " g/(kN s)" : " N s/kg"));
    state.marker = state.marker || {};
    state.marker[field] = { r_p: DATA.design.r_p, value: value };
  }

  function youAreHere(context, panel, x, y, T, box, text) {
    if (x === null || y === null) return;
    x = TC.clamp(x, box.x0, box.x1);
    y = TC.clamp(y, box.y0, box.y1);
    context.strokeStyle = COLORS.ink_primary;
    context.lineWidth = 1;
    context.setLineDash([3, 3]);
    context.beginPath();
    context.moveTo(x, box.y1);
    context.lineTo(x, y);
    context.stroke();
    context.setLineDash([]);
    marker(context, x, y, heat(T), MARKER_RADIUS);
    context.beginPath();
    context.arc(x, y, MARKER_RADIUS + 4, 0, 2 * Math.PI);
    context.strokeStyle = COLORS.ink_primary;
    context.lineWidth = 1.5;
    context.stroke();
    context.fillStyle = COLORS.ink_primary;
    context.font = "600 11px " + COLORS.font;
    var right = x > (box.x0 + box.x1) / 2;
    context.textAlign = right ? "right" : "left";
    context.fillText("you are here", x + (right ? -14 : 14), y - 8);
    if (panel.hover && Math.hypot(panel.hover.x - x, panel.hover.y - y) < HOVER_RADIUS) showTip(panel, text, x, y);
  }

  function drawOperatingLine(panel, info) {
    var context = panel.context;
    context.clearRect(0, 0, panel.width, panel.height);
    var maps = current("maps", info);
    if (!maps) return;
    var line = maps.line;
    var middle = Math.round(panel.height * 0.5);
    var upper = area(panel, { l: 56, r: 12, t: 8, b: 0 }, 8, middle - 6);
    var lower = area(panel, { l: 56, r: 12, t: 0, b: 38 }, middle + 6, panel.height - 38);
    var xRange = [0, 100];
    var top = axes(context, upper, xRange, line.ranges.thrust, { noXLabels: true, yTitle: "Thrust [kN]" });
    var bottom = axes(context, lower, xRange, line.ranges.tsfc, { xTitle: "Throttle [%]", yTitle: "TSFC" });
    context.strokeStyle = SERIES[1];
    context.lineWidth = 2;
    polyline(context, line.throttle, line.thrust, top.X, top.Y);
    polyline(context, line.throttle, line.tsfc, bottom.X, bottom.Y);
    var sample = info.sample;
    if (!sample) return;
    var throttle = 100 * sample.throttle_equiv;
    var T4 = sample.stations["4"].T;
    youAreHere(context, panel, top.X(throttle), top.Y(sample.thrust), T4, upper,
      TC.format(throttle, 0) + " % throttle: " + TC.format(sample.thrust, 2) + " kN");
    youAreHere(context, panel, bottom.X(throttle), bottom.Y(sample.tsfc), T4, lower,
      TC.format(throttle, 0) + " % throttle: TSFC " + TC.format(sample.tsfc, 2) + " g/(kN s)");
    state.marker = state.marker || {};
    state.marker.operating_line = { throttle: throttle, thrust: sample.thrust, tsfc: sample.tsfc };
  }

  // --- Live numbers -------------------------------------------------------------------------------------------
  function drawNumbers(panel, info) {
    var sample = info.sample;
    var rows;
    if (!sample) {
      rows = [["Engine", "stopped"]];
    } else {
      var etaP = sample.eta_p;
      var flying = isNumber(sample.stations["0"].V) && sample.stations["0"].V > 0;
      rows = [
        ["Thrust", TC.format(sample.thrust, 2) + " kN"],
        ["Specific thrust", TC.format(sample.specific_thrust, 1) + " N s/kg"],
        ["TSFC", TC.format(sample.tsfc, 2) + " g/(kN s)"],
        ["Fuel flow", TC.format(sample.m_dot_f, 4) + " kg/s"],
        ["Thermal efficiency", TC.format(sample.eta_th, 3)],
        ["Propulsive efficiency", flying ? TC.format(etaP, 3) : "N/A (static test)"],
        ["Overall efficiency", flying ? TC.format(sample.eta_o, 3) : "0 (static test)"],
        ["Heat input", TC.formatGrouped(sample.heat_input, 0) + " kW"],
      ];
    }
    panel.box.innerHTML = rows.map(function (row) { return "<div>" + row[0] + "<b>" + row[1] + "</b></div>"; }).join("");
  }

  // --- Frame loop ----------------------------------------------------------------------------------------------
  // Before and after one part (the part page's part, DATA.interactive.focus; SPEC 15.3):
  // bars that follow the playback. Parts on the air's path show temperature and pressure
  // at their inlet and outlet stations; the shaft and the fuel line compare the powers
  // they carry. Axes are fixed over idle to full throttle (DATA.ranges).
  function drawPart(panel, info) {
    var context = panel.context;
    context.clearRect(0, 0, panel.width, panel.height);
    var interactive = DATA.interactive || {};
    var spec = interactive.parts && interactive.parts[interactive.focus];
    var words = interactive.words || {};
    var ranges = current("ranges", info);
    var box = area(panel, { l: 10, r: 10, t: 6, b: 6 });
    if (!spec || !ranges) return;
    var sample = info.sample;
    if (!sample) {
      note(context, box, words.stopped || "Engine stopped");
      return;
    }
    var unit = DATA.chart_units.T;
    var groups;
    if (spec.station_in) {
      var a = sample.stations[spec.station_in];
      var b = sample.stations[spec.station_out];
      var labels = [String(words.before || "{s}").replace("{s}", spec.station_in),
        String(words.after || "{s}").replace("{s}", spec.station_out)];
      groups = [
        { title: "T [" + unit.label + "]", max: TC.convert(unit, ranges.along.T[1]), digits: 0,
          bars: [[labels[0], TC.convert(unit, a.T), heat(a.T)], [labels[1], TC.convert(unit, b.T), heat(b.T)]] },
        { title: "P [kPa]", max: ranges.along.P[1], digits: 1,
          bars: [[labels[0], a.P, SERIES[0]], [labels[1], b.P, SERIES[0]]] },
      ];
    } else {
      var shaft = interactive.focus === "shaft";
      groups = [{
        title: words.power_title || "Power [kW]",
        max: ranges.energy.max,
        digits: 0,
        bars: shaft
          ? [[words.turbine_label || "Turbine", sample.energy_turbine_work, SERIES[1]],
            [words.compressor_label || "Compressor", sample.energy_compressor_work, SERIES[0]]]
          : [[words.fuel_label || "Fuel energy", sample.energy_fuel, SERIES[1]],
            [words.jet_label || "Jet kinetic energy", sample.energy_jet_kinetic, SERIES[2]]],
      }];
    }
    var width = (box.x1 - box.x0) / groups.length;
    groups.forEach(function (group, g) {
      var x0 = box.x0 + g * width + 10;
      var x1 = box.x0 + (g + 1) * width - 10;
      var top = box.y0 + 30;
      var bottom = box.y1 - 22;
      context.fillStyle = COLORS.ink_secondary;
      context.font = "600 12px " + COLORS.font;
      context.textAlign = "center";
      context.fillText(group.title, (x0 + x1) / 2, box.y0 + 12);
      context.strokeStyle = COLORS.axis;
      context.lineWidth = 1;
      context.beginPath();
      context.moveTo(x0, bottom);
      context.lineTo(x1, bottom);
      context.stroke();
      var slot = (x1 - x0) / group.bars.length;
      group.bars.forEach(function (bar, k) {
        var value = bar[1];
        var cx = x0 + slot * (k + 0.5);
        var barWidth = Math.min(slot * 0.55, 70);
        var fraction = isNumber(value) && group.max > 0 ? TC.clamp(value / group.max, 0, 1) : 0;
        var y = bottom - fraction * (bottom - top);
        context.fillStyle = bar[2];
        context.fillRect(cx - barWidth / 2, y, barWidth, bottom - y);
        context.fillStyle = COLORS.ink_primary;
        context.font = "600 12px " + COLORS.font;
        context.fillText(isNumber(value) ? TC.formatGrouped(value, group.digits) : "n/a", cx, y - 5);
        context.fillStyle = COLORS.ink_muted;
        context.font = "11px " + COLORS.font;
        context.fillText(bar[0], cx, bottom + 14);
      });
    });
  }

  var DRAW = {
    part: drawPart,
    numbers: drawNumbers,
    ts: function (panel, info) { drawCycle(panel, info, "ts"); },
    pv: function (panel, info) { drawCycle(panel, info, "pv"); },
    along: drawAlong,
    energy: drawEnergy,
    recorder: drawRecorder,
    map_thrust: function (panel, info) { drawMap(panel, info, "specific_thrust"); },
    map_tsfc: function (panel, info) { drawMap(panel, info, "tsfc"); },
    operating_line: drawOperatingLine,
  };

  function draw(panel, info) {
    var painter = DRAW[panel.id];
    if (painter && !panel.hidden) painter(panel, info);
  }

  window.LiveCharts = {
    init: function (container) {
      if (!container || !DATA.panels || !DATA.panels.length) return;
      panels = DATA.panels.map(function (spec) { return createPanel(container, spec); });
      state.panels = panels.map(function (panel) { return panel.id; });
      window.addEventListener("resize", layout);
      createTabs(container);
      layout();
    },
    frame: function (info) {
      if (!panels.length) return;
      var now = performance.now();
      recordLive(info, now);
      if (info.target !== undefined) updateTrace(info.target);
      var progress = traceProgress(now);
      if (trace.phase === "tracing" && progress >= 1) {
        finishTrace();
        dirty = true; // one more frame draws the finished cycle (pen tip gone)
      }
      var tracing = trace.phase === "tracing" || trace.pendingSig !== null;
      // for the browser checks (tests/test_browser_trace.py)
      state.trace = { progress: progress, phase: trace.pendingSig !== null ? "pending" : trace.phase, run: trace.run,
                      speed: trace.speed, reduced: REDUCED_MOTION, animate: animateOn(), sig: trace.sig,
                      pending: trace.pendingSig, waited: trace.waited === undefined ? null : trace.waited,
                      ghost: !!trace.ghost, axes: trace.axes ? JSON.stringify(trace.axes) : null,
                      draw: state.draw };
      var changing = info.playing || info.tween < 1 || dirty || tracing;
      if (changing && now - lastDraw >= REDRAW_MS) {
        panels.forEach(function (panel) { draw(panel, info); });
        lastDraw = now;
        lastRecorderDraw = now;
        dirty = false;
        draws += 1;
      } else if (DATA.recorder && now - lastRecorderDraw >= RECORDER_MS) {
        panels.forEach(function (panel) {
          if (panel.id === "recorder") draw(panel, info);
        });
        lastRecorderDraw = now;
      }
      state.draws = draws;
    },
  };
};
