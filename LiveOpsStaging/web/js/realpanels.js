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
  text(c, v.next[0], pad, 128, { size: 34, weight: 700, color: TONE[v.next[1]] || T.text, max: RW });
  const half = (RW - 14) / 2, can = (v.canDrive || v.canCmd) && v.linkUp && (v.control.you || !v.control.held);
  button(c, hits, ui, 'take', v.control.you ? 'Release control' : v.control.held ? 'Another screen has control' : 'Take control', pad, 156, half, 84, v.control.you ? undefined : 'primary', { size: 28, disabled: !can });
  button(c, hits, ui, 'enable', v.armed ? 'Drive enabled' : 'Enable drive (A)', pad + half + 14, 156, half, 84, v.armed ? undefined : 'primary', { size: 28, on: v.armed, disabled: !v.control.you || !v.canDrive || v.armed });
  const cols = 4, cw = (RW - 12 * (cols - 1)) / cols;
  v.commands.forEach((name, i) => button(c, hits, ui, 'cmd:' + name, v.confirm === name ? 'Press again' : SHORT[name] || LABEL[name] || name, pad + (i % cols) * (cw + 12), 262 + Math.floor(i / cols) * 102, cw, 90, v.confirm === name ? 'warn' : undefined, { size: 24, disabled: !v.control.you || !v.canCmd }));
  eyebrow(c, 'Speed', pad, 752); button(c, hits, ui, 'speed:-1', '−', pad + 130, 700, 120, 84, undefined, { size: 40 }); button(c, hits, ui, 'speed:1', '+', pad + 470, 700, 120, 84, undefined, { size: 40 });
  text(c, v.speed.toFixed(2) + ' m/s', pad + 360, 742, { size: 36, weight: 700, mono: true, align: 'center', base: 'middle' });
  text(c, v.speeds || 'max ' + v.cap.toFixed(2), w - pad, 742, { size: 22, color: T.mute, align: 'right', base: 'middle', max: RW - 600 });
  return hits;
}

// The frame and labels over the centre picture.
export function drawMonitor(c, w, h, v, source, why, kitFont = kit.font) {
  c.clearRect(0, 0, w, h); const thermal = source === 'thermal';
  rr(c, 3, 3, w - 6, h - 6, 22); c.strokeStyle = thermal ? T.warn : T.line; c.lineWidth = 6; c.stroke();
  const pill = (label, x, y, align) => { kitFont(c, 24, 700); const tw = c.measureText(label).width + label.length + 36; rr(c, align === 'right' ? x - tw : x, y, tw, 46, 10); c.fillStyle = 'rgba(5,9,13,0.78)'; c.fill(); text(c, label, align === 'right' ? x - 18 : x + 18, y + 24, { size: 24, weight: 700, base: 'middle', align, spacing: 1 }); };
  const other = source === 'rear' || source === 'front', cam = v.cams[source === 'front' ? 0 : source === 'rear' ? 1 : 2];
  pill(source === 'rear' ? 'REAR CAMERA' : source === 'front' ? 'FRONT CAMERA' : thermal ? 'THERMAL CAMERA' : 'INSPECTION CAMERA', 24, 22);
  if (!other && !cam.has) { text(c, why, w / 2, h / 2, { size: 36, weight: 650, color: T.mute, align: 'center', base: 'middle', max: w - 120 }); return; }
  if (!other && v.ptz.zoom != null) pill(v.ptz.zoom.toFixed(1) + '×', w - 24, 22, 'right');
  pill(!cam.has ? 'no picture' : cam.stale ? 'FROZEN · ' + cam.age.toFixed(1) + ' s old' : other ? cam.age.toFixed(2) + ' s old' : !v.ptz.control ? 'View only · ' + cam.age.toFixed(2) + ' s old'
    : !v.control.you ? 'Take control to aim it' : 'Follows your raised right hand · right stick zooms', 24, h - 68);
}

export function drawBar(c, w, h, v, ui, source) {
  c.clearRect(0, 0, w, h); const hits = [], gap = 14, sw = 250, bw = (w - sw - gap * 4) / 4, x = (i) => sw + gap + i * (bw + gap);
  button(c, hits, ui, 'halt', 'STOP', 0, 4, sw, h - 8, 'danger', { size: 40 });
  button(c, hits, ui, 'take', v.control.you ? 'Manual' : v.control.held ? 'In use' : 'Watching', x(0), 4, bw, h - 8, undefined, { sub: 'Control', on: v.control.you, size: 32, disabled: v.control.held && !v.control.you });
  button(c, hits, ui, 'source', { ptz: 'Visual', thermal: 'Thermal', rear: 'Rear', front: 'Front' }[source], x(1), 4, bw, h - 8, undefined, { sub: 'Monitor', on: source !== 'ptz', size: 32 });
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
  frame(c, w, h, T.accent); const hits = [], pad = 54, hw = (w - pad * 2 - 16) / 2, bw = (w - pad * 2 - 32) / 3;
  text(c, 'Menu', pad, 92, { size: 44, weight: 700 }); button(c, hits, ui, 'menu', 'Close', w - pad - 190, 40, 190, 74, undefined, { size: 28 });
  eyebrow(c, 'Robot', pad, 162);
  button(c, hits, ui, 'real', 'Real robot', pad, 182, hw, 122, undefined, { sub: 'Physical', on: true, size: 30 }); button(c, hits, ui, 'switch', 'Simulated robot', pad + hw + 16, 182, hw, 122, undefined, { sub: 'Digital twin', size: 30 });
  eyebrow(c, 'Camera view', pad, 364);
  button(c, hits, ui, 'main:0', 'Front view', pad, 384, hw, 112, undefined, { sub: 'Main screen', on: deck.main === 0, size: 30 }); button(c, hits, ui, 'main:1', 'Rear view', pad + hw + 16, 384, hw, 112, undefined, { sub: 'Main screen', on: deck.main === 1, size: 30 });
  const row = (label, y, items) => { eyebrow(c, label, pad, y); items.forEach(([id, name, o], i) => button(c, hits, ui, id, name, pad + i * (bw + 16), y + 20, bw, 92, o && o.kind, { size: 27, on: o && o.on, disabled: o && o.disabled })); };
  row('Monitor', 556, [['src:ptz', 'Visual', { on: deck.source === 'ptz' }], ['src:thermal', 'Thermal', { on: deck.source === 'thermal' }], ['src:other', deck.main === 0 ? 'Rear' : 'Front', { on: deck.source === 'rear' || deck.source === 'front' }]]);
  row('Control', 708, [['take', v.control.you ? 'Release control' : 'Take control', { disabled: v.control.held && !v.control.you }], ['halt', 'Stop robot', { kind: 'danger' }], ['help', 'Show controls']]);
  eyebrow(c, 'Panels · point and hold the right grip to move one', pad, 860);
  const names = [['map', 'Map'], ['mission', 'Control'], ['monitor', 'Monitor'], ['context', 'Status'], ['assistant', 'Log'], ['reset', 'Reset layout']], pw = (w - pad * 2 - 60) / 6;
  names.forEach(([id, name], i) => button(c, hits, ui, id === 'reset' ? 'reset' : 'panel:' + id, name, pad + i * (pw + 12), 880, pw, 84, undefined, { size: 23, on: id !== 'reset' && deck.isOpen(id) }));
  row('Headset', 1008, [['recentre', 'Recentre view'], ['switch', 'Simulated robot', { kind: 'primary' }], ['exit', 'Exit headset view', { kind: 'danger' }]]);
  return hits;
}

export function drawCaption(c, w, h, str) {
  c.clearRect(0, 0, w, h); if (!str) return false;
  kit.font(c, 34, 600); const tw = Math.min(w - 8, c.measureText(str).width + 124), x = (w - tw) / 2;
  rr(c, x, (h - 80) / 2, tw, 80, 24); c.fillStyle = 'rgba(5,9,13,0.88)'; c.fill(); c.fillStyle = T.accent; c.beginPath(); c.arc(x + 44, h / 2, 12, 0, 7); c.fill();
  text(c, str, x + 78, h / 2 + 2, { size: 34, weight: 600, base: 'middle', max: w - 150 }); return true;
}

export function drawWelcome(c, w, h) {
  frame(c, w, h, T.accent); const pad = 70;
  eyebrow(c, 'Tatweer Live Ops · physical robot', pad, 96, { color: '#ffc58a' }); text(c, 'You are driving the real robot', pad, 172, { size: 54, weight: 700, max: w - pad * 2 });
  const rows = [['LOOK', 'The front camera is ahead. Rear view is in the menu.'], ['LEFT STICK', 'Drive the robot. Press the stick in to stop it at once.'], ['TRIGGER', 'Point at a button and pull to press it.'],
    ['A BUTTON', 'Enable drive: control taken, stick centred.'], ['B BUTTON', 'Stop the robot at once.'], ['RIGHT GRIP', 'Hold on a panel to move it. Y button puts all back in line.']];
  rows.forEach(([key, what], i) => { const y = 218 + i * 74; rr(c, pad, y, 290, 58, 12); c.fillStyle = T.raised; c.fill(); c.strokeStyle = T.line; c.lineWidth = 3; c.stroke();
    text(c, key, pad + 145, y + 31, { size: 25, weight: 750, align: 'center', base: 'middle', spacing: 2 }); text(c, what, pad + 326, y + 31, { size: 30, base: 'middle', max: w - pad * 2 - 330 }); });
  text(c, 'Pull the trigger to begin', w / 2, h - 38, { size: 30, weight: 650, color: T.accent, align: 'center' });
}
