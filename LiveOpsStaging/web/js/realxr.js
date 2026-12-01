// The physical robot in the headset (VR or mixed reality). It IS the simulator's cockpit (Deck, xr.js): same places, handles,
// menu and button bar. Only the pictures and what the panels say come from the robot, and every button goes through
// real.js, so nothing here talks to a robot by itself. The simulator's own link is never opened on this page.
//   left stick   drive            left stick press  STOP      left Y   put everything back in line
//   right A      do the next step (take control, stand up, start driving: the line in front says which)
//   right B      STOP             right grip on a panel moves it, right stick zooms the PTZ
//   trigger      press what the ray points at
import { M } from './mat.js';
import { store } from './net.js';
import { Deck, MOVABLE, AIM_FLOOR, makeContext, shape, clamp, wrap, headsetSupport } from './xr.js';
import * as R from './realpanels.js';
import { tone } from './voice.js';
import { share, follow } from './mirror.js';
import * as mate from './companion.js';

export const xrSupport = headsetSupport;
const FARTHEST = 39, RAD = Math.PI / 180, FRONT_HFOV = 96;          // how wide the body cameras look (degrees); their makers' figure is not known, set by eye
const MAIN = { x: 0, y: 0, w: 1920, h: 1080 }, MON = { x: 1920, y: 0, w: 1280, h: 720 }, AW = 3200, AH = 1080;
// The floor from above: every point of the panel is a place on the floor, looked up in whichever camera sees it.
const VS_FLOOR = `#version 300 es
in vec3 aPos; in vec2 aUV; uniform mat4 uMVP; out vec2 vUV; void main(){ vUV = aUV; gl_Position = uMVP * vec4(aPos, 1.0); }`;
const FS_FLOOR = `#version 300 es
precision highp float; in vec2 vUV; out vec4 o; uniform sampler2D uTex0, uTex1; uniform mat3 uA0, uA1; uniform vec3 uC0, uC1, uD0, uD1; uniform vec4 uK0, uK1, uArea; uniform vec2 uP0, uP1, uOn;
vec3 look(mat3 A, vec3 C, vec4 K, vec3 D, vec2 P, vec2 p){
  vec3 a = (vec3(p, 0.0) - C) * A; if (a.x < 0.1) return vec3(0.0);
  vec2 q = vec2(-a.y, -a.z) / a.x; float r = dot(q, q); if (r > 2.6) return vec3(0.0);
  vec2 b = q * (1.0 + r * (D.x + r * (D.y + r * D.z))) + vec2(2.0 * P.x * q.x * q.y + P.y * (r + 2.0 * q.x * q.x), P.x * (r + 2.0 * q.y * q.y) + 2.0 * P.y * q.x * q.y);
  vec2 t = b * K.xy + K.zw; vec2 e = min(t, 1.0 - t); float w = smoothstep(0.0, 0.02, min(e.x, e.y)) * smoothstep(0.02, 0.1, t.y - 0.5);
  return vec3(t, w);
}
void main(){
  vec2 p = vec2(uArea.x - vUV.y * uArea.y, (0.5 - vUV.x) * uArea.z); vec3 c = vec3(0.027, 0.043, 0.062);
  vec3 f = look(uA0, uC0, uK0, uD0, uP0, p), r = look(uA1, uC1, uK1, uD1, uP1, p); f.z *= uOn.x; r.z *= uOn.y;
  vec2 g = abs(fract(p - 0.5) - 0.5) / fwidth(p); c += 0.05 * (1.0 - min(min(g.x, g.y), 1.0));
  if (f.z > 0.0) c = mix(c, texture(uTex0, f.xy).rgb * 0.82, f.z); if (r.z > 0.0) c = mix(c, texture(uTex1, r.xy).rgb * 0.82, r.z);
  o = vec4(c, 1.0);
}`;
const MIRROR = { el: 12.5, dist: 1.9, w: 0.95, h: 0.534, px: [800, 450] };
const words = (s) => String(s || '').replace(/_/g, ' ').toLowerCase();

class RealDeck extends Deck {
  constructor(gl, api, passthrough) {
    super(gl, passthrough); this.api = api; this.main = 0; this.stamp = ''; this.aim = null; this.zoomWish = null;
    this.beeps = true; this.wasArmed = false; this.before = null; this.mirrorOn = 0; this.mirrorAt = 0; this.saidAt = ''; this.floorSeen = [-1, -1]; this.floorTex = [this.texture(false), this.texture(false)]; this.buildFloor();
    this.mirrorCanvas = Object.assign(document.createElement('canvas'), { width: MIRROR.px[0], height: MIRROR.px[1] }); this.mirrorTex = this.texture(true);
    this.markCanvas = Object.assign(document.createElement('canvas'), { width: 256, height: 5 * 72 }); this.markTex = this.texture(true); this.markText = ''; this.runs = []; this.labels = [];
    this.line = gl.createVertexArray(); this.lineBuf = gl.createBuffer(); gl.bindVertexArray(this.line); gl.bindBuffer(gl.ARRAY_BUFFER, this.lineBuf); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 12, 0); gl.bindVertexArray(null);
    const a = this.atlas = Object.assign(document.createElement('canvas'), { width: AW, height: AH }); a.displayWidth = AW; a.displayHeight = AH;
    const v = FRONT_HFOV / 2, half = Math.atan(Math.tan(v * RAD) * 9 / 16) / RAD;
    store.video = { w: AW, h: AH, layout: { pano: { ...MAIN, az: [-v, v], el: [half, -half] }, ptz: MON } };
    store.state = { hdg: 0, assets: [] }; store.frame = null;
  }
  get reach() { return 50; }                 // one camera straight ahead: beyond its edge there is nothing, so the whole view comes along
  get swings() { return false; }
  get names() { return { map: 'Map', mission: 'Control', monitor: 'Camera', context: 'Status', assistant: 'Guidance' }; }
  get why() { return this.api.PTZ_WORDS[this.api.view().ptz.status] || ''; }
  ownPainters(ui) {
    const V = () => this.api.view();
    return {
      status: (c, w, h) => R.drawStatus(c, w, h, V()), map: (c, w, h) => R.drawMap(c, w, h, V(), this.api.drawTop),
      mission: (c, w, h) => R.drawControl(c, w, h, V(), ui('mission'), this.api.LABEL), monitor: (c, w, h) => { const v = V(); R.drawMonitor(c, w, h, v, this.source, this.why); if (this.source === 'drive') R.drawDrive(c, w, h, v, this.api.guide); },
      bar: (c, w, h) => R.drawBar(c, w, h, V(), ui('bar'), this.source), context: (c, w, h) => R.drawCondition(c, w, h, V(), words),
      assistant: (c, w, h) => R.drawMate(c, w, h, V(), mate.mate), menu: (c, w, h) => R.drawMenu(c, w, h, V(), ui('menu'), this), float: (c, w, h) => R.drawFound(c, w, h, mate.mate, ui('float')), welcome: (c, w, h) => R.drawWelcome(c, w, h),
      caption: (c, w, h, now) => {
        if (this.toast && now > this.toast.until) this.toast = null;
        const m = mate.mate, v = V(), p = this.mate && m.listening ? ['Listening', 'info', ''] : this.mate && (now < m.until || m.state !== 'idle') && !(this.showCard && m.card && m.text === m.card.text && m.state === 'idle') ? [now < m.until ? m.text : m.state === 'searching' ? 'Looking it up' : 'One moment', m.role || 'info', ''] : v.notice ? [v.notice, 'info', ''] : v.prompt || (this.main === 1 ? ['Rear view · the stick still drives nose-forward', 'warn', ''] : this.toast ? [this.toast.text, 'info', ''] : null);
        this.captionOn = R.drawCaption(c, w, h, p && p[0], p ? p[1] : 'info', p ? p[2] : '');
      },
    };
  }
  // The picture as its own lens sees it, turned to where the camera really looks: straight lines stay straight, the robot's
  // straight ahead is straight ahead, and a line drawn on the floor lies on the floor. Without a camera model: a plain guess.
  buildPano() {
    const cams = this.api.models, cam = cams ? (this.main === 1 ? cams.rear : cams.front) : null, key = this.main + (cam ? 'm' : '-'); if (key === this.panoKey) return; this.panoKey = key;
    const t = MAIN, nx = cam ? 64 : 40, ny = cam ? 36 : 40, th = Math.tan(FRONT_HFOV / 2 * RAD), tv = th * 9 / 16, verts = [], idx = [], U = (k) => (t.x + 1 + k * (t.w - 2)) / AW, W = (k) => (t.y + 1 + k * (t.h - 2)) / AH; let az = [0, 0], el = [0, 0];
    for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) {
      let d; if (cam) { const r = cam.ray(i / nx, j / ny), s = this.main === 1 ? -1 : 1; d = [-s * r[1], r[2], -s * r[0]]; } else { const x = (2 * i / nx - 1) * th, y = (1 - 2 * j / ny) * tv, l = Math.hypot(x, y, 1); d = [x / l, y / l, -1 / l]; }
      verts.push(...d, U(i / nx), W(j / ny)); const a = Math.atan2(d[0], -d[2]) / RAD, e = Math.asin(d[1]) / RAD; az = [Math.min(az[0], a), Math.max(az[1], a)]; el = [Math.max(el[0], e), Math.min(el[1], e)];
      if (i < nx && j < ny) { const k = j * (nx + 1) + i; idx.push(k, k + nx + 1, k + 1, k + 1, k + nx + 1, k + nx + 2); }
    }
    this.pano = { mesh: this.mesh(verts, idx), az, el, full: false, range: [U(0), W(0), U(1) - U(0), W(1) - W(0)] };
  }

  // ----- the path on the floor: ribbons in the direction they are seen in, drawn over the picture and under the panels
  buildPath(g) {
    this.runs = []; this.labels = []; const cams = this.api.models; if (!g || !cams || this.stale) return;
    const rear = this.main === 1, cam = rear ? cams.rear : cams.front, p = rear ? g.rear : g.front, s = rear ? -1 : 1, data = [], T = this.api.guide.TONE;
    const dir = (x, y, z = 0) => { const d = [x - cam.C[0], y - cam.C[1], z - cam.C[2]], n = Math.hypot(...d); return [-s * d[1] / n, d[2] / n, -s * d[0] / n]; };
    const run = (tone, a, fill) => { const first = data.length / 3; fill(); const n = data.length / 3 - first; if (n) this.runs.push({ first, n, c: [...T[tone].map((q) => q / 255 * a), a] }); };
    const quad = (a, b, c, d) => data.push(...a, ...b, ...c, ...c, ...b, ...d);
    const strip = (pts, wide = 1, dash) => { for (let i = 0; i + 1 < pts.length; i++) { if (dash && i % 2) continue; const [x0, y0] = pts[i], [x1, y1] = pts[i + 1], l = Math.hypot(x1 - x0, y1 - y0) || 1, far = Math.hypot(x0 - cam.C[0], y0 - cam.C[1]), w = wide * (0.006 + 0.008 * far), nx = -(y1 - y0) / l * w, ny = (x1 - x0) / l * w; quad(dir(x0 + nx, y0 + ny), dir(x0 - nx, y0 - ny), dir(x1 + nx, y1 + ny), dir(x1 - nx, y1 - ny)); } };
    const half = (e) => { const n = Math.round((e.length - 1) * (p.end ? p.checked / p.end : 1)); return [e.slice(0, n + 1), e.slice(n)]; };
    run(p.tone, p.active ? 0.22 : 0.06, () => { const n = half(p.left)[0].length; for (let i = 0; i + 1 < n; i++) quad(dir(...p.left[i]), dir(...p.right[i]), dir(...p.left[i + 1]), dir(...p.right[i + 1])); });
    run(p.tone, p.active ? 0.95 : 0.5, () => { for (const e of [p.left, p.right]) strip(half(e)[0], 1.2); });
    run('idle', 0.45, () => { for (const e of [p.left, p.right]) strip(half(e)[1], 0.9, true); });
    run('bad', 0.6, () => { for (const e of [p.stopLeft, p.stopRight]) strip(e, 0.8, true); strip(Array.from({ length: 13 }, (_, i) => p.stop[0].map((q, k) => q + (p.stop[1][k] - q) * i / 12)), 0.9, true); });
    run(p.tone, p.active ? 0.85 : 0.4, () => { for (const k of p.marks) if (k.d !== 0.5) strip([k.a, k.b], 0.8); });
    if (p.bar) run(p.bar.tone, 0.95, () => strip([p.bar.a, p.bar.b], 2.4));
    const label = (P, row, size) => { const d = dir(P[0], P[1], 0.1), far = Math.hypot(P[0] - cam.C[0], P[1] - cam.C[1]); this.labels.push({ d, row, size }); };
    for (const k of p.marks) if (k.d >= 1) label([k.b[0] + (k.b[0] - k.a[0]) * 0.14, k.b[1] + (k.b[1] - k.a[1]) * 0.14], k.d - 1, k.d > 2 ? 0.03 : 0.038);
    if (p.bar && p.active) { label([(p.bar.a[0] + p.bar.b[0]) / 2, (p.bar.a[1] + p.bar.b[1]) / 2], 3, 0.06); }
    const said = p.bar ? p.bar.label : '', hue = p.bar ? p.bar.tone : ''; const gl = this.gl;
    if (said + hue !== this.markText || !this.markDone) { this.markText = said + hue; this.markDone = true; const c = this.markCanvas.getContext('2d'); c.clearRect(0, 0, 256, 360); c.font = '800 46px system-ui'; c.textAlign = 'center'; c.textBaseline = 'middle'; ['1 m', '2 m', '3 m', said].forEach((q, i) => { if (!q) return; c.fillStyle = i === 3 && hue === 'bad' ? 'rgba(150,20,30,.92)' : i === 3 && hue === 'warn' ? 'rgba(150,92,10,.92)' : 'rgba(5,9,13,.72)'; c.beginPath(); c.roundRect(48, i * 72 + 6, 160, 60, 16); c.fill(); c.fillStyle = '#fff'; c.fillText(q, 128, i * 72 + 38); }); gl.bindTexture(gl.TEXTURE_2D, this.markTex); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, this.markCanvas); gl.generateMipmap(gl.TEXTURE_2D); }
    gl.bindBuffer(gl.ARRAY_BUFFER, this.lineBuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.DYNAMIC_DRAW);
  }
  drawWorld(vp, textured) {
    const gl = this.gl, at = (k) => M.trs(this.head[0], this.head[1], this.head[2], 0, 0, k, k, k);
    if (this.runs.length) {
      gl.useProgram(this.color.p); gl.uniformMatrix4fv(this.color.u.uMVP, false, M.mul(vp, at(FARTHEST))); gl.bindVertexArray(this.line);
      for (const r of this.runs) { gl.uniform4fv(this.color.u.uColor, r.c); gl.drawArrays(gl.TRIANGLES, r.first, r.n); }
      for (const l of this.labels) { const k = 20, p = l.d.map((q) => q * k), yaw = Math.atan2(-l.d[0], -l.d[2]), w = l.size * k; textured(this.tex, this.meshes.quad, M.trs(this.head[0] + p[0], this.head[1] + p[1], this.head[2] + p[2], yaw, Math.asin(l.d[1]), w * 256 / 72, w, 1), this.markTex, [1, 1 / 5, 0, l.row / 5]); }
    }
    if (this.boxKey && this.boxRuns.length) { gl.useProgram(this.color.p); gl.uniformMatrix4fv(this.color.u.uMVP, false, M.mul(vp, at(FARTHEST - 1))); gl.bindVertexArray(this.box); for (const r of this.boxRuns) { gl.uniform4fv(this.color.u.uColor, r.c); gl.drawArrays(gl.TRIANGLES, r.first, r.n); } }
    if (this.mirrorOn) textured(this.tex, this.meshes.quad, this.place(this.swing, MIRROR.el, MIRROR.dist, MIRROR.w, MIRROR.h), this.mirrorTex, [1, 1, 0, 0]);
  }

  // ----- the drive view's floor, straight from the two cameras
  buildFloor() {
    const gl = this.gl, p = gl.createProgram(); for (const [type, src] of [[gl.VERTEX_SHADER, VS_FLOOR], [gl.FRAGMENT_SHADER, FS_FLOOR]]) { const q = gl.createShader(type); gl.shaderSource(q, src); gl.compileShader(q); if (!gl.getShaderParameter(q, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(q)); gl.attachShader(p, q); }
    gl.bindAttribLocation(p, 0, 'aPos'); gl.bindAttribLocation(p, 1, 'aUV'); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    this.ground = { p, u: {} }; for (const n of ['uMVP', 'uTex0', 'uTex1', 'uA0', 'uA1', 'uC0', 'uC1', 'uD0', 'uD1', 'uK0', 'uK1', 'uP0', 'uP1', 'uArea', 'uOn']) this.ground.u[n] = gl.getUniformLocation(p, n);
  }
  drawFeed(vp) {
    if (this.source !== 'drive') return false;
    const gl = this.gl, { p, u } = this.ground, cams = this.api.models, v = this.api.view(), up = !!v.guide; gl.useProgram(p);
    gl.uniformMatrix4fv(u.uMVP, false, M.mul(vp, this.models.monitor)); gl.uniform4f(u.uArea, R.DRIVE.top, R.DRIVE.span, R.DRIVE.span * 16 / 9, 0);
    [cams && cams.front, cams && cams.rear].forEach((c, i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, this.floorTex[i]); gl.uniform1i(u['uTex' + i], i); if (!c) return; const m = c.m;
      gl.uniformMatrix3fv(u['uA' + i], false, new Float32Array([...c.F, ...c.L, ...c.U])); gl.uniform3fv(u['uC' + i], c.C); gl.uniform3f(u['uD' + i], m.k1, m.k2, m.k3); gl.uniform2f(u['uP' + i], m.p1, m.p2); gl.uniform4f(u['uK' + i], m.fx / m.width, m.fy / m.height, m.cx / m.width, m.cy / m.height); });
    gl.uniform2f(u.uOn, cams && up && this.floorSeen[0] > 0 && !v.cams[0].stale ? 1 : 0, cams && up && this.floorSeen[1] > 0 && !v.cams[1].stale ? 1 : 0);
    gl.bindVertexArray(this.meshes.quad.vao); gl.drawElements(gl.TRIANGLES, 6, gl.UNSIGNED_SHORT, 0); gl.activeTexture(gl.TEXTURE0); return true;
  }
  // Each frame: the drive view comes up by itself when drive is enabled, the mirror when reversing, and the lines follow the stick.
  assist(v, now) {
    const gl = this.gl, g = v.guide, A = this.api;
    if (v.armed && !this.wasArmed) { if (this.source !== 'drive') { this.before = this.source; this.source = 'drive'; } this.idleAt = 0; this.dirty.monitor = this.dirty.bar = true; }
    if (!v.armed && this.wasArmed) this.idleAt = now;
    this.wasArmed = v.armed;
    if (this.idleAt && now - this.idleAt > 4000) { this.idleAt = 0; if (this.source === 'drive' && this.before) { this.source = this.before; this.dirty.monitor = this.dirty.bar = true; } this.before = null; }
    this.stale = v.cams[this.main].stale || !v.cams[this.main].has; this.buildPath(g);
    const open = this.isOpen('monitor'), also = !open ? [] : this.source === 'drive' ? [0, 1] : [this.monitorCam()], seen = [...new Set([this.main, ...(this.mirrorOn || (g && v.armed && g.way === 'back') ? [1] : []), ...also])], key = seen.join(); if (key !== this.seenKey) { this.seenKey = key; A.see(seen); }
    if (this.source === 'drive') {
      [0, 1].forEach((i) => { const img = A.images[i], n = A.cams[i].shown; if (n && n !== this.floorSeen[i] && img.width > 16) { this.floorSeen[i] = n; gl.bindTexture(gl.TEXTURE_2D, this.floorTex[i]); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); try { gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img); } catch (e) { /* replaced while uploading */ } } });
      if (this.frameCount % (v.armed ? 4 : 12) === 0) this.dirty.monitor = true;
    }
    if (g && v.armed && g.way === 'back' && this.main === 0 && v.cams[1].has) this.mirrorOn = now; else if (this.mirrorOn && (now - this.mirrorOn > 1200 || !v.armed)) this.mirrorOn = 0;
    if (this.mirrorOn && now - this.mirrorAt > 60) {
      this.mirrorAt = now; const [w, h] = MIRROR.px, c = this.mirrorCanvas.getContext('2d'), stale = v.cams[1].stale; c.save(); c.clearRect(0, 0, w, h); c.beginPath(); c.roundRect(4, 4, w - 8, h - 8, 26); c.clip(); c.fillStyle = '#070b10'; c.fillRect(0, 0, w, h);
      c.save(); c.translate(w, 0); c.scale(-1, 1); if (A.images[1].width > 16) c.drawImage(A.images[1], 0, 0, w, h); c.restore();
      if (stale) { c.fillStyle = 'rgba(5,8,12,.65)'; c.fillRect(0, 0, w, h); c.fillStyle = '#ff7079'; c.font = '800 54px system-ui'; c.textAlign = 'center'; c.fillText('FROZEN PICTURE', w / 2, h / 2); } else if (g && A.models) A.guide.paint(c, w, h, A.models.rear, g.rear, { mirror: true, scale: 1.5 });
      c.restore(); c.strokeStyle = g && g.rear.tone === 'bad' ? '#f0454f' : '#243140'; c.lineWidth = 8; c.beginPath(); c.roundRect(4, 4, w - 8, h - 8, 26); c.stroke(); c.fillStyle = 'rgba(5,9,13,.8)'; c.beginPath(); c.roundRect(w / 2 - 130, 14, 260, 44, 12); c.fill(); c.fillStyle = '#fff'; c.font = '700 24px system-ui'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText('REAR · as in a mirror', w / 2, 37); c.textBaseline = 'alphabetic';
      gl.bindTexture(gl.TEXTURE_2D, this.mirrorTex); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, this.mirrorCanvas); gl.generateMipmap(gl.TEXTURE_2D);
    }
    const said = JSON.stringify([v.prompt, v.notice]); if (said !== this.saidAt) { this.saidAt = said; this.dirty.caption = this.dirty.mission = true; }
  }
  // Vibration and beeps like a car's parking sensors: faster as something comes closer, a long one when the stop zone has stopped it.
  feel(v, now, pulse) {
    const g = v.guide, stop = v.hold.startsWith('ZONE_STOP'); if (stop && !this.stopped && this.drove) { pulse(1, 320); if (this.beeps) tone(320, 0, 0.28, 0.12); } this.stopped = stop; if (v.armed) this.drove = true; else if (!stop) this.drove = false;
    if (!v.armed || !g || g.free == null || g.way === 'still') return; const turn = g.way === 'turn', room = turn ? g.free / 0.3 : (g.free - 0.5) / 0.6; if (room > 1) return;
    if (now - (this.beepAt || 0) < 110 + 520 * Math.max(0, room)) return; this.beepAt = now; pulse(0.25 + 0.5 * (1 - Math.max(0, room)), 45); if (this.beeps) tone(turn ? 660 : 880, 0, 0.05, 0.05);
  }
  monitorCam() { return this.source === 'drive' ? -1 : this.source === 'rear' ? 1 : this.source === 'front' ? 0 : 2; }
  refresh(now) {
    const v = this.api.view(), mon = this.monitorCam(), seen = mon < 0 ? [this.main] : [this.main, mon], key = [this.main, this.source, ...seen.map((i) => this.api.cams[i].shown), ...seen.map((i) => v.cams[i].stale)].join();
    store.connected = v.linkUp; store.robot = v.live; store.frameAt = v.cams[this.main].stale ? 0 : performance.now();
    if (key !== this.stamp) {
      this.stamp = key; const g = this.atlas.getContext('2d'); g.fillStyle = '#070b10'; g.fillRect(0, 0, AW, AH);
      const put = (i, t, size) => {
        const img = this.api.images[i], c = v.cams[i]; if (!c.has || img.width <= 16) return;
        const k = Math.min(t.w / img.width, t.h / img.height), w = img.width * k, h = img.height * k; g.drawImage(img, t.x + (t.w - w) / 2, t.y + (t.h - h) / 2, w, h);
        if (c.stale) { g.fillStyle = 'rgba(5,8,12,.62)'; g.fillRect(t.x, t.y, t.w, t.h); g.fillStyle = '#ff7079'; g.font = '800 ' + size + 'px system-ui'; g.textAlign = 'center'; g.fillText('FROZEN PICTURE', t.x + t.w / 2, t.y + t.h / 2); }
      };
      put(this.main, MAIN, 96); if (mon >= 0) put(mon, MON, 72);
      if (this.main === 1) { g.fillStyle = 'rgba(5,9,13,.8)'; g.fillRect(810, 30, 300, 78); g.fillStyle = '#ffc58a'; g.font = '800 45px system-ui'; g.textAlign = 'center'; g.fillText('REAR VIEW', 960, 86); }
      store.frame = this.atlas; store.frameSeq++;
    }
    if (v.pin && !this.isOpen('mission')) this.slots.mission.open = true;       // the code keypad must be in view
    this.assist(v, now); this.found(v, now); if (this.mate) { if (!this.watching) mate.guide(v, now); const k = JSON.stringify([mate.mate.state, mate.mate.card, mate.mate.text, now < mate.mate.until, mate.mate.listening]); if (k !== this.mateKey) { this.mateKey = k; this.dirty.assistant = this.dirty.caption = this.dirty.float = true; } }
    super.refresh(now);
  }
  cycleSource(to) {
    const other = this.main === 0 ? 'rear' : 'front', list = ['ptz', 'thermal', other, 'drive'];
    this.source = to === 'other' ? other : to && list.includes(to) ? to : list[(list.indexOf(this.source) + 1) % list.length];
    this.before = null;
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
    const hit = ray && ray.hit, a = this.api.actions; if (this.mate && hit && (hit.id === 'pick' || hit.surface === 'monitor')) return this.inspect(ray); if (!hit || !hit.id || hit.id === 'pick') return false;
    const id = hit.id;
    this.pressed = { surface: hit.surface, id }; this.pressedUntil = performance.now() + 180; setTimeout(() => { this.dirty[hit.surface] = true; }, 200);
    if (id === 'deselect') { mate.mate.card = null; mate.hush(); } else if (id === 'again') mate.again(); else if (id === 'more') mate.ask('what is it used for'); else if (id === 'begin') this.welcome = false; else if (id === 'halt') a.stop(); else if (id === 'take') a.take(); else if (id === 'enable') a.enable(); else if (id === 'next') a.next(); else if (id === 'finish') a.finish(); else if (id.startsWith('pace:')) a.speedTo(Number(id.slice(5))); else if (id === 'beeps') this.beeps = !this.beeps;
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
  pick() { this.gone = false; this.travel = 0; return true; }
  // The box around what was pointed at and the card beside it. Both go away as soon as the robot moves: they belong to the place
  // it stood at, and nothing may cover the view while driving. The box's depth is drawn, not measured.
  found(v, now) {
    const k = mate.mate.card, o = v.odom; if (o) { this.travel = Math.abs(o.vx) + Math.abs(o.wz) > 0.03 ? (this.travel || 0) + (now - (this.foundAt || now)) : 0; if (this.travel > 350 && k) this.gone = true; } this.foundAt = now;
    this.showCard = !!(this.mate && k && !this.gone && !this.menu && !this.welcome);
    const look = this.mate && !this.gone && !k && mate.mate.state === 'looking' ? mate.target() : null, on = this.showCard && k.box && k.box.cam === this.main, models = this.api.models; this.boxRuns = [];
    this.boxKey = models && on ? k.box.uv.join() : models && look && look.cam === this.main ? 'looking' : ''; if (!this.boxKey) return;
    const gl = this.gl, cam = this.main === 1 ? models.rear : models.front, s = this.main === 1 ? -1 : 1, data = [], H = 9 / 16, ease = (x) => 1 - Math.pow(1 - clamp(x, 0, 1), 3);
    const dir = (q) => { const r = cam.ray(clamp(q[0], 0.002, 0.998), clamp(q[1], 0.002, 0.998)); return [-s * r[1], r[2], -s * r[0]]; }, mid = (p, q, t) => [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t];
    const line = (p, q, wide, N = 8) => { for (let i = 0; i < N; i++) { const a = dir(mid(p, q, i / N)), c = dir(mid(p, q, (i + 1) / N)), t = [c[0] - a[0], c[1] - a[1], c[2] - a[2]], n = [a[1] * t[2] - a[2] * t[1], a[2] * t[0] - a[0] * t[2], a[0] * t[1] - a[1] * t[0]], l = (Math.hypot(...n) || 1) / (wide * 1.6), w = n.map((e) => e / l), P = (e, g) => e.map((r, m) => r + w[m] * g); data.push(...P(a, 1), ...P(a, -1), ...P(c, 1), ...P(c, 1), ...P(a, -1), ...P(c, -1)); } };
    const quad = (A, B, C, D) => { const [p, q, r, t] = [A, B, C, D].map(dir); data.push(...p, ...q, ...r, ...p, ...r, ...t); }, run = (rgb, al, go) => { const first = data.length / 3; go(); this.boxRuns.push({ first, n: data.length / 3 - first, c: [...rgb.map((e) => e * al), al] }); };
    const glow = (rgb, wide, al, go) => { for (const [w, m] of [[5.5, 0.07], [2.8, 0.16], [1, 1]]) run(rgb, al * m, () => go(wide * w)); };
    const path = (pts, w) => { for (let i = 0; i + 1 < pts.length; i++) line(pts[i], pts[i + 1], w, 3); };
    if (!on) {                                                        // looking: a target ring that turns and breathes
      const r = 0.026 + 0.003 * Math.sin(now / 160), arc = (R, a0, a1) => Array.from({ length: 9 }, (_, i) => { const t = a0 + (a1 - a0) * i / 8; return [look.u + R * Math.cos(t) * H, look.v + R * Math.sin(t)]; });
      glow([0.2, 0.8, 1], 0.0013, 0.95, (w) => { for (let i = 0; i < 3; i++) path(arc(r * 1.9, now / 380 + i * 2.094, now / 380 + i * 2.094 + 1.25), w); }); glow([1, 1, 1], 0.0009, 0.7, (w) => { for (let i = 0; i < 4; i++) path(arc(r * 1.2, -now / 300 + i * 1.571, -now / 300 + i * 1.571 + 0.7), w); });
    } else {
      const sure = k.sure === 'yes', main = sure ? [0.16, 0.76, 1] : [1, 0.7, 0.22], age = (now - (this.boxAt || (this.boxAt = now))) / 420, e = ease(age), grow = 1 + 0.35 * (1 - e), [x0, y0, x1, y1] = k.box.uv, cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, w2 = (x1 - x0) / 2 * grow, h2 = (y1 - y0) / 2 * grow;
      const f = [[cx - w2, cy - h2], [cx + w2, cy - h2], [cx + w2, cy + h2], [cx - w2, cy + h2]], z = 1 - 0.2 * e, dx = clamp((Math.abs(0.5 - cx) < 0.08 ? 0.08 : 0.5 - cx) * 0.36, -w2 * 0.6, w2 * 0.6) * e, dy = -h2 * 0.36 * e, b = f.map(([x, y]) => [cx + (x - cx) * z + dx, cy + (y - cy) * z + dy]), breathe = 0.86 + 0.14 * Math.sin(now / 520);
      run(main, 0.055 * e, () => quad(...f)); run(main, 0.085 * e, () => { quad(f[0], f[1], b[1], b[0]); }); run(main, 0.05 * e, () => { const i = dx > 0 ? [1, 2] : [0, 3]; quad(f[i[0]], f[i[1]], b[i[1]], b[i[0]]); });
      run(main, 0.5 * e, () => { for (let i = 0; i < 4; i++) { line(b[i], b[(i + 1) % 4], 0.0007); line(f[i], b[i], 0.0009); } }); run(main, 0.4 * e, () => { for (let i = 0; i < 4; i++) line(f[i], f[(i + 1) % 4], 0.0006); });
      // rounded, glowing corners
      const arm = clamp(Math.min(w2 / H, h2) * 0.5, 0.012, 0.06), rad = arm * 0.38; glow(main, 0.0021, breathe, (w) => { for (let i = 0; i < 4; i++) { const sx = i === 0 || i === 3 ? 1 : -1, sy = i < 2 ? 1 : -1, [X, Y] = f[i], pts = [[X, Y + sy * arm], [X, Y + sy * rad]]; for (let j = 1; j < 6; j++) { const t = j / 6 * Math.PI / 2; pts.push([X + sx * rad * H * (1 - Math.cos(t)), Y + sy * rad * (1 - Math.sin(t))]); } pts.push([X + sx * rad * H, Y], [X + sx * arm * H, Y]); path(pts, w); } });
      run([1, 1, 1], 0.9 * e, () => { for (const q of b) { const d = 0.0022; quad([q[0] - d * H, q[1] - d], [q[0] + d * H, q[1] - d], [q[0] + d * H, q[1] + d], [q[0] - d * H, q[1] + d]); } });
      // a scan passes over it while the web is asked, then rests
      if (k.stage === 'web' || age < 4) { const t = (now % 1500) / 1500, y = cy - h2 + 2 * h2 * t, tail = Math.min(0.05, h2 * 0.5); glow(main, 0.0012, 0.85 * Math.sin(Math.PI * t), (w) => line([cx - w2, y], [cx + w2, y], w)); for (let i = 0; i < 4; i++) run(main, 0.1 * (1 - i / 4) * Math.sin(Math.PI * t), () => { const A = Math.max(cy - h2, y - tail * (i + 1) / 4), B = Math.max(cy - h2, y - tail * i / 4); quad([cx - w2, A], [cx + w2, A], [cx + w2, B], [cx - w2, B]); }); }
      // joined to its card
      if (this.cardSide) { const q = [cx + this.cardSide * w2, cy - h2 * 0.25], t = [q[0] + this.cardSide * 0.035 * e, q[1] - 0.01]; glow(main, 0.0009, 0.8 * e, (w) => line(q, t, w, 4)); run([1, 1, 1], 0.9 * e, () => { const d = 0.003; quad([q[0] - d * H, q[1] - d], [q[0] + d * H, q[1] - d], [q[0] + d * H, q[1] + d], [q[0] - d * H, q[1] + d]); }); }
    }
    if (!on || this.boxFor !== this.boxKey) { this.boxFor = this.boxKey; this.boxAt = now; }
    if (!this.box) { this.box = gl.createVertexArray(); this.boxBuf = gl.createBuffer(); gl.bindVertexArray(this.box); gl.bindBuffer(gl.ARRAY_BUFFER, this.boxBuf); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 12, 0); gl.bindVertexArray(null); }
    gl.bindBuffer(gl.ARRAY_BUFFER, this.boxBuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.DYNAMIC_DRAW);
  }
  placeTags() {
    super.placeTags(); const k = mate.mate.card, was = !!this.floatModel; this.floatModel = null;
    if (this.showCard) {
      let az = k.az, el = k.el; const cam = this.api.models && (k.cam === 1 ? this.api.models.rear : this.api.models.front);
      let half = 4; if (k.box && cam) { const s = k.cam === 1 ? -1 : 1, A = (u) => { const r = cam.ray(u, (k.box.uv[1] + k.box.uv[3]) / 2); return Math.atan2(-s * r[1], s * r[0]) / RAD; }, l = A(clamp(k.box.uv[0], 0.01, 0.99)), r = A(clamp(k.box.uv[2], 0.01, 0.99)); az = (l + r) / 2; half = Math.min(18, Math.abs(r - l) / 2); }
      const side = this.cardSide = az > 18 ? -1 : 1, ca = az + side * (half + 12.5), ce = clamp(el + 5, 1, 20), q = 3.2, h = this.head; this.floatModel = M.trs(h[0] + q * Math.cos(ce * RAD) * Math.sin(ca * RAD), h[1] + q * Math.sin(ce * RAD), h[2] - q * Math.cos(ce * RAD) * Math.cos(ca * RAD), -ca * RAD, ce * RAD, 1.2, 0.8, 1);
    }
    if (was !== !!this.floatModel) this.dirty.float = true;
  }
  // Point and trigger: which place of which picture the ray rests on, and off to the companion.
  inspect(ray) {
    const A = this.api, hit = ray.hit, cams = A.models, i = this.main; if (A.view().pin) return false;
    if (hit.surface === 'monitor') { const n = this.monitorCam(); return n >= 0 && !A.view().cams[n].stale && this.pick() && mate.look(A.images[n], hit.u, hit.v, -1, 0, 6); }
    if (A.view().cams[i].stale) { this.say('The picture is not live'); return false; }
    const az = ray.az * RAD, el = ray.el * RAD, d = [Math.cos(el) * Math.sin(az), Math.sin(el), -Math.cos(el) * Math.cos(az)], cam = cams && (i === 1 ? cams.rear : cams.front), s = i === 1 ? -1 : 1; let p;
    if (cam) p = cam.project([0, 1, 2].map((k) => cam.C[k] + 50 * [-d[2] * s, -d[0] * s, d[1]][k])); else { const t = Math.tan(FRONT_HFOV / 2 * RAD); p = [0.5 + d[0] / -d[2] / t / 2, 0.5 - d[1] / -d[2] / (t * 9 / 16) / 2]; }
    return !!p && p[0] > 0 && p[0] < 1 && p[1] > 0 && p[1] < 1 && this.pick() && mate.look(A.images[i], p[0], p[1], i, ray.az, ray.el);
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
  let exiting = false; window.liveopsDeck = deck; const outside = share('real', (k) => ({ main: k.main, mirror: !!k.mirrorOn, beeps: k.beeps, mate: { ready: mate.mate.ready, state: mate.mate.state, card: mate.mate.card, text: performance.now() < mate.mate.until ? mate.mate.text : '', role: mate.mate.role, listening: mate.mate.listening, gone: !!k.gone }, ...api.mirrorOut() }));
  session.addEventListener('visibilitychange', () => { if (session.visibilityState === 'hidden') deck.auto.drop(); else if (session.visibilityState === 'visible' && deck.auto.state === 'off') deck.auto.begin(); });
  space.addEventListener('reset', () => deck.auto.begin());
  deck.mate = true; mate.start(api, () => { const r = deck.rays.find((q) => q.hand === 'right'); if (r && r.hit) deck.inspect(r); });
  const hooks = { recentre: () => { if (headMatrix) deck.realign(headMatrix); }, exit: () => { exiting = true; session.end(); } };
  session.addEventListener('select', (e) => { if (!deck.worn) return; const ray = deck.rays.find((r) => r.source === e.inputSource); if (ray) deck.press(ray, hooks); });
  session.addEventListener('end', () => { if (ended) return; ended = true; deck.endGrab(); outside.stop(); mate.stop(); api.actions.stick(null); onEnd && onEnd(exiting); });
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
        mate.mic(!!now[1] && deck.worn);
      } else {
        if (edge(4) && deck.worn && !deck.welcome) api.actions.next();          // A: the next step, whatever it is now
        else if (edge(4) && deck.welcome) deck.welcome = false;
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
    deck.feel(api.view(), time, (strength, ms) => { for (const q of session.inputSources) { const a = q.gamepad && q.gamepad.hapticActuators && q.gamepad.hapticActuators[0]; if (a && a.pulse) a.pulse(strength, ms).catch(() => { }); } });
    deck.refresh(performance.now()); outside.frame(deck, deck.worn ? headMatrix : null, deck.rays);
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
  const outside = params.has('share') ? share('real', (k) => ({ main: k.main, mirror: !!k.mirrorOn, beeps: k.beeps, mate: { ready: mate.mate.ready, state: mate.mate.state, card: mate.mate.card, text: performance.now() < mate.mate.until ? mate.mate.text : '', role: mate.mate.role, listening: mate.mate.listening, gone: !!k.gone }, ...api.mirrorOut() })) : null;          // for tests: the preview acts as the headset
  if (params.has('mate')) { deck.mate = true; mate.start(api, () => { if (deck.rays[0] && deck.rays[0].hit) deck.inspect(deck.rays[0]); }); window.mateTest = mate; }
  window.realPreview = { deck, api, pressId, look: (a, e) => { az = a; el = e; } };
  const frame = (time) => {
    requestAnimationFrame(frame);
    const w = canvas.width, h = canvas.height, projection = M.perspective(2 * Math.atan(Math.tan(fov / 2) / (w / h)), w / h, 0.05, 100), head = M.trs(0, 1.5, 0, -az * RAD, el * RAD), view = M.invert(head);
    deck.track(head);
    if (mouse) { const nx = mouse[0] / innerWidth * 2 - 1, ny = 1 - mouse[1] / innerHeight * 2, inv = M.invert(M.mul(projection, view)), n = M.point4(inv, [nx, ny, -1]), q = M.point4(inv, [nx, ny, 1]), d = [q[0] - n[0], q[1] - n[1], q[2] - n[2]], l = Math.hypot(...d);
      deck.setRays([{ hand: 'right', origin: n, direction: d.map((k) => k / l), hidden: true }]); }
    api.sendFrame(); deck.refresh(performance.now()); if (outside) outside.frame(deck, head, deck.rays);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.clearColor(0.018, 0.026, 0.036, 1); gl.clear(gl.COLOR_BUFFER_BIT);
    deck.draw([{ x: 0, y: 0, w, h, eye: 'left', projection, view }]);
  };
  requestAnimationFrame(frame);
}

// The outsiders' screen (mirror.html): the same cockpit, moved by the headset that is being worn. It has its own pictures and
// robot status; what only the headset knows (control, stick, messages) comes with the state. A code being entered is never shown.
export function startRealMirror(canvas, api) {
  const gl = makeContext(canvas), deck = new RealDeck(gl, api, false); deck.mate = deck.watching = true; deck.save = () => { }; deck.beeps = false;
  window.realMirrorApi = api;                 // for tests
  follow(canvas, gl, deck, 'real', (s) => { const o = s.own || {}; deck.main = o.main === 1 ? 1 : 0; if (o.mate) { const m = o.mate; Object.assign(mate.mate, { ready: m.ready, state: m.state, card: m.card, text: m.text, role: m.role, listening: m.listening, until: m.text ? performance.now() + 1600 : 0 }); deck.gone = m.gone; deck.travel = 0; } deck.mirrorOn = o.mirror ? performance.now() : 0; api.mirrorIn(o); deck.wasArmed = api.view().armed; deck.idleAt = 0; });
}
