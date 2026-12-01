/*
 * Jet Engine Test Cell: helpers shared by the engine component's scripts (SPEC 8.2,
 * Rev 3 and 14.6). ui/engine_diagram.py joins component_common.js, live_charts.js and
 * engine_diagram.js into one page, in that order; this file publishes window.TC.
 *
 * Nothing here computes physics. The helpers interpolate between states that
 * Python computed with run_cycle, convert units with the linear scale and offset
 * Python sent, and pick colors from the same heat scale as the Python charts.
 */
window.TC_MODULES = window.TC_MODULES || {};
// Run by ui/frontend/host.js each time a new payload arrives (see host.js).
window.TC_MODULES.common = function () {
  "use strict";

  var DATA = window.ENGINE_PAYLOAD;

  function clamp(value, low, high) {
    return Math.min(Math.max(value, low), high);
  }

  function isNumber(value) {
    return typeof value === "number" && isFinite(value);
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

  // Same interpolation as ui/theme.py temperature_color(), so colors match the Python charts.
  function heatRgb(T) {
    if (!isNumber(T)) return hexToRgb(DATA.colors.ink_muted);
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

  // Thousands separators for readouts: 12345.6 -> "12,346".
  function formatGrouped(value, digits) {
    if (!isNumber(value)) return "n/a";
    var parts = value.toFixed(digits).split(".");
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    return parts.join(".");
  }

  // Linear unit conversion sent by Python (ui/units.py linear_spec): shown = raw*scale + offset.
  function convert(spec, raw) {
    if (!isNumber(raw)) return null;
    if (!spec) return raw;
    return raw * spec.scale + spec.offset;
  }

  // Display interpolation between two states with the same structure (numbers, arrays,
  // objects). Mismatched shapes, booleans and strings switch at the halfway point.
  function blend(a, b, w) {
    if (isNumber(a) && isNumber(b)) return a + w * (b - a);
    if (Array.isArray(a) && Array.isArray(b)) {
      if (a.length !== b.length) return b;
      return b.map(function (item, i) {
        return blend(a[i], item, w);
      });
    }
    if (a && b && typeof a === "object" && typeof b === "object" && !Array.isArray(a) && !Array.isArray(b)) {
      var out = {};
      Object.keys(b).forEach(function (key) {
        out[key] = key in a ? blend(a[key], b[key], w) : b[key];
      });
      return out;
    }
    return w < 0.5 && a !== undefined ? a : b;
  }

  function ease(w) {
    w = clamp(w, 0, 1);
    return w * w * (3 - 2 * w); // smoothstep
  }

  // Index bracket of t in an increasing array: {i, j, w} with t between values[i] and values[j].
  function bracket(values, t) {
    var n = values.length;
    if (n <= 1 || t <= values[0]) return { i: 0, j: 0, w: 0 };
    if (t >= values[n - 1]) return { i: n - 1, j: n - 1, w: 0 };
    var low = 0;
    var high = n - 1;
    while (high - low > 1) {
      var mid = (low + high) >> 1;
      if (values[mid] <= t) low = mid; else high = mid;
    }
    return { i: low, j: high, w: (t - values[low]) / (values[high] - values[low]) };
  }

  // "Nice" axis ticks: 1, 2 or 5 times a power of ten.
  function niceTicks(low, high, count) {
    if (!isNumber(low) || !isNumber(high) || high <= low) return [];
    var raw = (high - low) / Math.max(count, 1);
    var power = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10));
    var step = power * (raw / power < 1.5 ? 1 : raw / power < 3.5 ? 2 : raw / power < 7.5 ? 5 : 10);
    var ticks = [];
    for (var value = Math.ceil(low / step) * step; value <= high + step * 1e-9; value += step) {
      ticks.push(Math.abs(value) < step * 1e-9 ? 0 : value);
    }
    return ticks;
  }

  // Log-axis ticks at 1, 2 and 5 times powers of ten.
  function logTicks(low, high) {
    var ticks = [];
    if (!(low > 0) || !(high > low)) return ticks;
    for (var e = Math.floor(Math.log(low) / Math.LN10); e <= Math.ceil(Math.log(high) / Math.LN10); e++) {
      [1, 2, 5].forEach(function (m) {
        var value = m * Math.pow(10, e);
        if (value >= low && value <= high) ticks.push(value);
      });
    }
    return ticks;
  }

  function tickLabel(value) {
    var magnitude = Math.abs(value);
    if (magnitude === 0) return "0";
    if (magnitude >= 1000) return formatGrouped(value, 0);
    if (magnitude >= 10) return value.toFixed(0);
    if (magnitude >= 1) return String(Math.round(value * 10) / 10);
    return String(Number(value.toPrecision(2)));
  }

  window.TC = {
    clamp: clamp,
    isNumber: isNumber,
    hexToRgb: hexToRgb,
    rgba: rgba,
    heatRgb: heatRgb,
    format: format,
    formatGrouped: formatGrouped,
    convert: convert,
    blend: blend,
    ease: ease,
    bracket: bracket,
    niceTicks: niceTicks,
    logTicks: logTicks,
    tickLabel: tickLabel,
    HEAT_STOPS: HEAT_STOPS,
  };
};
