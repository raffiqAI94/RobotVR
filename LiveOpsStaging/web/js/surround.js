// The robot's surround camera on a flat screen: an ordinary perspective view cut out of the panorama,
// looking wherever the viewer drags it (or wherever the operator in the headset is looking).

const VS = `#version 300 es
in vec2 aPos; out vec2 vUV; void main(){ vUV = aPos * 0.5 + 0.5; gl_Position = vec4(aPos, 0.0, 1.0); }`;
const FS = `#version 300 es
precision highp float; in vec2 vUV; out vec4 o;
uniform sampler2D uTex; uniform vec4 uTile; uniform vec2 uAz; uniform vec2 uEl; uniform vec4 uView; uniform float uFull;
uniform vec4 uFTile; uniform vec4 uFBox; uniform float uFOn;   // the VR focus window (vr stream): tile, and azimuth/elevation box this frame
void main(){
  vec2 p = (vUV * 2.0 - 1.0) * vec2(uView.z * uView.w, uView.z);
  vec3 d = normalize(vec3(p, 1.0));
  float cp = cos(uView.y), sp = sin(uView.y), cy = cos(uView.x), sy = sin(uView.x);
  d = vec3(d.x, d.y * cp + d.z * sp, -d.y * sp + d.z * cp);
  d = vec3(d.x * cy + d.z * sy, d.y, -d.x * sy + d.z * cy);
  float az = degrees(atan(d.x, d.z)), el = degrees(asin(clamp(d.y, -1.0, 1.0)));
  vec2 t = vec2((az - uAz.x) / (uAz.y - uAz.x), (uEl.x - el) / (uEl.x - uEl.y));
  vec3 back = mix(vec3(0.035, 0.05, 0.07), vec3(0.015, 0.022, 0.03), vUV.y), c = back;
  if (t.x >= 0.0 && t.x <= 1.0 && t.y >= 0.0 && t.y <= 1.0) {
    float edge = smoothstep(0.0, 0.012, min(mix(min(t.x, 1.0 - t.x), 1.0, uFull), min(t.y, 1.0 - t.y)));   // a full circle has no left/right edge
    c = mix(back, texture(uTex, uTile.xy + t * uTile.zw).rgb, edge);
  }
  if (uFOn > 0.5) {
    float d = mod(az - 0.5 * (uFBox.x + uFBox.y) + 540.0, 360.0) - 180.0;
    vec2 f = vec2(d / (uFBox.y - uFBox.x) + 0.5, (uFBox.z - el) / (uFBox.z - uFBox.w));
    if (f.x >= 0.0 && f.x <= 1.0 && f.y >= 0.0 && f.y <= 1.0) c = mix(c, texture(uTex, uFTile.xy + f * uFTile.zw).rgb, smoothstep(0.0, 0.05, min(min(f.x, 1.0 - f.x), min(f.y, 1.0 - f.y))));
  }
  o = vec4(c, 1.0);
}`;

export class Surround {
  constructor(canvas) {
    this.canvas = canvas; this.yaw = 0; this.pitch = -6; this.fov = 70; this.seq = -1; this.ok = false;
    const gl = this.gl = canvas.getContext('webgl2', { antialias: false, alpha: false });
    if (!gl) return;
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]]) { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s); }
    gl.bindAttribLocation(p, 0, 'aPos'); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) return;
    this.p = p; this.u = {}; for (const n of ['uTex', 'uTile', 'uAz', 'uEl', 'uView', 'uFull', 'uFTile', 'uFBox', 'uFOn']) this.u[n] = gl.getUniformLocation(p, n);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    this.tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, this.tex);
    for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    this.ok = true;
  }

  // Keep the view inside what the camera covers.
  look(yaw, pitch) {
    const t = this.tileInfo;
    const az = t ? t.az : [-110, 110], el = t ? t.el : [40, -50], half = this.fov / 2;
    const full = az[1] - az[0] >= 359;
    this.yaw = full ? ((((yaw + 180) % 360) + 360) % 360) - 180 : Math.max(az[0] + 20, Math.min(az[1] - 20, yaw));
    this.pitch = Math.max(el[1] + half * 0.6, Math.min(el[0] - half * 0.6, pitch));
  }

  // Direction (nose-relative azimuth and elevation) under a point of the canvas, 0..1 from the top-left.
  direction(u, v) {
    const R = Math.PI / 180, tv = Math.tan(this.fov * R / 2), aspect = this.canvas.width / this.canvas.height;
    let d = [(u * 2 - 1) * tv * aspect, (1 - v * 2) * tv, 1]; const n = Math.hypot(...d); d = d.map((x) => x / n);
    const cp = Math.cos(this.pitch * R), sp = Math.sin(this.pitch * R), cy = Math.cos(this.yaw * R), sy = Math.sin(this.yaw * R);
    d = [d[0], d[1] * cp + d[2] * sp, -d[1] * sp + d[2] * cp];
    d = [d[0] * cy + d[2] * sy, d[1], -d[0] * sy + d[2] * cy];
    return { az: Math.atan2(d[0], d[2]) / R, el: Math.asin(Math.max(-1, Math.min(1, d[1]))) / R };
  }

  // Where a direction appears on the canvas (0..1), or null when it is behind or outside the view.
  project(az, el) {
    const R = Math.PI / 180, a = az * R, e = el * R, y = this.yaw * R, p = this.pitch * R;
    let d = [Math.cos(e) * Math.sin(a), Math.sin(e), Math.cos(e) * Math.cos(a)];
    d = [d[0] * Math.cos(y) - d[2] * Math.sin(y), d[1], d[0] * Math.sin(y) + d[2] * Math.cos(y)];
    d = [d[0], d[1] * Math.cos(p) - d[2] * Math.sin(p), d[1] * Math.sin(p) + d[2] * Math.cos(p)];
    if (d[2] < 0.1) return null;
    const tv = Math.tan(this.fov * R / 2), aspect = this.canvas.width / this.canvas.height;
    const u = 0.5 + d[0] / d[2] / (tv * aspect) / 2, v = 0.5 - d[1] / d[2] / tv / 2;
    return u < 0 || u > 1 || v < 0 || v > 1 ? null : { u, v };
  }

  draw(frame, seq, tile, frameW, frameH, focus, pose) {
    if (!this.ok || !frame || !tile) return;
    const gl = this.gl, c = this.canvas, r = c.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = Math.max(2, Math.round(r.width * dpr)), h = Math.max(2, Math.round(r.height * dpr));
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
    this.tileInfo = tile;
    gl.viewport(0, 0, w, h); gl.useProgram(this.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.tex);
    if (seq !== this.seq) { this.seq = seq; try { gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, frame); } catch (e) { return; } }
    const R = Math.PI / 180;
    gl.uniform1i(this.u.uTex, 0);
    gl.uniform4f(this.u.uTile, tile.x / frameW, tile.y / frameH, tile.w / frameW, tile.h / frameH);
    gl.uniform2f(this.u.uAz, tile.az[0], tile.az[1]); gl.uniform2f(this.u.uEl, tile.el[0], tile.el[1]); gl.uniform1f(this.u.uFull, tile.az[1] - tile.az[0] >= 359 ? 1 : 0);
    gl.uniform4f(this.u.uView, this.yaw * R, this.pitch * R, Math.tan(this.fov * R / 2), w / h);
    const fOn = !!(focus && pose && pose.fa != null), span = (focus && focus.span) || [110, 64];
    gl.uniform1f(this.u.uFOn, fOn ? 1 : 0);
    if (fOn) {
      gl.uniform4f(this.u.uFTile, (focus.x + 1) / frameW, (focus.y + 1) / frameH, (focus.w - 2) / frameW, (focus.h - 2) / frameH);
      gl.uniform4f(this.u.uFBox, pose.fa - span[0] / 2, pose.fa + span[0] / 2, pose.fe + span[1] / 2, pose.fe - span[1] / 2);
    }
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }
}
