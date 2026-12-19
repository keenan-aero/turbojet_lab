/*
 * The hangar home screen (SPEC 18.5), the "hangar" kind of the component (ui/home.py).
 *
 * The K.B. aircraft (aircraft.js) stands in a lit hangar; the current engine is on a stand
 * outside the doors with its name and thrust on a plate. Both can be clicked, and each also
 * has a real button that follows it on the screen. The scene is drawn only while something
 * moves: the opening camera move, the pointer, or the hovered object.
 *
 * A still image shows first and stays if WebGL is not available. The scene survives
 * Streamlit reruns in window.TC_KEEP. window.__hangar is for the headless checks.
 */
window.TC_MODULES = window.TC_MODULES || {};
window.TC_MODULES.hangar = function (P) {
  "use strict";

  var C = P.tokens;
  var KEEP = window.TC_KEEP;
  var root = document.getElementById("root");
  var REDUCED = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var DOOR = { half: 14.5, height: 9.4 }; // m, the opening
  var DEPTH = 27; // m
  var JET = { x: -2.2, z: -11.8, turn: Math.PI - 0.62 }; // where the aircraft stands, nose towards the doors
  var STAND = { x: 4.3, z: 3.4, turn: 1.3 };
  var EYE = { x: -6.2, y: 3.3, z: 19.5 }, LOOK = { x: 1.4, y: 2.75, z: -4.5 }; // m, the camera at rest
  var INTRO = 1.5; // s, the opening camera move
  var STILL_SPOTS = { cockpit: [22, 46], engine: [74, 51] }; // %, where the buttons sit on the still image
  var TARGETS = ["cockpit", "engine"];

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  var style = el("style");
  style.textContent = [
    ".hangar { position: relative; overflow: hidden; border-radius: " + C.radius_large + "; background: " + C.page + "; font-family: " + C.font + "; }",
    ".hangar img, .hangar canvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; object-fit: cover; }",
    ".hangar canvas { opacity: 0; transition: opacity 500ms; } .hangar.live canvas { opacity: 1; }",
    ".hangar .spot { position: absolute; transform: translate(-22px, -50%); display: flex; align-items: center; min-height: 44px; padding: 0 14px 0 0; border: 0;",
    "  background: transparent; color: " + C.ink_primary + "; font: 600 17px " + C.font + "; cursor: pointer; border-radius: 22px; white-space: nowrap; }",
    ".hangar .spot i { width: 14px; height: 14px; margin: 0 15px; border-radius: 50%; background: " + C.gold + "; box-shadow: 0 0 0 5px rgba(255, 204, 0, 0.28); flex: none; }",
    ".hangar .spot span { padding: 8px 16px; background: " + C.cardinal + "; border-radius: " + C.radius + "; opacity: 0; transform: translateX(-8px);",
    "  transition: opacity 160ms, transform 160ms; }",
    ".hangar .spot.on span, .hangar .spot:focus-visible span { opacity: 1; transform: none; }",
    ".hangar .spot:focus-visible { outline: 3px solid " + C.gold + "; outline-offset: 2px; }",
    ".hangar .spot[aria-disabled='true'] { cursor: default; } .hangar .spot[aria-disabled='true'] span { background: " + C.surface_raised + "; }",
    "@media (hover: none) { .hangar .spot span { opacity: 1; transform: none; font-size: 15px; padding: 6px 11px; } }",
    ".hangar .say { position: absolute; left: 14px; bottom: 12px; padding: 6px 12px; border-radius: " + C.radius + "; background: rgba(11, 11, 13, 0.82);",
    "  color: " + C.ink_secondary + "; font-size: 15px; max-width: calc(100% - 52px); }",
    "@media (prefers-reduced-motion: reduce) { .hangar canvas, .hangar .spot span { transition: none; } }",
  ].join("\n");
  document.head.appendChild(style);

  // --- The stage: still image, canvas and the two buttons -----------------------------------------------
  var H = KEEP.hangar;
  if (!H) {
    H = KEEP.hangar = { draws: 0, hover: null, pointer: { x: 0, y: 0 }, ease: { x: 0, y: 0 }, glow: { cockpit: 0, engine: 0 }, until: 0, spots: {} };
    H.stage = el("div", "hangar");
    H.image = el("img");
    H.image.src = "brand/hangar.jpg";
    H.canvas = el("canvas");
    H.canvas.setAttribute("aria-hidden", "true");
    H.stage.appendChild(H.image);
    H.stage.appendChild(H.canvas);
    TARGETS.forEach(function (name) {
      var spot = H.spots[name] = el("button", "spot");
      spot.type = "button";
      spot.setAttribute("data-target", name);
      spot.appendChild(el("i"));
      spot.appendChild(el("span"));
      spot.style.left = STILL_SPOTS[name][0] + "%";
      spot.style.top = STILL_SPOTS[name][1] + "%";
      spot.addEventListener("click", function () { H.open(name); });
      ["focus", "pointerenter"].forEach(function (type) { spot.addEventListener(type, function () { H.point(name); }); });
      ["blur", "pointerleave"].forEach(function (type) { spot.addEventListener(type, function () { H.point(null); }); });
      H.stage.appendChild(spot);
    });
    H.note = el("div", "say");
    H.stage.appendChild(H.note);
  }
  H.image.alt = P.words.alt;
  TARGETS.forEach(function (name) {
    H.spots[name].lastChild.textContent = P.labels[name];
    H.spots[name].setAttribute("aria-disabled", P.locked ? "true" : "false");
  });
  root.appendChild(H.stage);

  H.open = function (name) {
    if (!P.locked) window.TCHost.send({ event: "open", target: name });
  };

  H.point = function (name) {
    if (H.hover === name) return;
    H.hover = name;
    TARGETS.forEach(function (key) { H.spots[key].classList.toggle("on", key === name); });
    H.canvas.style.cursor = name && !P.locked ? "pointer" : "";
    wake(0.6);
  };

  function tell(text) {
    H.note.textContent = text || "";
    H.note.style.display = text ? "" : "none";
  }

  function size() {
    var width = H.stage.clientWidth, tall = 720;
    try { tall = window.parent.innerHeight; } catch (error) { /* another origin: keep the default */ }
    var height = H.failed ? width * 0.62 : width < 640 ? Math.round(width * 0.92) : Math.min(Math.max(tall - 220, 400), 820, width * 0.7);
    H.stage.style.height = Math.round(height) + "px";
    if (H.scene && width) H.scene.resize(width, Math.round(height));
    wake(0.1);
  }

  // --- Drawing only while something moves --------------------------------------------------------------
  var mount = window.TC_MOUNT;
  function wake(seconds) {
    H.until = Math.max(H.until, performance.now() / 1000 + seconds);
    if (H.scene && !H.looping) {
      H.looping = true;
      H.last = performance.now() / 1000;
      window.requestAnimationFrame(frame);
    }
  }

  function frame() {
    if (mount !== window.TC_MOUNT) { H.looping = false; return; }
    var now = performance.now() / 1000, dt = Math.min(now - H.last, 0.05);
    H.last = now;
    H.scene.render(now, dt);
    H.draws += 1;
    if (now < H.until || H.hover) window.requestAnimationFrame(frame);
    else H.looping = false;
  }

  window.addEventListener("resize", size);
  H.stage.onpointermove = function (event) {
    var box = H.stage.getBoundingClientRect();
    H.pointer = { x: (event.clientX - box.left) / box.width * 2 - 1, y: 1 - (event.clientY - box.top) / box.height * 2 };
    if (H.scene && event.target === H.canvas) H.point(H.scene.pick(H.pointer));
    wake(0.8);
  };
  H.stage.onpointerleave = function () { H.pointer = { x: 0, y: 0 }; H.point(null); wake(1.0); };
  H.canvas.onclick = function (event) {
    var box = H.stage.getBoundingClientRect();
    var name = H.scene && H.scene.pick({ x: (event.clientX - box.left) / box.width * 2 - 1, y: 1 - (event.clientY - box.top) / box.height * 2 });
    if (name) H.open(name);
  };

  window.__hangar = {
    read: function () {
      return { live: !!H.scene, still: !!H.failed, draws: H.draws, hover: H.hover, looping: !!H.looping, locked: P.locked, plate: H.plate || null,
        info: H.scene ? H.scene.info() : null, aircraft: H.scene ? H.scene.jet.read() : null };
    },
    snapshot: function () { H.scene.render(performance.now() / 1000 + 60, 0); return H.canvas.toDataURL("image/jpeg", 0.9); },
    scene: function () { return H.scene; },
  };

  // --- The scene ---------------------------------------------------------------------------------------------
  function build(T, mark, logo) {
    var A = window.TC_AIRCRAFT;
    var renderer = new T.WebGLRenderer({ canvas: H.canvas, antialias: true, powerPreference: "high-performance" });
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = T.PCFSoftShadowMap;
    renderer.toneMapping = T.NeutralToneMapping; // keeps the brand colors as they are
    renderer.toneMappingExposure = 1.05;
    var scene = new T.Scene(), camera = new T.PerspectiveCamera(31.5, 1.6, 0.5, 220);
    scene.background = new T.Color(0x0d0b0e);
    scene.fog = new T.Fog(0x120d10, 40, 130);

    function paper(width, height, draw) {
      var node = el("canvas");
      node.width = width;
      node.height = height;
      draw(node.getContext("2d"), width, height);
      var map = new T.CanvasTexture(node);
      map.colorSpace = T.SRGBColorSpace;
      map.anisotropy = 8;
      return map;
    }
    function solid(color, roughness, metalness, more) {
      var settings = { color: color, roughness: roughness, metalness: metalness };
      Object.keys(more || {}).forEach(function (key) { settings[key] = more[key]; });
      return new T.MeshStandardMaterial(settings);
    }
    var box = new T.BoxGeometry(1, 1, 1), rod = new T.CylinderGeometry(1, 1, 1, 20);
    function block(parts, material, shadows) { // [x, y, z, width, height, depth, turn about z]
      var mesh = new T.Mesh(A.merge(T, parts.map(function (p) { return [box, A.at(T, p[0], p[1], p[2], 0, 0, p[6] || 0, p[3], p[4], p[5])]; })), material);
      mesh.receiveShadow = true;
      mesh.castShadow = !!shadows;
      scene.add(mesh);
      return mesh;
    }

    // What the glossy surfaces reflect: ceiling light strips, a warm evening outside, a hint of cardinal
    var around = new T.Scene();
    around.background = new T.Color(0x15151a);
    [[0, 9, -6, 22, 0.2, 1.1, 0xffffff, 9], [0, 9, 0, 22, 0.2, 1.1, 0xffffff, 9], [0, 9, 6, 22, 0.2, 1.1, 0xffffff, 8], [0, 2, 24, 60, 9, 0.2, 0xffb070, 0.9],
      [-22, 3, 0, 0.2, 7, 30, 0x8fa6c8, 0.7], [22, 3, 0, 0.2, 7, 30, 0x8fa6c8, 0.55], [0, -4, 0, 60, 0.2, 60, 0x1c1c22, 0.7]].forEach(function (lamp) {
      var mesh = new T.Mesh(box, new T.MeshBasicMaterial({ color: new T.Color(lamp[6]).multiplyScalar(lamp[7]), side: T.DoubleSide }));
      mesh.position.set(lamp[0], lamp[1], lamp[2]);
      mesh.scale.set(lamp[3], lamp[4], lamp[5]);
      around.add(mesh);
    });
    var pmrem = new T.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(around, 0.03).texture;
    scene.environmentIntensity = 0.75;

    // Floor: polished concrete with the markings; the mirrored copies below it are its reflections
    var floorMap = paper(2048, 2048, function (g, w) { // 64 m square, the hangar doors at 60 % from the top
      var m = w / 64, door = 0.6 * w;
      g.fillStyle = "#3a3a3f";
      g.fillRect(0, 0, w, w);
      g.fillStyle = "#2b2b2f";
      g.fillRect(0, door, w, w - door);
      for (var k = 0; k < 900; k++) {
        g.fillStyle = k % 2 ? "rgba(255,255,255,0.016)" : "rgba(0,0,0,0.05)";
        g.beginPath();
        g.arc((k * 733) % w, (k * 421) % w, 8 + (k * 37) % 60, 0, 7);
        g.fill();
      }
      g.strokeStyle = "rgba(0,0,0,0.35)";
      g.lineWidth = 3;
      for (k = 1; k < 13; k++) { g.beginPath(); g.moveTo(k * w / 13, 0); g.lineTo(k * w / 13, w); g.moveTo(0, k * w / 13); g.lineTo(w, k * w / 13); g.stroke(); }
      function spot(x, z) { return [w / 2 + x * m, door + z * m]; }
      function band(width, color) { // the taxi line sweeps from the aircraft out of the doors
        g.strokeStyle = color;
        g.lineWidth = width * m;
        g.lineCap = "butt";
        g.beginPath();
        var a = spot(JET.x + 9, JET.z - 12), b = spot(JET.x, JET.z), c = spot(JET.x - 8, JET.z + 10.5), d = spot(-13, 25);
        g.moveTo(a[0], a[1]);
        g.lineTo(b[0], b[1]);
        g.quadraticCurveTo(c[0], c[1], d[0], d[1]);
        g.stroke();
      }
      band(1.9, C.gold);
      band(1.6, C.cardinal);
      g.strokeStyle = C.gold; // the edge of the hangar floor and the engine's bay
      g.lineWidth = 0.18 * m;
      var left = spot(-13.2, -25.5), right = spot(13.2, -0.8);
      g.strokeRect(left[0], left[1], right[0] - left[0], right[1] - left[1]);
      var bay = spot(STAND.x, STAND.z);
      g.save();
      g.translate(bay[0], bay[1]);
      g.rotate(-STAND.turn);
      g.strokeRect(-2.6 * m, -3.9 * m, 5.2 * m, 7.8 * m);
      for (k = 0; k < 8; k++) { // hazard corners
        g.fillStyle = k % 2 ? C.gold : C.cardinal;
        g.fillRect((-2.6 + k * 0.65) * m, 3.9 * m, 0.65 * m, 0.34 * m);
        g.fillRect((-2.6 + k * 0.65) * m, -4.24 * m, 0.65 * m, 0.34 * m);
      }
      g.restore();
    });
    var floor = new T.Mesh(new T.PlaneGeometry(64, 64), solid(0xffffff, 0.34, 0.1, { map: floorMap, transparent: true, opacity: 0.84 }));
    floor.rotation.x = -Math.PI / 2;
    floor.position.set(0, 0, -6.4); // puts the doors at z = 0
    floor.receiveShadow = true;
    scene.add(floor);
    var below = new T.Mesh(new T.PlaneGeometry(200, 200), new T.MeshBasicMaterial({ color: 0x0b0b0d }));
    below.rotation.x = -Math.PI / 2;
    below.position.y = -14;
    scene.add(below);
    var apron = new T.Mesh(new T.PlaneGeometry(200, 60), solid(0x1f1f22, 0.8, 0));
    apron.rotation.x = -Math.PI / 2;
    apron.position.set(0, -0.03, 55.4);
    scene.add(apron);

    // Walls with ribbed cladding, the frame of the doors, roof trusses and light strips
    var ribs = paper(256, 64, function (g, w, h) {
      g.fillStyle = "#33333a";
      g.fillRect(0, 0, w, h);
      for (var k = 0; k < 8; k++) {
        var fade = g.createLinearGradient(k * 32, 0, k * 32 + 32, 0);
        fade.addColorStop(0, "rgba(0,0,0,0.5)");
        fade.addColorStop(0.3, "rgba(255,255,255,0.10)");
        fade.addColorStop(1, "rgba(0,0,0,0.05)");
        g.fillStyle = fade;
        g.fillRect(k * 32, 0, 32, h);
      }
    });
    ribs.wrapS = ribs.wrapT = T.RepeatWrapping;
    ribs.repeat.set(9, 1);
    var clad = solid(0xffffff, 0.75, 0.2, { map: ribs });
    [[0, 5.4, -DEPTH, 0, 31], [-15.2, 5.4, -DEPTH / 2, Math.PI / 2, DEPTH], [15.2, 5.4, -DEPTH / 2, -Math.PI / 2, DEPTH]].forEach(function (wall) {
      var mesh = new T.Mesh(new T.PlaneGeometry(wall[4], 10.8), clad);
      mesh.position.set(wall[0], wall[1], wall[2]);
      mesh.rotation.y = wall[3];
      mesh.receiveShadow = true;
      scene.add(mesh);
    });
    var charcoal = solid(0x1d1d21, 0.6, 0.35), cardinal = solid(C.cardinal, 0.45, 0.2), gold = solid(C.gold, 0.4, 0.3), steel = solid(0x77797f, 0.4, 0.8);
    block([[0, 10.9, -DEPTH / 2, 31, 0.2, DEPTH]], charcoal);
    block([[-21.5, 5.6, 0.4, 13.4, 11.2, 0.5], [21.5, 5.6, 0.4, 13.4, 11.2, 0.5], [0, 10.6, 0.5, 57, 2.4, 0.9]], charcoal, true); // the front
    block([[-DOOR.half - 0.1, 4.7, 0.75, 0.16, 9.4, 0.3], [DOOR.half + 0.1, 4.7, 0.75, 0.16, 9.4, 0.3], [0, 9.35, 0.98, 29.2, 0.14, 0.14]], gold);
    var wainscot = [[-15.05, 1.1, -DEPTH / 2, 0.1, 2.2, DEPTH], [15.05, 1.1, -DEPTH / 2, 0.1, 2.2, DEPTH], [0, 1.1, -DEPTH + 0.1, 30, 2.2, 0.1]];
    block(wainscot, cardinal);
    block([[-15.0, 2.26, -DEPTH / 2, 0.14, 0.1, DEPTH], [15.0, 2.26, -DEPTH / 2, 0.14, 0.1, DEPTH], [0, 2.26, -DEPTH + 0.12, 30, 0.1, 0.12]], gold);
    var beams = [], lamps = [];
    for (var n = 0; n < 5; n++) {
      var z = -3 - n * 5.4;
      beams.push([0, 10.3, z, 30, 0.22, 0.22], [0, 9.1, z, 30, 0.16, 0.16], [-14.9, 5, z, 0.35, 10, 0.35], [14.9, 5, z, 0.35, 10, 0.35]);
      for (var k = 0; k < 12; k++) beams.push([-13.8 + k * 2.5, 9.7, z, 0.1, 1.72, 0.1, k % 2 ? 0.8 : -0.8]);
      if (n < 4) lamps.push([-6.8, 9.35, z - 2.7, 9.5, 0.1, 0.42], [6.8, 9.35, z - 2.7, 9.5, 0.1, 0.42]);
    }
    block(beams, steel);
    var light = new T.MeshBasicMaterial({ color: 0xfff6e6, toneMapped: false });
    block(lamps, light).receiveShadow = false;
    block(lamps.map(function (p) { return [p[0], -p[1], p[2], p[3], p[4], p[5]]; }), new T.MeshBasicMaterial({ color: 0xd8cfc0, toneMapped: false })); // their reflections
    // Sliding doors, parked open
    block([[-18.2, 4.6, 1.15, 6.8, 9.2, 0.24], [18.2, 4.6, 1.15, 6.8, 9.2, 0.24]], cardinal, true);
    block([[-18.2, 7.2, 1.29, 6.8, 0.16, 0.05], [18.2, 7.2, 1.29, 6.8, 0.16, 0.05], [-18.2, 2.0, 1.29, 6.8, 0.16, 0.05], [18.2, 2.0, 1.29, 6.8, 0.16, 0.05]], gold);

    // The company name over the doors and the full logo on the back wall
    var sign = new T.Mesh(new T.PlaneGeometry(22, 1.5), new T.MeshBasicMaterial({ toneMapped: false, transparent: true, map: paper(2048, 140, function (g, w, h) {
      g.font = "italic 96px " + C.display;
      g.textAlign = "center";
      g.textBaseline = "middle";
      g.fillStyle = C.ink_primary;
      g.fillText("K.B. AEROSPACE CORPORATION", w / 2, h / 2 + 4);
      var half = g.measureText("K.B. AEROSPACE CORPORATION").width / 2 + 40;
      g.fillStyle = C.gold;
      g.fillRect(20, h / 2 - 4, w / 2 - half - 20, 9);
      g.fillRect(w / 2 + half, h / 2 - 4, w / 2 - half - 20, 9);
    }) }));
    sign.position.set(0, 10.6, 1.0);
    scene.add(sign);
    var tall = 6.6, wide = tall * logo.image.width / logo.image.height;
    var backlight = new T.Mesh(new T.PlaneGeometry(wide + 3.6, tall + 1.0), solid(0x101013, 0.5, 0.2));
    backlight.position.set(5.4, 6.1, -DEPTH + 0.2);
    scene.add(backlight);
    [1, -1].forEach(function (way) {
      var sheet = new T.Mesh(new T.PlaneGeometry(wide, tall), new T.MeshBasicMaterial({ map: logo, transparent: true, toneMapped: false, opacity: way > 0 ? 1 : 0.8 }));
      sheet.position.set(5.4, 6.1 * way, -DEPTH + 0.26);
      sheet.scale.y = way;
      scene.add(sheet);
    });
    var trim = wide / 2 + 1.8;
    block([[5.4, 2.62, -DEPTH + 0.26, 2 * trim, 0.07, 0.07], [5.4, 9.58, -DEPTH + 0.26, 2 * trim, 0.07, 0.07]], new T.MeshBasicMaterial({ color: C.gold, toneMapped: false }));

    // A tool cart, a work platform and cones, for scale
    block([[-11.6, 0.75, -16, 1.5, 1.1, 0.8], [11.9, 0.75, -9.5, 0.8, 1.1, 1.6]], cardinal, true);
    block([[-11.6, 1.34, -16, 1.6, 0.08, 0.9], [11.9, 1.34, -9.5, 0.9, 0.08, 1.7], [12.2, 1.4, -18, 1.6, 0.1, 2.2], [11.5, 0.7, -17, 0.08, 1.4, 0.08], [12.9, 0.7, -17, 0.08, 1.4, 0.08],
      [11.5, 0.7, -19, 0.08, 1.4, 0.08], [12.9, 0.7, -19, 0.08, 1.4, 0.08]], steel, true);
    var cones = new T.Mesh(A.merge(T, [[-10.8, 4.6], [-9.2, 8.4], [12.3, 3.4]].map(function (p) { return [new T.CylinderGeometry(0.05, 0.24, 0.75, 20), A.at(T, p[0], 0.38, p[1])]; })), gold);
    cones.castShadow = true;
    scene.add(cones);

    // The aircraft and its reflection
    var jet = A.make(T, { engines: 1, fonts: { display: C.display }, mark: mark });
    jet.group.position.set(JET.x, 0, JET.z);
    jet.group.rotation.y = JET.turn;
    jet.set({ gear: 1, burn: 0 });
    scene.add(jet.group);

    // The engine on its stand
    var engine = makeEngine(T, A, { C: C, solid: solid, box: box, rod: rod, paper: paper });
    engine.group.position.set(STAND.x, 0, STAND.z);
    engine.group.rotation.y = STAND.turn;
    scene.add(engine.group);
    [jet.group, engine.group].forEach(function (group) {
      var copy = group.clone(true), holder = new T.Group();
      holder.scale.y = -1;
      holder.add(copy);
      copy.traverse(function (node) { node.castShadow = false; });
      scene.add(holder);
    });

    // Light: two ceiling spots with soft shadows, the evening outside, and one on the stand
    scene.add(new T.HemisphereLight(0xcfd8ea, 0x202024, 0.8));
    function lamp(color, power, from, to, angle, shadows) {
      var spot = new T.SpotLight(color, power, 60, angle, 0.7, 1.6);
      spot.position.set(from[0], from[1], from[2]);
      spot.target.position.set(to[0], to[1], to[2]);
      if (shadows) {
        spot.castShadow = true;
        spot.shadow.mapSize.set(2048, 2048);
        spot.shadow.camera.near = 3;
        spot.shadow.camera.far = 40;
        spot.shadow.bias = -0.0006;
        spot.shadow.normalBias = 0.03;
        spot.shadow.radius = 5;
      }
      scene.add(spot, spot.target);
      return spot;
    }
    lamp(0xfff2df, 420, [-9, 9.6, -2], [JET.x, 0.5, JET.z], 0.95, true);
    lamp(0xe9f0ff, 260, [10, 9.2, -13], [JET.x, 1.5, JET.z], 0.9, false);
    lamp(0xffe3bd, 300, [1.5, 9.8, 14], [STAND.x, 0.8, STAND.z], 0.62, true);
    lamp(0xffffff, 120, [5, 8.6, -19], [5.4, 6, -DEPTH], 0.9, false);
    var dusk = new T.DirectionalLight(0xffc79a, 0.7);
    dusk.position.set(-20, 7, 24);
    scene.add(dusk);

    // Gold rings on the floor answer the pointer
    var rings = { cockpit: ringOn(JET.x, JET.z, 8.6), engine: ringOn(STAND.x, STAND.z, 3.5) };
    function ringOn(x, z, radius) {
      var mesh = new T.Mesh(new T.RingGeometry(radius, radius + 0.13, 96), new T.MeshBasicMaterial({ color: C.gold, transparent: true, opacity: 0, depthWrite: false, toneMapped: false }));
      mesh.rotation.x = -Math.PI / 2;
      mesh.position.set(x, 0.03, z);
      scene.add(mesh);
      return mesh;
    }

    // Simple shapes stand in for the objects when the pointer is tested
    var zones = { cockpit: zone(jet.group, [0, 2.2, -0.6], [5.5, 3.2, 17]), engine: zone(engine.group, [0, 1.4, 0], [2.6, 3.0, 5.6]) };
    function zone(parent, center, extent) {
      var mesh = new T.Mesh(box, new T.MeshBasicMaterial());
      mesh.visible = false;
      mesh.position.fromArray(center);
      mesh.scale.fromArray(extent);
      parent.add(mesh);
      return mesh;
    }
    var anchors = { cockpit: [jet.group, new T.Vector3(0, 3.25, -4.3)], engine: [engine.group, new T.Vector3(0, 2.75, -1.0)] };
    var ray = new T.Raycaster(), point = new T.Vector3(), look = new T.Vector3(), started = null, width = 1, height = 1;

    function aim(progress) { // the camera: an opening move, then a small drift with the pointer
      var narrow = camera.aspect < 1.25 ? 1.25 / camera.aspect : 1; // step back on a narrow screen
      var away = (1 - progress) * 5;
      camera.position.set(EYE.x + H.ease.x * 0.9 - away * 0.5, EYE.y + H.ease.y * 0.45 + away * 0.25, LOOK.z + (EYE.z - LOOK.z) * narrow + away);
      look.set(LOOK.x + (narrow > 1 ? 0.6 : 0) + H.ease.x * 0.5, LOOK.y, LOOK.z);
      camera.lookAt(look);
      camera.updateMatrixWorld();
    }

    function render(now, dt) {
      if (started === null) started = now;
      var t = REDUCED ? 1 : Math.min((now - started) / INTRO, 1), progress = 1 - Math.pow(1 - t, 3);
      var follow = REDUCED ? 0 : 1 - Math.exp(-dt / 0.25);
      H.ease.x += (H.pointer.x - H.ease.x) * follow;
      H.ease.y += (H.pointer.y - H.ease.y) * follow;
      TARGETS.forEach(function (name) {
        H.glow[name] += ((H.hover === name ? 1 : 0) - H.glow[name]) * (REDUCED ? 1 : 1 - Math.exp(-dt / 0.12));
        rings[name].material.opacity = 0.9 * H.glow[name];
      });
      if (!REDUCED) {
        engine.spin(dt * 9 * H.glow.engine);
        jet.set({ aileron: H.glow.cockpit * 0.8 * Math.sin(now * 2.6), elevator: H.glow.cockpit * 0.7 * Math.sin(now * 1.9), rudder: H.glow.cockpit * 0.7 * Math.sin(now * 2.2) });
      }
      aim(progress);
      renderer.render(scene, camera);
      TARGETS.forEach(function (name) {
        var at = project(name);
        H.spots[name].style.left = Math.min(Math.max(at[0], 26), width - 60) + "px";
        H.spots[name].style.top = at[1] + "px";
      });
    }

    function project(name) {
      point.copy(anchors[name][1]);
      anchors[name][0].localToWorld(point).project(camera);
      return [(point.x + 1) / 2 * width, (1 - point.y) / 2 * height];
    }

    return {
      jet: jet,
      parts: { T: T, scene: scene, camera: camera, renderer: renderer, mark: mark }, // for close-up pictures (tools/)
      render: render,
      project: project,
      plate: engine.plate,
      pick: function (pointer) {
        ray.setFromCamera(pointer, camera);
        var found = null, near = Infinity;
        TARGETS.forEach(function (name) {
          zones[name].visible = true;
          var hit = ray.intersectObject(zones[name], false)[0];
          zones[name].visible = false;
          if (hit && hit.distance < near) { near = hit.distance; found = name; }
        });
        return found;
      },
      resize: function (w, h) {
        width = w;
        height = h;
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        renderer.setSize(w, h, false);
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
      },
      info: function () { return { calls: renderer.info.render.calls, triangles: renderer.info.render.triangles }; },
    };
  }

  // A turbojet cut open along one side: inlet, eight compressor stages, combustor, three turbine stages, nozzle
  function makeEngine(T, A, kit) {
    var group = new T.Group(), core = new T.Group(), rotor = new T.Group(), solid = kit.solid, C = kit.C;
    var HEIGHT = 1.62, OPEN = 1.1, LIFT = 0.35; // m; rad, half the opening and how far up it is turned
    core.position.y = HEIGHT;
    group.add(core);
    core.add(rotor);
    var steel = solid(0xb4b8be, 0.3, 0.85, { side: T.DoubleSide }), bronze = solid(0x9a6a45, 0.38, 0.85, { side: T.DoubleSide });
    var burnt = solid(0x6b5f58, 0.4, 0.9, { side: T.DoubleSide }), red = solid(C.cardinal, 0.35, 0.3, { side: T.DoubleSide }), gold = solid(C.gold, 0.35, 0.5);
    var dark = solid(0x1c1c20, 0.5, 0.5), blade = solid(0xd3d6da, 0.26, 0.9), hotBlade = solid(0xb98a5e, 0.3, 0.9);
    function cast(mesh, parent) { mesh.castShadow = mesh.receiveShadow = true; (parent || core).add(mesh); return mesh; }
    function shell(points, material) { // profile [z, radius]; open towards the viewer
      var lathe = new T.LatheGeometry(points.map(function (p) { return new T.Vector2(p[1], p[0]); }), 56, Math.PI * 1.5 - LIFT + OPEN, 2 * Math.PI - 2 * OPEN);
      lathe.rotateX(Math.PI / 2);
      return cast(new T.Mesh(lathe, material));
    }
    shell([[-2.42, 0.8], [-2.5, 0.86], [-2.42, 0.93], [-2.05, 0.9], [-2.0, 0.84]], red);
    shell([[-2.0, 0.84], [-2.0, 0.92], [-1.94, 0.92], [-1.94, 0.83], [-1.1, 0.74], [-1.1, 0.8], [-1.05, 0.8], [-1.05, 0.73], [-0.2, 0.62], [-0.2, 0.74], [-0.14, 0.74]], steel);
    shell([[-0.14, 0.64], [0.0, 0.78], [0.9, 0.78], [1.02, 0.68], [1.02, 0.78], [1.08, 0.78]], burnt);
    shell([[1.08, 0.68], [1.72, 0.72], [1.72, 0.8], [1.78, 0.8], [1.78, 0.7]], bronze);
    shell([[1.78, 0.7], [2.5, 0.52], [2.5, 0.49], [1.78, 0.66]], burnt);

    var axle = new T.CylinderGeometry(0.1, 0.1, 3.9, 20);
    axle.rotateX(Math.PI / 2);
    cast(new T.Mesh(axle, dark), rotor).position.z = -0.1;
    var spinner = new T.LatheGeometry([[0, -2.5], [0.12, -2.38], [0.22, -2.18], [0.28, -1.92]].map(function (p) { return new T.Vector2(p[0], p[1]); }), 32);
    spinner.rotateX(Math.PI / 2);
    cast(new T.Mesh(spinner, red), rotor).material.side = T.DoubleSide;
    function stages(list, material) { // [z, hub radius, tip radius, blades]
      var total = list.reduce(function (sum, s) { return sum + s[3]; }, 0), mesh = new T.InstancedMesh(kit.box, material, total), at = 0, spot = new T.Object3D();
      spot.rotation.order = "ZYX";
      list.forEach(function (s) {
        var disk = new T.CylinderGeometry(s[1], s[1], 0.1, 36);
        disk.rotateX(Math.PI / 2);
        cast(new T.Mesh(disk, dark), rotor).position.z = s[0];
        for (var n = 0; n < s[3]; n++) {
          var a = 2 * Math.PI * n / s[3], r = (s[1] + s[2]) / 2;
          spot.position.set(-Math.sin(a) * r, Math.cos(a) * r, s[0]);
          spot.rotation.set(0, 0.55, a);
          spot.scale.set(0.014, s[2] - s[1], 0.13);
          spot.updateMatrix();
          mesh.setMatrixAt(at++, spot.matrix);
        }
      });
      cast(mesh, rotor);
    }
    var compressor = [];
    for (var n = 0; n < 8; n++) compressor.push([-1.82 + n * 0.215, 0.28 + n * 0.036, 0.8 - n * 0.025, 24 + 3 * n]);
    stages(compressor, blade);
    stages([[1.2, 0.46, 0.66, 40], [1.42, 0.44, 0.68, 38], [1.64, 0.42, 0.69, 36]], hotBlade);
    var tail = new T.ConeGeometry(0.4, 0.8, 32);
    tail.rotateX(Math.PI / 2);
    cast(new T.Mesh(tail, burnt)).position.z = 2.12;

    // Combustor: the flame tube with holes glowing, the fuel ring and its pipes
    var tubeMap = kit.paper(512, 256, function (g, w, h) { // the hot liner: rows of air holes with the flame behind them
      g.fillStyle = "#5a2108";
      g.fillRect(0, 0, w, h);
      for (var row = 0; row < 8; row++) {
        for (var n = 0; n < 16; n++) {
          g.fillStyle = row % 2 ? "#ffd27a" : "#ff8a35";
          g.beginPath();
          g.arc((n + (row % 2) / 2 + 0.25) * w / 16, (row + 0.5) * h / 8, row % 2 ? 7 : 10, 0, 7);
          g.fill();
        }
      }
    });
    tubeMap.wrapS = tubeMap.wrapT = T.RepeatWrapping;
    tubeMap.repeat.set(3, 2);
    var tubeLook = new T.MeshStandardMaterial({ color: 0x8a6a58, roughness: 0.5, metalness: 0.6, emissive: 0xffffff, emissiveMap: tubeMap, emissiveIntensity: 1.1 });
    var tube = new T.Mesh(new T.TorusGeometry(0.56, 0.12, 20, 60), tubeLook);
    tube.scale.z = 3.1;
    tube.position.z = 0.45;
    core.add(tube);
    var bars = [];
    for (n = 0; n < 16; n++) {
      var a = 2 * Math.PI * n / 16;
      bars.push([kit.rod, A.at(T, -Math.sin(a) * 0.56, Math.cos(a) * 0.56, 0.45, Math.PI / 2, 0, 0, 0.035, 0.86, 0.035)]);
    }
    cast(new T.Mesh(A.merge(T, bars), burnt));
    var ring = new T.TorusGeometry(0.86, 0.028, 10, 60, 2 * Math.PI - 2 * OPEN);
    ring.rotateZ(Math.PI - LIFT + OPEN);
    cast(new T.Mesh(ring, gold)).position.z = 0.12;
    var pipes = [];
    for (n = 0; n < 11; n++) {
      a = Math.PI - LIFT + OPEN + (2 * Math.PI - 2 * OPEN) * n / 10;
      pipes.push([kit.rod, A.at(T, Math.cos(a) * 0.82, Math.sin(a) * 0.82, 0.12, 0, 0, a + Math.PI / 2, 0.02, 0.1, 0.02)]);
    }
    cast(new T.Mesh(A.merge(T, pipes), gold));

    // The stand: cardinal frame on a charcoal plinth with a gold edge
    function bars3(list) { return A.merge(T, list.map(function (p) { return [kit.box, A.at(T, p[0], p[1], p[2], 0, 0, p[6] || 0, p[3], p[4], p[5])]; })); }
    cast(new T.Mesh(bars3([[0, 0.14, 0, 2.3, 0.28, 5.2]]), dark), group);
    cast(new T.Mesh(bars3([[0, 0.3, 0, 2.36, 0.05, 5.26]]), gold), group);
    cast(new T.Mesh(bars3([[0, 0.33, 0, 2.28, 0.04, 5.18]]), dark), group);
    cast(new T.Mesh(bars3([[-0.5, 0.62, -1.1, 0.1, 0.75, 0.16, -0.35], [0.5, 0.62, -1.1, 0.1, 0.75, 0.16, 0.35], [-0.5, 0.62, 1.35, 0.1, 0.75, 0.16, -0.35], [0.5, 0.62, 1.35, 0.1, 0.75, 0.16, 0.35],
      [0, 0.42, 0.1, 1.5, 0.1, 3.2], [0, 0.88, -1.1, 0.9, 0.08, 0.2], [0, 0.9, 1.35, 0.9, 0.08, 0.2]]), red), group);

    // The name plate: what the current engine is called and its thrust
    var face = el("canvas"), g = face.getContext("2d");
    face.width = 1024;
    face.height = 300;
    var map = new T.CanvasTexture(face);
    map.colorSpace = T.SRGBColorSpace;
    map.anisotropy = 8;
    var board = new T.Mesh(new T.PlaneGeometry(2.9, 0.85), new T.MeshBasicMaterial({ map: map, toneMapped: false }));
    board.position.set(-1.42, 0.62, 0.1);
    board.rotation.set(0, -Math.PI / 2, 0);
    board.rotateX(-0.3);
    group.add(board);
    return {
      group: group,
      spin: function (angle) { rotor.rotation.z -= angle; },
      plate: function (name, thrust) {
        g.fillStyle = C.page;
        g.fillRect(0, 0, 1024, 300);
        g.fillStyle = C.cardinal;
        g.fillRect(0, 0, 26, 300);
        g.fillStyle = C.gold;
        g.fillRect(26, 284, 998, 16);
        g.fillStyle = C.ink_primary;
        g.textBaseline = "middle";
        for (var px = 84; px > 30; px -= 4) { g.font = "italic " + px + "px " + C.display; if (g.measureText(name).width < 930) break; }
        g.fillText(name, 62, 98);
        g.fillStyle = C.gold;
        g.font = "700 92px " + C.font;
        g.fillText(thrust, 62, 210);
        map.needsUpdate = true;
      },
    };
  }

  // --- Loading ---------------------------------------------------------------------------------------------------
  function ready() {
    if (H.plate !== P.engine.name + " | " + P.engine.thrust) {
      H.plate = P.engine.name + " | " + P.engine.thrust;
      H.scene.plate(P.engine.name, P.engine.thrust);
    }
    tell("");
    H.looping = false;
    size();
    wake(REDUCED ? 0.1 : INTRO + 0.2);
    H.stage.classList.add("live");
  }

  function fail(error) {
    H.failed = String(error && error.message || error);
    tell(P.words.still);
  }

  function picture(T, name) {
    return new T.TextureLoader().loadAsync("brand/" + name).then(function (map) {
      map.colorSpace = T.SRGBColorSpace;
      map.anisotropy = 8;
      return map;
    });
  }

  H.ready = ready;
  size();
  if (H.scene) { ready(); return; }
  if (H.failed) { tell(P.words.still); return; }
  tell(P.words.loading);
  if (H.loading) return;
  H.loading = true;
  var probe = el("canvas");
  if (!probe.getContext("webgl2")) { fail("no WebGL"); return; }
  Promise.all([window.TC_THREE(), document.fonts.load("40px " + C.display), document.fonts.load("700 40px " + C.font)]).then(function (found) {
    var T = found[0];
    return Promise.all([picture(T, "mark_tail.png"), picture(T, "logo_dark.png")]).then(function (maps) {
      H.scene = build(T, maps[0], maps[1]);
      H.ready(); // the newest mount's, if a rerun came while loading
    });
  }).catch(fail);
};
