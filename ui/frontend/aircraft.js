/*
 * The K.B. Aerospace jet (SPEC 18.6): one procedural aircraft for the hangar and Test Flight.
 *
 * An original design whose silhouette echoes the jet in the company logo. Nothing is loaded
 * but the fin's KB mark. Axes: nose towards -z, right wing towards +x, up +y, wheels on y = 0.
 * The wing has the area (38.4 m^2), span (15.06 m) and quarter-chord sweep (25 degrees) of
 * realworld/aircraft.py; every other size is a styling choice.
 *
 * make(T, options) returns {group, set(pose), read(), dispose()}. Options: engines (1 or 2),
 * fonts {display}, mark (the KB mark's texture, or null). Pose fields, all optional:
 *   aileron, elevator, rudder  -1 to 1 (roll right, nose up, nose right)
 *   gear                       0 up to 1 down
 *   burn                       0 to 1, exhaust glow
 *   seconds                    clock for the flicker
 */
window.TC_AIRCRAFT = (function () {
  "use strict";

  var SPAN = 7.53, ROOT = 4.3, TIP = 0.8, LEAD = -0.55, SWEEP = 0.582; // m, m, m, m, slope of the leading edge
  var AXIS = 2.05; // m, height of the fuselage axis
  var LENGTH = { nose: -9.0, tail: 7.6 }; // m
  var WING_Y = AXIS - 0.3, DIHEDRAL = 0.045; // m, rad
  var DEFLECT = { aileron: 0.36, elevator: 0.4, rudder: 0.35 }; // rad, full travel
  var PAINT = { body: "#990000", gold: "#ffcc00", silver: "#c3c7cd", graphite: "#24262b", light: "#f5f3ef" };

  // Fuselage sections: z, axis height, half width, half height up, half height down
  var FRONT = [[-9.0, 1.86, 0.012, 0.012, 0.012], [-8.5, 1.88, 0.13, 0.12, 0.12], [-7.6, 1.92, 0.31, 0.29, 0.29], [-6.4, 1.97, 0.5, 0.47, 0.47],
    [-5.0, 2.02, 0.68, 0.64, 0.62], [-3.4, 2.05, 0.84, 0.8, 0.74], [-1.4, 2.05, 0.96, 0.9, 0.8]];
  var AFT = { // by number of engines
    1: [[1.0, 2.05, 1.0, 0.92, 0.8], [3.4, 2.07, 0.96, 0.88, 0.76], [5.4, 2.1, 0.84, 0.78, 0.7], [6.8, 2.12, 0.72, 0.68, 0.64], [7.6, 2.12, 0.66, 0.63, 0.62]],
    2: [[1.0, 2.05, 1.06, 0.9, 0.8], [3.4, 2.07, 1.18, 0.82, 0.74], [5.4, 2.1, 1.26, 0.7, 0.66], [6.8, 2.12, 1.22, 0.6, 0.58], [7.6, 2.12, 1.16, 0.54, 0.54]],
  };

  function clamp(v, a, b) { return Math.min(Math.max(v, a), b); }
  function mix(a, b, t) { return a + (b - a) * t; }

  // Smooth curve through table rows [z, values...] (Hermite, slopes from the neighboring rows)
  function sample(table, z) {
    var k = 0;
    while (k < table.length - 2 && z > table[k + 1][0]) k++;
    var b = table[k], c = table[k + 1], a = table[k - 1] || b, d = table[k + 2] || c;
    var h = c[0] - b[0], t = clamp((z - b[0]) / h, 0, 1), t2 = t * t, t3 = t2 * t;
    return b.map(function (_, n) {
      if (!n) return z;
      var m0 = a === b ? (c[n] - b[n]) / h : (c[n] - a[n]) / (c[0] - a[0]);
      var m1 = d === c ? (c[n] - b[n]) / h : (d[n] - b[n]) / (d[0] - b[0]);
      return (2 * t3 - 3 * t2 + 1) * b[n] + (t3 - 2 * t2 + t) * h * m0 + (3 * t2 - 2 * t3) * c[n] + (t3 - t2) * h * m1;
    });
  }

  // --- Solids from rows of points ------------------------------------------------------------------
  // rows: equal-length lists of [x, y, z, u, v]. The surface joins neighboring rows; ends are capped unless open.
  function loft(T, rows, open) {
    var points = [], uvs = [], index = [], across = rows[0].length, i, j, k;
    rows.forEach(function (row) { row.forEach(function (p) { points.push(p[0], p[1], p[2]); uvs.push(p[3] || 0, p[4] || 0); }); });
    for (i = 0; i < rows.length - 1; i++) {
      for (j = 0; j < across - 1; j++) {
        var a = i * across + j, b = a + 1, c = a + across, d = c + 1;
        index.push(a, c, b, b, c, d);
      }
    }
    if (!open) {
      [0, rows.length - 1].forEach(function (i) { // flat caps with their own points, so their edges stay sharp
        var base = points.length / 3, row = rows[i], mid = [0, 0, 0];
        row.forEach(function (p) {
          points.push(p[0], p[1], p[2]);
          uvs.push(p[3] || 0, p[4] || 0);
          for (var n = 0; n < 3; n++) mid[n] += p[n] / across;
        });
        points.push(mid[0], mid[1], mid[2]);
        uvs.push(row[0][3] || 0, row[0][4] || 0);
        for (var j = 0; j < across; j++) {
          var next = (j + 1) % across;
          if (i) index.push(base + j, base + across, base + next); else index.push(base + j, base + next, base + across);
        }
      });
    }
    var volume = 0; // its sign tells whether the faces look outwards
    for (k = 0; k < index.length; k += 3) {
      var p = index[k] * 3, q = index[k + 1] * 3, r = index[k + 2] * 3;
      volume += points[p] * (points[q + 1] * points[r + 2] - points[q + 2] * points[r + 1])
        - points[p + 1] * (points[q] * points[r + 2] - points[q + 2] * points[r])
        + points[p + 2] * (points[q] * points[r + 1] - points[q + 1] * points[r]);
    }
    if (volume < 0) {
      for (k = 0; k < index.length; k += 3) {
        var swap = index[k];
        index[k] = index[k + 1];
        index[k + 1] = swap;
      }
    }
    var geometry = new T.BufferGeometry();
    geometry.setAttribute("position", new T.Float32BufferAttribute(points, 3));
    geometry.setAttribute("uv", new T.Float32BufferAttribute(uvs, 2));
    geometry.setIndex(index);
    geometry.computeVertexNormals();
    return geometry;
  }

  // Where a closed outline starts and ends, its two edges get one common normal (no visible seam)
  function closeSeam(geometry, rows, across) {
    var n = geometry.attributes.normal;
    for (var i = 0; i < rows; i++) {
      var a = i * across, b = a + across - 1;
      var x = n.getX(a) + n.getX(b), y = n.getY(a) + n.getY(b), z = n.getZ(a) + n.getZ(b), size = Math.hypot(x, y, z) || 1;
      n.setXYZ(a, x / size, y / size, z / size);
      n.setXYZ(b, x / size, y / size, z / size);
    }
    return geometry;
  }

  function ring(row, count, power) { // one section: [z, axis, half width, up, down, x center]; power 2 is an ellipse, more is boxier
    var out = [];
    for (var j = 0; j <= count; j++) {
      var a = 2 * Math.PI * j / count, s = Math.sin(a), c = Math.cos(a), e = 2 / power;
      out.push([(row[5] || 0) + row[2] * Math.sign(s) * Math.pow(Math.abs(s), e),
        row[1] + (c > 0 ? row[3] : row[4]) * Math.sign(c) * Math.pow(Math.abs(c), e), row[0],
        (row[0] - LENGTH.nose) / (LENGTH.tail - LENGTH.nose), j / count]);
    }
    return out;
  }

  function body(T, table, count, around, power, from, to) {
    var rows = [];
    for (var i = 0; i <= count; i++) rows.push(ring(sample(table, mix(from, to, i / count)), around, power));
    return closeSeam(loft(T, rows), count + 1, around + 1);
  }

  // Half thickness of a symmetric airfoil at a share of the chord, for a thickness ratio of 1
  function half(x) { return 5 * (0.2969 * Math.sqrt(x) - 0.126 * x - 0.3516 * x * x + 0.2843 * x * x * x - 0.1036 * x * x * x * x); }

  // A wing-like solid. stations: [along, rise, leading edge z, chord, thickness ratio]; a to b: the share of the chord it fills.
  // place(along, up, z) puts a point in the aircraft's axes; uv(along, z) is its place on the skin.
  function surface(T, stations, a, b, place, uv) {
    var steps = 14;
    return loft(T, stations.map(function (s) {
      var row = [], k;
      function add(x, side) {
        var z = s[2] + x * s[3], p = place(s[0], s[1] + side * half(x) * s[4] * s[3], z), w = uv(s[0], z);
        row.push([p[0], p[1], p[2], w[0], w[1]]);
      }
      for (k = 0; k <= steps; k++) add(mix(b, a, 0.5 - 0.5 * Math.cos(Math.PI * k / steps)), 1);
      for (k = 1; k <= steps; k++) add(mix(a, b, 0.5 - 0.5 * Math.cos(Math.PI * k / steps)), -1);
      return row;
    }));
  }

  // Put a control surface in a frame whose x axis is its hinge, so turning it is one rotation
  function hinge(T, geometry, from, to, material) {
    var x = new T.Vector3().subVectors(to, from).normalize();
    var up = Math.abs(x.y) > 0.8 ? new T.Vector3(1, 0, 0) : new T.Vector3(0, 1, 0);
    var z = new T.Vector3().crossVectors(x, up).normalize(), y = new T.Vector3().crossVectors(z, x);
    var frame = new T.Matrix4().makeBasis(x, y, z).setPosition(from);
    geometry.applyMatrix4(frame.clone().invert());
    var holder = new T.Group(), mesh = new T.Mesh(geometry, material);
    mesh.castShadow = mesh.receiveShadow = true;
    frame.decompose(holder.position, holder.quaternion, holder.scale);
    holder.add(mesh);
    return { holder: holder, mesh: mesh };
  }

  function merge(T, list) { // [geometry, matrix or null] parts that share a material
    var position = [], normal = [], uv = [], index = [], n;
    list.forEach(function (item) {
      var g = item[1] ? item[0].clone().applyMatrix4(item[1]) : item[0], base = position.length / 3;
      for (n = 0; n < g.index.count; n++) index.push(g.index.getX(n) + base);
      [[g.attributes.position, position], [g.attributes.normal, normal], [g.attributes.uv, uv]].forEach(function (pair) {
        for (n = 0; n < pair[0].array.length; n++) pair[1].push(pair[0].array[n]);
      });
    });
    var out = new T.BufferGeometry();
    out.setAttribute("position", new T.Float32BufferAttribute(position, 3));
    out.setAttribute("normal", new T.Float32BufferAttribute(normal, 3));
    out.setAttribute("uv", new T.Float32BufferAttribute(uv, 2));
    out.setIndex(index);
    return out;
  }

  function at(T, x, y, z, rx, ry, rz, sx, sy, sz) { // a placement: position, turn, size
    return new T.Matrix4().compose(new T.Vector3(x, y, z), new T.Quaternion().setFromEuler(new T.Euler(rx || 0, ry || 0, rz || 0)),
      new T.Vector3(sx || 1, sy || sx || 1, sz || sx || 1));
  }

  // --- Paint --------------------------------------------------------------------------------------------
  function canvas(width, height) {
    var node = document.createElement("canvas");
    node.width = width;
    node.height = height;
    return node;
  }

  function texture(T, node, color) {
    var map = new T.CanvasTexture(node);
    map.flipY = false;
    if (color) map.colorSpace = T.SRGBColorSpace;
    map.anisotropy = 8;
    return map;
  }

  // The fuselage skin: left to right is nose to tail, top to bottom goes around from the spine over the right side
  function skin(T, fonts) {
    var W = 2048, H = 1024, color = canvas(W, H), bump = canvas(W, H), g = color.getContext("2d"), b = bump.getContext("2d");
    g.fillStyle = PAINT.body;
    g.fillRect(0, 0, W, H);
    g.fillStyle = PAINT.graphite; // belly
    g.beginPath();
    g.moveTo(0.1 * W, 0.5 * H);
    g.bezierCurveTo(0.3 * W, 0.43 * H, 0.5 * W, 0.395 * H, W, 0.4 * H);
    g.lineTo(W, 0.6 * H);
    g.bezierCurveTo(0.5 * W, 0.605 * H, 0.3 * W, 0.57 * H, 0.1 * W, 0.5 * H);
    g.fill();
    g.fillStyle = "#1a1113"; // anti-glare panel ahead of the canopy
    [[0, 1], [H, -1]].forEach(function (edge) {
      g.beginPath();
      g.moveTo(0.06 * W, edge[0]);
      g.lineTo(0.19 * W, edge[0] + edge[1] * 0.07 * H);
      g.lineTo(0.24 * W, edge[0] + edge[1] * 0.05 * H);
      g.lineTo(0.24 * W, edge[0]);
      g.fill();
    });
    function contrail(y) { // the logo's contrail: thin at the tail, swelling, thin again as it climbs to the nose
      g.beginPath();
      g.moveTo(W, y(0.37));
      g.bezierCurveTo(0.74 * W, y(0.375), 0.5 * W, y(0.35), 0.1 * W, y(0.16));
      g.bezierCurveTo(0.42 * W, y(0.275), 0.7 * W, y(0.29), W, y(0.345));
      g.fill();
    }
    [function (v) { return v * H; }, function (v) { return (1 - v) * H; }].forEach(function (y, left) {
      g.fillStyle = PAINT.gold;
      contrail(y);
      g.save(); // the company name, readable from each side
      g.translate(0.63 * W, y(0.205));
      g.scale(left ? 0.74 : -0.74, left ? -1 : 1);
      g.fillStyle = PAINT.light;
      g.font = "italic 66px " + fonts.display;
      g.textAlign = "center";
      g.textBaseline = "middle";
      g.fillText("K.B. AEROSPACE", 0, 0);
      g.restore();
    });
    b.fillStyle = "#808080";
    b.fillRect(0, 0, W, H);
    function line(x0, y0, x1, y1) { // panel lines: a groove and a slightly darker edge
      [[g, "rgba(0,0,0,0.30)", 1.6], [b, "#202020", 3]].forEach(function (layer) {
        layer[0].strokeStyle = layer[1];
        layer[0].lineWidth = layer[2];
        layer[0].beginPath();
        layer[0].moveTo(x0 * W, y0 * H);
        layer[0].lineTo(x1 * W, y1 * H);
        layer[0].stroke();
      });
    }
    [0.085, 0.17, 0.3, 0.385, 0.47, 0.555, 0.655, 0.745, 0.83, 0.915, 0.97].forEach(function (x) { line(x, 0, x, 1); });
    [0.12, 0.31, 0.44, 0.56, 0.69, 0.88].forEach(function (y) { line(0.17, y, 1, y); });
    [[0.4, 0.14, 0.05, 0.05], [0.58, 0.24, 0.04, 0.04], [0.78, 0.13, 0.06, 0.05], [0.32, 0.3, 0.05, 0.05]].forEach(function (door) { // access doors
      [door[1], 1 - door[1] - door[3]].forEach(function (y) {
        line(door[0], y, door[0] + door[2], y);
        line(door[0], y + door[3], door[0] + door[2], y + door[3]);
        line(door[0], y, door[0], y + door[3]);
        line(door[0] + door[2], y, door[0] + door[2], y + door[3]);
      });
    });
    return { map: texture(T, color, true), bump: texture(T, bump) };
  }

  // The skin of wings and tail: left to right is root to tip, top to bottom leading to trailing edge
  function plating(T, base, banded) {
    var W = 1024, H = 512, color = canvas(W, H), bump = canvas(W, H), g = color.getContext("2d"), b = bump.getContext("2d");
    function slab(x0, x1, shift, paint) {
      g.fillStyle = paint;
      g.beginPath();
      g.moveTo(x0 * W, 0);
      g.lineTo(x1 * W, 0);
      g.lineTo((x1 - shift) * W, H);
      g.lineTo((x0 - shift) * W, H);
      g.fill();
    }
    g.fillStyle = base;
    g.fillRect(0, 0, W, H);
    for (var k = 0; k < 26; k++) { // sheets of slightly different shade
      g.fillStyle = k % 2 ? "rgba(255,255,255,0.05)" : "rgba(0,0,0,0.045)";
      g.fillRect((k * 173) % W, (k * 97) % H, 150, 90);
    }
    if (banded) {
      slab(0.83, 1.1, 0.04, PAINT.body);
      slab(0.8, 0.83, 0.04, PAINT.gold);
    }
    b.fillStyle = "#808080";
    b.fillRect(0, 0, W, H);
    [[g, "rgba(20,20,25,0.42)", 1.5], [b, "#1c1c1c", 2.6]].forEach(function (layer) {
      layer[0].strokeStyle = layer[1];
      layer[0].lineWidth = layer[2];
      layer[0].beginPath();
      [0.14, 0.27, 0.4, 0.53, 0.66, 0.79, 0.91].forEach(function (x) { layer[0].moveTo(x * W, 0); layer[0].lineTo(x * W, H); });
      [0.16, 0.42, 0.62].forEach(function (y) { layer[0].moveTo(0, y * H); layer[0].lineTo(W, y * H); });
      layer[0].stroke();
    });
    return { map: texture(T, color, true), bump: texture(T, bump) };
  }

  function fadeTexture(T) { // a plume is bright at the nozzle and fades out
    var node = canvas(4, 128), g = node.getContext("2d"), fade = g.createLinearGradient(0, 0, 0, 128);
    fade.addColorStop(0, "#ffffff");
    fade.addColorStop(0.45, "#3a3a3a");
    fade.addColorStop(1, "#000000");
    g.fillStyle = fade;
    g.fillRect(0, 0, 4, 128);
    return texture(T, node);
  }

  // --- The aircraft ------------------------------------------------------------------------------------------
  function make(T, options) {
    var engines = options.engines === 2 ? 2 : 1;
    var group = new T.Group();
    var made = [];
    function keep(item) { made.push(item); return item; }
    function add(geometry, material, parent) {
      var mesh = new T.Mesh(keep(geometry), material);
      mesh.castShadow = mesh.receiveShadow = true;
      (parent || group).add(mesh);
      return mesh;
    }

    // Materials
    var paint = skin(T, options.fonts), plate = plating(T, PAINT.silver, true), red = plating(T, PAINT.body, false);
    [paint, plate, red].forEach(function (set) { keep(set.map); keep(set.bump); });
    function lacquer(more) {
      var settings = { metalness: 0.25, roughness: 0.38, clearcoat: 0.8, clearcoatRoughness: 0.14 };
      Object.keys(more).forEach(function (key) { settings[key] = more[key]; });
      return keep(new T.MeshPhysicalMaterial(settings));
    }
    var gloss = lacquer({ map: paint.map, bumpMap: paint.bump, bumpScale: 0.6 });
    var finish = lacquer({ map: red.map, bumpMap: red.bump, bumpScale: 0.5 });
    var sheath = lacquer({ color: PAINT.body, side: T.DoubleSide });
    var metal = keep(new T.MeshStandardMaterial({ map: plate.map, bumpMap: plate.bump, bumpScale: 0.5, metalness: 0.55, roughness: 0.4 }));
    var dark = keep(new T.MeshStandardMaterial({ color: 0x17181b, metalness: 0.4, roughness: 0.55, side: T.DoubleSide }));
    var steel = keep(new T.MeshStandardMaterial({ color: 0x8d9096, metalness: 0.9, roughness: 0.32, side: T.DoubleSide }));
    var burnt = keep(new T.MeshStandardMaterial({ color: 0x5e5751, metalness: 0.95, roughness: 0.36 }));
    var rubber = keep(new T.MeshStandardMaterial({ color: 0x101012, roughness: 0.85 }));
    var glass = keep(new T.MeshPhysicalMaterial({ color: 0x0c1420, metalness: 0.1, roughness: 0.04, clearcoat: 1, clearcoatRoughness: 0.02,
      transparent: true, opacity: 0.8, envMapIntensity: 1.7 }));

    add(body(T, FRONT.concat(AFT[engines]), 64, 40, 2.15, LENGTH.nose, LENGTH.tail), gloss);

    // Side intakes: a rounded duct with a raked lip and a dark mouth
    var wide = engines === 2 ? 0.46 : 0.38;
    var duct = [[-3.0, 1.98, wide, 0.5, 0.44], [-1.8, 1.98, wide + 0.04, 0.56, 0.5], [0.6, 2.0, wide, 0.58, 0.5], [2.6, 2.04, 0.3, 0.5, 0.42], [4.4, 2.08, 0.08, 0.3, 0.26]];
    var ducts = [], mouths = [];
    [1, -1].forEach(function (side) {
      var rows = [], center = side * (engines === 2 ? 1.08 : 0.98);
      for (var i = 0; i <= 26; i++) {
        var row = sample(duct, mix(-3.0, 4.4, i / 26));
        row[5] = center;
        var section = ring(row, 24, 3.2);
        if (i === 0) section.forEach(function (p) { p[2] += 0.42 * (2.48 - p[1]); });
        rows.push(section);
      }
      ducts.push([closeSeam(loft(T, rows, true), 27, 25), null]);
      var lip = rows[0].map(function (p) { return [center + (p[0] - center) * 0.86, 1.98 + (p[1] - 1.98) * 0.88, p[2] + 0.06]; });
      mouths.push([loft(T, [lip, lip.map(function (p) { return [p[0], p[1], p[2] + 1.2]; })]), null]);
    });
    add(merge(T, ducts), sheath);
    add(merge(T, mouths), dark);

    // Canopy, its frame, the seat and the panel inside
    var hood = [[-6.05, 2.42, 0.03, 0.03, 0.1], [-5.5, 2.44, 0.28, 0.3, 0.2], [-4.6, 2.5, 0.43, 0.55, 0.3], [-3.6, 2.54, 0.44, 0.56, 0.3], [-2.4, 2.6, 0.32, 0.38, 0.3], [-1.3, 2.7, 0.1, 0.16, 0.2]];
    add(body(T, hood, 30, 28, 2.05, -6.05, -1.3), glass).renderOrder = 2;
    var rim = hood.map(function (r) { return [r[0], r[1], r[2] + 0.012, r[3] + 0.012, r[4]]; });
    add(merge(T, [-5.28, -3.0].map(function (z) { return [body(T, rim, 2, 28, 2.05, z - 0.045, z + 0.045), null]; })), dark);
    var box = keep(new T.BoxGeometry(1, 1, 1));
    add(merge(T, [[box, at(T, 0, 2.52, -3.72, -0.3, 0, 0, 0.42, 0.75, 0.12)], [box, at(T, 0, 2.86, -3.62, -0.3, 0, 0, 0.24, 0.2, 0.1)],
      [box, at(T, 0, 2.5, -4.95, 0.5, 0, 0, 0.5, 0.2, 0.3)]]), dark);

    // Wings: the fixed parts in one mesh, the ailerons on their hinges
    function lead(x) { return LEAD + SWEEP * x; }
    function chord(x) { return ROOT + (TIP - ROOT) * x / SPAN; }
    function station(x, thick) { return [x, DIHEDRAL * x, lead(x), chord(x), thick || 0.1]; }
    function wingUv(x, z) { return [x / SPAN, clamp((z - lead(x)) / chord(x), 0, 1)]; }
    var HINGE = 0.75, GAP = 0.765, fixed = [], ailerons = [];
    [1, -1].forEach(function (side) {
      function place(x, y, z) { return [side * x, WING_Y + y, z]; }
      function piece(x0, x1, a, b) { return surface(T, [station(x0), station((x0 + x1) / 2), station(x1)], a, b, place, wingUv); }
      function corner(x) { return new T.Vector3().fromArray(place(x, DIHEDRAL * x, lead(x) + GAP * chord(x))); }
      fixed.push([piece(0.2, 4.0, 0, HINGE), null], [piece(0.95, 3.97, GAP, 1), null], [piece(4.0, 6.75, 0, HINGE), null]);
      fixed.push([surface(T, [station(6.75), station(7.3, 0.085), [SPAN, DIHEDRAL * SPAN, lead(SPAN) + 0.3, 0.62, 0.05]], 0, 1, place, wingUv), null]);
      // The strake that runs the wing forward along the body, as on the logo's jet
      fixed.push([surface(T, [[0.5, 0.06, -4.7, 5.4, 0.022], [0.95, 0.05, -3.5, 4.3, 0.03], [1.4, 0.06, -1.75, 2.7, 0.045], [2.25, 0.1, lead(2.25) - 0.02, 1.2, 0.09]],
        0, 1, place, function (x) { return [x / SPAN, 0.3]; }), null]);
      var inner = corner(4.03), outer = corner(6.72); // the hinge always runs from left to right
      var hung = hinge(T, keep(piece(4.03, 6.72, GAP, 1)), side > 0 ? inner : outer, side > 0 ? outer : inner, metal);
      group.add(hung.holder);
      ailerons.push({ mesh: hung.mesh, side: side });
    });

    // Tailplanes with elevators
    var elevators = [];
    function tailStation(x) { return [x, 0.02 * x, 5.15 + 0.72 * x, 2.05 - 0.42 * x, 0.08]; }
    [1, -1].forEach(function (side) {
      function place(x, y, z) { return [side * (x + (engines === 2 ? 0.45 : 0)), AXIS + 0.08 + y, z]; }
      function uv(x) { return [0.1 + 0.2 * x, 0.3]; }
      function corner(x) { var s = tailStation(x); return new T.Vector3().fromArray(place(x, s[1], s[2] + 0.66 * s[3])); }
      fixed.push([surface(T, [tailStation(0.3), tailStation(1.6), tailStation(2.9)], 0, 0.64, place, uv), null]);
      fixed.push([surface(T, [tailStation(2.82), [3.02, 0.06, 7.4, 0.6, 0.05]], 0, 1, place, uv), null]);
      var inner = corner(0.85), outer = corner(2.8);
      var hung = hinge(T, keep(surface(T, [tailStation(0.85), tailStation(1.8), tailStation(2.8)], 0.66, 1, place, uv)),
        side > 0 ? inner : outer, side > 0 ? outer : inner, metal);
      group.add(hung.holder);
      elevators.push(hung.mesh);
    });
    add(merge(T, fixed), metal);

    // Fin with the rudder, a gold leading edge and the KB mark on both sides
    function finStation(h) { return [h, 0, 3.15 + 0.98 * h, 3.5 - 0.74 * h, 0.075]; }
    function upright(h, y, z) { return [y, AXIS + 0.55 + h, z]; }
    function finUv(h) { return [0.2 + 0.2 * h, 0.5]; }
    function finCorner(h) { var s = finStation(h); return new T.Vector3().fromArray(upright(h, 0, s[2] + 0.735 * s[3])); }
    add(merge(T, [[surface(T, [finStation(0), finStation(1.5), finStation(2.85)], 0, 0.72, upright, finUv), null],
      [surface(T, [finStation(2.85), finStation(3.05), [3.15, 0, 6.75, 0.95, 0.04]], 0, 1, upright, finUv), null],
      [surface(T, [finStation(0), finStation(0.42)], 0.7, 1, upright, finUv), null],
      [surface(T, [[0, 0, 0.9, 3.6, 0.05], [0.3, 0, 2.6, 1.9, 0.06], [0.62, 0, finStation(0.62)[2] - 0.02, 0.9, 0.09]], 0, 1, upright, finUv), null]]), finish);
    var rudder = hinge(T, keep(surface(T, [finStation(0.46), finStation(1.6), finStation(2.8)], 0.735, 1, upright, finUv)), finCorner(0.46), finCorner(2.8), finish);
    group.add(rudder.holder);
    var edges = [0.06, 0.12].map(function (share) {
      return [0.3, 1.5, 2.85].map(function (h) { var s = finStation(h); return [h, s[2] + share * s[3], half(share) * s[4] * s[3] + 0.008]; });
    });
    var gold = keep(new T.MeshStandardMaterial({ color: PAINT.gold, metalness: 0.3, roughness: 0.35, side: T.DoubleSide }));
    add(merge(T, [1, -1].map(function (side) {
      return [loft(T, edges.map(function (edge) { return edge.map(function (p) { return upright(p[0], side * p[2], p[1]); }); }), true), null];
    })), gold).castShadow = false;
    if (options.mark) {
      var decal = keep(new T.MeshStandardMaterial({ map: options.mark, transparent: true, roughness: 0.45, polygonOffset: true, polygonOffsetFactor: -2 }));
      var tall = 1.15, broad = tall * options.mark.image.width / options.mark.image.height;
      [1, -1].forEach(function (side) {
        var plane = add(new T.PlaneGeometry(broad, tall), decal);
        plane.position.set(side * 0.14, AXIS + 0.55 + 1.12, 5.3);
        plane.rotation.y = side * Math.PI / 2;
        plane.castShadow = false;
      });
    }

    // Nozzles: a collar, overlapping petals, the inner liner, the cone and the fire behind it
    var outlets = engines === 2 ? [[0.58, 2.12], [-0.58, 2.12]] : [[0, 2.12]];
    var size = engines === 2 ? 0.47 : 0.6;
    var hot = keep(new T.MeshBasicMaterial({ color: 0xff8a3c, fog: false }));
    var fade = keep(fadeTexture(T)), petals = [], collars = [], liners = [], plumes = [];
    var collar = keep(new T.CylinderGeometry(1, 1.02, 0.34, 40, 1, true)), liner = keep(new T.CylinderGeometry(0.8, 0.8, 1.1, 32, 1, true));
    var petal = keep(new T.BoxGeometry(0.2, 0.035, 0.86)), cone = keep(new T.ConeGeometry(0.3, 0.7, 24)), disk = keep(new T.CircleGeometry(0.76, 28));
    outlets.forEach(function (spot) {
      collars.push([collar, at(T, spot[0], spot[1], 7.66, Math.PI / 2, 0, 0, size, 1, size)]);
      for (var k = 0; k < 20; k++) {
        petals.push([petal, at(T, spot[0], spot[1], 8.18).multiply(new T.Matrix4().makeRotationZ(2 * Math.PI * k / 20))
          .multiply(at(T, 0, size * (k % 2 ? 0.885 : 0.91), 0, 0.2, 0, 0, size / 0.6, 1, 1))]);
      }
      petals.push([cone, at(T, spot[0], spot[1], 7.75, Math.PI / 2, 0, 0, size / 0.6)]);
      liners.push([liner, at(T, spot[0], spot[1], 7.95, Math.PI / 2, 0, 0, size, 1, size)]);
      var fire = new T.Mesh(disk, hot);
      fire.position.set(spot[0], spot[1], 7.44);
      fire.scale.setScalar(size);
      group.add(fire);
      [[0.8, 3.6, 0xff7a2a, 0.26], [0.55, 2.3, 0xffb066, 0.34], [0.3, 1.3, 0xfff3dc, 0.6]].forEach(function (shape) {
        var plume = new T.ConeGeometry(shape[0] * size, 1, 24, 6, true);
        plume.rotateX(Math.PI / 2);
        plume.translate(0, 0, 0.5);
        var mesh = new T.Mesh(keep(plume), keep(new T.MeshBasicMaterial({ color: shape[2], map: fade, transparent: true, opacity: shape[3],
          blending: T.AdditiveBlending, depthWrite: false, side: T.DoubleSide, fog: false })));
        mesh.position.set(spot[0], spot[1], 8.4);
        mesh.userData = { length: shape[1], opacity: shape[3] };
        group.add(mesh);
        plumes.push(mesh);
      });
    });
    add(merge(T, collars), steel);
    add(merge(T, liners), dark);
    add(merge(T, petals), burnt);

    // Landing gear: each leg turns about its top, then its door closes
    var rod = keep(new T.CylinderGeometry(1, 1, 1, 16)), tire = keep(new T.TorusGeometry(0.245, 0.095, 12, 28)), legs = [];
    [{ x: 0, z: -4.6, top: 1.72, fold: [1.75, 0] }, { x: 1.5, z: 0.95, top: 1.7, fold: [0, -1.5] }, { x: -1.5, z: 0.95, top: 1.7, fold: [0, 1.5] }].forEach(function (leg) {
      var pivot = new T.Group(), length = leg.top - 0.34, wheels = [], nose = leg.x === 0;
      pivot.position.set(leg.x, leg.top, leg.z);
      var bars = [[rod, at(T, 0, -length * 0.32, 0, 0, 0, 0, 0.075, length * 0.64, 0.075)], [rod, at(T, 0, -length * 0.7, 0, 0, 0, 0, 0.048, length * 0.6, 0.048)],
        [rod, at(T, 0, -length * 0.38, -0.28, 0.72, 0, 0, 0.03, length * 0.75, 0.03)], [rod, at(T, 0, -length, 0, 0, 0, Math.PI / 2, 0.05, 0.46, 0.05)]];
      (nose ? [-0.17, 0.17] : [0]).forEach(function (x) {
        wheels.push([tire, at(T, x, -length, 0, 0, Math.PI / 2, 0, nose ? 0.9 : 1, nose ? 0.9 : 1, nose ? 1 : 1.35)]);
        bars.push([rod, at(T, x, -length, 0, 0, 0, Math.PI / 2, 0.17, 0.13, 0.17)]);
      });
      add(merge(T, bars), steel, pivot);
      add(merge(T, wheels), rubber, pivot);
      group.add(pivot);
      var door = new T.Group(), inward = nose ? 1 : -Math.sign(leg.x);
      door.position.set(nose ? 0.27 : leg.x - inward * 0.2, nose ? 1.47 : 1.62, leg.z + (nose ? -0.35 : 0));
      var panel = add(box, sheath, door);
      panel.scale.set(0.03, nose ? 0.42 : 0.62, nose ? 1.3 : 0.8);
      panel.position.y = nose ? -0.21 : -0.31;
      group.add(door);
      legs.push({ pivot: pivot, fold: leg.fold, door: door, turn: nose ? -1.45 : inward * 1.35 });
    });

    // Navigation lights: red on the left wing tip, green on the right
    var ball = keep(new T.SphereGeometry(0.06, 10, 8));
    [[-1, 0xff2a1a], [1, 0x27ff5a]].forEach(function (lamp) {
      var mesh = new T.Mesh(ball, keep(new T.MeshBasicMaterial({ color: lamp[1], fog: false })));
      mesh.position.set(lamp[0] * (SPAN - 0.02), WING_Y + DIHEDRAL * SPAN, lead(SPAN) + 0.45);
      group.add(mesh);
    });

    function set(pose) {
      if (pose.aileron !== undefined) ailerons.forEach(function (item) { item.mesh.rotation.x = -item.side * pose.aileron * DEFLECT.aileron; });
      if (pose.elevator !== undefined) elevators.forEach(function (mesh) { mesh.rotation.x = -pose.elevator * DEFLECT.elevator; });
      if (pose.rudder !== undefined) rudder.mesh.rotation.x = pose.rudder * DEFLECT.rudder;
      if (pose.gear !== undefined) {
        var up = 1 - clamp(pose.gear, 0, 1);
        legs.forEach(function (leg) {
          leg.pivot.rotation.set(leg.fold[0] * Math.min(up * 1.6, 1), 0, leg.fold[1] * Math.min(up * 1.6, 1));
          leg.door.rotation.z = leg.turn * clamp(up * 2.6 - 1.6, 0, 1);
          leg.pivot.visible = leg.door.visible = up < 0.999;
        });
      }
      if (pose.burn !== undefined) {
        var burn = clamp(pose.burn, 0, 1), flicker = 1 + 0.06 * Math.sin((pose.seconds || 0) * 47);
        hot.color.setRGB(0.03 + 0.97 * burn, 0.02 + 0.55 * burn * burn, 0.02 + 0.25 * burn * burn * burn);
        plumes.forEach(function (mesh) {
          mesh.visible = burn > 0.01;
          mesh.scale.set(0.75 + 0.25 * burn, 0.75 + 0.25 * burn, Math.max(mesh.userData.length * (0.1 + 0.9 * burn) * flicker, 0.01));
          mesh.material.opacity = mesh.userData.opacity * (0.2 + 0.8 * burn);
        });
      }
    }
    set({ aileron: 0, elevator: 0, rudder: 0, gear: 1, burn: 0 });
    group.rotation.order = "YXZ";
    return {
      group: group, engines: engines, set: set,
      read: function () { // what the browser checks look at
        return { aileron: ailerons[0].mesh.rotation.x, elevator: elevators[0].rotation.x, rudder: rudder.mesh.rotation.x,
          gear: legs[0].pivot.visible ? 1 - legs[0].pivot.rotation.x / legs[0].fold[0] : 0, plume: plumes[0].visible ? plumes[0].scale.z : 0,
          nozzles: outlets.length };
      },
      dispose: function () { made.forEach(function (item) { item.dispose(); }); },
    };
  }

  return { make: make, loft: loft, merge: merge, at: at };
})();
