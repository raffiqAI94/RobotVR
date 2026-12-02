// The outsiders' screen. In the headset: share() sends the head, the hands and what is open. On the TV: follow() draws the same
// cockpit from that. The TV is view only: the gateway drops whatever it sends (gateway/mirror.py, realrobot.py).
import { M } from './mat.js';
import { sound, caption } from './voice.js';

const r3 = (v) => Math.round(v * 1000) / 1000, url = (as) => (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/mirror/ws?as=' + as;

// ---- the headset's side. It must never disturb the operator: every error is swallowed, a slow link skips, nothing waits.
// kind 'sim' | 'real'; more(deck) = the real robot page's own part of the state.
export function share(kind, more) {
  let ws = null, dead = false, lastPose = 0, lastState = 0, checked = 0, sent = '', wait = 2000;
  const open = () => { if (dead) return; try { ws = new WebSocket(url('wearer')); ws.onopen = () => { sent = ''; wait = 2000; }; ws.onclose = () => { setTimeout(open, wait); wait = Math.min(60000, wait * 2); }; ws.onerror = () => { try { ws.close(); } catch (e) { /* closed */ } }; } catch (e) { setTimeout(open, 5000); } };
  open();
  return {
    frame(deck, head, rays) {
      try {
        const now = performance.now(); if (!ws || ws.readyState !== 1 || ws.bufferedAmount > 6000 || !head) return;
        const extra = now - checked > 90 ? (checked = now, stateOf(deck, kind, more ? more(deck) : null, now)) : null, hide = deck.mirrorHide;
        if (extra) { const text = JSON.stringify(extra); if (text !== sent || now - lastState > 1000) { sent = text; lastState = now; ws.send(text); } }
        if (now - lastPose < 30) return; lastPose = now;
        ws.send(JSON.stringify({ t: 'p', k: kind, h: Array.from(head, r3), g: [deck.swing, deck.height, deck.base.x, deck.base.z, deck.base.yaw].map(r3),
          r: hide ? [] : rays.map((q) => ({ o: q.origin.map(r3), d: q.direction.map(r3), h: q.hand, x: q.hidden ? 1 : 0 })) }));
      } catch (e) { /* the screen outside is never worth a frame in here */ }
    },
    stop() { dead = true; try { if (ws) { ws.onclose = null; ws.close(); } } catch (e) { /* closed */ } },
  };
}
function stateOf(deck, kind, own, now) {
  const cap = kind === 'sim' ? caption(now) || deck.toast : deck.toast, code = !!(own && own.pin); deck.mirrorHide = code;       // a code is being entered: no hands, no highlighted keys
  const s = { t: 's', k: kind, source: deck.source, menu: deck.menu, sites: !!deck.sitePage, welcome: deck.welcome, tab: deck.missionTab, slots: deck.slots, grab: deck.grab ? deck.grab.name : null, ar: deck.passthrough ? 1 : 0,
    pressed: !code && deck.pressed && now < deck.pressedUntil ? deck.pressed : null, cap: cap && cap.text ? { text: cap.text, role: cap.role } : null, own };
  if (kind === 'sim') { s.sound = {}; for (const q in sound) if (['boolean', 'number', 'string'].includes(typeof sound[q])) s.sound[q] = typeof sound[q] === 'number' ? r3(sound[q]) : sound[q]; }
  return s;
}

// ---- the screen's side
const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
// between two head positions: straight line for the place, shortest way for the direction
function blend(a, b, k) {
  const m = mix(a, b, k), n = (v) => { const l = Math.hypot(...v) || 1; return v.map((q) => q / l); }, x = (p, q) => [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]];
  const z = n(m.slice(8, 11)), rx = n(x(m.slice(4, 7), z)), y = x(z, rx); return [...rx, 0, ...y, 0, ...z, 0, m[12], m[13], m[14], 1];
}
export function follow(canvas, gl, deck, kind, take) {
  const q = new URLSearchParams(location.search), fov = (Number(q.get('fov')) || 108) * Math.PI / 180; let goal = null, head = null, rays = [], rig = null, last = 0, state = null, lastAt = 0;
  const apply = (s) => {
    state = s; const now = performance.now();
    Object.assign(deck, { source: s.source, menu: !!s.menu, sitePage: !!s.sites, welcome: !!s.welcome, missionTab: s.tab, passthrough: false, grab: s.grab ? { name: s.grab } : null });
    for (const n in deck.slots) if (s.slots && s.slots[n]) Object.assign(deck.slots[n], s.slots[n]);
    deck.pressed = s.pressed; deck.pressedUntil = s.pressed ? now + 200 : 0; deck.toast = s.cap ? { ...s.cap, from: now, until: now + 1600 } : null;
    if (s.sound) for (const k in s.sound) { try { if (typeof sound[k] === typeof s.sound[k] && !/mic|rate/i.test(k)) sound[k] = s.sound[k]; } catch (e) { /* read only */ } }
    if (take) take(s, deck);
    deck.layout(); for (const n in deck.surfaces) deck.dirty[n] = true; deck.dirty.handles = true;
  };
  const connect = () => {
    const ws = new WebSocket(url('viewer')); ws.onclose = () => setTimeout(connect, 1000);
    ws.onmessage = (e) => {
      let d; try { d = JSON.parse(e.data); } catch (x) { return; }
      if (d.k !== kind) return;
      if (d.t === 's') apply(d);
      else if (d.t === 'p' && d.h && d.h.length === 16) { goal = d.h; rig = d.g; rays = d.r || []; lastAt = performance.now(); if (!head) head = goal; }
    };
  };
  connect();
  const resize = () => { const k = Math.min(2, devicePixelRatio || 1); canvas.width = Math.round(innerWidth * k); canvas.height = Math.round(innerHeight * k); }; addEventListener('resize', resize); resize();
  window.mirrorView = { deck, get state() { return state; }, get head() { return head; }, get goal() { return goal; }, get age() { return performance.now() - lastAt; }, project: null };
  const frame = (time) => {
    requestAnimationFrame(frame); const dt = Math.min(100, time - (last || time)); last = time; if (!goal) return;
    head = blend(head, goal, 1 - Math.exp(-dt / 40));
    if (rig) { const [swing, height, x, z, yaw] = rig, moved = Math.abs(swing - deck.swing) + Math.abs(height - deck.height) > 1e-4; deck.swing = swing; deck.height = height; deck.base = { x, z, yaw }; deck.centred = true; deck.stand(); if (moved) deck.layout(); }
    deck.track(head); deck.setRays(rays.map((r) => ({ hand: r.h, origin: r.o, direction: r.d, hidden: !!r.x })));
    const w = canvas.width, h = canvas.height, projection = M.perspective(2 * Math.atan(Math.tan(fov / 2) / (w / h)), w / h, 0.05, 100), view = M.invert(head);
    deck.refresh(performance.now());
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.clearColor(0.018, 0.026, 0.036, 1); gl.clear(gl.COLOR_BUFFER_BIT);
    deck.draw([{ x: 0, y: 0, w, h, eye: 'left', projection, view }]);
  };
  requestAnimationFrame(frame);
}
