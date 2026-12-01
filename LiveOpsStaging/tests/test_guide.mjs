// The path-line geometry, against numbers worked out separately in Python from the robot's calibration:  node test_guide.mjs <reference.json>
import { readFileSync } from 'fs';
import { camera, along, clearance, turnRoom, kind, ways, path, advice, SEEN } from '../web/js/guide.js';
const ref = JSON.parse(readFileSync(process.argv[2])), f = { hl: 0.62, hw: 0.34, ahead: 0.5, side: 0.3 }; let bad = 0, n = 0;
const ok = (name, yes, d = '') => { n++; if (!yes) bad++; console.log((yes ? 'ok   ' : 'FAIL ') + name + (d === '' ? '' : '   ' + d)); }, near = (a, b, e) => Math.abs(a - b) <= e;
for (const [name, m] of Object.entries(ref.cams)) {
  const c = camera(m); let worst = 0, seen = 0, wrong = 0;
  for (const [x, y, z, u, v] of ref.points[name]) { const q = c.project([x, y, z]); if (u == null) { if (q) wrong++; continue; } if (!q) { wrong++; continue; } seen++; worst = Math.max(worst, Math.hypot(q[0] * 1920 - u, q[1] * 1080 - v)); }
  ok(name + ': projects like the Python model', worst < 0.01 && !wrong && seen > 200, `${seen} points, worst ${worst.toFixed(4)} px, ${wrong} disagreements`);
  let back = 0; for (let i = 0; i <= 20; i++) for (let j = 0; j <= 20; j++) { const d = c.ray(i / 20, j / 20), q = camera({ ...m, max_theta: 75 }).project([c.C[0] + d[0] * 3, c.C[1] + d[1] * 3, c.C[2] + d[2] * 3]); back = Math.max(back, q ? Math.hypot((q[0] - i / 20) * 1920, (q[1] - j / 20) * 1080) : 1e3); }
  ok(name + ': picture -> direction -> picture comes back to the same place, corners included', back < 0.5, back.toFixed(3) + ' px');
}
{ const c = camera(ref.cams.front), q = c.project([1.12, 0, 0], true), r = c.project([1.62, 0, 0], true); ok('the half-metre line is below the picture, the 1 m line is in it', !q && r && r[1] > 0.7, r && (r[1] * 1080).toFixed(0)); }
ok('straight: a point goes straight', along(0.3, 0, 2, 0.62, 0.34).every((v, i) => near(v, [2.62, 0.34][i], 1e-9)));
{ const [x, y] = along(0.3, 0.3, Math.PI / 2, 0, 0); ok('left turn, radius 1 m, quarter circle: ends 1 m ahead and 1 m to the left', near(x, 1, 1e-6) && near(y, 1, 1e-6)); }
{ const [x, y] = along(-0.3, 0.3, -Math.PI / 2, 0, 0); ok('reversing while turning left: tail goes back, body to the right', near(x, -1, 1e-6) && near(y, -1, 1e-6), [x, y].map((v) => v.toFixed(2)).join()); }
{ let ma = 0; for (const [vx, wz] of [[0.3, 0.4], [0.5, -0.2], [-0.3, 0.3], [-0.2, -0.5]]) { let p = [0.62, 0.34], x = 0, y = 0, t = 0; const N = 20000, T = 3; for (let i = 0; i < N; i++) { const dt = T / N; x += vx * Math.cos(t + wz * dt / 2) * dt; y += vx * Math.sin(t + wz * dt / 2) * dt; t += wz * dt; } const e = [x + p[0] * Math.cos(t) - p[1] * Math.sin(t), y + p[0] * Math.sin(t) + p[1] * Math.cos(t)], g = along(vx, wz, vx * T, ...p); ma = Math.max(ma, Math.hypot(e[0] - g[0], e[1] - g[1])); } ok('the curve is where a robot driven step by step really goes', ma < 1e-4, ma.toExponential(1)); }
ok('clear ahead: nothing in the way', clearance([[-2, 0], [1.5, 1.2]], 0.2, 0, f) === null);
ok('something 1 m beyond the nose', near(clearance([[1.62, 0.1], [2.4, 0]], 0.2, 0, f).free, 1, 1e-9));
ok('something behind counts only when reversing', clearance([[-1.2, 0]], 0.2, 0, f) === null && near(clearance([[-1.2, 0]], -0.2, 0, f).free, 0.58, 1e-9));
ok('the width of the stop zone counts, not only the body', clearance([[1.4, 0.6]], 0.2, 0, f) !== null && clearance([[1.4, 0.7]], 0.2, 0, f) === null);
ok('turning left round a corner: a thing straight ahead is no longer in the way', clearance([[2.3, -0.5]], 0.2, 0, f) !== null && clearance([[2.3, -0.5]], 0.2, 0.25, f) === null);
ok('turning left: a thing on the curve is', clearance([[1.0, 1.0]], 0.2, 0.2, f) !== null && clearance([[1.0, 1.0]], 0.2, 0, f) === null);
ok("the robot's own legs are not an obstacle", clearance([[0.5, 0.3], [0.6, 0]], 0.2, 0, f) === null);
ok('room to turn on the spot', near(turnRoom([[1.2, 0]], f), 1.2 - Math.hypot(0.62, 0.34), 1e-9));
ok('stick: still, forward, back, turn', [kind(0, 0), kind(0.1, 0.2), kind(-0.1, 0), kind(0, 0.3)].join() === 'still,forward,back,turn');
{ // the same rule as on the robot, checked against the robot's own code for every combination of blocked areas
  let diff = 0; for (const [occ, unk, fw, bk, tu] of ref.ways) { const w = ways({ occupied: occ, unknown: unk }); if (w.forward !== fw || w.back !== bk || w.turn !== tu) diff++; } ok('"you can go…" says exactly what the robot\'s stop zone will allow', diff === 0 && ref.ways.length > 500, ref.ways.length + ' combinations, ' + diff + ' differ'); }
{ const z = { occupied: [], unknown: [] }, p = path(1, { vx: 0.2, wz: 0, foot: f, points: [[1.52, 0]], zone: z }); ok('path: amber at 0.9 m, ends at the obstacle with a bar', p.tone === 'warn' && near(p.end, 0.9, 1e-9) && p.bar.label === '0.9 m'); }
{ const z = { occupied: [], unknown: [] }, p = path(1, { vx: 0.2, wz: 0, foot: f, points: [], zone: z }); ok('path: green when clear, solid only as far as the sensors have looked', p.tone === 'ok' && p.end === 3 && near(p.checked, SEEN - 0.62, 1e-9)); }
ok('path: red inside the stop distance', path(1, { vx: 0.2, wz: 0, foot: f, points: [[1.1, 0]], zone: { occupied: ['front'], unknown: [] } }).tone === 'bad');
ok('path: grey, never green, when the area is not observed', path(1, { vx: 0.2, wz: 0, foot: f, points: [], zone: { occupied: [], unknown: ['front_left'] } }).tone === 'unknown');
ok('path: not driving that way is neutral', path(-1, { vx: 0.2, wz: 0, foot: f, points: [], zone: { occupied: [], unknown: [] } }).tone === 'idle');
{ const p = path(1, { vx: 0.3, wz: 0.3, foot: f, points: [], zone: null }); ok('path: body width kept along the curve', p.left.every((a, i) => near(Math.hypot(a[0] - p.right[i][0], a[1] - p.right[i][1]), 0.68, 1e-6))); }
{ const p = path(1, { vx: 0.1, wz: 0.5, foot: f, points: [], zone: { occupied: [], unknown: [] } }), q = p.left[p.left.length - 1]; ok('path: a tight curve does not wrap round the robot', p.end <= 0.61 && Math.hypot(...q) < 1.6, p.end.toFixed(2)); }
ok('advice names the side and the way out', advice({ occupied: ['front'], unknown: [] }, 'ZONE_STOP:front') === 'Something is ahead · you can go backward', advice({ occupied: ['front'], unknown: [] }, 'ZONE_STOP:front'));
ok('advice: once it has gone it says so', advice({ occupied: [], unknown: [] }, 'ZONE_STOP:front') === 'The way is clear again · let go of the stick' && advice({ occupied: ['front'], unknown: [] }, 'ZONE_STOP:rear') === 'The way is clear again · let go of the stick');
ok('advice: stopped while turning', advice({ occupied: ['left'], unknown: [] }, 'ZONE_STOP:left') === 'Something is on the left · you can go forward or backward');
ok('advice: nothing free', /ask for help/.test(advice({ occupied: ['front', 'rear'], unknown: [] }, 'ZONE_STOP:front')));
console.log(`\n${n - bad} of ${n} checks passed`); process.exit(bad ? 1 : 0);
