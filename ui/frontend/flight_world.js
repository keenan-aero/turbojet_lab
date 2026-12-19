/*
 * Test Flight: the 3D world (SPEC 17.6), drawn with Three.js. No physics here.
 *
 * An invented desert flight-test range in late-afternoon light: a dry lake bed with a runway, mesas,
 * hills and mountains from layered value noise, a few landmarks, clouds, and an original
 * low-poly jet in test colors. World axes: x north, y east, h up (flight_physics.js);
 * Three.js axes: right = y, up = h, back = -x.
 *
 * The ground is three nested square grids centered on the aircraft (fine near, coarse far),
 * rebuilt in steps as it moves, so it never ends. height(x, y) is the ground the physics uses.
 */
window.TC_FLIGHT_WORLD = (function () {
  "use strict";

  var FIELD = { x0: -1200, x1: 2900, y: 900, blend: 3500 }; // m, the flat airfield and how far it blends out
  var LAKE = { x: 9500, y: 4200, r: 1700, level: 6 }; // m
  var GRIDS = [ // cells per side, cell size [m], re-center step [cells], how far it lies below the finer grid [m]
    { cells: 96, cell: 80, step: 8, sink: 0, hole: 0 },
    { cells: 96, cell: 320, step: 4, sink: 18, hole: 1500 },
    { cells: 72, cell: 1280, step: 2, sink: 70, hole: 9000 },
  ];
  var FOG = { near: 3000, far: 38000 }; // m, the far end hides the edge of the coarse grid
  var SUN_AZIMUTH = -0.75; // rad from north, towards the west
  var SUN_ELEVATION = 0.33; // rad
  var COLORS = {
    lakebed: 0xd9b98a, sand: 0xc08f5c, sage: 0x84895a, rock: 0x9a5f43, peak: 0xb08a78, water: 0x3d7f94,
    horizon: 0xf0cda2, horizon_high: 0xbccbd8, zenith: 0x3c78ad, zenith_high: 0x173a6b, sun: 0xffd9a0,
    asphalt: 0x4a4644, paint: 0xf3ede2, orange: 0xf2631c, white: 0xf4f1ea, dark: 0x2a2730, metal: 0x8b8781,
    glass: 0x24384a, concrete: 0xa69a8a, roof: 0x7c8d93, cloud: 0xfff3e2, shrub: 0x6f7646,
  };
  var WING = { span: 15.06, root: 3.6, tip: 1.5, sweep: 2.9 }; // m: 38.3 m^2 at aspect ratio 5.92

  function clamp(v, a, b) { return Math.min(Math.max(v, a), b); }
  function smooth(a, b, v) { var t = clamp((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); }
  function mix(a, b, t) { return a + (b - a) * t; }

  // --- Ground height -----------------------------------------------------------------------------------
  function hash(i, j) {
    var n = Math.imul(i, 374761393) + Math.imul(j, 668265263);
    n = Math.imul(n ^ (n >>> 13), 1274126177);
    return ((n ^ (n >>> 16)) >>> 0) / 4294967295;
  }

  function noise(x, y) {
    var i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j;
    u = u * u * (3 - 2 * u);
    v = v * v * (3 - 2 * v);
    return mix(mix(hash(i, j), hash(i + 1, j), u), mix(hash(i, j + 1), hash(i + 1, j + 1), u), v);
  }

  function layered(x, y, octaves) {
    var total = 0, size = 0.5;
    for (var k = 0; k < octaves; k++) {
      total += size * noise(x, y);
      x = x * 2.03 + 17.1;
      y = y * 2.03 + 9.7;
      size *= 0.5;
    }
    return total / (1 - Math.pow(0.5, octaves));
  }

  function height(x, y) {
    var out = Math.hypot(Math.max(FIELD.x0 - x, 0, x - FIELD.x1), Math.max(Math.abs(y) - FIELD.y, 0));
    var blend = smooth(0, FIELD.blend, out);
    if (blend === 0) return 0; // the airfield is flat
    var side = smooth(900, 7000, Math.abs(y)); // low ground along the runway line, hills to the sides
    var h = 170 * layered(x / 4300, y / 4300, 4) * (0.35 + 0.65 * side);
    h += smooth(0.56, 0.6, layered(x / 6100 + 31, y / 6100 - 12, 3)) * 190 * side; // mesas
    var range = smooth(0.48, 0.8, layered(x / 17000 + 7, y / 17000 - 3, 3));
    if (range > 0) h += range * side * 1500 * (0.45 + 0.55 * layered(x / 2900 - 5, y / 2900 + 8, 4)); // mountains
    h *= blend;
    var shore = Math.hypot(x - LAKE.x, y - LAKE.y);
    return shore < LAKE.r * 1.8 ? mix(LAKE.level, h, smooth(LAKE.r, LAKE.r * 1.8, shore)) : h;
  }

  // --- Geometry helpers ------------------------------------------------------------------------------------
  // Join [geometry, color, [x, y, z], [rx, ry, rz], [sx, sy, sz]] parts into one colored mesh geometry.
  function join(T, parts) {
    var positions = [], colors = [];
    parts.forEach(function (part) {
      var geometry = part[0].index ? part[0].toNonIndexed() : part[0].clone();
      var m = new T.Matrix4().compose(
        new T.Vector3().fromArray(part[2] || [0, 0, 0]),
        new T.Quaternion().setFromEuler(new T.Euler().fromArray((part[3] || [0, 0, 0]).concat(["YXZ"]))),
        new T.Vector3().fromArray(part[4] || [1, 1, 1]));
      geometry.applyMatrix4(m);
      var p = geometry.attributes.position, c = new T.Color(part[1]);
      var flip = m.determinant() < 0;
      for (var k = 0; k < p.count; k++) {
        var at = flip ? k - (k % 3) + (2 - (k % 3)) : k; // mirrored parts need their triangles turned over
        positions.push(p.getX(at), p.getY(at), p.getZ(at));
        colors.push(c.r, c.g, c.b);
      }
    });
    var joined = new T.BufferGeometry();
    joined.setAttribute("position", new T.Float32BufferAttribute(positions, 3));
    joined.setAttribute("color", new T.Float32BufferAttribute(colors, 3));
    joined.computeVertexNormals();
    return joined;
  }

  // A tapered, swept panel (wing, fin): root at the origin, growing along +x; chord along z.
  function panel(T, length, root, tip, sweep, thick) {
    var r = root / 2, t = tip / 2, a = thick / 2, b = thick / 4;
    var v = [[0, 0, -r], [0, a, -r * 0.2], [0, 0, r], [0, -a, -r * 0.2],
      [length, 0, sweep - t], [length, b, sweep - t * 0.2], [length, 0, sweep + t], [length, -b, sweep - t * 0.2]];
    var faces = [[0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7], [4, 5, 6], [4, 6, 7]];
    var points = [];
    faces.forEach(function (face) {
      [face[0], face[2], face[1]].forEach(function (k) { points.push(v[k][0], v[k][1], v[k][2]); });
    });
    var geometry = new T.BufferGeometry();
    geometry.setAttribute("position", new T.Float32BufferAttribute(points, 3));
    return geometry;
  }

  function lit(T, options) {
    var settings = { vertexColors: true, flatShading: true };
    Object.keys(options || {}).forEach(function (key) { settings[key] = options[key]; });
    return new T.MeshLambertMaterial(settings);
  }

  // --- Aircraft ----------------------------------------------------------------------------------------------
  // Original jet, about 15 m long: nose towards -z, wheels on y = 0.
  function makeJet(T, engines) {
    var group = new T.Group();
    var body = 2.05; // m, height of the fuselage axis
    var profile = [[0, -7.4], [0.34, -6.7], [0.66, -5.5], [0.88, -3.8], [0.95, -1.2], [0.93, 2.4], [0.74, 5.2], [0.46, 7.1],
      [engines === 1 ? 0.42 : 0.1, 7.5]].map(function (p) { return new T.Vector2(p[0], p[1]); });
    var fuselage = new T.LatheGeometry(profile, 12);
    var box = new T.BoxGeometry(1, 1, 1);
    var tube = new T.CylinderGeometry(1, 1, 1, 12);
    var lay = [Math.PI / 2, 0, 0];
    var inner = panel(T, 6.4, WING.root, mix(WING.root, WING.tip, 6.4 / 7.53), WING.sweep * 6.4 / 7.53, 0.42);
    var outer = panel(T, 1.13, mix(WING.root, WING.tip, 6.4 / 7.53), WING.tip, WING.sweep * 1.13 / 7.53, 0.2);
    var dihedral = 0.06;
    var tipAt = [6.4 * Math.cos(dihedral), body - 0.45 + 6.4 * Math.sin(dihedral), 0.1 + WING.sweep * 6.4 / 7.53];
    var tail = panel(T, 2.7, 1.9, 0.95, 1.2, 0.2);
    var fin = panel(T, 2.5, 2.9, 1.3, 1.7, 0.26);
    var finTip = panel(T, 0.7, 1.35, 1.0, 0.4, 0.16);
    var parts = [
      [fuselage, COLORS.white, [0, body, 0], lay],
      [new T.SphereGeometry(0.62, 10, 6), COLORS.glass, [0, body + 0.62, -4.1], [0, 0, 0], [0.92, 0.85, 2.3]],
      [tube, COLORS.orange, [0, body, -8.1], lay, [0.045, 1.6, 0.045]], // the air-data boom of a test aircraft
      [tube, COLORS.white, [0, body, -8.1], lay, [0.052, 0.45, 0.052]],
      [box, COLORS.orange, [0, body + 0.02, 1.9], null, [1.9, 0.34, 0.5]],
      [fin, COLORS.white, [0, body + 0.55, 5.0], [0, 0, Math.PI / 2]],
      [finTip, COLORS.orange, [0, body + 3.05, 6.7], [0, 0, Math.PI / 2]],
    ];
    [1, -1].forEach(function (side) {
      var mirror = [side, 1, 1];
      parts.push([inner, COLORS.white, [0, body - 0.45, 0.1], [0, 0, side * dihedral], mirror]);
      parts.push([outer, COLORS.orange, [side * tipAt[0], tipAt[1], tipAt[2]], [0, 0, side * dihedral], mirror]);
      parts.push([tail, COLORS.white, [side * 0.3, body + 0.25, 6.1], [0, 0, side * 0.04], mirror]);
      if (engines === 1) {
        parts.push([box, COLORS.white, [side * 1.02, body + 0.05, -0.9], null, [0.55, 0.95, 3.0]]);
        parts.push([box, COLORS.dark, [side * 1.02, body + 0.05, -2.42], null, [0.47, 0.82, 0.08]]);
      } else {
        parts.push([tube, COLORS.white, [side * 1.62, body + 0.45, 3.3], lay, [0.62, 3.3, 0.62]]);
        parts.push([tube, COLORS.orange, [side * 1.62, body + 0.45, 1.72], lay, [0.65, 0.3, 0.65]]);
        parts.push([tube, COLORS.dark, [side * 1.62, body + 0.45, 1.56], lay, [0.5, 0.06, 0.5]]);
        parts.push([tube, COLORS.metal, [side * 1.62, body + 0.45, 5.15], lay, [0.46, 0.6, 0.46]]);
        parts.push([box, COLORS.white, [side * 0.98, body + 0.42, 3.4], null, [0.7, 0.16, 1.7]]);
      }
    });
    if (engines === 1) parts.push([tube, COLORS.metal, [0, body, 7.45], lay, [0.46, 0.5, 0.46]]);
    var airframe = new T.Mesh(join(T, parts), lit(T));
    group.add(airframe);

    var legs = [];
    [[0, -4.6], [1.5, 0.9], [-1.5, 0.9]].forEach(function (spot) {
      legs.push([box, COLORS.metal, [spot[0], 1.0, spot[1]], null, [0.12, 1.4, 0.12]]);
      legs.push([tube, COLORS.dark, [spot[0], 0.34, spot[1]], [0, 0, Math.PI / 2], [0.34, 0.24, 0.34]]);
    });
    var gear = new T.Mesh(join(T, legs), lit(T));
    group.add(gear);

    // Exhaust: two nested additive cones per engine, longer and brighter with thrust
    var glow = [];
    var outlets = engines === 1 ? [[0, body, 7.7]] : [[1.62, body + 0.45, 5.45], [-1.62, body + 0.45, 5.45]];
    outlets.forEach(function (at) {
      [[0.4, 5.2, 0xff8a3c, 0.5], [0.24, 3.0, 0xfff0d0, 0.85]].forEach(function (shape) {
        var cone = new T.ConeGeometry(shape[0], 1, 12, 1, true);
        cone.rotateX(Math.PI / 2);
        cone.translate(0, 0, 0.5);
        var mesh = new T.Mesh(cone, new T.MeshBasicMaterial({ color: shape[2], transparent: true, opacity: shape[3],
          blending: T.AdditiveBlending, depthWrite: false, side: T.DoubleSide, fog: false }));
        mesh.position.set(at[0], at[1], at[2]);
        mesh.userData = { length: shape[1], opacity: shape[3] };
        group.add(mesh);
        glow.push(mesh);
      });
    });
    group.rotation.order = "YXZ";
    return { group: group, gear: gear, glow: glow, engines: engines };
  }

  // --- Runway and landmarks --------------------------------------------------------------------------------------
  function runwayTexture(T, length, width) {
    var canvas = document.createElement("canvas");
    canvas.width = 128;
    canvas.height = 2048;
    var g = canvas.getContext("2d");
    var perM = canvas.height / length, across = canvas.width / width;
    g.fillStyle = "#4a4644";
    g.fillRect(0, 0, 128, 2048);
    for (var k = 0; k < 900; k++) { // tire marks and patches
      g.fillStyle = k % 2 ? "rgba(20,18,20,0.10)" : "rgba(150,135,115,0.07)";
      g.fillRect(hash(k, 1) * 128, hash(k, 2) * 2048, 2 + hash(k, 3) * 10, 10 + hash(k, 4) * 60);
    }
    g.fillStyle = "#f3ede2";
    g.fillRect(2, 0, 2, 2048);
    g.fillRect(124, 0, 2, 2048);
    for (var at = 120; at < length - 120; at += 50) g.fillRect(62, at * perM, 4, 30 * perM); // center line
    for (var bar = 0; bar < 10; bar++) { // thresholds
      var left = (4 + bar * 4 + (bar > 4 ? 2 : 0)) * across;
      g.fillRect(left, 8 * perM, 2 * across, 30 * perM);
      g.fillRect(left, (length - 38) * perM, 2 * across, 30 * perM);
    }
    [300, length - 330].forEach(function (spot) { // aiming points
      g.fillRect(13 * across, spot * perM, 6 * across, 30 * perM);
      g.fillRect(26 * across, spot * perM, 6 * across, 30 * perM);
    });
    function number(text, meters, turned) {
      g.save();
      g.translate(64, meters * perM);
      g.scale(1, perM / across);
      if (turned) g.rotate(Math.PI);
      g.font = "bold 44px sans-serif";
      g.textAlign = "center";
      g.textBaseline = "middle";
      g.fillText(text, 0, 0);
      g.restore();
    }
    number("18", 62, true); // the far end, read when landing towards the south
    number("36", length - 62, false);
    var texture = new T.CanvasTexture(canvas);
    texture.colorSpace = T.SRGBColorSpace;
    texture.anisotropy = 8;
    return texture;
  }

  function makeField(T, length, width) {
    var group = new T.Group();
    var runway = new T.Mesh(new T.PlaneGeometry(width, length),
      new T.MeshLambertMaterial({ map: runwayTexture(T, length, width), polygonOffset: true, polygonOffsetFactor: -6, polygonOffsetUnits: -6 }));
    runway.rotation.x = -Math.PI / 2;
    runway.position.set(0, 0.06, -length / 2);
    group.add(runway);
    var box = new T.BoxGeometry(1, 1, 1);
    var tube = new T.CylinderGeometry(1, 1, 1, 10);
    var half = new T.CylinderGeometry(1, 1, 1, 12, 1, false, 0, Math.PI);
    var flat = [[box, COLORS.concrete, [130, 0.02, -620], null, [110, 0.06, 420]], // apron and taxiways
      [box, COLORS.asphalt, [0, 0.02, 45], null, [width, 0.06, 90]], [box, COLORS.asphalt, [0, 0.02, -length - 45], null, [width, 0.06, 90]],
      [box, COLORS.concrete, [55, 0.02, -440], null, [70, 0.06, 18]], [box, COLORS.concrete, [55, 0.02, -800], null, [70, 0.06, 18]]];
    var apron = new T.Mesh(join(T, flat), lit(T, { polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3 }));
    group.add(apron);
    var parts = [];
    [-470, -550, -630].forEach(function (z, k) { // three hangars with rounded roofs
      parts.push([box, COLORS.white, [235, 5, z], null, [46, 10, 58]]);
      parts.push([half, k === 1 ? COLORS.orange : COLORS.roof, [235, 10, z], [0, 0, Math.PI / 2], [9, 46, 29]]);
      parts.push([box, COLORS.dark, [211.8, 4.4, z], null, [0.5, 8.4, 44]]);
    });
    parts.push([tube, COLORS.white, [215, 14, -760], null, [4, 28, 4]]); // control tower
    parts.push([tube, COLORS.glass, [215, 30.5, -760], null, [7, 5, 7]]);
    parts.push([tube, COLORS.orange, [215, 34, -760], null, [7.6, 1.6, 7.6]]);
    for (var ring = 0; ring < 6; ring++) { // a striped water tower
      parts.push([tube, ring % 2 ? COLORS.white : COLORS.orange, [330, 22 + ring * 2.6, -300], null, [8, 2.6, 8]]);
    }
    [[-5, -5], [5, -5], [-5, 5], [5, 5]].forEach(function (leg) {
      parts.push([box, COLORS.metal, [330 + leg[0], 10.5, -300 + leg[1]], null, [0.8, 21, 0.8]]);
    });
    for (var lamp = 0; lamp <= length; lamp += 60) { // runway edge lamps
      [-1, 1].forEach(function (side) {
        parts.push([box, COLORS.sun, [side * (width / 2 + 2), 0.35, -lamp], null, [0.5, 0.7, 0.5]]);
      });
    }
    for (var pole = 0; pole < 34; pole++) { // a power line leading north: a scale for speed
      var px = 1900 + pole * 320, py = -520;
      var base = height(px, py);
      parts.push([box, COLORS.metal, [py, base + 14, -px], null, [1.0, 30, 1.0]]);
      parts.push([box, COLORS.metal, [py, base + 25, -px], null, [13, 0.8, 0.8]]);
      parts.push([box, COLORS.orange, [py, base + 29.5, -px], null, [1.4, 1.6, 1.4]]);
    }
    for (var row = 0; row < 14; row++) { // solar field
      parts.push([box, COLORS.glass, [-620, 2.2, -200 - row * 26], [0.5, 0, 0], [420, 0.4, 12]]);
    }
    group.add(new T.Mesh(join(T, parts), lit(T)));

    var rotors = [];
    var blade = panel(T, 46, 3.6, 0.8, 0, 0.9);
    var rotor = join(T, [[blade, COLORS.white, null, [0, 0, 0]], [blade, COLORS.white, null, [0, 0, 2.094]],
      [blade, COLORS.white, null, [0, 0, 4.189]], [tube, COLORS.orange, null, [Math.PI / 2, 0, 0], [2, 4, 2]]]);
    var towers = [];
    var material = lit(T, { side: T.DoubleSide });
    for (var n = 0; n < 12; n++) { // a wind farm on the hills
      var tx = 5200 + (n % 6) * 620, ty = 3300 + Math.floor(n / 6) * 900 + (n % 2) * 160;
      var foot = height(tx, ty);
      towers.push([new T.CylinderGeometry(1.4, 2.6, 92, 8), COLORS.white, [ty, foot + 44, -tx]]);
      var spin = new T.Mesh(rotor, material);
      spin.position.set(ty, foot + 90, -tx + 5);
      spin.rotation.z = n;
      rotors.push(spin);
      group.add(spin);
    }
    group.add(new T.Mesh(join(T, towers), lit(T)));
    return { group: group, rotors: rotors };
  }

  // --- The world -----------------------------------------------------------------------------------------------------
  function create(T, canvas, options) {
    var renderer = new T.WebGLRenderer({ canvas: canvas, antialias: true, powerPreference: "high-performance" });
    var scene = new T.Scene();
    var camera = new T.PerspectiveCamera(58, 2, 1.5, 95000);
    var low = new T.Color(COLORS.horizon), high = new T.Color(COLORS.horizon_high);
    scene.fog = new T.Fog(COLORS.horizon, FOG.near, FOG.far);
    var toSun = new T.Vector3(Math.sin(SUN_AZIMUTH) * Math.cos(SUN_ELEVATION), Math.sin(SUN_ELEVATION),
      -Math.cos(SUN_AZIMUTH) * Math.cos(SUN_ELEVATION));
    var sunlight = new T.DirectionalLight(COLORS.sun, 3.0);
    sunlight.position.copy(toSun);
    scene.add(sunlight, new T.HemisphereLight(0xa9c8ea, 0xb98a5c, 1.9));

    var sky = new T.Mesh(new T.SphereGeometry(80000, 32, 20), new T.ShaderMaterial({
      side: T.BackSide, depthWrite: false, depthTest: false, fog: false,
      uniforms: { zenith: { value: new T.Color(COLORS.zenith) }, horizon: { value: new T.Color(COLORS.horizon) },
        sun: { value: new T.Color(COLORS.sun) }, toSun: { value: toSun } },
      vertexShader: "varying vec3 d; void main() { d = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
      fragmentShader: [
        "uniform vec3 zenith, horizon, sun, toSun; varying vec3 d;",
        "void main() {",
        "  vec3 n = normalize(d); float up = max(n.y, 0.0); float c = max(dot(n, toSun), 0.0);",
        "  vec3 color = mix(horizon, zenith, 1.0 - pow(1.0 - min(up * 1.25, 1.0), 2.4));",
        "  color += sun * (0.55 * pow(c, 24.0) * (1.0 - up) + 0.35 * pow(c, 220.0));",
        "  color = mix(color, vec3(1.0, 0.97, 0.88), smoothstep(0.99962, 0.99982, c));",
        "  gl_FragColor = vec4(color, 1.0);",
        "  #include <colorspace_fragment>",
        "}"].join("\n"),
    }));
    sky.renderOrder = -10;
    sky.frustumCulled = false;
    scene.add(sky);

    // Ground grids
    var tint = {};
    Object.keys(COLORS).forEach(function (key) { tint[key] = new T.Color(COLORS[key]); });
    var work = new T.Color();
    var groundMaterial = lit(T);
    var grids = GRIDS.map(function (spec) {
      var side = spec.cells + 1;
      var geometry = new T.BufferGeometry();
      geometry.setAttribute("position", new T.BufferAttribute(new Float32Array(side * side * 3), 3));
      geometry.setAttribute("color", new T.BufferAttribute(new Float32Array(side * side * 3), 3));
      var index = [];
      for (var i = 0; i < spec.cells; i++) {
        for (var j = 0; j < spec.cells; j++) {
          var a = i * side + j, b = a + 1, c = a + side, d = c + 1; // i north, j east
          if ((i + j) % 2) index.push(a, b, c, b, d, c); else index.push(a, b, d, a, d, c);
        }
      }
      geometry.setIndex(index);
      var mesh = new T.Mesh(geometry, groundMaterial);
      mesh.frustumCulled = false;
      scene.add(mesh);
      return { spec: spec, side: side, mesh: mesh, x: NaN, y: NaN };
    });

    function shade(x, y, h, slope) {
      var shore = Math.hypot(x - LAKE.x, y - LAKE.y);
      if (shore < LAKE.r) return work.copy(tint.water);
      var patch = layered(x / 900 + 3, y / 900 + 5, 2);
      work.copy(tint.sand).lerp(tint.lakebed, 1 - smooth(0, 22, h));
      work.lerp(tint.sage, smooth(0.5, 0.68, patch) * smooth(4, 30, h) * 0.85);
      work.lerp(tint.rock, smooth(0.16, 0.42, slope));
      work.lerp(tint.peak, smooth(620, 1100, h) * 0.8);
      return work.multiplyScalar(0.93 + 0.14 * hash(Math.round(x / 80), Math.round(y / 80)));
    }

    function fill(grid, x, y) {
      var spec = grid.spec, side = grid.side, half = spec.cells / 2;
      var p = grid.mesh.geometry.attributes.position, c = grid.mesh.geometry.attributes.color;
      var heights = new Float32Array(side * side);
      var i, j, k;
      for (i = 0, k = 0; i < side; i++) {
        for (j = 0; j < side; j++, k++) heights[k] = height(x + (i - half) * spec.cell, y + (j - half) * spec.cell);
      }
      for (i = 0, k = 0; i < side; i++) {
        for (j = 0; j < side; j++, k++) {
          var north = (i - half) * spec.cell, east = (j - half) * spec.cell, h = heights[k];
          var slope = Math.max(Math.abs(heights[i < side - 1 ? k + side : k] - h), Math.abs(heights[j < side - 1 ? k + 1 : k] - h)) / spec.cell;
          var hidden = spec.hole && Math.max(Math.abs(north), Math.abs(east)) < spec.hole; // under the finer grid
          p.setXYZ(k, east, h - spec.sink - (hidden ? 400 : 0), -north);
          shade(x + north, y + east, h, slope);
          c.setXYZ(k, work.r, work.g, work.b);
        }
      }
      p.needsUpdate = c.needsUpdate = true;
      grid.mesh.position.set(y, 0, -x);
      grid.x = x;
      grid.y = y;
    }

    function follow(x, y) {
      grids.forEach(function (grid) {
        var step = grid.spec.step * grid.spec.cell;
        var gx = Math.round(x / step) * step, gy = Math.round(y / step) * step;
        if (gx !== grid.x || gy !== grid.y) fill(grid, gx, gy);
      });
    }

    // Scattered things that repeat around the aircraft: shrubs near the ground, clouds aloft
    function scatter(geometry, color, count, size, step, place, glow) {
      var mesh = new T.InstancedMesh(geometry, new T.MeshLambertMaterial({ color: color, flatShading: true, emissive: glow || 0x000000 }), count);
      var dummy = new T.Object3D();
      var ax = NaN, ay = NaN;
      mesh.frustumCulled = false;
      scene.add(mesh);
      return { mesh: mesh, follow: function (x, y) {
        var gx = Math.round(x / step) * step, gy = Math.round(y / step) * step;
        if (gx === ax && gy === ay) return;
        ax = gx;
        ay = gy;
        for (var n = 0; n < count; n++) {
          var wx = hash(n, 11) * size, wy = hash(n, 23) * size;
          wx += size * Math.round((gx - wx) / size);
          wy += size * Math.round((gy - wy) / size);
          place(dummy, n, wx, wy, gx, gy);
          dummy.position.x -= gy;
          dummy.position.z += gx;
          dummy.updateMatrix();
          mesh.setMatrixAt(n, dummy.matrix);
        }
        mesh.position.set(gy, 0, -gx);
        mesh.instanceMatrix.needsUpdate = true;
      } };
    }
    var shrubs = scatter(new T.IcosahedronGeometry(1, 0), COLORS.shrub, 1400, 4200, 300, function (dummy, n, x, y) {
      var bare = Math.abs(y) < 60 && x > -200 && x < options.runway_length + 200 || (y > 60 && y < 400 && x > 200 && x < 900);
      var s = bare ? 0 : 0.8 + 2.2 * hash(n, 5);
      dummy.position.set(y, height(x, y) + 0.3 * s, -x);
      dummy.scale.set(s * 1.3, s, s * 1.3);
      dummy.rotation.set(0, n, 0);
    });
    var clouds = scatter(new T.IcosahedronGeometry(1, 1), COLORS.cloud, 360, 34000, 1500, function (dummy, n, x, y, gx, gy) {
      var cloud = Math.floor(n / 6), puff = n % 6; // six puffs per cloud, all wrapped with the cloud's first puff
      var cx = hash(cloud * 6, 11) * 34000, cy = hash(cloud * 6, 23) * 34000;
      cx += 34000 * Math.round((gx - cx) / 34000);
      cy += 34000 * Math.round((gy - cy) / 34000);
      var s = 130 + 240 * hash(cloud, 7) * (puff ? 0.75 : 1);
      dummy.position.set(cy + (hash(n, 31) - 0.5) * 900, 2100 + 1500 * hash(cloud, 3) + (hash(n, 37) - 0.5) * 90,
        -(cx + (hash(n, 41) - 0.5) * 700));
      dummy.scale.set(s * 1.5, s * 0.42, s * 1.3);
      dummy.rotation.set(0, n, 0);
    }, 0x7a6a62); // lit from inside a little, as thin clouds are

    var field = makeField(T, options.runway_length, options.runway_width);
    scene.add(field.group);
    var shadow = new T.Mesh(new T.CircleGeometry(1, 20), new T.MeshBasicMaterial({ color: 0x1a1210, transparent: true, opacity: 0.4, depthWrite: false,
      polygonOffset: true, polygonOffsetFactor: -10, polygonOffsetUnits: -10 }));
    shadow.rotation.x = -Math.PI / 2;
    scene.add(shadow);

    var jet = null;
    function setEngines(count) {
      if (jet && jet.engines === count) return;
      if (jet) scene.remove(jet.group);
      jet = makeJet(T, count);
      scene.add(jet.group);
    }
    setEngines(options.engines);

    // --- One frame. view: {x, y, h, chi, pitch, bank, V, burn 0-1, stalled}; camera: "chase" or "cockpit".
    var eye = { chi: null, pitch: 0, bank: 0 };
    var forward = new T.Vector3(), target = new T.Vector3();
    function turn(from, to, share) { return from + Math.atan2(Math.sin(to - from), Math.cos(to - from)) * share; }

    function render(view, mode, dt, seconds) {
      follow(view.x, view.y);
      shrubs.mesh.visible = view.h < 900;
      if (shrubs.mesh.visible) shrubs.follow(view.x, view.y);
      clouds.follow(view.x, view.y);
      var ground = height(view.x, view.y);
      jet.group.position.set(view.y, view.h, -view.x);
      jet.group.rotation.set(view.pitch, -view.chi, -view.bank);
      jet.group.visible = mode !== "cockpit";
      jet.gear.visible = view.h - ground < 45;
      jet.glow.forEach(function (cone, n) {
        var flicker = 1 + 0.07 * Math.sin(seconds * 47 + n * 2);
        cone.visible = view.burn > 0.01;
        cone.scale.set(0.7 + 0.5 * view.burn, 0.7 + 0.5 * view.burn, Math.max(cone.userData.length * (0.12 + 0.88 * view.burn) * flicker, 0.01));
        cone.material.opacity = cone.userData.opacity * (0.25 + 0.75 * view.burn);
      });
      var above = view.h - ground;
      shadow.visible = above < 500;
      shadow.position.set(view.y, ground + 0.12, -view.x);
      shadow.scale.set(4.2 + above * 0.02, 5.6 + above * 0.02, 1);
      shadow.rotation.z = -view.chi;
      shadow.material.opacity = 0.42 * (1 - above / 500);
      field.rotors.forEach(function (rotor) { rotor.rotation.z += 0.9 * dt; });

      var climb = smooth(1500, 11000, view.h);
      scene.fog.color.copy(low).lerp(high, climb);
      sky.material.uniforms.horizon.value.copy(scene.fog.color);
      sky.material.uniforms.zenith.value.copy(tint.zenith).lerp(tint.zenith_high, climb);

      if (eye.chi === null) { eye.chi = view.chi; eye.pitch = view.pitch; }
      eye.chi = turn(eye.chi, view.chi, 1 - Math.exp(-dt / 0.28));
      eye.pitch = mix(eye.pitch, view.pitch, 1 - Math.exp(-dt / 0.35));
      eye.bank = mix(eye.bank, view.bank, 1 - Math.exp(-dt / 0.3));
      var wide = clamp(1.3 / camera.aspect, 1, 1.5); // a tall phone screen needs a wider view
      var fov;
      if (mode === "cockpit") {
        jet.group.updateMatrixWorld();
        camera.position.set(0, 3.1, -4.4).applyMatrix4(jet.group.matrixWorld);
        camera.rotation.order = "YXZ";
        camera.rotation.set(view.pitch - 0.05, -view.chi, -view.bank);
        fov = 66 * wide;
      } else {
        var down = eye.pitch * 0.75;
        forward.set(Math.sin(eye.chi) * Math.cos(down), Math.sin(down), -Math.cos(eye.chi) * Math.cos(down));
        target.set(view.y, view.h + 3.2, -view.x);
        camera.position.copy(target).addScaledVector(forward, -27);
        camera.position.y += 5.2;
        var floor = height(-camera.position.z, camera.position.x) + 1.8;
        if (camera.position.y < floor) camera.position.y = floor;
        target.addScaledVector(forward, 30);
        camera.up.set(Math.cos(eye.chi) * Math.sin(eye.bank * 0.22), 1, Math.sin(eye.chi) * Math.sin(eye.bank * 0.22));
        camera.lookAt(target);
        fov = (54 + 12 * smooth(60, 280, view.V)) * wide;
      }
      if (view.stalled && !options.reduced_motion) { // buffet
        camera.position.y += 0.12 * Math.sin(seconds * 71);
        camera.position.x += 0.08 * Math.sin(seconds * 93);
      }
      if (Math.abs(camera.fov - fov) > 0.05) {
        camera.fov = mix(camera.fov, fov, 1 - Math.exp(-dt / 0.5));
        camera.updateProjectionMatrix();
      }
      sky.position.copy(camera.position);
      renderer.render(scene, camera);
    }

    return {
      render: render,
      height: height,
      setEngines: setEngines,
      resetCamera: function () { eye.chi = null; eye.bank = 0; },
      resize: function (width, tall, ratio) {
        renderer.setPixelRatio(ratio);
        renderer.setSize(width, tall, false);
        camera.aspect = width / Math.max(tall, 1);
        camera.updateProjectionMatrix();
      },
      info: function () { return { calls: renderer.info.render.calls, triangles: renderer.info.render.triangles }; },
    };
  }

  return { create: create, height: height };
})();
