// Real Robot in the headset (VR or mixed reality): the front camera ahead, the rear camera above it like a mirror, and a
// console below with the top-down zone view, the robot's state and the controls. It shows what real.js shows and uses
// the same actions: nothing here talks to the robot by itself.
//   left stick   drive (forward/back, turn)        left stick press  STOP
//   right A      Enable drive                       right B           STOP
//   trigger      press the console button the ray points at
import { M } from './mat.js';

export async function xrSupport() {
  if (!navigator.xr) return { ar: false, vr: false };
  const ok = (mode) => navigator.xr.isSessionSupported(mode).catch(() => false);
  return { ar: await ok('immersive-ar'), vr: await ok('immersive-vr') };
}

const VS = `#version 300 es
in vec3 aPos; in vec2 aUV; uniform mat4 uMVP; out vec2 vUV;
void main() { vUV = aUV; gl_Position = uMVP * vec4(aPos, 1.0); }`;
const FS = `#version 300 es
precision mediump float; in vec2 vUV; uniform sampler2D uTex; uniform vec4 uTint; uniform float uGrey; out vec4 o;
void main() { vec4 c = texture(uTex, vUV); float g = dot(c.rgb, vec3(.3, .59, .11)); c.rgb = mix(c.rgb, vec3(g), uGrey); o = c * uTint; }`;
const HUD_W = 1280, HUD_H = 800;
const shape = (v) => { const a = Math.abs(v); return a < 0.15 ? 0 : Math.sign(v) * Math.pow((a - 0.15) / 0.85, 1.5); };

class Scene {
  constructor(gl, api, passthrough) {
    this.gl = gl; this.api = api; this.passthrough = passthrough;
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
    const p = this.p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    this.u = { mvp: gl.getUniformLocation(p, 'uMVP'), tex: gl.getUniformLocation(p, 'uTex'), tint: gl.getUniformLocation(p, 'uTint'), grey: gl.getUniformLocation(p, 'uGrey') };
    const buffer = (data, loc, size, usage = gl.STATIC_DRAW) => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, usage); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0); return b; };
    const aPos = gl.getAttribLocation(p, 'aPos'), aUV = gl.getAttribLocation(p, 'aUV');
    this.quad = gl.createVertexArray(); gl.bindVertexArray(this.quad);
    buffer(new Float32Array([-.5, -.5, 0, .5, -.5, 0, .5, .5, 0, -.5, .5, 0]), aPos, 3); buffer(new Float32Array([0, 1, 1, 1, 1, 0, 0, 0]), aUV, 2);
    this.line = gl.createVertexArray(); gl.bindVertexArray(this.line);
    this.linePos = buffer(new Float32Array(6), aPos, 3, gl.DYNAMIC_DRAW); buffer(new Float32Array([0, 0, 1, 1]), aUV, 2);
    gl.bindVertexArray(null);
    const tex = (fill) => { const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(fill));
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); return t; };
    this.white = tex([255, 255, 255, 255]); this.cam = [tex([8, 12, 18, 255]), tex([8, 12, 18, 255])]; this.camSeen = [0, 0];
    this.hud = document.createElement('canvas'); this.hud.width = HUD_W; this.hud.height = HUD_H; this.hudTex = tex([14, 20, 27, 255]);
    this.tagCanvas = [0, 1].map(() => { const c = document.createElement('canvas'); c.width = 512; c.height = 64; return c; }); this.tagTex = [tex([0, 0, 0, 0]), tex([0, 0, 0, 0])];
    // where things are (metres; the operator stands at the origin looking along -z)
    this.models = {
      // front picture straight ahead (16:9, 2.6 m wide at 2.4 m), rear picture above it like a mirror, console below at
      // hand height, tilted towards the eye. Spaced so that from a standing eye (about 1.6 m) nothing covers anything.
      front: M.trs(0, 1.66, -2.4, 0, 0, 2.6, 1.4625, 1), rear: M.trs(0, 2.97, -2.35, 0, 0.2, 1.1, 0.619, 1),
      hud: M.trs(0, 0.72, -1.15, 0, -0.62, 1.44, 0.9, 1),
      tag: [M.trs(-0.84, 2.32, -2.39, 0, 0, 0.88, 0.11, 1), M.trs(-0.24, 3.215, -2.32, 0, 0.2, 0.56, 0.07, 1)],
    };
    this.hudInverse = M.invert(this.models.hud);
    this.buttons = []; this.hover = [null, null]; this.cursor = []; this.hudAt = 0; this.dirty = true;
  }

  // ---- console panel
  drawHud() {
    const g = this.hud.getContext('2d'), v = this.api.view(), W = HUD_W, H = HUD_H, colour = { ok: '#34c77b', warn: '#f5a623', bad: '#ff7079', dim: '#8f9dad', '': '#e9eef4' };
    g.clearRect(0, 0, W, H); g.fillStyle = 'rgba(11,16,22,.94)'; g.beginPath(); g.roundRect(0, 0, W, H, 28); g.fill(); g.strokeStyle = '#243243'; g.lineWidth = 3; g.stroke();
    g.textBaseline = 'middle'; g.textAlign = 'left';
    g.fillStyle = '#8f9dad'; g.font = '700 20px system-ui'; g.fillText('AROUND THE ROBOT · NOSE UP', 28, 36);
    this.api.drawTop(this.hud, 22, 60, 470, 400);
    g.fillStyle = '#8f9dad'; g.font = '700 18px system-ui'; g.fillText('STATUS LOG', 28, 484);
    v.log.slice(0, 6).forEach((e, i) => { const y = 512 + i * 24; g.font = '500 16px ui-monospace, monospace'; g.fillStyle = '#5d6b7b'; g.fillText(e.age.padStart(6), 28, y);
      g.font = '600 17px system-ui'; g.fillStyle = e.kind === 'zone' ? '#f5a623' : e.kind === 'robot' ? '#e9eef4' : '#8f9dad'; g.fillText((e.kind + ' · ' + e.text).slice(0, 44), 100, y); });
    const row = (y, label, [text, cls]) => { g.fillStyle = '#8f9dad'; g.font = '700 18px system-ui'; g.fillText(label, 28, y); g.fillStyle = colour[cls || '']; g.font = '600 21px system-ui'; g.fillText(String(text).slice(0, 36), 140, y); };
    row(666, 'ZONE', v.zoneText); row(694, 'DOCK', v.dockText); row(722, 'BASE', v.base);
    const ages = v.cams.map((c, i) => (i ? 'rear ' : 'front ') + (!c.has ? 'none' : c.stale ? 'FROZEN ' + c.age.toFixed(1) + ' s' : c.age.toFixed(2) + ' s ' + Math.round(c.fps) + '/s')).join(' · ');
    row(750, 'PICTURES', [ages, v.cams.some((c) => c.stale) ? 'bad' : v.cams.some((c) => c.age > 0.7) ? 'warn' : 'ok']);
    row(778, 'LINK', [v.linkLine, !v.linkUp ? 'bad' : (v.rtt || 0) > 400 || (v.latePct || 0) > 20 ? 'warn' : 'ok']);
    // right side: state, the one-line message, the buttons
    const X = 520, RW = W - X - 26;
    g.fillStyle = '#ffc58a'; g.font = '800 22px system-ui'; g.fillText('PHYSICAL ROBOT', X, 36);
    this.buttons = []; const hot = this.hover.filter(Boolean);
    g.fillStyle = colour[v.robot[1] || '']; g.font = '600 24px system-ui'; g.fillText(String(v.robot[0]).slice(0, 46), X, 76);
    g.fillStyle = colour[v.drive[1] || '']; g.font = '700 26px system-ui'; g.fillText('DRIVE · ' + String(v.drive[0]).toUpperCase().slice(0, 40), X, 116);
    const nc = { ok: ['rgba(52,199,123,.18)', '#34c77b'], warn: ['rgba(245,166,35,.18)', '#f5a623'], bad: ['rgba(240,69,79,.2)', '#ff7079'], info: ['rgba(28,171,230,.18)', '#45bdee'] }[v.next[1]] || ['#172230', '#e9eef4'];
    g.fillStyle = nc[0]; g.beginPath(); g.roundRect(X, 130, RW, 40, 10); g.fill();
    g.fillStyle = nc[1]; g.font = '700 22px system-ui'; g.fillText(('▶ ' + v.next[0]).slice(0, 60), X + 14, 151);
    const button = (id, label, x, y, w, h, enabled, style) => {
      const over = enabled && hot.includes(id);
      g.fillStyle = style === 'stop' ? (over ? '#ff5a63' : '#c2303a') : style === 'go' ? (over ? '#208a55' : '#17603c') : style === 'primary' ? (over ? '#45bdee' : '#1389bd') : style === 'confirm' ? '#8a5a12' : over ? '#243446' : '#172230';
      g.globalAlpha = enabled ? 1 : 0.38; g.beginPath(); g.roundRect(x, y, w, h, 12); g.fill(); g.strokeStyle = over ? '#e9eef4' : '#2c3d52'; g.lineWidth = over ? 3 : 2; g.stroke();
      g.fillStyle = '#fff'; g.textAlign = 'center';
      let size = style === 'stop' ? 34 : 22; g.font = (style === 'stop' ? '800 ' : '600 ') + size + 'px system-ui';
      while (size > 14 && g.measureText(label).width > w - 16) { size -= 1; g.font = '600 ' + size + 'px system-ui'; }     // long labels fit their button
      g.fillText(label, x + w / 2, y + h / 2 + 1); g.textAlign = 'left'; g.globalAlpha = 1;
      this.buttons.push({ id, x, y, w, h, enabled });
    };
    button('switch', 'Switch to simulated robot', W - 26 - 330, 12, 330, 46, true, '');
    button('stop', 'STOP', X, 178, RW, 96, true, 'stop');
    if (v.pin) {
      // control-code keypad in place of the controls
      g.fillStyle = '#e9eef4'; g.font = '700 26px system-ui'; g.fillText('Control code', X, 306);
      g.fillStyle = v.pin.reason === 'PIN_WRONG' ? '#ff7079' : v.pin.reason === 'PIN_LOCKED' ? '#f5a623' : '#8f9dad'; g.font = '500 20px system-ui';
      g.fillText(v.pin.reason === 'PIN_WRONG' ? 'Not right. Try again.' : v.pin.reason === 'PIN_LOCKED' ? 'Too many tries. Wait a minute.' : 'From the workstation. Asked once per headset.', X, 338);
      g.fillStyle = '#e9eef4'; g.font = '700 40px system-ui'; g.fillText(('●'.repeat(v.pin.entered) + '○'.repeat(Math.max(0, 6 - v.pin.entered))).split('').join(' '), X + 380, 318);
      const kw = (RW - 2 * 14) / 3, kh = 60, keys = ['1', '2', '3', '4', '5', '6', '7', '8', '9', 'del', '0', 'ok'];
      keys.forEach((k, i) => { const c = i % 3, r = Math.floor(i / 3); button('pin:' + k, k === 'del' ? 'Delete' : k === 'ok' ? 'OK' : k, X + c * (kw + 14), 362 + r * (kh + 12), kw, kh, true, k === 'ok' ? 'go' : ''); });
      button('pin:cancel', 'Cancel', X, 362 + 4 * (kh + 12), RW, 50, true, '');
      for (const c of this.cursor) { g.fillStyle = '#fff'; g.beginPath(); g.arc(c[0], c[1], 9, 0, 7); g.fill(); g.strokeStyle = '#0a1018'; g.lineWidth = 3; g.stroke(); }
      this.upload(v); return;
    }
    const half = (RW - 14) / 2;
    button('take', v.control.you ? 'Release control' : v.control.held ? 'Another screen has control' : 'Take control', X, 290, half, 70, (v.canDrive || v.canCmd) && v.linkUp && (v.control.you || !v.control.held), 'primary');
    button('enable', v.armed ? 'Drive enabled' : 'Enable drive (A)', X + half + 14, 290, half, 70, v.control.you && v.canDrive && !v.armed, 'go');
    const cols = 4, cw = (RW - 12 * (cols - 1)) / cols, list = v.commands;
    list.forEach((name, i) => { const c = i % cols, r = Math.floor(i / cols); button('cmd:' + name, (v.confirm === name ? 'Again: ' : '') + (this.api.LABEL[name] || name), X + c * (cw + 12), 376 + r * 68, cw, 58, v.control.you && v.canCmd, v.confirm === name ? 'confirm' : ''); });
    g.fillStyle = '#8f9dad'; g.font = '700 18px system-ui'; g.fillText('SPEED', X, 674);
    button('speed:-1', '−', X + 90, 648, 90, 54, true, ''); button('speed:1', '+', X + 330, 648, 90, 54, true, '');
    g.fillStyle = '#e9eef4'; g.font = '700 28px system-ui'; g.textAlign = 'center'; g.fillText(v.speed.toFixed(2) + ' m/s', X + 255, 676); g.textAlign = 'left';
    g.fillStyle = '#8f9dad'; g.font = '500 18px system-ui'; g.fillText('max ' + v.cap.toFixed(2), X + 440, 676);
    g.fillText(v.speeds || 'Left stick drives · A enable · B or stick press STOP', X, 740);
    // cursors
    for (const c of this.cursor) { g.fillStyle = '#fff'; g.beginPath(); g.arc(c[0], c[1], 9, 0, 7); g.fill(); g.strokeStyle = '#0a1018'; g.lineWidth = 3; g.stroke(); }
    this.upload(v);
  }

  upload(v) {
    const gl = this.gl; gl.bindTexture(gl.TEXTURE_2D, this.hudTex); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, this.hud);
    // the little tags on the two pictures: which camera, and how old the picture is
    v.cams.forEach((c, i) => {
      const t = this.tagCanvas[i], q = t.getContext('2d'); q.clearRect(0, 0, 512, 64); q.fillStyle = 'rgba(5,9,13,.85)'; q.beginPath(); q.roundRect(0, 0, 512, 64, 14); q.fill();
      q.textBaseline = 'middle'; q.font = '800 30px system-ui'; q.fillStyle = '#fff'; q.fillText(i ? 'REAR' : 'FRONT', 18, 33);
      q.font = '700 28px system-ui'; q.fillStyle = !c.has ? '#8f9dad' : c.stale ? '#ff7079' : c.age > 0.7 ? '#f5a623' : '#34c77b';
      q.fillText(!c.has ? 'no picture' : c.stale ? 'FROZEN · ' + c.age.toFixed(1) + ' s old' : c.age.toFixed(2) + ' s old', 150, 33);
      gl.bindTexture(gl.TEXTURE_2D, this.tagTex[i]); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, t);
    });
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    this.stale = v.cams.map((c) => c.stale);
  }

  // ---- pointing: rays in the scene's space, as [origin, direction]
  point(rays) {
    this.cursor = []; const before = this.hover.join('|');
    this.hover = rays.map((ray) => {
      if (!ray) return null;
      const o = M.point(this.hudInverse, ray[0]), d = M.dir(this.hudInverse, ray[1]);
      if (Math.abs(d[2]) < 1e-6) return null;
      const t = -o[2] / d[2]; if (t <= 0) return null;
      const x = o[0] + t * d[0], y = o[1] + t * d[1];
      if (Math.abs(x) > 0.5 || Math.abs(y) > 0.5) return null;
      const px = (x + 0.5) * HUD_W, py = (0.5 - y) * HUD_H; this.cursor.push([px, py]);
      const b = this.buttons.find((k) => px >= k.x && px <= k.x + k.w && py >= k.y && py <= k.y + k.h);
      return b && b.enabled ? b.id : null;
    });
    if (before !== this.hover.join('|') || this.cursor.length) this.dirty = true;
  }
  press(i) {
    const id = this.hover[i]; if (!id) return false;
    const a = this.api.actions;
    if (id === 'stop') a.stop(); else if (id === 'take') a.take(); else if (id === 'enable') a.enable(); else if (id.startsWith('cmd:')) a.command(id.slice(4));
    else if (id.startsWith('pin:')) a.pin(id.slice(4)); else if (id === 'switch') a.switchRobot(); else if (id.startsWith('speed:')) a.speed(Number(id.slice(6)));
    this.dirty = true; return true;
  }

  update(now) {
    const gl = this.gl;
    this.api.cams.forEach((c, i) => {
      const img = this.api.images[i];
      if (c.shown && c.shown !== this.camSeen[i] && img.width > 16) {
        this.camSeen[i] = c.shown; gl.bindTexture(gl.TEXTURE_2D, this.cam[i]);
        try { gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img); } catch (e) { /* picture replaced while uploading */ }
      }
    });
    if (this.dirty || now - this.hudAt > 200) { this.hudAt = now; this.dirty = false; this.drawHud(); }
  }

  draw(views, rays = []) {
    const gl = this.gl;
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.useProgram(this.p); gl.activeTexture(gl.TEXTURE0); gl.uniform1i(this.u.tex, 0);
    for (const view of views) {
      gl.viewport(view.x, view.y, view.w, view.h);
      const vp = M.mul(view.projection, view.view);
      const quad = (model, texture, tint = [1, 1, 1, 1], grey = 0) => {
        gl.uniformMatrix4fv(this.u.mvp, false, M.mul(vp, model)); gl.uniform4fv(this.u.tint, tint); gl.uniform1f(this.u.grey, grey);
        gl.bindTexture(gl.TEXTURE_2D, texture); gl.bindVertexArray(this.quad); gl.drawArrays(gl.TRIANGLE_FAN, 0, 4);
      };
      const stale = this.stale || [false, false];
      quad(this.models.front, this.cam[0], stale[0] ? [.4, .4, .4, 1] : [1, 1, 1, 1], stale[0] ? 1 : 0);
      quad(this.models.rear, this.cam[1], stale[1] ? [.4, .4, .4, 1] : [1, 1, 1, 1], stale[1] ? 1 : 0);
      quad(this.models.tag[0], this.tagTex[0]); quad(this.models.tag[1], this.tagTex[1]);
      quad(this.models.hud, this.hudTex);
      for (const ray of rays) {
        if (!ray) continue;
        const end = [ray[0][0] + ray[1][0] * 1.6, ray[0][1] + ray[1][1] * 1.6, ray[0][2] + ray[1][2] * 1.6];
        gl.bindVertexArray(this.line); gl.bindBuffer(gl.ARRAY_BUFFER, this.linePos); gl.bufferSubData(gl.ARRAY_BUFFER, 0, new Float32Array([...ray[0], ...end]));
        gl.uniformMatrix4fv(this.u.mvp, false, vp); gl.uniform4fv(this.u.tint, [.75, .85, .95, .75]); gl.uniform1f(this.u.grey, 0); gl.bindTexture(gl.TEXTURE_2D, this.white); gl.drawArrays(gl.LINES, 0, 2);
      }
    }
    gl.bindVertexArray(null);
  }
}

const context = (canvas) => { const gl = canvas.getContext('webgl2', { xrCompatible: true, alpha: true, antialias: true, premultipliedAlpha: true }); if (!gl) throw new Error('WebGL 2 is not available'); return gl; };

export async function startRealXR(canvas, mode, api, onEnd) {
  const session = await navigator.xr.requestSession(mode, { optionalFeatures: ['local-floor'] });
  const gl = context(canvas); await gl.makeXRCompatible();
  const layer = new XRWebGLLayer(session, gl, { alpha: true }); session.updateRenderState({ baseLayer: layer });
  let space, lift = 0;
  try { space = await session.requestReferenceSpace('local-floor'); } catch (e) { space = await session.requestReferenceSpace('local'); lift = -1.5; }   // no floor: put the scene around a standing head
  const passthrough = mode === 'immersive-ar' && session.environmentBlendMode !== 'opaque';
  const scene = new Scene(gl, api, passthrough), held = new Map(), world = M.trs(0, lift, 0);
  let ended = false, lastStick = 0;
  session.addEventListener('select', (e) => { const i = [...session.inputSources].indexOf(e.inputSource); if (i >= 0) scene.press(i); });
  session.addEventListener('end', () => { ended = true; api.actions.stick(null); onEnd && onEnd(); });
  api.endSession = () => session.end();
  const frame = (time, f) => {
    if (ended) return;
    session.requestAnimationFrame(frame);
    const pose = f.getViewerPose(space); if (!pose) return;
    const rays = []; let stick = null;
    [...session.inputSources].forEach((source, i) => {
      const p = source.targetRaySpace && f.getPose(source.targetRaySpace, space);
      if (p) { const m = p.transform.matrix; rays[i] = [[m[12], m[13] - lift, m[14]], [-m[8], -m[9], -m[10]]]; } else rays[i] = null;
      const pad = source.gamepad; if (!pad) return;
      const now = pad.buttons.map((b) => b.pressed), before = held.get(source) || [], edge = (k) => now[k] && !before[k]; held.set(source, now);
      if (source.handedness === 'left') {
        if (pad.axes.length >= 4) stick = [shape(-pad.axes[3]), shape(-pad.axes[2])];
        if (edge(3)) api.actions.stop();
      } else {
        if (edge(4)) api.actions.enable();
        if (edge(5) || edge(3)) api.actions.stop();
      }
    });
    // The stick value is refreshed every frame; a controller that drops out means 'released' (the robot side also has its dead-man).
    api.actions.stick(stick ? stick[0] : 0, stick ? stick[1] : 0); lastStick = time;
    api.sendFrame();                          // the drive stream follows the headset's own frames (20 Hz)
    scene.point(rays); scene.update(time);
    gl.bindFramebuffer(gl.FRAMEBUFFER, layer.framebuffer);
    gl.clearColor(passthrough ? 0 : 0.02, passthrough ? 0 : 0.03, passthrough ? 0 : 0.045, passthrough ? 0 : 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    scene.draw(pose.views.map((view) => { const vp = layer.getViewport(view); return { x: vp.x, y: vp.y, w: vp.width, h: vp.height, projection: view.projectionMatrix, view: M.mul(view.transform.inverse.matrix, world) }; }), rays);
  };
  session.requestAnimationFrame(frame);
  return session;
}

// Desktop preview of the headset scene (?simxr=1): drag to look, the mouse is the pointing ray, click presses.
export function startRealPreview(canvas, api) {
  const gl = context(canvas), scene = new Scene(gl, api, false);
  let yaw = 0, pitch = -0.12, drag = null, mouse = null;
  const resize = () => { canvas.width = innerWidth; canvas.height = innerHeight; }; addEventListener('resize', resize); resize();
  canvas.addEventListener('pointerdown', (e) => { drag = { x: e.clientX, y: e.clientY, moved: 0 }; });
  addEventListener('pointerup', () => { if (drag && drag.moved < 4) scene.press(0); drag = null; });
  addEventListener('pointermove', (e) => { mouse = [e.clientX, e.clientY]; if (!drag) return; drag.moved += Math.abs(e.clientX - drag.x) + Math.abs(e.clientY - drag.y);
    yaw -= (e.clientX - drag.x) * 0.003; pitch = Math.max(-1.2, Math.min(1.2, pitch - (e.clientY - drag.y) * 0.003)); drag.x = e.clientX; drag.y = e.clientY; });
  window.realPreview = { scene, look: (y, p) => { yaw = y; pitch = p; } };
  const frame = (time) => {
    requestAnimationFrame(frame);
    const w = canvas.width, h = canvas.height, projection = M.perspective(1.05, w / h, 0.05, 50), head = M.trs(0, 1.6, 0, yaw, pitch), view = M.invert(head);
    let ray = null;
    if (mouse) { const inv = M.invert(M.mul(projection, view)), nx = mouse[0] / innerWidth * 2 - 1, ny = 1 - mouse[1] / innerHeight * 2, a = M.point4(inv, [nx, ny, -1]), b = M.point4(inv, [nx, ny, 1]);
      const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], len = Math.hypot(...d); ray = [a, [d[0] / len, d[1] / len, d[2] / len]]; }
    scene.point([ray]); scene.update(time); api.sendFrame();          // same drive stream as in the headset
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.clearColor(0.02, 0.03, 0.045, 1); gl.clear(gl.COLOR_BUFFER_BIT);
    scene.draw([{ x: 0, y: 0, w, h, projection, view }], []);
  };
  requestAnimationFrame(frame);
}
