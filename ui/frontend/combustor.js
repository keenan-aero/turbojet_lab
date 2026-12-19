/*
 * Jet Engine Test Cell: the Combustor Lab cross-section (SPEC 16.2.2-16.2.4), the
 * "combustor" kind of the two-way component (ui/tc_component.py).
 *
 * A meridional section of an annular combustor, drawn on a 1200 x 500 design grid:
 * compressor air arriving, the combustor pre-diffuser, the outer and inner casings
 * and annuli, the liner with its dome, swirler, fuel injector and igniter, the
 * primary, intermediate (with wall-cooling slots) and dilution holes, and the exit
 * to the turbine nozzle guide vanes. Below it, the temperature and pressure along
 * the combustor.
 *
 * Nothing here computes physics. Python (analysis/combustor_lab.py) sends a list of
 * full model states ("frames") from the old setting to the new one; the drawing
 * plays them in order, and every number it prints is one of those model values
 * (the nearest frame during a transition). What the drawing adds is only motion:
 *  - air particles move with speeds scaled to the model's volume flow (m_dot/rho)
 *    through the drawn passages, and through the liner holes at the model's jet
 *    speed sqrt(2 dP/rho3); with no pressure drop no air goes through the holes;
 *  - fuel droplets leave the injector at a rate scaled to the fuel flow; the
 *    share 1 - (efficiency factor) of them passes through unburned;
 *  - the flame fills the primary zone up to the model's flame length, colored by
 *    the model's temperature at each position; it lifts and breaks up inside the
 *    lean band and is gone after a flameout;
 *  - soot (qualitative) forms when the primary zone is rich and reaches the exit
 *    only when the model's smoke flag is set.
 * Colors are a temperature map (the same heat scale as every chart), not the
 * flame's real color, unless "Realistic look" is on.
 */
window.TC_MODULES = window.TC_MODULES || {};
window.TC_MODULES.combustor = function (P) {
  "use strict";

  var C = P.colors;
  var Wd = P.words;
  var G = P.geometry;
  var X = P.x; // positions along the liner, 0 (dome) to 1 (exit)
  var FRAMES = P.frames;
  var KEEP = window.TC_KEEP.combustor || (window.TC_KEEP.combustor = {});
  var MOUNT = window.TC_MOUNT;
  var REDUCED = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  // --- Design grid -----------------------------------------------------------------------------------
  var W = 1200, H = 500, CHART_H = 230;
  var CY = 235; // centerline of the liner
  var LINER_X0 = 270, LINER_X1 = 1050; // dome and exit of the liner
  var CASE_TOP = 70, CASE_BOT = 400; // outer and inner casing
  var LINER_TOP = 132, LINER_BOT = 338; // liner walls in the burning zones
  var EXIT_TOP = 182, EXIT_BOT = 288; // the liner narrows toward the turbine
  var NARROW_X = 0.80; // where the liner starts to narrow (fraction of its length)
  var INLET_X0 = 30, DIFFUSER_X1 = 222; // compressor exit and end of the pre-diffuser
  var INLET_HALF = 22, DIFFUSER_HALF = 62; // half-heights of the pre-diffuser passage
  var NGV_X = 1085; // turbine nozzle guide vanes
  var TIP = [256, CY]; // fuel injector tip
  var ROW1 = 16, ROW2 = 40; // label rows above the casing
  var ROW3 = CASE_BOT + 18, ROW4 = CASE_BOT + 42; // label rows below it (the zone names sit at H - 14)
  var Q_REF = G.q_ref; // m^3/s, the default engine's volume flow (particle speed reference)
  var JET_REF = G.jet_ref; // m/s, the default jet speed
  var MAX_AIR = 750, MAX_DROPS = 260, MAX_SOOT = 160, FLAME_BLOBS = 56;

  function LX(x) { return LINER_X0 + x * (LINER_X1 - LINER_X0); }
  function xOf(px) { return (px - LINER_X0) / (LINER_X1 - LINER_X0); }
  function linerTop(x) { return x < NARROW_X ? LINER_TOP : LINER_TOP + (EXIT_TOP - LINER_TOP) * (x - NARROW_X) / (1 - NARROW_X); }
  function linerBot(x) { return x < NARROW_X ? LINER_BOT : LINER_BOT + (EXIT_BOT - LINER_BOT) * (x - NARROW_X) / (1 - NARROW_X); }
  function diffuserHalf(px) {
    var w = Math.min(Math.max((px - INLET_X0) / (DIFFUSER_X1 - INLET_X0), 0), 1);
    return INLET_HALF + (DIFFUSER_HALF - INLET_HALF) * w;
  }
  function clamp(v, a, b) { return Math.min(Math.max(v, a), b); }
  function lerp(a, b, w) { return a + (b - a) * w; }

  // --- Heat scale (same stops as ui/theme.py) --------------------------------------------------------
  function hexRgb(hex) { return [parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16)]; }
  var STOPS = P.heat_scale.map(function (s) { return [s[0], hexRgb(s[1])]; });
  function heatRgb(T) {
    T = clamp(T, STOPS[0][0], STOPS[STOPS.length - 1][0]);
    for (var i = 1; i < STOPS.length; i++) {
      if (T <= STOPS[i][0]) {
        var a = STOPS[i - 1], b = STOPS[i], w = (T - a[0]) / (b[0] - a[0]);
        return [lerp(a[1][0], b[1][0], w), lerp(a[1][1], b[1][1], w), lerp(a[1][2], b[1][2], w)];
      }
    }
    return STOPS[STOPS.length - 1][1];
  }
  function rgba(rgb, a) { return "rgba(" + Math.round(rgb[0]) + "," + Math.round(rgb[1]) + "," + Math.round(rgb[2]) + "," + a + ")"; }
  // "Realistic look": blue at the flame base, then the yellow-orange glow of hot soot.
  function realisticRgb(T, phi) {
    var w = clamp((T - 1300) / 1200, 0, 1);
    var soot = clamp((phi - 0.8) / 0.6, 0, 1);
    var blue = [70, 110, 255], orange = [255, 150, 40], yellow = [255, 225, 120];
    var hot = [lerp(orange[0], yellow[0], w), lerp(orange[1], yellow[1], w), lerp(orange[2], yellow[2], w)];
    return [lerp(blue[0], hot[0], soot), lerp(blue[1], hot[1], soot), lerp(blue[2], hot[2], soot)];
  }

  // --- Page ------------------------------------------------------------------------------------------
  var style = document.createElement("style");
  style.textContent = [
    "html, body { margin: 0; padding: 0; background: transparent; color: " + C.ink_primary + "; font-family: " + C.font + "; }",
    ".cl-card { position: relative; background: " + C.page + "; border: 1px solid " + C.axis + "; border-radius: 10px; padding: 8px; }",
    ".cl-bar { display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: center; margin: 0 0 6px; font-size: 12px; color: " + C.ink_secondary + "; }",
    ".cl-legend { display: flex; align-items: center; gap: 6px; }",
    ".cl-legend canvas { border-radius: 3px; }",
    ".cl-toggle { min-height: 44px; padding: 6px 14px; border-radius: 22px; border: 1px solid " + C.axis + "; cursor: pointer;",
    "  background: " + C.surface_raised + "; color: " + C.ink_primary + "; font: 600 13px " + C.font + "; }",
    ".cl-toggle[aria-pressed='true'] { border-color: " + C.warning + "; }",
    ".cl-toggle:focus-visible { outline: 2px solid " + C.ink_primary + "; outline-offset: 2px; }",
    ".cl-status { font-weight: 600; }",
    ".cl-status.critical { color: " + C.critical + "; } .cl-status.caution { color: " + C.warning + "; } .cl-status.ok { color: " + C.good + "; }",
    "canvas.cl-main, canvas.cl-chart { display: block; width: 100%; }",
    ".cl-tip { position: absolute; display: none; pointer-events: none; background: " + C.surface_raised + "; border: 1px solid " + C.axis + ";",
    "  border-radius: 6px; padding: 5px 8px; font-size: 12px; line-height: 1.45; color: " + C.ink_primary + "; white-space: nowrap; z-index: 5;",
    "  font-variant-numeric: tabular-nums; }",
    ".cl-note { font-size: 11px; color: " + C.ink_muted + "; margin: 4px 2px 0; }",
  ].join("\n");
  document.head.appendChild(style);

  var root = document.getElementById("root");
  var card = document.createElement("div");
  card.className = "cl-card";
  root.appendChild(card);
  var bar = document.createElement("div");
  bar.className = "cl-bar";
  card.appendChild(bar);
  var status = document.createElement("span");
  status.className = "cl-status";
  bar.appendChild(status);
  var legend = document.createElement("span");
  legend.className = "cl-legend";
  bar.appendChild(legend);
  var legendCanvas = document.createElement("canvas");
  legendCanvas.width = 160; legendCanvas.height = 14;
  legendCanvas.style.width = "160px"; legendCanvas.style.height = "14px";
  var legendLow = document.createElement("span"), legendHigh = document.createElement("span");
  legendLow.textContent = P.legend_range[0] + " K";
  legendHigh.textContent = P.legend_range[1] + " K";
  legend.appendChild(legendLow); legend.appendChild(legendCanvas); legend.appendChild(legendHigh);
  var legendNote = document.createElement("span");
  bar.appendChild(legendNote);
  var toggle = document.createElement("button");
  toggle.className = "cl-toggle";
  toggle.type = "button";
  toggle.textContent = Wd.realistic;
  bar.appendChild(toggle);
  var realistic = !!KEEP.realistic;
  function setToggle() {
    toggle.setAttribute("aria-pressed", realistic ? "true" : "false");
    legend.style.display = realistic ? "none" : "flex";
    legendNote.textContent = realistic ? Wd.realistic_note : Wd.legend_note;
  }
  toggle.addEventListener("click", function () { realistic = !realistic; KEEP.realistic = realistic; setToggle(); });
  setToggle();
  (function drawLegend() {
    var g = legendCanvas.getContext("2d");
    for (var i = 0; i < 160; i++) {
      g.fillStyle = rgba(heatRgb(lerp(P.legend_range[0], P.legend_range[1], i / 159)), 1);
      g.fillRect(i, 0, 1, 14);
    }
  })();

  var canvas = document.createElement("canvas");
  canvas.className = "cl-main";
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", Wd.aria);
  card.appendChild(canvas);
  var chart = document.createElement("canvas");
  chart.className = "cl-chart";
  chart.setAttribute("role", "img");
  chart.setAttribute("aria-label", Wd.chart_aria);
  card.appendChild(chart);
  var tip = document.createElement("div");
  tip.className = "cl-tip";
  card.appendChild(tip);
  var note = document.createElement("div");
  note.className = "cl-note";
  note.textContent = Wd.motion_note;
  card.appendChild(note);
  var ctx = canvas.getContext("2d"), cctx = chart.getContext("2d");
  var scale = 1, compact = false, dpr = window.devicePixelRatio || 1;

  function layout() {
    var width = Math.max(card.clientWidth - 16, 200);
    scale = width / W;
    compact = width < 700;
    canvas.width = Math.round(width * dpr); canvas.height = Math.round(H * scale * dpr);
    canvas.style.height = Math.round(H * scale) + "px";
    var chartH = compact ? 200 : CHART_H;
    chart.width = Math.round(width * dpr); chart.height = Math.round(chartH * dpr);
    chart.style.height = chartH + "px";
  }
  layout();
  window.addEventListener("resize", layout);

  // --- Frames: which model state is showing ------------------------------------------------------------
  if (KEEP.round !== P.round) {
    KEEP.round = P.round;
    KEEP.start = performance.now();
  }
  var DURATION = REDUCED ? 0 : P.duration * 1000; // ms

  function progress(now) { return DURATION > 0 ? clamp((now - KEEP.start) / DURATION, 0, 1) : 1; }

  function blend(a, b, w) {
    if (a === null || b === null || a === undefined || b === undefined) return w < 0.5 ? a : b;
    if (typeof a === "number") return lerp(a, b, w);
    if (Array.isArray(a)) return a.map(function (v, i) { return blend(v, b[i], w); });
    return w < 0.5 ? a : b;
  }

  function stateAt(now) {
    var u = progress(now) * (FRAMES.length - 1);
    var i = Math.min(Math.floor(u), FRAMES.length - 2);
    if (FRAMES.length === 1) return { s: FRAMES[0], shown: FRAMES[0], u: 0 };
    var w = u - i;
    var a = FRAMES[i], b = FRAMES[i + 1], s = {};
    Object.keys(b).forEach(function (key) { s[key] = key === "flags" ? b.flags : blend(a[key], b[key], w); });
    s.flameout = w < 0.5 ? a.flameout : b.flameout;
    s.smoke = w < 0.5 ? a.smoke : b.smoke;
    return { s: s, shown: FRAMES[Math.round(u)], u: u };
  }

  function profileAt(s, x) {
    var n = X.length - 1, u = clamp(x, 0, 1) * n, i = Math.min(Math.floor(u), n - 1), w = u - i;
    return lerp(s.T[i], s.T[i + 1], w);
  }

  function admittedAt(s, x) {
    var p = s.split[0], m = s.split[1], d = s.split[2];
    var a0 = G.intermediate_span[0], a1 = G.intermediate_span[1], b0 = G.dilution_span[0], b1 = G.dilution_span[1];
    if (x <= a0) return p;
    if (x <= a1) return p + m * (x - a0) / (a1 - a0);
    if (x <= b0) return p + m;
    if (x <= b1) return p + m + d * (x - b0) / (b1 - b0);
    return 1;
  }

  // --- Particles ------------------------------------------------------------------------------------
  var air = KEEP.air || (KEEP.air = []);
  var drops = KEEP.drops || (KEEP.drops = []);
  var soot = KEEP.soot || (KEEP.soot = []);
  var flames = KEEP.flames || (KEEP.flames = []);
  var spawnAir = 0, spawnDrop = 0, spawnSoot = 0;

  // Routes: which hole row (or the swirler) a parcel of air takes, by the model's air split.
  // The primary share is drawn half through the swirler and half through the primary holes.
  function pickRoute(s) {
    var p = s.split[0], m = s.split[1], r = Math.random();
    if (r < p / 2) return { row: null };
    var side = Math.random() < 0.5 ? -1 : 1;
    if (r < p) return { row: G.rows.primary[0], side: side, kind: "primary" };
    if (r < p + m) return { row: G.rows.intermediate[Math.floor(Math.random() * G.rows.intermediate.length)], side: side, kind: "intermediate" };
    return { row: G.rows.dilution[Math.floor(Math.random() * G.rows.dilution.length)], side: side, kind: "dilution" };
  }

  function volumeFactor(s) { return (s.air / s.rho3) / Q_REF; } // volume flow relative to the default engine

  function coreSpeed(s, x) {
    // continuity inside the liner: u ~ m_dot*X*R*T/(P*A), relative to the default engine
    var height = linerBot(x) - linerTop(x);
    return 34 * volumeFactor(s) * admittedAt(s, x) * (profileAt(s, x) / s.T3) * (s.P3 / s.P4) * ((LINER_BOT - LINER_TOP) / height);
  }

  function stepAir(s, dt) {
    var vf = volumeFactor(s);
    var jet = s.jet / JET_REF; // jet speed relative to the default
    spawnAir += dt * 95 * Math.min(s.air / 50, 3.5) * (REDUCED ? 0.4 : 1);
    while (spawnAir >= 1 && air.length < MAX_AIR) {
      spawnAir -= 1;
      air.push({ x: INLET_X0, y: CY + (Math.random() * 2 - 1) * INLET_HALF * 0.9, stage: 0, route: pickRoute(s), age: 0, swirl: 0 });
    }
    if (spawnAir > 4) spawnAir = 0;
    var speedScale = REDUCED ? 0.4 : 1;
    for (var k = air.length - 1; k >= 0; k--) {
      var a = air[k];
      a.age += dt;
      var route = a.route;
      if (a.stage === 0) { // compressor exit and pre-diffuser: slows as the passage widens
        var half = diffuserHalf(a.x);
        a.x += dt * speedScale * 190 * vf * (INLET_HALF / half);
        var lane = route.row === null ? CY + (a.y - CY) * 0.5 : CY + route.side * (CY - (CASE_TOP + LINER_TOP) / 2);
        if (a.x > DIFFUSER_X1 - 20) a.y = lerp(a.y, lane, clamp(dt * 3, 0, 1));
        else a.y = CY + (a.y - CY) * (diffuserHalf(a.x) / Math.max(half, 1));
        if (a.x >= LINER_X0 - 18) {
          if (route.row === null) { a.stage = 3; a.x = LINER_X0 + 4; a.cx = LX(0.11); a.cy = CY + (a.y > CY ? 1 : -1) * 52; a.swirl = 0; }
          else { a.stage = 1; a.y = route.side < 0 ? (CASE_TOP + LINER_TOP) / 2 : (CASE_BOT + LINER_BOT) / 2; a.y += (Math.random() - 0.5) * 30; }
        }
      } else if (a.stage === 1) { // annulus, outside the liner at P3
        var target = LX(route.row);
        var annulusSpeed = jet > 0.02 ? 120 * vf : 12 * vf; // with no pressure drop the annulus air barely moves
        a.x += dt * speedScale * annulusSpeed;
        if (a.x >= target && jet > 0.02) { a.stage = 2; a.x = target + (Math.random() - 0.5) * 6; a.depth = 0; }
        if (a.x > LINER_X1 || a.age > 30) { air.splice(k, 1); continue; }
      } else if (a.stage === 2) { // a jet through a liner hole, at the model's jet speed
        var reach = (route.kind === "dilution" ? 92 : route.kind === "intermediate" ? 70 : 58) * clamp(jet, 0, 1.6);
        var step = dt * speedScale * 210 * jet;
        a.depth += step;
        a.y += -route.side * step;
        a.x += dt * speedScale * coreSpeed(s, xOf(a.x)) * 0.4;
        var wall = route.side < 0 ? linerTop(xOf(a.x)) : linerBot(xOf(a.x));
        if (a.depth > reach + Math.abs(wall - (route.side < 0 ? CASE_TOP + 31 : CASE_BOT - 31))) { a.stage = 4; }
      } else if (a.stage === 3) { // swirler air: round the recirculation eddy, then downstream
        a.swirl += dt * speedScale * 2.4;
        var turn = route.side === undefined ? (a.cy > CY ? 1 : -1) : route.side;
        var radius = 34 + 12 * Math.sin(a.age * 3 + k);
        a.x = a.cx + radius * Math.cos(a.swirl * turn);
        a.y = a.cy + radius * Math.sin(a.swirl * turn) * 0.9;
        if (a.swirl > 2 * Math.PI * (0.9 + Math.random() * 0.4)) { a.stage = 4; }
      } else { // core flow inside the liner (at P4), speeding up as the gas heats and the liner narrows
        var x = xOf(a.x);
        a.x += dt * speedScale * Math.max(coreSpeed(s, x), 20);
        var top = linerTop(x) + 4, bot = linerBot(x) - 4;
        a.y = clamp(lerp(a.y, CY, clamp(dt * 0.25, 0, 1)), top, bot);
        if (a.x > NGV_X + 70) { air.splice(k, 1); continue; }
      }
    }
  }

  function stepDrops(s, dt) {
    var unburned = s.flameout ? 1 : 1 - s.eff;
    spawnDrop += dt * 80 * Math.min(s.fuel / G.fuel_ref, 3) * (REDUCED ? 0.4 : 1);
    while (spawnDrop >= 1 && drops.length < MAX_DROPS) {
      spawnDrop -= 1;
      var angle = (Math.random() < 0.5 ? -1 : 1) * (0.42 + Math.random() * 0.36); // hollow cone
      drops.push({ x: TIP[0], y: TIP[1], vx: Math.cos(angle) * 150, vy: Math.sin(angle) * 150, r: 2.6,
                   unburned: Math.random() < unburned, life: 0, lane: (Math.random() * 2 - 1) * 70 });
    }
    if (spawnDrop > 4) spawnDrop = 0;
    for (var k = drops.length - 1; k >= 0; k--) {
      var d = drops[k];
      d.life += dt;
      d.x += d.vx * dt; d.y += d.vy * dt;
      d.vx = lerp(d.vx, Math.max(coreSpeed(s, xOf(d.x)), 30), clamp(dt * 1.5, 0, 1));
      d.vy *= Math.pow(0.25, dt);
      var x = xOf(d.x);
      if (d.life > 0.3) d.y = lerp(d.y, CY + d.lane, clamp(dt * 0.8, 0, 1)); // each droplet drifts to its own lane
      d.y = clamp(d.y, linerTop(x) + 12, linerBot(x) - 12);
      if (!d.unburned) d.r -= dt * 4.2; // evaporates and burns
      if (d.r <= 0.3 || d.x > NGV_X + 70) drops.splice(k, 1);
    }
  }

  function stepSoot(s, dt) {
    var rich = Math.max(s.phi_p - 1, 0);
    spawnSoot += dt * 45 * Math.min(rich, 1.5) * (s.flameout ? 0 : 1);
    while (spawnSoot >= 1 && soot.length < MAX_SOOT) {
      spawnSoot -= 1;
      var x0 = 0.04 + Math.random() * Math.max(Math.min(s.flame_end, 0.9) - 0.04, 0.05);
      soot.push({ x: LX(x0), y: CY + (Math.random() * 2 - 1) * 70, a: 0.55 });
    }
    if (spawnSoot > 4) spawnSoot = 0;
    var burnout = s.smoke ? 2 : Math.min(s.flame_end + 0.12, 0.95); // soot burns where the air arrives
    for (var k = soot.length - 1; k >= 0; k--) {
      var p = soot[k], x = xOf(p.x);
      p.x += dt * Math.max(coreSpeed(s, x), 25);
      p.y = clamp(p.y + (Math.random() - 0.5) * 20 * dt, linerTop(x) + 3, linerBot(x) - 3);
      if (x > burnout) p.a -= dt * 1.6;
      if (p.a <= 0 || p.x > NGV_X + 70) soot.splice(k, 1);
    }
  }

  function stepFlames(s, dt) {
    while (flames.length < FLAME_BLOBS) flames.push({ x: Math.random(), y: Math.random() * 2 - 1, life: Math.random(), size: 0.7 + Math.random() * 0.6 });
    flames.forEach(function (f) {
      f.life += dt * (REDUCED ? 0.4 : 1.6) * (0.6 + Math.random() * 0.8);
      if (f.life > 1) { f.life = 0; f.x = Math.random(); f.y = Math.random() * 2 - 1; f.size = 0.7 + Math.random() * 0.6; }
    });
  }

  // --- Drawing ----------------------------------------------------------------------------------------
  function path(points) {
    ctx.beginPath();
    ctx.moveTo(points[0][0], points[0][1]);
    for (var i = 1; i < points.length; i++) ctx.lineTo(points[i][0], points[i][1]);
  }

  function linerOutline(top) {
    var pts = [];
    for (var i = 0; i <= 40; i++) { var x = i / 40; pts.push([LX(x), top ? linerTop(x) : linerBot(x)]); }
    return pts;
  }

  function drawGas(s) {
    // temperature map inside the liner, strip by strip
    for (var px = LINER_X0; px < LINER_X1; px += 4) {
      var x = xOf(px + 2);
      var T = s.flameout ? s.T3 : profileAt(s, x);
      var col = realistic ? [40, 34, 32] : heatRgb(T);
      ctx.fillStyle = rgba(col, realistic ? 0.55 : 0.26);
      ctx.fillRect(px, linerTop(x), 4, linerBot(x) - linerTop(x));
    }
    // the gas leaving to the turbine
    var T4 = s.flameout ? s.T3 : s.T4;
    ctx.fillStyle = rgba(realistic ? [60, 50, 45] : heatRgb(T4), 0.3);
    ctx.fillRect(LINER_X1, EXIT_TOP, NGV_X + 70 - LINER_X1, EXIT_BOT - EXIT_TOP);
  }

  function drawJets(s, t) {
    var jet = s.jet / JET_REF;
    if (jet <= 0.02) return;
    var rows = [["primary", G.rows.primary, 52, 7], ["intermediate", G.rows.intermediate, 68, 7], ["dilution", G.rows.dilution, 92, 11]];
    var cool = realistic ? [150, 170, 200] : heatRgb(s.T3);
    rows.forEach(function (row) {
      row[1].forEach(function (xr) {
        [-1, 1].forEach(function (side) {
          var px = LX(xr), wall = side < 0 ? linerTop(xr) : linerBot(xr), half = row[3];
          var reach = row[2] * clamp(jet, 0, 1.6) * (1 + 0.06 * Math.sin(t * 9 + xr * 40 + side));
          var tipX = px + reach * 0.28, tipY = wall - side * reach;
          var g = ctx.createLinearGradient(px, wall, tipX, tipY);
          g.addColorStop(0, rgba(cool, 0.7));
          g.addColorStop(0.7, rgba(cool, 0.25));
          g.addColorStop(1, rgba(cool, 0));
          ctx.fillStyle = g;
          ctx.beginPath();
          ctx.moveTo(px - half, wall);
          ctx.quadraticCurveTo(px - half * 0.4, wall - side * reach * 0.55, tipX, tipY);
          ctx.quadraticCurveTo(px + half * 1.6, wall - side * reach * 0.45, px + half, wall);
          ctx.closePath();
          ctx.fill();
        });
      });
    });
  }

  function drawFlame(s, t) {
    if (s.flameout) return;
    var lift = clamp((G.lean_unstable - s.phi_p) / (G.lean_unstable - G.lean_blowout), 0, 1); // 0 steady, 1 at blowout
    var begin = 0.015 + 0.16 * lift;
    var end = Math.max(s.flame_end, begin + 0.05);
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    flames.forEach(function (f, i) {
      if (lift > 0 && ((i * 7919 + Math.floor(t * 6)) % 10) < lift * 7) return; // breaks up near blowout
      var x = begin + f.x * (end - begin);
      var narrow = x < 0.04 ? 0.35 : x > G.primary_end ? 0.75 : 1;
      var px = LX(x) + 10 * f.life;
      var py = CY + f.y * 74 * narrow + Math.sin(t * 5 + i) * 5;
      var T = profileAt(s, x) * (0.96 + 0.05 * Math.sin(t * 13 + i * 2.1));
      var col = realistic ? realisticRgb(T, s.phi_p) : heatRgb(T);
      var r = 22 * f.size * (0.8 + 0.3 * Math.min(s.phi_p, 1.4)) * (1 - 0.4 * Math.abs(f.life - 0.5));
      var alpha = (0.34 - 0.2 * lift) * Math.sin(Math.PI * f.life);
      ctx.save();
      ctx.translate(px, py);
      ctx.rotate(0.35 * f.y * Math.sin(t * 2 + i));
      ctx.scale(1.7, 0.75);
      var g = ctx.createRadialGradient(0, 0, 0, 0, 0, r);
      g.addColorStop(0, rgba(col, alpha));
      g.addColorStop(0.6, rgba(col, alpha * 0.45));
      g.addColorStop(1, rgba(col, 0));
      ctx.fillStyle = g;
      ctx.beginPath(); ctx.arc(0, 0, r, 0, 2 * Math.PI); ctx.fill();
      ctx.restore();
    });
    ctx.restore();
  }
  function cz_primaryEnd() { return G.primary_end; }

  function drawEddies(t) {
    ctx.save();
    ctx.strokeStyle = rgba(hexRgb(C.ink_secondary), 0.35);
    ctx.lineWidth = 1.4;
    ctx.setLineDash([5, 5]);
    ctx.lineDashOffset = -t * 30;
    [-1, 1].forEach(function (side) {
      var cx = LX(0.11), cy = CY + side * 52;
      ctx.beginPath();
      ctx.ellipse(cx, cy, 44, 34, 0, 0, 2 * Math.PI);
      ctx.stroke();
      // arrowhead showing the turning direction (counter-rotating pair)
      var a = side < 0 ? -Math.PI / 2 : Math.PI / 2;
      var ax = cx + 44 * Math.cos(a + 0.6), ay = cy + 34 * Math.sin(a + 0.6);
      ctx.setLineDash([]);
      ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(ax - 7, ay - side * 4); ctx.lineTo(ax - 3, ay + side * 7); ctx.closePath();
      ctx.fillStyle = rgba(hexRgb(C.ink_secondary), 0.5); ctx.fill();
      ctx.setLineDash([5, 5]);
    });
    ctx.restore();
  }

  function drawHardware(s) {
    var steel = C.ink_muted, edge = C.ink_secondary;
    ctx.lineWidth = 3;
    ctx.strokeStyle = edge;
    // compressor exit and pre-diffuser walls
    [-1, 1].forEach(function (side) {
      var pts = [];
      for (var px = INLET_X0; px <= DIFFUSER_X1; px += 8) pts.push([px, CY + side * diffuserHalf(px)]);
      path(pts); ctx.stroke();
    });
    // outer and inner casing
    ctx.lineWidth = 5;
    path([[DIFFUSER_X1, CY - DIFFUSER_HALF], [DIFFUSER_X1 + 10, CASE_TOP], [LX(0.84), CASE_TOP], [LINER_X1 + 4, EXIT_TOP - 10], [NGV_X + 70, EXIT_TOP - 10]]);
    ctx.stroke();
    path([[DIFFUSER_X1, CY + DIFFUSER_HALF], [DIFFUSER_X1 + 10, CASE_BOT], [LX(0.84), CASE_BOT], [LINER_X1 + 4, EXIT_BOT + 10], [NGV_X + 70, EXIT_BOT + 10]]);
    ctx.stroke();
    // liner walls with the dome and snout
    ctx.lineWidth = 3.2;
    ctx.strokeStyle = steel;
    [true, false].forEach(function (top) {
      var pts = linerOutline(top);
      var side = top ? -1 : 1;
      pts.unshift([LINER_X0 - 20, CY + side * 40]);
      path(pts); ctx.stroke();
    });
    // swirler vanes in the snout opening
    ctx.lineWidth = 2;
    ctx.strokeStyle = edge;
    for (var i = 0; i < 6; i++) {
      var yy = CY - 36 + i * 14.4;
      if (Math.abs(yy - CY) < 8) continue;
      ctx.beginPath(); ctx.moveTo(LINER_X0 - 16, yy - 4); ctx.lineTo(LINER_X0 - 6, yy + 4); ctx.stroke();
    }
    // fuel injector: stem from the outer casing to the tip on the axis
    ctx.lineWidth = 6;
    ctx.strokeStyle = edge;
    path([[DIFFUSER_X1 - 10, CASE_TOP - 18], [DIFFUSER_X1 + 6, CASE_TOP + 20], [TIP[0] - 18, TIP[1] - 18], [TIP[0] - 4, TIP[1]]]);
    ctx.stroke();
    ctx.fillStyle = edge;
    ctx.beginPath(); ctx.arc(TIP[0] - 2, TIP[1], 5, 0, 2 * Math.PI); ctx.fill();
    // igniter
    var ig = LX(0.15);
    ctx.lineWidth = 7;
    ctx.strokeStyle = steel;
    path([[ig, CASE_TOP - 14], [ig, LINER_TOP + 2]]); ctx.stroke();
    ctx.lineWidth = 2; ctx.strokeStyle = C.warning;
    path([[ig, LINER_TOP + 2], [ig, LINER_TOP + 9]]); ctx.stroke();
    // holes: gaps in the liner wall (dilution biggest)
    function hole(xr, half, color) {
      [-1, 1].forEach(function (side) {
        var y = side < 0 ? linerTop(xr) : linerBot(xr);
        ctx.fillStyle = C.page;
        ctx.fillRect(LX(xr) - half, y - 3, 2 * half, 6);
        ctx.strokeStyle = color; ctx.lineWidth = 1.5;
        ctx.strokeRect(LX(xr) - half, y - 3, 2 * half, 6);
      });
    }
    G.rows.primary.forEach(function (xr) { hole(xr, 7, edge); });
    G.rows.intermediate.forEach(function (xr) { hole(xr, 7, edge); });
    G.rows.dilution.forEach(function (xr) { hole(xr, 11, edge); });
    // wall-cooling slots: short film lines along the inside of the liner
    ctx.strokeStyle = rgba(heatRgb(s.T3), 0.8); ctx.lineWidth = 1.5;
    G.rows.cooling.forEach(function (xr) {
      [-1, 1].forEach(function (side) {
        var y = (side < 0 ? linerTop(xr) : linerBot(xr)) - side * 4;
        path([[LX(xr) - 6, y], [LX(xr) + 26, y]]); ctx.stroke();
      });
    });
    // turbine nozzle guide vanes
    ctx.fillStyle = steel;
    for (var v = 0; v < 4; v++) {
      var vy = EXIT_TOP + 8 + v * (EXIT_BOT - EXIT_TOP - 16) / 3;
      ctx.beginPath();
      ctx.ellipse(NGV_X + 22, vy, 18, 4.5, -0.35, 0, 2 * Math.PI);
      ctx.fill();
    }
  }

  function drawParticles(s) {
    air.forEach(function (a) {
      var T = a.stage === 4 && !s.flameout ? profileAt(s, xOf(a.x)) : s.T3;
      ctx.fillStyle = rgba(realistic ? [200, 215, 235] : heatRgb(T), 0.85);
      ctx.fillRect(a.x - 1.3, a.y - 1.3, 2.6, 2.6);
    });
    drops.forEach(function (d) {
      ctx.fillStyle = d.unburned ? "rgba(170,170,150,0.9)" : "rgba(235,210,120,0.95)";
      ctx.beginPath(); ctx.arc(d.x, d.y, Math.max(d.r, 0.8), 0, 2 * Math.PI); ctx.fill();
    });
    soot.forEach(function (p) {
      ctx.fillStyle = "rgba(25,22,20," + clamp(p.a * 0.8, 0, 1) + ")";
      ctx.beginPath(); ctx.arc(p.x, p.y, 2.6, 0, 2 * Math.PI); ctx.fill();
    });
  }

  function label(text, x, y, opts) {
    opts = opts || {};
    var size = (opts.size || 12) / Math.max(scale, 0.45);
    ctx.font = (opts.bold ? "600 " : "") + size + "px " + C.font;
    ctx.textBaseline = "middle";
    var lines = String(text).split("\n");
    var width = Math.max.apply(null, lines.map(function (line) { return ctx.measureText(line).width; }));
    var align = opts.align || "left";
    var left = align === "center" ? x - width / 2 : align === "right" ? x - width : x;
    left = clamp(left, 2, W - width - 2); // keep the whole label on the drawing
    var height = size * 1.2 * lines.length;
    ctx.fillStyle = rgba(hexRgb(C.page), 0.8);
    ctx.fillRect(left - 3, y - size * 0.62, width + 6, height + size * 0.04);
    ctx.fillStyle = opts.color || C.ink_primary;
    ctx.textAlign = "left";
    lines.forEach(function (line, i) { ctx.fillText(line, left, y + i * size * 1.2); });
  }

  function leader(x0, y0, x1, y1) {
    ctx.strokeStyle = rgba(hexRgb(C.ink_secondary), 0.7);
    ctx.lineWidth = 1 / Math.max(scale, 0.45);
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
  }

  function drawLabels(s, shown) {
    var t3 = Math.round(shown.T3) + " K, " + Math.round(shown.P3) + " kPa";
    var exit = shown.flameout ? Wd.no_flame : "T4 " + Math.round(shown.T4) + " K, P4 " + Math.round(shown.P4) + " kPa";
    // zone bands (always shown)
    var bands = [[Wd.primary, 0, G.primary_end, shown.flameout ? null : shown.Tp],
                 [Wd.intermediate, G.primary_end, G.intermediate_end, shown.flameout ? null : shown.Ti],
                 [Wd.dilution, G.intermediate_end, 1, shown.flameout ? null : shown.T4]];
    bands.forEach(function (b, i) {
      var x0 = LX(b[1]), x1 = LX(b[2]);
      ctx.strokeStyle = rgba(hexRgb(C.ink_muted), 0.6);
      ctx.lineWidth = 1;
      ctx.setLineDash([4, 4]);
      if (i > 0) { ctx.beginPath(); ctx.moveTo(x0, LINER_TOP + 4); ctx.lineTo(x0, LINER_BOT - 4); ctx.stroke(); }
      ctx.setLineDash([]);
      var gap = compact ? String.fromCharCode(10) : "  "; // two lines on a phone so the three names fit
      label(b[0].toUpperCase() + (b[3] !== null ? gap + Math.round(b[3]) + " K" : ""), (x0 + x1) / 2, compact ? H - 40 : H - 14,
            { align: "center", bold: true, size: compact ? 11 : 12, color: C.ink_secondary });
    });
    if (!shown.flameout) {
      var peakX = LX(shown.xpk);
      ctx.fillStyle = C.ink_primary;
      ctx.beginPath(); ctx.moveTo(peakX, CY - 92); ctx.lineTo(peakX - 6, CY - 102); ctx.lineTo(peakX + 6, CY - 102); ctx.closePath(); ctx.fill();
      label(Wd.hottest + " " + Math.round(shown.Tpk) + " K", peakX, CY - 112, { align: "center", bold: true });
    }
    leader(INLET_X0 + 30, CY - INLET_HALF - 6, INLET_X0 + 40, ROW2 + 16);
    label(Wd.inlet + ":\n" + t3, INLET_X0 - 20, ROW2 + 8, { bold: true });
    label(exit, W - 4, EXIT_BOT + 44, { align: "right", bold: true });
    if (compact) return;
    var callouts = [ // [text, from x, from y, label x, label y, align]
      [Wd.injector, DIFFUSER_X1 - 4, CASE_TOP - 14, DIFFUSER_X1 - 20, ROW1, "right"],
      [Wd.igniter, LX(0.15), CASE_TOP - 12, LX(0.15), ROW1, "center"],
      [Wd.annulus, LX(0.30), (CASE_TOP + LINER_TOP) / 2, LX(0.32), ROW2, "center"],
      [Wd.casing, LX(0.55), CASE_TOP - 2, LX(0.55), ROW1, "center"],
      [Wd.liner, LX(0.72), linerTop(0.72), LX(0.74), ROW2, "center"],
      [Wd.ngv, NGV_X + 22, EXIT_TOP + 8, W - 4, ROW1, "right"],
      [Wd.prediffuser, 140, CY + diffuserHalf(140), 10, CY + 108, "left"],
      [Wd.swirler, LINER_X0 - 12, CY + 30, LINER_X0 - 20, ROW3, "center"],
      [Wd.recirculation, LX(0.11), CY + 86, LX(0.13), ROW4, "center"],
      [Wd.primary_holes, LX(G.rows.primary[0]), LINER_BOT + 3, LX(G.rows.primary[0]) + 20, ROW3, "center"],
      [Wd.intermediate_holes, LX(G.rows.intermediate[1]), LINER_BOT + 3, LX(G.rows.intermediate[1]), ROW3, "center"],
      [Wd.cooling, LX(G.rows.cooling[2]) + 10, LINER_BOT - 4, LX(G.rows.cooling[2]) + 10, ROW4, "center"],
      [Wd.dilution_holes, LX(G.rows.dilution[1]), LINER_BOT + 3, LX(G.rows.dilution[1]) + 30, ROW3, "center"],
    ];
    callouts.forEach(function (c) {
      leader(c[1], c[2], c[3], c[4]);
      label(c[0], c[3], c[4], { align: c[5], size: 11 });
    });
  }

  // --- The chart: T and P along the combustor ----------------------------------------------------------
  function drawChart(s, shown) {
    var w = chart.width / dpr, h = chart.height / dpr;
    cctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    cctx.clearRect(0, 0, w, h);
    var L = 58, R = 64, MT = 12, B = 40, pw = w - L - R, ph = h - MT - B;
    var Tmin = P.chart_T[0], Tmax = P.chart_T[1];
    var Pmid = (s.P3 + s.P4) / 2, Pspan = Math.max(s.P3 - s.P4, 0.02 * s.P3) * 2.2;
    function cx(x) { return L + x * pw; }
    function cyT(temp) { return MT + ph - (clamp(temp, Tmin, Tmax) - Tmin) / (Tmax - Tmin) * ph; }
    function cyP(p) { return MT + ph / 2 - (p - Pmid) / Pspan * ph; }
    cctx.font = "11px " + C.font;
    // zone bands
    [[0, G.primary_end, Wd.primary], [G.primary_end, G.intermediate_end, Wd.intermediate], [G.intermediate_end, 1, Wd.dilution]].forEach(function (z, i) {
      cctx.fillStyle = rgba(hexRgb(C.ink_secondary), i % 2 ? 0.08 : 0.04);
      cctx.fillRect(cx(z[0]), MT, cx(z[1]) - cx(z[0]), ph);
      cctx.fillStyle = C.ink_secondary; cctx.textAlign = "left"; cctx.textBaseline = "top";
      cctx.fillText(z[2], cx(z[0]) + 4, MT + 2);
    });
    // axes and ticks
    cctx.strokeStyle = C.axis; cctx.lineWidth = 1;
    cctx.strokeRect(L, MT, pw, ph);
    cctx.fillStyle = C.ink_secondary; cctx.textBaseline = "middle";
    for (var tk = Math.ceil(Tmin / 500) * 500; tk <= Tmax; tk += 500) {
      var y = cyT(tk);
      cctx.strokeStyle = C.grid; cctx.beginPath(); cctx.moveTo(L, y); cctx.lineTo(L + pw, y); cctx.stroke();
      cctx.textAlign = "right"; cctx.fillText(tk + "", L - 6, y);
    }
    cctx.save(); cctx.translate(14, MT + ph / 2); cctx.rotate(-Math.PI / 2); cctx.textAlign = "center"; cctx.fillText(Wd.chart_T, 0, 0); cctx.restore();
    cctx.save(); cctx.translate(w - 12, MT + ph / 2); cctx.rotate(Math.PI / 2); cctx.textAlign = "center"; cctx.fillText(Wd.chart_P, 0, 0); cctx.restore();
    cctx.textAlign = "center"; cctx.textBaseline = "top";
    for (var xp = 0; xp <= 100; xp += 20) cctx.fillText(xp + "", cx(xp / 100), MT + ph + 6);
    cctx.fillText(Wd.chart_x, L + pw / 2, MT + ph + 22);
    // pressures: outside the liner (P3) and inside it (P4)
    cctx.lineWidth = 1.6; cctx.strokeStyle = C.series[0];
    cctx.setLineDash([6, 4]);
    cctx.beginPath(); cctx.moveTo(cx(0), cyP(s.P3)); cctx.lineTo(cx(1), cyP(s.P3)); cctx.stroke();
    cctx.setLineDash([]);
    cctx.lineWidth = 2;
    cctx.beginPath(); cctx.moveTo(cx(0), cyP(s.P4)); cctx.lineTo(cx(1), cyP(s.P4)); cctx.stroke();
    cctx.fillStyle = C.series[0]; cctx.textAlign = "left"; cctx.textBaseline = "middle";
    cctx.fillText("P3 " + Math.round(shown.P3), L + pw + 4, cyP(s.P3) - 7);
    cctx.fillText("P4 " + Math.round(shown.P4), L + pw + 4, cyP(s.P4) + 7);
    // temperature, colored by itself
    cctx.lineWidth = 3;
    for (var i = 1; i < X.length; i++) {
      var Ta = s.flameout ? s.T3 : s.T[i - 1], Tb = s.flameout ? s.T3 : s.T[i];
      cctx.strokeStyle = rgba(heatRgb((Ta + Tb) / 2), 1);
      cctx.beginPath(); cctx.moveTo(cx(X[i - 1]), cyT(Ta)); cctx.lineTo(cx(X[i]), cyT(Tb)); cctx.stroke();
    }
    if (!shown.flameout) {
      cctx.fillStyle = C.ink_primary; cctx.textAlign = "right"; cctx.textBaseline = "bottom";
      cctx.fillText("T4 " + Math.round(shown.T4) + " K", cx(1) - 4, cyT(s.T4) - 4);
    }
  }

  // --- Status line, hover --------------------------------------------------------------------------
  function setStatus(shown) {
    var flag = shown.flags.length ? shown.flags[0] : null;
    status.className = "cl-status " + (flag ? flag.severity : "ok");
    status.textContent = flag ? flag.short : Wd.status_ok;
  }

  var hover = null;
  function onMove(event) {
    var box = canvas.getBoundingClientRect();
    var px = (event.clientX - box.left) / scale, py = (event.clientY - box.top) / scale;
    hover = { px: px, py: py, cx: event.clientX - card.getBoundingClientRect().left, cy: event.clientY - card.getBoundingClientRect().top };
  }
  canvas.addEventListener("mousemove", onMove);
  canvas.addEventListener("click", onMove);
  canvas.addEventListener("mouseleave", function () { hover = null; tip.style.display = "none"; });

  function updateTip(shown) {
    if (!hover) return;
    var px = hover.px, py = hover.py, text = null, x = xOf(px);
    if (px >= LINER_X0 && px <= LINER_X1 && py > linerTop(x) && py < linerBot(x)) {
      var T = shown.flameout ? shown.T3 : profileAt(shown, x);
      text = "<b>" + Wd.inside + "</b> (" + Math.round(100 * x) + " %)<br>" + Wd.zone_average + ": " + Math.round(T) + " K<br>P4 = " + Math.round(shown.P4) + " kPa";
    } else if (px >= LINER_X0 - 20 && px <= LX(0.84) && py > CASE_TOP && py < CASE_BOT) {
      text = "<b>" + Wd.annulus + "</b><br>" + Wd.air + ": " + Math.round(shown.T3) + " K<br>P3 = " + Math.round(shown.P3) + " kPa";
    } else if (px >= INLET_X0 && px <= DIFFUSER_X1 && Math.abs(py - CY) < diffuserHalf(px)) {
      text = "<b>" + Wd.prediffuser.replace(/\n/g, " ") + "</b><br>" + Wd.air + ": " + Math.round(shown.T3) + " K<br>P3 = " + Math.round(shown.P3) + " kPa";
    } else if (px > LINER_X1 && px < NGV_X + 70 && py > EXIT_TOP && py < EXIT_BOT) {
      text = "<b>" + Wd.ngv + "</b><br>" + (shown.flameout ? Wd.no_flame : "T4 = " + Math.round(shown.T4) + " K<br>P4 = " + Math.round(shown.P4) + " kPa");
    }
    if (!text) { tip.style.display = "none"; return; }
    tip.innerHTML = text;
    tip.style.display = "block";
    var left = Math.min(hover.cx + 14, card.clientWidth - tip.offsetWidth - 6);
    tip.style.left = Math.max(left, 4) + "px";
    tip.style.top = (hover.cy + 14) + "px";
  }

  // --- Loop ---------------------------------------------------------------------------------------------
  var last = performance.now(), draws = 0, signature = 0;
  window.__combustor = { mount: MOUNT, round: P.round, frames: FRAMES.length, draws: 0 };

  function frame(now) {
    if (window.TC_MOUNT !== MOUNT) return;
    var dt = Math.min((now - last) / 1000, 0.05);
    last = now;
    var at = stateAt(now), s = at.s, shown = at.shown;
    var t = now / 1000;
    stepAir(s, dt); stepDrops(s, dt); stepSoot(s, dt); stepFlames(s, dt);
    ctx.setTransform(dpr * scale, 0, 0, dpr * scale, 0, 0);
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = C.surface;
    ctx.fillRect(0, 0, W, H);
    drawGas(s);
    drawJets(s, t);
    drawFlame(s, t);
    drawEddies(t);
    drawParticles(s);
    drawHardware(s);
    drawLabels(s, shown);
    drawChart(s, shown);
    setStatus(shown);
    updateTip(shown);
    draws += 1;
    signature = (signature + air.length * 7 + drops.length * 13 + Math.round(t * 10)) % 1000003;
    var info = window.__combustor;
    info.draws = draws;
    info.progress = progress(now);
    info.index = at.u;
    info.flameout = !!shown.flameout;
    info.T4 = shown.T4;
    info.phi_p = shown.phi_p;
    info.air = air.length; info.drops = drops.length; info.soot = soot.length;
    info.unburned = drops.filter(function (d) { return d.unburned; }).length;
    info.realistic = realistic;
    info.signature = signature;
    info.status = status.textContent;
    window.requestAnimationFrame(frame);
  }
  window.requestAnimationFrame(frame);
};
