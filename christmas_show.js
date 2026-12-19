/* Pure-JS port of christmas_tree.py + santa.py for instant 0-load browser playback */
(function (global) {
  "use strict";

  const CW = 5, CH = 5;
  const COLS = 192, ROWS = 101;
  const CELLS = COLS * ROWS;
  const W_SRC = COLS * CW, H_SRC = ROWS * CH; // 960 x 505

  const ACT1_END = 13.0;
  const ACT2_END = 17.5;
  const FADE_START = ACT2_END - 1.1;

  const CAM_DIST = 6.4;
  const TILT = 0.10;
  const COS_TILT = Math.cos(TILT);
  const SIN_TILT = Math.sin(TILT);
  const SANTA_FOCAL = 1140.0;
  const FOREST_SPAN = 5.2;
  const WIDE_FOREST_SPAN = FOREST_SPAN * 2.0;

  // Deterministic PRNG (mulberry32)
  function createRng(seed) {
    let a = seed >>> 0;
    let spare = null;
    function random() {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    }
    function uniform(lo, hi) {
      return lo + (hi - lo) * random();
    }
    function normal(mu = 0, sigma = 1) {
      if (spare !== null) {
        const v = spare;
        spare = null;
        return mu + sigma * v;
      }
      let u1 = 0;
      while (u1 <= 1e-12) u1 = random();
      const u2 = random();
      const mag = Math.sqrt(-2.0 * Math.log(u1));
      spare = mag * Math.sin(2.0 * Math.PI * u2);
      return mu + sigma * mag * Math.cos(2.0 * Math.PI * u2);
    }
    return { random, uniform, normal };
  }

  function cellHash(x, y) {
    const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
    return n - Math.floor(n);
  }

  // Precomputed cell hash
  const HASH = new Float32Array(CELLS);
  for (let y = 0; y < ROWS; y++) {
    for (let x = 0; x < COLS; x++) {
      HASH[y * COLS + x] = cellHash(x, y);
    }
  }

  // 5x5 glyphs
  const GLYPH_ORDER = " .:-=|~^+*%#@01$";
  const GLYPH_ROWS = {
    " ": [".....", ".....", ".....", ".....", "....."],
    ".": [".....", ".....", ".....", "..#..", "....."],
    ":": [".....", "..#..", ".....", "..#..", "....."],
    "-": [".....", ".....", "#####", ".....", "....."],
    "=": [".....", "#####", ".....", "#####", "....."],
    "|": ["..#..", "..#..", "..#..", "..#..", "..#.."],
    "~": [".....", ".#.#.", "#.#.#", ".....", "....."],
    "^": ["..#..", ".#.#.", "#...#", ".....", "....."],
    "+": [".....", "..#..", "#####", "..#..", "....."],
    "*": ["#.#.#", ".###.", "#####", ".###.", "#.#.#"],
    "%": ["##..#", "...#.", "..#..", ".#...", "#..##"],
    "#": [".#.#.", "#####", ".#.#.", "#####", ".#.#."],
    "@": [".###.", "#..##", "#.#.#", "#....", ".###."],
    "0": [".###.", "#..##", "#.#.#", "##..#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", ".###."],
    "$": [".####", "#.#..", ".###.", "..#.#", "####."],
  };
  const G_IDX = {};
  const GL = new Uint8Array(GLYPH_ORDER.length * CW * CH);
  for (let i = 0; i < GLYPH_ORDER.length; i++) {
    const ch = GLYPH_ORDER[i];
    G_IDX[ch] = i;
    const rows = GLYPH_ROWS[ch];
    for (let ry = 0; ry < CH; ry++) {
      for (let rx = 0; rx < CW; rx++) {
        GL[(i * CH + ry) * CW + rx] = rows[ry][rx] === "#" ? 1 : 0;
      }
    }
  }
  const SKY_GLYPHS = new Int32Array([
    G_IDX["0"], G_IDX["1"], G_IDX["#"], G_IDX["$"],
    G_IDX["*"], G_IDX["+"], G_IDX["="], G_IDX["@"],
  ]);

  const ASCII_FONT_5X5 = {
    M: ["#...#", "##.##", "#.#.#", "#...#", "#...#"],
    E: ["#####", "#....", "####.", "#....", "#####"],
    R: ["####.", "#...#", "####.", "#..#.", "#...#"],
    Y: ["#...#", ".#.#.", "..#..", "..#..", "..#.."],
    C: [".####", "#....", "#....", "#....", ".####"],
    H: ["#...#", "#...#", "#####", "#...#", "#...#"],
    I: ["#####", "..#..", "..#..", "..#..", "#####"],
    S: [".####", "#....", ".###.", "....#", "####."],
    T: ["#####", "..#..", "..#..", "..#..", "..#.."],
    A: [".###.", "#...#", "#####", "#...#", "#...#"],
  };

  const DIGIT_3X5 = {
    "0": ["###", "#.#", "#.#", "#.#", "###"],
    "1": [".#.", "##.", ".#.", ".#.", "###"],
    "2": ["###", "..#", "###", "#..", "###"],
    "3": ["###", "..#", "###", "..#", "###"],
    "4": ["#.#", "#.#", "###", "..#", "..#"],
    "5": ["###", "#..", "###", "..#", "###"],
    "6": ["###", "#..", "###", "#.#", "###"],
    "7": ["###", "..#", "..#", "..#", "..#"],
    "8": ["###", "#.#", "###", "#.#", "###"],
    "9": ["###", "#.#", "###", "..#", "###"],
  };
  const DIGIT_CELLS = {};
  for (const d of Object.keys(DIGIT_3X5)) {
    const pts = [];
    for (let ry = 0; ry < 5; ry++) {
      for (let rx = 0; rx < 3; rx++) {
        if (DIGIT_3X5[d][ry][rx] === "#") pts.push([ry, rx]);
      }
    }
    DIGIT_CELLS[d] = pts;
  }

  // Palette (0..255) from santa.py
  const RED = [225, 40, 45];
  const DARK_RED = [155, 22, 28];
  const GOLD = [255, 205, 70];
  const WHITE = [245, 245, 250];
  const SKIN = [245, 195, 165];
  const BLACK = [35, 35, 42];
  const FUR = [175, 115, 65];
  const PALE = [235, 200, 155];
  const HARNESS = [210, 45, 45];
  const NOSE_RED = [255, 50, 50];
  const MOON_COL = [245, 242, 220];
  const CODE_GREEN = [90, 245, 140];
  const CODE_CYAN = [95, 215, 255];

  const GIFT_STYLES = [
    [[150, 100, 210], GOLD],
    [[60, 170, 90], RED],
    [RED, GOLD],
    [[60, 100, 230], RED],
    [[235, 120, 40], GOLD],
  ];

  const BURSTS = [
    [0.6, [-1.25, 1.30, -1.2], [255, 95, 110]],
    [2.0, [-0.30, 1.48, -1.0], [110, 220, 255]],
    [3.4, [-1.50, 1.00, -1.3], [255, 215, 90]],
    [4.8, [-0.70, 1.35, -1.1], [165, 255, 140]],
  ];

  // Build helpers (mirrors santa.py)
  function clamp(v, lo, hi) {
    return v < lo ? lo : v > hi ? hi : v;
  }

  function buildEllipsoid(rng, center, radii, n) {
    const pts = new Float32Array(n * 3);
    const nrm = new Float32Array(n * 3);
    const cx = center[0], cy = center[1], cz = center[2];
    const rx = radii[0], ry = radii[1], rz = radii[2];
    for (let i = 0; i < n; i++) {
      let x = rng.normal(), y = rng.normal(), z = rng.normal();
      const len = Math.hypot(x, y, z) || 1e-8;
      x /= len; y /= len; z /= len;
      const j = i * 3;
      pts[j] = cx + x * rx;
      pts[j + 1] = cy + y * ry;
      pts[j + 2] = cz + z * rz;
      let nx = x / rx, ny = y / ry, nz = z / rz;
      const nl = Math.hypot(nx, ny, nz) || 1e-8;
      nrm[j] = nx / nl;
      nrm[j + 1] = ny / nl;
      nrm[j + 2] = nz / nl;
    }
    return { pts, nrm, n };
  }

  function buildTube(rng, path, r0, r1, n) {
    const segCount = path.length - 1;
    const lens = new Float64Array(segCount);
    const cum = new Float64Array(segCount + 1);
    for (let i = 0; i < segCount; i++) {
      const dx = path[i + 1][0] - path[i][0];
      const dy = path[i + 1][1] - path[i][1];
      const dz = path[i + 1][2] - path[i][2];
      lens[i] = Math.hypot(dx, dy, dz);
      cum[i + 1] = cum[i] + lens[i];
    }
    const total = cum[segCount];
    const pts = new Float32Array(n * 3);
    const nrm = new Float32Array(n * 3);
    const us = new Float32Array(n);

    for (let i = 0; i < n; i++) {
      const u = rng.random();
      us[i] = u;
      const dist = u * total;
      let idx = 0;
      while (idx < segCount - 1 && cum[idx + 1] <= dist) idx++;
      const l = Math.max(lens[idx], 1e-8);
      const lt = (dist - cum[idx]) / l;
      const p0 = path[idx], p1 = path[idx + 1];
      const dx = p1[0] - p0[0], dy = p1[1] - p0[1], dz = p1[2] - p0[2];
      const sx = p0[0] + dx * lt, sy = p0[1] + dy * lt, sz = p0[2] + dz * lt;
      const tx = dx / l, ty = dy / l, tz = dz / l;
      const ux = Math.abs(ty) < 0.9 ? 0 : 1;
      const uy = Math.abs(ty) < 0.9 ? 1 : 0;
      // b1 = cross(t, u)
      let b1x = ty * 0 - tz * uy;
      let b1y = tz * ux - tx * 0;
      let b1z = tx * uy - ty * ux;
      const b1l = Math.hypot(b1x, b1y, b1z) || 1e-8;
      b1x /= b1l; b1y /= b1l; b1z /= b1l;
      // b2 = cross(t, b1)
      const b2x = ty * b1z - tz * b1y;
      const b2y = tz * b1x - tx * b1z;
      const b2z = tx * b1y - ty * b1x;

      const ang = rng.random() * 2 * Math.PI;
      const ca = Math.cos(ang), sa = Math.sin(ang);
      const rad = r0 + (r1 - r0) * u;
      const nx = b1x * ca + b2x * sa;
      const ny = b1y * ca + b2y * sa;
      const nz = b1z * ca + b2z * sa;
      const j = i * 3;
      nrm[j] = nx; nrm[j + 1] = ny; nrm[j + 2] = nz;
      pts[j] = sx + nx * rad;
      pts[j + 1] = sy + ny * rad;
      pts[j + 2] = sz + nz * rad;
    }
    return { pts, nrm, u: us, n };
  }

  class RigBuilder {
    constructor(rng) {
      this.rng = rng;
      this.pos = [];
      this.col = [];
      this.amp = [];
      this.t0 = [];
    }
    add(pts, colFnOrArr, waveAmp, tOffset, xSpread) {
      const n = pts.length / 3;
      const isFn = typeof colFnOrArr === "function";
      for (let i = 0; i < n; i++) {
        const j = i * 3;
        const x = pts[j], y = pts[j + 1], z = pts[j + 2];
        this.pos.push(x, y, z);
        const c = isFn ? colFnOrArr(i, x, y, z) : colFnOrArr;
        this.col.push(clamp(c[0], 0, 255), clamp(c[1], 0, 255), clamp(c[2], 0, 255));
        this.amp.push(waveAmp);
        this.t0.push(tOffset + Math.max(0, 0.55 - x) * xSpread + this.rng.random() * 0.18);
      }
    }
    finish() {
      return {
        n: this.amp.length,
        pos: new Float32Array(this.pos),
        col: new Float32Array(this.col),
        amp: new Float32Array(this.amp),
        t0: new Float32Array(this.t0),
      };
    }
  }

  function buildDeer(rng) {
    const q = new RigBuilder(rng);
    let g = buildEllipsoid(rng, [0.52, 0.215, 0.0], [0.028, 0.028, 0.028], 200);
    q.add(g.pts, NOSE_RED, 0.05, 0.0, 1.2);

    g = buildEllipsoid(rng, [0.38, 0.23, 0.0], [0.11, 0.075, 0.065], 850);
    q.add(g.pts, FUR, 0.05, 0.1, 1.2);
    g = buildEllipsoid(rng, [0.46, 0.21, 0.0], [0.06, 0.045, 0.045], 350);
    q.add(g.pts, PALE, 0.05, 0.05, 1.2);

    for (const sgn of [-1, 1]) {
      g = buildEllipsoid(rng, [0.33, 0.29, sgn * 0.065], [0.045, 0.02, 0.015], 140);
      q.add(g.pts, FUR, 0.05, 0.25, 1.2);
      g = buildTube(rng, [[0.35, 0.30, sgn * 0.03], [0.33, 0.42, sgn * 0.08], [0.36, 0.52, sgn * 0.11]], 0.012, 0.006, 260);
      q.add(g.pts, PALE, 0.05, 0.3, 1.2);
      g = buildTube(rng, [[0.34, 0.39, sgn * 0.06], [0.41, 0.45, sgn * 0.09]], 0.009, 0.005, 130);
      q.add(g.pts, PALE, 0.05, 0.35, 1.2);
    }

    g = buildTube(rng, [[0.16, 0.04, 0.0], [0.33, 0.19, 0.0]], 0.08, 0.06, 950);
    q.add(g.pts, (i) => {
      if (g.u[i] < 0.18) return HARNESS;
      const nx = g.nrm[i * 3], ny = g.nrm[i * 3 + 1];
      return nx * 0.7 + ny * 0.7 > 0.35 ? PALE : FUR;
    }, 0.05, 0.25, 1.2);

    g = buildEllipsoid(rng, [0.0, 0.0, 0.0], [0.28, 0.13, 0.11], 2400);
    q.add(g.pts, (i, x) => {
      if (Math.abs(x - 0.10) < 0.022) return HARNESS;
      const nx = g.nrm[i * 3], ny = g.nrm[i * 3 + 1];
      return ny < -0.45 || (nx > 0.7 && ny < 0.25) ? PALE : FUR;
    }, 0.04, 0.35, 1.2);

    g = buildEllipsoid(rng, [-0.29, 0.06, 0.0], [0.05, 0.035, 0.03], 180);
    q.add(g.pts, PALE, 0.06, 0.55, 1.2);

    const legs = [
      [[0.18, -0.06, 0.07], [0.30, -0.16, 0.07], [0.40, -0.22, 0.07]],
      [[0.18, -0.06, -0.07], [0.24, -0.18, -0.07], [0.29, -0.27, -0.07]],
      [[-0.18, -0.05, 0.07], [-0.28, -0.17, 0.07], [-0.37, -0.24, 0.07]],
      [[-0.18, -0.05, -0.07], [-0.23, -0.18, -0.07], [-0.27, -0.27, -0.07]],
    ];
    for (const path of legs) {
      g = buildTube(rng, path, 0.032, 0.020, 320);
      q.add(g.pts, (i) => (g.u[i] > 0.85 ? BLACK : FUR), 0.07, 0.45, 1.2);
    }
    return q.finish();
  }

  function buildSleighAndSanta(rng) {
    const q = new RigBuilder(rng);
    let g;
    for (const sgn of [-1, 1]) {
      g = buildTube(rng, [[0.30, 0.17, sgn * 0.08], [0.72, 0.14, sgn * 0.07], [1.18, 0.24, sgn * 0.05]], 0.006, 0.006, 280);
      q.add(g.pts, GOLD, 0.035, 1.05, 0.9);
    }

    for (const sgn of [-1, 1]) {
      g = buildTube(rng, [
        [-0.68, -0.28, sgn * 0.21],
        [-0.20, -0.28, sgn * 0.21],
        [0.32, -0.28, sgn * 0.21],
        [0.55, -0.22, sgn * 0.21],
        [0.66, -0.09, sgn * 0.21],
        [0.60, -0.02, sgn * 0.21],
      ], 0.016, 0.013, 520);
      q.add(g.pts, GOLD, 0.015, 1.45, 1.1);
      for (const sx of [-0.38, 0.05, 0.36]) {
        g = buildTube(rng, [[sx, -0.28, sgn * 0.21], [sx, -0.14, sgn * 0.19]], 0.011, 0.011, 120);
        q.add(g.pts, GOLD, 0.015, 1.60, 1.1);
      }
    }

    // Sleigh body
    const nBody = 4200;
    const bPts = new Float32Array(nBody * 3);
    const bCol = new Array(nBody);
    for (let i = 0; i < nBody; i++) {
      const u = rng.uniform(-0.65, 0.55);
      const v = rng.uniform(-1.0, 1.0);
      const w = rng.random();
      const rimY = 0.28 * Math.exp(-Math.pow((u + 0.55) / 0.28, 2)) + 0.22 * Math.exp(-Math.pow((u - 0.50) / 0.22, 2)) + 0.05;
      const baseY = -0.16 + 0.14 * Math.pow(Math.max(0, u - 0.15), 1.5);
      const halfW = 0.26 * (1.0 - 0.35 * Math.pow(Math.max(0, u - 0.1), 2));
      const isFloor = rng.random() < 0.25;
      const j = i * 3;
      bPts[j] = u;
      bPts[j + 1] = isFloor ? baseY : baseY + w * (rimY - baseY);
      bPts[j + 2] = isFloor ? v * halfW : (v >= 0 ? 1 : -1) * halfW * (0.85 + 0.15 * w);
      const isTrim = !isFloor && (w > 0.86 || w < 0.10);
      const isSwirl = !isFloor && Math.abs(Math.sin(u * 9.0) * 0.35 - (w - 0.45)) < 0.07;
      bCol[i] = isTrim || isSwirl ? GOLD : RED;
    }
    q.add(bPts, (i) => bCol[i], 0.015, 1.60, 1.1);

    // Santa torso
    g = buildEllipsoid(rng, [0.02, 0.12, 0.0], [0.17, 0.21, 0.18], 1800);
    q.add(g.pts, (i, _x, y, z) => {
      const nx = g.nrm[i * 3];
      const belt = Math.abs(y - 0.05) < 0.026;
      const buckle = belt && nx > 0.88 && Math.abs(z) < 0.04;
      const trim = nx > 0.85 && !belt && Math.abs(z) < 0.03;
      if (buckle) return GOLD;
      if (belt) return BLACK;
      if (trim) return WHITE;
      return RED;
    }, 0.018, 2.05, 0.8);

    // Head & beard
    g = buildEllipsoid(rng, [0.04, 0.38, 0.0], [0.095, 0.095, 0.095], 750);
    q.add(g.pts, SKIN, 0.02, 2.20, 0.8);
    g = buildEllipsoid(rng, [0.10, 0.31, 0.0], [0.08, 0.11, 0.09], 900);
    q.add(g.pts, WHITE, 0.022, 2.15, 0.8);

    // Hat
    g = buildTube(rng, [[0.03, 0.44, 0.0], [0.04, 0.47, 0.0]], 0.102, 0.102, 320);
    q.add(g.pts, WHITE, 0.02, 2.30, 0.8);
    g = buildTube(rng, [[0.03, 0.46, 0.0], [-0.03, 0.56, 0.0], [-0.13, 0.59, -0.02], [-0.20, 0.52, -0.03]], 0.092, 0.022, 650);
    q.add(g.pts, RED, 0.025, 2.35, 0.8);
    g = buildEllipsoid(rng, [-0.21, 0.50, -0.03], [0.035, 0.035, 0.035], 220);
    q.add(g.pts, WHITE, 0.03, 2.55, 0.8);

    // Arms
    for (const sgn of [-1, 1]) {
      g = buildTube(rng, [[0.04, 0.24, sgn * 0.16], [0.19, 0.18, sgn * 0.13], [0.30, 0.17, sgn * 0.08]], 0.045, 0.038, 360);
      q.add(g.pts, (i) => (g.u[i] > 0.80 ? WHITE : RED), 0.02, 1.85, 0.9);
    }

    // Toy sack + gifts
    g = buildEllipsoid(rng, [-0.34, 0.12, 0.0], [0.22, 0.24, 0.21], 1500);
    q.add(g.pts, DARK_RED, 0.015, 2.45, 0.9);
    const sackGifts = [
      [-0.38, 0.34, 0.07, GOLD],
      [-0.28, 0.32, -0.08, [70, 175, 95]],
      [-0.42, 0.30, -0.05, [75, 135, 245]],
    ];
    for (const [gx, gy, gz, gcol] of sackGifts) {
      const box = new Float32Array(220 * 3);
      for (let i = 0; i < 220; i++) {
        box[i * 3] = gx + rng.uniform(-0.06, 0.06);
        box[i * 3 + 1] = gy + rng.uniform(-0.06, 0.06);
        box[i * 3 + 2] = gz + rng.uniform(-0.06, 0.06);
      }
      q.add(box, gcol, 0.015, 2.65, 0.9);
    }
    return q.finish();
  }

  function buildGiftTemplate(rng, size, boxCol, ribCol) {
    const [sx, sy, sz] = size;
    const areas = [sy * sz, sy * sz, sx * sz, sx * sz, sx * sy, sx * sy];
    const totalArea = areas.reduce((a, b) => a + b, 0);
    const cum = [];
    let s = 0;
    for (let f = 0; f < 6; f++) {
      s += areas[f] / totalArea;
      cum.push(s);
    }
    const nBox = 650, nBow = 70, n = nBox + nBow;
    const pts = new Float32Array(n * 3);
    const col = new Float32Array(n * 3);
    const w = 0.07 * (sx + sz);
    for (let i = 0; i < nBox; i++) {
      const r = rng.random();
      let f = 0;
      while (f < 5 && r > cum[f]) f++;
      let x = rng.uniform(-0.5, 0.5) * sx;
      let y = rng.uniform(-0.5, 0.5) * sy;
      let z = rng.uniform(-0.5, 0.5) * sz;
      const axis = Math.floor(f / 2);
      const sign = f % 2 ? 1 : -1;
      let nx = 0, nz = 0;
      if (axis === 0) { x = sign * sx * 0.5; nx = sign; }
      else if (axis === 1) { y = sign * sy * 0.5; }
      else { z = sign * sz * 0.5; nz = sign; }
      const isRib = (Math.abs(x) < w && nx === 0) || (Math.abs(z) < w && nz === 0);
      const base = isRib ? ribCol : boxCol;
      const k = rng.uniform(0.88, 1.08);
      const j = i * 3;
      pts[j] = x; pts[j + 1] = y; pts[j + 2] = z;
      col[j] = base[0] * k; col[j + 1] = base[1] * k; col[j + 2] = base[2] * k;
    }
    let idx = nBox;
    for (const sgn of [-1, 1]) {
      for (let i = 0; i < 35; i++) {
        let bx = rng.normal(), by = rng.normal(), bz = rng.normal();
        const l = Math.hypot(bx, by, bz) || 1e-8;
        bx /= l; by /= l; bz /= l;
        const j = idx * 3;
        pts[j] = sgn * 0.035 + bx * 0.028;
        pts[j + 1] = sy * 0.5 + 0.02 + by * 0.028;
        pts[j + 2] = bz * 0.028;
        col[j] = ribCol[0]; col[j + 1] = ribCol[1]; col[j + 2] = ribCol[2];
        idx++;
      }
    }
    return { pts, col, n };
  }

  function groundHeight(x, z) {
    const phase = x * ((2.0 * Math.PI) / FOREST_SPAN);
    return -1.36 + 0.09 * Math.sin(phase + z * 1.4) + 0.05 * Math.cos(2.0 * phase - z * 0.9) - 0.10 * Math.max(0, -z);
  }

  function buildForest(rng) {
    const pos = [];
    const col = [];
    // Rolling snowy terrain (slightly trimmed for mobile speed while staying lush)
    const nGround = 2600;
    for (let i = 0; i < nGround; i++) {
      const gx = rng.uniform(-FOREST_SPAN * 0.5, FOREST_SPAN * 0.5);
      const gz = rng.uniform(-1.45, 0.55);
      const gy = groundHeight(gx, gz) + rng.normal(0, 0.015);
      const shade = clamp(0.78 + 0.24 * Math.sin(gx * 2.5 + gz), 0.75, 1.05);
      pos.push(gx, gy, gz);
      col.push(205 * shade, 222 * shade, 244 * shade);
    }
    const treeSpecs = [
      [-2.35, -1.25, 0.88, 0.24], [-1.85, -0.35, 0.68, 0.19], [-1.45, -1.05, 0.95, 0.26],
      [-1.05, 0.15, 0.56, 0.16], [-0.70, -0.80, 0.82, 0.23], [-0.30, -1.30, 0.92, 0.25],
      [0.05, -0.15, 0.62, 0.18], [0.40, -0.95, 0.86, 0.24], [0.78, 0.25, 0.54, 0.15],
      [1.12, -0.60, 0.76, 0.21], [1.48, -1.20, 0.94, 0.26], [1.82, 0.05, 0.60, 0.17],
      [2.15, -0.85, 0.84, 0.23], [2.45, -0.25, 0.66, 0.19], [-2.10, 0.28, 0.52, 0.15],
      [-0.55, 0.30, 0.50, 0.15], [0.95, -1.35, 0.90, 0.25], [1.65, -0.50, 0.72, 0.20],
    ];
    for (const [tx, tz, height, radius] of treeSpecs) {
      const baseY = groundHeight(tx, tz) - 0.02;
      const tr = buildTube(rng, [[tx, baseY, tz], [tx, baseY + height * 0.24, tz]], radius * 0.14, radius * 0.09, 44);
      for (let i = 0; i < tr.n; i++) {
        pos.push(tr.pts[i * 3], tr.pts[i * 3 + 1], tr.pts[i * 3 + 2]);
        col.push(108, 68, 42);
      }
      for (let tier = 0; tier < 5; tier++) {
        const frac0 = 0.16 + 0.16 * tier;
        const frac1 = frac0 + 0.26;
        const yBot = baseY + height * frac0;
        const yTop = baseY + height * Math.min(1.0, frac1);
        const rMax = radius * (1.0 - 0.17 * tier);
        const nB = 90 - tier * 8;
        for (let i = 0; i < nB; i++) {
          const s = Math.pow(rng.random(), 0.75);
          const ang = rng.random() * 2.0 * Math.PI;
          const lobe = 1.0 + 0.22 * Math.cos(5.0 * ang + tier * 1.1);
          const rr = s * rMax * lobe * rng.uniform(0.65, 1.05);
          const yy = yTop - s * (yTop - yBot) - 0.03 * s * s * height + rng.normal(0, 0.008);
          pos.push(tx + rr * Math.cos(ang), yy, tz + rr * Math.sin(ang));
          if (s < 0.42 && rng.random() < 0.35) {
            col.push(218, 234, 248);
          } else {
            const k = 0.72 + 0.42 * (1.0 - s);
            col.push(36 * k, 112 * k, 58 * k);
          }
        }
      }
    }
    // Duplicate to span full widescreen viewport seamlessly
    const halfN = col.length / 3;
    const fPos = new Float32Array(halfN * 6);
    const fCol = new Float32Array(halfN * 6);
    for (let i = 0; i < halfN; i++) {
      const j = i * 3;
      const x1 = ((pos[j] + FOREST_SPAN) % WIDE_FOREST_SPAN + WIDE_FOREST_SPAN) % WIDE_FOREST_SPAN - FOREST_SPAN;
      const x2 = ((pos[j] + FOREST_SPAN * 2) % WIDE_FOREST_SPAN + WIDE_FOREST_SPAN) % WIDE_FOREST_SPAN - FOREST_SPAN;
      fPos[j] = x1; fPos[j + 1] = pos[j + 1]; fPos[j + 2] = pos[j + 2];
      const k = (halfN + i) * 3;
      fPos[k] = x2; fPos[k + 1] = pos[j + 1]; fPos[k + 2] = pos[j + 2];
      fCol[j] = fCol[k] = col[j];
      fCol[j + 1] = fCol[k + 1] = col[j + 1];
      fCol[j + 2] = fCol[k + 2] = col[j + 2];
    }
    return { pos: fPos, col: fCol, n: halfN * 2 };
  }

  function buildMoonAndStars(rng, starRng) {
    const nMoon = 1400;
    const mPos = new Float32Array(nMoon * 3);
    const mCol = new Float32Array(nMoon * 3);
    for (let i = 0; i < nMoon; i++) {
      const r = 0.36 * Math.sqrt(rng.random());
      const a = rng.random() * 2 * Math.PI;
      const x = 0.22 + r * Math.cos(a);
      const y = 1.46 + r * Math.sin(a);
      const crater = Math.sin(x * 14.0) * Math.cos(y * 14.0);
      const k = 0.85 + 0.15 * crater;
      const j = i * 3;
      mPos[j] = x + 1.65;
      mPos[j + 1] = y - 0.10;
      mPos[j + 2] = -1.6;
      mCol[j] = MOON_COL[0] * k;
      mCol[j + 1] = MOON_COL[1] * k;
      mCol[j + 2] = MOON_COL[2] * k;
    }
    const nStars = 460;
    const sPos = new Float32Array(nStars * 3);
    for (let i = 0; i < nStars; i++) {
      sPos[i * 3] = starRng.uniform(-5.4, 5.4);
      sPos[i * 3 + 1] = starRng.uniform(-2.0, 2.2);
      sPos[i * 3 + 2] = starRng.uniform(-2.5, -0.5);
    }
    return { mPos, mCol, nMoon, sPos, nStars };
  }

  // Reusable flat blur buffers (matches blur2d with edge padding)
  const _blurTmp = new Float32Array(CELLS * 3);
  function blur2d(src, dst, passes) {
    let a = src;
    let b = _blurTmp;
    for (let p = 0; p < passes; p++) {
      if (p === passes - 1) b = dst;
      else b = a === src ? _blurTmp : (a === _blurTmp ? dst : _blurTmp);
      for (let y = 0; y < ROWS; y++) {
        const yU = y > 0 ? y - 1 : 0;
        const yD = y < ROWS - 1 ? y + 1 : ROWS - 1;
        const row = y * COLS;
        const rowU = yU * COLS;
        const rowD = yD * COLS;
        for (let x = 0; x < COLS; x++) {
          const xL = x > 0 ? x - 1 : 0;
          const xR = x < COLS - 1 ? x + 1 : COLS - 1;
          const i = (row + x) * 3;
          const iU = (rowU + x) * 3;
          const iD = (rowD + x) * 3;
          const iL = (row + xL) * 3;
          const iR = (row + xR) * 3;
          b[i] = a[i] * 0.4 + (a[iU] + a[iD] + a[iL] + a[iR]) * 0.15;
          b[i + 1] = a[i + 1] * 0.4 + (a[iU + 1] + a[iD + 1] + a[iL + 1] + a[iR + 1]) * 0.15;
          b[i + 2] = a[i + 2] * 0.4 + (a[iU + 2] + a[iD + 2] + a[iL + 2] + a[iR + 2]) * 0.15;
        }
      }
      a = b;
    }
    if (a !== dst) dst.set(a);
  }

  function createSkyAct() {
    const santaRng = createRng(42);
    const skyRng = createRng(7);
    const sleigh = buildSleighAndSanta(santaRng);
    const deer = buildDeer(santaRng);
    const moonStars = buildMoonAndStars(santaRng, skyRng);
    const forest = buildForest(santaRng);
    const giftTemplates = GIFT_STYLES.map(([bc, rc]) => buildGiftTemplate(santaRng, [0.24, 0.20, 0.22], bc, rc));

    // Precompute firework unit directions
    const burstDirs = BURSTS.map((_, k) => {
      const r = createRng(100 + k);
      const arr = new Float32Array(130 * 3);
      for (let i = 0; i < 130; i++) {
        let x = r.normal(), y = r.normal(), z = r.normal();
        const l = Math.hypot(x, y, z) || 1e-8;
        arr[i * 3] = x / l;
        arr[i * 3 + 1] = y / l;
        arr[i * 3 + 2] = z / l;
      }
      return arr;
    });

    const nSparks = 280;
    const sparkles = new Float32Array(nSparks * 3);
    const nCode = 190;
    const codeRain = new Float32Array(nCode * 3);
    const codeIsCyan = new Uint8Array(nCode);

    let streamGifts = [];
    let heroGifts = [];
    let nextStreamDrop = 2.8;
    let droppedCount = 0;

    function reset() {
      for (let i = 0; i < nSparks; i++) {
        sparkles[i * 3] = skyRng.uniform(-3.6, -0.5);
        sparkles[i * 3 + 1] = skyRng.uniform(0.0, 0.45);
        sparkles[i * 3 + 2] = skyRng.uniform(-0.35, 0.35);
      }
      for (let i = 0; i < nCode; i++) {
        codeRain[i * 3] = skyRng.uniform(-1.3, 0.0);
        codeRain[i * 3 + 1] = skyRng.uniform(-2.2, 0.3);
        codeRain[i * 3 + 2] = skyRng.uniform(-0.4, 0.4);
        codeIsCyan[i] = skyRng.random() < 0.45 ? 1 : 0;
      }
      streamGifts = [];
      heroGifts = [];
      nextStreamDrop = 2.8;
      droppedCount = 0;
    }
    reset();

    function step(dt, t) {
      for (let i = 0; i < nSparks; i++) {
        const j = i * 3;
        sparkles[j] -= 1.8 * dt;
        sparkles[j + 1] += Math.sin(t * 4.0 + sparkles[j] * 5.0) * 0.12 * dt;
        if (sparkles[j] < -4.2) {
          sparkles[j] = skyRng.uniform(-1.1, -0.4);
          sparkles[j + 1] = skyRng.uniform(0.0, 0.40);
        }
      }
      if (t > 2.2) {
        for (let i = 0; i < nCode; i++) {
          const j = i * 3;
          codeRain[j + 1] -= 1.35 * dt;
          codeRain[j] -= 0.35 * dt;
          if (codeRain[j + 1] < -2.3) {
            codeRain[j] = skyRng.uniform(-1.15, -0.65);
            codeRain[j + 1] = skyRng.uniform(0.15, 0.45);
            codeRain[j + 2] = skyRng.uniform(-0.25, 0.25);
          }
        }
      }
      if (t >= 2.8 && t < 9.0 && t >= nextStreamDrop) {
        const tpl = giftTemplates[streamGifts.length % giftTemplates.length];
        streamGifts.push({
          tpl,
          cx: -0.88 + skyRng.uniform(-0.10, 0.10),
          cy: 0.22,
          cz: skyRng.uniform(-0.16, 0.16),
          vx: skyRng.uniform(-0.45, -0.14),
          vy: -0.25,
          spin: skyRng.uniform(0, 6.28),
          spinVel: skyRng.uniform(-2.2, 2.2),
        });
        nextStreamDrop = t + 0.65;
      }
      for (let i = streamGifts.length - 1; i >= 0; i--) {
        const g = streamGifts[i];
        g.vy -= 1.35 * dt;
        g.cx += g.vx * dt;
        g.cy += g.vy * dt;
        g.spin += g.spinVel * dt;
        if (g.cy <= -2.5) streamGifts.splice(i, 1);
      }

      const dropTimes = [9.2, 9.9, 10.6, 11.3, 12.0];
      const targetX = [-1.05, -0.52, 0.0, 0.52, 1.05];
      while (droppedCount < dropTimes.length && t >= dropTimes[droppedCount]) {
        const idx = droppedCount;
        heroGifts.push({
          tpl: giftTemplates[idx],
          cx: -0.85,
          cy: 0.22,
          cz: skyRng.uniform(-0.15, 0.15),
          targetX: targetX[idx],
          vy: -0.22,
          spin: skyRng.uniform(0, 6.28),
          spinVel: idx % 2 === 0 ? 2.2 : -2.2,
        });
        droppedCount++;
      }

      const inHighlight = t >= ACT1_END;
      for (let i = 0; i < heroGifts.length; i++) {
        const g = heroGifts[i];
        if (!inHighlight) {
          g.vy = Math.max(-0.95, g.vy - 0.72 * dt);
          g.cy += g.vy * dt;
          g.cx += (g.targetX * 0.45 - g.cx) * 0.9 * dt;
        } else {
          const p = clamp((t - ACT1_END) / (ACT2_END - ACT1_END), 0, 1);
          const hoverY = 0.22 * Math.sin(p * Math.PI) - 0.45 * Math.pow(p, 2.2) + 0.16 * Math.sin(t * 2.5 + i * 1.1);
          g.cx += (g.targetX - g.cx) * 2.5 * dt;
          g.cy += (hoverY - g.cy) * 3.0 * dt;
        }
        g.spin += g.spinVel * dt;
      }
    }

    const zBuf = new Float32Array(CELLS);
    const bloomBuf = new Float32Array(CELLS * 3);

    function render(t, outLit, outGid, emitBuf) {
      outLit.fill(0);
      outGid.fill(G_IDX[" "]);
      emitBuf.fill(0);
      zBuf.fill(-1e9);

      const hlP = clamp((t - ACT1_END) / (ACT2_END - ACT1_END), 0, 1);
      const hlEase = hlP * hlP * (3.0 - 2.0 * hlP);
      const camY = -0.35 * hlEase;
      const camDist = CAM_DIST - 1.55 * Math.sin(hlEase * Math.PI * 0.85);
      const yaw = (-0.26 + 0.12 * Math.sin(t * 0.6)) * (1.0 - hlEase);
      const cyaw = Math.cos(yaw), syaw = Math.sin(yaw);
      const skyShift = 2.8 * hlEase;
      const dimBg = hlEase > 0.01 ? 1.0 - 0.52 * hlEase : 1.0;

      let seqIdx = 0;
      function plotPoint(px, py, pz, r, g, b, isHl) {
        if (dimBg < 1.0 && !isHl) {
          r *= dimBg; g *= dimBg; b *= dimBg;
        }
        const rx = px * cyaw + pz * syaw;
        const rz0 = -px * syaw + pz * cyaw;
        const ry0 = py - camY;
        const y = ry0 * COS_TILT - rz0 * SIN_TILT;
        const z = ry0 * SIN_TILT + rz0 * COS_TILT;
        const denom = camDist - z;
        const k = SANTA_FOCAL / (denom > 0.5 ? denom : 0.5);
        const sx = W_SRC * 0.5 + rx * k;
        const sy = H_SRC * 0.5 - y * k;
        const cx = (sx / CW) | 0;
        const cy = (sy / CH) | 0;
        const idx = seqIdx++;
        if (sx < 0 || sy < 0 || cx < 0 || cx >= COLS || cy < 0 || cy >= ROWS) return;
        const cell = cy * COLS + cx;
        if (z < zBuf[cell]) return;
        zBuf[cell] = z;
        const shade = clamp(0.55 + 0.45 * (z + 2.0) / 3.5, 0.55, 1.0);
        const scale = shade / 255.0;
        const nr = clamp(r * scale, 0, 1);
        const ng = clamp(g * scale, 0, 1);
        const nb = clamp(b * scale, 0, 1);
        const c3 = cell * 3;
        outLit[c3] = nr; outLit[c3 + 1] = ng; outLit[c3 + 2] = nb;
        outGid[cell] = SKY_GLYPHS[idx & 7];
        if (isHl) {
          const ha = 0.35 + 1.15 * hlEase;
          emitBuf[c3] = nr * ha;
          emitBuf[c3 + 1] = ng * ha;
          emitBuf[c3 + 2] = nb * ha;
        } else {
          emitBuf[c3] = 0; emitBuf[c3 + 1] = 0; emitBuf[c3 + 2] = 0;
        }
      }

      // Moon
      for (let i = 0; i < moonStars.nMoon; i++) {
        const j = i * 3;
        plotPoint(moonStars.mPos[j], moonStars.mPos[j + 1] + skyShift * 0.6, moonStars.mPos[j + 2],
          moonStars.mCol[j], moonStars.mCol[j + 1], moonStars.mCol[j + 2], false);
      }

      // Scrolling snowy forest
      const fScroll = t * 0.42;
      for (let i = 0; i < forest.n; i++) {
        const j = i * 3;
        const fx = ((forest.pos[j] - fScroll + FOREST_SPAN) % WIDE_FOREST_SPAN + WIDE_FOREST_SPAN) % WIDE_FOREST_SPAN - FOREST_SPAN;
        plotPoint(fx, forest.pos[j + 1] + skyShift, forest.pos[j + 2],
          forest.col[j], forest.col[j + 1], forest.col[j + 2], false);
      }

      // Sleigh & Santa
      const skyY = 0.22 + skyShift;
      const bobY = skyY + 0.08 * Math.sin(t * 2.6);
      for (let i = 0; i < sleigh.n; i++) {
        if (sleigh.t0[i] > t) continue;
        const j = i * 3;
        const x0 = sleigh.pos[j];
        const y0 = sleigh.pos[j + 1] + bobY + sleigh.amp[i] * Math.sin(t * 4.5 - x0 * 3.0);
        plotPoint(x0 - 0.55, y0, sleigh.pos[j + 2],
          sleigh.col[j], sleigh.col[j + 1], sleigh.col[j + 2], false);
      }

      // Rudolph
      const deerBob = skyY + 0.11 * Math.sin(t * 2.6 - 0.7);
      for (let i = 0; i < deer.n; i++) {
        if (deer.t0[i] > t) continue;
        const j = i * 3;
        const x0 = deer.pos[j];
        const y0 = deer.pos[j + 1] + deerBob + deer.amp[i] * Math.sin(t * 6.0 - x0 * 4.0);
        plotPoint(x0 + 0.62, y0, deer.pos[j + 2],
          deer.col[j], deer.col[j + 1], deer.col[j + 2], false);
      }

      // Sparkles & code rain
      for (let i = 0; i < nSparks; i++) {
        const j = i * 3;
        plotPoint(sparkles[j], sparkles[j + 1], sparkles[j + 2], GOLD[0], GOLD[1], GOLD[2], false);
      }
      for (let i = 0; i < nCode; i++) {
        const j = i * 3;
        const cc = codeIsCyan[i] ? CODE_CYAN : CODE_GREEN;
        plotPoint(codeRain[j], codeRain[j + 1], codeRain[j + 2], cc[0], cc[1], cc[2], false);
      }

      // Fireworks
      if (hlEase < 0.8) {
        for (let k = 0; k < BURSTS.length; k++) {
          const [t0, center, fc] = BURSTS[k];
          const age = ((t - t0) % 5.6 + 5.6) % 5.6;
          if (age >= 0 && age <= 1.4) {
            const rad = (1.0 - Math.exp(-age * 3.2)) * 0.42;
            const fade = Math.max(0, 1.0 - age / 1.4) * (1.0 - hlEase);
            const r = fc[0] * fade, g = fc[1] * fade, b = fc[2] * fade;
            const dirs = burstDirs[k];
            const dy = skyShift - 0.15 - 0.18 * age * age;
            for (let i = 0; i < 130; i++) {
              const j = i * 3;
              plotPoint((center[0] + dirs[j] * rad) * 1.5, center[1] + dirs[j + 1] * rad + dy, center[2] + dirs[j + 2] * rad, r, g, b, false);
            }
          }
        }
      }

      // Stream gifts
      for (const g of streamGifts) {
        const cs = Math.cos(g.spin), ss = Math.sin(g.spin);
        const pts = g.tpl.pts, col = g.tpl.col;
        for (let i = 0; i < g.tpl.n; i++) {
          const j = i * 3;
          const x = pts[j], y = pts[j + 1], z = pts[j + 2];
          plotPoint(x * cs + z * ss + g.cx, y + g.cy + skyShift, -x * ss + z * cs + g.cz, col[j], col[j + 1], col[j + 2], false);
        }
      }

      // Hero glowing gifts + golden trails
      const giftScale = 1.0 + 0.68 * hlEase;
      const bright = 1.0 + 0.45 * hlEase;
      for (const g of heroGifts) {
        const cs = Math.cos(g.spin), ss = Math.sin(g.spin);
        const pts = g.tpl.pts, col = g.tpl.col;
        for (let i = 0; i < g.tpl.n; i++) {
          const j = i * 3;
          const x = pts[j] * giftScale, y = pts[j + 1] * giftScale, z = pts[j + 2] * giftScale;
          plotPoint(x * cs + z * ss + g.cx, y + g.cy, -x * ss + z * cs + g.cz,
            Math.min(255, col[j] * bright), Math.min(255, col[j + 1] * bright), Math.min(255, col[j + 2] * bright), true);
        }
        if (hlP > 0.02 || g.cy < 0.35) {
          for (let i = 0; i < 28; i++) {
            plotPoint(
              g.cx + skyRng.normal(0, 0.08 * giftScale),
              g.cy + skyRng.uniform(0.08, 0.85),
              g.cz + skyRng.normal(0, 0.08 * giftScale),
              GOLD[0], GOLD[1], GOLD[2], true
            );
          }
        }
      }

      // Background twinkling stars
      const starGlyph = hlEase > 0.35 ? G_IDX["|"] : G_IDX["."];
      for (let i = 0; i < moonStars.nStars; i++) {
        const j = i * 3;
        const px = moonStars.sPos[j], py = moonStars.sPos[j + 1], pz = moonStars.sPos[j + 2];
        const y = py * COS_TILT - pz * SIN_TILT;
        const z = py * SIN_TILT + pz * COS_TILT;
        const k = SANTA_FOCAL / Math.max(CAM_DIST - z, 0.5);
        const sx = W_SRC * 0.5 + px * k;
        const sy = ((H_SRC * 0.5 - y * k + hlEase * 300.0) % H_SRC + H_SRC) % H_SRC;
        const cx = (sx / CW) | 0;
        const cy = (sy / CH) | 0;
        if (cx >= 0 && cx < COLS && cy >= 0 && cy < ROWS) {
          const cell = cy * COLS + cx;
          if (outGid[cell] === G_IDX[" "]) {
            const tw = 0.45 + 0.45 * Math.sin(t * 3.5 + i);
            const c3 = cell * 3;
            outLit[c3] = tw * 0.85;
            outLit[c3 + 1] = tw * 0.90;
            outLit[c3 + 2] = tw;
            outGid[cell] = starGlyph;
          }
        }
      }

      // MERRY CHRISTMAS 5x5 ASCII greeting
      const greetFade = Math.max(0, 1.0 - hlEase * 1.8);
      if (t >= 1.2 && greetFade > 0.01) {
        const lines = [["MERRY", 81, 4], ["CHRISTMAS", 69, 11]];
        const charsTotal = 14;
        const nTyped = Math.min(charsTotal, Math.floor(Math.max(0, (t - 1.2) / 0.18)));
        const shimmer = (0.88 + 0.12 * Math.sin(t * 2.8)) * greetFade;
        const fr = 1.0 * shimmer, fg = 0.84 * shimmer, fb = 0.28 * shimmer;
        const sr = 0.42 * greetFade, sg = 0.08 * greetFade, sb = 0.10 * greetFade;
        let idxGlobal = 0;
        let lastPos = null;
        for (const [word, ox, oy] of lines) {
          for (let li = 0; li < word.length; li++) {
            if (idxGlobal < nTyped) {
              const lx = ox + li * 6;
              const glyph = ASCII_FONT_5X5[word[li]];
              for (let ry = 0; ry < 5; ry++) {
                for (let rx = 0; rx < 5; rx++) {
                  if (glyph[ry][rx] === "#") {
                    const gx = lx + rx, gy = oy + ry;
                    if (gy + 1 < ROWS && gx + 1 < COLS) {
                      const sc = (gy + 1) * COLS + (gx + 1);
                      outLit[sc * 3] = sr; outLit[sc * 3 + 1] = sg; outLit[sc * 3 + 2] = sb;
                      outGid[sc] = G_IDX["+"];
                    }
                    if (gy < ROWS && gx < COLS) {
                      const c = gy * COLS + gx;
                      outLit[c * 3] = fr; outLit[c * 3 + 1] = fg; outLit[c * 3 + 2] = fb;
                      outGid[c] = (rx + ry) % 2 === 0 ? G_IDX["#"] : G_IDX["*"];
                      emitBuf[c * 3] = fr * 0.9; emitBuf[c * 3 + 1] = fg * 0.9; emitBuf[c * 3 + 2] = fb * 0.9;
                    }
                  }
                }
              }
              lastPos = [lx + 6, oy];
            }
            idxGlobal++;
          }
        }
        const typingDone = 1.2 + charsTotal * 0.18;
        if (t < typingDone + 1.8 && Math.floor(t * 4.0) % 2 === 0) {
          const [cx, cy] = lastPos || [81, 4];
          for (let ry = 0; ry < 5; ry++) {
            if (cy + ry < ROWS && cx < COLS) {
              const c = (cy + ry) * COLS + cx;
              outLit[c * 3] = greetFade; outLit[c * 3 + 1] = 0.95 * greetFade; outLit[c * 3 + 2] = 0.65 * greetFade;
              outGid[c] = G_IDX["|"];
              emitBuf[c * 3] = 0.9 * greetFade; emitBuf[c * 3 + 1] = 0.8 * greetFade; emitBuf[c * 3 + 2] = 0.4 * greetFade;
            }
          }
        }
      }

      blur2d(emitBuf, bloomBuf, 4);
      const bAmt = 0.65 + 0.75 * hlEase;
      for (let i = 0; i < CELLS * 3; i++) {
        outLit[i] = clamp(outLit[i] + bloomBuf[i] * bAmt, 0, 1);
      }
    }

    return { reset, step, render };
  }

  // =========================================================================
  // COZY ROOM SCENE (Act 3) — exact port of christmas_tree.py RoomScene
  // =========================================================================
  const CX_TREE = 34.0;
  const TIERS = [[15, 31, 8.5], [27, 46, 13.8], [41, 63, 18.8], [56, 81, 23.5]];
  const LIGHT_PALETTE = [
    [1.00, 0.22, 0.22], [1.00, 0.85, 0.25], [0.25, 0.90, 0.40],
    [0.30, 0.68, 1.00], [1.00, 0.48, 0.80],
  ];
  const CLOCK_ORIGIN = [89, 70];
  const CLOCK_DIGIT_OFFSETS = [0, 4, 10, 14];
  const CLOCK_COLON_CELLS = [[71, 97], [73, 97]];
  const GIFT_TARGETS = [
    [8, 77, 17, 85, [0.78, 0.14, 0.16], [0.95, 0.80, 0.25], 0.25],
    [19, 80, 31, 88, [0.14, 0.24, 0.58], [0.92, 0.92, 0.96], 0.55],
    [32, 82, 41, 89, [0.16, 0.56, 0.24], [0.88, 0.18, 0.18], 0.85],
    [42, 80, 53, 88, [0.86, 0.64, 0.16], [0.82, 0.14, 0.16], 1.15],
    [54, 77, 63, 85, [0.54, 0.22, 0.64], [0.95, 0.80, 0.25], 1.45],
  ];

  function segDist(x, y, x0, y0, x1, y1) {
    const dx = x1 - x0, dy = y1 - y0;
    const l2 = dx * dx + dy * dy + 1e-6;
    const t = clamp(((x - x0) * dx + (y - y0) * dy) / l2, 0, 1);
    return Math.hypot(x - (x0 + t * dx), y - (y0 + t * dy));
  }

  function createRoomScene() {
    const rng = createRng(77);
    const baseCol = new Float32Array(CELLS * 3);
    const baseGid = new Int32Array(CELLS);
    const baseEmit = new Float32Array(CELLS * 3);
    baseGid.fill(G_IDX[" "]);

    function setCell(x, y, c, ch, e) {
      if (x < 0 || x >= COLS || y < 0 || y >= ROWS) return;
      const idx = y * COLS + x;
      const j = idx * 3;
      baseCol[j] = c[0]; baseCol[j + 1] = c[1]; baseCol[j + 2] = c[2];
      if (ch !== null && ch !== undefined) baseGid[idx] = typeof ch === "string" ? G_IDX[ch] : ch;
      if (e) { baseEmit[j] = e[0]; baseEmit[j + 1] = e[1]; baseEmit[j + 2] = e[2]; }
    }

    function fillRect(x0, y0, x1, y1, c, ch, e) {
      for (let y = Math.max(0, y0); y <= Math.min(ROWS - 1, y1); y++) {
        for (let x = Math.max(0, x0); x <= Math.min(COLS - 1, x1); x++) {
          setCell(x, y, c, ch, e);
        }
      }
    }

    const winFrame = new Uint8Array(CELLS);
    const winStars = [];
    const fireboxCells = [];
    const tvCells = [];
    const starCells = [];
    const treeMask = new Uint8Array(CELLS);
    const garlandMask = new Uint8Array(CELLS);

    // 1) Wall & Floor
    for (let y = 0; y < ROWS; y++) {
      for (let x = 0; x < COLS; x++) {
        const h = HASH[y * COLS + x];
        if (y < 81) {
          const plank = x % 8 === 0 ? 1 : 0;
          const sh = 0.85 + 0.15 * h - 0.25 * plank;
          setCell(x, y, [0.19 * sh, 0.12 * sh, 0.08 * sh], plank ? "|" : h > 0.65 ? ":" : ".");
        } else {
          const plankH = y % 4 === 0 ? 1 : 0;
          const joint = (x + Math.floor(y / 4) * 13) % 28 === 0 ? 1 : 0;
          const sh = 0.85 + 0.2 * h - 0.28 * Math.max(plankH, joint);
          setCell(x, y, [0.22 * sh, 0.13 * sh, 0.07 * sh], plankH ? "-" : h > 0.5 ? "=" : ".");
        }
      }
    }
    fillRect(0, 79, COLS - 1, 80, [0.23, 0.14, 0.09], "-");

    // 2) Window
    for (let y = 10; y <= 48; y++) {
      const grad = clamp((y - 10) / 38, 0, 1);
      for (let x = 77; x <= 117; x++) {
        const idx = y * COLS + x;
        const h = HASH[idx];
        setCell(x, y, [0.04 + 0.06 * grad, 0.07 + 0.10 * grad, 0.18 + 0.18 * grad], ".");
        if (y < 34 && h > 0.962) {
          winStars.push([y, x]);
          setCell(x, y, [0.85, 0.90, 1.0], "*", [0.35, 0.40, 0.60]);
        }
        if (((x - 108.5) / 3.6) ** 2 + ((y - 17.5) / 2.8) ** 2 <= 1.0) {
          setCell(x, y, [1.0, 0.98, 0.85], "@", [0.85, 0.85, 0.70]);
        }
        if (y >= 40.5 + 2.0 * Math.sin((x - 77) * 0.20)) {
          setCell(x, y, [0.72, 0.80, 0.96], "#", [0.12, 0.16, 0.25]);
        }
        for (const [px, py, pw] of [[97, 42, 2.8], [103, 41, 3.4], [112, 40, 3.2]]) {
          if (y >= py - 6 && y <= py && Math.abs(x - px) <= ((y - (py - 6)) * pw) / 6.0) {
            setCell(x, y, [0.08, 0.14, 0.22], "^");
          }
        }
        if (x >= 81 && x <= 89 && y >= 37 && y <= 42) setCell(x, y, [0.28, 0.20, 0.18], "#");
        if (y >= 33 && y <= 37 && Math.abs(x - 85.0) <= (y - 32.5) * 1.2) {
          setCell(x, y, [0.88, 0.92, 1.0], "^", [0.1, 0.12, 0.2]);
        }
      }
    }
    fillRect(84, 39, 86, 40, [1.0, 0.82, 0.35], "#", [0.95, 0.72, 0.20]);

    for (let y = 9; y <= 49; y++) {
      for (let x = 76; x <= 118; x++) {
        const inBox = x >= 77 && x <= 117 && y >= 10 && y <= 48;
        if (!inBox || x === 97 || y === 29) {
          winFrame[y * COLS + x] = 1;
          setCell(x, y, [0.34, 0.21, 0.12], "#");
        }
      }
    }
    fillRect(73, 49, 121, 50, [0.38, 0.24, 0.14], "=");
    for (const [cx0, cx1] of [[70, 78], [116, 124]]) {
      for (let y = 8; y <= 50; y++) {
        for (let x = cx0; x <= cx1; x++) {
          const fold = 0.65 + 0.35 * Math.sin((x - cx0) * 1.5);
          setCell(x, y, [0.62 * fold, 0.08 * fold, 0.10 * fold], fold > 0.72 ? "#" : "|");
        }
      }
    }
    fillRect(69, 7, 125, 7, [0.55, 0.40, 0.22], "-");

    // 3) TV & clock cabinet
    for (let y = 41; y <= 55; y++) {
      for (let x = 85; x <= 109; x++) {
        if (segDist(x, y, 96, 54, 86, 42) <= 0.55 || segDist(x, y, 98, 54, 108, 42) <= 0.55) {
          setCell(x, y, [0.45, 0.47, 0.52], "|");
        }
      }
    }
    setCell(86, 42, [0.85, 0.88, 0.92], "*");
    setCell(108, 42, [0.85, 0.88, 0.92], "*");
    fillRect(93, 53, 101, 54, [0.28, 0.25, 0.25], "=");
    fillRect(81, 54, 114, 68, [0.42, 0.30, 0.20], "#");
    fillRect(82, 55, 113, 67, [0.56, 0.44, 0.32], "#");
    for (let y = 56; y <= 62; y += 2) fillRect(108, y, 112, y, [0.20, 0.16, 0.14], "=");
    fillRect(108, 64, 109, 64, [0.75, 0.72, 0.65], "0");
    fillRect(111, 64, 112, 64, [0.75, 0.72, 0.65], "0");
    for (let y = 56; y <= 66; y++) {
      for (let x = 83; x <= 106; x++) tvCells.push([y, x]);
    }
    fillRect(78, 69, 117, 81, [0.22, 0.14, 0.09], "#");
    fillRect(87, 69, 108, 75, [0.07, 0.06, 0.06], " ");
    fillRect(80, 76, 115, 79, [0.09, 0.06, 0.05], ".");
    const tapeCols = [
      [0.75, 0.22, 0.22], [0.25, 0.55, 0.78], [0.85, 0.68, 0.22],
      [0.28, 0.68, 0.35], [0.65, 0.32, 0.72], [0.85, 0.42, 0.20],
      [0.30, 0.72, 0.68], [0.78, 0.26, 0.48], [0.82, 0.80, 0.35],
    ];
    for (let i = 0; i < tapeCols.length; i++) {
      const tx = 81 + i * 3 + Math.floor(i / 3);
      fillRect(tx, 76, tx + 1, 79, tapeCols[i], "|");
    }
    fillRect(79, 81, 82, 83, [0.18, 0.11, 0.07], "#");
    fillRect(113, 81, 116, 83, [0.18, 0.11, 0.07], "#");

    // 4) Fireplace & wreath
    for (let y = 20; y <= 44; y++) {
      for (let x = 145; x <= 171; x++) {
        const dOut = ((x - 158) / 11.5) ** 2 + ((y - 30) / 8.5) ** 2;
        const dIn = ((x - 158) / 6.2) ** 2 + ((y - 30) / 4.4) ** 2;
        if (dOut <= 1.0 && dIn > 1.0) {
          const h = HASH[y * COLS + x];
          const ws = 0.65 + 0.35 * h;
          setCell(x, y, [0.08 * ws, 0.42 * ws, 0.14 * ws], h > 0.5 ? "*" : "#");
          if (h > 0.91) setCell(x, y, [0.90, 0.15, 0.15], "0", [0.25, 0.04, 0.04]);
        }
        const inBow = ((x - 158) / 3.6) ** 2 + ((y - 38) / 1.8) ** 2 <= 1.0 ||
          segDist(x, y, 158, 38, 154, 42) <= 0.75 || segDist(x, y, 158, 38, 162, 42) <= 0.75;
        if (inBow) setCell(x, y, [0.85, 0.12, 0.14], "#");
      }
    }
    for (const cx of [139, 177]) {
      fillRect(cx - 1, 45, cx + 1, 49, [0.92, 0.88, 0.76], "#");
      fillRect(cx - 1, 49, cx + 1, 50, [0.65, 0.50, 0.22], "=");
    }
    for (let y = 54; y <= 83; y++) {
      const rowI = Math.floor((y - 54) / 3);
      for (let x = 133; x <= 183; x++) {
        const mortar = (y - 54) % 3 === 0 || (x + rowI * 4) % 8 === 0;
        const bs = 0.75 + 0.25 * HASH[y * COLS + x];
        setCell(x, y, mortar ? [0.22, 0.16, 0.14] : [0.48 * bs, 0.20 * bs, 0.14 * bs], mortar ? "." : "#");
      }
    }
    for (let y = 58; y <= 82; y++) {
      for (let x = 144; x <= 172; x++) {
        if ((y >= 64 && y <= 82) || ((x - 158) / 14.0) ** 2 + ((y - 64) / 5.5) ** 2 <= 1.0) {
          fireboxCells.push([y, x]);
          setCell(x, y, [0.04, 0.02, 0.02], " ");
        }
      }
    }
    fillRect(147, 79, 169, 81, [0.24, 0.10, 0.05], "=", [0.35, 0.10, 0.02]);
    fillRect(130, 51, 186, 53, [0.36, 0.21, 0.12], "#");
    fillRect(130, 83, 186, 85, [0.34, 0.23, 0.18], "=");
    fillRect(178, 80, 180, 82, [0.85, 0.18, 0.18], "#");
    for (let x = 134; x <= 182; x++) {
      const gy = 54.0 + 1.4 * Math.abs(Math.sin((x - 133) * 0.26));
      for (let y = 54; y <= Math.floor(gy + 1.1); y++) {
        setCell(x, y, [0.10, 0.44, 0.16], "*");
      }
    }
    for (const [sx, sc] of [[144, [0.85, 0.15, 0.16]], [158, [0.15, 0.56, 0.22]], [172, [0.85, 0.15, 0.16]]]) {
      fillRect(sx - 2, 55, sx + 2, 56, [0.94, 0.94, 0.92], "#");
      fillRect(sx - 2, 57, sx + 1, 61, sc, "#");
      fillRect(sx - 2, 60, sx + 3, 62, sc, "#");
    }

    // 5) Christmas Tree
    fillRect(31, 79, 37, 84, [0.30, 0.18, 0.10], "#");
    for (let y = 81; y <= 89; y++) {
      for (let x = 10; x <= 58; x++) {
        if (((x - CX_TREE) / 22.5) ** 2 + ((y - 85) / 3.6) ** 2 <= 1.0) setCell(x, y, [0.86, 0.84, 0.80], "*");
        if (((x - CX_TREE) / 20.0) ** 2 + ((y - 84.5) / 2.7) ** 2 <= 1.0) setCell(x, y, [0.62, 0.10, 0.12], ".");
      }
    }
    for (const [top, bot, hw] of TIERS) {
      for (let y = top; y <= bot; y++) {
        const f = (y - top) / Math.max(1, bot - top);
        const step = ((y - top) % 4) / 3.0;
        for (let x = 0; x < COLS; x++) {
          const h = HASH[y * COLS + x];
          const half = hw * (0.32 + 0.68 * f) * (0.82 + 0.18 * step) + 1.2 * (h - 0.5);
          if (Math.abs(x - CX_TREE) <= half) {
            treeMask[y * COLS + x] = 1;
            const sh = 0.55 + 0.45 * h + 0.15 * (1.0 - Math.abs(x - CX_TREE) / (hw + 1.0));
            setCell(x, y, [0.05 * sh, 0.34 * sh, 0.11 * sh], h > 0.65 ? "*" : h > 0.3 ? "#" : "^");
          }
        }
      }
    }
    const cand = [];
    for (let y = 0; y < ROWS; y++) {
      for (let x = 0; x < COLS; x++) {
        const idx = y * COLS + x;
        if (!treeMask[idx]) continue;
        let onG = false;
        for (const [top, bot] of TIERS) {
          const gy = top + (bot - top) * 0.58 + 2.3 * Math.sin((x - CX_TREE) * 0.22 + top);
          if (Math.abs(y - gy) <= 0.65) { onG = true; break; }
        }
        if (onG) {
          garlandMask[idx] = 1;
          setCell(x, y, [0.95, 0.82, 0.38], "0", [0.35, 0.26, 0.08]);
        } else if (y > 17) {
          cand.push([y, x]);
        }
      }
    }
    // Fisher-Yates pick 108 lights
    for (let i = cand.length - 1; i > 0; i--) {
      const j = Math.floor(rng.random() * (i + 1));
      const tmp = cand[i]; cand[i] = cand[j]; cand[j] = tmp;
    }
    const treeLights = cand.slice(0, Math.min(108, cand.length));

    for (let y = 7; y <= 16; y++) {
      for (let x = 28; x <= 40; x++) {
        if (((x - CX_TREE) / 2.6) ** 2 + ((y - 11.5) / 2.1) ** 2 <= 1.0 ||
            segDist(x, y, CX_TREE, 7.5, CX_TREE, 15.5) <= 0.75 ||
            segDist(x, y, CX_TREE - 5.0, 11.5, CX_TREE + 5.0, 11.5) <= 0.75) {
          starCells.push([y, x]);
          setCell(x, y, [1.0, 0.92, 0.30], "*", [1.2, 1.0, 0.25]);
        }
      }
    }

    // 6) Rug & Cat base
    for (let y = 84; y <= 100; y++) {
      for (let x = 74; x <= 154; x++) {
        const d = ((x - 114) / 39.0) ** 2 + ((y - 92.5) / 7.2) ** 2;
        if (d <= 0.34) setCell(x, y, [0.10, 0.16, 0.30], "#");
        else if (d <= 0.58) setCell(x, y, [0.76, 0.68, 0.54], "~");
        else if (d <= 1.0) {
          setCell(x, y, [0.54, 0.11, 0.12], "#");
          if ((x + y * 2) % 8 === 0) setCell(x, y, [0.88, 0.78, 0.56], "0");
        }
      }
    }
    for (let y = 80; y <= 90; y++) {
      for (let x = 123; x <= 150; x++) {
        if (((x - 137.5) / 11.0) ** 2 + ((y - 88.8) / 0.8) ** 2 <= 1.0) setCell(x, y, [0.12, 0.05, 0.03], "-");
        const inCat = ((x - 137.5) / 10.5) ** 2 + ((y - 86.0) / 2.8) ** 2 <= 1.0 ||
          ((x - 128.0) / 3.8) ** 2 + ((y - 83.8) / 2.2) ** 2 <= 1.0 ||
          (y >= 81 && y <= 82 && ((x >= 125 && x <= 126) || (x >= 129 && x <= 130)));
        if (inCat) {
          setCell(x, y, [0.86, 0.44, 0.14], "#");
          if (x % 3 === 0 && x > 130) setCell(x, y, [0.48, 0.20, 0.05], "=");
        }
      }
    }

    // 7) Ceiling string lights
    const stringBulbs = [];
    for (let x = 0; x < COLS; x++) {
      const wy = 2.0 + 2.0 * Math.abs(Math.sin(x * 0.13));
      for (let y = 0; y <= 6; y++) {
        if (Math.abs(y - wy) <= 0.4) setCell(x, y, [0.10, 0.30, 0.12], "-");
      }
    }
    for (let x = 3; x < COLS - 2; x += 6) {
      stringBulbs.push([Math.round(2.0 + 2.0 * Math.abs(Math.sin(x * 0.13))) + 1, x]);
    }

    // Dynamic state
    const nSnow = 105;
    const snowX = new Float32Array(nSnow);
    const snowY = new Float32Array(nSnow);
    const snowV = new Float32Array(nSnow);
    const snowPh = new Float32Array(nSnow);
    for (let i = 0; i < nSnow; i++) {
      snowX[i] = rng.uniform(77, 117);
      snowY[i] = rng.uniform(10, 48);
      snowV[i] = rng.uniform(4.2, 9.8);
      snowPh[i] = rng.uniform(0, 6.28);
    }
    let embers = [];
    let landSparks = [];
    let landedFlags = GIFT_TARGETS.map(() => false);

    function resetGifts() {
      landSparks = [];
      landedFlags = GIFT_TARGETS.map(() => false);
    }

    function step(dt, t, roomT) {
      for (let i = 0; i < nSnow; i++) {
        snowY[i] += snowV[i] * dt;
        snowX[i] += Math.sin(t * 1.4 + snowPh[i]) * 2.2 * dt;
        if (snowY[i] > 48.0) {
          snowY[i] = 10.0;
          snowX[i] = rng.uniform(77, 117);
        }
      }
      if (rng.random() < 0.38) {
        embers.push([rng.uniform(148, 168), 78.0, rng.uniform(-2.0, 2.0), rng.uniform(-10, -5), rng.uniform(0.6, 1.4)]);
      }
      for (let i = embers.length - 1; i >= 0; i--) {
        const e = embers[i];
        e[0] += e[2] * dt + Math.sin(t * 7 + e[1]) * 1.2 * dt;
        e[1] += e[3] * dt;
        e[4] -= dt;
        if (e[4] <= 0 || e[1] < 61) embers.splice(i, 1);
      }
      for (let i = landSparks.length - 1; i >= 0; i--) {
        const s = landSparks[i];
        s[0] += s[2] * dt;
        s[1] += s[3] * dt;
        s[3] += 14.0 * dt;
        s[4] -= dt;
        if (s[4] <= 0) landSparks.splice(i, 1);
      }
      if (roomT >= 0) {
        for (let idx = 0; idx < GIFT_TARGETS.length; idx++) {
          const [x0, y0, x1, , , , delay] = GIFT_TARGETS[idx];
          if (!landedFlags[idx] && roomT >= delay + 1.35) {
            landedFlags[idx] = true;
            const cx = (x0 + x1) * 0.5;
            for (let k = 0; k < 18; k++) {
              landSparks.push([cx + rng.uniform(-3.5, 3.5), y0, rng.uniform(-10, 10), rng.uniform(-14, -4), rng.uniform(0.5, 1.1)]);
            }
          }
        }
      }
    }

    const bloomTight = new Float32Array(CELLS * 3);
    const bloomWide = new Float32Array(CELLS * 3);
    const vig = new Float32Array(CELLS);
    for (let y = 0; y < ROWS; y++) {
      for (let x = 0; x < COLS; x++) {
        const vx = (x - COLS * 0.5) / (COLS * 0.55);
        const vy = (y - ROWS * 0.5) / (ROWS * 0.58);
        vig[y * COLS + x] = clamp(1.08 - 0.26 * (vx * vx + vy * vy), 0.55, 1.0);
      }
    }

    function render(t, roomT, outLit, outGid, emitBuf) {
      outLit.set(baseCol);
      outGid.set(baseGid);
      emitBuf.set(baseEmit);

      // 1) Window snow
      for (let i = 0; i < nSnow; i++) {
        const sx = Math.round(snowX[i]), sy = Math.round(snowY[i]);
        if (sx >= 77 && sx <= 117 && sy >= 10 && sy <= 48 && !winFrame[sy * COLS + sx]) {
          const c = sy * COLS + sx;
          outLit[c * 3] = 0.92; outLit[c * 3 + 1] = 0.96; outLit[c * 3 + 2] = 1.0;
          outGid[c] = G_IDX["*"];
          emitBuf[c * 3] = 0.28; emitBuf[c * 3 + 1] = 0.34; emitBuf[c * 3 + 2] = 0.45;
        }
      }
      for (let i = 0; i < winStars.length; i++) {
        const [sy0, sx0] = winStars[i];
        const tw = 0.55 + 0.45 * Math.sin(t * 2.5 + i * 1.7);
        const j = (sy0 * COLS + sx0) * 3;
        outLit[j] = 0.85 * tw; outLit[j + 1] = 0.90 * tw; outLit[j + 2] = tw;
      }

      // 2) Tree & string lights
      for (let i = 0; i < treeLights.length; i++) {
        const [ly, lx] = treeLights[i];
        const br = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(t * 3.6 + i * 1.37));
        const lc = LIGHT_PALETTE[i % LIGHT_PALETTE.length];
        const c = ly * COLS + lx, j = c * 3;
        outLit[j] = lc[0] * br; outLit[j + 1] = lc[1] * br; outLit[j + 2] = lc[2] * br;
        outGid[c] = br > 0.7 ? G_IDX["*"] : G_IDX["0"];
        emitBuf[j] = lc[0] * br * 0.95; emitBuf[j + 1] = lc[1] * br * 0.95; emitBuf[j + 2] = lc[2] * br * 0.95;
      }
      for (let i = 0; i < stringBulbs.length; i++) {
        const [by, bx] = stringBulbs[i];
        if (by >= 0 && by < ROWS && bx >= 0 && bx < COLS) {
          const br = 0.5 + 0.5 * Math.sin(t * 3.0 + i * 1.1);
          const lc = LIGHT_PALETTE[i % LIGHT_PALETTE.length];
          const c = by * COLS + bx, j = c * 3;
          outLit[j] = lc[0] * br; outLit[j + 1] = lc[1] * br; outLit[j + 2] = lc[2] * br;
          outGid[c] = G_IDX["0"];
          emitBuf[j] = lc[0] * br * 0.85; emitBuf[j + 1] = lc[1] * br * 0.85; emitBuf[j + 2] = lc[2] * br * 0.85;
        }
      }
      const spulse = 0.9 + 0.2 * Math.sin(t * 3.0);
      for (const [sy, sx] of starCells) {
        const j = (sy * COLS + sx) * 3;
        emitBuf[j] = 1.15 * spulse; emitBuf[j + 1] = 0.95 * spulse; emitBuf[j + 2] = 0.25 * spulse;
      }

      // 3) Candles
      [139, 177].forEach((cx, i) => {
        const fl = 0.8 + 0.25 * Math.sin(t * 11.0 + i * 2.4);
        for (let y = 43; y <= 44; y++) {
          const c = y * COLS + cx, j = c * 3;
          outLit[j] = 1.0; outLit[j + 1] = 0.88 * fl; outLit[j + 2] = 0.35 * fl;
          outGid[c] = y === 43 ? G_IDX["^"] : G_IDX["*"];
          emitBuf[j] = 1.3 * fl; emitBuf[j + 1] = 0.85 * fl; emitBuf[j + 2] = 0.20 * fl;
        }
      });

      // 4) Fireplace flames & embers
      const flameLvl = 0.82 + 0.14 * Math.sin(t * 6.3) + 0.08 * Math.cos(t * 11.1);
      for (const [fy, fx] of fireboxCells) {
        const dxF = (fx - 158.0) / 12.5;
        const dyF = clamp((81.0 - fy) / 17.0, 0, 1.5);
        const n1 = Math.sin(fx * 0.60 + t * 7.5) * 0.25 + Math.cos(fy * 0.55 + t * 10.2) * 0.25;
        const heat = 1.12 - (dxF * dxF * 1.15 + dyF * (0.95 / flameLvl)) + n1 * 0.45;
        if (heat > 0.18) {
          const hval = Math.min(1.3, heat);
          const rf = clamp(hval * 1.4, 0, 1);
          const gf = clamp((hval - 0.25) * 1.15, 0, 1);
          const bf = clamp((hval - 0.72) * 1.2, 0, 1);
          const c = fy * COLS + fx, j = c * 3;
          outLit[j] = rf; outLit[j + 1] = gf; outLit[j + 2] = bf;
          outGid[c] = hval > 0.75 ? G_IDX["@"] : hval > 0.45 ? G_IDX["#"] : G_IDX["^"];
          emitBuf[j] = rf * 1.35; emitBuf[j + 1] = gf * 1.1; emitBuf[j + 2] = bf * 0.6;
        }
      }
      for (const e of embers) {
        const ix = Math.round(e[0]), iy = Math.round(e[1]);
        if (iy >= 61 && iy <= 81 && ix >= 144 && ix <= 172) {
          const br = Math.min(1.0, e[4] * 1.2);
          const c = iy * COLS + ix, j = c * 3;
          outLit[j] = br; outLit[j + 1] = 0.75 * br; outLit[j + 2] = 0.25 * br;
          outGid[c] = G_IDX["*"];
          emitBuf[j] = 1.2 * br; emitBuf[j + 1] = 0.6 * br; emitBuf[j + 2] = 0.1 * br;
        }
      }

      // 5) Retro TV screen
      const flick = 0.94 + 0.06 * Math.sin(t * 14.0);
      for (const [ty, tx] of tvCells) {
        const scan = (ty - 56) % 3 === 0;
        const core = Math.abs(tx - 94.5) / 11.5 < 0.22 && Math.abs(ty - 61.0) / 5.0 < 0.30;
        const cr = (core ? 1.0 : scan ? 0.96 : 0.85) * flick;
        const cg = (core ? 0.96 : scan ? 0.48 : 0.16) * flick;
        const cb = (core ? 0.78 : scan ? 0.12 : 0.12) * flick;
        const c = ty * COLS + tx, j = c * 3;
        outLit[j] = cr; outLit[j + 1] = cg; outLit[j + 2] = cb;
        outGid[c] = core ? G_IDX["@"] : scan ? G_IDX["="] : G_IDX["-"];
        emitBuf[j] = cr * 0.95; emitBuf[j + 1] = cg * 0.95; emitBuf[j + 2] = cb * 0.95;
      }
      {
        const c = 66 * COLS + 110, j = c * 3;
        outLit[j] = 0.2; outLit[j + 1] = 0.95; outLit[j + 2] = 0.3;
        outGid[c] = G_IDX["0"];
        emitBuf[j] = 0.2; emitBuf[j + 1] = 0.9; emitBuf[j + 2] = 0.2;
      }

      // 6) Realtime WIB (UTC+7) digital clock
      const nowMs = Date.now() + 7 * 3600 * 1000;
      const wib = new Date(nowMs);
      const hh = String(wib.getUTCHours()).padStart(2, "0");
      const mm = String(wib.getUTCMinutes()).padStart(2, "0");
      const hhmm = hh + mm;
      const [ox, oy] = CLOCK_ORIGIN;
      for (let i = 0; i < 4; i++) {
        const dx = CLOCK_DIGIT_OFFSETS[i];
        for (const [ry, rx] of DIGIT_CELLS[hhmm[i]]) {
          const c = (oy + ry) * COLS + (ox + dx + rx), j = c * 3;
          outLit[j] = 1.0; outLit[j + 1] = 0.28; outLit[j + 2] = 0.18;
          outGid[c] = G_IDX["#"];
          emitBuf[j] = 0.95; emitBuf[j + 1] = 0.22; emitBuf[j + 2] = 0.12;
        }
      }
      const colonBr = wib.getUTCMilliseconds() < 500 ? 1.0 : 0.14;
      for (const [cy, cx] of CLOCK_COLON_CELLS) {
        const c = cy * COLS + cx, j = c * 3;
        outLit[j] = colonBr; outLit[j + 1] = 0.28 * colonBr; outLit[j + 2] = 0.18 * colonBr;
        outGid[c] = G_IDX["#"];
        emitBuf[j] = 0.95 * colonBr; emitBuf[j + 1] = 0.22 * colonBr; emitBuf[j + 2] = 0.12 * colonBr;
      }

      // 7) Cat eyes & wagging tail
      const blink = t % 4.5 > 4.25;
      const eyeCh = blink ? G_IDX["-"] : G_IDX["0"];
      const eyeC = blink ? [0.15, 0.06, 0.02] : [0.95, 0.85, 0.25];
      for (const ex of [126, 129]) {
        const c = 84 * COLS + ex, j = c * 3;
        outLit[j] = eyeC[0]; outLit[j + 1] = eyeC[1]; outLit[j + 2] = eyeC[2];
        outGid[c] = eyeCh;
      }
      const swayX = 1.9 * Math.sin(t * 2.2), swayY = 1.6 * Math.cos(t * 2.2);
      const midX = 149.2 + 0.4 * swayX, midY = 86.5 + 0.4 * swayY;
      const tipX = 151.0 + swayX, tipY = 84.0 + swayY;
      for (let y = 80; y <= 90; y++) {
        for (let x = 145; x <= 156; x++) {
          if (segDist(x, y, 147.0, 86.5, midX, midY) <= 0.72 || segDist(x, y, midX, midY, tipX, tipY) <= 0.68) {
            const c = y * COLS + x, j = c * 3;
            outLit[j] = 0.86; outLit[j + 1] = 0.44; outLit[j + 2] = 0.14;
            outGid[c] = G_IDX["#"];
          }
          if (((x - tipX) / 0.85) ** 2 + ((y - tipY) / 0.85) ** 2 <= 1.0) {
            const c = y * COLS + x, j = c * 3;
            outLit[j] = 0.52; outLit[j + 1] = 0.22; outLit[j + 2] = 0.06;
            outGid[c] = G_IDX["*"];
          }
        }
      }

      // 8) Falling & landed gifts under the tree
      for (const [x0, y0, x1, y1, bcol, rcol, delay] of GIFT_TARGETS) {
        const fallT = roomT - delay;
        if (fallT < 0) continue;
        const dur = 1.35;
        const p = Math.min(1.0, fallT / dur);
        let dy, hlGlow;
        if (p < 1.0) {
          dy = -(1.0 - p * p) * 86.0;
          hlGlow = 1.25;
        } else {
          const after = fallT - dur;
          const bounce = after < 0.8 ? Math.exp(-after * 5.0) * Math.abs(Math.sin(after * 12.0)) * 2.2 : 0;
          dy = -bounce;
          hlGlow = 0.20 + 0.85 * Math.max(0, 1.0 - after / 1.4);
        }
        const iy0 = y0 + dy, iy1 = y1 + dy;
        const mx = Math.floor((x0 + x1) / 2), my = (iy0 + iy1) * 0.5;
        for (let y = Math.max(0, Math.ceil(iy0)); y <= Math.min(ROWS - 1, Math.floor(iy1)); y++) {
          for (let x = x0; x <= x1; x++) {
            const isRib = x === mx || Math.abs(y - my) <= 0.5;
            const c = y * COLS + x, j = c * 3;
            if (isRib) {
              outLit[j] = rcol[0]; outLit[j + 1] = rcol[1]; outLit[j + 2] = rcol[2];
              outGid[c] = G_IDX["+"];
              emitBuf[j] = rcol[0] * hlGlow; emitBuf[j + 1] = rcol[1] * hlGlow; emitBuf[j + 2] = rcol[2] * hlGlow;
            } else {
              outLit[j] = bcol[0]; outLit[j + 1] = bcol[1]; outLit[j + 2] = bcol[2];
              outGid[c] = G_IDX["#"];
              emitBuf[j] = bcol[0] * hlGlow * 0.75; emitBuf[j + 1] = bcol[1] * hlGlow * 0.75; emitBuf[j + 2] = bcol[2] * hlGlow * 0.75;
            }
          }
        }
        const by = Math.round(iy0 - 1);
        if (by >= 0 && by < ROWS) {
          for (let x = mx - 1; x <= mx + 1; x++) {
            if (x >= 0 && x < COLS) {
              const c = by * COLS + x, j = c * 3;
              outLit[j] = rcol[0]; outLit[j + 1] = rcol[1]; outLit[j + 2] = rcol[2];
              outGid[c] = G_IDX["*"];
              emitBuf[j] = rcol[0] * hlGlow; emitBuf[j + 1] = rcol[1] * hlGlow; emitBuf[j + 2] = rcol[2] * hlGlow;
            }
          }
        }
        if (p < 1.0) {
          for (let k = 1; k < 9; k++) {
            const ty = Math.round(iy0 - k * 2.2);
            const tx = Math.round(mx + Math.sin(t * 9 + k) * 1.5);
            if (ty >= 0 && ty < ROWS && tx >= 0 && tx < COLS) {
              const br = 1.0 - k / 9.0;
              const c = ty * COLS + tx, j = c * 3;
              outLit[j] = br; outLit[j + 1] = 0.86 * br; outLit[j + 2] = 0.30 * br;
              outGid[c] = G_IDX["*"];
              emitBuf[j] = 1.2 * br; emitBuf[j + 1] = 0.95 * br; emitBuf[j + 2] = 0.25 * br;
            }
          }
        }
      }

      for (const s of landSparks) {
        const ix = Math.round(s[0]), iy = Math.round(s[1]);
        if (iy >= 0 && iy < ROWS && ix >= 0 && ix < COLS) {
          const br = Math.min(1.0, s[4] * 1.2);
          const c = iy * COLS + ix, j = c * 3;
          outLit[j] = br; outLit[j + 1] = 0.90 * br; outLit[j + 2] = 0.35 * br;
          outGid[c] = G_IDX["*"];
          emitBuf[j] = 1.3 * br; emitBuf[j + 1] = 1.0 * br; emitBuf[j + 2] = 0.3 * br;
        }
      }

      // Bloom + vignette
      blur2d(emitBuf, bloomTight, 2);
      blur2d(bloomTight, bloomWide, 6);
      for (let i = 0; i < CELLS; i++) {
        const j = i * 3;
        const v = vig[i];
        outLit[j] = clamp((outLit[j] * (0.85 + 0.55 * bloomWide[j]) + bloomTight[j] * 0.42 + bloomWide[j] * 0.22) * v, 0, 1);
        outLit[j + 1] = clamp((outLit[j + 1] * (0.85 + 0.55 * bloomWide[j + 1]) + bloomTight[j + 1] * 0.42 + bloomWide[j + 1] * 0.22) * v, 0, 1);
        outLit[j + 2] = clamp((outLit[j + 2] * (0.85 + 0.55 * bloomWide[j + 2]) + bloomTight[j + 2] * 0.42 + bloomWide[j + 2] * 0.22) * v, 0, 1);
      }
    }

    return { resetGifts, step, render };
  }

  function createChristmasShow() {
    const sky = createSkyAct();
    const room = createRoomScene();

    const litSky = new Float32Array(CELLS * 3);
    const gidSky = new Int32Array(CELLS);
    const litRoom = new Float32Array(CELLS * 3);
    const gidRoom = new Int32Array(CELLS);
    const emitBuf = new Float32Array(CELLS * 3);
    const litOut = new Float32Array(CELLS * 3);
    const gidOut = new Int32Array(CELLS);

    let t = 0.0;

    function reset() {
      t = 0.0;
      sky.reset();
      room.resetGifts();
    }

    function stepAndBlit(dt, imgData) {
      t += dt;
      const roomT = t - FADE_START;

      if (t <= ACT2_END) {
        sky.step(dt, t);
        sky.render(t, litSky, gidSky, emitBuf);
      }
      if (t >= FADE_START) {
        room.step(dt, t, roomT);
        room.render(t, roomT, litRoom, gidRoom, emitBuf);
      }

      let lit, gid;
      if (t < FADE_START) {
        lit = litSky; gid = gidSky;
      } else if (t <= ACT2_END) {
        let a = (t - FADE_START) / (ACT2_END - FADE_START);
        a = a * a * (3.0 - 2.0 * a);
        const ia = 1.0 - a;
        for (let i = 0; i < CELLS * 3; i++) litOut[i] = litSky[i] * ia + litRoom[i] * a;
        lit = litOut;
        gid = a > 0.5 ? gidRoom : gidSky;
      } else {
        lit = litRoom; gid = gidRoom;
      }

      const fadeIn = t < 0.5 ? t / 0.5 : 1.0;
      const out = imgData.data;
      const rowStride = W_SRC * 4;
      for (let cy = 0; cy < ROWS; cy++) {
        const baseY = cy * CH;
        for (let cx = 0; cx < COLS; cx++) {
          const ci = cy * COLS + cx;
          const j = ci * 3;
          const r = (clamp(lit[j] * fadeIn, 0, 1) * 255) | 0;
          const g = (clamp(lit[j + 1] * fadeIn, 0, 1) * 255) | 0;
          const b = (clamp(lit[j + 2] * fadeIn, 0, 1) * 255) | 0;
          const hr = r >> 1, hg = g >> 1, hb = b >> 1;
          const gBase = gid[ci] * 25;
          const baseX = cx * CW * 4;
          for (let gy = 0; gy < CH; gy++) {
            let p = (baseY + gy) * rowStride + baseX;
            const gRow = gBase + gy * CW;
            for (let gx = 0; gx < CW; gx++) {
              if (GL[gRow + gx]) {
                out[p] = r; out[p + 1] = g; out[p + 2] = b;
              } else {
                out[p] = hr; out[p + 1] = hg; out[p + 2] = hb;
              }
              out[p + 3] = 255;
              p += 4;
            }
          }
        }
      }
      return t;
    }

    return {
      width: W_SRC,
      height: H_SRC,
      reset,
      stepAndBlit,
    };
  }

  global.createChristmasShow = createChristmasShow;
})(window);
