// A pretend headset for the tests: the page's own WebXR code runs unchanged against it. window.fakeXR moves the head.
(() => {
  const R = Math.PI / 180, H = window.fakeXR = { x: 0, y: 1.6, z: 0, yaw: 0, pitch: 0, roll: 0, tracked: true, asleep: false, sway: true, stick: [0, 0], frames: 0, buttons: { left: {}, right: {} }, right: { x: 0.2, y: 1.1, z: -0.2, yaw: 0, pitch: -70 } };
  const mat = (o, s = 0) => { const [cy, sy, cp, sp, cr, sr] = [o.yaw || 0, o.pitch || 0, o.roll || 0].flatMap((a) => [Math.cos(a * R), Math.sin(a * R)]);
    return new Float32Array([cy * cr + sy * sp * sr, cp * sr, -sy * cr + cy * sp * sr, 0, -cy * sr + sy * sp * cr, cp * cr, sy * sr + cy * sp * cr, 0, sy * cp, -sp, cy * cp, 0, o.x + s, o.y + s / 2, o.z, 1]); };
  const inv = (m) => { const o = new Float32Array(16); for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) o[i * 4 + j] = m[j * 4 + i]; for (let j = 0; j < 3; j++) o[12 + j] = -(m[j * 4] * m[12] + m[j * 4 + 1] * m[13] + m[j * 4 + 2] * m[14]); o[15] = 1; return o; };
  const proj = (() => { const f = 1 / Math.tan(50 * R), n = 0.05, q = 100, o = new Float32Array(16); o[0] = f * 9 / 14; o[5] = f; o[10] = (q + n) / (n - q); o[11] = -1; o[14] = 2 * q * n / (n - q); return o; })();
  let session = null; class Space extends EventTarget { }
  class Session extends EventTarget {
    constructor() { super(); this.renderState = {}; this.environmentBlendMode = 'opaque'; this.visibilityState = 'visible'; this.grips = { left: new Space(), right: new Space() };
      this.inputSources = ['left', 'right'].map((handedness) => ({ handedness, targetRaySpace: this.grips[handedness], gamepad: { get axes() { return handedness === 'left' ? [0, 0, ...H.stick] : [0, 0, 0, 0]; }, get buttons() { return [0, 1, 2, 3, 4, 5].map((i) => ({ pressed: !!H.buttons[handedness][i] })); } } })); }
    updateRenderState(s) { Object.assign(this.renderState, s); }
    async requestReferenceSpace() { return this.space = new Space(); }
    requestAnimationFrame(cb) { this.cb = cb; return 1; }
    end() { if (this.ended) return; this.ended = true; session = null; this.dispatchEvent(new Event('end')); }
  }
  const frame = { getViewerPose() { if (!H.tracked) return null; const m = mat(H, H.sway ? 0.004 * Math.sin(H.frames / 5) : 0), t = { matrix: m, inverse: { matrix: inv(m) } }; return { transform: t, views: [{ eye: 'left', projectionMatrix: proj, transform: t }] }; },
    getPose(sp) { const o = sp === session.grips.right ? H.right : { x: -0.2, y: 1.1, z: -0.2, pitch: -70 }, m = mat(o); return { transform: { matrix: m } }; } };
  const real = window.requestAnimationFrame.bind(window), tick = (t) => { real(tick); if (session && !H.asleep && session.cb) { const cb = session.cb; session.cb = null; H.frames++; H.walk(t); cb(t, frame); } }; real(tick);
  Object.defineProperty(navigator, 'xr', { configurable: true, value: { isSessionSupported: async () => true, requestSession: async () => session = new Session() } });
  window.XRWebGLLayer = class { constructor(s, gl) { this.framebuffer = null; this.gl = gl; } getViewport() { return { x: 0, y: 0, width: this.gl.canvas.width, height: this.gl.canvas.height }; } static getNativeFramebufferScaleFactor() { return 1; } };
  // move like a person: turn at most 140° and go at most 1.2 m in a second, the short way round
  let goal = null, at = 0; H.glide = (k) => { goal = { ...k }; at = 0; };
  H.walk = (t) => { const dt = at ? Math.min(0.1, (t - at) / 1000) : 0; at = t; if (!goal) return;
    for (const [k, v] of Object.entries(goal)) { const turn = 'yaw pitch roll'.includes(k); let d = v - H[k]; if (turn) d = ((d + 540) % 360) - 180; const m = (turn ? 140 : 1.2) * dt; H[k] += Math.max(-m, Math.min(m, d)); if (Math.abs(d) <= m) delete goal[k]; }
    if (!Object.keys(goal).length) goal = null; };
  H.sleep = (on) => { H.asleep = on; if (session) { session.visibilityState = on ? 'hidden' : 'visible'; session.dispatchEvent(new Event('visibilitychange')); } };
  H.reset = () => session.space.dispatchEvent(new Event('reset')); H.end = () => session.end(); H.on = () => !!session;
  H.trigger = () => { const e = new Event('select'); e.inputSource = session.inputSources[1]; session.dispatchEvent(e); };
  // Where the centre monitor and the main picture are, seen from the head: degrees to the side, and how far up or down.
  H.where = () => { const d = window.liveopsDeck, look = (p) => { const x = p[0] - H.x, y = p[1] - H.y, z = p[2] - H.z, yaw = Math.atan2(-x, -z) / R; return { side: ((yaw - H.yaw + 540) % 360) - 180, el: Math.atan2(y, Math.hypot(x, z)) / R, far: Math.hypot(x, y, z) }; };
    const at = (m) => [0, 1, 2].map((i) => d.rig[i] * m[12] + d.rig[4 + i] * m[13] + d.rig[8 + i] * m[14] + d.rig[12 + i]), front = Math.atan2(d.rig[8], d.rig[0]) / R;
    return { ...look(at(d.models.monitor)), front: ((front - H.yaw + 540) % 360) - 180, state: d.auto.state, height: d.height, swing: d.swing, slots: Object.fromEntries(Object.entries(d.slots).map(([k, s]) => [k, Math.round(s.az)])) }; };
})();
