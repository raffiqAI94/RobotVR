// The auto-centring rules, with a made-up head (no headset, no browser):  node LiveOpsStaging/tests/test_centre.mjs
import { AutoCentre, WORN } from '../web/js/centre.js';
const R = Math.PI / 180; let failed = 0, n = 0;
const ok = (name, yes, detail = '') => { n++; if (!yes) failed++; console.log((yes ? 'ok   ' : 'FAIL ') + name + (detail === '' ? '' : '   ' + detail)); };
// rotation: yaw about y, then pitch about x, then roll about z (degrees)
function head(x, y, z, yaw = 0, pitch = 0, roll = 0) {
  const [cy, sy, cp, sp, cr, sr] = [yaw, pitch, roll].flatMap((a) => [Math.cos(a * R), Math.sin(a * R)]);
  const r = [cy * cr + sy * sp * sr, cp * sr, -sy * cr + cy * sp * sr], u = [-cy * sr + sy * sp * cr, cp * cr, sy * sr + cy * sp * cr], b = [sy * cp, -sp, cy * cp];
  return new Float32Array([...r, 0, ...u, 0, ...b, 0, x, y, z, 1]);
}
class Person {                                    // a living head is never quite still
  constructor(a, t = 0, dt = 11) { this.a = a; this.t = t; this.dt = dt; this.log = []; this.k = 0; }
  run(ms, f, sway = 0.004) { for (const end = this.t + ms; this.t < end; this.t += this.dt) { this.k++; const s = sway * Math.sin(this.k / 19), h = f ? f(this.t) : null; if (h && sway) { h[12] += s; h[13] += s / 2; } const e = this.a.step(this.t, h); for (const key of ['off', 'centred']) if (e[key]) this.log.push([key, this.t]); if (e.align) this.aligned = this.t; } return this; }
  count(k, from = -1) { return this.log.filter(([key, t]) => key === k && t >= from).length; }
}
const stand = () => head(0, 1.65, 0);
{ const p = new Person(new AutoCentre()).run(3000, stand); ok('put on and steady: centred once, within 1.5 s', p.count('centred') === 1 && p.log[0][1] < 1500, p.log[0][1] + ' ms'); p.run(60000, stand); ok('a minute of ordinary use: never again, never "off"', p.count('centred') === 1 && p.count('off') === 0); }
{ const p = new Person(new AutoCentre()).run(2000, stand); const t0 = p.t; p.run(20000, (u) => { const t = u - t0; return head(0, 1.65, 0, 80 * Math.sin(t / 900), 25 * Math.sin(t / 700), 12 * Math.sin(t / 500)); }); ok('looking all around, nodding, tilting: stays locked', p.count('centred') === 1 && p.count('off') === 0); }
{ const p = new Person(new AutoCentre()).run(2000, stand); p.run(3000, () => head(0, 1.6, 0, 0, -55)); ok('looking down at the panels: stays locked', p.count('off') === 0 && p.a.state === 'locked'); }
{ const p = new Person(new AutoCentre()).run(2000, stand); const t = p.t += 30000; p.a.last = t - 30000; p.run(2500, () => head(1, 1.5, 2, 130)); ok('asleep for 30 s, put on by someone else facing elsewhere: off, then centred', p.count('off', t) === 1 && p.count('centred', t) === 1); }
{ const p = new Person(new AutoCentre()).run(2000, stand), t = p.t; p.run(2000, () => head(0.3, 1.1, 0, 0, -80)).run(1500, (x) => head(0.5, 1.2, 0.4, x / 9, 10, 60)); const off = p.log.find(([k, u]) => k === 'off' && u >= t); p.run(2500, () => head(0, 1.45, 0, 90)); ok('handed over without sleeping: off within 1 s, next person centred', off && off[1] - t < 1000 && p.count('centred', t) === 1, off ? off[1] - t + ' ms' : ''); }
{ const p = new Person(new AutoCentre()).run(2000, stand), t = p.t; p.run(6000, () => head(0.8, 0.75, 0, 20, 5), 0); ok('lying still and level on a table: off', p.a.state === 'off'); const c = p.count('centred'); p.run(4000, () => head(0.8, 0.75, 0, 20, 5), 0.0004); ok('table: sensor noise does not wake it', p.a.state === 'off' && p.count('centred') === c); p.run(2500, () => head(0, 1.7, 0, -100)); ok('picked up and put on: centred', p.a.state === 'locked' && p.count('centred') === c + 1); }
{ const p = new Person(new AutoCentre()).run(2000, stand), t = p.t; p.run(1200, null).run(2000, stand); ok('tracking lost over a second: off, then centred', p.count('off', t) === 1 && p.count('centred', t) === 1); }
{ const p = new Person(new AutoCentre()).run(2000, stand), t = p.t; p.run(150, null).run(2000, stand); ok('a short tracking hiccup changes nothing', p.count('off', t) === 0 && p.count('centred', t) === 0); }
{ const p = new Person(new AutoCentre()).run(2000, stand), t = p.t; p.a.begin(); p.run(2000, stand); ok("the headset's own recentre: centred again, not taken off", p.count('centred', t) === 1 && p.count('off', t) === 0); }
{ const p = new Person(new AutoCentre()).run(2000, stand), t = p.t; p.a.drop(); p.run(30, stand); ok('session hidden: off is reported once', p.count('off', t) === 1); }
{ const p = new Person(new AutoCentre()); p.run(9000, (t) => head(0, 1.6, 0, 70 * Math.sin(t / 160), 20 * Math.sin(t / 130))); ok('a person who never holds still is centred after 4 s at the latest', p.count('centred') === 1 && p.log[0][1] <= WORN.longest + 100, p.log[0][1] + ' ms'); }
{ const p = new Person(new AutoCentre()); for (let i = 0; i < 1000; i++) { p.run(1500, () => head(0, 1.2 + (i % 8) / 10, 0, (i * 37) % 360)); p.t += 5000; } ok('a thousand people in a row: each one centred exactly once', p.count('centred') === 1000, String(p.count('centred'))); }
{ const p = new Person(new AutoCentre(), 0, 33).run(3000, stand); ok('works at 30 frames a second too', p.count('centred') === 1); }
console.log(`\n${n - failed} of ${n} checks passed`); process.exit(failed ? 1 : 0);
