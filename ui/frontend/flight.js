/*
 * Test Flight: the game loop, controls, cameras and messages (SPEC 17.6), the "flight" kind
 * of the component (ui/tc_component.py, ui/flight.py).
 *
 * flight_physics.js moves the aircraft at a fixed 60 steps per second; flight_hud.js
 * draws the instruments and flight_world.js the world, at the display's own rate, between the last two steps. Time speed-up runs more
 * steps per frame, so the physics is the same at every speed. The flight lives in
 * window.TC_KEEP: a Streamlit rerun with the same payload id carries on, a new id (another
 * engine, fuel load or engine count) starts a new flight on the runway.
 *
 * Keys work while the frame has the focus; losing it pauses the flight. window.__flight
 * shows the state to the headless checks.
 */
window.TC_MODULES = window.TC_MODULES || {};
window.TC_MODULES.flight = function (P) {
  "use strict";

  var Physics = window.TC_FLIGHT_PHYSICS;
  var W = P.words;
  var KEEP = window.TC_KEEP;
  var root = document.getElementById("root");
  var WARPS = [1, 2, 4, 8];
  var FRAME_MAX = 0.1; // s, longest real time one frame may simulate
  var STICK_IN = 3.2; // 1/s, how fast a held key moves the stick
  var STICK_OUT = 5.0; // 1/s, how fast it centers again
  var THROTTLE_RATE = 0.55; // 1/s
  var MESSAGE_SECONDS = 5;
  var STOPPED = 0.5; // m/s, slower than this the aircraft has stopped
  var QUALITY = [ // what the quality control gives up, in order: the shadow, the reflections, then pixels
    { ratio: 2, shadows: true, reflections: true }, { ratio: 2, shadows: false, reflections: true },
    { ratio: 2, shadows: false, reflections: false }, { ratio: 1.5, shadows: false, reflections: false },
    { ratio: 1.25, shadows: false, reflections: false }, { ratio: 1, shadows: false, reflections: false },
    { ratio: 0.75, shadows: false, reflections: false },
  ];
  var SLOW_FPS = 45;
  var CARD_INTERVAL = 100; // ms between drawings while a card covers the view
  var C = P.colors;
  var INK = C.ink_primary, NIGHT = C.page, GOLD = C.gold, AMBER = C.warning, ALERT = C.alert, TYPE = C.font;
  var DUSK = NIGHT + "c2", PALE = INK + "80"; // see-through: panels over the view, thin outlines

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function button(name, text, action) {
    var node = el("button", "fbtn", text);
    node.type = "button";
    node.setAttribute("data-act", name);
    node.addEventListener("click", function () {
      action();
      game.stage.focus({ preventScroll: true });
    });
    return node;
  }

  function addStyle() {
    var style = el("style");
    style.textContent = [
      "html, body { margin: 0; background: transparent; }",
      ".stage { position: relative; height: clamp(440px, 60vw, 680px); border-radius: 10px; overflow: hidden; background: " + C.surface + ";",
      "  color: " + INK + "; font-family: " + TYPE + "; outline: none; user-select: none; -webkit-user-select: none; touch-action: none; }",
      ".stage:fullscreen { height: 100vh; border-radius: 0; }",
      ".stage:focus-visible { box-shadow: inset 0 0 0 3px " + GOLD + "; }",
      ".stage canvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }",
      ".bar { position: absolute; top: 10px; left: 10px; right: 10px; display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }",
      ".fbtn { min-height: 44px; min-width: 44px; padding: 6px 13px; border: 0; border-radius: 6px; background: " + DUSK + "; color: " + INK + ";",
      "  font: 600 15px " + TYPE + "; cursor: pointer; }",
      ".fbtn:hover { background: " + C.surface_raised + "; } .fbtn[aria-pressed='true'] { background: " + C.cardinal + "; color: #fff; }",
      ".fbtn:focus-visible { outline: 3px solid " + GOLD + "; outline-offset: 2px; }",
      ".fps { margin-left: auto; padding: 4px 9px; border-radius: 6px; background: " + DUSK + "; font-size: 14px; font-variant-numeric: tabular-nums; }",
      ".way { position: absolute; left: 12px; top: 64px; padding: 6px 12px; background: " + DUSK + "; font-size: 19px; border-radius: 6px;",
      "  font-weight: 600; font-variant-numeric: tabular-nums; pointer-events: none; display: flex; align-items: center; gap: 10px; }",
      ".way i { width: 0; height: 0; border: 8px solid transparent; border-top: 0; border-bottom: 22px solid " + GOLD + "; }",
      ".note { position: absolute; left: 50%; top: 19%; transform: translateX(-50%); max-width: min(560px, 88%); width: max-content; text-align: center; font-size: 19px;",
      "  font-weight: 600; line-height: 1.3; pointer-events: none; display: flex; flex-direction: column; gap: 6px; align-items: center; }",
      ".note span { padding: 7px 15px; border-radius: 6px; background: " + DUSK + "; }",
      ".note .alert { background: " + ALERT + "; color: " + NIGHT + "; } .note .warn { background: " + AMBER + "; color: " + NIGHT + "; } .note .limit { background: " + INK + "; color: " + NIGHT + "; }",
      ".cover { position: absolute; inset: 0; display: flex; align-items: center; justify-content: flex-start; background: linear-gradient(90deg, " + NIGHT + "eb 0, " + NIGHT + "b8 480px, " + NIGHT + "33 900px); }",
      ".card { margin: 64px 5% 24px; max-width: 470px; max-height: calc(100% - 88px); overflow: auto; }",
      ".card h2 { margin: 0 0 8px; font-size: clamp(26px, 5vw, 40px); line-height: 1.08; font-weight: 400; font-family: " + C.display + "; font-style: italic; text-transform: uppercase; }",
      ".card p { margin: 0 0 12px; font-size: 17px; line-height: 1.4; }",
      ".card .warned { padding: 8px 12px; background: " + AMBER + "; color: " + NIGHT + "; font-weight: 600; border-radius: 6px; }",
      ".card dl { display: grid; grid-template-columns: auto 1fr; gap: 5px 14px; margin: 0 0 16px; font-size: 16px; }",
      ".card dt { font-weight: 600; color: " + GOLD + "; } .card dd { margin: 0; }",
      ".card .go { margin: 4px 0 16px; min-height: 52px; padding: 10px 30px; font-size: 19px; background: " + C.cardinal + "; color: #fff; } .card .go:hover { background: " + C.cardinal_bright + "; }",
      ".canopy { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }",
      ".touch { position: absolute; inset: auto 0 64px 0; height: 150px; pointer-events: none; display: none; }",
      ".brake { position: absolute; right: 92px; bottom: 0; width: 64px; height: 64px; line-height: 60px; text-align: center; pointer-events: auto; touch-action: none;",
      "  border-radius: 14px; background: " + NIGHT + "61; border: 2px solid " + PALE + "; font-size: 15px; }",
      "@media (pointer: coarse) { .touch { display: block; } }",
      ".stick, .lever { position: absolute; bottom: 0; pointer-events: auto; touch-action: none; background: " + NIGHT + "61;",
      "  border: 2px solid " + PALE + "; }",
      ".stick { left: 16px; width: 130px; height: 130px; border-radius: 50%; } .lever { right: 22px; width: 56px; height: 146px; border-radius: 28px; }",
      ".stick i, .lever i { position: absolute; left: 50%; top: 50%; width: 46px; height: 46px; margin: -23px; border-radius: 50%; background: " + GOLD + "; }",
      "@media (max-width: 600px) { .way { top: 112px; font-size: 16px; } .fps { display: none; } .fbtn { padding: 6px 9px; font-size: 13px; } .card { margin-top: 112px; max-height: calc(100% - 124px); } }",
    ].join("\n") + window.TC_FLIGHT_HUD.css(C);
    document.head.appendChild(style);
  }

  // --- The flight that survives reruns ----------------------------------------------------------------
  var game = KEEP.flight;
  if (!game) {
    game = KEEP.flight = { id: null, started: false, paused: true, warp: 1, camera: "chase", flip: false, frames: 0, fps: 0,
      ratio: 0, clock: 0, last: null, keys: {}, touch: { pitch: 0, roll: 0, brake: false }, world: null, stage: null, failed: null, loading: false };
  }

  function newFlight() {
    game.state = Physics.state(P.mission ? P.mission.start : { fuel: P.fuel, alpha: P.flight.handling.alpha_ground });
    game.before = Physics.state(game.state);
    game.controls = { throttle: P.mission ? P.mission.throttle : 0, pitch: 0, roll: 0, brake: false, level: P.auto_level };
    game.left = 0;
    game.messages = [];
    game.flown = !game.state.on_ground;
    game.log = [];
    game.over = false;
    note();
    game.was = { on_ground: game.state.on_ground, lit: true, touchdown: null, crashed: false };
    if (game.world) game.world.resetCamera();
  }

  function reset() {
    newFlight();
    game.paused = false;
    cover(null);
  }

  function say(text, kind) {
    game.messages = game.messages.filter(function (item) { return item.text !== text; });
    game.messages.push({ text: text, kind: kind || "", until: game.clock + MESSAGE_SECONDS });
  }

  // --- Controls --------------------------------------------------------------------------------------------
  var KEYS = { ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right", w: "more", s: "less", " ": "brake", b: "brake" };
  var TAPS = { c: "camera", p: "pause", r: "reset", t: "warp", f: "full", Escape: "pause" };

  var acts = {
    pause: function () {
      if (!game.started || game.state.crashed || game.over) return;
      game.paused = !game.paused;
      cover(game.paused ? "paused" : null);
    },
    reset: function () { if (game.started) reset(); },
    end: function () { if (game.started && !game.over) { note(); finish(false); } },
    camera: function () { game.camera = game.camera === "chase" ? "cockpit" : "chase"; game.world.resetCamera(); bar(); },
    warp: function () { game.warp = WARPS[(WARPS.indexOf(game.warp) + 1) % WARPS.length]; bar(); },
    flip: function () { game.flip = !game.flip; bar(); },
    full: function () {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (game.stage.requestFullscreen) game.stage.requestFullscreen().catch(function () { say(W.no_fullscreen); });
    },
  };

  function name(event) { return event.key.length === 1 ? event.key.toLowerCase() : event.key; }

  function onKey(event, down) {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    var key = name(event);
    var onButton = event.target && event.target.tagName === "BUTTON";
    if (onButton && (key === " " || key === "Enter")) return; // the button's own keys
    if (KEYS[key]) {
      game.keys[KEYS[key]] = down;
      event.preventDefault(); // the page must not scroll while flying
    } else if (TAPS[key] && down && !event.repeat) {
      acts[TAPS[key]]();
      event.preventDefault();
    }
  }

  function ramp(value, wanted, dt) {
    var rate = (wanted === 0 || wanted * value < 0 ? STICK_OUT : STICK_IN) * dt;
    return value + Physics.clamp(wanted - value, -rate, rate);
  }

  function readControls(dt) {
    var keys = game.keys, controls = game.controls;
    var pitch = ((keys.up ? 1 : 0) - (keys.down ? 1 : 0)) * (game.flip ? -1 : 1);
    var roll = (keys.right ? 1 : 0) - (keys.left ? 1 : 0);
    controls.pitch = ramp(controls.pitch, pitch || game.touch.pitch, dt);
    controls.roll = ramp(controls.roll, roll || game.touch.roll, dt);
    controls.throttle = Physics.clamp(controls.throttle + ((keys.more ? 1 : 0) - (keys.less ? 1 : 0)) * THROTTLE_RATE * dt, 0, 1);
    controls.brake = !!keys.brake || game.touch.brake;
  }

  // --- Events worth a message ---------------------------------------------------------------------------------
  function watch() {
    var s = game.state, was = game.was;
    if (was.on_ground && !s.on_ground) {
      say(W.airborne);
      game.flown = true;
    }
    if (s.touchdown !== was.touchdown && s.touchdown && !s.crashed) say(s.touchdown.hard ? W.hard_landing : W.landed);
    if (!was.crashed && s.crashed && !P.mission) cover("crashed");
    mission();
    game.was = { on_ground: s.on_ground, lit: s.lit, touchdown: s.touchdown, crashed: s.crashed };
  }

  // --- Missions: the goal, the 1 Hz log and the end of the flight (Python judges the log) ------------------------
  function note() {
    if (!P.mission) return;
    game.log.push(P.mission.fields.map(function (key) {
      if (key.indexOf("touch_") === 0) return game.state.touchdown ? game.state.touchdown[key.slice(6)] : 0;
      return key === "throttle" ? game.controls.throttle : game.state[key];
    }));
  }

  function toWaypoint() {
    var s = game.state, east = P.mission.goal.y - s.y, north = P.mission.goal.x - s.x;
    var turn = Math.atan2(east, north) - s.chi;
    return { distance: Math.sqrt(east * east + north * north), turn: Math.atan2(Math.sin(turn), Math.cos(turn)) };
  }

  function mission() {
    if (!P.mission || game.over) return;
    var s = game.state, goal = P.mission.goal, reached = false;
    if (goal.type === "height") reached = s.h >= goal.height;
    else if (goal.type === "waypoint") reached = toWaypoint().distance <= goal.radius;
    else reached = s.on_ground && (s.V < STOPPED || s.overrun);
    var over = reached || s.crashed || (game.flown && s.on_ground && s.V < STOPPED);
    if (over || s.t >= game.log.length - 1e-9) note();
    if (over) finish(reached && !s.crashed);
  }

  function finish(reached) {
    game.over = game.paused = true;
    game.left = 0;
    cover(reached ? "reached" : "ended");
    window.TCHost.send({ event: "flight_log", mission: P.mission.key, id: P.id, log: game.log });
  }

  function guide() { // the line that says what is left to do
    if (!P.mission || !game.started || game.over) return "";
    var s = game.state, goal = P.mission.goal;
    if (goal.type === "height") return W.goal_height.replace("{left}", Math.max(Math.ceil((goal.height - s.h) / 10) * 10, 0).toLocaleString("en-US"));
    if (goal.type === "land") {
      return s.on_ground ? W.goal_down : s.x < 0 ? W.goal_land.replace("{km}", (-s.x / 1000).toFixed(1)) : "";
    }
    var way = toWaypoint(), degrees = Math.round(Math.abs(way.turn) * 180 / Math.PI);
    parts.arrow.style.transform = "rotate(" + way.turn + "rad)";
    return W.goal_waypoint.replace("{km}", (way.distance / 1000).toFixed(0))
      + (degrees >= 2 ? ", " + (way.turn > 0 ? W.goal_right : W.goal_left).replace("{deg}", degrees) : "");
  }

  function simulate(seconds) {
    game.left += seconds;
    var dt = P.flight.dt;
    while (game.left >= dt && !game.over) {
      Object.keys(game.state).forEach(function (key) { game.before[key] = game.state[key]; });
      Physics.step(P.flight, game.state, game.controls, dt, window.TC_FLIGHT_WORLD.height);
      game.left -= dt;
      watch();
    }
  }

  // --- Drawing --------------------------------------------------------------------------------------------------
  var parts = {};

  function between(key, share) { return game.before[key] + (game.state[key] - game.before[key]) * share; }

  function draw(dt) {
    var s = game.state;
    var share = game.paused ? 1 : game.left / P.flight.dt;
    var full = P.flight.engines * P.flight.engine.static_thrust;
    var alpha = between("alpha", share), bank = between("bank", share);
    game.world.render({
      x: between("x", share), y: between("y", share), h: between("h", share), chi: between("chi", share), V: s.V,
      pitch: between("gamma", share) + alpha * Math.cos(bank), bank: bank,
      burn: full > 0 ? Physics.clamp(s.thrust / full, 0, 1) : 0, stalled: s.stalled && !game.paused,
      roll: game.controls.roll, pull: game.controls.pitch, rest: P.flight.handling.alpha_ground,
    }, game.camera, dt, game.clock);
    parts.canopy.style.display = game.camera === "cockpit" ? "" : "none";
    parts.hud.update(s, game.controls, game.clock);
    var left = guide();
    if (parts.goal.textContent !== left) parts.goal.textContent = left;
    parts.way.style.display = left ? "" : "none";
    parts.handle.style.transform = "translateY(" + (1 - 2 * game.controls.throttle) * 48 + "px)"; // keys and reset move it too
    var lines = [];
    if (game.started && !game.paused) {
      if (s.limited) lines.push([W.limiter, "limit"]);
      if (s.stalled) lines.push([W.stall, "alert"]);
      if (s.overrun) lines.push([W.overrun, "alert"]);
      if (!s.lit) lines.push([W.flameout, "alert"]);
      else if (parts.hud.hot(s)) lines.push([W.overtemperature, "alert"]);
      if (parts.hud.low(s)) lines.push([W.low_fuel, "warn"]);
      if (P.notice && !game.flown && s.V > 3) lines.push([W.cannot, "warn"]);
      game.messages = game.messages.filter(function (item) { return item.until > game.clock; });
      game.messages.forEach(function (item) { lines.push([item.text, item.kind]); });
    }
    var key = JSON.stringify(lines);
    if (key !== parts.noteKey) {
      parts.noteKey = key;
      parts.note.innerHTML = "";
      lines.forEach(function (line) { parts.note.appendChild(el("span", line[1], line[0])); });
    }
  }

  function size() {
    var box = game.stage.getBoundingClientRect();
    if (!box.width || !game.world) return;
    var cap = Math.min(window.devicePixelRatio || 1, QUALITY[game.ratio].ratio);
    game.world.setQuality(QUALITY[game.ratio]);
    parts.touch.style.bottom = parts.hud.node.offsetHeight + 12 + "px"; // above the console, whatever its height
    game.world.resize(Math.round(box.width), Math.round(box.height), cap);
  }

  // Keep the picture smooth: when frames come slowly, give up the next thing on the list.
  function measure(dt) {
    game.frames += 1;
    game.span = (game.span || 0) + dt;
    game.count = (game.count || 0) + 1;
    if (game.span < 1.5) return;
    game.fps = game.count / game.span;
    game.span = game.count = 0;
    parts.fps.textContent = W.fps.replace("{fps}", Math.round(game.fps));
    if (game.fps < SLOW_FPS && game.ratio < QUALITY.length - 1 && !document.hidden) {
      game.ratio += 1;
      size();
    }
  }

  var mount = window.TC_MOUNT;
  function frame(now) {
    if (mount !== window.TC_MOUNT) return; // a newer payload has taken over
    window.requestAnimationFrame(frame);
    var real = game.last === null ? 0 : Math.max((now - game.last) / 1000, 0);
    game.last = now;
    var dt = Math.min(real, FRAME_MAX);
    game.clock += dt;
    if (game.started && !game.paused) {
      readControls(dt);
      simulate(dt * game.warp);
    }
    if (!game.started || game.paused) { // a card is up and nothing moves but the clouds: spare the graphics
      if (now - (game.drawn || 0) < CARD_INTERVAL) return;
      game.drawn = now;
      game.frames += 1;
      game.span = game.count = 0;
      draw(dt);
      return;
    }
    draw(dt);
    measure(real);
  }

  // --- Layout ---------------------------------------------------------------------------------------------------------
  function cover(which) {
    game.cover = which;
    if (parts.cover) parts.cover.remove();
    parts.cover = null;
    parts.hud.show(!which);
    parts.touch.style.visibility = parts.bar.style.visibility = "";
    if (!which) return;
    var shade = el("div", "cover"), card = el("div", "card");
    card.appendChild(el("h2", "", W[which + ".title"]));
    var fingers = window.matchMedia("(pointer: coarse)").matches; // a phone or tablet: explain the touch controls
    var text = fingers && W[which + ".touch"] || W[which + ".text"];
    if (text) card.appendChild(el("p", "", text));
    if (which === "start" && P.notice) card.appendChild(el("p", "warned", P.notice));
    var go = button("go", W[which + ".button"], function () {
      if (which === "paused") acts.pause();
      else {
        game.started = true;
        reset();
        game.stage.scrollIntoView({ block: "center" }); // the engine picker may have pushed the view down
      }
    });
    go.classList.add("go");
    card.appendChild(go);
    if (which === "start" || which === "paused") { // the keys come after the button, so a small window never hides the button
      var list = el("dl");
      (fingers ? P.touch : P.keys).forEach(function (row) {
        list.appendChild(el("dt", "", row[0]));
        list.appendChild(el("dd", "", row[1]));
      });
      card.appendChild(list);
    }
    shade.appendChild(card);
    parts.cover = shade;
    parts.touch.style.visibility = "hidden"; // the card needs the room
    parts.bar.style.visibility = which === "paused" ? "" : "hidden"; // its buttons do nothing before the start
    card.style.marginTop = which === "paused" ? "" : "0";
    card.style.maxHeight = which === "paused" ? "" : "calc(100% - 24px)";
    game.stage.appendChild(shade);
    if (which !== "start") go.focus({ preventScroll: true });
  }

  function bar() {
    if (!parts.bar) return;
    var set = function (act, text, pressed) {
      var node = parts.bar.querySelector('[data-act="' + act + '"]');
      node.textContent = text;
      if (pressed !== undefined) node.setAttribute("aria-pressed", pressed ? "true" : "false");
    };
    set("camera", game.camera === "chase" ? W.cockpit : W.chase);
    set("warp", W.warp.replace("{n}", game.warp), game.warp > 1);
    set("flip", W.flip, game.flip);
  }

  function touchPad(stick, lever, brake) {
    function bind(pad, move, end) {
      var active = null;
      function at(event) {
        var box = pad.getBoundingClientRect();
        move(Physics.clamp((event.clientX - box.left) / box.width * 2 - 1, -1, 1), Physics.clamp((event.clientY - box.top) / box.height * 2 - 1, -1, 1));
      }
      pad.addEventListener("pointerdown", function (event) { active = event.pointerId; pad.setPointerCapture(active); at(event); event.preventDefault(); });
      pad.addEventListener("pointermove", function (event) { if (event.pointerId === active) at(event); });
      ["pointerup", "pointercancel"].forEach(function (type) {
        pad.addEventListener(type, function (event) { if (event.pointerId === active) { active = null; end(); } });
      });
    }
    var knob = stick.firstChild;
    function stickTo(x, y) {
      game.touch.roll = x;
      game.touch.pitch = -y * (game.flip ? -1 : 1);
      knob.style.transform = "translate(" + x * 42 + "px, " + y * 42 + "px)";
    }
    bind(stick, stickTo, function () { stickTo(0, 0); });
    bind(lever, function (x, y) {
      game.controls.throttle = (1 - y) / 2; // draw() moves the handle
    }, function () {});
    bind(brake, function () { game.touch.brake = true; }, function () { game.touch.brake = false; });
  }

  function build() {
    var stage = game.stage = el("div", "stage");
    stage.tabIndex = 0;
    stage.setAttribute("role", "application");
    stage.setAttribute("aria-label", W.label);
    if (!game.canvas) game.canvas = el("canvas");
    stage.appendChild(game.canvas);
    stage.insertAdjacentHTML("beforeend", '<svg class="canopy" viewBox="0 0 100 60" preserveAspectRatio="none" aria-hidden="true" style="display:none">'
      + '<path d="M0 60 V49 C18 43 34 41.5 50 41.5 S82 43 100 49 V60 Z" fill="' + NIGHT + '"/>'
      + '<path d="M0 0 H5 C11 20 15 34 21 43.6 L17.5 44.2 C10 32 4 18 0 12 Z M100 0 H95 C89 20 85 34 79 43.6 L82.5 44.2 C90 32 96 18 100 12 Z" fill="' + C.surface_raised + '"/></svg>');
    parts = { canopy: stage.querySelector(".canopy"), noteKey: null };
    parts.hud = window.TC_FLIGHT_HUD.create(stage, P, Physics, el);
    var brake = el("div", "brake", W.brake);
    var touch = parts.touch = el("div", "touch"), stick = el("div", "stick"), lever = el("div", "lever");
    stick.appendChild(el("i"));
    lever.appendChild(el("i"));
    stick.setAttribute("aria-label", W.stick);
    lever.setAttribute("aria-label", W.lever);
    touch.appendChild(stick);
    touch.appendChild(lever);
    touch.appendChild(brake);
    parts.handle = lever.firstChild;
    stage.appendChild(touch);
    parts.way = el("div", "way"); // the mission's goal line, with an arrow to the waypoint
    parts.way.appendChild(parts.arrow = el("i"));
    parts.way.appendChild(parts.goal = el("span"));
    parts.arrow.style.display = P.mission && P.mission.goal.type === "waypoint" ? "" : "none";
    stage.appendChild(parts.way);
    parts.note = el("div", "note");
    parts.note.setAttribute("aria-live", "polite");
    stage.appendChild(parts.note);
    parts.bar = el("div", "bar");
    parts.bar.appendChild(button("pause", W.pause, acts.pause));
    parts.bar.appendChild(button("camera", W.cockpit, acts.camera));
    parts.bar.appendChild(button("warp", W.warp, acts.warp));
    parts.bar.appendChild(button("reset", W.reset, acts.reset));
    parts.bar.appendChild(button("flip", W.flip, acts.flip));
    if (P.mission) parts.bar.appendChild(button("end", W.end, acts.end));
    parts.bar.appendChild(button("full", W.full, acts.full));
    parts.fps = el("span", "fps", "");
    parts.bar.appendChild(parts.fps);
    stage.appendChild(parts.bar);
    root.appendChild(stage);
    touchPad(stick, lever, brake);
    bar();
    stage.addEventListener("pointerdown", function (event) {
      if (!event.target.closest("button")) stage.focus({ preventScroll: true });
    });
    window.addEventListener("keydown", function (event) { onKey(event, true); });
    window.addEventListener("keyup", function (event) { onKey(event, false); });
    window.addEventListener("blur", function () {
      game.keys = {};
      if (game.started && !game.paused && !game.state.crashed) acts.pause();
    });
    window.addEventListener("resize", size);
  }

  function ready() {
    if (P.id !== game.id) {
      game.id = P.id;
      newFlight();
      game.started = false;
      game.paused = true;
      game.cover = "start";
      game.world.setEngines(P.flight.engines);
    }
    size();
    cover(game.cover);
    game.last = null;
    window.__flight = {
      game: game,
      get state() { return game.state; },
      read: function () { return parts.hud.read(); },
      get mission() { return P.mission; },
      hud: function () { return parts.hud; },
      notes: function () { return Array.from(parts.note.children).map(function (node) { return node.textContent; }); },
      info: function () { return game.world.info(); },
      aircraft: function () { return game.world.aircraft(); },
      advance: function (seconds) { simulate(seconds); return game.state.t; }, // for the checks: no waiting
    };
    window.requestAnimationFrame(frame);
  }

  function fail(error) {
    game.failed = String(error && error.message || error);
    root.innerHTML = "";
    var note = el("p", "", W.no_webgl);
    note.style.cssText = "font: 16px/1.5 " + P.font + "; color: " + P.ink + "; padding: 16px; border: 1px solid; border-radius: 8px;";
    note.setAttribute("data-flight", "unavailable");
    root.appendChild(note);
  }

  addStyle();
  build();
  if (game.world) {
    ready();
    return;
  }
  window.TC_THREE().then(function (T) {
    var fonts = document.fonts ? document.fonts.load("italic 40px " + C.display) : null; // the aircraft is painted with it
    return Promise.all([T, new T.TextureLoader().loadAsync("brand/mark_tail.png"), fonts]);
  }).then(function (ready3d) {
    var T = ready3d[0], mark = ready3d[1];
    if (mount !== window.TC_MOUNT) return; // a newer payload mounts its own
    mark.colorSpace = T.SRGBColorSpace;
    mark.anisotropy = 8;
    if (!game.world) {
      game.world = window.TC_FLIGHT_WORLD.create(T, game.canvas, {
        engines: P.flight.engines, runway_length: P.flight.aircraft.runway_length, runway_width: P.flight.aircraft.runway_width,
        reduced_motion: window.matchMedia("(prefers-reduced-motion: reduce)").matches, colors: C, mark: mark,
      });
    }
    ready();
  }).catch(fail);
};
