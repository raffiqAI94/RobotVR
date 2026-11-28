// The site map: plan view, patrol route, checkpoints, monitored assets and the robot. Shared by the wall display and the headset.

export const C = { text: '#e9eef4', mute: '#8f9dad', dim: '#5d6b7b', accent: '#1cabe6', ok: '#34c77b', warn: '#f5a623', bad: '#f0454f', ink: '#06090d' };
const STEP = [C.dim, C.accent, C.accent, C.ok, C.bad, C.ok, C.warn];   // pending, en route, scanning, normal, critical, resolved, out of band
const ASSET = [C.ok, C.warn, C.bad];
const FONT = '"SF Pro Text","Inter","Segoe UI",Roboto,Arial,sans-serif';

function label(c, str, x, y, size, color, weight = 700, align = 'center') {
  c.font = `${weight} ${size}px ${FONT}`; c.fillStyle = color; c.textAlign = align; c.textBaseline = 'middle'; c.fillText(str, x, y);
}

// Draws into the rectangle (0,0,w,h); `k` scales marks for large headset textures.
export function drawMap(c, w, h, S, now, k = 1) {
  const site = S.site, st = S.state;
  c.fillStyle = '#0a1016'; c.fillRect(0, 0, w, h);
  if (!site || !site.map) return;
  const m = site.map, size = Math.min(w, h), ox = (w - size) / 2, oy = (h - size) / 2;
  const X = (x) => ox + (x - m.x0) / (m.x1 - m.x0) * size, Y = (z) => oy + (1 - (z - m.z0) / (m.z1 - m.z0)) * size;
  if (S.mapImage) { c.globalAlpha = 0.85; c.drawImage(S.mapImage, ox, oy, size, size); c.globalAlpha = 1; }
  c.fillStyle = 'rgba(5,10,16,0.34)'; c.fillRect(0, 0, w, h);

  // planned route, then where the robot has actually been
  c.strokeStyle = 'rgba(233,238,244,0.3)'; c.lineWidth = 1.5 * k; c.setLineDash([5 * k, 6 * k]); c.beginPath();
  c.moveTo(X(site.dockX), Y(site.dockZ)); for (const cp of site.checkpoints) c.lineTo(X(cp.x), Y(cp.z)); c.lineTo(X(site.dockX), Y(site.dockZ)); c.stroke(); c.setLineDash([]);
  if (S.trail.length > 1) {
    c.strokeStyle = 'rgba(28,171,230,0.7)'; c.lineWidth = 2.5 * k; c.lineJoin = 'round'; c.beginPath();
    S.trail.forEach((p, i) => (i ? c.lineTo(X(p[0]), Y(p[1])) : c.moveTo(X(p[0]), Y(p[1])))); c.stroke();
  }
  if (st && st.path && st.path.length >= 4) {
    c.strokeStyle = '#ffffff'; c.globalAlpha = 0.75; c.lineWidth = 1.5 * k; c.beginPath();
    for (let i = 0; i < st.path.length; i += 2) (i ? c.lineTo(X(st.path[i]), Y(st.path[i + 1])) : c.moveTo(X(st.path[i]), Y(st.path[i + 1]))); c.stroke(); c.globalAlpha = 1;
  }
  // dock
  const dx = X(site.dockX), dy = Y(site.dockZ), d = 9 * k;
  c.fillStyle = '#0e141b'; c.strokeStyle = C.mute; c.lineWidth = 1.5 * k; c.beginPath(); c.rect(dx - d, dy - d, d * 2, d * 2); c.fill(); c.stroke();
  label(c, 'D', dx, dy + k, 11 * k, C.mute, 800);
  // checkpoints
  site.checkpoints.forEach((cp, i) => {
    const s = st && st.cps && st.cps[i] ? st.cps[i].s : 0, color = STEP[s], x = X(cp.x), y = Y(cp.z), filled = s >= 3;
    if (s === 4) { const t = (now / 900) % 1; c.strokeStyle = C.bad; c.globalAlpha = 1 - t; c.lineWidth = 3 * k; c.beginPath(); c.arc(x, y, (14 + 12 * t) * k, 0, 7); c.stroke(); c.globalAlpha = 1; }
    c.beginPath(); c.arc(x, y, 10 * k, 0, 7); c.fillStyle = filled ? color : '#0b1118'; c.fill(); c.strokeStyle = color; c.lineWidth = 2 * k; c.stroke();
    label(c, String(i + 1), x, y + k, 11 * k, filled ? C.ink : s ? color : C.mute, 800);
  });
  // assets off the patrol route, and the selection
  if (st && st.assets) st.assets.forEach((a, i) => {
    const x = X(a.x), y = Y(a.z);
    if (i >= st.route) { c.fillStyle = ASSET[a.s] || C.ok; c.strokeStyle = C.ink; c.lineWidth = 1.5 * k; c.beginPath(); c.rect(x - 5 * k, y - 5 * k, 10 * k, 10 * k); c.fill(); c.stroke(); }
    if (a.sel) { c.strokeStyle = '#ffffff'; c.lineWidth = 2 * k; c.beginPath(); c.arc(x, y, 15 * k, 0, 7); c.stroke(); }
  });
  // robot: heading arrow and the inspection camera's field of view
  if (st) {
    const x = X(st.x), y = Y(st.z), a = (st.hdg + st.pan) * Math.PI / 180, half = Math.max(6, st.fov * 0.9) * Math.PI / 360;
    c.fillStyle = 'rgba(28,171,230,0.22)'; c.beginPath(); c.moveTo(x, y); c.arc(x, y, 46 * k, a - Math.PI / 2 - half, a - Math.PI / 2 + half); c.closePath(); c.fill();
    c.save(); c.translate(x, y); c.rotate(st.hdg * Math.PI / 180);
    c.fillStyle = st.alert && st.alert.active && st.alert.state !== 'RESOLVED' ? C.bad : C.accent; c.strokeStyle = C.ink; c.lineWidth = 2 * k;
    c.beginPath(); c.moveTo(0, -11 * k); c.lineTo(8 * k, 8 * k); c.lineTo(0, 4 * k); c.lineTo(-8 * k, 8 * k); c.closePath(); c.fill(); c.stroke(); c.restore();
  }
  // title, scale bar, north
  c.fillStyle = 'rgba(5,8,12,0.72)'; c.beginPath(); c.rect(ox + 8 * k, oy + 8 * k, 74 * k, 22 * k); c.fill();
  label(c, 'SITE MAP', ox + 45 * k, oy + 19.5 * k, 10 * k, C.text, 700);
  const metres = 20, bar = metres / (m.x1 - m.x0) * size;
  c.fillStyle = C.text; c.fillRect(ox + 12 * k, oy + size - 14 * k, bar, 2 * k);
  label(c, metres + ' m', ox + 12 * k + bar + 8 * k, oy + size - 13 * k, 11 * k, C.text, 600, 'left');
  label(c, 'N', ox + size - 20 * k, oy + 18 * k, 12 * k, C.text, 800);
  c.fillStyle = C.text; c.beginPath(); c.moveTo(ox + size - 20 * k, oy + 27 * k); c.lineTo(ox + size - 24 * k, oy + 37 * k); c.lineTo(ox + size - 16 * k, oy + 37 * k); c.fill();
}

// Where a click on the map lands in site coordinates, or the asset nearest to it.
export function mapPick(w, h, S, px, py) {
  const site = S.site, st = S.state; if (!site || !site.map || !st) return null;
  const m = site.map, size = Math.min(w, h), ox = (w - size) / 2, oy = (h - size) / 2;
  let best = null, bestD = 22;
  for (const a of st.assets || []) {
    const x = ox + (a.x - m.x0) / (m.x1 - m.x0) * size, y = oy + (1 - (a.z - m.z0) / (m.z1 - m.z0)) * size, d = Math.hypot(px - x, py - y);
    if (d < bestD) { bestD = d; best = a.id; }
  }
  return best;
}
