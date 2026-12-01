// Real Robot view: the physical robot through the TatweerXR bridge. Flat dashboard here; the headset scene is in realxr.js.
// Everything shown comes from the robot (cameras, safety state, obstacle zone); everything sent goes through the bridge's
// gates on the robot (one operator, neutral + enable, dead-man, stop zone, speed cap). This page adds no rights.
import * as guide from './guide.js';
import { prepare as prepareMate } from './companion.js';
import { xrSupport, startRealXR, startRealPreview, startRealMirror } from './realxr.js';

const $ = (id) => document.getElementById(id);
const query = new URLSearchParams(location.search);
const MIRROR = query.has('mirror');          // the outsiders' screen: never sends anything but ping and caps (the gateway drops the rest too)
const onHeadset = /OculusBrowser|Quest/i.test(navigator.userAgent);
let sock = null, hello = null, status = null, statusAt = 0, link = { up: false, since: Date.now() / 1000 }, offBS = 0, offSR = null, bestRtt = Infinity, events = [];
let control = { you: false, held: false }, seq = 0, lastReply = '', xrStick = null, confirm = null, pinAsk = null, pinBuf = '', inXR = false, xrMode = null, robotRtt = null, lastFrameSent = 0;
const pressed = new Set();
const cams = [0, 1, 2].map(() => ({ rx: null, stamp: null, n: 0, bytes: 0, shown: 0, rate: [] }));      // front, rear, inspection camera (PTZ)
let feed = null, blindSince = 0, seeing = null, seeSent = '';
let models = null, near = [], stepId = '', stepAt = 0, standing = 0;
let points = [], pointsAt = 0, logEntries = [], codec = null;
const decoders = [null, null, null];
const browserNow = () => Date.now() / 1000;
const robotNow = () => browserNow() + offBS + (offSR || 0);          // the robot's clock, as seen from this page
// How old the robot's status is: by when the robot sent it, not only by when it got here. On a slow link data can arrive
// steadily and still be many seconds old. (Half a second is allowed for the two clocks not agreeing exactly.)
const statusAge = () => (!status ? Infinity : Math.max(browserNow() - statusAt, offSR != null && status.now ? robotNow() - status.now - 0.5 : 0));
const fmt = (s) => s == null ? '—' : s < 10 ? s.toFixed(2) + ' s' : Math.round(s) + ' s';
const tx = (m) => { if (!MIRROR && sock && sock.readyState === 1) sock.send(JSON.stringify(m)); };
const words = (s) => String(s || '').replace(/_/g, ' ').toLowerCase();

let noticeText = '', noticeUntil = 0;
const notice = (text) => { noticeText = text; noticeUntil = performance.now() + 3500; };
export const LABEL = { teleop_on: 'Teleop mode on', teleop_off: 'Teleop mode off', stand: 'Stand', sit: 'Sit', crawl: 'Crawl', lock: 'Lock', unlock: 'Unlock', walk_mode: 'Walk mode',
  front_light_on: 'Front light on', front_light_off: 'Front light off', rear_light_on: 'Rear light on', rear_light_off: 'Rear light off', dock: 'Dock', undock: 'Undock', dock_stop: 'Stop docking' };
const CONFIRM = ['dock', 'undock', 'lock', 'teleop_on'];

function connect() {
  const ws = sock = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/real/ws' + (MIRROR ? '?mirror=1' : ''));
  ws.binaryType = 'arraybuffer';
  let pinger = null;
  ws.onopen = () => {
    pinger = setInterval(() => ws.send(JSON.stringify({ t: 'ping', t0: browserNow() })), 1000);
    ws.send(JSON.stringify({ t: 'caps', h264: 'VideoDecoder' in window, got: true })); seeSent = '';     // video when this browser can decode it
  };
  ws.onclose = () => { clearInterval(pinger); control = { you: false, held: false }; pressed.clear(); link = { up: false, since: link.up ? browserNow() + offBS : link.since, station: false }; setTimeout(connect, 1000); };
  ws.onmessage = (e) => {
    if (typeof e.data !== 'string') return onFrame(e.data);
    const d = JSON.parse(e.data);
    if (d.t === 'pong') { const now = browserNow(), rtt = now - d.t0; if (rtt <= bestRtt * 1.2) { bestRtt = Math.min(bestRtt, rtt); offBS = d.station_time - (d.t0 + rtt / 2); } }
    else if (d.t === 'clock') { if (d.robot_minus_station != null) offSR = d.robot_minus_station; if (d.rtt_ms != null) robotRtt = d.rtt_ms; }
    else if (d.t === 'link') link = d;
    else if (d.t === 'control' && MIRROR) { /* the headset says who has control */ }
    else if (d.t === 'control') { control = d; if (!d.you) pressed.clear(); if (d.you) pinAsk = null; }
    else if (d.t === 'device_key') { try { localStorage.setItem('realDeviceKey', d.key); } catch (e) { /* private mode: the code is asked again next time */ } }
    else if (d.t === 'drive' && d.op !== 'frame') {
      if (d.op === 'acquire' && !d.ok && /^PIN/.test(d.result)) { askPin(d.result); return; }
      lastReply = `${d.op}: ${d.ok ? 'ok' : words(d.result)}`;
    }
    else if (d.t === 'photo') { lastReply = 'photo: ' + (d.ok ? d.result : words(d.result)); notice(d.ok ? 'Photo: ' + d.result : 'Photo not saved · ' + words(d.result)); }
    else if (d.t === 'cmd') lastReply = `${LABEL[d.name] || d.name}: ${d.ok ? 'sent · ' : ''}${words(d.result)}`;
    else if (d.t === 'hello') { hello = d; models = d.camera_models ? { front: guide.camera(d.camera_models.front), rear: guide.camera(d.camera_models.rear) } : null; events = (d.events || []).slice().reverse(); drawEvents(); buildCommands(); }
    else if (d.t === 'status') { status = d; statusAt = browserNow(); }
    else if (d.t === 'log') logEntries = d.entries || [];
    else if (d.t === 'codec') codec = d.codec;
    else if (d.t === 'feed') feed = d;
    else if (d.t === 'zone_event') { events.unshift(d); events = events.slice(0, 8); drawEvents(); }
  };
}
function onFrame(buf) {
  const v = new DataView(buf);
  if (v.byteLength < 8 || v.getUint32(0, false) !== 0x54585231) return;           // "TXR1"
  const kind = v.getUint8(4);
  if (kind === 3) { const n = v.getUint16(6, true); points = new Int16Array(buf.slice(8, 8 + 4 * n)); pointsAt = browserNow(); near = []; for (let k = 0; k + 1 < points.length; k += 2) near.push([points[k] / 100, points[k + 1] / 100]); return; }   // obstacle points, cm
  const i = v.getUint8(5), c = cams[i]; if (!c || v.byteLength < 28) return;
  if (kind === 2) tx({ t: 'got', cam: i, n: v.getUint32(24, true) });          // it has arrived: the next ones are sent on that
  const flags = v.getUint16(6, true), stamp = v.getFloat64(8, true), rx = v.getFloat64(16, true), number = v.getUint32(24, true);
  const shown = (when, bytes) => { c.stamp = when[0]; c.rx = when[1]; c.n++; c.bytes = bytes; c.shown = c.n; const t = performance.now(); c.rate.push(t); while (c.rate.length && t - c.rate[0] > 2000) c.rate.shift(); };
  const draw = (source, w, h) => { const cv = $('img' + i); if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; } cv.getContext('2d').drawImage(source, 0, 0, w, h); };
  if (kind === 1) {                                                                  // one JPEG picture
    createImageBitmap(new Blob([new Uint8Array(buf, 28)], { type: 'image/jpeg' })).then((bm) => { draw(bm, bm.width, bm.height); bm.close(); shown([stamp, rx], buf.byteLength - 28); }).catch(() => { });
    return;
  }
  if (kind !== 2 || !('VideoDecoder' in window)) return;                            // H.264 video frame
  const key = (flags & 1) === 1, data = new Uint8Array(buf, 28);
  let d = decoders[i];
  if (!d || d.decoder.state === 'closed') {
    if (!key) return;
    const sps = findSps(data); if (!sps) return;
    const when = new Map();
    const decoder = new VideoDecoder({
      output(frame) { const w = when.get(frame.timestamp); when.delete(frame.timestamp); draw(frame, frame.displayWidth, frame.displayHeight); frame.close(); if (w) shown(w, w[2]); },
      error() { decoders[i] = null; },
    });
    decoder.configure({ codec: sps, optimizeForLatency: true });
    d = decoders[i] = { decoder, when, codec: sps };
  }
  if (key) { const sps = findSps(data); if (sps && sps !== d.codec) { d.decoder.close(); decoders[i] = null; onFrame(buf); return; } }
  if (d.decoder.decodeQueueSize > 6) { d.decoder.close(); decoders[i] = null; return; }   // fell behind: start again at the next key frame
  const ts = number * 1000;
  d.when.set(ts, [stamp, rx, data.byteLength]); if (d.when.size > 60) d.when.delete(d.when.keys().next().value);
  try { d.decoder.decode(new EncodedVideoChunk({ type: key ? 'key' : 'delta', timestamp: ts, data })); } catch (e) { d.decoder.close(); decoders[i] = null; }
}
// The codec string from the first SPS in an Annex B frame: avc1.PPCCLL
function findSps(b) {
  for (let i = 0; i + 7 < b.length; i++) {
    if (b[i] === 0 && b[i + 1] === 0 && b[i + 2] === 1 && (b[i + 3] & 0x1f) === 7) {
      const h = (x) => x.toString(16).padStart(2, '0'); return 'avc1.' + h(b[i + 4]) + h(b[i + 5]) + h(b[i + 6]);
    }
  }
  return null;
}

// ---- what every display (flat page and headset) shows: one place, so they never disagree
export function view() {
  const now = robotNow(), sAge = status ? statusAge() : null, live = !!(status && sAge < 1.0 && link.up), r = status && status.robot, d = status && status.drive, z = status && status.zone;
  const canDrive = !!(hello && hello.write.drive), canCmd = !!(hello && hello.write.commands && hello.write.commands.length), armed = !!(d && d.armed && control.you);
  const robotText = r && r.state ? `${words(r.state).toUpperCase()} · owner ${r.owner || '—'} · ${r.posture || '—'}` : '';
  const cap = hello ? hello.limits.max_vx : 0.5;
  return {
    now, live, linkUp: link.up, canDrive, canCmd, armed, control, hello, status, zone: z, cap, events,
    cams: cams.map((c) => { const age = c.rx == null ? null : Math.max(0, now - c.rx); return { age, stale: c.rx != null && (age > 1.5 || !link.up), has: c.rx != null, n: c.n, bytes: c.bytes, lag: c.rx == null ? null : Math.max(0, c.rx - c.stamp), fps: c.rate.length / 2 }; }),
    link: link.up ? [live ? 'live' : 'no status ' + fmt(sAge), live ? 'ok' : 'warn'] : ['LOST · ' + fmt(Math.max(0, browserNow() + offBS - link.since)), 'bad'],
    robot: !robotText ? ['—', 'dim'] : !live ? ['unknown · last seen ' + robotText, 'warn'] : [robotText + (r.estop || r.operator_estop ? ' · E-STOP' : ''), r.estop || r.operator_estop ? 'bad' : ''],
    detail: live && r && r.detail ? r.detail : '',
    base: !live ? ['—', 'dim'] : status.odom && Math.abs(status.odom.vx) + Math.abs(status.odom.wz) > 0.02 ? [`moving ${status.odom.vx.toFixed(2)} m/s`, 'warn'] : ['stationary', 'ok'],
    drive: !d ? ['—', 'dim'] : !d.enabled_in_config ? ['off on the robot', 'dim'] : d.armed ? ['ENABLED' + (control.you ? ' · this screen' : ''), 'warn'] : ['held · ' + words(d.hold || 'not enabled'), 'ok'],
    dockText: !live || !status.dock ? ['—', 'dim'] : status.dock.phase ? [DOCK_WORDS[status.dock.phase], 'warn']
      : ['off the dock' + (status.dock.battery_percent != null ? ' · battery ' + Math.round(status.dock.battery_percent) + ' %' : '') + (status.dock.last_error ? ' · last: ' + words(status.dock.last_error.replace(/^DOCK_/, '')).toLowerCase() : ''), status.dock.last_error ? 'warn' : 'ok'],
    zoneText: !z || !live ? ['—', 'dim'] : z.paused ? ['paused · ' + DOCK_WORDS[z.paused], ''] : z.occupied.length ? ['OBSTACLE · ' + words(z.occupied.join(', ')), 'bad'] : z.unknown.length ? ['not observed: ' + words(z.unknown.join(', ')), 'warn'] : ['clear' + (z.min_clearance != null ? ' · nearest ' + z.min_clearance.toFixed(2) + ' m' : ''), 'ok'],
    ptz: live && status.ptz ? status.ptz : { use: false, control: false, status: 'off', source: 'visible' }, notice: performance.now() < noticeUntil ? noticeText : '',
    battery: live && status.dock && status.dock.battery_percent != null ? status.dock.battery_percent : null, odom: live ? status.odom : null, ultrasonics: live ? status.ultrasonics : null, hold: (d && d.hold) || '',
    notDrivable: live && status.not_drivable_reason ? words(status.not_drivable_reason) : '',
    say: !hello ? '' : !(canDrive || canCmd) ? 'Control is switched off on the robot (read-only bridge).' : lastReply || (control.you ? (armed ? 'Driving enabled. Release to stop.' : 'You have control. Centre the stick, then Enable drive.') : control.held ? 'Another screen has control.' : 'Take control to drive or send commands.'),
    speed: cap * $('speed').value / 100, confirm: confirm && confirm.until > performance.now() ? confirm.name : null,
    pin: pinAsk ? { reason: pinAsk, entered: pinBuf.length } : null,
    rtt: robotRtt, latePct: d ? d.late_pct : null,
    log: logEntries.slice(-8).reverse().map((e) => ({ age: fmt(Math.max(0, now - e.time)), kind: e.kind, text: e.text })),
    codec, next: nextStep(live, r, d, armed, canDrive),
    guide: guideState(live, r, z, armed), step: nextAction(), prompt: prompt(live, armed, (d && d.hold) || '', z),
    speeds: d && d.armed && d.out ? 'sent ' + Math.abs(d.out[0]).toFixed(2) + ' · measured ' + (status.odom ? Math.abs(status.odom.vx).toFixed(2) : '—') + ' m/s' : '',
    linkLine: !link.up ? 'lost' : (robotRtt == null ? '—' : Math.round(robotRtt) + ' ms round trip') + (feed && feed.limited ? ' · this screen’s link is slow (' + (feed.kBps * 8 / 1000).toFixed(1) + ' Mbit/s)' : '') + (d && d.late_pct ? ' · ' + d.late_pct + ' % of stick input late' : ''),
    commands: canCmd ? hello.write.commands : [],
  };
}

// The owner's dock exception: while the robot docks, undocks or stands on its pile, the stop zone is paused (the pile belongs there).
const DOCK_WORDS = { docking: 'robot docking itself', undocking: 'robot undocking itself', charging: 'charging on the pile', on_dock: 'standing on the dock' };

export const PTZ_WORDS = { off: 'PTZ not connected', no_login: 'PTZ: no camera login on the robot yet', login_file_not_private: 'PTZ: the login file must be private (chmod 600)', login_file_unreadable: 'PTZ: the login file cannot be read',
  login_refused: 'PTZ: login refused · trying again in a minute', login_refused_stopped: 'PTZ: login refused three times · stopped', unreachable: 'PTZ camera not answering', starting: 'PTZ starting', ok: 'PTZ: waiting for a picture' };

// What the path lines need. Only when they can be trusted: live status, fresh obstacle points, the robot standing at the height
// the cameras were measured at, and a camera model. Otherwise null, and nothing is drawn.
const footprint = () => ({ hl: hello ? hello.footprint.half_length : 0.62, hw: hello ? hello.footprint.half_width : 0.34, ahead: hello ? hello.margin : 0.5, side: hello && hello.margin_side != null ? hello.margin_side : 0.3 });
let guideMemo = null, guideAt = -1e9;
function guideState(live, r, z, armed) {
  if (performance.now() - guideAt < 10) return guideMemo; guideAt = performance.now(); return guideMemo = makeGuide(live, r, z, armed); }      // several panels ask within one frame
function makeGuide(live, r, z, armed) {
  const up = r && (r.posture === 'STANDING' || r.posture === 'WALKING');
  if (!live || !z || z.paused || !up || browserNow() - pointsAt > 2) return null;
  const [sx, sw] = stick(), cap = hello ? hello.limits : { max_vx: 0.5, max_wz: 0.5 }, vx = armed ? sx * cap.max_vx : 0, wz = armed ? sw * cap.max_wz : 0, foot = footprint(), st = { vx, wz, foot, points: near, zone: z };
  const way = guide.kind(vx, wz), hit = way === 'forward' || way === 'back' ? guide.clearance(near, vx, wz, foot) : null, room = way === 'turn' ? guide.turnRoom(near, foot) : null;
  return { ...st, models, way, ways: guide.ways(z), free: hit ? hit.free : room, front: guide.path(1, st), rear: guide.path(-1, st) };
}
// The one thing to do next, as one press: A in the headset, the Next button on the flat page. Each step is a separate press,
// and a step has to have been on show for a moment first, so pressing again and again does not run through them.
function nextAction() {
  const a = nextOf(), id = a ? a.id + (confirm && confirm.until > performance.now() ? '!' : '') : ''; if (id !== stepId) { stepId = id; stepAt = performance.now(); } return a;
}
// Nobody drives on an old picture: the front camera and the robot's status must be fresh on THIS screen.
function sees() { const c = cams[0]; return !!(status && statusAge() < 1.0 && link.up && c.rx != null && robotNow() - c.rx < 1.2); }
// Which cameras this screen shows, the most important first: the link is shared accordingly (seeing is set by the headset).
function tellSee() { const s = JSON.stringify(inXR && seeing ? seeing : [0, 1, 2]); if (s !== seeSent && sock && sock.readyState === 1) { seeSent = s; tx({ t: 'see', cams: JSON.parse(s) }); } }
setInterval(tellSee, 250);
function nextOf() {
  const now = performance.now(), live = !!(status && statusAge() < 1.0 && link.up), r = status && status.robot, d = status && status.drive;
  if (!live || !r || !hello || r.estop || r.operator_estop || pinAsk || (status.dock && status.dock.phase)) return null;
  if (!control.you) return control.held || !(hello.write.drive || hello.write.commands.length) ? null : { id: 'take', label: 'Take control' };
  const again = (name) => confirm && confirm.name === name && confirm.until > now;
  if (!r.manual_takeover) return { id: 'cmd:teleop_on', label: again('teleop_on') ? 'Press again: you take over the robot' : 'Take over the robot' };
  if (r.posture === 'LOCKED') return { id: 'cmd:unlock', label: 'Unlock the legs' };
  if (now < standing) return null;
  if (r.posture !== 'STANDING' && r.posture !== 'WALKING') return { id: 'cmd:stand', label: 'Stand up · keep people clear' };
  return !hello.write.drive || (d && d.armed) || !sees() ? null : { id: 'enable', label: 'Start driving' };
}
// The line in front of the eyes: what A does now, or what is in the way. [text, tone, button]
function prompt(live, armed, hold, z) {
  const a = nextAction(), now = performance.now();
  if (!live || pinAsk) return null;
  if (control.you && !sees()) return ['The picture is not live · wait', 'bad', ''];
  if (now < standing) return ['Standing up · wait', 'info', ''];
  if (armed) {
    const g = guideState(live, status.robot, z, true); if (!g || g.free == null) return null;
    if (g.way === 'turn') return g.free < 0.3 ? [g.free.toFixed(1) + ' m of room to turn', g.free < 0.1 ? 'bad' : 'warn', ''] : null;
    return g.free < 1.2 ? [g.free.toFixed(1) + ' m to something ' + (g.way === 'back' ? 'behind' : 'ahead'), g.free < 0.7 ? 'bad' : 'warn', ''] : null;
  }
  if (!a) return null;
  if (a.id === 'enable' && hold.startsWith('ZONE_STOP')) return [guide.advice(z, hold), 'bad', 'A'];
  if (a.id === 'enable' && /LINK|DEADMAN|LATE/.test(hold)) return ['The link was interrupted · let go of the stick', 'warn', 'A'];
  return [a.label, a.id === 'cmd:stand' ? 'warn' : 'info', 'A'];
}
// One plain instruction: what the operator should do now.
function nextStep(live, r, d, armed, canDrive) {
  if (!link.up) return ['Link to the robot lost · the robot holds · wait for "live"', 'bad'];
  if (!live || !r) return ['Waiting for the robot', 'warn'];
  if (r.estop || r.operator_estop) return ['E-stop is on · release it at the robot', 'bad'];
  const dock = status.dock && status.dock.phase;
  if (dock === 'docking') return ['Docking by itself · to end it press Stop docking', 'info'];
  if (dock === 'undocking') return ['Undocking · the robot backs off itself · wait', 'info'];
  if (pinAsk) return ['Enter the control code', 'info'];
  if (!control.you) return control.held ? ['Another screen has control', 'warn'] : ['Take control to operate the robot', 'info'];
  if (dock === 'charging' || dock === 'on_dock') return ['On the dock · press Undock to leave it', 'info'];
  if (!r.manual_takeover) return ['Press Teleop mode on', 'info'];
  if (r.posture === 'LOCKED') return ['Press Unlock, then Stand', 'info'];
  if (r.posture === 'LYING' || r.posture === 'SITTING' || r.posture === 'CRAWLING' || r.posture === 'UNKNOWN') return ['Press Stand before driving', 'info'];
  if (!canDrive) return ['Driving is switched off on the robot', 'warn'];
  if (armed) return ['Driving · release the stick to stop · B stops', 'ok'];
  const hold = (d && d.hold) || '';
  if (hold.startsWith('DOCK_')) return ['Docking finished · centre the stick, press A', 'info'];
  if (hold.startsWith('ZONE_STOP')) return [guide.advice(status.zone, hold) + ' · let go of the stick, press A', 'bad'];
  if (hold.startsWith('ZONE_UNKNOWN')) return ['Sensors not reporting ' + words(hold.slice(13)) + ' · wait, then press A', 'warn'];
  if (/LINK|DEADMAN|LATE/.test(hold)) return ['Link dropped · centre the stick, press A', 'warn'];
  return ['Centre the stick, press A (Enable drive)', 'info'];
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
  const z = status && status.zone, fresh = status && statusAge() < 1.0 && link.up;
  const colour = (name) => !z || !fresh || z.unknown.includes(name) ? '#55606e' : z.paused ? '#24405e' : z.occupied.includes(name) ? '#c93636' : '#1d5e3c';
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
  if (fresh && browserNow() - pointsAt < 2) { g.fillStyle = '#ffd166'; const p = points; for (let i = 0; i + 1 < p.length; i += 2) { const [x, y] = P(p[i] / 100, p[i + 1] / 100); g.fillRect(x - 1.5, y - 1.5, 3, 3); } }
  if (z && fresh) { g.font = `700 ${Math.round(K * 0.13)}px system-ui`; g.textAlign = 'center'; g.fillStyle = '#fff';
    const at = { front: [hl + mg + 0.16, 0], rear: [-hl - mg - 0.2, 0], left: [0, hw + ms + 0.3], right: [0, -hw - ms - 0.3], front_left: [hl + mg + 0.1, hw + ms + 0.25], front_right: [hl + mg + 0.1, -hw - ms - 0.25], rear_left: [-hl - mg - 0.15, hw + ms + 0.25], rear_right: [-hl - mg - 0.15, -hw - ms - 0.25] };
    if (z.paused) g.fillText('STOP ZONE PAUSED · ' + DOCK_WORDS[z.paused].toUpperCase(), cx, y0 + 26);
    else for (const name of z.occupied) { const c = z.sectors[name].clearance; if (c == null) continue; const [x, y] = P(...at[name]); g.fillText(c.toFixed(2) + ' m', x, y + 4); } }
  if (!fresh) { g.fillStyle = 'rgba(7,11,18,.6)'; g.fillRect(x0, y0, W, H); g.fillStyle = '#fff'; g.font = `700 ${Math.round(K * 0.17)}px system-ui`; g.textAlign = 'center'; g.fillText(link.up ? 'NO DATA FROM THE ROBOT' : 'LINK TO THE ROBOT LOST', cx, y0 + 26); }
  const gs = fresh ? view().guide : null;                                              // the same path as in the pictures
  if (gs) for (const p of [gs.front, gs.rear]) { if (!p.active) continue; g.strokeStyle = 'rgb(' + guide.TONE[p.tone].join() + ')'; g.lineWidth = 3; for (const e of [p.left, p.right]) { g.beginPath(); e.forEach((q, i) => { const [x, y] = P(...q); if (i) g.lineTo(x, y); else g.moveTo(x, y); }); g.stroke(); } }
  g.restore();
}
// The path lines over the two camera pictures of the flat page.
function drawGuides() {
  const gs = inXR ? null : view().guide;
  ['front', 'rear'].forEach((name, i) => { const cv = $('ov' + i), img = $('img' + i), g = cv.getContext('2d'); if (cv.width !== 960) { cv.width = 960; cv.height = 540; } g.clearRect(0, 0, 960, 540);
    const c = cams[i], fresh = c.rx != null && robotNow() - c.rx < 1.5; if (gs && gs.models && fresh && img.width > 16) guide.paint(g, 960, 540, gs.models[name], gs[name], { scale: 1.6 }); });
}
setInterval(() => { if (!inXR) drawGuides(); }, 60);

function tick() {
  const v = view(), put = (id, [text, cls]) => { const e = $(id); e.textContent = text; e.className = cls || ''; };
  $('ptzwhy').textContent = v.cams[2].has && !v.cams[2].stale ? '' : PTZ_WORDS[v.ptz.status] || words(v.ptz.status);
  $('ptzsrc').textContent = v.ptz.source === 'thermal' ? 'Thermal' : 'Visual'; $('ptzsrc').disabled = !control.you || v.ptz.status !== 'ok';
  v.cams.forEach((c, i) => {
    $('pane' + i).classList.toggle('stale', c.stale);
    $('pane' + i).querySelector('.rfrozen').textContent = c.has ? 'FROZEN · ' + fmt(c.age) + ' old' : '';
    $('age' + i).textContent = !c.has ? 'no picture' : fmt(c.age) + ' old'; $('age' + i).className = 'chip dark ' + (!c.has ? '' : c.age > 1.5 ? 'bad' : c.age > 0.7 ? 'warn' : 'ok');
    $('info' + i).textContent = !c.has ? 'waiting for the first frame' : `${codec === 'h264' ? 'video' : 'pictures'} · ${c.fps.toFixed(1)} per s · ${(c.bytes / 1024).toFixed(1)} KB each`;
  });
  put('link', v.link); $('linkBox').classList.toggle('live', v.live);
  put('robot', v.robot); $('robot').title = v.detail; put('base', v.base); put('drive', v.drive); put('zone', v.zoneText); put('dock', v.dockText);
  $('take').textContent = control.you ? 'Release control' : control.held ? 'Another screen has control' : 'Take control';
  $('take').disabled = !(v.canDrive || v.canCmd) || (control.held && !control.you) || !link.up;
  $('enable').disabled = !control.you || !v.canDrive || v.armed; $('enable').textContent = v.armed ? 'Drive enabled' : 'Enable drive';
  document.querySelectorAll('.pad button').forEach((b) => { b.disabled = !v.armed; b.classList.toggle('held', pressed.has(b.dataset.d)); });
  document.querySelectorAll('#cmds button').forEach((b) => { b.disabled = !control.you || !v.canCmd; const c = v.confirm === b.dataset.name; b.classList.toggle('confirm', c); b.textContent = (c ? 'Press again: ' : '') + LABEL[b.dataset.name]; });
  $('speedv').textContent = v.speed.toFixed(2) + ' m/s';
  $('linkline').textContent = v.linkLine;
  $('slog').innerHTML = v.log.length ? v.log.map((e) => `<div><span class="mono dim">${e.age}</span> <b class="${e.kind === 'robot' ? '' : e.kind === 'zone' ? 'warn' : 'dim'}">${e.kind}</b> ${e.text.replace(/</g, '&lt;')}</div>`).join('') : '<div class="mute">nothing yet</div>';
  $('say').textContent = v.say + (v.detail && !v.armed && control.you ? ' · robot: ' + v.detail : '');
  $('nextBtn').hidden = !v.step; $('nextBtn').textContent = v.step ? v.step.label : ''; $('finish').disabled = !control.you;
  $('next').textContent = v.next[0]; $('next').className = 'next ' + v.next[1];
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
  enable() { if (!sees()) { notice('The picture is not live · wait for it'); return; } tx({ t: 'drive', op: 'enable' }); },
  // do the next step (A, or the Next button)
  next() {
    const a = nextAction(); if (!a || performance.now() - stepAt < (stepId.endsWith('!') ? 350 : 800)) return false;
    if (a.id === 'take') actions.take(); else if (a.id === 'enable') actions.enable(); else if (a.id.startsWith('cmd:')) { if (actions.command(a.id.slice(4)) === 'sent' && a.id === 'cmd:stand') standing = performance.now() + 4000; }
    return true;
  },
  // the end of a turn: stop, sit down, give control back
  finish() { if (!control.you) return; actions.stop(); notice('Finishing: the robot sits down'); setTimeout(() => { if (control.you) tx({ t: 'cmd', name: 'sit' }); }, 400); setTimeout(() => { if (control.you) tx({ t: 'drive', op: 'release' }); }, 3500); },
  speedTo(v) { const cap = hello ? hello.limits.max_vx : 0.5; $('speed').value = Math.round(100 * Math.max(0.05, Math.min(cap, v)) / cap); },
  command(name) {
    if (CONFIRM.includes(name) && !(confirm && confirm.name === name && confirm.until > performance.now())) { confirm = { name, until: performance.now() + 3000 }; return 'confirm'; }
    confirm = null; tx({ t: 'cmd', name }); return 'sent';
  },
  // inspection camera: the robot side accepts these only from the screen in control, and moves only when that is switched on there
  ptzSource(source) { tx({ t: 'ptz', op: 'source', source }); },
  ptzGoto(pan, tilt, zoom) { tx({ t: 'ptz', op: 'goto', pan, tilt, zoom }); },
  photo() { if (!control.you) { notice('Take control first'); return; } notice('Taking photos'); tx({ t: 'photo' }); },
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
$('nextBtn').onclick = () => actions.next(); $('finish').onclick = () => actions.finish();
$('ptzsrc').onclick = () => actions.ptzSource(view().ptz.source === 'thermal' ? 'visible' : 'thermal');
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
  if (status && status.drive && status.drive.armed && !sees()) { if (now - blindSince > 500) { blindSince = now; pressed.clear(); tx({ t: 'drive', op: 'stop' }); lastReply = 'stopped: the picture is not live'; notice('Stopped · the picture is not live'); } lastFrameSent = now; tx({ t: 'drive', op: 'frame', seq: ++seq, ms: Date.now(), vx: 0, wz: 0 }); return; }
  lastFrameSent = now; const [vx, wz] = stick(); tx({ t: 'drive', op: 'frame', seq: ++seq, ms: Date.now(), vx, wz });
}
setInterval(() => { if (!inXR) sendFrame(); }, 50);

// ---- headset: VR, mixed reality, or stay flat
const api = { view, actions, drawTop, images: [$('img0'), $('img1'), $('img2')], cams, LABEL, PTZ_WORDS, guide, endSession: null, sendFrame,
  // for the outsiders' screen: what only this page knows. Never the code, not even how much of it has been entered.
  mirrorOut() { const now = performance.now(); return { you: control.you, held: control.held, stick: xrStick, pace: Number($('speed').value), reply: lastReply, notice: now < noticeUntil ? noticeText : '', confirm: confirm && confirm.until > now ? confirm.name : null, pin: !!pinAsk }; },
  mirrorIn(o) { const now = performance.now(); control = { you: !!o.you, held: !!o.held }; xrStick = Array.isArray(o.stick) ? o.stick : [0, 0]; if (o.pace) $('speed').value = o.pace; lastReply = String(o.reply || ''); noticeText = o.pin ? 'The operator is entering the control code' : String(o.notice || ''); noticeUntil = noticeText ? now + 1600 : 0; confirm = o.confirm ? { name: o.confirm, until: now + 1600 } : null; pinAsk = null; },
  see(list) { seeing = list; tellSee(); }, get models() { return models; } };
async function setupHeadset() {
  document.querySelectorAll('[data-close]').forEach((b) => { b.onclick = () => { b.closest('.overlay').hidden = true; }; });
  if (MIRROR) { $('xr').hidden = false; inXR = true; startRealMirror($('xr'), api); return; }
  if (query.has('simxr')) { $('xr').hidden = false; inXR = true; startRealPreview($('xr'), api); return; }    // the preview behaves like the headset
  const support = await xrSupport();
  if (!support.ar && !support.vr) return;
  const enter = async (mode) => {
    $('entry').hidden = true;
    await Promise.race([prepareMate(), new Promise((done) => setTimeout(done, 8000))]);
    try {
      $('xr').hidden = false; inXR = true; xrMode = mode;
      if (pinAsk) $('pin').hidden = true;
      await startRealXR($('xr'), mode, api, (exited) => { if (!exited) { $('entryText').textContent = 'Pull the trigger on the blue button to go back into the headset view.'; $('entry').hidden = false; $(mode === 'immersive-ar' ? 'enterAR' : 'enterVR').focus(); } $('xr').hidden = true; inXR = false; api.endSession = null; actions.stick(null); if (pinAsk) askPin(pinAsk); });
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
