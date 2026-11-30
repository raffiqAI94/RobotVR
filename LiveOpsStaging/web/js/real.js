// Real Robot view: the physical robot through the TatweerXR bridge. Flat dashboard here; the headset scene is in realxr.js.
// Everything shown comes from the robot (cameras, safety state, obstacle zone); everything sent goes through the bridge's
// gates on the robot (one operator, neutral + enable, dead-man, stop zone, speed cap). This page adds no rights.
import { xrSupport, startRealXR, startRealPreview } from './realxr.js';

const $ = (id) => document.getElementById(id);
const query = new URLSearchParams(location.search);
const onHeadset = /OculusBrowser|Quest/i.test(navigator.userAgent);
let sock = null, hello = null, status = null, statusAt = 0, link = { up: false, since: Date.now() / 1000 }, offBS = 0, offSR = null, bestRtt = Infinity, events = [];
let control = { you: false, held: false }, seq = 0, lastReply = '', xrStick = null, confirm = null, pinAsk = null, pinBuf = '', inXR = false, xrMode = null, robotRtt = null, lastFrameSent = 0;
const pressed = new Set();
const cams = [{ rx: null, stamp: null, url: null, n: 0, bytes: 0 }, { rx: null, stamp: null, url: null, n: 0, bytes: 0 }];
const browserNow = () => Date.now() / 1000;
const robotNow = () => browserNow() + offBS + (offSR || 0);          // the robot's clock, as seen from this page
const fmt = (s) => s == null ? '—' : s < 10 ? s.toFixed(2) + ' s' : Math.round(s) + ' s';
const tx = (m) => { if (sock && sock.readyState === 1) sock.send(JSON.stringify(m)); };
const words = (s) => String(s || '').replace(/_/g, ' ').toLowerCase();

export const LABEL = { teleop_on: 'Teleop mode on', teleop_off: 'Teleop mode off', stand: 'Stand', sit: 'Sit', crawl: 'Crawl', lock: 'Lock', unlock: 'Unlock', walk_mode: 'Walk mode',
  front_light_on: 'Front light on', front_light_off: 'Front light off', rear_light_on: 'Rear light on', rear_light_off: 'Rear light off', dock: 'Dock', undock: 'Undock', dock_stop: 'Stop docking' };
const CONFIRM = ['dock', 'undock', 'lock', 'teleop_on'];

function connect() {
  const ws = sock = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/real/ws');
  ws.binaryType = 'arraybuffer';
  let pinger = null;
  ws.onopen = () => { pinger = setInterval(() => ws.send(JSON.stringify({ t: 'ping', t0: browserNow() })), 1000); };
  ws.onclose = () => { clearInterval(pinger); control = { you: false, held: false }; pressed.clear(); link = { up: false, since: link.up ? browserNow() + offBS : link.since, station: false }; setTimeout(connect, 1000); };
  ws.onmessage = (e) => {
    if (typeof e.data !== 'string') return onFrame(e.data);
    const d = JSON.parse(e.data);
    if (d.t === 'pong') { const now = browserNow(), rtt = now - d.t0; if (rtt <= bestRtt * 1.2) { bestRtt = Math.min(bestRtt, rtt); offBS = d.station_time - (d.t0 + rtt / 2); } }
    else if (d.t === 'clock') { if (d.robot_minus_station != null) offSR = d.robot_minus_station; if (d.rtt_ms != null) robotRtt = d.rtt_ms; }
    else if (d.t === 'link') link = d;
    else if (d.t === 'control') { control = d; if (!d.you) pressed.clear(); if (d.you) pinAsk = null; }
    else if (d.t === 'device_key') { try { localStorage.setItem('realDeviceKey', d.key); } catch (e) { /* private mode: the code is asked again next time */ } }
    else if (d.t === 'drive' && d.op !== 'frame') {
      if (d.op === 'acquire' && !d.ok && /^PIN/.test(d.result)) { askPin(d.result); return; }
      lastReply = `${d.op}: ${d.ok ? 'ok' : words(d.result)}`;
    }
    else if (d.t === 'cmd') lastReply = `${LABEL[d.name] || d.name}: ${d.ok ? 'sent · ' : ''}${words(d.result)}`;
    else if (d.t === 'hello') { hello = d; events = (d.events || []).slice().reverse(); drawEvents(); buildCommands(); }
    else if (d.t === 'status') { status = d; statusAt = browserNow(); }
    else if (d.t === 'zone_event') { events.unshift(d); events = events.slice(0, 8); drawEvents(); }
  };
}
function onFrame(buf) {
  const v = new DataView(buf);
  if (v.getUint32(0, false) !== 0x54585231 || v.getUint8(4) !== 1) return;          // "TXR1", camera frame
  const i = v.getUint8(5), c = cams[i]; if (!c) return;
  c.stamp = v.getFloat64(8, true); c.rx = v.getFloat64(16, true); c.n++; c.bytes = buf.byteLength - 28;
  const url = URL.createObjectURL(new Blob([new Uint8Array(buf, 28)], { type: 'image/jpeg' }));
  const img = $('img' + i); img.onload = () => { if (c.url) URL.revokeObjectURL(c.url); c.url = url; c.shown = c.n; }; img.src = url;
}

// ---- what every display (flat page and headset) shows: one place, so they never disagree
export function view() {
  const now = robotNow(), sAge = status ? browserNow() - statusAt : null, live = !!(status && sAge < 1.0 && link.up), r = status && status.robot, d = status && status.drive, z = status && status.zone;
  const canDrive = !!(hello && hello.write.drive), canCmd = !!(hello && hello.write.commands && hello.write.commands.length), armed = !!(d && d.armed && control.you);
  const robotText = r && r.state ? `${words(r.state).toUpperCase()} · owner ${r.owner || '—'} · ${r.posture || '—'}` : '';
  const cap = hello ? hello.limits.max_vx : 0.5;
  return {
    now, live, linkUp: link.up, canDrive, canCmd, armed, control, hello, status, zone: z, cap, events,
    cams: cams.map((c) => { const age = c.rx == null ? null : Math.max(0, now - c.rx); return { age, stale: c.rx != null && (age > 1.5 || !link.up), has: c.rx != null, n: c.n, bytes: c.bytes, lag: c.rx == null ? null : Math.max(0, c.rx - c.stamp) }; }),
    link: link.up ? [live ? 'live' : 'no status ' + fmt(sAge), live ? 'ok' : 'warn'] : ['LOST · ' + fmt(Math.max(0, browserNow() + offBS - link.since)), 'bad'],
    robot: !robotText ? ['—', 'dim'] : !live ? ['unknown · last seen ' + robotText, 'warn'] : [robotText + (r.estop || r.operator_estop ? ' · E-STOP' : ''), r.estop || r.operator_estop ? 'bad' : ''],
    detail: live && r && r.detail ? r.detail : '',
    base: !live ? ['—', 'dim'] : status.odom && Math.abs(status.odom.vx) + Math.abs(status.odom.wz) > 0.02 ? [`moving ${status.odom.vx.toFixed(2)} m/s`, 'warn'] : ['stationary', 'ok'],
    drive: !d ? ['—', 'dim'] : !d.enabled_in_config ? ['off on the robot', 'dim'] : d.armed ? ['ENABLED' + (control.you ? ' · this screen' : ''), 'warn'] : ['held · ' + words(d.hold || 'not enabled'), 'ok'],
    zoneText: !z || !live ? ['—', 'dim'] : z.occupied.length ? ['OBSTACLE · ' + words(z.occupied.join(', ')), 'bad'] : z.unknown.length ? ['not observed: ' + words(z.unknown.join(', ')), 'warn'] : ['clear' + (z.min_clearance != null ? ' · nearest ' + z.min_clearance.toFixed(2) + ' m' : ''), 'ok'],
    notDrivable: live && status.not_drivable_reason ? words(status.not_drivable_reason) : '',
    say: !hello ? '' : !(canDrive || canCmd) ? 'Control is switched off on the robot (read-only bridge).' : lastReply || (control.you ? (armed ? 'Driving enabled. Release to stop.' : 'You have control. Centre the stick, then Enable drive.') : control.held ? 'Another screen has control.' : 'Take control to drive or send commands.'),
    speed: cap * $('speed').value / 100, confirm: confirm && confirm.until > performance.now() ? confirm.name : null,
    pin: pinAsk ? { reason: pinAsk, entered: pinBuf.length } : null,
    rtt: robotRtt, latePct: d ? d.late_pct : null,
    log: ((status && status.log) || []).slice(-8).reverse().map((e) => ({ age: fmt(Math.max(0, now - e.time)), kind: e.kind, text: e.text })),
    linkLine: !link.up ? 'lost' : (robotRtt == null ? '—' : Math.round(robotRtt) + ' ms round trip') + (d && d.late_pct ? ' · ' + d.late_pct + ' % of stick input late' : ''),
    commands: canCmd ? hello.write.commands : [],
  };
}

function drawEvents() {
  const now = robotNow();
  $('events').innerHTML = events.length ? events.map((e) => {
    const cls = e.to === 'occupied' ? 'bad' : e.to === 'unknown' ? 'warn' : 'ok';
    const what = e.to === 'occupied' ? 'obstacle in the zone' : e.to === 'unknown' ? 'no longer observed' : 'clear';
    return `<div><b class="${cls}">${words(e.sector).toUpperCase()}</b> · ${what}` + (e.clearance_m != null ? ` · ${e.clearance_m.toFixed(2)} m` : '') + (e.sensor ? ` · ${words(e.sector === 'left' || e.sector === 'right' ? e.sensor.replace('uss', 'ultrasonic') : e.sensor)}` : '')
      + ` <span class="dim">· ${fmt(Math.max(0, now - e.time))} ago</span></div>`;
  }).join('') : '<div class="mute">none yet</div>';
}

// The top-down picture, on any canvas (the dashboard panel and the headset's panel draw the same thing).
export function drawTop(cv, x0 = 0, y0 = 0, W = cv.width, H = cv.height) {
  const g = cv.getContext('2d'), K = Math.min(W / 4.7, H / 5.1), cx = x0 + W / 2, cy = y0 + H / 2 + 6;
  const P = (x, y) => [cx - y * K, cy - x * K];                      // body frame (x forward, y left) -> screen, nose up
  g.save(); g.beginPath(); g.rect(x0, y0, W, H); g.clip();
  g.fillStyle = '#0a1018'; g.fillRect(x0, y0, W, H);
  g.strokeStyle = '#141e2b'; g.lineWidth = 1;
  for (let m = -3; m <= 3; m++) { g.beginPath(); g.moveTo(cx + m * K, y0); g.lineTo(cx + m * K, y0 + H); g.stroke(); g.beginPath(); g.moveTo(x0, cy + m * K); g.lineTo(x0 + W, cy + m * K); g.stroke(); }
  const hl = hello ? hello.footprint.half_length : 0.62, hw = hello ? hello.footprint.half_width : 0.34, mg = hello ? hello.margin : 0.5, ms = hello && hello.margin_side != null ? hello.margin_side : mg;
  const z = status && status.zone, fresh = status && browserNow() - statusAt < 1.0 && link.up;
  const colour = (name) => !z || !fresh || z.unknown.includes(name) ? '#55606e' : z.occupied.includes(name) ? '#c93636' : '#1d5e3c';
  const rect = (xa, ya, xb, yb, name) => { const [a, b] = P(xb, yb), [c, d] = P(xa, ya); g.fillStyle = colour(name); g.fillRect(a, b, c - a, d - b); };
  rect(hl, -hw, hl + mg, hw, 'front'); rect(-hl - mg, -hw, -hl, hw, 'rear'); rect(-hl, hw, hl, hw + ms, 'left'); rect(-hl, -hw - ms, hl, -hw, 'right');
  rect(hl, hw, hl + mg, hw + ms, 'front_left'); rect(hl, -hw - ms, hl + mg, -hw, 'front_right'); rect(-hl - mg, hw, -hl, hw + ms, 'rear_left'); rect(-hl - mg, -hw - ms, -hl, -hw, 'rear_right');
  const [fx, fy] = P(hl, hw); g.fillStyle = '#d9e2ec'; g.fillRect(fx, fy, 2 * hw * K, 2 * hl * K);
  const [nx, ny] = P(hl - 0.05, 0), a = K * 0.17; g.fillStyle = '#0a1018'; g.beginPath(); g.moveTo(nx, ny); g.lineTo(nx - a, ny + a * 1.6); g.lineTo(nx + a, ny + a * 1.6); g.closePath(); g.fill();
  g.font = `600 ${Math.round(K * 0.12)}px system-ui`; g.textAlign = 'center'; g.fillText('NOSE', nx, ny + a * 2.6);
  if (status && hello && hello.ultrasonics) for (const side of ['left', 'right']) {
    const u = status.ultrasonics[side]; if (!u || u.age > 1 || u.reading === 'invalid') continue;
    const reach = u.reading === 'no_echo' ? 2.2 : u.reading === 'too_close' ? 0.2 : Math.min(u.range, 2.2);
    const s = side === 'left' ? 1 : -1, ym = s * hello.ultrasonics.mount_y, [ax, ay] = P(0.18, ym), [bx, by] = P(0.18, ym + s * reach);
    g.strokeStyle = '#38a8f0'; g.lineWidth = 2; g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx, by); g.stroke(); g.beginPath(); g.moveTo(bx, by - 14); g.lineTo(bx, by + 14); g.stroke();
    g.fillStyle = '#38a8f0'; g.font = `${Math.round(K * 0.12)}px system-ui`; g.textAlign = s > 0 ? 'right' : 'left';
    g.fillText(u.reading === 'no_echo' ? 'no echo' : u.reading === 'too_close' ? 'very close' : u.range.toFixed(2) + ' m', bx - s * 6, by - 18);
  }
  if (status && fresh) { g.fillStyle = '#ffd166'; const p = status.points_cm; for (let i = 0; i + 1 < p.length; i += 2) { const [x, y] = P(p[i] / 100, p[i + 1] / 100); g.fillRect(x - 1.5, y - 1.5, 3, 3); } }
  if (z && fresh) { g.font = `700 ${Math.round(K * 0.13)}px system-ui`; g.textAlign = 'center'; g.fillStyle = '#fff';
    const at = { front: [hl + mg + 0.16, 0], rear: [-hl - mg - 0.2, 0], left: [0, hw + ms + 0.3], right: [0, -hw - ms - 0.3], front_left: [hl + mg + 0.1, hw + ms + 0.25], front_right: [hl + mg + 0.1, -hw - ms - 0.25], rear_left: [-hl - mg - 0.15, hw + ms + 0.25], rear_right: [-hl - mg - 0.15, -hw - ms - 0.25] };
    for (const name of z.occupied) { const c = z.sectors[name].clearance; if (c == null) continue; const [x, y] = P(...at[name]); g.fillText(c.toFixed(2) + ' m', x, y + 4); } }
  if (!fresh) { g.fillStyle = 'rgba(7,11,18,.6)'; g.fillRect(x0, y0, W, H); g.fillStyle = '#fff'; g.font = `700 ${Math.round(K * 0.17)}px system-ui`; g.textAlign = 'center'; g.fillText(link.up ? 'NO DATA FROM THE ROBOT' : 'LINK TO THE ROBOT LOST', cx, y0 + 26); }
  g.restore();
}

function tick() {
  const v = view(), put = (id, [text, cls]) => { const e = $(id); e.textContent = text; e.className = cls || ''; };
  v.cams.forEach((c, i) => {
    $('pane' + i).classList.toggle('stale', c.stale);
    $('pane' + i).querySelector('.rfrozen').textContent = c.has ? 'FROZEN · ' + fmt(c.age) + ' old' : '';
    $('age' + i).textContent = !c.has ? 'no picture' : fmt(c.age) + ' old'; $('age' + i).className = 'chip dark ' + (!c.has ? '' : c.age > 1.5 ? 'bad' : c.age > 0.7 ? 'warn' : 'ok');
    $('info' + i).textContent = !c.has ? 'waiting for the first frame' : `frame ${c.n} · ${Math.round(c.bytes / 1024)} KB · camera stamp ${fmt(c.lag)} before arrival`;
  });
  put('link', v.link); $('linkBox').classList.toggle('live', v.live);
  put('robot', v.robot); $('robot').title = v.detail; put('base', v.base); put('drive', v.drive); put('zone', v.zoneText);
  $('take').textContent = control.you ? 'Release control' : control.held ? 'Another screen has control' : 'Take control';
  $('take').disabled = !(v.canDrive || v.canCmd) || (control.held && !control.you) || !link.up;
  $('enable').disabled = !control.you || !v.canDrive || v.armed; $('enable').textContent = v.armed ? 'Drive enabled' : 'Enable drive';
  document.querySelectorAll('.pad button').forEach((b) => { b.disabled = !v.armed; b.classList.toggle('held', pressed.has(b.dataset.d)); });
  document.querySelectorAll('#cmds button').forEach((b) => { b.disabled = !control.you || !v.canCmd; const c = v.confirm === b.dataset.name; b.classList.toggle('confirm', c); b.textContent = (c ? 'Press again: ' : '') + LABEL[b.dataset.name]; });
  $('speedv').textContent = v.speed.toFixed(2) + ' m/s';
  $('linkline').textContent = v.linkLine;
  $('slog').innerHTML = v.log.length ? v.log.map((e) => `<div><span class="mono dim">${e.age}</span> <b class="${e.kind === 'robot' ? '' : e.kind === 'zone' ? 'warn' : 'dim'}">${e.kind}</b> ${e.text.replace(/</g, '&lt;')}</div>`).join('') : '<div class="mute">nothing yet</div>';
  $('say').textContent = v.say + (v.detail && !v.armed && control.you ? ' · robot: ' + v.detail : '');
  const b = $('banner'), why = !link.up ? 'Link to the robot lost. Pictures and readings below are old.' : status && !v.live ? 'No status from the robot. Readings below are old.' : '';
  b.hidden = !why; b.textContent = why;
  drawTop($('top'));
  if (events.length) drawEvents();
}

// ---- actions (the dashboard buttons and the headset use the same ones)
export const actions = {
  stop() { pressed.clear(); xrStick = null; tx({ t: 'drive', op: 'stop' }); lastReply = 'stop sent'; },
  take() { if (control.you) tx({ t: 'drive', op: 'release' }); else acquire(sessionStorage.getItem('realPin')); },
  // the control-code keypad (flat dialog or the headset console): digits, 'del', 'ok', 'cancel'
  pin(k) {
    if (k === 'cancel') { pinAsk = null; pinBuf = ''; $('pin').hidden = true; return; }
    if (k === 'del') { pinBuf = pinBuf.slice(0, -1); return; }
    if (k === 'ok') { if (!pinBuf) return; const v = pinBuf; pinBuf = ''; pinAsk = null; $('pin').hidden = true; sessionStorage.setItem('realPin', v); acquire(v); return; }
    if (/^[0-9]$/.test(k) && pinBuf.length < 8) pinBuf += k;
  },
  // driving speed cap, in steps of 0.05 m/s (the slider on the flat page; − and + on the headset console)
  speed(step) { const cap = hello ? hello.limits.max_vx : 0.5, el = $('speed'), v = Math.round((cap * el.value / 100 + step * 0.05) / 0.05) * 0.05;
    el.value = Math.round(100 * Math.max(0.05, Math.min(cap, v)) / cap); },
  // to the simulated robot; in the headset the next page offers (or, where the browser allows, starts) the same mode
  switchRobot() {
    if (inXR && xrMode) sessionStorage.setItem('xrResume', xrMode);
    if (api.endSession) { try { api.endSession(); } catch (e) { /* already ended */ } }
    setTimeout(() => { location.href = inXR || xrMode ? './?xr=1' : './'; }, 200);
  },
  enable() { tx({ t: 'drive', op: 'enable' }); },
  command(name) {
    if (CONFIRM.includes(name) && !(confirm && confirm.name === name && confirm.until > performance.now())) { confirm = { name, until: performance.now() + 3000 }; return 'confirm'; }
    confirm = null; tx({ t: 'cmd', name }); return 'sent';
  },
  stick(vx, wz) { xrStick = vx == null ? null : [vx, wz]; },
};
function acquire(pin) {
  let key = null; try { key = localStorage.getItem('realDeviceKey'); } catch (e) { /* none */ }
  tx({ t: 'drive', op: 'acquire', pin: pin || undefined, key: key || undefined });
}
function askPin(result) {
  if (result === 'PIN_WRONG') sessionStorage.removeItem('realPin');
  pinAsk = result; pinBuf = '';
  if (inXR) return;                                   // the headset console shows its own keypad
  $('pinText').textContent = result === 'PIN_WRONG' ? 'That code is not right. The control code is kept on the site workstation.' : result === 'PIN_LOCKED' ? 'Too many wrong codes. Wait a minute and try again.' : 'Driving the physical robot from the network needs the control code kept on the site workstation. This device is remembered afterwards.';
  $('pinValue').value = ''; $('pin').hidden = false; $('pinValue').focus();
}
function buildCommands() {
  const box = $('cmds'); box.innerHTML = '';
  for (const name of (hello.write.commands || [])) {
    const b = document.createElement('button'); b.dataset.name = name; b.textContent = LABEL[name] || name; b.disabled = true;
    b.onclick = () => actions.command(name);
    box.appendChild(b);
  }
}
$('stop').onclick = $('stop2').onclick = () => actions.stop();
$('take').onclick = () => actions.take();
$('enable').onclick = () => actions.enable();
$('pinCancel').onclick = () => actions.pin('cancel');
$('pinOk').onclick = () => { const v = $('pinValue').value.trim(); if (!v) return; pinBuf = v.replace(/\D/g, '').slice(0, 8); actions.pin('ok'); };
$('pinValue').addEventListener('keydown', (e) => { if (e.key === 'Enter') $('pinOk').onclick(); });
document.querySelectorAll('.pad button').forEach((b) => {
  const down = (e) => { e.preventDefault(); if (!b.disabled) pressed.add(b.dataset.d); }, up = () => pressed.delete(b.dataset.d);
  b.addEventListener('pointerdown', down); b.addEventListener('pointerup', up); b.addEventListener('pointerleave', up); b.addEventListener('pointercancel', up);
});
const KEYS = { KeyW: '1,0', ArrowUp: '1,0', KeyS: '-1,0', ArrowDown: '-1,0', KeyA: '0,1', ArrowLeft: '0,1', KeyD: '0,-1', ArrowRight: '0,-1' };
const typing = (e) => e.target && /INPUT|TEXTAREA/.test(e.target.tagName) && e.target.type !== 'range';
addEventListener('keydown', (e) => { if (typing(e)) return; if (e.code === 'Space') { e.preventDefault(); actions.stop(); } else if (KEYS[e.code] && !e.repeat) { e.preventDefault(); pressed.add(KEYS[e.code]); } });
addEventListener('keyup', (e) => { if (KEYS[e.code]) pressed.delete(KEYS[e.code]); });
addEventListener('blur', () => pressed.clear()); document.addEventListener('visibilitychange', () => { if (document.visibilityState !== 'visible') pressed.clear(); });
function stick() {
  let vx = 0, wz = 0;
  for (const k of pressed) { const [a, b] = k.split(',').map(Number); vx += a; wz += b; }
  if (xrStick) { vx += xrStick[0]; wz += xrStick[1]; }
  else { const pad = (navigator.getGamepads ? [...navigator.getGamepads()] : []).find((g) => g && g.axes.length >= 2 && g.mapping === 'standard');
    if (pad) { const dz = (v) => Math.abs(v) < 0.15 ? 0 : v; vx += -dz(pad.axes[1]); wz += -dz(pad.axes[0]); } }
  const k = $('speed').value / 100;
  return [Math.max(-1, Math.min(1, vx)) * k, Math.max(-1, Math.min(1, wz)) * k];
}
// 20 Hz while this screen has control: the robot side needs a steady stream (also of zeros) for its dead-man and its neutral check.
// In the headset the frame loop calls this (page timers may run slowly during a headset session); on the flat page a timer does.
function sendFrame(now = performance.now()) {
  if (!control.you || !hello || !hello.write.drive || now - lastFrameSent < 45) return;
  lastFrameSent = now; const [vx, wz] = stick(); tx({ t: 'drive', op: 'frame', seq: ++seq, ms: Date.now(), vx, wz });
}
setInterval(() => { if (!inXR) sendFrame(); }, 50);

// ---- headset: VR, mixed reality, or stay flat
const api = { view, actions, drawTop, images: [$('img0'), $('img1')], cams, LABEL, endSession: null, sendFrame };
async function setupHeadset() {
  document.querySelectorAll('[data-close]').forEach((b) => { b.onclick = () => { b.closest('.overlay').hidden = true; }; });
  if (query.has('simxr')) { $('xr').hidden = false; inXR = true; startRealPreview($('xr'), api); return; }    // the preview behaves like the headset
  const support = await xrSupport();
  if (!support.ar && !support.vr) return;
  const enter = async (mode) => {
    $('entry').hidden = true;
    try {
      $('xr').hidden = false; inXR = true; xrMode = mode;
      if (pinAsk) $('pin').hidden = true;
      await startRealXR($('xr'), mode, api, () => { $('xr').hidden = true; inXR = false; api.endSession = null; actions.stick(null); if (pinAsk) askPin(pinAsk); });
    } catch (error) { inXR = false; $('xr').hidden = true; $('entryText').textContent = 'The headset session could not start (' + error.message + '). Try the other mode.'; $('entry').hidden = false; }
  };
  $('headset').hidden = false; $('headset').onclick = () => { $('entry').hidden = false; };
  $('enterAR').hidden = !support.ar; $('enterVR').hidden = !support.vr;
  $('enterAR').onclick = () => enter('immersive-ar'); $('enterVR').onclick = () => enter('immersive-vr');
  resumeXR(enter);
  if (query.has('xr') || onHeadset) $('entry').hidden = false;
}
// Coming from the other robot's headset view: offer the same mode first, and enter it at once where the browser grants
// the session across the page change (WebXR navigation); otherwise one press on the highlighted button.
export function resumeXR(enter) {
  const mode = sessionStorage.getItem('xrResume'); if (!mode) return;
  sessionStorage.removeItem('xrResume');
  const button = $(mode === 'immersive-ar' ? 'enterAR' : 'enterVR');
  if (button) { button.classList.add('primary'); setTimeout(() => button.focus(), 50); }
  $('entryText').textContent = 'Press ' + (mode === 'immersive-ar' ? 'Mixed reality' : 'Enter VR') + ' to go back into the headset view.';
  if (navigator.xr && 'onsessiongranted' in navigator.xr) navigator.xr.addEventListener('sessiongranted', () => enter(mode), { once: true });
}
connect(); setInterval(tick, 200); setupHeadset();
