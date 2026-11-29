// Sound for the control room: the assistant's voice, the microphone, and short signal tones.
// The assistant is a voice agent: it can be interrupted, it speaks sentence by sentence as the sound arrives,
// and when it asks something it can open the microphone by itself for the answer (hands-free, off by default).
import { store, on, tell, tellBinary, report } from './net.js';

let audio = null;
export const sound = {
  on: true, speaking: null, listening: false, mode: '', level: 0, micReady: false, micError: '',
  handsFree: false,         // open the microphone by itself after the assistant asks a question (off: the operator presses to talk)
};

export function unlockAudio() {
  if (!audio) { try { audio = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { return null; } }
  if (audio.state === 'suspended') audio.resume().catch(() => { });
  return audio;
}
addEventListener('pointerdown', unlockAudio); addEventListener('keydown', unlockAudio);

export function tone(freq, at, length, gain = 0.12, type = 'sine') {
  if (!audio || !sound.on) return;
  const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime + at;
  o.type = type; o.frequency.value = freq;
  g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + 0.015); g.gain.exponentialRampToValueAtTime(0.0001, t + length);
  o.connect(g).connect(audio.destination); o.start(t); o.stop(t + length + 0.05);
}

// ---------------------------------------------------------------- alarm tones, driven by the alert state

let alarmTimer = null, lastAlertState = '';
function alertSounds() {
  const a = store.state && store.state.alert, state = a && a.active ? a.state : '';
  if (state === lastAlertState) return;
  if (state === 'ACTIVE') {
    // Two rings, then quiet: the assistant's spoken instruction must stay intelligible.
    let rings = 0;
    const ring = () => { tone(880, 0, 0.2, 0.13, 'square'); tone(660, 0.24, 0.2, 0.13, 'square'); if (++rings >= 2) { clearInterval(alarmTimer); alarmTimer = null; } };
    ring(); clearInterval(alarmTimer); alarmTimer = setInterval(ring, 1400);
  } else { clearInterval(alarmTimer); alarmTimer = null; }
  if (state === 'ACKNOWLEDGED') tone(520, 0, 0.18);
  if (state === 'DISPATCHED') { tone(520, 0, 0.14); tone(780, 0.16, 0.2); }
  if (state === 'RESOLVED' && lastAlertState) { tone(523, 0, 0.2); tone(659, 0.18, 0.2); tone(784, 0.36, 0.35); }
  lastAlertState = state;
}

// ---------------------------------------------------------------- the assistant's voice

// One voice in the room: an immersed headset speaks; the wall display speaks only when nobody is immersed.
const immersedHere = () => document.body.classList.contains('headset') && !document.body.classList.contains('sim');
function speaksHere() {
  if (!sound.on) return false;
  if (new URLSearchParams(location.search).has('view')) return false;
  return immersedHere() || !(store.stats && store.stats.immersed > 0);
}

const queue = []; let source = null, awaiting = null;     // awaiting: the line whose answer the assistant is waiting for
const cache = new Map();
async function load(url) {
  if (cache.has(url)) return cache.get(url);
  const data = await (await fetch(url)).arrayBuffer(), buffer = await audio.decodeAudioData(data);
  cache.set(url, buffer); if (cache.size > 80) cache.delete(cache.keys().next().value);
  return buffer;
}
async function next() {
  if (source) return;
  if (!queue.length) {
    // The assistant has finished a question: its turn is over, the operator's begins.
    if (awaiting && awaiting.done && sound.handsFree && sound.micReady && speaksHere() && !sound.listening) { awaiting = null; setTimeout(() => startTalking('auto'), 250); }
    return;
  }
  const part = queue.shift();
  try {
    if (!unlockAudio()) return;
    const buffer = await load(part.audio);
    source = audio.createBufferSource(); source.buffer = buffer;
    source.connect(audio.destination);
    const now = performance.now();
    sound.speaking = { text: part.text, role: part.role, from: now, until: now + buffer.duration * 1000 };
    source.onended = () => { source = null; sound.speaking = null; next(); };
    source.start();
  } catch (e) { source = null; sound.speaking = null; report('error', 'voice playback: ' + e.message); next(); }
}
// Silence the assistant at once: the operator started talking, or asked it to be quiet.
export function stopSpeaking() { queue.length = 0; awaiting = null; if (source) { try { source.onended = null; source.stop(); } catch (e) { /* ended */ } source = null; sound.speaking = null; } }

// A line of text stays on screen as a caption even on a device that does not play the sound.
export function caption(now = performance.now()) {
  if (sound.speaking) return sound.speaking;
  const log = store.assistant.log, last = log[log.length - 1];
  if (last && last.role !== 'user' && last.text && now - last.shownAt < Math.max(3500, last.ms || 0)) return { text: last.text, role: last.role, from: last.shownAt, until: last.shownAt + Math.max(3500, last.ms || 0) };
  return null;
}

on((type, msg) => {
  if (type === 'state') alertSounds();
  if (type === 'mic_end') { if (sound.listening) finish(false); return; }
  if (type === 'voice') {                          // a further sentence of the line being spoken, or its end
    if (!awaiting && !queue.length && !source && !msg.last) return;        // that line was cut off
    if (msg.audio && speaksHere()) { queue.push({ audio: msg.audio, text: msg.text, role: msg.role }); next(); }
    if (msg.last) { if (msg.expect && speaksHere()) { awaiting = { done: true }; if (!source && !queue.length) next(); } else awaiting = null; }
    return;
  }
  if (type !== 'assistant') return;
  msg.shownAt = msg.old ? -1e9 : performance.now();
  if ((msg.ui || []).some((a) => a.ui === 'hush')) stopSpeaking();
  if (msg.old || msg.role === 'user' || !msg.audio || !speaksHere()) return;
  if (msg.role === 'assistant') stopSpeaking();        // an answer outranks routine guidance that is still talking
  queue.push({ audio: msg.audio, text: msg.part || msg.text, role: msg.role }); if (queue.length > 8) queue.shift();
  awaiting = msg.more ? { done: false } : msg.expect ? { done: true } : null;
  next();
});

// ---------------------------------------------------------------- the microphone

let stream = null, node = null, micSource = null, pending = [];
const WORKLET = `class Tap extends AudioWorkletProcessor {
  process(inputs) { const ch = inputs[0] && inputs[0][0]; if (ch) this.port.postMessage(ch.slice(0)); return true; }
}
registerProcessor('liveops-tap', Tap);`;

// Asked once, while the page is still flat: a permission prompt cannot be answered from inside the headset view.
export async function prepareMic() {
  if (sound.micReady) return true;
  try {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) throw new Error('no microphone access on this address');
    stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    unlockAudio();
    await audio.audioWorklet.addModule(URL.createObjectURL(new Blob([WORKLET], { type: 'application/javascript' })));
    micSource = audio.createMediaStreamSource(stream);
    node = new AudioWorkletNode(audio, 'liveops-tap');
    const quiet = audio.createGain(); quiet.gain.value = 0;
    micSource.connect(node).connect(quiet).connect(audio.destination);
    node.port.onmessage = (e) => {
      if (!sound.listening) return;
      pending.push(e.data);
      let sum = 0; for (let i = 0; i < e.data.length; i += 4) sum += e.data[i] * e.data[i];
      sound.level = sound.level * 0.7 + Math.min(1, Math.sqrt(sum / (e.data.length / 4)) * 6) * 0.3;      // for the level meter
    };
    sound.micReady = true; sound.micError = '';
    report('info', 'microphone ready · ' + audio.sampleRate + ' Hz');
    return true;
  } catch (e) { sound.micError = e.message || String(e); report('info', 'microphone unavailable: ' + sound.micError); return false; }
}

// Resample what was captured since the last flush to 16 kHz PCM16 and send it.
function flush() {
  if (!pending.length) return;
  const total = pending.reduce((n, b) => n + b.length, 0), all = new Float32Array(total);
  let at = 0; for (const b of pending) { all.set(b, at); at += b.length; } pending = [];
  const ratio = audio.sampleRate / 16000, out = new Int16Array(Math.floor(total / ratio)), bytes = new Uint8Array(1 + out.length * 2);
  for (let i = 0; i < out.length; i++) {
    const from = Math.floor(i * ratio), to = Math.min(total, Math.floor((i + 1) * ratio)); let sum = 0;
    for (let j = from; j < to; j++) sum += all[j];
    out[i] = Math.max(-32768, Math.min(32767, Math.round(sum / Math.max(1, to - from) * 32767)));
  }
  bytes[0] = 3; bytes.set(new Uint8Array(out.buffer), 1);
  tellBinary(bytes.buffer);
}
let flushTimer = null, startedAt = 0, guard = null;

// mode 'hold': the operator holds a button and lets go when done.
// mode 'auto': hands-free; the site decides when the speaker has finished and says so (`mic_end`).
export async function startTalking(mode = 'hold') {
  if (sound.listening) { if (mode === 'hold') sound.mode = 'hold'; return; }
  if (!sound.micReady && !(await prepareMic())) return;
  stopSpeaking(); pending = []; sound.listening = true; sound.mode = mode; sound.level = 0; startedAt = performance.now();
  tell({ t: 'mic', on: true, rate: 16000, mode });
  tone(mode === 'auto' ? 740 : 660, 0, 0.09, 0.08);
  flushTimer = setInterval(flush, 120);
  clearTimeout(guard); if (mode === 'auto') guard = setTimeout(() => { if (sound.listening && sound.mode !== 'hold') finish(true); }, 15000);
}
function finish(tellSite) {
  sound.listening = false; sound.level = 0; clearInterval(flushTimer); clearTimeout(guard); flush();
  if (tellSite) tell({ t: 'mic', on: false, ms: Math.round(performance.now() - startedAt) });
  tone(440, 0, 0.09, 0.08);
}
export function stopTalking() { if (sound.listening) finish(true); }
// One button for both habits: a quick press toggles hands-free listening, a long press is hold-to-talk.
let pressedAt = 0;
export function talkDown() { pressedAt = performance.now(); if (sound.listening) { stopTalking(); pressedAt = 0; } else startTalking('hold'); }
export function talkUp() {
  if (!pressedAt || !sound.listening) return;
  if (performance.now() - pressedAt < 350) { sound.mode = 'tap'; tell({ t: 'mic', on: true, rate: 16000, mode: 'tap' }); clearTimeout(guard); guard = setTimeout(() => { if (sound.listening) finish(true); }, 15000); }
  else stopTalking();
}
export function ask(text) { const t = String(text || '').trim(); if (t) { stopSpeaking(); tell({ t: 'ask', text: t, src: 'text' }); } }
export function setGuide(value) { tell({ t: 'guide', on: !!value }); }
