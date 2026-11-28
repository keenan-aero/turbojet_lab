/*
 * Jet Engine Test Cell: animated engine cross-section, gauges and spool-up playback
 * (SPEC 8.2 and Rev 3). ui/engine_diagram.py embeds this script, together with the
 * operating states in window.ENGINE_PAYLOAD, in a Streamlit HTML component.
 *
 * All animation runs here, in the browser: blade rotation, flow particles, the
 * combustor glow, the exhaust plume and the spool-up playback. Python sends the
 * states once per change and never reruns to animate.
 *
 * What the picture shows, all taken from the payload:
 *  - Every gas-path section is colored by its temperature with the same fixed heat
 *    scale as the T-s chart (station values, linear in x between stations).
 *  - Combustor glow: color (orange to white-hot) and strength follow the fuel flow.
 *  - Exhaust plume: length proportional to V6, color from T6. There are no shock
 *    diamonds because the model assumes the nozzle expands ideally to ambient pressure.
 *  - Flow particles: speed from continuity, u = m_dot*v/A through the drawn annulus,
 *    anchored so the nozzle-exit speed matches V6. They crowd together where the gas
 *    is dense (through the compressor) and spread out where it expands.
 *  - Blade rotation rate follows the spool level (air-flow fraction).
 *  - Gauges follow the same playback.
 * Drawing coordinates are a 1200 x 300 design space scaled to the frame width.
 */
(function () {
  "use strict";

  var DATA = window.ENGINE_PAYLOAD;
  var COLORS = DATA.colors;

  // --- Geometry (design space: x to the right, r = distance from the axis) -------------
  var DESIGN_W = 1200;
  var ENGINE_H = 300;
  var AXIS = 150;
  var STATION_IDS = ["0", "2", "3", "4", "5", "6"];
  var STATION_X = { "0": 40, "2": 160, "3": 470, "4": 640, "5": 760, "6": 880 };
  var STATION_NAMES = {
    "0": "ambient freestream",
    "2": "compressor inlet",
    "3": "compressor exit",
    "4": "turbine inlet",
    "5": "turbine exit",
    "6": "nozzle exit",
  };
  // Casing (inner wall) and hub radius profiles, piecewise linear [x, r]. The nozzle
  // converges to a throat at x = 828 and then diverges to the exit at x = 880.
  var CASING = [[22, 126], [40, 118], [160, 112], [470, 82], [500, 90], [540, 97], [610, 97], [640, 90],
    [760, 100], [828, 66], [880, 79]];
  var HUB = [[66, 0], [80, 14], [100, 25], [130, 35], [160, 40], [470, 62], [500, 62], [640, 58], [760, 52],
    [790, 42], [815, 26], [838, 8], [845, 0]];
  var CASING_THICKNESS = 9;
  var COMPRESSOR_ROTORS = [180, 215, 250, 285, 320, 355, 390, 425];
  var TURBINE_STATORS = [652, 690, 728];
  var STAGE_GAP = 17; // px between a rotor and its stator
  var ROTOR_HALF_WIDTH = 4.5;
  var STATOR_HALF_WIDTH = 3;
  var CAN_X0 = 506;
  var CAN_X1 = 624;
  var SECTION_LABELS = [["inlet", 95], ["compressor", 300], ["combustor", 560], ["turbine", 700],
    ["nozzle", 822], ["exhaust plume", 990]];

  // --- Animation scales ---------------------------------------------------------------
  var PX_PER_MPS = 0.25; // particle speed per m/s of real gas speed
  var PLUME_PX_PER_MPS = 0.28; // plume length per m/s of V6
  var PLUME_MAX = 300; // px
  var PLUME_MIN_SPEED = 25; // px/s
  var CONTINUITY_DEFAULT = 36000; // px^3/s per (kg/s * m^3/kg), used when there is no jet
  var MIN_PARTICLE_SPEED = 8; // px/s
  var MAX_PARTICLE_SPEED = 420; // px/s
  var SPAWN_PER_SECOND = 105; // particles per second at full design air flow
  var MAX_PARTICLES = 650;
  var BLADE_STRIPES = 5;
  var BLADE_TURNS_PER_SECOND = 1.6; // stripe cycles per second at full spool
  var GAUGE_H = 170;
  var WARM_UP_SECONDS = 8;
  var WARM_UP_STEP = 1 / 30;

  // --- Small helpers ---------------------------------------------------------------------
  function clamp(value, low, high) {
    return Math.min(Math.max(value, low), high);
  }

  function isNumber(value) {
    return typeof value === "number" && isFinite(value);
  }

  function profile(points, x) {
    if (x <= points[0][0]) return points[0][1];
    for (var i = 1; i < points.length; i++) {
      if (x <= points[i][0]) {
        var a = points[i - 1];
        var b = points[i];
        return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]);
      }
    }
    return points[points.length - 1][1];
  }

  function casingRadius(x) {
    return profile(CASING, x);
  }

  function hubRadius(x) {
    if (x < HUB[0][0] || x > HUB[HUB.length - 1][0]) return 0;
    return profile(HUB, x);
  }

  function hexToRgb(hex) {
    return [parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16)];
  }

  function rgba(rgb, alpha) {
    return "rgba(" + Math.round(rgb[0]) + "," + Math.round(rgb[1]) + "," + Math.round(rgb[2]) + "," + alpha + ")";
  }

  var HEAT_STOPS = DATA.heat_scale.map(function (stop) {
    return [stop[0], hexToRgb(stop[1])];
  });

  // Same interpolation as ui/theme.py temperature_color(), so colors match the T-s chart.
  function heatRgb(T) {
    if (!isNumber(T)) return hexToRgb(COLORS.ink_muted);
    var first = HEAT_STOPS[0];
    var last = HEAT_STOPS[HEAT_STOPS.length - 1];
    T = clamp(T, first[0], last[0]);
    for (var i = 1; i < HEAT_STOPS.length; i++) {
      var a = HEAT_STOPS[i - 1];
      var b = HEAT_STOPS[i];
      if (T <= b[0]) {
        var w = (T - a[0]) / (b[0] - a[0]);
        return [0, 1, 2].map(function (k) {
          return a[1][k] + w * (b[1][k] - a[1][k]);
        });
      }
    }
    return last[1];
  }

  function format(value, digits, missing) {
    return isNumber(value) ? value.toFixed(digits) : missing || "n/a";
  }

  // --- Playback samples --------------------------------------------------------------------
  var SAMPLES = DATA.samples;
  var SCALAR_FIELDS = ["throttle", "T4_cmd", "spool", "m_dot_a", "m_dot_e", "m_dot_f", "thrust", "tsfc", "glow"];
  var STATION_FIELDS = ["T", "P", "V", "v"];

  function mix(array, i, j, w) {
    var a = array[i];
    var b = array[j];
    if (isNumber(a) && isNumber(b)) return a + w * (b - a);
    return w < 0.5 ? a : b;
  }

  function sampleAt(t) {
    var times = SAMPLES.t;
    var n = times.length;
    var i = 0;
    var j = 0;
    var w = 0;
    if (n > 1 && t > times[0]) {
      if (t >= times[n - 1]) {
        i = j = n - 1;
      } else {
        var low = 0;
        var high = n - 1;
        while (high - low > 1) {
          var mid = (low + high) >> 1;
          if (times[mid] <= t) low = mid; else high = mid;
        }
        i = low;
        j = high;
        w = (t - times[i]) / (times[j] - times[i]);
      }
    }
    var sample = { valid: SAMPLES.valid[w < 0.5 ? i : j], stations: {} };
    SCALAR_FIELDS.forEach(function (name) {
      sample[name] = mix(SAMPLES[name], i, j, w);
    });
    STATION_IDS.forEach(function (id) {
      var station = {};
      STATION_FIELDS.forEach(function (name) {
        station[name] = mix(SAMPLES.stations[id][name], i, j, w);
      });
      sample.stations[id] = station;
    });
    return sample;
  }

  var loadTime = performance.now();

  function playbackTime() {
    if (!DATA.running) return 0;
    var t = DATA.paused ? DATA.t_offset : DATA.t_offset + (performance.now() - loadTime) / 1000;
    return Math.min(t, DATA.t_end);
  }

  function ambientSample() {
    var sample = { valid: false, stations: {}, throttle: 0, spool: 0, m_dot_a: 0, m_dot_e: 0, m_dot_f: 0,
      thrust: 0, tsfc: null, glow: 0, T4_cmd: null };
    STATION_IDS.forEach(function (id) {
      sample.stations[id] = { T: DATA.ambient.T0, P: DATA.ambient.P0, V: 0, v: null };
    });
    return sample;
  }

  // --- Page structure -------------------------------------------------------------------------
  var style = document.createElement("style");
  style.textContent = [
    "html, body { margin: 0; padding: 0; background: " + COLORS.page + "; color: " + COLORS.ink_primary + ";",
    "  font-family: " + COLORS.font + "; overflow: hidden; }",
    ".panel { background: " + COLORS.surface + "; border: 1px solid " + COLORS.axis + "; border-radius: 10px;",
    "  padding: 8px 12px 6px; box-sizing: border-box; }",
    ".header { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; min-height: 30px; font-size: 13px; }",
    ".pill { font-weight: 700; letter-spacing: 0.08em; padding: 3px 10px; border-radius: 6px; border: 1px solid "
      + COLORS.axis + "; }",
    ".readout { color: " + COLORS.ink_secondary + "; font-variant-numeric: tabular-nums; }",
    ".engine-wrap { position: relative; margin: 2px auto 0; }",
    ".engine-wrap canvas { display: block; }",
    ".badge { position: absolute; top: 0; transform: translateX(-50%); width: 22px; height: 22px; border-radius: 50%;",
    "  border: 1px solid " + COLORS.ink_secondary + "; background: " + COLORS.surface_raised + "; color: "
      + COLORS.ink_primary + ";",
    "  font: 700 12px " + COLORS.font + "; cursor: pointer; padding: 0; }",
    ".badge:hover, .badge.pinned { background: " + COLORS.ink_primary + "; color: " + COLORS.page + "; }",
    ".tooltip { position: absolute; display: none; pointer-events: none; background: " + COLORS.surface_raised + ";",
    "  border: 1px solid " + COLORS.axis + "; border-radius: 6px; padding: 6px 9px; font-size: 12px; line-height: 1.45;",
    "  color: " + COLORS.ink_primary + "; white-space: nowrap; z-index: 5; font-variant-numeric: tabular-nums; }",
    ".tooltip .note { color: " + COLORS.ink_muted + "; }",
    ".legend { display: flex; align-items: center; gap: 8px; font-size: 11px; color: " + COLORS.ink_secondary + ";",
    "  margin: 2px 0 0; }",
    ".legend .bar { position: relative; flex: 0 1 320px; height: 10px; border-radius: 3px; }",
    ".legend .ticks { position: relative; flex: 0 1 320px; height: 14px; }",
    ".legend .ticks span { position: absolute; transform: translateX(-50%); white-space: nowrap; color: " + COLORS.ink_muted + "; }",
    ".legend .ticks span.first { transform: none; }",
    ".legend .ticks span.last { transform: translateX(-100%); }",
  ].join("\n");
  document.head.appendChild(style);

  var root = document.getElementById("root");
  root.innerHTML = [
    '<div class="panel">',
    '  <div class="header"><span id="status" class="pill"></span><span id="readout" class="readout"></span></div>',
    '  <div id="engineWrap" class="engine-wrap"><canvas id="engine"></canvas><div id="badges"></div>',
    '    <div id="tooltip" class="tooltip"></div></div>',
    '  <div class="legend"><span>Temperature</span><div style="flex: 0 1 320px">',
    '    <div id="legendBar" class="bar"></div><div id="legendTicks" class="ticks"></div></div>',
    '    <span id="legendNote"></span></div>',
    '  <canvas id="gauges"></canvas>',
    "</div>",
  ].join("\n");

  var engineCanvas = document.getElementById("engine");
  var gaugeCanvas = document.getElementById("gauges");
  var engineWrap = document.getElementById("engineWrap");
  var tooltip = document.getElementById("tooltip");
  var statusPill = document.getElementById("status");
  var readout = document.getElementById("readout");
  var engineContext = engineCanvas.getContext("2d");
  var gaugeContext = gaugeCanvas.getContext("2d");
  var scale = 1;

  // Temperature legend: the same stops as the heat scale.
  (function buildLegend() {
    var low = HEAT_STOPS[0][0];
    var high = HEAT_STOPS[HEAT_STOPS.length - 1][0];
    var stops = HEAT_STOPS.map(function (stop) {
      return rgba(stop[1], 1) + " " + ((stop[0] - low) / (high - low) * 100).toFixed(1) + "%";
    });
    document.getElementById("legendBar").style.background = "linear-gradient(to right, " + stops.join(", ") + ")";
    var ticks = document.getElementById("legendTicks");
    [200, 500, 1000, 1500, 2100].forEach(function (T, index, all) {
      var span = document.createElement("span");
      if (index === 0) span.className = "first";
      if (index === all.length - 1) span.className = "last";
      span.style.left = ((T - low) / (high - low) * 100) + "%";
      span.textContent = T + " K";
      ticks.appendChild(span);
    });
    document.getElementById("legendNote").textContent =
      "same scale as the T-s chart; particle and blade speeds are illustrative";
  })();

  // Station badges with hover and click-to-pin tooltips.
  var pinned = null;
  var hovered = null;
  var badges = {};
  STATION_IDS.forEach(function (id) {
    var badge = document.createElement("button");
    badge.className = "badge";
    badge.textContent = id;
    badge.setAttribute("aria-label", "Station " + id + ", " + STATION_NAMES[id]);
    badge.addEventListener("mouseenter", function () { hovered = id; });
    badge.addEventListener("mouseleave", function () { hovered = null; });
    badge.addEventListener("focus", function () { hovered = id; });
    badge.addEventListener("blur", function () { hovered = null; });
    badge.addEventListener("click", function () {
      pinned = pinned === id ? null : id;
      Object.keys(badges).forEach(function (key) {
        badges[key].classList.toggle("pinned", key === pinned);
      });
    });
    document.getElementById("badges").appendChild(badge);
    badges[id] = badge;
  });

  function layout() {
    var width = Math.max(document.documentElement.clientWidth - 26, 200);
    var engineWidth = Math.min(width, DESIGN_W);
    scale = engineWidth / DESIGN_W;
    var ratio = window.devicePixelRatio || 1;
    engineWrap.style.width = engineWidth + "px";
    engineCanvas.style.width = engineWidth + "px";
    engineCanvas.style.height = ENGINE_H * scale + "px";
    engineCanvas.width = Math.round(engineWidth * ratio);
    engineCanvas.height = Math.round(ENGINE_H * scale * ratio);
    engineContext.setTransform(ratio * scale, 0, 0, ratio * scale, 0, 0);
    gaugeCanvas.style.width = width + "px";
    gaugeCanvas.style.height = GAUGE_H + "px";
    gaugeCanvas.width = Math.round(width * ratio);
    gaugeCanvas.height = Math.round(GAUGE_H * ratio);
    gaugeContext.setTransform(ratio, 0, 0, ratio, 0, 0);
    STATION_IDS.forEach(function (id) {
      badges[id].style.left = STATION_X[id] * scale + "px";
    });
  }
  window.addEventListener("resize", layout);
  layout();

  // --- Flow speeds and particles -------------------------------------------------------------
  function annulusArea(x) {
    var outer = casingRadius(x);
    var inner = hubRadius(x);
    return Math.PI * (outer * outer - inner * inner);
  }

  // Station particle speeds [px/s] from continuity, u = C*m_dot*v/A.
  function stationSpeeds(sample) {
    var speeds = {};
    var flux = {};
    STATION_IDS.forEach(function (id) {
      var m = id === "0" || id === "2" || id === "3" ? sample.m_dot_a : sample.m_dot_e;
      var v = sample.stations[id].v;
      flux[id] = isNumber(v) && isNumber(m) ? m * v / annulusArea(STATION_X[id]) : 0;
    });
    var V6 = sample.stations["6"].V;
    var constant = CONTINUITY_DEFAULT;
    if (isNumber(V6) && V6 > 1 && flux["6"] > 0) constant = V6 * PX_PER_MPS / flux["6"];
    STATION_IDS.forEach(function (id) {
      speeds[id] = clamp(constant * flux[id], MIN_PARTICLE_SPEED, MAX_PARTICLE_SPEED);
    });
    var V0 = sample.stations["0"].V;
    speeds.freestream = isNumber(V0) && V0 > 1 ? clamp(V0 * PX_PER_MPS, MIN_PARTICLE_SPEED, MAX_PARTICLE_SPEED)
      : speeds["0"];
    speeds.jet = isNumber(V6) && V6 > 1 ? Math.max(V6 * PX_PER_MPS, PLUME_MIN_SPEED) : 0;
    return speeds;
  }

  function speedAt(x, speeds) {
    if (x < STATION_X["0"]) return speeds.freestream;
    if (x > STATION_X["6"]) return speeds.jet;
    for (var k = 1; k < STATION_IDS.length; k++) {
      var b = STATION_IDS[k];
      if (x <= STATION_X[b]) {
        var a = STATION_IDS[k - 1];
        var w = (x - STATION_X[a]) / (STATION_X[b] - STATION_X[a]);
        return speeds[a] + w * (speeds[b] - speeds[a]);
      }
    }
    return speeds.jet;
  }

  function plumeLength(sample) {
    var V6 = sample.stations["6"].V;
    return isNumber(V6) ? clamp(V6 * PLUME_PX_PER_MPS, 0, PLUME_MAX) : 0;
  }

  var particles = [];
  var spawnDebt = 0;

  function stepParticles(sample, dt) {
    if (!sample || !DATA.running) {
      particles.length = 0;
      return;
    }
    var speeds = stationSpeeds(sample);
    var plume = plumeLength(sample);
    var flowFraction = isNumber(sample.m_dot_a) ? sample.m_dot_a / DATA.design.m_dot_design : 0;
    spawnDebt += SPAWN_PER_SECOND * clamp(flowFraction, 0, 2) * dt;
    while (spawnDebt >= 1 && particles.length < MAX_PARTICLES) {
      spawnDebt -= 1;
      particles.push({ x: 24 + Math.random() * 12, rf: 0.08 + 0.84 * Math.random(), lower: Math.random() < 0.5 });
    }
    spawnDebt = Math.min(spawnDebt, 1);
    for (var i = particles.length - 1; i >= 0; i--) {
      var particle = particles[i];
      particle.x += speedAt(particle.x, speeds) * dt;
      var end = STATION_X["6"] + (speeds.jet > 0 ? plume : 25);
      if (particle.x > end || particle.x > DESIGN_W) particles.splice(i, 1);
    }
  }

  function particleRadius(particle, plume) {
    var x = particle.x;
    if (x <= STATION_X["6"]) {
      var inner = hubRadius(x);
      return inner + particle.rf * (casingRadius(x) - inner);
    }
    var exit = casingRadius(STATION_X["6"]);
    var spread = plume > 0 ? (x - STATION_X["6"]) / plume : 1;
    return particle.rf * exit * (1 + 0.22 * spread);
  }

  // --- Drawing ----------------------------------------------------------------------------------
  var hatchPattern = (function () {
    var tile = document.createElement("canvas");
    tile.width = tile.height = 6;
    var context = tile.getContext("2d");
    context.fillStyle = COLORS.grid;
    context.fillRect(0, 0, 6, 6);
    context.strokeStyle = COLORS.axis;
    context.lineWidth = 1;
    context.beginPath();
    context.moveTo(0, 6);
    context.lineTo(6, 0);
    context.stroke();
    return engineContext.createPattern(tile, "repeat");
  })();

  function temperatureAt(x, sample) {
    if (x <= STATION_X["0"]) return sample.stations["0"].T;
    for (var k = 1; k < STATION_IDS.length; k++) {
      var b = STATION_IDS[k];
      if (x <= STATION_X[b]) {
        var a = STATION_IDS[k - 1];
        var w = (x - STATION_X[a]) / (STATION_X[b] - STATION_X[a]);
        var Ta = sample.stations[a].T;
        var Tb = sample.stations[b].T;
        return isNumber(Ta) && isNumber(Tb) ? Ta + w * (Tb - Ta) : Ta;
      }
    }
    return sample.stations["6"].T;
  }

  // Trace the gas path (between hub and casing) for one half of the engine.
  function gasPath(context, sign, keepPath) {
    var x;
    if (!keepPath) context.beginPath();
    context.moveTo(CASING[0][0], AXIS + sign * casingRadius(CASING[0][0]));
    for (x = CASING[0][0]; x <= STATION_X["6"]; x += 4) context.lineTo(x, AXIS + sign * casingRadius(x));
    context.lineTo(STATION_X["6"], AXIS + sign * casingRadius(STATION_X["6"]));
    for (x = STATION_X["6"]; x >= CASING[0][0]; x -= 4) context.lineTo(x, AXIS + sign * hubRadius(x));
    context.closePath();
  }

  function drawGas(context, sample, running) {
    var gradient = context.createLinearGradient(CASING[0][0], 0, STATION_X["6"], 0);
    var span = STATION_X["6"] - CASING[0][0];
    var alpha = running ? 0.9 : 0.45;
    for (var x = CASING[0][0]; x < STATION_X["6"]; x += 20) {
      gradient.addColorStop((x - CASING[0][0]) / span, rgba(heatRgb(temperatureAt(x, sample)), alpha));
    }
    gradient.addColorStop(1, rgba(heatRgb(temperatureAt(STATION_X["6"], sample)), alpha));
    context.fillStyle = gradient;
    [-1, 1].forEach(function (sign) {
      gasPath(context, sign);
      context.fill();
    });
  }

  function drawPlume(context, sample, time) {
    var length = plumeLength(sample);
    if (length < 2) return;
    var exit = casingRadius(STATION_X["6"]);
    var x0 = STATION_X["6"];
    var T6 = sample.stations["6"].T;
    var shimmer = 1 + 0.015 * Math.sin(time * 9);
    // Nested soft layers: wide and faint outside, narrower and hotter toward the axis.
    // A smooth, steady jet: no shock diamonds, because the nozzle is ideally expanded.
    [[1.0, 1.22, 0.42, 0], [0.85, 0.85, 0.35, 60], [0.7, 0.5, 0.35, 140]].forEach(function (layer) {
      var reach = length * layer[0];
      var width = exit * layer[1];
      var color = heatRgb(T6 + layer[3]);
      var gradient = context.createLinearGradient(x0, 0, x0 + reach, 0);
      gradient.addColorStop(0, rgba(color, layer[2]));
      gradient.addColorStop(0.6, rgba(color, layer[2] * 0.55));
      gradient.addColorStop(1, rgba(color, 0));
      context.fillStyle = gradient;
      context.beginPath();
      context.moveTo(x0, AXIS - Math.min(width, exit));
      context.quadraticCurveTo(x0 + 0.55 * reach, AXIS - width * shimmer, x0 + reach, AXIS - width * 0.35);
      context.quadraticCurveTo(x0 + reach * 1.04, AXIS, x0 + reach, AXIS + width * 0.35);
      context.quadraticCurveTo(x0 + 0.55 * reach, AXIS + width * shimmer, x0, AXIS + Math.min(width, exit));
      context.closePath();
      context.fill();
    });
  }

  function drawGlow(context, sample, time) {
    var level = clamp(isNumber(sample.glow) ? sample.glow : 0, 0, 1);
    if (!isNumber(sample.m_dot_f) || sample.m_dot_f <= 0) return;
    var flicker = 1 + 0.06 * Math.sin(time * 23) + 0.04 * Math.sin(time * 37 + 1.3);
    var color = heatRgb(900 + 1200 * level); // orange at low fuel flow, white-hot near the maximum
    var xc = (CAN_X0 + CAN_X1) / 2 + 10;
    context.save();
    context.beginPath(); // glow only inside the gas path
    [-1, 1].forEach(function (sign) {
      gasPath(context, sign, true);
    });
    context.clip();
    context.globalCompositeOperation = "lighter";
    [-1, 1].forEach(function (sign) {
      var rc = 0.5 * (casingRadius(xc) + hubRadius(xc));
      var radius = (38 + 46 * level) * flicker;
      var glow = context.createRadialGradient(xc, AXIS + sign * rc, 2, xc, AXIS + sign * rc, radius);
      glow.addColorStop(0, rgba(color, 0.3 + 0.55 * level));
      glow.addColorStop(1, rgba(color, 0));
      context.fillStyle = glow;
      context.beginPath();
      context.ellipse(xc, AXIS + sign * rc, radius * 1.6, radius * 0.6, 0, 0, Math.PI * 2);
      context.fill();
    });
    context.restore();
  }

  function drawParticles(context, plume) {
    context.fillStyle = rgba(hexToRgb(COLORS.ink_primary), 0.5);
    for (var i = 0; i < particles.length; i++) {
      var particle = particles[i];
      var r = particleRadius(particle, plume);
      var alpha = particle.x > STATION_X["6"] && plume > 0 ? 1 - (particle.x - STATION_X["6"]) / plume : 1;
      if (alpha <= 0.02) continue;
      context.globalAlpha = alpha;
      context.fillRect(particle.x - 0.9, AXIS + (particle.lower ? r : -r) - 0.9, 1.8, 1.8);
    }
    context.globalAlpha = 1;
  }

  function drawBladeRow(context, x, rotation, rotor) {
    var inner = hubRadius(x);
    var outer = casingRadius(x);
    var half = rotor ? ROTOR_HALF_WIDTH : STATOR_HALF_WIDTH;
    [-1, 1].forEach(function (sign) {
      var top = AXIS + sign * outer;
      var bottom = AXIS + sign * inner;
      var y0 = Math.min(top, bottom);
      var height = Math.abs(top - bottom);
      context.fillStyle = rotor ? "rgba(200, 199, 190, 0.30)" : "rgba(120, 120, 114, 0.35)";
      context.fillRect(x - half, y0, 2 * half, height);
      context.strokeStyle = rotor ? COLORS.ink_secondary : COLORS.ink_muted;
      context.lineWidth = 0.8;
      context.strokeRect(x - half, y0, 2 * half, height);
      // Blade edges: rotor edges sweep across the span as the disk turns (foreshortened
      // near hub and tip); stator vanes stand still.
      for (var k = 0; k < BLADE_STRIPES; k++) {
        var phase = rotor ? ((k / BLADE_STRIPES + rotation) % 1 + 1) % 1 : (k + 0.5) / BLADE_STRIPES;
        var y = y0 + height * (1 - Math.cos(Math.PI * phase)) / 2;
        var alpha = rotor ? 0.25 + 0.75 * Math.sin(Math.PI * phase) : 0.6;
        context.strokeStyle = rgba(hexToRgb(rotor ? COLORS.ink_primary : COLORS.ink_secondary), alpha);
        context.lineWidth = 1.1;
        context.beginPath();
        context.moveTo(x - half, y + sign * (rotor ? 2 : -2));
        context.lineTo(x + half, y - sign * (rotor ? 2 : -2));
        context.stroke();
      }
    });
  }

  function drawCombustorCans(context) {
    var xm = (CAN_X0 + CAN_X1) / 2;
    [-1, 1].forEach(function (sign) {
      var inner = hubRadius(xm) + 6;
      var outer = casingRadius(xm) - 6;
      var y0 = AXIS + sign * outer;
      var y1 = AXIS + sign * inner;
      var top = Math.min(y0, y1);
      var height = Math.abs(y1 - y0);
      context.strokeStyle = COLORS.ink_secondary;
      context.lineWidth = 1.2;
      context.beginPath();
      var radius = height / 2;
      context.moveTo(CAN_X0 + radius, top);
      context.lineTo(CAN_X1 - 6, top);
      context.lineTo(CAN_X1, top + 4);
      context.lineTo(CAN_X1, top + height - 4);
      context.lineTo(CAN_X1 - 6, top + height);
      context.lineTo(CAN_X0 + radius, top + height);
      context.arc(CAN_X0 + radius, top + radius, radius, Math.PI / 2, 3 * Math.PI / 2);
      context.stroke();
      // Liner dilution holes and the fuel injector.
      context.fillStyle = COLORS.ink_secondary;
      for (var x = CAN_X0 + radius + 10; x < CAN_X1 - 8; x += 14) {
        context.beginPath();
        context.arc(x, top + 2.5, 1.2, 0, Math.PI * 2);
        context.arc(x, top + height - 2.5, 1.2, 0, Math.PI * 2);
        context.fill();
      }
      context.strokeStyle = COLORS.ink_primary;
      context.lineWidth = 2;
      context.beginPath();
      context.moveTo(CAN_X0 - 12, top + radius);
      context.lineTo(CAN_X0 + 2, top + radius);
      context.stroke();
    });
  }

  function drawHub(context) {
    var gradient = context.createLinearGradient(0, AXIS - 62, 0, AXIS + 62);
    gradient.addColorStop(0, "#4a4a46");
    gradient.addColorStop(0.5, "#2a2a28");
    gradient.addColorStop(1, "#4a4a46");
    context.fillStyle = gradient;
    context.strokeStyle = COLORS.ink_secondary;
    context.lineWidth = 1.2;
    context.beginPath();
    var x;
    context.moveTo(HUB[0][0], AXIS);
    for (x = HUB[0][0]; x <= HUB[HUB.length - 1][0]; x += 2) context.lineTo(x, AXIS - hubRadius(x));
    for (x = HUB[HUB.length - 1][0]; x >= HUB[0][0]; x -= 2) context.lineTo(x, AXIS + hubRadius(x));
    context.closePath();
    context.fill();
    context.stroke();
    // Shaft centerline, dash-dot as in a technical drawing.
    context.strokeStyle = COLORS.ink_muted;
    context.lineWidth = 0.8;
    context.setLineDash([14, 4, 2, 4]);
    context.beginPath();
    context.moveTo(10, AXIS);
    context.lineTo(DESIGN_W - 10, AXIS);
    context.stroke();
    context.setLineDash([]);
  }

  function drawCasing(context) {
    [-1, 1].forEach(function (sign) {
      var x;
      context.beginPath();
      context.moveTo(CASING[0][0], AXIS + sign * casingRadius(CASING[0][0]));
      for (x = CASING[0][0]; x <= STATION_X["6"]; x += 3) context.lineTo(x, AXIS + sign * casingRadius(x));
      for (x = STATION_X["6"]; x >= CASING[0][0]; x -= 3) {
        var lip = x < 60 ? (60 - x) / 38 * CASING_THICKNESS * 0.6 : 0;
        context.lineTo(x, AXIS + sign * (casingRadius(x) + CASING_THICKNESS - lip));
      }
      context.closePath();
      context.fillStyle = hatchPattern;
      context.fill();
      context.strokeStyle = COLORS.ink_secondary;
      context.lineWidth = 1.2;
      context.stroke();
    });
  }

  function drawStationPlanes(context) {
    context.strokeStyle = COLORS.ink_muted;
    context.lineWidth = 0.8;
    context.setLineDash([3, 4]);
    STATION_IDS.forEach(function (id) {
      var x = STATION_X[id];
      context.beginPath();
      context.moveTo(x, 26);
      context.lineTo(x, ENGINE_H - 22);
      context.stroke();
    });
    context.setLineDash([]);
  }

  function drawSectionLabels(context) {
    context.fillStyle = COLORS.ink_muted;
    context.font = "11px " + COLORS.font;
    context.textAlign = "center";
    SECTION_LABELS.forEach(function (label) {
      context.fillText(label[0], label[1], ENGINE_H - 6);
    });
  }

  function drawEngine(sample, time, rotation) {
    var context = engineContext;
    context.clearRect(0, 0, DESIGN_W, ENGINE_H);
    if (DATA.running) drawPlume(context, sample, time);
    drawGas(context, sample, DATA.running);
    if (DATA.running) drawGlow(context, sample, time);
    drawStationPlanes(context);
    if (DATA.running) drawParticles(context, plumeLength(sample));
    COMPRESSOR_ROTORS.forEach(function (x) {
      drawBladeRow(context, x, rotation, true);
      drawBladeRow(context, x + STAGE_GAP, 0, false);
    });
    TURBINE_STATORS.forEach(function (x) {
      drawBladeRow(context, x, 0, false);
      drawBladeRow(context, x + STAGE_GAP, rotation, true);
    });
    drawCombustorCans(context);
    drawHub(context);
    drawCasing(context);
    drawSectionLabels(context);
  }

  // --- Gauges -------------------------------------------------------------------------------------
  var START_ANGLE = 0.75 * Math.PI;
  var SWEEP = 1.5 * Math.PI;

  function angleOf(value, range) {
    return START_ANGLE + SWEEP * clamp((value - range[0]) / (range[1] - range[0]), 0, 1);
  }

  function drawGauge(context, cx, cy, radius, spec, value) {
    var range = spec.range;
    context.lineCap = "butt";
    context.lineWidth = 10;
    context.strokeStyle = COLORS.grid;
    context.beginPath();
    context.arc(cx, cy, radius, START_ANGLE, START_ANGLE + SWEEP);
    context.stroke();
    (spec.bands || []).forEach(function (band) {
      context.strokeStyle = band.color;
      context.beginPath();
      context.arc(cx, cy, radius, angleOf(band.from, range), angleOf(band.to, range));
      context.stroke();
    });
    if (isNumber(value)) {
      context.strokeStyle = spec.heat ? rgba(heatRgb(value), 1) : spec.color;
      context.lineWidth = 6;
      context.beginPath();
      context.arc(cx, cy, radius, START_ANGLE, angleOf(value, range));
      context.stroke();
    }
    if (isNumber(spec.threshold)) {
      var angle = angleOf(spec.threshold, range);
      context.strokeStyle = COLORS.critical;
      context.lineWidth = 3;
      context.beginPath();
      context.moveTo(cx + (radius - 9) * Math.cos(angle), cy + (radius - 9) * Math.sin(angle));
      context.lineTo(cx + (radius + 9) * Math.cos(angle), cy + (radius + 9) * Math.sin(angle));
      context.stroke();
    }
    context.textAlign = "center";
    context.fillStyle = COLORS.ink_primary;
    context.font = "600 20px " + COLORS.font;
    context.fillText(isNumber(value) ? value.toFixed(spec.digits) : "n/a", cx, cy + 7);
    context.fillStyle = COLORS.ink_muted;
    context.font = "10px " + COLORS.font;
    var lowAngle = START_ANGLE;
    var highAngle = START_ANGLE + SWEEP;
    context.fillText(String(range[0]), cx + radius * Math.cos(lowAngle), cy + radius * Math.sin(lowAngle) + 16);
    context.fillText(String(range[1]), cx + radius * Math.cos(highAngle), cy + radius * Math.sin(highAngle) + 16);
    context.fillStyle = COLORS.ink_secondary;
    context.font = "12px " + COLORS.font;
    context.fillText(spec.title, cx, cy + radius + 22);
  }

  function gaugeValues(sample) {
    if (!DATA.running) return [0, DATA.ambient.T0, 0, 1, null];
    return [sample.thrust, sample.stations["4"].T, sample.m_dot_f, DATA.design.r_p, sample.tsfc];
  }

  function drawGauges(sample) {
    var context = gaugeContext;
    var width = gaugeCanvas.width / (window.devicePixelRatio || 1);
    context.clearRect(0, 0, width, GAUGE_H);
    var specs = DATA.gauges;
    var values = gaugeValues(sample);
    var cell = width / specs.length;
    var radius = Math.min(cell * 0.32, 52);
    specs.forEach(function (spec, index) {
      drawGauge(context, cell * (index + 0.5), 70, radius, spec, values[index]);
    });
  }

  // --- Header and tooltip ------------------------------------------------------------------------------
  function updateHeader(sample, t) {
    var state;
    var color;
    if (!DATA.running) {
      state = "ENGINE STOPPED";
      color = COLORS.ink_muted;
    } else if (DATA.paused) {
      state = "SPOOL PAUSED";
      color = COLORS.warning;
    } else if (t < DATA.t_end) {
      state = "SPOOLING";
      color = COLORS.warning;
    } else {
      state = "STEADY";
      color = COLORS.good;
    }
    statusPill.textContent = state;
    statusPill.style.color = color;
    if (!DATA.running) {
      readout.textContent = "Ambient T0 = " + format(DATA.ambient.T0, 1) + " K, P0 = " + format(DATA.ambient.P0, 2) + " kPa";
      return;
    }
    var parts = [];
    if (DATA.t_end > 0) parts.push("t = " + t.toFixed(1) + " / " + DATA.t_end.toFixed(1) + " s");
    parts.push("throttle " + format(sample.throttle * 100, 0) + " %");
    parts.push("T4 " + format(sample.stations["4"].T, 0) + " K (command " + format(sample.T4_cmd, 0) + " K)");
    parts.push("spool " + format(sample.spool * 100, 0) + " % air flow");
    readout.textContent = parts.join("   |   ");
  }

  function updateTooltip(sample) {
    var id = hovered || pinned;
    if (!id) {
      tooltip.style.display = "none";
      return;
    }
    var station = sample.stations[id];
    var speedNote = id === "0" ? "flight speed V0" : id === "6" ? "jet velocity V6"
      : "kinetic energy neglected inside the engine";
    var lines = [
      "<b>Station " + id + "</b> &middot; " + STATION_NAMES[id],
      "T = " + format(station.T, 1) + " K",
      "P = " + format(station.P, 2) + " kPa",
      "V = " + format(station.V, 1) + " m/s <span class=\"note\">(" + speedNote + ")</span>",
    ];
    if (!DATA.running) lines.push("<span class=\"note\">engine stopped: ambient conditions</span>");
    tooltip.innerHTML = lines.join("<br>");
    tooltip.style.display = "block";
    var x = STATION_X[id] * scale;
    var left = Math.min(Math.max(x - tooltip.offsetWidth / 2, 0), engineWrap.clientWidth - tooltip.offsetWidth);
    tooltip.style.left = left + "px";
    tooltip.style.top = 26 + "px";
  }

  // --- Main loop ----------------------------------------------------------------------------------------
  var rotation = 0;
  var lastFrame = performance.now();
  var frames = 0;

  // Pre-fill the flow so the engine does not start empty.
  (function warmUp() {
    if (!DATA.running) return;
    var sample = sampleAt(playbackTime());
    for (var step = 0; step < WARM_UP_SECONDS / WARM_UP_STEP; step++) stepParticles(sample, WARM_UP_STEP);
  })();

  function frame(now) {
    var dt = Math.min((now - lastFrame) / 1000, 0.05);
    lastFrame = now;
    var t = playbackTime();
    var sample = DATA.running ? sampleAt(t) : ambientSample();
    if (DATA.running) {
      stepParticles(sample, dt);
      rotation = (rotation + BLADE_TURNS_PER_SECOND * clamp(sample.spool || 0, 0, 1.5) * dt) % 1;
    }
    drawEngine(sample, now / 1000, rotation);
    drawGauges(sample);
    updateHeader(sample, t);
    updateTooltip(sample);
    frames += 1;
    window.__engine = {
      t: t,
      frames: frames,
      particles: particles.length,
      thrust: sample.thrust,
      T4: sample.stations["4"].T,
      m_dot_f: sample.m_dot_f,
      plume: DATA.running ? plumeLength(sample) : 0,
      status: statusPill.textContent,
    };
    window.requestAnimationFrame(frame);
  }
  window.requestAnimationFrame(frame);
})();
