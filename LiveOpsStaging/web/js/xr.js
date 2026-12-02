// Headset view (Quest 3 browser, WebXR): the operator sits on the robot.
//
// The robot streams a surround picture that is fixed to its body. The headset wraps it around the operator, so
// looking around is done by the headset itself, instantly, with no camera to wait for. A dashboard of panels sits
// below the horizon like a vehicle's: map, mission, the inspection camera's monitor, the selected asset, the assistant.
// Left stick drives the robot like a vehicle. Point and pull the trigger to select equipment or press a button.
import { store, on, send, tell, report, act, tile } from './net.js';
import { M } from './mat.js';
import * as P from './panels.js';
import { health } from './net.js';
import { AutoCentre, Dwell } from './centre.js';
import { share, follow } from './mirror.js';
import { sound, talkDown, talkUp, stopTalking, stopSpeaking, ask, setGuide, caption } from './voice.js';

const RAD = Math.PI / 180;
const FAR = 40;                       // the surround picture sits on a sphere this far away: in effect at infinity
const TAG_R = 8, TAG_SPAN = 16.5, TAG_PX = [760, 104], TAGS = 9;
// Mixed reality shows the site as a wide window and leaves the room visible around it.
const WINDOW = { az: [-62, 62], el: [30, -34] };
// Cockpit panels: direction from the operator's resting head position (degrees), distance and size in metres,
// texture size in pixels, and how many rendered frames pass between repaints.
export const PANELS = {
  status: { az: 0, el: 25, dist: 2.2, w: 1.6, h: 0.16, px: [1280, 128], every: 10 },
  map: { az: 0, el: -32, dist: 1.05, w: 0.38, h: 0.38, px: [840, 840], every: 12 },
  mission: { az: 0, el: -32, dist: 1.05, w: 0.50, h: 0.4565, px: [920, 840], every: 14 },
  monitor: { az: 0, el: -29.5, dist: 1.05, w: 0.62, h: 0.349, px: [1240, 698], every: 16 },
  bar: { az: 0, el: -42.6, dist: 1.05, w: 0.57, h: 0.069, px: [1240, 150], every: 30 },
  context: { az: 0, el: -32, dist: 1.05, w: 0.50, h: 0.4565, px: [920, 840], every: 9 },
  assistant: { az: 0, el: -32, dist: 1.05, w: 0.42, h: 0.42, px: [840, 840], every: 13 },
  caption: { az: 0, el: -10.5, dist: 1.6, w: 0.9, h: 0.11, px: [1100, 134], every: 8 },
  menu: { az: 0, el: 0, dist: 1.3, w: 0.9, h: 0.9, px: [1200, 1200], every: 12 },
  welcome: { az: 0, el: 1, dist: 1.5, w: 1.3, h: 0.6175, px: [1600, 760], every: 60 },
};
// The dashboard row is laid out by the angle each panel really takes up at its height, with a small gap between.
{
  const half = (p) => Math.atan(p.w / 2 / (p.dist * Math.cos(p.el * RAD))) / RAD, gap = 2.5;
  let edge = half(PANELS.monitor);
  for (const [right, left] of [['context', 'mission'], ['assistant', 'map']]) {
    const reach = Math.max(half(PANELS[right]), half(PANELS[left]));
    PANELS[right].az = edge + gap + half(PANELS[right]); PANELS[left].az = -(edge + gap + half(PANELS[left]));
    edge += gap + 2 * reach;
  }
}
const PRESSABLE = ['mission', 'context', 'assistant', 'bar'];
// Panels the operator can move, resize, close and reopen. The console bar and the status bar stay where they are.
export const MOVABLE = ['map', 'mission', 'monitor', 'context', 'assistant'];
const NAMES = { map: 'Map', mission: 'Mission', monitor: 'Camera', context: 'Asset', assistant: 'Assistant' };
const HANDLE = { w: 0.34, h: 0.04, px: [640, 76] }, FLOAT = { dist: 3.2, w: 1.2, h: 0.8, px: [720, 480] };
const SOURCES = ['ptz', 'thermal', 'uav'], LAYOUT_KEY = 'liveops.cockpit.v2';
export const wrap = (d) => ((((d + 180) % 360) + 360) % 360) - 180;
export const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
// The inspection camera follows the right hand only while the hand is raised to point into the site: a hand resting low
// leaves it looking straight ahead (the robot returns it there by itself when no aim arrives).
export const AIM_FLOOR = -20;

const VERT = `#version 300 es
in vec3 aPos; in vec2 aUV; uniform mat4 uMVP; uniform mat4 uModel; uniform vec4 uUV; out vec2 vUV; out vec3 vWorld;
void main(){ vUV = aUV * uUV.xy + uUV.zw; vWorld = (uModel * vec4(aPos, 1.0)).xyz; gl_Position = uMVP * vec4(aPos, 1.0); }`;
const FRAG_TEX = `#version 300 es
precision mediump float; in vec2 vUV; uniform sampler2D uTex; uniform float uAlpha; out vec4 o;
void main(){ o = texture(uTex, vUV) * uAlpha; }`;
const FRAG_COLOR = `#version 300 es
precision mediump float; uniform vec4 uColor; out vec4 o; void main(){ o = uColor; }`;
// The surround picture: uColor is the part of the texture the mesh covers, so the edges can fade out softly.
const FRAG_PANO = `#version 300 es
precision highp float; in vec2 vUV; uniform sampler2D uTex; uniform vec4 uColor; uniform float uAlpha; out vec4 o;
void main(){
  vec2 l = (vUV - uColor.xy) / uColor.zw;
  float e = smoothstep(0.0, 0.035, min(min(l.x, 1.0 - l.x), min(l.y, 1.0 - l.y)));
  o = vec4(texture(uTex, vUV).rgb, 1.0) * e * uAlpha;
}`;
// The VR focus window: a patch of the sphere placed from this frame's own centre, sharp, fading into the surround at its edges.
const VERT_FOCUS = `#version 300 es
in vec3 aPos; uniform mat4 uMVP; uniform vec4 uBox; uniform vec4 uUV; out vec2 vUV; out vec2 vST;
void main(){
  float az = radians(mix(uBox.x, uBox.y, aPos.x)), el = radians(mix(uBox.z, uBox.w, aPos.y));
  vUV = uUV.xy + aPos.xy * uUV.zw; vST = aPos.xy;
  gl_Position = uMVP * vec4(cos(el) * sin(az), sin(el), -cos(el) * cos(az), 1.0);
}`;
const FRAG_FOCUS = `#version 300 es
precision highp float; in vec2 vUV; in vec2 vST; uniform sampler2D uTex; uniform float uAlpha; out vec4 o;
void main(){ float e = smoothstep(0.0, 0.06, min(min(vST.x, 1.0 - vST.x), min(vST.y, 1.0 - vST.y))); o = vec4(texture(uTex, vUV).rgb, 1.0) * e * uAlpha; }`;
const FRAG_FLOOR = `#version 300 es
precision highp float; in vec3 vWorld; uniform vec4 uColor; out vec4 o;
void main(){
  vec2 g = abs(fract(vWorld.xz - 0.5) - 0.5) / fwidth(vWorld.xz);
  float line = 1.0 - min(min(g.x, g.y), 1.0), d = length(vWorld.xz);
  float a = (line * 0.3 + smoothstep(0.03, 0.0, abs(d - 1.1)) * 0.55) * smoothstep(9.0, 1.2, d);
  o = vec4(uColor.rgb * a, a);
}`;

// The cockpit. The physical robot's headset view (realxr.js) is this same class with its own painters and data.
export class Deck {
  constructor(gl, passthrough) {
    this.gl = gl; this.passthrough = passthrough; this.frameCount = 0;
    this.rig = M.identity(); this.rigInverse = M.identity(); this.height = 1.5; this.centred = false;
    this.head = [0, 1.5, 0]; this.gaze = { yaw: 0, pitch: 0 };
    this.rays = []; this.hover = null; this.pressed = null; this.pressedUntil = 0; this.dirty = {};
    this.source = 'ptz'; this.menu = false; this.welcome = true; this.captionOn = false; this.missionTab = 'list';
    this.slots = {}; this.grab = null; this.toast = null; this.floatModel = null; this.handles = {};
    let saved = {}; try { saved = JSON.parse(localStorage.getItem(LAYOUT_KEY) || '{}'); } catch (e) { /* private mode */ }
    for (const name of MOVABLE) { const p = PANELS[name], k = saved[name] || {}; this.slots[name] = { az: k.az ?? p.az, el: k.el ?? p.el, scale: k.scale ?? 1, open: k.open ?? true }; }
    this.auto = new AutoCentre(); this.swing = 0; this.base = { x: 0, z: 0, yaw: 0 }; this.dwell = { step: new Dwell(1000), height: new Dwell(1500), turn: new Dwell(1200), swing: new Dwell(1200), home: new Dwell(1200) }; this.followAt = 0;
    this.tags = []; this.videoSeq = -1; this.panoKey = ''; this.pano = null; this.lastAlert = '';
    this.tex = this.program(VERT, FRAG_TEX); this.color = this.program(VERT, FRAG_COLOR);
    this.panoProgram = this.program(VERT, FRAG_PANO); this.floor = this.program(VERT, FRAG_FLOOR); this.focusProgram = this.program(VERT_FOCUS, FRAG_FOCUS);
    this.aniso = gl.getExtension('EXT_texture_filter_anisotropic');
    this.meshes = {
      quad: this.mesh([-0.5, 0.5, 0, 0, 0, 0.5, 0.5, 0, 1, 0, -0.5, -0.5, 0, 0, 1, 0.5, -0.5, 0, 1, 1], [0, 2, 1, 1, 2, 3]),
      ground: this.mesh([-12, 0, -12, 0, 0, 12, 0, -12, 1, 0, -12, 0, 12, 0, 1, 12, 0, 12, 1, 1], [0, 2, 1, 1, 2, 3]),
      line: this.mesh([0, 0, 0, 0, 0, 0, 0, -1, 0, 0], [0, 1]),
      focus: (() => { const v = [], ix = [], X = 64, Y = 36; for (let j = 0; j <= Y; j++) for (let i = 0; i <= X; i++) { v.push(i / X, j / Y, 0, 0, 0); if (i < X && j < Y) { const k = j * (X + 1) + i; ix.push(k, k + X + 1, k + 1, k + 1, k + X + 1, k + X + 2); } } return this.mesh(v, ix); })(),
    };
    this.videoTexture = this.texture(false);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([6, 9, 13, 255]));
    const ui = (name) => ({ hover: this.hover && this.hover.surface === name ? this.hover.id : null, pressed: this.pressed && this.pressed.surface === name && performance.now() < this.pressedUntil ? this.pressed.id : null });
    const painters = {
      status: (c, w, h, now) => P.drawStatus(c, w, h, store, now),
      map: (c, w, h, now) => P.drawMapPanel(c, w, h, store, now),
      mission: (c, w, h) => P.drawMission(c, w, h, store, { ...ui('mission'), tab: this.missionTab }),
      monitor: (c, w, h) => P.drawMonitor(c, w, h, store, this.source),
      bar: (c, w, h) => P.drawBar(c, w, h, store, ui('bar'), this.source),
      context: (c, w, h) => P.drawContext(c, w, h, store, ui('context')),
      assistant: (c, w, h) => P.drawAssistant(c, w, h, store, ui('assistant'), sound),
      caption: (c, w, h, now) => { if (this.toast && now > this.toast.until) this.toast = null; this.captionOn = P.drawCaption(c, w, h, store, sound, caption(now) || this.toast); },
      menu: (c, w, h) => P.drawMenu(c, w, h, store, ui('menu'), this),
      float: (c, w, h) => P.drawFloat(c, w, h, store, ui('float')),
      welcome: (c, w, h) => P.drawWelcome(c, w, h, store),
    };
    Object.assign(painters, this.ownPainters(ui));
    this.surfaces = {}; this.hits = {}; let phase = 0;
    for (const name in PANELS) {
      const p = PANELS[name], canvas = Object.assign(document.createElement('canvas'), { width: p.px[0], height: p.px[1] });
      this.surfaces[name] = { canvas, texture: this.texture(true), paint: painters[name], every: p.every, phase: phase += 3 };
      this.dirty[name] = true;
    }
    const floatCanvas = Object.assign(document.createElement('canvas'), { width: FLOAT.px[0], height: FLOAT.px[1] });
    this.surfaces.float = { canvas: floatCanvas, texture: this.texture(true), paint: painters.float, every: 9, phase: 1 }; this.dirty.float = true;
    this.tagCanvas = Object.assign(document.createElement('canvas'), { width: TAG_PX[0], height: TAG_PX[1] * TAGS });
    this.tagTexture = this.texture(true);
    this.handleCanvas = Object.assign(document.createElement('canvas'), { width: HANDLE.px[0], height: HANDLE.px[1] * MOVABLE.length });
    this.handleTexture = this.texture(true); this.dirty.handles = true;
    this.layout();
  }
  drawWorld() { }                        // into the picture, behind the panels
  drawFeed() { return false; }           // the centre monitor's picture, when it is not a camera tile
  ownPainters() { return {}; }          // another robot's cockpit paints its own panels
  get names() { return NAMES; }
  get handsFree() { return sound.handsFree; }
  isOpen(name) { return !this.slots[name] || this.slots[name].open; }
  save() { try { localStorage.setItem(LAYOUT_KEY, JSON.stringify(this.slots)); } catch (e) { /* private mode */ } }
  resetLayout() { for (const name of MOVABLE) { const p = PANELS[name]; this.slots[name] = { az: p.az, el: p.el, scale: 1, open: true }; } this.layout(); this.save(); }

  // Where a panel hangs: on a sphere around the resting head position, turned to face it squarely.
  place(az, el, dist, w, h) {
    const a = az * RAD, e = el * RAD;
    return M.trs(dist * Math.cos(e) * Math.sin(a), this.height + dist * Math.sin(e), -dist * Math.cos(e) * Math.cos(a), -a, e, w, h, 1);
  }
  layout() {
    this.models = {}; this.handles = {};
    for (const name in PANELS) {
      const p = PANELS[name], slot = this.slots[name], k = slot ? slot.scale : 1, az = (slot ? slot.az : p.az) + this.swing, el = slot ? slot.el : p.el;
      this.models[name] = this.place(az, el, p.dist, p.w * k, p.h * k);
      // the handle rides on the panel's top edge, in the panel's own plane
      if (slot) this.handles[name] = M.mul(this.place(az, el, p.dist, 1, 1), M.trs(0, p.h * k / 2 + HANDLE.h / 2 + 0.006, 0, 0, 0, HANDLE.w, HANDLE.h, 1));
    }
  }
  // where a panel hangs now, for the cursor that lies on it
  hung(name) { const p = this.slots[name] || PANELS[name]; return { az: p.az + this.swing, el: p.el }; }
  // Moving a panel: it follows the pointing hand around the operator; the stick makes it larger or smaller.
  startGrab(name, ray) { const slot = this.slots[name]; if (!slot) return false; this.grab = { name, az: slot.az - ray.az, el: slot.el - ray.el }; this.dirty.handles = true; return true; }
  dragTo(ray, stick) {
    const g = this.grab, slot = g && this.slots[g.name]; if (!slot) return;
    slot.az = clamp(wrap(ray.az + g.az), -150, 150); slot.el = clamp(ray.el + g.el, -62, 38);
    if (Math.abs(stick) > 0.2) slot.scale = clamp(slot.scale * (1 - stick * 0.02), 0.6, 1.8);
    this.layout();
  }
  endGrab() { if (this.grab) { this.grab = null; this.dirty.handles = true; this.save(); } }

  // ----- GL helpers
  program(vs, fs) {
    const gl = this.gl, p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    gl.bindAttribLocation(p, 0, 'aPos'); gl.bindAttribLocation(p, 1, 'aUV'); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const u = {}; for (const name of ['uMVP', 'uModel', 'uUV', 'uTex', 'uAlpha', 'uColor', 'uBox']) u[name] = gl.getUniformLocation(p, name);
    return { p, u };
  }
  mesh(vertices, indices) {
    const gl = this.gl, vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(vertices), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 20, 0);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 20, 12);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(indices), gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    return { vao, count: indices.length };
  }
  texture(mip) {
    const gl = this.gl, t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, mip ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
    if (mip && this.aniso) gl.texParameterf(gl.TEXTURE_2D, this.aniso.TEXTURE_MAX_ANISOTROPY_EXT, 8);
    return t;
  }

  // ----- the surround picture: part of a sphere whose texture coordinates follow the pano tile of the atlas
  buildPano() {
    const t = tile('pano'), v = store.video;
    const key = t && t.az ? [t.x, t.y, t.w, t.h, t.az, t.el, v.w, v.h, this.passthrough].join() : '';
    if (key === this.panoKey) return; this.panoKey = key; this.pano = null;
    if (!key) return;
    const az = this.passthrough ? [Math.max(t.az[0], WINDOW.az[0]), Math.min(t.az[1], WINDOW.az[1])] : t.az;
    const el = this.passthrough ? [Math.min(t.el[0], WINDOW.el[0]), Math.max(t.el[1], WINDOW.el[1])] : t.el;
    const U = (a) => (t.x + 1 + (a - t.az[0]) / (t.az[1] - t.az[0]) * (t.w - 2)) / v.w, V = (e) => (t.y + 1 + (t.el[0] - e) / (t.el[0] - t.el[1]) * (t.h - 2)) / v.h;
    const across = 96, down = 40, verts = [], idx = [];
    for (let j = 0; j <= down; j++) for (let i = 0; i <= across; i++) {
      const a = az[0] + (az[1] - az[0]) * i / across, e = el[0] + (el[1] - el[0]) * j / down, ar = a * RAD, er = e * RAD;
      verts.push(Math.cos(er) * Math.sin(ar), Math.sin(er), -Math.cos(er) * Math.cos(ar), U(a), V(e));
      if (i < across && j < down) { const k = j * (across + 1) + i; idx.push(k, k + across + 1, k + 1, k + 1, k + across + 1, k + across + 2); }
    }
    const full = az[1] - az[0] >= 359;
    this.pano = { mesh: this.mesh(verts, idx), az, el, full, range: full ? [-1, V(el[0]), 3, V(el[1]) - V(el[0])] : [U(az[0]), V(el[0]), U(az[1]) - U(az[0]), V(el[1]) - V(el[0])] };
  }
  // May the right hand aim the camera now? After a recentre only once it has clearly moved (8°) from where it was.
  aimFree(ray) {
    if (!this.aimHeld) return true;
    if (!this.aimRef) { this.aimRef = { az: ray.az, el: ray.el }; return false; }
    if (Math.abs(wrap(ray.az - this.aimRef.az)) > 8 || Math.abs(ray.el - this.aimRef.el) > 8) { this.aimHeld = false; return true; }
    return false;
  }
  covers(az, el) { const p = this.pano; return !!p && (p.full || (az > p.az[0] && az < p.az[1])) && el < p.el[0] && el > p.el[1]; }

  // ----- per-frame updates
  refresh(now) {
    const gl = this.gl; this.frameCount++;
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE);
    this.buildPano();
    if (store.frame && store.frameSeq !== this.videoSeq) {
      this.videoSeq = store.frameSeq;
      gl.bindTexture(gl.TEXTURE_2D, this.videoTexture); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
      try { gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, store.frame); } catch (e) { /* frame closed between decode and upload */ }
    }
    const st = store.state, alert = st && st.alert && st.alert.active ? st.alert.state : '';
    if (alert !== this.lastAlert) { this.lastAlert = alert; this.dirty.status = this.dirty.context = true; }
    for (const name in this.surfaces) {
      if ((name === 'menu' && !this.menu) || (name === 'welcome' && !this.welcome) || !this.isOpen(name) || (name === 'float' && !this.floatModel)) continue;
      const s = this.surfaces[name];
      if ((this.frameCount + s.phase) % s.every !== 0 && !this.dirty[name]) continue;
      this.dirty[name] = false;
      const c = s.canvas.getContext('2d'); c.setTransform(1, 0, 0, 1, 0, 0);
      const hits = s.paint(c, s.canvas.width, s.canvas.height, now); if (Array.isArray(hits)) this.hits[name] = hits;
      gl.bindTexture(gl.TEXTURE_2D, s.texture); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, s.canvas); gl.generateMipmap(gl.TEXTURE_2D);
    }
    this.placeTags();
    if (this.dirty.handles) {
      this.dirty.handles = false;
      const c = this.handleCanvas.getContext('2d');
      MOVABLE.forEach((name, i) => { c.setTransform(1, 0, 0, 1, 0, i * HANDLE.px[1]); P.drawHandle(c, HANDLE.px[0], HANDLE.px[1], this.names[name], this.grab && this.grab.name === name ? 'grab' : this.hover && this.hover.surface === 'handle' && this.hover.id.endsWith(':' + name) ? (this.hover.id.startsWith('close') ? 'close' : 'hover') : ''); });
      gl.bindTexture(gl.TEXTURE_2D, this.handleTexture); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, this.handleCanvas); gl.generateMipmap(gl.TEXTURE_2D);
    }
    if (this.frameCount % 20 === 0 || this.dirty.tags) {
      this.dirty.tags = false;
      const c = this.tagCanvas.getContext('2d'); c.setTransform(1, 0, 0, 1, 0, 0);
      this.tags.forEach((t, i) => { c.setTransform(1, 0, 0, 1, 0, i * TAG_PX[1]); P.drawTag(c, TAG_PX[0], TAG_PX[1], t.show ? t.a : null); });
      gl.bindTexture(gl.TEXTURE_2D, this.tagTexture); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, this.tagCanvas); gl.generateMipmap(gl.TEXTURE_2D);
    }
  }

  // Equipment labels in the world. Bearings come with the telemetry, the picture is a moment older: correct for
  // any turn the robot made in between so a label never slides off its equipment.
  placeTags() {
    const st = store.state, list = st && this.pano ? (st.assets || []).slice(0, TAGS) : [], turned = st ? wrap(st.hdg - store.pose.hdg) : 0;
    this.tags.length = list.length; const placed = []; let floating = null;
    list.forEach((a, i) => {
      const t = this.tags[i] && this.tags[i].id === a.id ? this.tags[i] : (this.tags[i] = { id: a.id, az: a.az + turned, el: a.el });
      t.az += wrap(a.az + turned - t.az) * 0.25; t.el += (a.el - t.el) * 0.25; t.a = a;
      t.show = (a.d < 40 || a.sel) && this.covers(t.az, t.el + 3);
      if (!t.show) return;
      if (a.sel && st.card && st.card.open) {
        // The selected equipment carries its card beside it, on whichever side has room, kept clear of the dashboard.
        const side = t.az > this.pano.az[1] - 34 ? -1 : 1, caz = t.az + side * 15, cel = clamp(t.el + 5, 2, 24), r = FLOAT.dist;
        floating = M.trs(this.head[0] + r * Math.cos(cel * RAD) * Math.sin(caz * RAD), this.head[1] + r * Math.sin(cel * RAD), this.head[2] - r * Math.cos(cel * RAD) * Math.cos(caz * RAD), -caz * RAD, cel * RAD, FLOAT.w, FLOAT.h, 1);
        t.pill = false;
      } else t.pill = true;
      // Labels of equipment in nearly the same direction step upwards instead of covering each other.
      let lift = 2.6; while (placed.some((p) => Math.abs(wrap(p.az - t.az)) < TAG_SPAN * 0.8 && Math.abs(p.el - (t.el + lift)) < 2.2) && lift < 12) lift += 2.3;
      placed.push({ az: t.az, el: t.el + lift });
      const at = (az, el, r) => [this.head[0] + r * Math.cos(el * RAD) * Math.sin(az * RAD), this.head[1] + r * Math.sin(el * RAD), this.head[2] - r * Math.cos(el * RAD) * Math.cos(az * RAD)];
      const dot = at(t.az, t.el, TAG_R), pill = at(t.az, t.el + lift, TAG_R), width = 2 * TAG_R * Math.tan(TAG_SPAN / 2 * RAD), height = width * TAG_PX[1] / TAG_PX[0];
      t.dot = M.trs(dot[0], dot[1], dot[2], -t.az * RAD, t.el * RAD, 0.11, 0.11, 1);
      t.stem = M.trs(dot[0], (dot[1] + pill[1] - height / 2) / 2, dot[2], -t.az * RAD, t.el * RAD, 0.022, Math.max(0.01, pill[1] - height / 2 - dot[1]), 1);
      t.model = M.trs(pill[0], pill[1], pill[2], -t.az * RAD, (t.el + lift) * RAD, width, height, 1);
      t.row = i;
    });
    // A card opened for something that is not an instrument (scenery) floats straight ahead of where it was picked.
    if (!floating && st && st.card && st.card.open && this.pano && !(st.assets || []).some((a) => a.sel)) {
      const caz = clamp(st.card.az || 0, this.pano.az[0] + 20, this.pano.az[1] - 20) + 15, cel = clamp((st.card.el || 0) + 5, 2, 24), r = FLOAT.dist;
      floating = M.trs(this.head[0] + r * Math.cos(cel * RAD) * Math.sin(caz * RAD), this.head[1] + r * Math.sin(cel * RAD), this.head[2] - r * Math.cos(cel * RAD) * Math.cos(caz * RAD), -caz * RAD, cel * RAD, FLOAT.w, FLOAT.h, 1);
    }
    if (!!floating !== !!this.floatModel) this.dirty.float = true;
    this.floatModel = floating;
  }

  recentre(headMatrix) {
    const fx = -headMatrix[8], fz = -headMatrix[10], yaw = Math.atan2(-fx, -fz);
    this.height = this.floorSpace === false ? headMatrix[13] : clamp(headMatrix[13], 0.95, 1.9);
    this.base = { x: headMatrix[12], z: headMatrix[14], yaw }; this.swing = 0; for (const k in this.dwell) this.dwell[k].clear();
    this.stand(); this.centred = true; this.layout();
  }
  // One action lines everything up on the robot's front, where the operator is looking: the view (the surround picture
  // is drawn in the same frame as the cockpit), every panel back in its home place, and the inspection camera pointing
  // straight ahead. Runs at the start of every headset session and on Recentre (left Y, or the menu).
  realign(headMatrix, quiet) {
    if (headMatrix) this.recentre(headMatrix);
    for (const name of MOVABLE) { const p = PANELS[name], slot = this.slots[name]; slot.az = p.az; slot.el = p.el; slot.scale = 1; }
    this.grab = null; this.menu = this.sitePage = false; this.layout(); this.save();
    this.aimHeld = true; this.aimRef = null;          // the camera stays centred until the hand points somewhere new
    const st = store.state;
    if (st && (st.assets || []).some((a) => a.sel)) send('select', { s: '' });     // a tracked asset would hold the camera
    send('centre');
    const now = performance.now();
    if (!quiet) this.toast = { text: 'Recentred · view, panels and camera face the robot’s front', role: 'toast', from: now, until: now + 3200 };
    for (const name in this.surfaces) this.dirty[name] = true;
    this.dirty.handles = true;
  }

  stand() { this.rig = M.trs(this.base.x, 0, this.base.z, this.base.yaw); this.rigInverse = M.invert(this.rig); }

  // ----- always centred on the person wearing the headset (centre.js). Called every frame, also without a head pose.
  // How far to the side the picture reaches: beyond that there is nothing to look at, so the view comes along.
  get reach() { return this.pano && !this.pano.full ? Math.max(-this.pano.az[0], this.pano.az[1]) + 12 : Infinity; }
  get swings() { return true; }              // the panels may follow the eyes around the picture
  autoCentre(time, headMatrix, driving) {
    const e = this.auto.step(time, headMatrix);
    if (e.off) this.endGrab();
    if (e.align) this.recentre(headMatrix);
    if (e.centred) this.realign(headMatrix, true);
    if (headMatrix) { this.track(headMatrix); if (this.auto.state === 'locked') this.follow(time, headMatrix, driving); }
    return e;
  }
  get worn() { return this.auto.state === 'locked'; }
  // Somebody who steps, sits down, stands up or turns away takes the cockpit along, gently and only once it has lasted.
  // Looking down at the panels never moves anything, and nothing turns while the robot is being driven.
  follow(time, headMatrix, driving) {
    const dt = Math.min(100, Math.max(0, time - this.followAt)); this.followAt = time;
    const k = 1 - Math.exp(-dt / 160), b = this.base, g = this.gaze, d = this.dwell, busy = !!this.grab || driving, out = g.pitch > -14; let moved = false, placed = false;
    const far = Math.hypot(this.head[0], this.head[2]), tall = clamp(headMatrix[13], 0.95, 1.9), rise = this.floorSpace === false ? headMatrix[13] - this.height : tall - this.height;
    if (d.step.step(time, far > 0.45 && !this.grab, far < 0.04)) { b.x += (headMatrix[12] - b.x) * k; b.z += (headMatrix[14] - b.z) * k; moved = true; }
    if (d.height.step(time, Math.abs(rise) > 0.15 && !this.grab, Math.abs(rise) < 0.02)) { this.height += rise * k; placed = true; }
    if (driving) { d.turn.clear(); d.swing.clear(); if (Math.abs(this.swing) > 0.05) d.home.on = true; }      // driving: the panels go back to the robot's front at once
    if (d.turn.step(time, Math.abs(g.yaw) > this.reach && out && !busy, Math.abs(g.yaw) < 2)) {
      b.yaw -= g.yaw * RAD * k; b.x += (headMatrix[12] - b.x) * k; b.z += (headMatrix[14] - b.z) * k;
      this.swing -= this.swing * k; this.aimHeld = true; this.aimRef = null; moved = placed = true;
    } else if (this.swings) {
      const rel = wrap(g.yaw - this.swing), home = driving || (Math.abs(g.yaw) < 25 && out && !busy);
      if (d.swing.step(time, Math.abs(rel) > 45 && out && !busy && !this.menu && Math.abs(g.yaw) > 25, Math.abs(rel) < 3)) { this.swing = wrap(this.swing + rel * k); placed = true; }
      else if (d.home.step(time, home && Math.abs(this.swing) > 0.05, Math.abs(this.swing) < 0.05)) { this.swing -= this.swing * k; placed = true; }
      else if (Math.abs(this.swing) <= 0.05 && this.swing) { this.swing = 0; placed = true; }
    }
    if (moved) { this.stand(); this.track(headMatrix); }
    if (placed) this.layout();
  }

  // Where the head is and where it looks, in the cockpit's own frame. Degrees, right and up positive.
  track(headMatrix) {
    this.head = M.point(this.rigInverse, [headMatrix[12], headMatrix[13], headMatrix[14]]);
    const f = M.dir(this.rigInverse, [-headMatrix[8], -headMatrix[9], -headMatrix[10]]);
    this.gaze = { yaw: Math.atan2(f[0], -f[2]) / RAD, pitch: Math.asin(clamp(f[1], -1, 1)) / RAD };
    return this.gaze;
  }

  // Ray against a flat panel. Origin and direction are in reference space. Returns panel coordinates 0..1.
  pickQuad(model, origin, direction) {
    const world = M.mul(this.rig, model), inv = M.invert(world);
    const o = M.point(inv, origin), d = M.dir(inv, direction);
    if (d[2] >= -1e-5) return null;
    const t = -o[2] / d[2]; if (t < 0) return null;
    const x = o[0] + d[0] * t, y = o[1] + d[1] * t;
    if (Math.abs(x) > 0.5 || Math.abs(y) > 0.5) return null;
    const point = M.point(world, [x, y, 0]);
    return { u: x + 0.5, v: 0.5 - y, point, distance: Math.hypot(point[0] - origin[0], point[1] - origin[1], point[2] - origin[2]) };
  }

  setRays(rays) {
    this.rays = rays; let hover = null;
    const panels = this.welcome ? ['welcome'] : this.menu ? ['menu'] : PRESSABLE.filter((n) => this.isOpen(n));
    for (const ray of rays) {
      ray.hit = null;
      if (!this.welcome && !this.menu) for (const name of MOVABLE) {
        if (!this.isOpen(name)) continue;
        const hit = this.pickQuad(this.handles[name], ray.origin, ray.direction);
        if (hit) { ray.hit = { ...hit, surface: 'handle', id: (hit.u > 0.86 ? 'close:' : 'grab:') + name, name, panel: this.hung(name) }; break; }
      }
      if (ray.hit) { if (!hover) hover = { surface: 'handle', id: ray.hit.id }; const d0 = M.dir(this.rigInverse, ray.direction); ray.az = Math.atan2(d0[0], -d0[2]) / RAD; ray.el = Math.asin(clamp(d0[1], -1, 1)) / RAD; ray.free = false; continue; }
      for (const name of panels) {
        const hit = this.pickQuad(this.models[name], ray.origin, ray.direction);
        if (!hit || (ray.hit && ray.hit.distance < hit.distance)) continue;
        const canvas = this.surfaces[name].canvas, px = hit.u * canvas.width, py = hit.v * canvas.height;
        const button = (this.hits[name] || []).find((b) => px >= b.x && px <= b.x + b.w && py >= b.y && py <= b.y + b.h);
        ray.hit = { ...hit, surface: name, name, id: name === 'welcome' ? 'begin' : button ? button.id : null, panel: this.hung(name) };
      }
      if (!ray.hit && !this.welcome && !this.menu) {
        // the other panels stop the ray without being pressable, so nothing behind them gets picked through them
        for (const name of ['map', 'monitor']) { if (!this.isOpen(name)) continue; const hit = this.pickQuad(this.models[name], ray.origin, ray.direction); if (hit) ray.hit = { ...hit, surface: name, name, id: null, panel: this.hung(name) }; }
      }
      if (!ray.hit && !this.welcome && !this.menu && this.floatModel) {
        const hit = this.pickQuad(this.floatModel, ray.origin, ray.direction);
        if (hit) { const px = hit.u * FLOAT.px[0], py = hit.v * FLOAT.px[1], button = (this.hits.float || []).find((b) => px >= b.x && px <= b.x + b.w && py >= b.y && py <= b.y + b.h); ray.hit = { ...hit, surface: 'float', id: button ? button.id : null, world: false }; }
      }
      if (!ray.hit && !this.welcome && !this.menu) {
        for (const tag of this.tags) {
          if (!tag.show || !tag.pill) continue;
          const hit = this.pickQuad(tag.model, ray.origin, ray.direction);
          if (hit) { ray.hit = { ...hit, surface: 'tags', id: 'asset:' + tag.id, world: true }; break; }
        }
      }
      // Nothing in the way: the ray points into the site. Its direction is what gets inspected or selected.
      const d = M.dir(this.rigInverse, ray.direction);
      ray.az = Math.atan2(d[0], -d[2]) / RAD; ray.el = Math.asin(clamp(d[1], -1, 1)) / RAD; ray.free = !ray.hit;
      if (!ray.hit && !this.welcome && !this.menu && this.covers(ray.az, ray.el))
        ray.hit = { surface: 'world', id: 'pick', world: true, distance: FAR, point: [ray.origin[0] + ray.direction[0] * FAR * 0.9, ray.origin[1] + ray.direction[1] * FAR * 0.9, ray.origin[2] + ray.direction[2] * FAR * 0.9] };
      if (ray.hit && ray.hit.id && !ray.hit.world && !hover) hover = { surface: ray.hit.surface, id: ray.hit.id };
    }
    const same = (a, b) => (a && b ? a.surface === b.surface && a.id === b.id : a === b);
    if (!same(hover, this.hover)) { for (const h of [this.hover, hover]) if (h) this.dirty[h.surface === 'handle' ? 'handles' : h.surface] = true; this.hover = hover; }
  }

  // Trigger pulled (or fingers pinched) while a ray rests on something.
  press(ray, hooks) {
    const hit = ray && ray.hit; if (!hit || !hit.id) return false;
    const id = hit.id;
    if (!hit.world) { this.pressed = { surface: hit.surface, id }; this.pressedUntil = performance.now() + 180; this.dirty[hit.surface] = true; setTimeout(() => { this.dirty[hit.surface] = true; }, 200); }
    if (id === 'begin') this.welcome = false;
    else if (id === 'pick') send('pickdir', { a: ray.az, b: ray.el });
    else if (id === 'menu') { this.menu = !this.menu; this.sitePage = false; }
    else if (id === 'sites') this.sitePage = !this.sitePage;
    else if (id === 'source' || id === 'thermal') this.cycleSource();
    else if (id.startsWith('grab:')) return false;
    else if (id.startsWith('close:')) { this.slots[id.slice(6)].open = false; this.save(); }
    else if (id.startsWith('panel:')) { const slot = this.slots[id.slice(6)]; slot.open = !slot.open; this.save(); this.dirty[id.slice(6)] = true; }
    else if (id === 'reset') this.resetLayout();
    else if (id === 'tab:mission') this.missionTab = this.missionTab === 'log' ? 'list' : 'log';
    else if (id === 'hush') stopSpeaking();
    else if (id === 'handsfree') sound.handsFree = !sound.handsFree;
    else if (id === 'guide') { setGuide(!store.assistant.guide); this.dirty.menu = true; }
    else if (id === 'recentre') { hooks.recentre(); this.menu = false; }
    else if (id === 'help') { this.menu = false; this.welcome = true; this.dirty.welcome = true; }
    else if (id === 'exit') hooks.exit();
    else if (id === 'real') { if (hooks.real) hooks.real(); }
    else if (id.startsWith('ask:')) ask(id.slice(4));
    else { act(id); if (id.startsWith('site:') || id.startsWith('mission:') || id.startsWith('pano:')) this.menu = this.sitePage = false; }   // closed, so the result is in view
    for (const name of ['menu', 'bar', 'context', 'mission', 'assistant', 'tags', 'float', 'monitor', 'status']) this.dirty[name] = true;
    return true;
  }
  cycleSource(to) {
    const usable = SOURCES.filter((n) => tile(n));
    this.source = to && usable.includes(to) ? to : usable[(usable.indexOf(this.source) + 1) % usable.length] || 'ptz';
    this.dirty.monitor = this.dirty.bar = true;
  }

  // ----- drawing
  draw(views) {
    const gl = this.gl, v = store.video;
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    const full = [1, 1, 0, 0], camera = tile(this.source) || tile('ptz'), linked = health() === 'ok';
    const fw = store.frame ? store.frame.displayWidth : 1, fh = store.frame ? store.frame.displayHeight : 1;
    const feed = store.frame && camera && v ? [camera.w / fw, camera.h / fh, camera.x / fw, camera.y / fh] : null;
    for (const view of views) {
      gl.viewport(view.x, view.y, view.w, view.h);
      const vp = M.mul(view.projection, M.mul(view.view, this.rig));
      const textured = (prog, mesh, model, texture, uv, alpha = 1, range) => {
        gl.useProgram(prog.p);
        gl.uniformMatrix4fv(prog.u.uMVP, false, M.mul(vp, model)); gl.uniformMatrix4fv(prog.u.uModel, false, model);
        gl.uniform4fv(prog.u.uUV, uv); gl.uniform1f(prog.u.uAlpha, alpha); if (range) gl.uniform4fv(prog.u.uColor, range);
        gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, texture); gl.uniform1i(prog.u.uTex, 0);
        gl.bindVertexArray(mesh.vao); gl.drawElements(gl.TRIANGLES, mesh.count, gl.UNSIGNED_SHORT, 0);
      };
      const flat = (prog, mesh, model, colour) => {
        gl.useProgram(prog.p);
        gl.uniformMatrix4fv(prog.u.uMVP, false, M.mul(vp, model)); gl.uniformMatrix4fv(prog.u.uModel, false, M.mul(this.rig, model));
        gl.uniform4fv(prog.u.uColor, colour);
        gl.bindVertexArray(mesh.vao); gl.drawElements(gl.TRIANGLES, mesh.count, gl.UNSIGNED_SHORT, 0);
      };
      const panel = (name) => { if (this.isOpen(name)) textured(this.tex, this.meshes.quad, this.models[name], this.surfaces[name].texture, full); };
      if (!this.passthrough) flat(this.floor, this.meshes.ground, M.identity(), [0.11, 0.67, 0.9, 1]);
      // the site, all around
      if (this.pano && store.frame) textured(this.panoProgram, this.pano.mesh, M.trs(this.head[0], this.head[1], this.head[2], 0, 0, FAR, FAR, FAR), this.videoTexture, full, linked ? 1 : 0.3, this.pano.range);
      // the sharp focus window, exactly where this frame was rendered
      const ft = tile('focus'), pose = store.pose;
      if (ft && store.frame && v && pose && pose.fa != null && !this.passthrough) {
        const span = ft.span || [160, 64], prog = this.focusProgram;
        gl.useProgram(prog.p); gl.uniformMatrix4fv(prog.u.uMVP, false, M.mul(vp, M.trs(this.head[0], this.head[1], this.head[2], 0, 0, FAR, FAR, FAR)));
        gl.uniform4f(prog.u.uBox, pose.fa - span[0] / 2, pose.fa + span[0] / 2, pose.fe + span[1] / 2, pose.fe - span[1] / 2);
        gl.uniform4f(prog.u.uUV, (ft.x + 1) / fw, (ft.y + 1) / fh, (ft.w - 2) / fw, (ft.h - 2) / fh); gl.uniform1f(prog.u.uAlpha, linked ? 1 : 0.3);
        gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.videoTexture); gl.uniform1i(prog.u.uTex, 0);
        gl.bindVertexArray(this.meshes.focus.vao); gl.drawElements(gl.TRIANGLES, this.meshes.focus.count, gl.UNSIGNED_SHORT, 0);
      }
      this.drawWorld(vp, textured);
      for (const tag of this.tags) {
        if (!tag.show) continue;
        const colour = tag.a.s === 2 ? [0.94, 0.27, 0.31, 1] : tag.a.s === 1 ? [0.96, 0.65, 0.14, 1] : [0.2, 0.78, 0.48, 1];
        if (tag.pill) flat(this.color, this.meshes.quad, tag.stem, [0.9, 0.93, 0.96, 0.9]);
        flat(this.color, this.meshes.quad, tag.dot, colour);
        if (tag.pill) textured(this.tex, this.meshes.quad, tag.model, this.tagTexture, [1, 1 / TAGS, 0, tag.row / TAGS]);
      }
      if (this.floatModel && !this.welcome) textured(this.tex, this.meshes.quad, this.floatModel, this.surfaces.float.texture, full);
      // the cockpit
      panel('status'); panel('map'); panel('mission');
      if (this.isOpen('monitor')) { if (this.drawFeed(vp)) { /* drawn */ } else if (feed) textured(this.tex, this.meshes.quad, this.models.monitor, this.videoTexture, feed, linked ? 1 : 0.4); else flat(this.color, this.meshes.quad, this.models.monitor, [0.03, 0.045, 0.06, 1]); }
      panel('monitor'); panel('bar'); panel('context'); panel('assistant');
      MOVABLE.forEach((name, i) => { if (this.isOpen(name) && !this.menu && !this.welcome) textured(this.tex, this.meshes.quad, this.handles[name], this.handleTexture, [1, 1 / MOVABLE.length, 0, i / MOVABLE.length], this.grab && this.grab.name === name ? 1 : 0.85); });
      if (this.captionOn) panel('caption');
      if (this.menu) panel('menu');
      if (this.welcome) panel('welcome');

      // controller rays and cursors live in reference space
      const world = M.mul(view.projection, view.view);
      for (const ray of this.rays) {
        const d = ray.direction, o = ray.origin, hit = ray.hit, far = hit && hit.world;
        const yaw = Math.atan2(-d[0], -d[2]), pitch = Math.asin(clamp(d[1], -1, 1));
        gl.useProgram(this.color.p);
        if (!ray.hidden) {
          gl.uniformMatrix4fv(this.color.u.uMVP, false, M.mul(world, M.trs(o[0], o[1], o[2], yaw, pitch, 1, 1, hit && !far ? hit.distance : 1.4)));
          gl.uniform4fv(this.color.u.uColor, hit && hit.id && !far ? [1, 1, 1, 1] : [0.11, 0.67, 0.9, 0.75]);
          gl.bindVertexArray(this.meshes.line.vao); gl.drawElements(gl.LINES, 2, gl.UNSIGNED_SHORT, 0);
        }
        if (hit) {
          const p = hit.point, size = far ? hit.distance * 0.012 : 0.012 + hit.distance * 0.006;
          const facing = far || !hit.panel ? M.trs(p[0], p[1], p[2], yaw, pitch, size, size, 1) : M.mul(this.rig, M.mul(M.trs(...M.point(this.rigInverse, p), -hit.panel.az * RAD, hit.panel.el * RAD), M.trs(0, 0, 0.002, 0, 0, size, size, 1)));
          gl.uniformMatrix4fv(this.color.u.uMVP, false, M.mul(world, facing));
          gl.uniform4fv(this.color.u.uColor, far ? [0.11, 0.67, 0.9, 0.9] : [1, 1, 1, 1]);
          gl.bindVertexArray(this.meshes.quad.vao); gl.drawElements(gl.TRIANGLES, 6, gl.UNSIGNED_SHORT, 0);
        }
      }
    }
    gl.bindVertexArray(null);
  }
}

// What the assistant asks the cockpit to do ("thermal view", "drone view"), and short confirmations of things that happened.
let cockpit = null, panoCover = '';
on((type, msg) => {
  if (!cockpit || !msg) return;
  const toast = (text) => { const now = performance.now(); cockpit.toast = { text, role: 'toast', from: now, until: now + 3200 }; cockpit.dirty.caption = true; };
  if (type === 'snapshot' && !msg.old) toast('Photo ' + msg.id + ' saved to the evidence record');
  if (type === 'report_ready') toast('Inspection report ready on the wall display');
  if (type === 'video') {
    // Confirm a surround switch once the robot's stream really has the new layout (360° only adds what is behind you).
    const p = msg.layout && msg.layout.pano, cover = p && p.az ? (p.az[1] - p.az[0] >= 359 ? 'full' : 'front') : '';
    if (cover && panoCover && cover !== panoCover) toast(cover === 'full' ? 'Full 360° view · turn around: behind the robot is shown too' : 'Current view · the front 220° around you, sharpest');
    if (cover) panoCover = cover;
  }
  if (type !== 'assistant' || !msg.ui) return;
  for (const action of msg.ui) if (action.ui === 'view') cockpit.cycleSource({ thermal: 'thermal', uav: 'uav', drone: 'uav', overview: 'uav' }[action.s] || 'ptz');
});

export function makeContext(canvas) {
  const gl = canvas.getContext('webgl2', { xrCompatible: true, alpha: true, antialias: true, premultipliedAlpha: true });
  if (!gl) throw new Error('WebGL 2 is not available in this browser');
  return gl;
}

export async function headsetSupport() {
  if (!navigator.xr || !window.isSecureContext) return { ar: false, vr: false };
  const ok = (mode) => navigator.xr.isSessionSupported(mode).catch(() => false);
  return { ar: await ok('immersive-ar'), vr: await ok('immersive-vr') };
}

// Stick shaping: a dead centre, then gentle near the middle and full at the rim.
export const shape = (v) => { const a = Math.abs(v); return a < 0.15 ? 0 : Math.sign(v) * Math.pow((a - 0.15) / 0.85, 1.5); };

// ---------------------------------------------------------------- real headset session

export async function startHeadset(canvas, mode, onEnd) {
  const session = await navigator.xr.requestSession(mode, { optionalFeatures: ['local-floor'] });
  const gl = makeContext(canvas);
  const passthrough = mode === 'immersive-ar' && session.environmentBlendMode !== 'opaque';
  const deck = cockpit = new Deck(gl, passthrough);
  const native = XRWebGLLayer.getNativeFramebufferScaleFactor ? XRWebGLLayer.getNativeFramebufferScaleFactor(session) : 1;
  const layer = new XRWebGLLayer(session, gl, { framebufferScaleFactor: Math.min(1.3, native), alpha: true, antialias: true });
  if ('fixedFoveation' in layer) layer.fixedFoveation = 0.3;
  session.updateRenderState({ baseLayer: layer });
  let space, floorSpace = true;
  try { space = await session.requestReferenceSpace('local-floor'); }
  catch (e) { space = await session.requestReferenceSpace('local'); floorSpace = false; }
  deck.floorSpace = floorSpace;
  const v = store.video;
  report('info', 'headset session started · ' + mode + ' · blend ' + session.environmentBlendMode + ' · ' + (floorSpace ? 'floor' : 'local') + ' space · scale ' + Math.min(1.3, native).toFixed(2)
    + ' · stream ' + (v ? v.w + 'x' + v.h + '@' + v.fps + ' ' + (v.quality || '') : 'none') + ' · surround ' + (tile('pano') ? 'yes' : 'no') + ' · microphone ' + (sound.micReady ? 'ready' : 'off') + (store.build ? ' · build ' + store.build : '')
    + ' · refresh ' + (session.frameRate || '?') + ' Hz (offered ' + (session.supportedFrameRates ? Array.from(session.supportedFrameRates).join('/') : 'n/a') + ')');
  const held = new Map();
  // Headset refresh as measured, and missed refreshes (an interval over 1.5 nominal), for the diagnostics overlay
  const nominalMs = () => 1000 / (session.frameRate || 90);
  let missed = 0, secFrames = 0, secMissed = 0, secStart = 0;
  let lastSend = 0, lastAim = 0, lastHead = 0, lastMode = 0, headMatrix = null, frames = 0, failed = false, slow = 0, lastTime = 0;
  let lastStick = 0, lastDrive = null, stoppedAt = -1e9, dropped = false, driving = false, alertWas = '', aimSent = null;
  // what the session was like, for the site log
  const tally = { started: performance.now(), lag: [Infinity, 0, 0, 0], decode: [Infinity, 0], presses: 0, driven: 0, stops: 0, blips: 0, dropouts: 0, talks: 0, zoomed: 0, worn: 0,
    held: [0, 0, 0, 0, 0, 0], unshown: 0, moves: 0, untagged: 0 };
  // How evenly the video reaches the eyes: how many headset refreshes each picture stayed up (30 fps on a 90 Hz headset:
  // 3 every time is perfectly even; a mix of 2 and 4 is the link's unevenness, seen as judder while things move).
  let shownSeq = -1, heldFor = 0, lastFa = null, lastFe = null;
  const watchPictures = () => {
    if (store.frameSeq !== shownSeq) {
      if (shownSeq >= 0 && heldFor > 0) { tally.held[Math.min(5, heldFor)]++; tally.unshown += Math.max(0, store.frameSeq - shownSeq - 1); }
      shownSeq = store.frameSeq; heldFor = 0;
      const p = store.pose;
      if (tile('focus') && p) {
        if (p.fa == null) tally.untagged++;
        else if (p.fa !== lastFa || p.fe !== lastFe) { if (lastFa != null) tally.moves++; lastFa = p.fa; lastFe = p.fe; }
      }
    }
    heldFor++;
  };
  const summary = () => {
    const s = (ms) => Math.round(ms / 1000) + ' s', lag = tally.lag;
    return 'session summary · ' + s(performance.now() - tally.started) + ' · delay ' + (lag[3] ? Math.round(lag[0]) + '–' + Math.round(lag[1]) + ' ms, mean ' + Math.round(lag[2] / lag[3]) : 'n/a')
      + ' · slow frames ' + slow + '/' + frames + ' · pictures held 1/2/3/4/5+ refreshes ' + tally.held.slice(1).join('/') + ', never shown ' + tally.unshown
      + ' · refresh ' + (session.frameRate || '?') + ' Hz, missed ' + missed + '/' + frames
      + ' · focus window moves ' + tally.moves + (tally.untagged ? ', untagged frames ' + tally.untagged : '') + ' · video '+ (store.frame ? store.frame.displayWidth + 'x' + store.frame.displayHeight : 'not decoding') + ' decoding at ' + (tally.decode[0] === Infinity ? 'n/a' : tally.decode[0] + '–' + tally.decode[1]) + ' fps'
      + ' · driving ' + s(tally.driven) + ' · stick let go ' + tally.stops + '× (' + tally.blips + ' pushed again within 0.7 s) · controller dropouts ' + tally.dropouts
      + ' · centred on a wearer ' + tally.worn + '× · presses ' + tally.presses + ' · spoke to assistant ' + tally.talks + '× · zooming ' + s(tally.zoomed) + (store.build ? ' · build ' + store.build : '');
  };

  const rayOf = (frame, source) => {
    const pose = frame.getPose(source.targetRaySpace, space); if (!pose) return null;
    const m = pose.transform.matrix;
    return { source, hand: source.handedness, origin: [m[12], m[13], m[14]], direction: [-m[8], -m[9], -m[10]] };
  };
  const pulse = (source, strength, ms) => { const a = source.gamepad && source.gamepad.hapticActuators && source.gamepad.hapticActuators[0]; if (a && a.pulse) a.pulse(strength, ms).catch(() => { }); };
  window.liveopsDeck = deck; const outside = share('sim');
  let exiting = false;
  session.addEventListener('visibilitychange', () => { if (session.visibilityState === 'hidden') deck.auto.drop(); else if (session.visibilityState === 'visible' && deck.auto.state === 'off') deck.auto.begin(); });
  space.addEventListener('reset', () => deck.auto.begin());            // the headset's own recentre, or its guardian was redrawn
  const hooks = { recentre: () => { if (headMatrix) deck.realign(headMatrix); }, exit: () => { exiting = true; session.end(); },
    // to the physical robot: the next page offers (or, where the browser allows, starts) the same headset mode
    real: () => { exiting = true; sessionStorage.setItem('xrResume', mode); session.end(); setTimeout(() => { location.href = 'real.html?xr=1'; }, 200); } };

  session.addEventListener('select', (event) => {
    const ray = deck.rays.find((r) => r.source === event.inputSource);
    if (ray && deck.worn && deck.press(ray, hooks)) { tally.presses++; pulse(event.inputSource, 0.5, 40); }
  });
  session.addEventListener('end', () => { report('info', summary()); stopTalking(); stopSpeaking(); deck.endGrab(); send('drive', { a: 0, b: 0 }); tell({ t: 'head', on: false }); outside.stop(); onEnd && onEnd(exiting); });

  const onFrame = (time, frame) => {
    session.requestAnimationFrame(onFrame);
    if (failed) return;
    try { render(time, frame); }
    catch (error) { failed = true; report('error', 'headset frame: ' + error.message); session.end(); }
  };
  const render = (time, frame) => {
    const pose = frame.getViewerPose(space), worn = deck.autoCentre(time, pose ? pose.transform.matrix : null, driving);
    if (worn.off && driving) { driving = false; lastDrive = null; send('drive', { a: 0, b: 0 }); }       // taken off while driving: the stick no longer counts
    if (worn.centred) tally.worn++;
    if (!pose) return;
    store.renderAt = performance.now();
    const step = lastTime ? Math.min(100, time - lastTime) : 0;
    if (lastTime && time - lastTime > 20) slow++;
    if (lastTime && time - lastTime > 1.5 * nominalMs()) { missed++; secMissed++; }
    secFrames++;
    if (!secStart) secStart = time;
    else if (time - secStart >= 1000) {
      tell({ t: 'diag', hz: session.frameRate || null, fps: Math.round(secFrames * 1000 / (time - secStart)), missed: secMissed, lag: store.latency != null ? Math.round(store.latency) : null, decode: store.decodeFps });
      secStart = time; secFrames = 0; secMissed = 0;
    }
    lastTime = time;
    watchPictures();
    if (store.latency != null && frames % 9 === 0) { const l = tally.lag; l[0] = Math.min(l[0], store.latency); l[1] = Math.max(l[1], store.latency); l[2] += store.latency; l[3]++; }
    if (frames > 300 && frames % 90 === 0 && store.decodeFps) { tally.decode[0] = Math.min(tally.decode[0], store.decodeFps); tally.decode[1] = Math.max(tally.decode[1], store.decodeFps); }
    if (driving) tally.driven += step;
    if (++frames === 180 || frames % 5400 === 0) report('info', frames === 180 ? 'headset rendering · video ' + (store.frame ? store.frame.displayWidth + 'x' + store.frame.displayHeight + ' at ' + store.decodeFps + ' fps' : 'not decoding') + ' · delay ' + (store.latency != null ? Math.round(store.latency) + ' ms' : 'n/a') + ' · controllers ' + session.inputSources.length : summary());
    headMatrix = pose.transform.matrix;
    if (!deck.centred) deck.realign(headMatrix);          // every session starts lined up on the robot's front
    const gaze = deck.track(headMatrix);

    // controllers: left stick drives, right stick zooms, triggers select, left grip talks
    const rays = []; let drive = null, zoom = 0, grip = null;
    for (const source of session.inputSources) {
      const ray = rayOf(frame, source); if (ray) rays.push(ray);
      const pad = source.gamepad; if (!pad || pad.axes.length < 4) continue;
      const before = held.get(source) || [], now = pad.buttons.map((b) => b.pressed), edge = (i) => now[i] && !before[i], release = (i) => !now[i] && before[i];
      held.set(source, now);
      if (source.handedness === 'left') {
        drive = [shape(-pad.axes[3]), shape(pad.axes[2])];
        if (edge(1)) { talkDown(); tally.talks++; pulse(source, 0.4, 30); deck.dirty.assistant = deck.dirty.caption = true; }
        if (release(1)) { talkUp(); deck.dirty.assistant = deck.dirty.caption = true; }
        if (edge(4)) act('mode');
        if (edge(5)) deck.realign(headMatrix);
        if (edge(3)) { act('stop'); pulse(source, 1, 200); }      // pressing the drive stick in is the stop button
      } else {
        grip = { down: edge(1), up: release(1), held: now[1], stick: Math.abs(pad.axes[3]) > 0.2 ? pad.axes[3] : 0, source };
        if (!deck.grab && Math.abs(pad.axes[3]) > 0.25) zoom = -pad.axes[3];
        if (edge(4)) { act('primary'); pulse(source, 0.6, 60); }
        if (edge(5)) deck.cycleSource();
        if (edge(3)) send('centre');
      }
      if (deck.welcome && (edge(4) || edge(5))) deck.welcome = false;
    }
    deck.setRays(rays);
    // Right grip on a panel or its handle picks it up; it follows the hand until the grip is released.
    const right = rays.find((r) => r.hand === 'right');
    if (grip && right) {
      if (grip.down && right.hit && right.hit.name && MOVABLE.includes(right.hit.name) && deck.startGrab(right.hit.name, right)) pulse(grip.source, 0.5, 30);
      else if (deck.grab && grip.held) deck.dragTo(right, grip.stick);
      if (grip.up) deck.endGrab();
    } else if (deck.grab) deck.endGrab();

    if (!deck.worn) { drive = null; lastDrive = null; zoom = 0; }           // nobody is wearing it: sticks do not count
    // The left controller can miss a frame or two. Carry its last command across a short gap rather than braking
    // the robot; the robot itself stops if nothing arrives for 0.6 s.
    if (drive) { lastStick = time; lastDrive = drive; dropped = false; }
    else if (driving && lastDrive && time - lastStick < 350) { drive = lastDrive; if (!dropped) { dropped = true; tally.dropouts++; } }
    if (time - lastSend > 66) {
      lastSend = time;
      const st = store.state;
      if (drive && (drive[0] || drive[1])) {
        if (deck.welcome) deck.welcome = false;
        if (st && st.mode !== 'MANUAL' && time - lastMode > 1000) { lastMode = time; send('mode', { s: 'manual' }); }
        if (!driving && time - stoppedAt < 700) tally.blips++;
        send('drive', { a: drive[0], b: drive[1] }); driving = true;
      } else if (driving) { driving = false; send('drive', { a: 0, b: 0 }); tally.stops++; stoppedAt = time; }
      if (zoom) { send('ptz', { a: 0, b: 0, c: zoom * 0.05 }); tally.zoomed += 66; }
    }
    // The inspection camera looks where the raised right hand points, unless it is busy tracking a selected asset.
    if (time - lastAim > 100) {
      lastAim = time;
      const right = rays.find((r) => r.hand === 'right'), st = store.state;
      if (deck.worn && right && right.free && !deck.menu && !deck.welcome && st && !(st.assets || []).some((a) => a.sel) && deck.covers(right.az, right.el)
        && right.el > AIM_FLOOR && deck.aimFree(right)) {
        // A raised hand trembles: the camera moves only for a real change of direction (1.5°); the same aim is repeated
        // twice a second so the robot keeps holding it.
        const moved = !aimSent || Math.abs(wrap(right.az - aimSent.az)) > 1.5 || Math.abs(right.el - aimSent.el) > 1.5;
        if (moved) aimSent = { az: right.az, el: right.el, at: time };
        if (moved || time - aimSent.at > 500) { aimSent.at = time; send('aim', { a: aimSent.az, b: aimSent.el }); }
      } else aimSent = null;
    }
    if (time - lastHead > 50) { lastHead = time; tell({ t: 'head', a: gaze.yaw, b: gaze.pitch }); }   // 20 Hz: the robot centres the focus window on it
    const alert = store.state && store.state.alert, alertState = alert && alert.active ? alert.state : '';
    if (alertState !== alertWas) { if (alertState === 'ACTIVE') for (const s of session.inputSources) pulse(s, 1, 350); alertWas = alertState; }

    deck.refresh(performance.now()); outside.frame(deck, deck.worn ? headMatrix : null, deck.rays);
    gl.bindFramebuffer(gl.FRAMEBUFFER, layer.framebuffer);
    gl.clearColor(passthrough ? 0 : 0.018, passthrough ? 0 : 0.026, passthrough ? 0 : 0.036, passthrough ? 0 : 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    deck.draw(pose.views.map((view) => { const vp = layer.getViewport(view); return { x: vp.x, y: vp.y, w: vp.width, h: vp.height, eye: view.eye, projection: view.projectionMatrix, view: view.transform.inverse.matrix }; }));
  };
  session.requestAnimationFrame(onFrame);
  return session;
}

// ---------------------------------------------------------------- desktop preview of the headset view
// ?simxr=vr | ar. Drag to turn the head, click what the pointer rests on, wheel zooms the inspection camera.
// &az=&el= start direction, &fov= horizontal field of view of the preview, &welcome=0 skips the welcome card.

export function startSimulation(canvas, kind) {
  const params = new URLSearchParams(location.search);
  const gl = makeContext(canvas), deck = cockpit = new Deck(gl, kind === 'ar');
  let az = Number(params.get('az')) || 0, el = Number(params.get('el')) || 0, drag = null, mouse = null, lastAim = 0, lastHead = 0;
  const fov = (Number(params.get('fov')) || 100) * RAD;
  const outside = params.has('share') ? share('sim') : null;          // for tests: the preview acts as the headset
  if (params.get('welcome') === '0') deck.welcome = false;
  deck.recentre(M.trs(0, 1.5, 0));
  window.liveopsDeck = deck;                                   // handy when inspecting the preview from the console
  window.liveopsTurn = (a, e) => { az = a; el = e; };          // degrees: right and up positive
  const hooks = { recentre: () => { az = 0; el = 0; deck.realign(); }, exit: () => { location.search = ''; }, real: () => { location.href = 'real.html?simxr=1'; } };
  window.liveopsHooks = hooks;                                 // the preview's menu actions, for tests
  const resize = () => { const k = Math.min(2, devicePixelRatio || 1); canvas.width = Math.round(innerWidth * k); canvas.height = Math.round(innerHeight * k); };
  addEventListener('resize', resize); resize();
  canvas.addEventListener('pointerdown', (e) => { drag = { x: e.clientX, y: e.clientY, moved: 0 }; });
  addEventListener('pointerup', () => { if (drag && drag.moved < 4 && deck.rays[0]) deck.press(deck.rays[0], hooks); drag = null; });
  addEventListener('pointermove', (e) => {
    mouse = { x: e.clientX, y: e.clientY };
    if (!drag) return;
    drag.moved += Math.abs(e.clientX - drag.x) + Math.abs(e.clientY - drag.y);
    az -= (e.clientX - drag.x) * 0.18; el = clamp(el + (e.clientY - drag.y) * 0.18, -75, 75);
    drag.x = e.clientX; drag.y = e.clientY;
  });
  canvas.addEventListener('wheel', (e) => { e.preventDefault(); send('ptz', { a: 0, b: 0, c: -e.deltaY * 0.0012 }); }, { passive: false });
  addEventListener('keydown', (e) => { if (e.code === 'KeyT') deck.cycleSource(); if (e.code === 'KeyN') { deck.menu = !deck.menu; deck.dirty.menu = true; } });
  const frame = (time) => {
    requestAnimationFrame(frame);
    const w = canvas.width, h = canvas.height;
    const projection = M.perspective(2 * Math.atan(Math.tan(fov / 2) / (w / h)), w / h, 0.05, 100);
    const head = M.trs(0, 1.5, 0, -az * RAD, el * RAD), view = M.invert(head);
    deck.track(head);
    if (time - lastHead > 50) { lastHead = time; tell({ t: 'head', a: az, b: el }); }   // like the headset: the focus window follows
    if (mouse) {
      const nx = mouse.x / innerWidth * 2 - 1, ny = 1 - mouse.y / innerHeight * 2, inv = M.invert(M.mul(projection, view));
      const near = M.point4(inv, [nx, ny, -1]), far = M.point4(inv, [nx, ny, 1]), d = [far[0] - near[0], far[1] - near[1], far[2] - near[2]], len = Math.hypot(...d);
      deck.setRays([{ hand: 'right', origin: near, direction: [d[0] / len, d[1] / len, d[2] / len], hidden: true }]);   // the pointer is the line of sight under the mouse
      const ray = deck.rays[0], st = store.state;
      if (time - lastAim > 100 && ray.free && !deck.menu && !deck.welcome && st && !(st.assets || []).some((a) => a.sel) && deck.covers(ray.az, ray.el)) { lastAim = time; send('aim', { a: ray.az, b: ray.el }); }
    }
    deck.refresh(performance.now()); if (outside) outside.frame(deck, head, deck.rays);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.clearColor(kind === 'ar' ? 0.2 : 0.018, kind === 'ar' ? 0.21 : 0.026, kind === 'ar' ? 0.22 : 0.036, 1); gl.clear(gl.COLOR_BUFFER_BIT);
    deck.draw([{ x: 0, y: 0, w, h, eye: 'left', projection, view }]);
  };
  requestAnimationFrame(frame);
}

// The outsiders' screen (mirror.html): the same cockpit, moved by the headset that is being worn.
export function startMirror(canvas) {
  const gl = makeContext(canvas), deck = cockpit = new Deck(gl, false); deck.save = () => { };
  follow(canvas, gl, deck, 'sim');
}
