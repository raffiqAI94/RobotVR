// The physical robot in the headset (VR or mixed reality). It IS the simulator's cockpit (Deck, xr.js): same places, handles,
// menu and button bar. Only the pictures and what the panels say come from the robot, and every button goes through
// real.js, so nothing here talks to a robot by itself. The simulator's own link is never opened on this page.
//   left stick   drive            left stick press  STOP      left Y   put everything back in line
//   right A      Enable drive     right B           STOP      right grip on a panel moves it, right stick zooms the PTZ
//   trigger      press what the ray points at
import { M } from './mat.js';
import { store } from './net.js';
import { Deck, MOVABLE, AIM_FLOOR, makeContext, shape, clamp, wrap, headsetSupport } from './xr.js';
import * as R from './realpanels.js';

export const xrSupport = headsetSupport;
const RAD = Math.PI / 180, FRONT_HFOV = 96;          // how wide the body cameras look (degrees); their makers' figure is not known, set by eye
const MAIN = { x: 0, y: 0, w: 1920, h: 1080 }, MON = { x: 1920, y: 0, w: 1280, h: 720 }, AW = 3200, AH = 1080;
const words = (s) => String(s || '').replace(/_/g, ' ').toLowerCase();

class RealDeck extends Deck {
  constructor(gl, api, passthrough) {
    super(gl, passthrough); this.api = api; this.main = 0; this.stamp = ''; this.aim = null; this.zoomWish = null;
    const a = this.atlas = Object.assign(document.createElement('canvas'), { width: AW, height: AH }); a.displayWidth = AW; a.displayHeight = AH;
    const v = FRONT_HFOV / 2, half = Math.atan(Math.tan(v * RAD) * 9 / 16) / RAD;
    store.video = { w: AW, h: AH, layout: { pano: { ...MAIN, az: [-v, v], el: [half, -half] }, ptz: MON } };
    store.state = { hdg: 0, assets: [] }; store.frame = null;
  }
  get reach() { return 45; }                 // one camera straight ahead: beyond its edge there is nothing, so the whole view comes along
  get swings() { return false; }
  get names() { return { map: 'Map', mission: 'Control', monitor: 'Camera', context: 'Status', assistant: 'Guidance' }; }
  get why() { return this.api.PTZ_WORDS[this.api.view().ptz.status] || ''; }
  ownPainters(ui) {
    const V = () => this.api.view();
    return {
      status: (c, w, h) => R.drawStatus(c, w, h, V()), map: (c, w, h) => R.drawMap(c, w, h, V(), this.api.drawTop),
      mission: (c, w, h) => R.drawControl(c, w, h, V(), ui('mission'), this.api.LABEL), monitor: (c, w, h) => R.drawMonitor(c, w, h, V(), this.source, this.why),
      bar: (c, w, h) => R.drawBar(c, w, h, V(), ui('bar'), this.source), context: (c, w, h) => R.drawCondition(c, w, h, V(), words),
      assistant: (c, w, h) => R.drawLog(c, w, h, V()), menu: (c, w, h) => R.drawMenu(c, w, h, V(), ui('menu'), this), float: () => [], welcome: (c, w, h) => R.drawWelcome(c, w, h),
      caption: (c, w, h, now) => { if (this.toast && now > this.toast.until) this.toast = null; this.captionOn = R.drawCaption(c, w, h, V().notice || (this.main === 1 ? 'Rear view · the stick still drives nose-forward' : '') || (this.toast && this.toast.text)); },
    };
  }
  // A flat camera picture seen from its own lens: straight lines stay straight, and it sits where it really looks.
  buildPano() {
    if (this.pano) return;
    const t = MAIN, n = 40, th = Math.tan(FRONT_HFOV / 2 * RAD), tv = th * 9 / 16, verts = [], idx = [], U = (k) => (t.x + 1 + k * (t.w - 2)) / AW, W = (k) => (t.y + 1 + k * (t.h - 2)) / AH;
    for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) {
      const x = (2 * i / n - 1) * th, y = (1 - 2 * j / n) * tv, l = Math.hypot(x, y, 1); verts.push(x / l, y / l, -1 / l, U(i / n), W(j / n));
      if (i < n && j < n) { const k = j * (n + 1) + i; idx.push(k, k + n + 1, k + 1, k + 1, k + n + 1, k + n + 2); }
    }
    this.pano = { mesh: this.mesh(verts, idx), az: [-FRONT_HFOV / 2, FRONT_HFOV / 2], el: [Math.atan(tv) / RAD, -Math.atan(tv) / RAD], full: false, range: [U(0), W(0), U(1) - U(0), W(1) - W(0)] };
  }
  monitorCam() { return this.source === 'rear' ? 1 : this.source === 'front' ? 0 : 2; }
  refresh(now) {
    const v = this.api.view(), mon = this.monitorCam(), seen = [this.main, mon], key = [this.main, this.source, ...seen.map((i) => this.api.cams[i].shown), ...seen.map((i) => v.cams[i].stale)].join();
    store.connected = v.linkUp; store.robot = v.live; store.frameAt = v.cams[this.main].stale ? 0 : performance.now();
    if (key !== this.stamp) {
      this.stamp = key; const g = this.atlas.getContext('2d'); g.fillStyle = '#070b10'; g.fillRect(0, 0, AW, AH);
      const put = (i, t, size) => {
        const img = this.api.images[i], c = v.cams[i]; if (!c.has || img.width <= 16) return;
        const k = Math.min(t.w / img.width, t.h / img.height), w = img.width * k, h = img.height * k; g.drawImage(img, t.x + (t.w - w) / 2, t.y + (t.h - h) / 2, w, h);
        if (c.stale) { g.fillStyle = 'rgba(5,8,12,.62)'; g.fillRect(t.x, t.y, t.w, t.h); g.fillStyle = '#ff7079'; g.font = '800 ' + size + 'px system-ui'; g.textAlign = 'center'; g.fillText('FROZEN PICTURE', t.x + t.w / 2, t.y + t.h / 2); }
      };
      put(this.main, MAIN, 96); put(mon, MON, 72);
      if (this.main === 1) { g.fillStyle = 'rgba(5,9,13,.8)'; g.fillRect(810, 30, 300, 78); g.fillStyle = '#ffc58a'; g.font = '800 45px system-ui'; g.textAlign = 'center'; g.fillText('REAR VIEW', 960, 86); }
      store.frame = this.atlas; store.frameSeq++;
    }
    if (v.pin && !this.isOpen('mission')) this.slots.mission.open = true;       // the code keypad must be in view
    super.refresh(now);
  }
  cycleSource(to) {
    const other = this.main === 0 ? 'rear' : 'front', list = ['ptz', 'thermal', other];
    this.source = to === 'other' ? other : to && list.includes(to) ? to : list[(list.indexOf(this.source) + 1) % list.length];
    const v = this.api.view(), want = this.source === 'thermal' ? 'thermal' : 'visible';
    if (this.source === 'ptz' || this.source === 'thermal') {
      if (v.ptz.status === 'ok' && v.ptz.source !== want) {
        if (v.control.you) this.api.actions.ptzSource(want); else { this.source = v.ptz.source === 'thermal' ? 'thermal' : 'ptz'; this.say('Take control to switch the inspection camera'); }
      }
    }
    this.dirty.monitor = this.dirty.bar = true;
  }
  say(text) { const now = performance.now(); this.toast = { text, role: 'toast', from: now, until: now + 3200 }; this.dirty.caption = true; }
  press(ray, hooks) {
    const hit = ray && ray.hit, a = this.api.actions; if (!hit || !hit.id || hit.id === 'pick') return false;
    const id = hit.id;
    this.pressed = { surface: hit.surface, id }; this.pressedUntil = performance.now() + 180; setTimeout(() => { this.dirty[hit.surface] = true; }, 200);
    if (id === 'begin') this.welcome = false; else if (id === 'halt') a.stop(); else if (id === 'take') a.take(); else if (id === 'enable') a.enable();
    else if (id.startsWith('cmd:')) a.command(id.slice(4)); else if (id.startsWith('pin:')) a.pin(id.slice(4)); else if (id.startsWith('speed:')) a.speed(Number(id.slice(6)));
    else if (id === 'snapshot') a.photo(); else if (id === 'source') this.cycleSource(); else if (id.startsWith('src:')) this.cycleSource(id.slice(4));
    else if (id.startsWith('main:')) { this.main = Number(id.slice(5)); if (this.source === 'rear' || this.source === 'front') this.source = this.main === 0 ? 'rear' : 'front'; this.menu = false; }
    else if (id === 'menu') this.menu = !this.menu; else if (id.startsWith('grab:')) return false;
    else if (id.startsWith('close:')) { this.slots[id.slice(6)].open = false; this.save(); }
    else if (id.startsWith('panel:')) { const s = this.slots[id.slice(6)]; s.open = !s.open; this.save(); }
    else if (id === 'reset') this.resetLayout(); else if (id === 'recentre') { hooks.recentre(); this.menu = false; }
    else if (id === 'help') { this.menu = false; this.welcome = true; } else if (id === 'switch') a.switchRobot(); else if (id === 'exit') hooks.exit();
    for (const name in this.surfaces) this.dirty[name] = true;
    return true;
  }
  // STOP stays in reach over everything: with the menu or the welcome card open the bar can still be pressed.
  setRays(rays) {
    super.setRays(rays);
    if (!this.menu && !this.welcome) return;
    for (const ray of rays) {
      const top = this.pickQuad(this.models[this.welcome ? 'welcome' : 'menu'], ray.origin, ray.direction); if (top) continue;
      const hit = this.pickQuad(this.models.bar, ray.origin, ray.direction); if (!hit) continue;
      const px = hit.u * 1240, py = hit.v * 150, b = (this.hits.bar || []).find((k) => k.id === 'halt' && px >= k.x && px <= k.x + k.w && py >= k.y && py <= k.y + k.h);
      if (b) { ray.hit = { ...hit, surface: 'bar', name: 'bar', id: 'halt', panel: this.slots.bar }; ray.free = false; }
    }
  }
  // The inspection camera looks where the raised right hand points; only for the operator in control, and only when the
  // robot side allows it (it checks both again).
  steerPtz(time, right, zoom) {
    const v = this.api.view(), ok = v.control.you && v.ptz.control && v.ptz.status === 'ok' && (this.source === 'ptz' || this.source === 'thermal') && !this.menu && !this.welcome && !this.grab;
    if (!ok) { this.aim = null; this.zoomWish = null; return; }
    if (zoom) this.zoomWish = clamp((this.zoomWish == null ? v.ptz.zoom || 1 : this.zoomWish) * (1 + zoom * 0.012), 1, 25); 
    if (time - (this.aimAt || 0) < 200) return;
    this.aimAt = time; const z = this.zoomWish; this.zoomWish = zoom ? this.zoomWish : null;
    let aim = null;
    if (this.main === 0 && right && right.free && this.covers(right.az, right.el) && right.el > AIM_FLOOR && this.aimFree(right)) aim = { az: right.az, el: right.el };
    const moved = aim && (!this.aim || Math.abs(wrap(aim.az - this.aim.az)) > 1.5 || Math.abs(aim.el - this.aim.el) > 1.5);
    if (aim && moved) this.aim = aim;
    if (moved || z != null) this.api.actions.ptzGoto(moved ? aim.az : undefined, moved ? aim.el : undefined, z == null ? undefined : z);
  }
}

export async function startRealXR(canvas, mode, api, onEnd) {
  const session = await navigator.xr.requestSession(mode, { optionalFeatures: ['local-floor'] });
  const gl = makeContext(canvas), passthrough = mode === 'immersive-ar' && session.environmentBlendMode !== 'opaque', deck = new RealDeck(gl, api, passthrough);
  const native = XRWebGLLayer.getNativeFramebufferScaleFactor ? XRWebGLLayer.getNativeFramebufferScaleFactor(session) : 1;
  const layer = new XRWebGLLayer(session, gl, { framebufferScaleFactor: Math.min(1.3, native), alpha: true, antialias: true });
  if ('fixedFoveation' in layer) layer.fixedFoveation = 0.3;
  session.updateRenderState({ baseLayer: layer });
  let space; try { space = await session.requestReferenceSpace('local-floor'); deck.floorSpace = true; } catch (e) { space = await session.requestReferenceSpace('local'); deck.floorSpace = false; }
  const held = new Map(); let headMatrix = null, ended = false, moving = false, wasWorn = false;
  let exiting = false; window.liveopsDeck = deck;
  session.addEventListener('visibilitychange', () => { if (session.visibilityState === 'hidden') deck.auto.drop(); else if (session.visibilityState === 'visible' && deck.auto.state === 'off') deck.auto.begin(); });
  space.addEventListener('reset', () => deck.auto.begin());
  const hooks = { recentre: () => { if (headMatrix) deck.realign(headMatrix); }, exit: () => { exiting = true; session.end(); } };
  session.addEventListener('select', (e) => { if (!deck.worn) return; const ray = deck.rays.find((r) => r.source === e.inputSource); if (ray) deck.press(ray, hooks); });
  session.addEventListener('end', () => { if (ended) return; ended = true; deck.endGrab(); api.actions.stick(null); onEnd && onEnd(exiting); });
  api.endSession = () => { exiting = true; session.end(); };
  const frame = (time, f) => {
    if (ended) return;
    session.requestAnimationFrame(frame);
    try { render(time, f); } catch (error) { console.error(error); api.actions.stop(); session.end(); }
  };
  const render = (time, f) => {
    const pose = f.getViewerPose(space), worn = deck.autoCentre(time, pose ? pose.transform.matrix : null, moving);
    // Taken off, or lost and being lined up again, while drive is enabled: the robot stops, and it has to be enabled again
    // (with the stick let go). A stick that is still pushed never starts it by itself.
    if ((worn.off || (wasWorn && !deck.worn)) && api.view().armed) api.actions.stop();
    wasWorn = deck.worn;
    if (!pose) { api.actions.stick(0, 0); api.sendFrame(); return; }        // the head is not tracked: the stick counts as released
    headMatrix = pose.transform.matrix; if (!deck.centred) deck.realign(headMatrix, true); deck.track(headMatrix);
    const rays = []; let stick = null, zoom = 0, grip = null;
    for (const source of session.inputSources) {
      const p = source.targetRaySpace && f.getPose(source.targetRaySpace, space);
      if (p) { const m = p.transform.matrix; rays.push({ source, hand: source.handedness, origin: [m[12], m[13], m[14]], direction: [-m[8], -m[9], -m[10]] }); }
      const pad = source.gamepad; if (!pad) continue;
      const now = pad.buttons.map((b) => b.pressed), before = held.get(source) || [], edge = (k) => now[k] && !before[k]; held.set(source, now);
      if (source.handedness === 'left') {
        if (pad.axes.length >= 4) stick = [shape(-pad.axes[3]), shape(-pad.axes[2])];
        if (edge(3)) api.actions.stop();
        if (edge(5)) deck.realign(headMatrix);
      } else {
        if (edge(4) && deck.worn) api.actions.enable();
        if (edge(5) || edge(3)) api.actions.stop();
        const y = pad.axes.length >= 4 ? pad.axes[3] : 0;
        grip = { down: edge(1), up: !now[1] && before[1], held: now[1], stick: Math.abs(y) > 0.2 ? y : 0 };
        if (!deck.grab && Math.abs(y) > 0.25) zoom = -y;
      }
    }
    // A controller that drops out means 'released' (the robot side also has its dead-man). The drive stream follows the headset's frames.
    if (!deck.worn) { stick = null; zoom = 0; }
    moving = !!stick && !!(stick[0] || stick[1]);
    api.actions.stick(stick ? stick[0] : 0, stick ? stick[1] : 0); api.sendFrame();
    deck.setRays(rays);
    const right = rays.find((r) => r.hand === 'right');
    if (grip && right) {
      if (grip.down && right.hit && MOVABLE.includes(right.hit.name)) deck.startGrab(right.hit.name, right); else if (deck.grab && grip.held) deck.dragTo(right, grip.stick);
      if (grip.up) deck.endGrab();
    } else if (deck.grab) deck.endGrab();
    deck.steerPtz(time, deck.worn ? right : null, zoom);
    deck.refresh(performance.now());
    gl.bindFramebuffer(gl.FRAMEBUFFER, layer.framebuffer);
    gl.clearColor(passthrough ? 0 : 0.018, passthrough ? 0 : 0.026, passthrough ? 0 : 0.036, passthrough ? 0 : 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    deck.draw(pose.views.map((view) => { const vp = layer.getViewport(view); return { x: vp.x, y: vp.y, w: vp.width, h: vp.height, eye: view.eye, projection: view.projectionMatrix, view: view.transform.inverse.matrix }; }));
  };
  session.requestAnimationFrame(frame);
  return session;
}

// Desktop preview (?simxr=1 | vr | ar, &welcome=0): drag to look, the mouse is the pointing ray, click presses.
export function startRealPreview(canvas, api) {
  const params = new URLSearchParams(location.search), gl = makeContext(canvas), deck = new RealDeck(gl, api, params.get('simxr') === 'ar'), fov = (Number(params.get('fov')) || 100) * RAD;
  let az = Number(params.get('az')) || 0, el = Number(params.get('el')) || 0, drag = null, mouse = null;
  if (params.get('welcome') === '0') deck.welcome = false;
  deck.recentre(M.trs(0, 1.5, 0));
  const hooks = { recentre: () => { az = 0; el = 0; deck.realign(); }, exit: () => { location.search = ''; } };
  const resize = () => { canvas.width = innerWidth; canvas.height = innerHeight; }; addEventListener('resize', resize); resize();
  canvas.addEventListener('pointerdown', (e) => { drag = { x: e.clientX, y: e.clientY, moved: 0 }; });
  addEventListener('pointerup', () => { if (drag && drag.moved < 4 && deck.rays[0]) deck.press(deck.rays[0], hooks); drag = null; });
  addEventListener('pointermove', (e) => { mouse = [e.clientX, e.clientY]; if (!drag) return; drag.moved += Math.abs(e.clientX - drag.x) + Math.abs(e.clientY - drag.y); az -= (e.clientX - drag.x) * 0.18; el = clamp(el + (e.clientY - drag.y) * 0.18, -75, 75); drag.x = e.clientX; drag.y = e.clientY; });
  // for tests: aim a real ray at a button and pull the trigger
  const pressId = (id, surface) => {
    const name = surface || Object.keys(deck.hits).find((n) => (deck.hits[n] || []).some((b) => b.id === id)), b = name && (deck.hits[name] || []).find((k) => k.id === id);
    if (!b) return 'no button';
    const cv = deck.surfaces[name].canvas, p = M.point(M.mul(deck.rig, deck.models[name]), [(b.x + b.w / 2) / cv.width - 0.5, 0.5 - (b.y + b.h / 2) / cv.height, 0]), o = [0.15, 1.35, 0], d = p.map((v, i) => v - o[i]), n = Math.hypot(...d);
    deck.setRays([{ hand: 'right', origin: o, direction: d.map((v) => v / n), hidden: true }]); const hit = deck.rays[0].hit; deck.press(deck.rays[0], hooks); return hit ? hit.id : null;
  };
  window.realPreview = { deck, api, pressId, look: (a, e) => { az = a; el = e; } };
  const frame = (time) => {
    requestAnimationFrame(frame);
    const w = canvas.width, h = canvas.height, projection = M.perspective(2 * Math.atan(Math.tan(fov / 2) / (w / h)), w / h, 0.05, 100), head = M.trs(0, 1.5, 0, -az * RAD, el * RAD), view = M.invert(head);
    deck.track(head);
    if (mouse) { const nx = mouse[0] / innerWidth * 2 - 1, ny = 1 - mouse[1] / innerHeight * 2, inv = M.invert(M.mul(projection, view)), n = M.point4(inv, [nx, ny, -1]), q = M.point4(inv, [nx, ny, 1]), d = [q[0] - n[0], q[1] - n[1], q[2] - n[2]], l = Math.hypot(...d);
      deck.setRays([{ hand: 'right', origin: n, direction: d.map((k) => k / l), hidden: true }]); }
    api.sendFrame(); deck.refresh(performance.now());
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.clearColor(0.018, 0.026, 0.036, 1); gl.clear(gl.COLOR_BUFFER_BIT);
    deck.draw([{ x: 0, y: 0, w, h, eye: 'left', projection, view }]);
  };
  requestAnimationFrame(frame);
}
