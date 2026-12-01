// The physical robot's cockpit panels: the same places, sizes, colours and buttons as the simulator's (panels.js), filled
// only with what the real robot reports. Nothing here is simulated: what the robot does not report is shown as "—".
import { T, kit } from './panels.js';
const { rr, text, eyebrow, lines, paragraph, chip, frame, button } = kit;
const SHORT = { teleop_on: 'Teleop on', teleop_off: 'Teleop off' };      // in full they do not fit, and cut off they look the same
const TONE = { ok: T.ok, warn: T.warn, bad: '#ff7079', info: T.accent, dim: T.mute, '': T.text };

export function drawStatus(c, w, h, v) {
  c.clearRect(0, 0, w, h);
  const mid = h / 2 + 2, pad = 34, [next, tone] = v.next, bad = tone === 'bad';
  rr(c, 2, 2, w - 4, h - 4, 24); c.fillStyle = bad ? 'rgba(214,48,60,0.95)' : 'rgba(7,10,14,0.86)'; c.fill();
  if (bad) { text(c, next, pad, mid, { size: 34, weight: 750, color: '#fff', base: 'middle', max: w - pad * 2 }); return; }
  c.fillStyle = v.live ? T.bad : T.dim; c.beginPath(); c.arc(pad + 10, mid, 10, 0, 7); c.fill();
  let x = pad + 32 + text(c, v.live ? 'LIVE' : 'OFFLINE', pad + 32, mid, { size: 28, weight: 800, base: 'middle', spacing: 2.5 }) + 26;
  x += text(c, 'Real robot', x, mid, { size: 28, weight: 650, color: T.accent, base: 'middle' }) + 26;
  x += chip(c, v.armed ? 'DRIVING' : v.control.you ? 'MANUAL' : 'WATCHING', x, mid - 21, v.control.you ? T.warn : T.accent, { solid: true, size: 21 }) + 24;
  const right = [v.battery != null ? Math.round(v.battery) + ' %' : '—', v.rtt != null ? Math.round(v.rtt) + ' ms' : '—']; let rx = w - pad;
  for (let i = 1; i >= 0; i--) {
    const vw = text(c, right[i], rx, mid + 15, { size: 28, weight: 650, mono: true, align: 'right', base: 'middle', color: i === 0 && v.battery != null && v.battery < 25 ? T.bad : T.text });
    eyebrow(c, ['Battery', 'Delay'][i], rx, mid - 23, { size: 16, align: 'right', base: 'middle' }); rx -= Math.max(vw, 96) + 34;
  }
  text(c, next, x, mid, { size: 27, weight: 550, base: 'middle', max: rx - x - 10, color: TONE[tone] || T.text });
}

export function drawMap(c, w, h, v, drawTop) {
  const strip = 150; c.clearRect(0, 0, w, h); c.save(); rr(c, 2, 2, w - 4, h - 4, 30); c.clip();
  c.fillStyle = '#0a1016'; c.fillRect(0, 0, w, h); drawTop(c.canvas, 0, 0, w, h - strip);
  c.fillStyle = 'rgba(9,13,18,0.97)'; c.fillRect(0, h - strip, w, strip);
  const us = (s) => { const u = v.ultrasonics && v.ultrasonics[s]; return !u || u.age > 1 ? ['—', ''] : u.reading === 'ok' ? [u.range.toFixed(2), 'm'] : [u.reading === 'no_echo' ? 'clear' : u.reading === 'too_close' ? 'close' : '—', '']; };
  const z = v.zone, near = v.live && z && z.min_clearance != null ? [z.min_clearance.toFixed(2), 'm'] : ['—', ''];
  const cells = [['Nearest', ...near], ['Left', ...us('left')], ['Right', ...us('right')], ['Speed', v.odom ? Math.abs(v.odom.vx).toFixed(2) : '—', v.odom ? 'm/s' : '']], cw = w / 4;
  cells.forEach(([label, val, unit], i) => {
    eyebrow(c, label, i * cw + 30, h - strip + 52, { size: 19, max: cw - 40 });
    const vw = text(c, val, i * cw + 30, h - strip + 108, { size: 40, weight: 700, mono: true, color: i === 0 && v.live && z && z.occupied.length && !z.paused ? T.warn : T.text, max: cw - 40 });
    text(c, unit, i * cw + 40 + vw, h - strip + 108, { size: 22, color: T.mute, max: Math.max(0, cw - vw - 44) });
  });
  c.restore(); rr(c, 2, 2, w - 4, h - 4, 30); c.strokeStyle = T.line; c.lineWidth = 3; c.stroke();
}

// Left of the monitor: where the simulator has the mission and its buttons, the robot's controls.
export function drawControl(c, w, h, v, ui, LABEL) {
  frame(c, w, h); const hits = [], pad = 44, RW = w - pad * 2;
  eyebrow(c, 'Control', pad, 70); text(c, v.drive[0], w - pad, 70, { size: 26, weight: 650, align: 'right', color: TONE[v.drive[1]] || T.text, max: RW - 180 });
  if (v.pin) {
    const why = { PIN_WRONG: ['Not right. Try again.', '#ff7079'], PIN_LOCKED: ['Too many tries. Wait a minute.', T.warn] }[v.pin.reason] || ['From the workstation. Asked once per headset.', T.mute];
    text(c, 'Control code', pad, 132, { size: 40, weight: 700 }); text(c, why[0], pad, 176, { size: 26, color: why[1] });
    text(c, ('●'.repeat(v.pin.entered) + '○'.repeat(Math.max(0, 6 - v.pin.entered))).split('').join(' '), w - pad, 136, { size: 42, weight: 700, align: 'right' });
    const keys = ['1', '2', '3', '4', '5', '6', '7', '8', '9', 'del', '0', 'ok'], kw = (RW - 28) / 3;
    keys.forEach((k, i) => button(c, hits, ui, 'pin:' + k, k === 'del' ? 'Delete' : k === 'ok' ? 'OK' : k, pad + (i % 3) * (kw + 14), 206 + Math.floor(i / 3) * 124, kw, 110, k === 'ok' ? 'primary' : undefined, { size: 36 }));
    button(c, hits, ui, 'pin:cancel', 'Cancel', pad, 714, RW, 84, undefined, { size: 28 }); return hits;
  }
  if (v.step) button(c, hits, ui, 'next', 'A · ' + v.step.label, pad, 88, RW, 60, 'primary', { size: 28 }); else text(c, v.next[0], pad, 128, { size: 32, weight: 700, color: TONE[v.next[1]] || T.text, max: RW });
  const half = (RW - 14) / 2, can = (v.canDrive || v.canCmd) && v.linkUp && (v.control.you || !v.control.held);
  button(c, hits, ui, 'take', v.control.you ? 'Release control' : v.control.held ? 'Another screen has control' : 'Take control', pad, 156, half, 84, v.control.you ? undefined : 'primary', { size: 28, disabled: !can });
  button(c, hits, ui, 'enable', v.armed ? 'Drive enabled' : 'Enable drive (A)', pad + half + 14, 156, half, 84, v.armed ? undefined : 'primary', { size: 28, on: v.armed, disabled: !v.control.you || !v.canDrive || v.armed });
  const cols = 4, cw = (RW - 12 * (cols - 1)) / cols;
  v.commands.forEach((name, i) => button(c, hits, ui, 'cmd:' + name, v.confirm === name ? 'Press again' : SHORT[name] || LABEL[name] || name, pad + (i % cols) * (cw + 12), 262 + Math.floor(i / cols) * 102, cw, 90, v.confirm === name ? 'warn' : undefined, { size: 24, disabled: !v.control.you || !v.canCmd }));
  const pace = [['Slow', 0.2], ['Normal', 0.35], ['Fast', 0.5]].filter(([, q]) => q <= v.cap + 0.001), pw = (RW - 4 * 12) / 5;
  pace.forEach(([name, q], k) => button(c, hits, ui, 'pace:' + q, name, pad + k * (pw + 12), 700, pw, 84, undefined, { size: 28, sub: q.toFixed(2) + ' m/s', on: Math.abs(v.speed - q) < 0.03 }));
  button(c, hits, ui, 'finish', 'Finish', pad + 3 * (pw + 12), 700, 2 * pw + 12, 84, undefined, { size: 28, sub: 'Sit and release', disabled: !v.control.you });
  return hits;
}

// The frame and labels over the centre picture.
export function drawMonitor(c, w, h, v, source, why, kitFont = kit.font) {
  c.clearRect(0, 0, w, h); const thermal = source === 'thermal';
  rr(c, 3, 3, w - 6, h - 6, 22); c.strokeStyle = thermal ? T.warn : T.line; c.lineWidth = 6; c.stroke();
  const pill = (label, x, y, align) => { kitFont(c, 24, 700); const tw = c.measureText(label).width + label.length + 36; rr(c, align === 'right' ? x - tw : x, y, tw, 46, 10); c.fillStyle = 'rgba(5,9,13,0.78)'; c.fill(); text(c, label, align === 'right' ? x - 18 : x + 18, y + 24, { size: 24, weight: 700, base: 'middle', align, spacing: 1 }); };
  const other = source === 'rear' || source === 'front' || source === 'drive', cam = v.cams[source === 'front' ? 0 : source === 'rear' ? 1 : 2];
  pill(source === 'drive' ? 'DRIVE VIEW' : source === 'rear' ? 'REAR CAMERA' : source === 'front' ? 'FRONT CAMERA' : thermal ? 'THERMAL CAMERA' : 'INSPECTION CAMERA', 24, 22);
  if (source === 'drive') return;
  if (!other && !cam.has) { text(c, why, w / 2, h / 2, { size: 36, weight: 650, color: T.mute, align: 'center', base: 'middle', max: w - 120 }); return; }
  if (!other && v.ptz.zoom != null) pill(v.ptz.zoom.toFixed(1) + '×', w - 24, 22, 'right');
  pill(!cam.has ? 'no picture' : cam.stale ? 'FROZEN · ' + cam.age.toFixed(1) + ' s old' : other ? cam.age.toFixed(2) + ' s old' : !v.ptz.control ? 'View only · ' + cam.age.toFixed(2) + ' s old'
    : !v.control.you ? 'Take control to aim it' : 'Follows your raised right hand · right stick zooms', 24, h - 68);
}

export function drawBar(c, w, h, v, ui, source) {
  c.clearRect(0, 0, w, h); const hits = [], gap = 14, sw = 250, bw = (w - sw - gap * 4) / 4, x = (i) => sw + gap + i * (bw + gap);
  button(c, hits, ui, 'halt', 'STOP', 0, 4, sw, h - 8, 'danger', { size: 40 });
  button(c, hits, ui, 'take', v.control.you ? 'Manual' : v.control.held ? 'In use' : 'Watching', x(0), 4, bw, h - 8, undefined, { sub: 'Control', on: v.control.you, size: 32, disabled: v.control.held && !v.control.you });
  button(c, hits, ui, 'source', { ptz: 'Visual', thermal: 'Thermal', rear: 'Rear', front: 'Front', drive: 'Drive' }[source], x(1), 4, bw, h - 8, undefined, { sub: 'Monitor', on: source !== 'ptz', size: 32 });
  button(c, hits, ui, 'snapshot', 'Photo', x(2), 4, bw, h - 8, undefined, { sub: 'Evidence', size: 32 });
  button(c, hits, ui, 'menu', 'Menu', x(3), 4, bw, h - 8, undefined, { sub: 'More', size: 32 });
  return hits;
}

// Right of the monitor: where the simulator ranks the assets, the robot's own condition and the latest zone events.
export function drawCondition(c, w, h, v, words) {
  frame(c, w, h); const pad = 44; eyebrow(c, 'Robot status', pad, 70);
  if (v.live && v.zone && !v.zone.paused && v.zone.occupied.length) chip(c, 'OBSTACLE', w - pad, 40, T.warn, { align: 'right' });
  const pics = ['front', 'rear', 'PTZ'].map((n, i) => v.cams[i].has ? n + ' ' + (v.cams[i].stale ? 'frozen' : v.cams[i].age.toFixed(1) + ' s') : '').filter(Boolean).join(' · ') || 'none';
  const rows = [['State', v.robot], ['Drive', v.drive], ['Stop zone', v.zoneText], ['Dock', v.dockText], ['Base', v.base], ['Pictures', [pics, v.cams.some((k) => k.stale) ? 'bad' : 'ok']], ['Link', [v.linkLine, v.linkUp ? 'ok' : 'bad']]];
  rows.forEach(([label, [val, tone]], i) => { const y = 118 + i * 58; text(c, label, pad, y, { size: 26, color: T.mute }); text(c, val, pad + 190, y, { size: 28, weight: 600, color: TONE[tone || ''] || T.text, max: w - pad * 2 - 190 }); });
  eyebrow(c, 'Zone events', pad, 566);
  v.events.slice(0, 4).forEach((e, i) => { const y = 616 + i * 52; c.fillStyle = e.to === 'occupied' ? T.bad : e.to === 'unknown' ? T.warn : T.ok; c.beginPath(); c.arc(pad + 10, y - 9, 8, 0, 7); c.fill();
    text(c, words(e.sector) + ' · ' + (e.to === 'occupied' ? 'obstacle in the zone' : e.to === 'unknown' ? 'not observed' : 'clear') + (e.clearance_m != null ? ' · ' + e.clearance_m.toFixed(2) + ' m' : ''), pad + 36, y, { size: 26, max: w - pad * 2 - 40 }); });
  if (!v.events.length) text(c, 'None yet', pad, 616, { size: 26, color: T.mute });
}

// The card that floats beside what was pointed at, like the simulator's.
export function drawFound(c, w, h, m, ui) {
  c.clearRect(0, 0, w, h); const k = m.card, hits = [], pad = 30; if (!k) return hits; const sure = k.sure === 'yes', tone = sure ? T.accent : T.warn;
  rr(c, 3, 3, w - 6, h - 6, 34); const bg = c.createLinearGradient(0, 0, 0, h); bg.addColorStop(0, 'rgba(14,24,34,0.95)'); bg.addColorStop(1, 'rgba(5,9,14,0.93)'); c.fillStyle = bg; c.fill(); c.strokeStyle = tone; c.globalAlpha = 0.55; c.lineWidth = 2.5; c.stroke(); c.globalAlpha = 1; rr(c, pad, 3, w * 0.3, 6, 3); c.fillStyle = tone; c.fill();
  eyebrow(c, 'AI vision', pad, 54, { size: 20 }); chip(c, sure ? 'IDENTIFIED' : k.sure === 'partly' ? 'PROBABLY' : 'NOT SURE', w - pad - 62, 26, tone, { align: 'right', size: 20 });
  hits.push({ id: 'deselect', x: w - 74, y: 14, w: 60, h: 60 }); c.strokeStyle = ui && ui.hover === 'deselect' ? '#fff' : T.mute; c.lineWidth = 4; c.beginPath(); c.moveTo(w - 54, 34); c.lineTo(w - 34, 54); c.moveTo(w - 34, 34); c.lineTo(w - 54, 54); c.stroke();
  text(c, k.name.charAt(0).toUpperCase() + k.name.slice(1), pad, 110, { size: 42, weight: 700, max: w - pad * 2 }); let y = 154; if (k.seen) { paragraph(c, k.seen, pad, y, w - pad * 2, { size: 22, color: T.mute, maxLines: 2 }); y += 66; }
  paragraph(c, k.text || (k.stage === 'web' ? 'Looking it up' : k.note || ''), pad, y + 8, w - pad * 2, { size: 26, maxLines: 5 }); if (k.sources && k.sources.length) text(c, 'Web: ' + k.sources.join(', '), pad, h - 112, { size: 17, color: T.dim, max: w - pad * 2 });
  const bw = (w - pad * 2 - 24) / 3; [['again', 'Say again'], ['more', 'What for?'], ['snapshot', 'Photo']].forEach(([id, l], i) => button(c, hits, ui, id, l, pad + i * (bw + 12), h - 98, bw, 74, undefined, { size: 24 })); return hits;
}

// The companion: what it is doing, what was pointed at, what it said. Without a connection: the guidance as before.
export function drawMate(c, w, h, v, m) {
  if (!m.ready) return drawLog(c, w, h, v);
  frame(c, w, h); const pad = 44, k = m.card; eyebrow(c, 'Assistant', pad, 70); chip(c, m.listening ? 'LISTENING' : m.state === 'idle' ? 'READY' : m.state.toUpperCase(), w - pad, 40, m.listening ? T.ok : m.state === 'idle' ? T.mute : T.accent, { align: 'right' });
  c.fillStyle = T.accent; c.fillRect(pad, 106, 5, 84); paragraph(c, v.next[0], pad + 24, 138, w - pad * 2 - 24, { size: 30, weight: 600, maxLines: 2 });
  if (k) { eyebrow(c, k.sure === 'yes' ? 'Identified' : k.sure === 'partly' ? 'Probably' : 'Not sure', pad, 254); text(c, k.name, pad, 306, { size: 42, weight: 700, max: w - pad * 2 }); let y = 352; if (k.seen) { paragraph(c, k.seen, pad, y, w - pad * 2, { size: 25, color: T.mute, maxLines: 2 }); y += 84; } paragraph(c, k.text || (k.stage === 'web' ? 'Looking it up' : k.note || ''), pad, y, w - pad * 2, { size: 27, maxLines: 7 }); if (k.sources && k.sources.length) text(c, 'Web: ' + k.sources.join(', '), pad, h - 100, { size: 20, color: T.dim, max: w - pad * 2 }); }
  else { eyebrow(c, 'Ask me', pad, 254); ['Point at something and pull the trigger', 'Hold the left grip and talk', 'Say: what is this, what do I do, stop'].forEach((t, i) => text(c, t, pad, 310 + i * 52, { size: 28, max: w - pad * 2 })); }
  text(c, 'AI can be wrong · it cannot drive the robot', pad, h - 50, { size: 22, color: T.mute, max: w - pad * 2 });
}

// Far right, where the simulator has the assistant. The AI assistant is not connected to the physical robot.
export function drawLog(c, w, h, v) {
  frame(c, w, h); const pad = 44; eyebrow(c, 'Guidance', pad, 70); chip(c, 'ADVISORY', w - pad, 40, T.mute, { align: 'right' });
  c.fillStyle = T.accent; c.fillRect(pad, 106, 5, 84); paragraph(c, v.next[0], pad + 24, 138, w - pad * 2 - 24, { size: 30, weight: 600, maxLines: 2 });
  eyebrow(c, 'Status log', pad, 254); let y = 300;
  for (const e of v.log) {
    const rows = lines(c, e.text, w - pad * 2 - 120, 24).slice(0, 2); if (y + rows.length * 32 > h - 110) break;
    text(c, e.age, pad, y, { size: 20, mono: true, color: T.dim }); rows.forEach((l, i) => text(c, l, pad + 120, y + i * 32, { size: 24, color: e.kind === 'zone' ? T.warn : T.text })); y += rows.length * 32 + 12;
  }
  text(c, 'The AI assistant works with the simulated robot only', pad, h - 50, { size: 24, color: T.mute, max: w - pad * 2 });
}

export function drawMenu(c, w, h, v, ui, deck) {
  frame(c, w, h, T.accent); const hits = [], pad = 54, hw = (w - pad * 2 - 16) / 2;
  text(c, 'Menu', pad, 92, { size: 44, weight: 700 }); button(c, hits, ui, 'menu', 'Close', w - pad - 190, 40, 190, 74, undefined, { size: 28 });
  eyebrow(c, 'Robot', pad, 162);
  button(c, hits, ui, 'real', 'Real robot', pad, 182, hw, 122, undefined, { sub: 'Physical', on: true, size: 30 }); button(c, hits, ui, 'switch', 'Simulated robot', pad + hw + 16, 182, hw, 122, undefined, { sub: 'Digital twin', size: 30 });
  eyebrow(c, 'Camera view', pad, 364);
  button(c, hits, ui, 'main:0', 'Front view', pad, 384, hw, 112, undefined, { sub: 'Main screen', on: deck.main === 0, size: 30 }); button(c, hits, ui, 'main:1', 'Rear view', pad + hw + 16, 384, hw, 112, undefined, { sub: 'Main screen', on: deck.main === 1, size: 30 });
  const row = (label, y, items) => { const bw = (w - pad * 2 - 16 * (items.length - 1)) / items.length; eyebrow(c, label, pad, y); items.forEach(([id, name, o], i) => button(c, hits, ui, id, name, pad + i * (bw + 16), y + 20, bw, 92, o && o.kind, { size: 27, on: o && o.on, disabled: o && o.disabled })); };
  row('Monitor', 556, [['src:ptz', 'Visual', { on: deck.source === 'ptz' }], ['src:thermal', 'Thermal', { on: deck.source === 'thermal' }], ['src:other', deck.main === 0 ? 'Rear' : 'Front', { on: deck.source === 'rear' || deck.source === 'front' }], ['src:drive', 'Drive', { on: deck.source === 'drive' }]]);
  row('Control', 708, [['take', v.control.you ? 'Release control' : 'Take control', { disabled: v.control.held && !v.control.you }], ['halt', 'Stop robot', { kind: 'danger' }], ['beeps', deck.beeps ? 'Beeps on' : 'Beeps off', { on: deck.beeps }], ['help', 'Show controls']]);
  eyebrow(c, 'Panels · point and hold the right grip to move one', pad, 860);
  const names = [['map', 'Map'], ['mission', 'Control'], ['monitor', 'Monitor'], ['context', 'Status'], ['assistant', 'Log'], ['reset', 'Reset layout']], pw = (w - pad * 2 - 60) / 6;
  names.forEach(([id, name], i) => button(c, hits, ui, id === 'reset' ? 'reset' : 'panel:' + id, name, pad + i * (pw + 12), 880, pw, 84, undefined, { size: 23, on: id !== 'reset' && deck.isOpen(id) }));
  row('Headset', 1008, [['recentre', 'Recentre view'], ['switch', 'Simulated robot', { kind: 'primary' }], ['exit', 'Exit headset view', { kind: 'danger' }]]);
  return hits;
}

// The line in front of the eyes: what to do now (with the button that does it), or what is in the way.
export function drawCaption(c, w, h, str, tone = 'info', key = '') {
  c.clearRect(0, 0, w, h); if (!str) return false;
  const gap = key ? 108 : 78; let size = 38; kit.font(c, size, 650); while (size > 26 && c.measureText(str).width > w - gap - 60) kit.font(c, --size, 650);      // long lines get smaller, never cut off
  const tw = Math.min(w - 8, c.measureText(str).width + gap + 46), x = (w - tw) / 2, y = (h - 88) / 2, col = { bad: T.bad, warn: T.warn }[tone] || T.accent;
  rr(c, x, y, tw, 88, 24); c.fillStyle = tone === 'bad' ? 'rgba(120,16,24,0.94)' : 'rgba(5,9,13,0.9)'; c.fill(); c.strokeStyle = col; c.lineWidth = 3; c.stroke();
  c.fillStyle = col; c.beginPath(); c.arc(x + (key ? 54 : 44), h / 2, key ? 30 : 12, 0, 7); c.fill();
  if (key) text(c, key, x + 54, h / 2 + 2, { size: 36, weight: 800, color: T.ink, align: 'center', base: 'middle' });
  text(c, str, x + gap, h / 2 + 2, { size, weight: 650, base: 'middle', max: tw - gap - 24 }); return true;
}

// The drive view: the floor around the robot from above, nose up, with the robot drawn in it. The floor itself is painted
// underneath from the two cameras (realxr.js); where they cannot see, only the sensors' points and the stop zone show.
export const DRIVE = { top: 2.7, span: 4.4 };
export function drawDrive(c, w, h, v, guide) {
  const gs = v.guide, k = h / DRIVE.span, X = (y) => w / 2 - y * k, Y = (x) => (DRIVE.top - x) * k, rgb = (t, a) => `rgba(${guide.TONE[t].join()},${a})`;
  if (!gs) { c.fillStyle = 'rgba(5,9,13,0.92)'; rr(c, 6, 6, w - 12, h - 12, 20); c.fill(); text(c, !v.live ? 'No data from the robot' : v.zone && v.zone.paused ? 'Docking' : 'The drive view appears when the robot stands', w / 2, h / 2, { size: 36, weight: 650, color: T.mute, align: 'center', base: 'middle', max: w - 120 }); return; }
  const f = gs.foot, box = (x0, y0, x1, y1) => [X(y1), Y(x1), (y1 - y0) * k, (x1 - x0) * k], z = v.zone;
  const areas = { front: [f.hl, -f.hw, f.hl + f.ahead, f.hw], rear: [-f.hl - f.ahead, -f.hw, -f.hl, f.hw], left: [-f.hl, f.hw, f.hl, f.hw + f.side], right: [-f.hl, -f.hw - f.side, f.hl, -f.hw], front_left: [f.hl, f.hw, f.hl + f.ahead, f.hw + f.side], front_right: [f.hl, -f.hw - f.side, f.hl + f.ahead, -f.hw], rear_left: [-f.hl - f.ahead, f.hw, -f.hl, f.hw + f.side], rear_right: [-f.hl - f.ahead, -f.hw - f.side, -f.hl, -f.hw] };
  for (const [name, a] of Object.entries(areas)) { c.fillStyle = z.occupied.includes(name) ? rgb('bad', 0.5) : z.unknown.includes(name) ? rgb('unknown', 0.35) : rgb('ok', 0.1); c.fillRect(...box(...a)); }
  c.strokeStyle = rgb('bad', 0.7); c.lineWidth = 3; c.setLineDash([12, 9]); c.strokeRect(...box(-f.hl - f.ahead, -f.hw - f.side, f.hl + f.ahead, f.hw + f.side)); c.setLineDash([]);
  for (const p of [gs.front, gs.rear]) {
    if (!p.active) continue;
    c.beginPath(); p.left.forEach(([x, y], i) => (i ? c.lineTo(X(y), Y(x)) : c.moveTo(X(y), Y(x)))); [...p.right].reverse().forEach(([x, y]) => c.lineTo(X(y), Y(x))); c.closePath(); c.fillStyle = rgb(p.tone, 0.28); c.fill();
    c.strokeStyle = rgb(p.tone, 1); c.lineWidth = 6; for (const e of [p.left, p.right]) { c.beginPath(); e.forEach(([x, y], i) => (i ? c.lineTo(X(y), Y(x)) : c.moveTo(X(y), Y(x)))); c.stroke(); }
    if (p.bar) { c.strokeStyle = rgb(p.bar.tone, 1); c.lineWidth = 9; c.beginPath(); c.moveTo(X(p.bar.a[1]), Y(p.bar.a[0])); c.lineTo(X(p.bar.b[1]), Y(p.bar.b[0])); c.stroke(); }
  }
  c.fillStyle = '#ffd166'; for (const [x, y] of gs.points) c.fillRect(X(y) - 4, Y(x) - 4, 8, 8);
  if (gs.way === 'turn') { c.strokeStyle = rgb(gs.free != null && gs.free < 0.1 ? 'bad' : gs.free != null && gs.free < 0.3 ? 'warn' : 'ok', 0.9); c.lineWidth = 5; c.beginPath(); c.arc(X(0), Y(0), Math.hypot(f.hl, f.hw) * k, 0, 7); c.stroke(); }
  // the robot: body, head, eyes
  const [bx, by, bw, bh] = box(-f.hl, -f.hw, f.hl, f.hw); rr(c, bx, by, bw, bh, 26); c.fillStyle = 'rgba(224,232,240,0.95)'; c.fill(); c.strokeStyle = '#0b1218'; c.lineWidth = 4; c.stroke();
  c.fillStyle = '#0b1218'; c.beginPath(); c.moveTo(X(0), by + 12); c.lineTo(X(0.17), by + 52); c.lineTo(X(-0.17), by + 52); c.closePath(); c.fill(); c.fillStyle = T.accent; c.fillRect(bx + 14, by + bh - 20, bw - 28, 6);
  // which ways are free
  const arrow = (x, y, rot, free) => { c.save(); c.translate(x, y); c.rotate(rot); c.fillStyle = free ? rgb('ok', 1) : rgb('unknown', 0.55); c.beginPath(); c.moveTo(0, -26); c.lineTo(28, 16); c.lineTo(-28, 16); c.closePath(); c.fill(); if (!free) { c.strokeStyle = rgb('bad', 1); c.lineWidth = 7; c.beginPath(); c.moveTo(-26, 18); c.lineTo(26, -24); c.stroke(); } c.restore(); };
  const ax = X(-2.75), ay = Y(0.2); arrow(ax, ay - 92, 0, gs.ways.forward); arrow(ax, ay + 92, Math.PI, gs.ways.back); arrow(ax - 92, ay, -Math.PI / 2, gs.ways.turn); arrow(ax + 92, ay, Math.PI / 2, gs.ways.turn);
  text(c, 'You can go', ax, ay - 150, { size: 24, weight: 650, align: 'center', color: T.mute });
  // how fast, and how far until something
  text(c, v.odom ? Math.abs(v.odom.vx).toFixed(2) : '—', X(2.75), Y(-0.65), { size: 72, weight: 800, mono: true, align: 'center', base: 'middle' }); text(c, 'm/s', X(2.75), Y(-0.98), { size: 26, color: T.mute, align: 'center' });
  if (gs.free != null && gs.way !== 'still') text(c, gs.free.toFixed(1) + ' m free', X(2.75), Y(-1.4), { size: 44, weight: 750, align: 'center', color: gs.free < 0.7 ? '#ff7079' : gs.free < 1.2 ? T.warn : T.text });
}

export function drawWelcome(c, w, h) {
  frame(c, w, h, T.accent); const pad = 70;
  eyebrow(c, 'Tatweer Live Ops · physical robot', pad, 96, { color: '#ffc58a' }); text(c, 'You are driving the real robot', pad, 172, { size: 54, weight: 700, max: w - pad * 2 });
  const rows = [['LOOK', 'The front camera is ahead. Rear view is in the menu.'], ['LEFT STICK', 'Drive the robot. Press the stick in to stop it at once.'], ['TRIGGER', 'Point at a button and pull to press it.'],
    ['A BUTTON', 'Does the next step. The line in front of you says which.'], ['B BUTTON', 'Stop the robot at once.'], ['RIGHT GRIP', 'Hold on a panel to move it. Y button puts all back in line.']];
  rows.forEach(([key, what], i) => { const y = 218 + i * 74; rr(c, pad, y, 290, 58, 12); c.fillStyle = T.raised; c.fill(); c.strokeStyle = T.line; c.lineWidth = 3; c.stroke();
    text(c, key, pad + 145, y + 31, { size: 25, weight: 750, align: 'center', base: 'middle', spacing: 2 }); text(c, what, pad + 326, y + 31, { size: 30, base: 'middle', max: w - pad * 2 - 330 }); });
  text(c, 'Pull the trigger to begin', w / 2, h - 38, { size: 30, weight: 650, color: T.accent, align: 'center' });
}
