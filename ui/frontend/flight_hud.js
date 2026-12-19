/*
 * Test Flight: the instruments over the 3D view (SPEC 17.7).
 *
 * One dark console along the bottom, in the app's control-room colors, so every number
 * keeps the same contrast whatever the scenery behind it does. Each instrument is a label,
 * one large number, a bar where "how much of the most" matters, and a smaller reading.
 * Which instruments, units and words: Python (ui/flight.py, hud_cells).
 * Engineer also gets a live T-s diagram of the cycle the engine is running.
 */
window.TC_FLIGHT_HUD = (function () {
  "use strict";

  var COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
  var DIAGRAM_EVERY = 0.1; // s between T-s drawings
  var PATH_POINTS = 14;

  function css(C) { // C: the interface colors (ui/tokens.py, ui/theme.py)
    var INK = C.ink_primary, QUIET = C.ink_secondary, PANEL = C.page + "e0", TRACK = C.axis;
    return [
      ".hud { position: absolute; left: 0; right: 0; bottom: 0; display: grid; grid-template-columns: 1.1fr 1.15fr 0.85fr 1fr 1.1fr 1.15fr 1.2fr;",
      "  background: " + PANEL + "; color: " + INK + "; pointer-events: none; padding: 8px 6px 10px; }",
      ".cell { padding: 0 10px; min-width: 0; } .cell + .cell { border-left: 1px solid " + TRACK + "; }",
      ".cell .name { display: block; font-size: 14px; color: " + QUIET + "; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }",
      ".cell .big { display: block; white-space: nowrap; font-size: 14px; } .cell b { font-weight: 600; font-variant-numeric: tabular-nums; }",
      ".cell .big b { font-size: 29px; line-height: 1.1; margin-right: 4px; }",
      ".cell .small { display: block; font-size: 14px; color: " + QUIET + "; line-height: 1.25; margin-top: 4px; } .cell .small b { color: " + INK + "; }",
      ".meter { position: relative; height: 7px; margin: 4px 0 1px; background: " + TRACK + "; }",
      ".meter i { position: absolute; left: 0; top: 0; bottom: 0; background: " + INK + "; }",
      ".meter u { position: absolute; top: -3px; bottom: -3px; width: 3px; margin-left: -1px; background: " + C.gold + "; }",
      ".meter em { position: absolute; top: 0; bottom: 0; right: 0; background: " + C.alert + "6b; }",
      ".cell.amber .big b { color: " + C.warning + "; } .cell.amber .meter i { background: " + C.warning + "; }",
      ".cell.red .big, .cell.red .big b { color: " + C.alert + "; } .cell.red .meter i { background: " + C.alert + "; }",
      ".hud.engineer { grid-template-columns: 1fr 1.05fr 0.75fr 0.95fr 1.55fr 1fr 1.2fr; } .hud.large { grid-template-columns: 1.05fr 1.1fr 0.65fr 0.95fr 1.05fr 1.9fr 1.3fr; }",
      ".hud.large .name, .hud.large .small, .hud.large .big { font-size: 16px; } .hud.large .big b { font-size: 34px; }",
      ".stage.charted .note { max-width: 410px; } .stage .diagram { position: absolute; left: auto; bottom: auto; right: 10px; top: 64px; width: 216px; height: 168px; background: " + PANEL + "; pointer-events: none; }",
      "@media (max-width: 760px) { .stage .hud { grid-template-columns: repeat(4, 1fr); row-gap: 6px; padding: 6px 2px; } .cell { padding: 0 6px; }",
      "  .cell .phrase { display: none; } .stage:not(:fullscreen) { height: 600px; }",
      "  .cell:nth-child(5) { border-left: 0; } .cell .name, .cell .small, .cell .big { font-size: 12px !important; }",
      "  .cell .big b { font-size: 20px !important; } .stage .diagram { display: none; } }",
    ].join("\n");
  }

  function text(value, item) {
    return (value * item.scale + item.offset).toLocaleString("en-US",
      { minimumFractionDigits: item.digits, maximumFractionDigits: item.digits }).replace(/^-(0(\.0*)?)$/, "$1");
  }

  function create(stage, P, Physics, el) {
    var engine = P.flight.engine, atm = P.flight.atmosphere;
    var INK = P.colors.ink_primary, QUIET = P.colors.ink_secondary, TRACK = P.colors.axis;
    var simple = P.level === "explorer";
    var panel = el("div", "hud " + (simple ? "large" : P.level));
    var numbers = {}, cells = {}, bars = {}, setting = null, phrase = null, canvas = null, drawn = -1, live = null;

    function reading(item, className) {
      var line = el("span", className), small = className === "small";
      if (small) line.appendChild(el("span", "", item.label + " "));
      var number = numbers[item.key] = { node: el("b", "", "0"), item: item };
      number.node.setAttribute("data-read", item.key);
      line.appendChild(number.node);
      line.appendChild(document.createTextNode((small ? " " : "") + item.unit));
      return line;
    }

    P.hud.forEach(function (item) {
      var cell = cells[item.key] = el("div", "cell");
      cell.appendChild(el("span", "name", item.label));
      cell.appendChild(reading(item, "big"));
      if (item.bar) {
        var meter = el("div", "meter"), fill = el("i");
        if (item.key === "T4") { // the part of the bar above the blade limit
          var zone = el("em");
          zone.style.left = 100 * Physics.clamp(engine.T_limit / item.bar, 0, 1) + "%";
          meter.appendChild(zone);
        }
        meter.appendChild(fill);
        if (item.key === "throttle") meter.appendChild(setting = el("u")); // bar: the engine's power; tick: the lever
        bars[item.key] = { node: fill, full: item.bar };
        cell.appendChild(meter);
      }
      if (item.key === "T4" && simple) cell.appendChild(phrase = el("span", "small phrase"));
      if (item.sub) cell.appendChild(reading(item.sub, "small"));
      panel.appendChild(cell);
    });
    stage.appendChild(panel);
    if (P.diagram) {
      stage.classList.add("charted");
      canvas = el("canvas", "diagram");
      canvas.width = 432;
      canvas.height = 336;
      canvas.setAttribute("role", "img");
      canvas.setAttribute("aria-label", P.words.diagram);
      stage.appendChild(canvas);
    }

    function measure(s, controls) {
      var now = Physics.engineAt(engine, atm, s.power, s.h, s.V);
      return {
        V: s.V, mach: s.mach, h: s.h, climb: s.on_ground ? 0 : s.V * Math.sin(s.gamma),
        heading: (Math.round(s.chi * 180 / Math.PI) % 360 + 360) % 360, throttle: controls.throttle, thrust: s.thrust,
        fuel: s.fuel, fuel_flow: s.fuel_flow, T4: s.lit ? now.T4 : null, tsfc: s.lit ? now.tsfc : null,
        T3: s.lit ? Physics.detailAt(engine, s.power, s.h, s.V).T3 : null,
      };
    }

    function tone(key, name) {
      var wanted = "cell" + (name ? " " + name : "");
      if (cells[key].className !== wanted) cells[key].className = wanted;
    }

    function low(s) { return s.lit && s.fuel_flow > 0 && s.fuel < P.low_fuel_time * s.fuel_flow; }

    function update(s, controls, clock) {
      live = measure(s, controls);
      Object.keys(numbers).forEach(function (key) {
        var value = live[key], shown = value === null ? "--" : text(value, numbers[key].item);
        if (key === "heading" && simple) shown = COMPASS[Math.round(value / 45) % 8];
        if (numbers[key].node.textContent !== shown) numbers[key].node.textContent = shown;
      });
      var fills = { throttle: s.power, thrust: s.thrust, T4: live.T4 || 0, fuel: s.fuel };
      Object.keys(bars).forEach(function (key) {
        bars[key].node.style.width = 100 * Physics.clamp(fills[key] / bars[key].full, 0, 1) + "%";
      });
      setting.style.left = 100 * controls.throttle + "%";
      tone("T4", live.T4 > engine.T_limit ? "red" : live.T4 > engine.T_limit - engine.T_caution ? "amber" : "");
      tone("fuel", !s.lit ? "red" : low(s) ? "amber" : "");
      if (phrase) {
        var words = "";
        P.heat.forEach(function (row) { if (live.T4 >= row[0]) words = row[1]; });
        if (phrase.textContent !== words) phrase.textContent = words;
      }
      if (canvas && Math.abs(clock - drawn) >= DIAGRAM_EVERY) {
        drawn = clock;
        diagram(s);
      }
    }

    // The stations of the cycle running now: [s - s0, T].
    function cycle(s) {
      var d = Physics.detailAt(engine, s.power, s.h, s.V);
      return { 0: [0, Physics.ambient(atm, s.h).T], 2: [d.s2, d.T2], 3: [d.s3, d.T3], 4: [d.s4, Physics.T4_of(engine, s.power)],
        5: [d.s5, d.T5], 6: [d.s6, d.T6] };
    }

    function color(T) {
      var found = P.diagram[0][1];
      P.diagram.forEach(function (row) { if (T >= row[0]) found = row[1]; });
      return found;
    }

    function diagram(s) {
      var pen = canvas.getContext("2d"), W = canvas.width, H = canvas.height;
      var left = 62, right = W - 26, top = 46, bottom = H - 44, coldest = 150, hottest = engine.T4_max * 1.06;
      pen.clearRect(0, 0, W, H);
      pen.font = "24px " + P.font;
      pen.fillStyle = QUIET;
      pen.textAlign = "left";
      pen.fillText(P.words.diagram_T, 12, 28);
      pen.textAlign = "right";
      pen.fillText(P.words.diagram_s, right, H - 12);
      pen.strokeStyle = TRACK;
      pen.lineWidth = 2;
      pen.setLineDash([]);
      pen.beginPath();
      pen.moveTo(left, top);
      pen.lineTo(left, bottom);
      pen.lineTo(right, bottom);
      pen.stroke();
      if (!s.lit) {
        pen.fillStyle = INK;
        pen.textAlign = "center";
        pen.fillText(P.words.diagram_out, (left + right) / 2, (top + bottom) / 2);
        return;
      }
      var at = cycle(s), widest = Math.max(at[4][0], at[5][0], at[6][0], 0.2) * 1.12;
      function px(point) {
        return [left + (right - left) * Math.max(point[0], 0) / widest, bottom - (bottom - top) * (point[1] - coldest) / (hottest - coldest)];
      }
      // Along a constant-pressure line T grows as exp(s/cp); the other processes are drawn straight.
      function stroke(a, b, curved, dashed) {
        pen.setLineDash(dashed ? [6, 7] : []);
        var before = px(a);
        for (var n = 1; n <= PATH_POINTS; n++) {
          var share = n / PATH_POINTS;
          var T = curved ? a[1] * Math.pow(b[1] / a[1], share) : a[1] + (b[1] - a[1]) * share;
          var next = px([a[0] + (b[0] - a[0]) * share, T]);
          pen.strokeStyle = dashed ? QUIET : color(T);
          pen.beginPath();
          pen.moveTo(before[0], before[1]);
          pen.lineTo(next[0], next[1]);
          pen.stroke();
          before = next;
        }
      }
      pen.lineWidth = 5;
      stroke(at[0], at[2]);
      stroke(at[2], at[3]);
      stroke(at[3], at[4], true);
      stroke(at[4], at[5]);
      stroke(at[5], at[6]);
      pen.lineWidth = 3;
      stroke(at[0], at[6], true, true);
      pen.setLineDash([]);
      pen.fillStyle = INK;
      [[2, -8, 26, "right"], [3, -10, -6, "right"], [4, 0, -12, "center"], [5, 12, 4, "left"], [6, 12, 14, "left"]].forEach(function (row) {
        var spot = px(at[row[0]]);
        pen.textAlign = row[3];
        pen.fillRect(spot[0] - 4, spot[1] - 4, 8, 8);
        pen.fillText(String(row[0]), spot[0] + row[1], spot[1] + row[2]);
      });
    }

    return {
      update: update, low: low, node: panel, cycle: cycle,
      hot: function (s) { return s.lit && Physics.T4_of(engine, s.power) > engine.T_limit; },
      show: function (visible) {
        [panel, canvas].forEach(function (node) { if (node) node.style.visibility = visible ? "" : "hidden"; });
      },
      read: function () { // what the console shows, by key
        var result = {};
        Object.keys(numbers).forEach(function (key) { result[key] = numbers[key].node.textContent; });
        return result;
      },
      values: function () { return live; }, // the numbers behind it, in SI units
      tone: function (key) { return cells[key].className.replace("cell", "").trim(); },
    };
  }

  return { create: create, css: css };
})();
