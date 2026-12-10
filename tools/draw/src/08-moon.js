/* ---------- Full moon: a low moon just risen in the east ----------
   Shadows run long to the west (TOD.moon sets the sun vector). On top of the usual night pass:
   silver ambient light outdoors, plain night indoors and on floors closed to the sky, darker water
   with moon glints that stop in moon shadows, a silver surf line, a pale rim on edges that face the
   moon, and moonlight thrown through east-facing windows onto the floor inside.
   Firelight shimmering on water (fireOnWater) works at any lit time of day. */

// floors whose name says they are underground get no moon unless the user opens them to the sky
const UNDER_SKY =
  /basement|cellar|sewer|\bcaves?\b|cavern|dungeon|crypt|catacomb|tunnel|\bmines?\b|underground|underdark|vault|s[oó]tano|cueva|cripta|mazmorra|alcantarilla|bodega/i;
function floorSky(m, l) {
  if (l.sky != null) return !!l.sky;
  return !UNDER_SKY.test(l === m.layers[0] ? `${l.name} ${m.name || ''}` : l.name);
}
function moonColour(k) {
  const deep = [46, 64, 138],
    f = k * 0.72;
  return deep.map(v => Math.round(255 + (v - 255) * f));
}
// terrain shown on top at each terrain sample (R per square), 255 = nothing
function topTerrain(m, Ls) {
  const n = m.cols * R * m.rows * R,
    T = new Uint8Array(n).fill(255);
  for (const l of Ls) {
    const lab = l.labels;
    if (!lab || lab.length !== n) continue;
    for (let i = 0; i < n; i++) if (lab[i] !== 255) T[i] = lab[i];
  }
  return T;
}
// 0 = not water, 1 = water, 2 = deep water (recoloured water counts by what it was made from)
function waterSamples(m, Ls) {
  const T = topTerrain(m, Ls),
    kind = TERRAINS.map(t => {
      const k = t && !t.hole ? t.gen || t.key : '';
      return k === 'deepwater' ? 2 : k === 'water' || k === 'reef' ? 1 : 0;
    }),
    w = new Uint8Array(T.length);
  let any = 0;
  for (let i = 0; i < T.length; i++) if ((w[i] = T[i] === 255 ? 0 : kind[T[i]] || 0)) any++;
  return any ? w : null;
}
// a sample grid (R per square) drawn as a smooth mask: col(value) -> [r,g,b,a] or null
function sampleCanvas(m, arr, col) {
  const sw = m.cols * R,
    sh = m.rows * R,
    c = document.createElement('canvas');
  c.width = sw;
  c.height = sh;
  const x = c.getContext('2d'),
    id = x.createImageData(sw, sh),
    d = id.data;
  for (let i = 0; i < arr.length; i++) {
    const v = col(arr[i], i);
    if (v) d.set(v, i * 4);
  }
  x.putImageData(id, 0, 0);
  return c;
}
// indoors, Q samples per square: under a roof, or (on maps with no roofs) closed in by walls.
// Cave walls and balustrades never close a room: rock outcrops and terraces stay under the sky.
const MOON_Q = 4;
function indoorGrid(m, walls, roofs) {
  const Q = MOON_Q,
    W = m.cols * Q,
    H = m.rows * Q,
    G = new Uint8Array(W * H); // 1 indoor, 2 wall
  for (const r of roofs) {
    const x0 = Math.max(0, Math.floor(Math.min(r.x0, r.x1) * Q)),
      x1 = Math.min(W, Math.ceil(Math.max(r.x0, r.x1) * Q)),
      y0 = Math.max(0, Math.floor(Math.min(r.y0, r.y1) * Q)),
      y1 = Math.min(H, Math.ceil(Math.max(r.y0, r.y1) * Q));
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) G[y * W + x] = 1;
  }
  if (roofs.length) return G;
  const B = new Uint8Array(W * H);
  for (const w of walls) {
    if (w.mat === 'cave' || w.mat === 'balustrade') continue;
    const L = Math.hypot(w.x2 - w.x1, w.y2 - w.y1),
      n = Math.max(1, Math.ceil(L * Q * 2));
    for (let i = 0; i <= n; i++) {
      const x = Math.floor((w.x1 + ((w.x2 - w.x1) * i) / n) * Q),
        y = Math.floor((w.y1 + ((w.y2 - w.y1) * i) / n) * Q);
      if (x >= 0 && y >= 0 && x < W && y < H) B[y * W + x] = 1;
    }
  }
  // flood the open air in from the map edge; what it cannot reach is inside a building
  const seen = new Uint8Array(W * H),
    st = [];
  const push = i => {
    if (!seen[i] && !B[i]) {
      seen[i] = 1;
      st.push(i);
    }
  };
  for (let x = 0; x < W; x++) {
    push(x);
    push((H - 1) * W + x);
  }
  for (let y = 0; y < H; y++) {
    push(y * W);
    push(y * W + W - 1);
  }
  while (st.length) {
    const i = st.pop(),
      x = i % W;
    if (x > 0) push(i - 1);
    if (x < W - 1) push(i + 1);
    if (i >= W) push(i - W);
    if (i < W * (H - 1)) push(i + W);
  }
  for (let i = 0; i < G.length; i++) G[i] = B[i] ? 2 : seen[i] ? 0 : 1;
  return G;
}
function moonContext(m, P, W, H, Ls) {
  let fl = m.layers[0];
  for (const l of Ls) if (isFloorLayer(m, l)) fl = l;
  if (!floorSky(m, fl)) return null;
  const all = key => Ls.flatMap(l => l.struct[key] || []);
  const walls = all('walls'),
    doors = all('doors'),
    roofs = all('roofs'),
    objects = all('objects'),
    stairs = all('stairs');
  const IG = indoorGrid(m, walls, roofs),
    GW = m.cols * MOON_Q;
  const indoor = (x, y) => {
    const i = Math.floor(x * MOON_Q),
      j = Math.floor(y * MOON_Q);
    return i >= 0 && j >= 0 && i < GW && j < m.rows * MOON_Q && IG[j * GW + i] === 1;
  };
  const sl = Math.hypot(SUN.dx, SUN.dy) || 1;
  const st = RELIEF_STYLES[m.relief === 'contour' ? 'contour' : 'cliffs'];
  return {
    m,
    P,
    W,
    H,
    Ls,
    walls,
    doors,
    roofs,
    objects,
    IG,
    indoor,
    wat: waterSamples(m, Ls),
    segs: lightBlockers({ struct: { walls, doors, stairs } }),
    relief: hasHeights(m) && m.hgt.length === m.cols * m.rows ? { ...reliefField(m, 4, st.sig, st.disp), SS: 4 } : null,
    vx: SUN.dx / sl, // the way moonlight travels (west)
    vy: SUN.dy / sl
  };
}
function moonCanvas(W, H) {
  const c = document.createElement('canvas');
  c.width = W;
  c.height = H;
  return c;
}
// everything the moon cannot see: behind cliffs, walls, roofs and objects, and under the objects themselves
function moonShadowMask(M) {
  const { m, P, W, H } = M,
    S = moonCanvas(W, H),
    x = S.getContext('2d');
  x.fillStyle = '#000';
  x.strokeStyle = '#000';
  if (M.relief) {
    const { D, W: RW, Hh, SS } = M.relief,
      at = (i, j) => D[clamp(Math.round(j), 0, Hh - 1) * RW + clamp(Math.round(i), 0, RW - 1)];
    let maxH = H_MIN;
    for (const v of m.hgt) if (v > maxH) maxH = v;
    const c = moonCanvas(RW, Hh),
      cx = c.getContext('2d'),
      id = cx.createImageData(RW, Hh);
    for (let j = 0; j < Hh; j++)
      for (let i = 0; i < RW; i++) {
        const g = at(i, j);
        for (let k = 0.25; k <= maxH - g; k += 0.25)
          if (at(i - SUN.dx * k * SS, j - SUN.dy * k * SS) - g >= k) {
            id.data[(j * RW + i) * 4 + 3] = 255;
            break;
          }
      }
    cx.putImageData(id, 0, 0);
    x.drawImage(c, 0, 0, W, H);
  }
  const sx = SUN.dx * P,
    sy = SUN.dy * P;
  for (const w of M.walls) {
    if (w.mat === 'balustrade') continue;
    const h = 2;
    x.beginPath();
    x.moveTo(w.x1 * P, w.y1 * P);
    x.lineTo(w.x2 * P, w.y2 * P);
    x.lineTo(w.x2 * P + sx * h, w.y2 * P + sy * h);
    x.lineTo(w.x1 * P + sx * h, w.y1 * P + sy * h);
    x.closePath();
    x.fill();
    x.lineWidth = Math.max(1, (w.th || 0.25) * P);
    x.stroke();
  }
  for (const r of M.roofs) {
    const x0 = Math.min(r.x0, r.x1) * P,
      y0 = Math.min(r.y0, r.y1) * P,
      w = Math.abs(r.x1 - r.x0) * P,
      h = Math.abs(r.y1 - r.y0) * P;
    for (let q = 0; q <= 6; q++) x.fillRect(x0 + (sx * 3 * q) / 6, y0 + (sy * 3 * q) / 6, w, h);
  }
  for (const o of M.objects) {
    const st = STAMPS[o.t];
    if (!st || st.noShadow) continue;
    const sp = getSprite(o.t, o.v, P * o.s, o.c),
      k = Math.min(8, st.hg || 0.2) * P * o.s,
      n = Math.max(1, Math.ceil((Math.hypot(SUN.dx, SUN.dy) * k) / (P * 0.25)));
    for (let q = 0; q <= n; q++) {
      x.save();
      x.translate(o.x * P + (k * SUN.dx * q) / n, o.y * P + (k * SUN.dy * q) / n);
      x.rotate(o.r || 0);
      if (o.f) x.scale(-1, 1);
      x.drawImage(sp.sh, -sp.size / 2, -sp.size / 2);
      x.restore();
    }
  }
  return S;
}
function moonLight(M, d, g, k) {
  const { m, P, W, H } = M,
    blur = (c, px) => (c.filter = `blur(${Math.max(0.5, px).toFixed(1)}px)`);
  // 2. indoors keeps the plain night
  const night = `rgb(${nightColour(k)})`,
    GW = m.cols * MOON_Q,
    GH = m.rows * MOON_Q;
  if (M.IG.some(v => v === 1)) {
    const ic = moonCanvas(GW, GH),
      ix = ic.getContext('2d'),
      id = ix.createImageData(GW, GH);
    for (let i = 0; i < M.IG.length; i++) if (M.IG[i] === 1) id.data.set([255, 255, 255, 255], i * 4);
    ix.putImageData(id, 0, 0);
    ix.globalCompositeOperation = 'source-in';
    ix.fillStyle = night;
    ix.fillRect(0, 0, GW, GH);
    d.save();
    blur(d, P * 0.15);
    d.drawImage(ic, 0, 0, W, H);
    d.restore();
  }
  // 4. moon glints on water, none where a moon shadow falls; a silver surf line along the shore
  const S = moonShadowMask(M);
  if (M.wat) {
    const gl = moonCanvas(W, H),
      gx = gl.getContext('2d'),
      rnd = mulberry((m.seed ^ 0x6d6f6f6e) | 0),
      sw = m.cols * R,
      tries = Math.round(m.cols * m.rows * 7),
      ang = Math.atan2(M.vy, M.vx) + Math.PI / 2; // ripple crests lie across the moonlight
    gx.lineCap = 'round';
    for (let t = 0; t < tries; t++) {
      const x = rnd() * m.cols,
        y = rnd() * m.rows,
        r1 = rnd(),
        r2 = rnd(),
        r3 = rnd(),
        w = M.wat[Math.floor(y * R) * sw + Math.floor(x * R)];
      // glints gather in wind-ruffled patches, sparse between them
      const ruffle = clamp((fbm2(x * 0.35 + 11, y * 0.35 + 5) - 0.38) * 3, 0.08, 1);
      if (!w || r1 > ruffle * (w === 2 ? 1 : 0.7) || M.indoor(x, y)) continue;
      const L = P * (0.04 + r2 * r2 * 0.13),
        a = ang + (r3 - 0.5) * 0.6,
        al = 0.2 + r3 * r3 * 0.6;
      gx.strokeStyle = `rgba(222,232,255,${al.toFixed(2)})`;
      gx.lineWidth = Math.max(1, P * (0.022 + r3 * 0.02));
      gx.beginPath();
      gx.moveTo(x * P - (Math.cos(a) * L) / 2, y * P - (Math.sin(a) * L) / 2);
      gx.lineTo(x * P + (Math.cos(a) * L) / 2, y * P + (Math.sin(a) * L) / 2);
      gx.stroke();
      if (r2 > 0.93) {
        gx.fillStyle = 'rgba(245,248,255,.9)';
        gx.beginPath();
        gx.arc(x * P, y * P, Math.max(1, P * 0.035), 0, 7);
        gx.fill();
      }
    }
    // surf line: water samples touching land
    const sw2 = m.cols * R,
      sh2 = m.rows * R,
      edge = new Uint8Array(M.wat.length);
    for (let j = 0; j < sh2; j++)
      for (let i = 0; i < sw2; i++) {
        const p = j * sw2 + i;
        if (!M.wat[p]) continue;
        if (
          (i > 0 && !M.wat[p - 1]) ||
          (i < sw2 - 1 && !M.wat[p + 1]) ||
          (j > 0 && !M.wat[p - sw2]) ||
          (j < sh2 - 1 && !M.wat[p + sw2])
        )
          edge[p] = M.indoor((i + 0.5) / R, (j + 0.5) / R) ? 0 : 1;
      }
    const ec = sampleCanvas(m, edge, v => (v ? [226, 236, 255, 255] : null));
    gx.save();
    gx.globalAlpha = 0.55;
    blur(gx, P * 0.1);
    gx.drawImage(ec, 0, 0, W, H);
    gx.globalAlpha = 0.35;
    blur(gx, P * 0.03);
    gx.drawImage(ec, 0, 0, W, H);
    gx.restore();
    gx.globalCompositeOperation = 'destination-out';
    blur(gx, P * 0.06);
    gx.drawImage(S, 0, 0);
    gx.filter = 'none';
    M.glints = gl; // laid on after the fires, see moonWaterGlow
  }
  // 5. a pale rim on edges that face the moon: walls, roofs, cliff tops
  const rim = moonCanvas(W, H),
    rx = rim.getContext('2d'),
    ux = -M.vx,
    uy = -M.vy; // toward the moon
  rx.lineCap = 'round';
  for (const w of M.walls) {
    const L = Math.hypot(w.x2 - w.x1, w.y2 - w.y1);
    if (L < 0.05) continue;
    let nx = -(w.y2 - w.y1) / L,
      ny = (w.x2 - w.x1) / L,
      f = nx * ux + ny * uy;
    if (f < 0) {
      nx = -nx;
      ny = -ny;
      f = -f;
    }
    if (f < 0.2) continue;
    const o = (w.th || 0.25) / 2,
      mx = (w.x1 + w.x2) / 2 + nx * (o + 0.3),
      my = (w.y1 + w.y2) / 2 + ny * (o + 0.3);
    if (M.indoor(mx, my)) continue; // the inner face of a building wall
    rx.strokeStyle = `rgba(214,226,252,${(0.65 * f).toFixed(2)})`;
    rx.lineWidth = Math.max(1, P * 0.06);
    rx.beginPath();
    rx.moveTo((w.x1 + nx * o) * P, (w.y1 + ny * o) * P);
    rx.lineTo((w.x2 + nx * o) * P, (w.y2 + ny * o) * P);
    rx.stroke();
  }
  if (SHOW_TOP)
    for (const r of M.roofs) {
      const xe = Math.max(r.x0, r.x1) * P;
      rx.strokeStyle = 'rgba(214,226,252,.5)';
      rx.lineWidth = Math.max(1, P * 0.07);
      rx.beginPath();
      rx.moveTo(xe, Math.min(r.y0, r.y1) * P);
      rx.lineTo(xe, Math.max(r.y0, r.y1) * P);
      rx.stroke();
    }
  if (M.relief) {
    const { D, W: RW, Hh, SS } = M.relief,
      at = (i, j) => D[clamp(Math.round(j), 0, Hh - 1) * RW + clamp(Math.round(i), 0, RW - 1)];
    const c = moonCanvas(RW, Hh),
      cx = c.getContext('2d'),
      id = cx.createImageData(RW, Hh);
    for (let j = 0; j < Hh; j++)
      for (let i = 0; i < RW; i++) {
        // the brow of a drop that faces the moon: the step down is steepest here
        const g0 = at(i, j),
          s0 = g0 - at(i + ux, j + uy),
          s1 = at(i - ux, j - uy) - g0,
          s2 = at(i + ux, j + uy) - at(i + 2 * ux, j + 2 * uy);
        if (s0 > 0.3 && s0 >= s1 && s0 >= s2 && s1 < s0 * 0.8)
          id.data.set([214, 226, 252, Math.round(clamp(s0 * 0.5, 0, 0.4) * 255)], (j * RW + i) * 4);
      }
    cx.putImageData(id, 0, 0);
    rx.drawImage(c, 0, 0, W, H);
  }
  g.save();
  blur(g, P * 0.04);
  g.drawImage(rim, 0, 0);
  g.restore();
}
// water goes darker than the land under the moon, deep water darker still. Applied after the
// lights, so water near a fire stays dark and shows the fire as flecks rather than a lit pool.
function moonWater(M, d) {
  if (!M || !M.wat) return;
  const { m, P, W, H } = M,
    wc = sampleCanvas(m, M.wat, v => (v === 1 ? [150, 160, 192, 255] : v === 2 ? [112, 122, 162, 255] : null));
  d.save();
  d.globalCompositeOperation = 'multiply';
  d.filter = `blur(${Math.max(0.5, P * 0.12).toFixed(1)}px)`;
  d.drawImage(wc, 0, 0, W, H);
  d.restore();
}
// moonlight through windows and archways: a pale patch on the floor inside, stretched west.
// Drawn after the lights so a window's own faint glow does not wash it out.
function moonWindows(M, d, g) {
  if (!M) return;
  const { P, W, H } = M,
    vx = M.vx,
    vy = M.vy;
  for (const dr of M.doors) {
    if (dr.type !== 'window' && dr.type !== 'opening') continue;
    const [cx, cy, a] = doorCenter(dr),
      tx = Math.cos(a),
      ty = Math.sin(a);
    let nx = -ty,
      ny = tx,
      f = nx * vx + ny * vy;
    if (f < 0) {
      nx = -nx;
      ny = -ny;
      f = -f;
    }
    if (f < 0.3) continue; // a wall running east-west: the low moon only grazes it
    if (M.indoor(cx - nx * 0.6, cy - ny * 0.6) || !M.indoor(cx + nx * 0.6, cy + ny * 0.6)) continue;
    // the moon must see the window: nothing in the way for 12 squares
    const ox = cx - nx * 0.3,
      oy = cy - ny * 0.3;
    if (M.segs.some(s => raySeg(ox, oy, -vx, -vy, s) < 12)) continue;
    const half = dr.type === 'window' ? 0.43 : 0.47,
      near = 0.15,
      far = 2.9,
      spread = 0.18,
      p = (s, t, wd) => [(cx + tx * s * wd + vx * t) * P, (cy + ty * s * wd + vy * t) * P];
    const quad = [p(-1, near, half), p(1, near, half), p(1, far, half + spread), p(-1, far, half + spread)];
    const c = moonCanvas(W, H),
      x = c.getContext('2d');
    const poly = visPoly(cx + nx * 0.05, cy + ny * 0.05, far + 1, M.segs);
    if (poly) {
      x.beginPath();
      poly.forEach(([px, py], i) => (i ? x.lineTo(px * P, py * P) : x.moveTo(px * P, py * P)));
      x.closePath();
      x.clip();
    }
    x.beginPath();
    quad.forEach(([px, py], i) => (i ? x.lineTo(px, py) : x.moveTo(px, py)));
    x.closePath();
    const gr = x.createLinearGradient(cx * P, cy * P, (cx + vx * far) * P, (cy + vy * far) * P);
    gr.addColorStop(0, 'rgba(240,244,255,1)');
    gr.addColorStop(0.65, 'rgba(226,234,254,.95)');
    gr.addColorStop(1, 'rgba(206,218,246,.55)');
    x.fillStyle = gr;
    x.fill();
    if (dr.type === 'window') {
      // the window's cross bars: a mullion along the patch and a transom across it
      x.globalCompositeOperation = 'destination-out';
      x.strokeStyle = '#000';
      x.lineWidth = Math.max(1.5, P * 0.08);
      x.beginPath();
      x.moveTo(...p(0, near, half));
      x.lineTo(...p(0, far, half + spread));
      const mid = (near + far) / 2;
      x.moveTo(...p(-1.2, mid, half + spread / 2));
      x.lineTo(...p(1.2, mid, half + spread / 2));
      x.stroke();
    }
    d.save();
    d.filter = `blur(${Math.max(0.5, P * 0.035).toFixed(1)}px)`;
    d.drawImage(c, 0, 0);
    d.restore();
    g.save();
    g.globalAlpha = 0.4;
    g.filter = `blur(${Math.max(1, P * 0.2).toFixed(1)}px)`;
    g.drawImage(c, 0, 0);
    g.restore();
  }
}
// firelight on water: warm flecks on the ripples round the fires, brightest close to a fire,
// stopped by walls like the light itself. Many fires together do not pile up into noise:
// the flecks are spread evenly and only their brightness adds up. Works at every lit time of day.
function fireOnWater(m, P, W, H, Ls, lights, segs, g, LA) {
  const fires = lights
    .filter(L => L.length >= 6)
    .map(([x, y, r, a0 = 1, lc]) => ({
      x,
      y,
      reach: r * 0.9,
      a0,
      cc: (lc ? hexRgb(lc) : [255, 150, 50]).map(v => Math.round(v + (255 - v) * 0.3))
    }));
  if (!fires.length) return;
  const wat = waterSamples(m, Ls);
  if (!wat) return;
  const sw = m.cols * R,
    isW = (x, y) => x >= 0 && y >= 0 && x < m.cols && y < m.rows && wat[Math.floor(y * R) * sw + Math.floor(x * R)];
  let x0 = Infinity,
    y0 = Infinity,
    x1 = -Infinity,
    y1 = -Infinity;
  for (const f of fires) {
    x0 = Math.min(x0, f.x - f.reach);
    y0 = Math.min(y0, f.y - f.reach);
    x1 = Math.max(x1, f.x + f.reach);
    y1 = Math.max(y1, f.y + f.reach);
  }
  x0 = Math.max(0, x0);
  y0 = Math.max(0, y0);
  x1 = Math.min(m.cols, x1);
  y1 = Math.min(m.rows, y1);
  if (x1 <= x0 || y1 <= y0) return;
  const seen = (f, px, py) => {
    const dx = px - f.x,
      dy = py - f.y,
      d = Math.hypot(dx, dy);
    return d < 1e-6 || !segs.some(s => raySeg(f.x, f.y, dx / d, dy / d, s) < d);
  };
  const c = moonCanvas(W, H),
    x = c.getContext('2d'),
    rnd = mulberry((m.seed ^ 0x66697265) | 0),
    n = Math.round((x1 - x0) * (y1 - y0) * 3);
  x.lineCap = 'round';
  for (let i = 0; i < n; i++) {
    const px = x0 + rnd() * (x1 - x0),
      py = y0 + rnd() * (y1 - y0),
      q = rnd(),
      j = rnd();
    if (!isW(px, py)) continue;
    let sum = 0,
      best = null,
      bw = 0;
    for (const f of fires) {
      const d = Math.hypot(px - f.x, py - f.y);
      if (d >= f.reach) continue;
      const w = Math.pow(1 - d / f.reach, 1.5) * f.a0;
      if (w < 0.03 || !seen(f, px, py)) continue;
      sum += w;
      if (w > bw) {
        bw = w;
        best = f;
      }
    }
    if (!best) continue;
    const al = Math.pow(Math.min(1, sum), 0.8) * (0.2 + q * q * 0.7) * LA;
    if (al < 0.05) continue;
    const a = Math.atan2(py - best.y, px - best.x) + Math.PI / 2 + (j - 0.5) * 0.7, // across the line to the fire, like a ripple crest
      t = Math.hypot(px - best.x, py - best.y) / best.reach,
      L = P * (0.06 + q * 0.14) * (1 + t);
    x.strokeStyle = `rgba(${best.cc},${al.toFixed(2)})`;
    x.lineWidth = Math.max(1, P * 0.03);
    x.beginPath();
    x.moveTo(px * P - (Math.cos(a) * L) / 2, py * P - (Math.sin(a) * L) / 2);
    x.lineTo(px * P + (Math.cos(a) * L) / 2, py * P + (Math.sin(a) * L) / 2);
    x.stroke();
  }
  g.drawImage(c, 0, 0);
}
// under the moon the fires' warm haze stays off the water: the water keeps dark, the flecks carry the light
function moonWaterGlow(M, g) {
  if (!M || !M.wat) return;
  const { m, P, W, H } = M,
    wc = sampleCanvas(m, M.wat, v => (v ? [0, 0, 0, 255] : null));
  g.save();
  g.globalCompositeOperation = 'destination-out';
  g.globalAlpha = 0.6;
  g.filter = `blur(${Math.max(0.5, P * 0.15).toFixed(1)}px)`;
  g.drawImage(wc, 0, 0, W, H);
  g.restore();
  if (M.glints) g.drawImage(M.glints, 0, 0);
}
