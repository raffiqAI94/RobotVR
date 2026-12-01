// Where the robot's body is and where it will go, for the pictures: the geometry behind the path lines, the drive view and the
// rear-view mirror. Body frame: x forward, y left, z up, the floor is z = 0. No drawing to the screen and no robot link here.
// The camera models come from the robot's factory calibration (bridge.yaml, sent in 'hello').
const D = Math.PI / 180;

export function camera(m) {
  const [y, p, r] = [m.yaw, m.pitch, m.roll].map((a) => a * D), cy = Math.cos(y), sy = Math.sin(y), cp = Math.cos(p), sp = Math.sin(p), cr = Math.cos(r), sr = Math.sin(r);
  // columns: the camera's forward, left and up in the body frame
  const F = [cy * cp, sy * cp, -sp], L = [cy * sp * sr - sy * cr, sy * sp * sr + cy * cr, cp * sr], U = [cy * sp * cr + sy * sr, sy * sp * cr - cy * sr, cp * cr], C = [m.x, m.y, m.z];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], limit = Math.tan((m.max_theta || 60) * D);
  const bend = (x, y2) => { const r2 = x * x + y2 * y2, q = 1 + r2 * (m.k1 + r2 * (m.k2 + r2 * m.k3)); return [x * q + 2 * m.p1 * x * y2 + m.p2 * (r2 + 2 * x * x), y2 * q + m.p1 * (r2 + 2 * y2 * y2) + 2 * m.p2 * x * y2]; };
  return {
    m, F, L, U, C,
    // a point in the body frame -> where it is in the picture (0..1 across, 0..1 down), or null when this camera cannot see there
    project(P, clip = false) {
      const d = [P[0] - C[0], P[1] - C[1], P[2] - C[2]], f = dot(d, F); if (f < 0.08) return null;
      const x = -dot(d, L) / f, v = -dot(d, U) / f; if (Math.hypot(x, v) > limit) return null;
      const [a, b] = bend(x, v), out = [(a * m.fx + m.cx) / m.width, (b * m.fy + m.cy) / m.height];
      return clip && (out[0] < 0 || out[0] > 1 || out[1] < 0 || out[1] > 1) ? null : out;
    },
    // a place in the picture -> the direction it looks in, in the body frame
    ray(u, v) {
      const a = (u * m.width - m.cx) / m.fx, b = (v * m.height - m.cy) / m.fy, rd = Math.hypot(a, b); let r0 = rd;
      for (let i = 0; i < 20; i++) { const s = r0 * r0, q = 1 + s * (m.k1 + s * (m.k2 + s * m.k3)), g = 1 + s * (3 * m.k1 + s * (5 * m.k2 + s * 7 * m.k3)); r0 -= (r0 * q - rd) / g; }
      let x = rd ? a * r0 / rd : 0, w = rd ? b * r0 / rd : 0;
      for (let i = 0; i < 12; i++) { const [xa, wb] = bend(x, w), e = 1e-5, [xx, wx] = bend(x + e, w), [xw, ww] = bend(x, w + e), J = [(xx - xa) / e, (xw - xa) / e, (wx - wb) / e, (ww - wb) / e], det = J[0] * J[3] - J[1] * J[2]; if (Math.abs(det) < 1e-6) break; x -= (J[3] * (xa - a) - J[1] * (wb - b)) / det; w -= (J[0] * (wb - b) - J[2] * (xa - a)) / det; }
      const d = [F[0] - x * L[0] - w * U[0], F[1] - x * L[1] - w * U[1], F[2] - x * L[2] - w * U[2]], n = Math.hypot(...d); return d.map((k) => k / n);
    },
  };
}

// ---- motion. vx m/s (forward +), wz rad/s (left +)
export const kind = (vx, wz) => (vx > 0.015 ? 'forward' : vx < -0.015 ? 'back' : Math.abs(wz) > 0.04 ? 'turn' : 'still');
// Where the body point (px, py) is after the robot has gone `s` metres (backward: s < 0) on the circle this stick position drives.
export function along(vx, wz, s, px, py) {
  if (Math.abs(wz) < 1e-3 || Math.abs(vx / wz) > 60) return [px + s, py];
  const R = vx / wz, t = s / R, c = Math.cos(t), n = Math.sin(t); return [px * c - py * n + R * n, px * n + py * c + R * (1 - c)];
}
const inside = (x, y, f) => Math.abs(x) < f.hl && Math.abs(y) < f.hw;
// The nearest obstacle point in the way: metres beyond the leading edge (nose or tail), measured along the path. null = none seen.
export function clearance(points, vx, wz, f) {
  const dir = vx < 0 ? -1 : 1, straight = Math.abs(wz) < 1e-3 || Math.abs(vx / wz) > 60, R = straight ? 0 : vx / wz, sg = R < 0 ? -1 : 1, half = f.hw + f.side; let best = null;
  for (const [x, y] of points) {
    if (inside(x, y, f)) continue;
    const s = straight ? x : R * Math.atan2(x * sg, (R - y) * sg), lat = straight ? y : (Math.abs(R) - Math.hypot(x, y - R)) * sg, run = dir * s - f.hl;
    if (Math.abs(lat) > half || run < -0.05 || run > 4) continue;
    if (!best || run < best.free) best = { free: Math.max(0, run), at: [x, y] };
  }
  return best;
}
// Turning on the spot: the corners sweep a circle. Metres between that circle and the nearest point. null = none seen.
export function turnRoom(points, f) { const rc = Math.hypot(f.hl, f.hw); let best = null; for (const [x, y] of points) { if (inside(x, y, f)) continue; const d = Math.hypot(x, y) - rc; if (best == null || d < best) best = Math.max(0, d); } return best; }

// Which ways the robot's own stop zone lets it go (the same rule as on the robot, zone.py: forward needs the three front
// sectors, backward the three rear ones, turning all eight). This only explains; the robot decides.
const FRONT = ['front', 'front_left', 'front_right'], REAR = ['rear', 'rear_left', 'rear_right'];
export function ways(zone) {
  if (!zone) return { forward: false, back: false, turn: false };
  const bad = new Set([...zone.occupied, ...zone.unknown]); return { forward: !FRONT.some((s) => bad.has(s)), back: !REAR.some((s) => bad.has(s)), turn: bad.size === 0 };
}
export const SEEN = 2.6;                   // the obstacle points reach this far from the robot's centre: beyond it nothing has been checked
export const TONE = { ok: [46, 204, 113], warn: [245, 166, 35], bad: [240, 69, 79], idle: [190, 214, 235], unknown: [150, 160, 172] };

// The path in one direction (dir +1 nose first, -1 tail first): everything the drawings need, on the floor, in the body frame.
//   state { vx, wz, foot: { hl, hw, ahead, side }, points: [[x, y]], zone }
export function path(dir, state) {
  const { foot: f, points } = state, k = kind(state.vx, state.wz), active = (dir > 0 && k === 'forward') || (dir < 0 && k === 'back');
  const vx = active ? state.vx : dir * 0.2, wz = active ? state.wz : 0, hit = clearance(points, vx, wz, f), free = hit ? hit.free : null, reach = Math.abs(wz) < 1e-3 ? 3 : Math.max(0.6, Math.min(3, Math.abs(vx / wz) * 1.6));      // at most about a quarter turn
  const blind = state.zone && (dir > 0 ? FRONT : REAR).some((s) => state.zone.unknown.includes(s)), end = Math.min(reach, free == null ? reach : Math.max(0.05, free));
  const tone = blind ? 'unknown' : !active ? 'idle' : free != null && free < f.ahead + 0.02 ? 'bad' : free != null && free < 1.2 ? 'warn' : 'ok';
  const at = (s, lat) => along(vx, wz, dir * s, dir * f.hl, lat), line = (lat, a, b, n = 28) => Array.from({ length: n + 1 }, (_, i) => at(a + (b - a) * i / n, lat));
  // what has really been checked ends where the obstacle points end
  const checked = Math.max(0, Math.min(end, SEEN - f.hl));
  return { dir, active, tone, free, blind, end, checked, kind: k, left: line(f.hw, 0, end), right: line(-f.hw, 0, end), stopLeft: line(f.hw + f.side, 0, f.ahead, 8), stopRight: line(-(f.hw + f.side), 0, f.ahead, 8), stop: [at(f.ahead, f.hw + f.side), at(f.ahead, -(f.hw + f.side))],
    marks: [0.5, 1, 2, 3].filter((d) => d <= end + 0.01).map((d) => ({ d, a: at(d, f.hw), b: at(d, -f.hw) })), bar: free != null && free < reach ? { a: at(free, f.hw + f.side), b: at(free, -(f.hw + f.side)), label: free.toFixed(1) + ' m', tone: free < 0.7 ? 'bad' : free < 1.2 ? 'warn' : 'idle' } : null };
}
// The path on a picture: a 2D canvas showing exactly this camera's picture (mirror = shown like a car's mirror).
export function paint(g, w, h, cam, p, { mirror = false, scale = 1 } = {}) {
  const X = (q) => (mirror ? 1 - q[0] : q[0]) * w, Y = (q) => q[1] * h, see = (P) => cam.project([P[0], P[1], 0]), rgba = (t, a) => `rgba(${TONE[t].join()},${a})`;
  const draw = (pts, style, width, dash) => { g.strokeStyle = style; g.lineWidth = width * scale; g.setLineDash(dash ? dash.map((k) => k * scale) : []); g.beginPath(); let pen = false; for (const P of pts) { const q = see(P); if (!q) { pen = false; continue; } if (pen) g.lineTo(X(q), Y(q)); else { g.moveTo(X(q), Y(q)); pen = true; } } g.stroke(); g.setLineDash([]); };
  g.lineCap = g.lineJoin = 'round';
  const l = p.left.map(see), r = p.right.map(see); g.fillStyle = rgba(p.tone, p.active ? 0.2 : 0.07);
  for (let i = 0; i + 1 < l.length; i++) { if (!l[i] || !l[i + 1] || !r[i] || !r[i + 1]) continue; g.beginPath(); g.moveTo(X(l[i]), Y(l[i])); g.lineTo(X(l[i + 1]), Y(l[i + 1])); g.lineTo(X(r[i + 1]), Y(r[i + 1])); g.lineTo(X(r[i]), Y(r[i])); g.fill(); }
  for (const e of [p.left, p.right]) { const n = Math.round((e.length - 1) * (p.end ? p.checked / p.end : 1)); draw(e.slice(0, n + 1), rgba(p.tone, p.active ? 0.95 : 0.55), 4); draw(e.slice(n), rgba('idle', 0.4), 3, [10, 12]); }
  for (const e of [p.stopLeft, p.stopRight, p.stop]) draw(e, rgba('bad', 0.55), 3, [8, 8]);
  g.font = `700 ${15 * scale}px system-ui`; g.textBaseline = 'middle'; g.textAlign = 'left';
  for (const k of p.marks) { draw([k.a, k.b], rgba(k.d === 0.5 ? 'bad' : p.tone, p.active ? 0.9 : 0.5), k.d === 0.5 ? 4 : 2.5); const q = see(mirror ? k.a : k.b); if (q && X(q) > 0 && X(q) < w - 10 && Y(q) < h - 4) { g.fillStyle = '#fff'; g.shadowColor = '#000'; g.shadowBlur = 4; g.fillText(k.d + ' m', X(q) + 8 * scale, Y(q)); g.shadowBlur = 0; } }
  if (p.bar) { draw([p.bar.a, p.bar.b], rgba(p.bar.tone, 0.95), 7); const c = see([(p.bar.a[0] + p.bar.b[0]) / 2, (p.bar.a[1] + p.bar.b[1]) / 2]); if (c && p.active) { g.textAlign = 'center'; g.font = `800 ${20 * scale}px system-ui`; g.fillStyle = '#fff'; g.shadowColor = '#000'; g.shadowBlur = 6; g.fillText(p.bar.label, X(c), Math.min(h - 14, Y(c) - 16 * scale)); g.shadowBlur = 0; } }
}

// Plain words for what is in the way and what can be done about it.
export function advice(zone, hold) {
  const named = String(hold || '').replace(/^ZONE_STOP:/, '').split(',').filter(Boolean), where = named.every((s) => FRONT.includes(s)) ? 'ahead' : named.every((s) => REAR.includes(s)) ? 'behind' : named.every((s) => s === 'left') ? 'on the left' : named.every((s) => s === 'right') ? 'on the right' : 'too close to turn';
  const w = ways(zone); if (named.length && (where === 'ahead' ? w.forward : where === 'behind' ? w.back : w.turn)) return 'The way is clear again · let go of the stick';
  const can = [w.forward && 'forward', w.back && 'backward', w.turn && 'turn'].filter(Boolean);
  return (where === 'too close to turn' ? 'Too close to turn' : 'Something is ' + where) + ' · ' + (can.length ? 'you can go ' + can.join(' or ') : 'no way is free, ask for help');
}
