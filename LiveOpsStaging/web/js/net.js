// Link to the site gateway: telemetry, events, operator commands, the AI assistant and the H.264 video atlas.

export const store = {
  connected: false, robot: false, role: 'operator',
  site: null, state: null, video: null, stats: {}, report: null, reportReady: null, switching: null,
  events: [], shots: [], trail: [], mapImage: null,
  frame: null, frameSeq: 0, latency: null, decodeFps: 0, rtt: null,
  // what the robot was doing when the frame on screen was taken: inspection camera pose, body heading, position
  pose: { pan: 0, tilt: 0, fov: 50, hdg: 0, x: 0, z: 0 },
  assistant: { log: [], state: 'idle', guide: true },
  insights: null,                   // AI insights from the site: health, trends, forecasts, ranking
  head: null,                       // where an immersed operator is looking (nose-relative), for the wall display
  secure: window.isSecureContext && 'VideoDecoder' in window,
  frameAt: 0,
};

// How the link to the site is doing, in one word, for every screen to show the same thing.
export function health(now = performance.now()) {
  if (!store.connected) return 'offline';
  if (!store.robot || !store.state) return 'robot';
  if (store.video && store.secure && now - store.frameAt > 2500) return 'stalled';
  return 'ok';
}
export const HEALTH_TEXT = { offline: 'Link to the site lost · reconnecting', robot: 'Robot offline · waiting for it to come back', stalled: 'Video stalled · reconnecting the stream' };

const listeners = new Set();
export function on(fn) { listeners.add(fn); return () => listeners.delete(fn); }
function emit(type, data) { for (const fn of listeners) { try { fn(type, data); } catch (e) { console.error(e); } } }

const wallClock = () => performance.timeOrigin + performance.now();
const MIRROR = new URLSearchParams(location.search).has('mirror');          // the outsiders' screen (mirror.js): never sends
let socket = null, retry = 600, clockOffset = 0, bestRtt = Infinity, bestAge = 0;
let decoder = null, needKey = true, decoded = 0, decodedAt = performance.now();
const poses = new Map();

const open = () => socket && socket.readyState === 1;
export function send(cmd, fields = {}) { if (open() && store.role === 'operator') socket.send(JSON.stringify({ cmd, ...fields })); }
// Messages for the gateway itself (assistant, microphone, head pose), as opposed to commands for the robot.
export function tell(message) { if (open() && (!MIRROR || message.t === 'hello' || message.t === 'ack')) socket.send(JSON.stringify(message)); }
export function tellBinary(buffer) { if (open() && !MIRROR) socket.send(buffer); }

// The part of the decoded frame that holds one camera. Old streams without a layout are all inspection camera.
export function tile(name) {
  const v = store.video, f = store.frame;
  if (v && v.layout) return v.layout[name] || null;
  if (name !== 'ptz') return null;
  return f ? { x: 0, y: 0, w: f.displayWidth, h: f.displayHeight } : (v ? { x: 0, y: 0, w: v.w, h: v.h } : null);
}

function resetDecoder() {
  if (decoder && decoder.state !== 'closed') { try { decoder.close(); } catch (e) { /* closed */ } }
  decoder = null; needKey = true;
  if (!store.video || !store.secure) return;
  const config = { codec: store.video.codec || 'avc1.640033', optimizeForLatency: true };
  decoder = new VideoDecoder({
    output(frame) {
      if (store.frame) store.frame.close();
      store.frame = frame; store.frameSeq++; decoded++; store.frameAt = performance.now();
      const pose = poses.get(frame.timestamp);
      if (pose) { store.pose = pose; for (const key of poses.keys()) { if (key < frame.timestamp) poses.delete(key); else break; } }
      const lag = wallClock() + clockOffset - frame.timestamp / 1000;
      if (lag > -50 && lag < 5000) store.latency = store.latency == null ? lag : store.latency * 0.9 + lag * 0.1;
    },
    error(e) { report('error', 'video decoder: ' + e.message); setTimeout(resetDecoder, 300); },
  });
  decoder.configure(config);
  VideoDecoder.isConfigSupported(config).then((r) => { if (!r.supported) report('error', 'this device cannot decode ' + config.codec + ' at ' + store.video.w + 'x' + store.video.h); }).catch(() => { });
}

// Tell the gateway which frame arrived (at most every 40 ms, and always the newest one). On a slow link the gateway
// then skips frames to keep the delay low, and fits the bitrate to what really gets through.
// Sent straight from the message handler (timers are slowed down in background tabs); the trailing timer only covers the
// last frame before a pause. v: whether this page is on screen, so a hidden tab never sets the stream's bitrate.
let ackFrame = -1, ackTimer = 0, ackAt = 0;
function sendAck() {
  if (ackTimer) { clearTimeout(ackTimer); ackTimer = 0; }
  ackAt = performance.now();
  tell({ t: 'ack', n: ackFrame, v: document.visibilityState === 'visible' ? 1 : 0 });
}
function confirm(number) {
  ackFrame = number;
  if (performance.now() - ackAt >= 40) sendAck();
  else if (!ackTimer) ackTimer = setTimeout(sendAck, 40);
}

function onBinary(buffer) {
  const view = new DataView(buffer), type = view.getUint8(0);
  if (type !== 1 && type !== 2 && type !== 3) return;
  confirm(view.getUint32(4, true));      // every frame that arrives, decoded or not
  if (!decoder || decoder.state !== 'configured') return;
  const head = type === 3 ? 48 : type === 2 ? 40 : 28, key = (view.getUint8(1) & 1) === 1;
  if (needKey && !key) return;
  const stamp = Math.round(view.getFloat64(8, true) * 1000);
  const pose = { pan: view.getFloat32(16, true), tilt: view.getFloat32(20, true), fov: view.getFloat32(24, true), hdg: store.state ? store.state.hdg : 0, x: 0, z: 0 };
  if (type >= 2) { pose.hdg = view.getFloat32(28, true); pose.x = view.getFloat32(32, true); pose.z = view.getFloat32(36, true); }
  if (type === 3) { pose.fa = view.getFloat32(40, true); pose.fe = view.getFloat32(44, true); }   // centre of this frame's VR focus window
  poses.set(stamp, pose);
  if (poses.size > 120) poses.delete(poses.keys().next().value);
  if (decoder.decodeQueueSize > 8) { needKey = true; return; }   // fell behind: resume at the next keyframe
  needKey = false;
  try { decoder.decode(new EncodedVideoChunk({ type: key ? 'key' : 'delta', timestamp: stamp, data: new Uint8Array(buffer, head) })); }
  catch (e) { needKey = true; }
}

function clearMission() { store.events = []; store.shots = []; store.report = null; store.reportReady = null; store.trail = []; }

function onMessage(msg) {
  switch (msg.t) {
    case 'welcome': store.role = msg.role; store.robot = msg.robot; store.events = []; store.shots = []; store.report = null; break;   // the gateway replays the history next
    case 'robot':
      store.robot = msg.online;
      if (!msg.online) { store.state = null; store.video = null; resetDecoder(); if (store.frame) { store.frame.close(); store.frame = null; } }
      break;
    case 'site': {
      if (!store.site || store.site.id !== msg.id) clearMission();      // the same site again is a reconnection: keep what is on screen
      store.site = msg; store.switching = null; store.mapImage = null;
      if (msg.map && msg.map.jpg) { const img = new Image(); img.onload = () => { store.mapImage = img; emit('map'); }; img.src = 'data:image/jpeg;base64,' + msg.map.jpg; }
      break;
    }
    case 'mission': clearMission(); break;
    case 'switching': store.switching = { name: msg.name, since: performance.now() }; store.state = null; break;
    case 'state': {
      store.state = msg; store.robot = true;
      const last = store.trail[store.trail.length - 1];
      if (!last || Math.hypot(last[0] - msg.x, last[1] - msg.z) > 0.35) { store.trail.push([msg.x, msg.z]); if (store.trail.length > 600) store.trail.shift(); }
      break;
    }
    case 'event': store.events.push(msg); if (store.events.length > 80) store.events.shift(); break;
    case 'snapshot': store.shots.push(msg); if (store.shots.length > 24) store.shots.shift(); break;
    case 'report': store.report = msg; break;
    case 'report_ready': store.reportReady = msg; break;
    case 'stats': store.stats = msg; break;
    case 'video': {
      // A new layout (e.g. the surround switching to 360°) with the same frame keeps the decoder running.
      const same = store.video && decoder && store.video.w === msg.w && store.video.h === msg.h && store.video.codec === msg.codec;
      store.video = msg; if (!same) resetDecoder();
      break;
    }
    case 'insights': store.insights = msg; break;
    case 'assistant': store.assistant.log.push(msg); if (store.assistant.log.length > 40) store.assistant.log.shift(); break;
    case 'assistant_state': store.assistant.state = msg.state; store.assistant.ready = msg.ready !== false; if (msg.guide !== undefined) store.assistant.guide = msg.guide; break;
    case 'voice': case 'mic_end': break;
    case 'head': store.head = msg.on === false ? null : { az: msg.a, el: msg.b, at: performance.now() }; break;
    case 'pong': {
      const now = wallClock(), rtt = now - msg.t0;
      bestAge++;
      if (rtt <= bestRtt || bestAge > 20) { bestRtt = rtt; bestAge = 0; clockOffset = msg.t1 - (msg.t0 + rtt / 2); }
      store.rtt = store.rtt == null ? rtt : store.rtt * 0.7 + rtt * 0.3;
      return;
    }
    default: return;
  }
  emit(msg.t, msg);
}

function connect() {
  const viewer = new URLSearchParams(location.search).has('view');
  socket = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws' + (viewer ? '?view=1' + (MIRROR ? '&mirror=1' : '') : ''));
  socket.binaryType = 'arraybuffer';
  socket.onopen = () => { store.connected = true; retry = 600; while (backlog.length) socket.send(backlog.shift()); emit('link'); ping(); };
  socket.onmessage = (e) => {
    if (typeof e.data === 'string') { try { onMessage(JSON.parse(e.data)); } catch (err) { console.error(err); } }
    else onBinary(e.data);
  };
  socket.onclose = () => {
    store.connected = false; store.robot = false; store.state = null;
    emit('link');
    setTimeout(connect, retry); retry = Math.min(retry * 1.6, 4000);
  };
  socket.onerror = () => socket.close();
}

function ping() { if (open()) socket.send(JSON.stringify({ t: 'ping', t0: wallClock() })); }

// One vocabulary of operator actions for the wall display, the headset and the assistant.
export function act(id) {
  if (!id) return;
  const st = store.state || {}, alert = st.alert || {};
  if (id.startsWith('asset:')) send('select', { s: id.slice(6) });
  else if (id.startsWith('wo:')) send('wo', { s: id.slice(3) });
  else if (id.startsWith('site:')) send('site', { s: id.slice(5) });
  else if (id.startsWith('mission:')) send('mission', { s: id.slice(8) });
  else if (id === 'deselect') send('select', { s: '' });
  else if (id === 'stop') { send('mission', { s: 'pause' }); send('drive', { a: 0, b: 0 }); }
  else if (id === 'resume') send('mission', { s: 'resume' });
  else if (id === 'halt') act(st.paused ? 'resume' : 'stop');
  else if (id.startsWith('pano:')) send('pano', { s: id.slice(5) });
  else if (id === 'mode') send('mode', { s: st.mode === 'MANUAL' ? 'auto' : 'manual' });
  else if (id === 'auto' || id === 'manual') send('mode', { s: id });
  else if (id === 'primary') { if (alert.active && alert.state === 'ACTIVE') send('ack'); else if (alert.active && alert.state === 'ACKNOWLEDGED') send('dispatch'); else send('snapshot'); }
  else if (['inspect', 'snapshot', 'goto', 'flag', 'ack', 'dispatch', 'centre'].includes(id)) send(id);
}

// The step a work order is waiting for, as the command that performs it.
export function orderStep(card) {
  if (!card || !card.instrument) return null;
  if (card.order === 0 && card.status > 0) return { id: 'wo:diagnose', label: 'Open work order' };
  if (card.order === 1) return { id: 'wo:service', label: 'Start service' };
  if (card.order === 3) return { id: 'wo:validate', label: 'Verify repair' };
  return null;
}

const facts = {};
export function hello(kind, more) {
  Object.assign(facts, more || {});
  if (open()) socket.send(JSON.stringify({ t: 'hello', kind, rtt: store.rtt, secure: window.isSecureContext, decoder: 'VideoDecoder' in window, ...facts }));
}
// Short notes to the site gateway log, so a problem on a headset can be diagnosed from the workstation.
const backlog = [];
export function report(level, text) {
  const line = JSON.stringify({ t: 'log', level, text: String(text).slice(0, 600) });
  if (open()) socket.send(line); else if (backlog.length < 20) backlog.push(line);
}
addEventListener('error', (e) => report('error', (e.message || 'error') + ' @ ' + (e.filename || '').split('/').pop() + ':' + e.lineno));
addEventListener('unhandledrejection', (e) => report('error', 'promise: ' + (e.reason && (e.reason.message || e.reason))));

// A headset that cannot keep up with the stream asks the robot for a lighter one, once per step, instead of stuttering.
let behind = 0, steppedAt = -1e9;
function watchDecoder(now) {
  const v = store.video, sent = store.stats.fps || 0;
  // Only while the headset is actually rendering: a headset taken off sleeps and stops decoding, which is not a slow decoder.
  const immersed = document.body.classList.contains('headset') && !document.body.classList.contains('sim') && now - (store.renderAt || 0) < 1000 && document.visibilityState === 'visible';
  if (!v || !immersed || sent < 15 || store.role !== 'operator') { behind = 0; return; }
  behind = store.decodeFps < sent * 0.6 ? behind + 1 : 0;
  const lighter = { vr: 'std', ultra: 'std', std: 'low' }[v.quality];
  // The VR stream keeps its focus window as long as it can: the gateway first fits the bitrate to the link.
  if (behind >= (v.quality === 'vr' ? 15 : 6) && lighter && now - steppedAt > 25000) {
    steppedAt = now; behind = 0;
    report('info', 'decoding ' + store.decodeFps + ' of ' + sent + ' fps at ' + v.w + 'x' + v.h + ' · asking for the ' + lighter + ' stream');
    send('quality', { s: lighter, auto: 1 });
  }
}

export function start() {
  connect();
  setInterval(ping, 1500);
  setInterval(() => {
    const now = performance.now();
    store.decodeFps = Math.round(decoded * 1000 / (now - decodedAt)); decoded = 0; decodedAt = now;
    watchDecoder(now);
    emit('tick');
  }, 1000);
}
