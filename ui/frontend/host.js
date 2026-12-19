/*
 * Jet Engine Test Cell: mounts what each Python call asks for (SPEC 15.2).
 *
 * One component, several kinds (ui/tc_component.py):
 *  - "engine": the animated engine, gauges and live charts (component_common.js,
 *    live_charts.js and engine_diagram.js);
 *  - "slots": drag-and-drop boards (slots.js), for Build the Engine and Station Detective;
 *  - "speak": a "Read to me" button that uses the browser's own speech synthesis.
 *  - "combustor": the Combustor Lab cross-section and its chart (combustor.js).
 *  - "hangar": the 3D home screen (hangar.js and aircraft.js), and
 *  - "flight": Test Flight (flight.js), whose scripts and Three.js load only when asked for.
 *
 * The frame stays alive across Streamlit reruns. Each new payload is mounted in
 * place: the previous mount's styles, window listeners and animation loop are
 * removed first (the loop stops when window.TC_MOUNT changes). State that should
 * survive a rerun, such as the flow particles and the focused part, lives in
 * window.TC_KEEP. Python sends each payload as a JSON string, so an unchanged
 * payload is recognized and not mounted again.
 *
 * Events go back to Python through TCHost.send(); each gets a unique "seq" so Python
 * handles it exactly once.
 */
(function () {
  "use strict";

  var bridge = window.TCBridge;
  var root = document.getElementById("root");
  var baseline = document.head.children.length;
  var tracked = [];
  var lastRaw = null;
  var lastKind = null;
  var sessionTag = Math.random().toString(36).slice(2, 8);
  var counter = 0;
  window.TC_MODULES = window.TC_MODULES || {};
  window.TC_KEEP = window.TC_KEEP || {};
  window.TC_MOUNT = 0;

  window.TCHost = {
    send: function (event) {
      counter += 1;
      var value = {};
      Object.keys(event).forEach(function (key) { value[key] = event[key]; });
      value.seq = sessionTag + "-" + counter;
      bridge.send(value);
      window.__tc_sent = (window.__tc_sent || []).concat([value]);
    },
  };

  function teardown() {
    tracked.forEach(function (item) { window.removeEventListener(item[0], item[1], item[2]); });
    tracked = [];
    while (document.head.children.length > baseline) document.head.removeChild(document.head.lastChild);
    root.innerHTML = "";
  }

  // --- "speak": Read to me ---------------------------------------------------------------------
  window.TC_MODULES.speak = function (payload) {
    var colors = payload.colors;
    var style = document.createElement("style");
    style.textContent = [
      "html, body { margin: 0; padding: 0; background: transparent; font-family: " + colors.font + "; }",
      ".speak { min-height: 44px; min-width: 44px; padding: 8px 18px; border-radius: 22px; cursor: pointer;",
      "  border: 1px solid " + colors.axis + "; background: " + colors.surface_raised + "; color: " + colors.ink_primary + ";",
      "  font: 600 16px " + colors.font + "; }",
      ".speak:hover, .speak:focus-visible { border-color: " + colors.ink_primary + "; outline: 2px solid "
        + colors.ink_primary + "; outline-offset: 2px; }",
    ].join("\n");
    document.head.appendChild(style);
    var button = document.createElement("button");
    button.className = "speak";
    var synth = window.speechSynthesis;
    if (!synth) {
      button.disabled = true;
      button.textContent = payload.unavailable;
      root.appendChild(button);
      return;
    }
    function label() {
      button.textContent = synth.speaking ? "\u25a0 " + payload.stop : "\u25b6 " + payload.label;
    }
    button.addEventListener("click", function () {
      if (synth.speaking) {
        synth.cancel();
      } else {
        var utterance = new SpeechSynthesisUtterance(payload.text);
        utterance.rate = 0.95;
        utterance.onend = label;
        synth.speak(utterance);
      }
      window.setTimeout(label, 50);
    });
    label();
    root.appendChild(button);
  };

  // Scripts that only one kind needs: loaded the first time that kind is asked for.
  var LAZY = { hangar: ["three_loader.js", "aircraft.js", "hangar.js"],
    flight: ["three_loader.js", "aircraft.js", "flight_physics.js", "flight_world.js", "flight_hud.js", "flight.js"] };

  function load(files, done) {
    if (!files.length) {
      done();
      return;
    }
    var script = document.createElement("script");
    script.src = files[0];
    script.onload = function () { load(files.slice(1), done); };
    document.body.appendChild(script);
  }

  function mount(kind, payload) {
    if (LAZY[kind] && !window.TC_MODULES[kind]) {
      load(LAZY[kind], function () { if (lastKind === kind) mount(kind, JSON.parse(lastRaw)); });
      return;
    }
    window.TC_MOUNT += 1;
    teardown();
    var add = window.addEventListener;
    window.addEventListener = function (type, listener, options) {
      tracked.push([type, listener, options]);
      add.call(window, type, listener, options);
    };
    try {
      var modules = window.TC_MODULES;
      if (kind === "engine") {
        window.ENGINE_PAYLOAD = payload;
        modules.common();
        modules.charts();
        modules.engine();
      } else if (modules[kind]) {
        modules[kind](payload);
      }
    } finally {
      window.addEventListener = add;
    }
    resize();
  }

  function resize() {
    var box = root.getBoundingClientRect();
    if (!box.width) return; // hidden, or being replaced: its height means nothing
    bridge.setHeight(box.top + root.scrollHeight + 2);
  }

  // Streamlit can drop a height sent while it redraws the page, which would cut the content off: send it again
  window.setInterval(function () {
    var box = root.getBoundingClientRect(), needed = box.top + window.scrollY + root.scrollHeight;
    if (box.width && window.innerHeight < needed - 1) bridge.setHeight(needed + 2, true);
  }, 700);

  if (window.ResizeObserver) new ResizeObserver(resize).observe(root);
  window.addEventListener("resize", resize);

  bridge.onRender(function (args) {
    if (args.payload === lastRaw && args.kind === lastKind) return;
    lastRaw = args.payload;
    lastKind = args.kind;
    mount(args.kind, JSON.parse(args.payload));
  });
  bridge.ready();
})();
