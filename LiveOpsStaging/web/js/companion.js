// The AI companion in the physical robot's cockpit: point and pull the trigger to have something identified and described, hold
// the left grip to talk, and the guidance is spoken. It can ask for one thing only: STOP. Nothing here ever waits for it.
import { unlockAudio } from './voice.js';

export const mate = { on: true, ready: false, state: 'idle', card: null, text: '', role: '', until: 0, listening: false, heard: '' };
let api = null, ws = null, source = null, playing = null, queue = [], cut = null, lines = new Map(), fact = 0, wish = null, said = '', saidAt = -1e9, wishAt = 0, dead = false, stream = null, node = null, buf = [], flushT = null, lookNow = null, queued = null;
const tx = (m) => { if (ws && ws.readyState === 1) ws.send(JSON.stringify(m)); };

export function start(a, look) {
  api = a; lookNow = look; dead = false; unlockAudio();
  const open = () => {
    if (dead) return; ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/real/assist'); ws.onclose = () => { mate.ready = false; mate.state = 'idle'; setTimeout(open, 4000); };
    ws.onmessage = (e) => {
      let d; try { d = JSON.parse(e.data); } catch (x) { return; }
      if (d.t === 'ready') mate.ready = true; else if (d.t === 'state') mate.state = d.state; else if (d.t === 'card') mate.card = { ...d, at: performance.now(), box: d.box && cut ? { cam: cut.cam, uv: [cut.u + (d.box[0] - 0.5) * cut.w, cut.v + (d.box[1] - 0.5) * cut.h, cut.u + (d.box[2] - 0.5) * cut.w, cut.v + (d.box[3] - 0.5) * cut.h] } : null, cam: cut ? cut.cam : -1, az: cut ? cut.az : 0, el: cut ? cut.el : 0 }; else if (d.t === 'heard') mate.heard = d.text;
      else if (d.t === 'look_now') { if (lookNow) lookNow(); }
      else if (d.t === 'act' && d.act === 'stop') { api.actions.stop(); hush(); } else if (d.t === 'act' && d.act === 'hush') hush();
      else if (d.t === 'say') play({ text: d.text, audio: d.audio, ms: d.ms, rank: d.urgent ? 2 : 1 });
      else if (d.t === 'voice') { lines.set(d.text, d); if (lines.size > 60) lines.delete(lines.keys().next().value); if (queued && queued.key === d.key) { const q = queued; queued = null; if (performance.now() - q.at < 2500) play({ text: q.text, audio: d.audio, ms: d.ms, rank: q.rank }); } }
    };
  };
  open();
}
export function stop() { dead = true; hush(); mic(false); if (ws) { ws.onclose = null; ws.close(); ws = null; } mate.ready = false; }
export function hush() { queue = []; if (source) { try { source.onended = null; source.stop(); } catch (e) { /* ended */ } } source = playing = null; mate.until = 0; }
// rank 0 guidance, 1 answer, 2 safety. Something more important cuts off what is being said; guidance never cuts off an answer.
async function play(p) {
  if (!mate.on && p.rank < 2) { show(p); return; }
  if (playing && p.rank > playing.rank) hush(); else if (playing) { if (p.rank === 0) return; queue.push(p); if (queue.length > 3) queue.shift(); return; }
  playing = p; show(p);
  try {
    const ctx = unlockAudio(); if (!p.audio || !ctx) { setTimeout(() => done(p), Math.max(1500, p.text.length * 60)); return; }
    const b = await ctx.decodeAudioData(await (await fetch(p.audio)).arrayBuffer()); if (playing !== p) return;
    source = ctx.createBufferSource(); source.buffer = b; source.connect(ctx.destination); source.onended = () => done(p); mate.until = performance.now() + b.duration * 1000 + 400; source.start();
  } catch (e) { done(p); }
}
function done(p) { if (playing !== p) return; playing = source = null; const n = queue.shift(); if (n) play(n); }
function show(p) { mate.text = p.text; mate.role = p.rank === 2 ? 'bad' : 'info'; mate.until = performance.now() + Math.max(1800, (p.ms || p.text.length * 60) + 400); }

// Guidance: what the pop-ups said, as speech. Called every frame with what the cockpit shows.
export function guide(v, now) {
  if (now - fact > 1000) { fact = now; tx({ t: 'facts', facts: { battery: v.battery, robot: v.robot[0], zone: v.zoneText[0], link: v.link[0], drive: v.drive[0], dock: v.dockText[0], next: v.next[0], speed: v.base[0], control: v.control.you ? 'the operator has control' : 'nobody here has control' } }); }
  const hold = v.hold || '', stopped = hold.startsWith('ZONE_STOP'); let w;
  if (!v.linkUp) w = [2, 'Link to the robot lost. The robot holds.']; else if (v.cams[0].has && v.cams[0].stale) w = [2, 'The picture is frozen. Do not drive.'];
  else if (v.control.you && stopped) w = [2, 'Stopped. ' + v.next[0]]; else if (v.battery != null && v.battery <= 20 && v.live) w = [v.armed ? 0 : 1, 'Battery low, ' + Math.round(v.battery) + ' percent.', 60000];
  else if (v.notice) w = [0, v.notice]; else if (v.armed) w = v.prompt && v.prompt[1] === 'bad' ? [2, v.prompt[0].replace(/ m to/, ' metres to'), 4000] : [0, 'Driving enabled. Push the left stick. Release it to stop.', 1e9]; else w = [0, v.prompt ? v.prompt[0] + (v.prompt[2] ? '. Press ' + v.prompt[2] + '.' : '') : v.next[0]];
  const text = w[1].replace(/ · /g, '. ').replace(/\s+/g, ' '), kind = text.replace(/[\d.]+/g, '#');
  if (text !== wish) { if (!wish || wish.replace(/[\d.]+/g, '#') !== kind) wishAt = now; wish = text; }
  if (now - wishAt < (w[0] === 2 ? 150 : 700) || (kind === said && now - saidAt < (w[2] || 25000))) return;
  if (w[0] < 2 && (playing || mate.listening || mate.state !== 'idle')) return;
  if (!v.armed && w[0] === 0 && kind === said) return;
  said = kind; saidAt = now; const hit = lines.get(text); if (hit) play({ text, audio: hit.audio, ms: hit.ms, rank: w[0] }); else { queued = { key: text.slice(0, 60), text, rank: w[0], at: now }; show({ text, rank: w[0] }); tx({ t: 'speak', key: text.slice(0, 60), text }); }
}

// A cut-out of the picture around (u, v), with a cross: that, and nothing else, goes to the workstation's vision model.
export function again() { const k = mate.card; if (k) tx({ t: 'ask', text: 'repeat that' }); }
export function look(image, u, v, cam = -1, az = 0, el = 0) {
  if (!ws || ws.readyState !== 1 || image.width < 64) { show({ text: 'The assistant is not connected', rank: 1 }); return false; }
  const W = image.width, H = image.height, w = W * 0.375, h = w * 0.75, x = u * W, y = v * H, c = document.createElement('canvas'); c.width = 960; c.height = 720;
  const g = c.getContext('2d'), k = 960 / w; g.drawImage(image, (w / 2 - x) * k, (h / 2 - y) * k, W * k, H * k); g.strokeStyle = '#f00'; g.lineWidth = 12; g.beginPath(); for (const [a, b] of [[-44, 0], [44, 0], [0, -44], [0, 44]]) { g.moveTo(480 + a * 0.25, 360 + b * 0.25); g.lineTo(480 + a, 360 + b); } g.stroke();
  cut = { cam, u, v, az, el, w: w / W, h: h / H }; hush(); mate.state = 'looking'; mate.card = null; show({ text: 'Looking', rank: 1 });
  c.toBlob((b) => b && b.arrayBuffer().then((q) => { const o = new Uint8Array(q.byteLength + 1); o[0] = 1; o.set(new Uint8Array(q), 1); if (ws && ws.readyState === 1) ws.send(o); }), 'image/jpeg', 0.88); return true;
}
// Asked for on the flat page: a permission prompt cannot be answered inside the headset.
export async function prepare() {
  try {
    const ctx = unlockAudio(); stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } });
    await ctx.audioWorklet.addModule(URL.createObjectURL(new Blob(["registerProcessor('mate-tap', class extends AudioWorkletProcessor { process(i) { const c = i[0] && i[0][0]; if (c) this.port.postMessage(c.slice(0)); return true; } });"], { type: 'application/javascript' })));
    node = new AudioWorkletNode(ctx, 'mate-tap'); const z = ctx.createGain(); z.gain.value = 0; ctx.createMediaStreamSource(stream).connect(node).connect(z).connect(ctx.destination); node.port.onmessage = (e) => { if (mate.listening) buf.push(e.data); };
  } catch (e) { node = null; }
}
function flush() { if (!buf.length) return; const all = buf.flatMap((b) => Array.from(b)), r = unlockAudio().sampleRate / 16000, n = Math.floor(all.length / r), o = new Uint8Array(1 + n * 2), v = new DataView(o.buffer); buf = []; o[0] = 3; for (let i = 0; i < n; i++) v.setInt16(1 + i * 2, Math.max(-1, Math.min(1, all[Math.floor(i * r)])) * 32767, true); if (ws && ws.readyState === 1) ws.send(o); }
export function mic(on) { if (on === mate.listening) return; if (on && !node) { show({ text: 'No microphone', rank: 1 }); return; } mate.listening = on; if (on) { hush(); buf = []; tx({ t: 'mic', on: true }); flushT = setInterval(flush, 150); } else { clearInterval(flushT); flush(); tx({ t: 'mic', on: false }); } }
export const ask = (text) => tx({ t: 'ask', text });
export const target = () => cut;
