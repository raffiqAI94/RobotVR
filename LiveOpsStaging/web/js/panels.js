// Canvas panels for the headset cockpit. Each function paints one panel and returns its buttons as
// rectangles in canvas pixels: [{ id, x, y, w, h }]. Sizes are written for 2 px per millimetre-ish textures.
import { orderStep, health, HEALTH_TEXT } from './net.js';
import { drawMap } from './map.js';

export const T = {
  panel: 'rgba(9,13,18,0.93)', raised: '#151d27', line: '#243140', text: '#e9eef4', mute: '#93a1b1', dim: '#5d6b7b',
  accent: '#1cabe6', ok: '#34c77b', warn: '#f5a623', bad: '#f0454f', ink: '#04121a',
  font: '"SF Pro Text","Inter","Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif',
  mono: '"SF Mono","JetBrains Mono",Menlo,Consolas,"Roboto Mono",monospace',
};
const STEP = [T.dim, T.accent, T.accent, T.ok, T.bad, T.ok, T.warn];
const STEP_TEXT = ['', 'EN ROUTE', 'SCANNING', '', 'CRITICAL', 'RESOLVED', 'ATTENTION'];
const STATUS = [['NORMAL', T.ok], ['OUT OF BAND', T.warn], ['CRITICAL', T.bad]];
const ALERT_STEPS = ['ACTIVE', 'ACKNOWLEDGED', 'DISPATCHED', 'ON SCENE', 'RESOLVED'];
const ALERT_LABELS = ['Detected', 'Acknowledged', 'Dispatched', 'On scene', 'Resolved'];
const ORDER_LABELS = ['Reported', 'Diagnosed', 'In service', 'Verify', 'Closed'];
const SECTORS = [[/adnoc|refin|oil|gas/i, 'ENERGY'], [/civil|fire|defen/i, 'EMERGENCY RESPONSE'], [/police|traffic|secur/i, 'PUBLIC SAFETY']];

// ---------------------------------------------------------------- primitives

function font(c, size, weight = 500, mono = false) { c.font = `${weight} ${size}px ${mono ? T.mono : T.font}`; }
function rr(c, x, y, w, h, r) {
  r = Math.min(r, w / 2, h / 2);
  c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
}
function fit(c, str, max) {
  if (max == null || c.measureText(str).width <= max) return str;
  let s = str; while (s.length > 1 && c.measureText(s + '…').width > max) s = s.slice(0, -1);
  return s.trimEnd() + '…';
}
// Text on its baseline. Returns the width drawn.
function text(c, str, x, y, o = {}) {
  font(c, o.size || 28, o.weight || 500, o.mono);
  c.fillStyle = o.color || T.text; c.textAlign = o.align || 'left'; c.textBaseline = o.base || 'alphabetic';
  if (o.spacing !== undefined && 'letterSpacing' in c) c.letterSpacing = o.spacing + 'px';
  const s = fit(c, String(str == null ? '' : str), o.max); c.fillText(s, x, y);
  const w = c.measureText(s).width; if ('letterSpacing' in c) c.letterSpacing = '0px';
  return w;
}
const eyebrow = (c, str, x, y, o = {}) => text(c, String(str).toUpperCase(), x, y, { size: 22, weight: 700, color: T.mute, spacing: 2.6, ...o });
function lines(c, str, max, size, weight = 500) {
  font(c, size, weight); const out = []; let line = '';
  for (const word of String(str || '').split(/\s+/)) { const tryLine = line ? line + ' ' + word : word; if (c.measureText(tryLine).width > max && line) { out.push(line); line = word; } else line = tryLine; }
  if (line) out.push(line); return out;
}
function paragraph(c, str, x, y, max, o = {}) {
  const size = o.size || 28, gap = o.gap || Math.round(size * 1.38), all = lines(c, str, max, size, o.weight), shown = all.slice(0, o.maxLines || 4);
  shown.forEach((l, i) => text(c, i === shown.length - 1 && all.length > shown.length ? l + '…' : l, x, y + i * gap, { ...o, max }));
  return y + shown.length * gap;
}
function chip(c, label, x, y, color, o = {}) {
  const size = o.size || 22; font(c, size, 700); if ('letterSpacing' in c) c.letterSpacing = '1.6px';
  const w = c.measureText(label).width + 28, h = size + 20, left = o.align === 'right' ? x - w : x;
  if ('letterSpacing' in c) c.letterSpacing = '0px';
  rr(c, left, y, w, h, 9); c.fillStyle = o.solid ? color : color + '2e'; c.fill();
  text(c, label, left + 14, y + h / 2 + 1, { size, weight: 700, color: o.solid ? T.ink : color, base: 'middle', spacing: 1.6 });
  return w;
}
function frame(c, w, h, tone) {
  c.clearRect(0, 0, w, h);
  rr(c, 2, 2, w - 4, h - 4, 30); c.fillStyle = T.panel; c.fill(); c.strokeStyle = tone || T.line; c.lineWidth = tone ? 5 : 3; c.stroke();
}
// A button: `kind` is 'primary' | 'danger' | 'warn' | undefined. `ui.hover` / `ui.pressed` are ids.
function button(c, hits, ui, id, label, x, y, w, h, kind, o = {}) {
  const hover = ui && ui.hover === id, pressed = ui && ui.pressed === id, off = o.disabled;
  const base = kind === 'primary' ? T.accent : kind === 'danger' ? T.bad : kind === 'warn' ? T.warn : o.on ? '#1d3a4c' : T.raised;
  rr(c, x, y, w, h, 16); c.fillStyle = base; c.globalAlpha = off ? 0.35 : 1; c.fill();
  if (hover && !off) { c.globalAlpha = 1; c.strokeStyle = '#ffffff'; c.lineWidth = 5; c.stroke(); } else if (!kind) { c.strokeStyle = o.on ? T.accent : T.line; c.lineWidth = 3; c.stroke(); }
  if (pressed) { c.fillStyle = 'rgba(255,255,255,0.22)'; c.fill(); }
  const dark = kind === 'primary' || kind === 'warn', color = kind === 'danger' ? '#fff' : dark ? T.ink : T.text;
  if (o.sub) { text(c, o.sub.toUpperCase(), x + w / 2, y + h / 2 - 16, { size: 21, weight: 700, color: dark ? 'rgba(4,18,26,0.7)' : T.mute, align: 'center', spacing: 2, max: w - 20 }); text(c, label, x + w / 2, y + h / 2 + 24, { size: o.size || 30, weight: 700, color, align: 'center', max: w - 24 }); }
  else text(c, label, x + w / 2, y + h / 2 + 2, { size: o.size || 32, weight: 700, color, align: 'center', base: 'middle', max: w - 24 });
  c.globalAlpha = 1;
  if (!off) hits.push({ id, x, y, w, h });
}
function stepper(c, labels, at, x, y, w, doneAll, nowColor) {
  const n = labels.length, gap = 10, cw = (w - gap * (n - 1)) / n;
  labels.forEach((l, i) => {
    const done = i < at || doneAll, now = i === at && !doneAll, cx = x + i * (cw + gap);
    rr(c, cx, y, cw, 8, 4); c.fillStyle = done ? T.ok : now ? nowColor : T.raised; c.fill();
    text(c, l, cx, y + 38, { size: 20, weight: 650, color: now ? T.text : done ? T.mute : T.dim, max: cw });
  });
}
export const insightOf = (S, id) => (S.insights && S.insights.assets ? S.insights.assets.find((a) => a.id === id) : null);
const RISK = { low: T.ok, medium: T.warn, high: '#ff8a3d', critical: T.bad };
const minutes = (s) => (s < 90 ? Math.round(s) + ' s' : '~' + Math.round(s / 60) + ' min');
// "Rising 0.42 °C/min · leaves its band in ~7 min" — only what the forecast supports
export function insightLine(i) {
  if (!i) return '';
  const rate = i.trend === 'stable' ? 'Stable' : (i.trend === 'rising' ? 'Rising ' : 'Falling ') + Math.abs(i.rate).toFixed(i.rate && Math.abs(i.rate) < 1 ? 2 : 1) + ' ' + (i.unit || '') + '/' + (i.per || 'min');
  const f = i.forecast && i.forecast.seconds > 0 ? ' · leaves its band in ' + minutes(i.forecast.seconds) : '';
  return rate + f;
}
function healthBar(c, x, y, w, h, health, risk) {
  rr(c, x, y, w, h, h / 2); c.fillStyle = T.raised; c.fill();
  rr(c, x, y, Math.max(h, w * Math.max(0, Math.min(100, health)) / 100), h, h / 2); c.fillStyle = RISK[risk] || T.ok; c.fill();
}
const span = (seconds) => { const s = Math.max(0, Math.round(seconds || 0)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
const live = (S) => S.connected && S.robot && !!S.state;

// The same drawing pieces for the physical robot's panels (realpanels.js), so both cockpits look alike.
export const kit = { font: (...a) => font(...a), rr: (...a) => rr(...a), text: (...a) => text(...a), eyebrow: (...a) => eyebrow(...a), lines: (...a) => lines(...a), paragraph: (...a) => paragraph(...a), chip: (...a) => chip(...a), frame: (...a) => frame(...a), button: (...a) => button(...a) };

// ---------------------------------------------------------------- status bar (top of the cockpit)

export function drawStatus(c, w, h, S, now) {
  c.clearRect(0, 0, w, h);
  const st = S.state, a = st && st.alert && st.alert.active ? st.alert : null, urgent = a && (a.state === 'ACTIVE' || a.state === 'ACKNOWLEDGED');
  rr(c, 2, 2, w - 4, h - 4, 24);
  c.fillStyle = urgent ? (a.state === 'ACTIVE' ? 'rgba(214,48,60,0.95)' : 'rgba(220,146,20,0.95)') : 'rgba(7,10,14,0.86)'; c.fill();
  const mid = h / 2 + 2, pad = 34, link = health();
  if (link !== 'ok') {
    rr(c, 2, 2, w - 4, h - 4, 24); c.fillStyle = 'rgba(60,66,76,0.96)'; c.fill();
    c.fillStyle = T.warn; c.beginPath(); c.arc(pad + 12, mid, 12, 0, 7); c.fill();
    text(c, HEALTH_TEXT[link], pad + 40, mid - (link === 'robot' ? 0 : 18), { size: 34, weight: 750, base: 'middle', max: w - pad * 2 - 50 });
    if (link !== 'robot') text(c, 'The robot holds its position when it loses the operator. Nothing to do here.', pad + 40, mid + 26, { size: 24, color: T.mute, base: 'middle', max: w - pad * 2 - 50 });
    return;
  }
  if (st && st.paused && !urgent) {
    rr(c, 2, 2, w - 4, h - 4, 24); c.fillStyle = 'rgba(214,48,60,0.95)'; c.fill();
    text(c, 'ROBOT STOPPED', pad, mid, { size: 38, weight: 800, color: '#fff', base: 'middle', spacing: 3 });
    text(c, 'Press Resume on the console, or say “resume”', w - pad, mid, { size: 28, weight: 600, color: '#fff', align: 'right', base: 'middle' });
    return;
  }
  if (urgent) {
    const dark = a.state !== 'ACTIVE', color = dark ? T.ink : '#fff';
    const hint = a.state === 'ACTIVE' ? 'Press A to acknowledge' : 'Press A to dispatch', hw = text(c, hint, w - pad, mid, { size: 30, weight: 750, color, align: 'right', base: 'middle' });
    text(c, a.severity + ' · ' + a.title, pad, mid - 20, { size: 34, weight: 750, color, base: 'middle', max: w - pad * 2 - hw - 30 });
    text(c, a.metric + ' ' + a.value + '  ·  limit ' + a.limit, pad, mid + 24, { size: 25, weight: 550, color, base: 'middle', max: w - pad * 2 - hw - 30 });
    return;
  }
  const on = live(S);
  c.fillStyle = on ? T.bad : T.dim; c.beginPath(); c.arc(pad + 10, mid, 10, 0, 7); c.fill();
  let x = pad + 32 + text(c, on ? 'LIVE' : 'OFFLINE', pad + 32, mid, { size: 28, weight: 800, base: 'middle', spacing: 2.5 }) + 26;
  x += text(c, S.site ? S.site.name : 'Connecting to the site', x, mid, { size: 28, weight: 650, color: T.accent, base: 'middle', max: 300 }) + 26;
  if (!st) return;
  x += chip(c, st.mode === 'MANUAL' ? 'MANUAL' : 'AUTOPILOT', x, mid - 21, st.mode === 'MANUAL' ? T.warn : T.accent, { solid: true, size: 21 }) + 24;
  const right = [Math.round(st.batt) + ' %', (S.latency != null ? Math.round(S.latency) : '—') + ' ms'], labels = ['BATTERY', 'DELAY'];
  let rx = w - pad;
  for (let i = right.length - 1; i >= 0; i--) {
    const vw = text(c, right[i], rx, mid + 15, { size: 28, weight: 650, mono: true, align: 'right', base: 'middle', color: i === 0 && st.batt < 25 ? T.bad : T.text });
    eyebrow(c, labels[i], rx, mid - 23, { size: 16, align: 'right', base: 'middle' }); rx -= Math.max(vw, 96) + 34;
  }
  text(c, st.reading ? st.target + ' · ' + st.reading + (st.verdict ? ' · ' + st.verdict : '') : st.status, x, mid, { size: 27, weight: 550, base: 'middle', max: rx - x - 10 });
}

// ---------------------------------------------------------------- mission (left of the monitor)

export function drawMission(c, w, h, S, ui) {
  frame(c, w, h); const hits = [], st = S.state, site = S.site, pad = 44;
  eyebrow(c, 'Mission', pad, 70);
  if (st) text(c, span(st.elapsed), w - pad, 70, { size: 28, mono: true, color: T.mute, align: 'right' });
  text(c, site ? site.mission : 'Waiting for the site', pad, 128, { size: 40, weight: 700, max: w - pad * 2 });
  rr(c, pad, 156, w - pad * 2, 12, 6); c.fillStyle = T.raised; c.fill();
  if (st && st.total) { rr(c, pad, 156, Math.max(12, (w - pad * 2) * st.done / st.total), 12, 6); c.fillStyle = T.accent; c.fill(); }
  if (st) { text(c, st.done + ' of ' + st.total + ' checkpoints', pad, 208, { size: 25, color: T.mute }); text(c, Math.round(st.dist) + ' m', w - pad, 208, { size: 25, color: T.mute, align: 'right' }); }
  const log = ui && ui.tab === 'log', top = 236, bottom = h - 150;
  if (log) {
    // the site log, newest first
    let y = top + 6;
    for (const e of S.events.slice(-9).reverse()) {
      const rows = lines(c, e.text, w - pad * 2 - 150, 24, 500).slice(0, 2); if (y + rows.length * 32 > bottom) break;
      text(c, new Date(e.ts).toLocaleTimeString('en-GB'), pad, y + 22, { size: 20, mono: true, color: T.dim });
      c.fillStyle = { ok: T.ok, warn: T.warn, alert: T.bad }[e.level] || T.accent; c.beginPath(); c.arc(pad + 126, y + 15, 7, 0, 7); c.fill();
      rows.forEach((l, i) => text(c, l, pad + 150, y + 22 + i * 32, { size: 24, weight: e.level === 'alert' ? 650 : 500, color: e.level === 'alert' ? '#ff8a91' : T.text }));
      y += rows.length * 32 + 16;
    }
    if (!S.events.length) text(c, 'Events from the site appear here', pad, top + 40, { size: 26, color: T.mute });
  } else {
    const rows = site ? site.checkpoints || [] : [], rowH = Math.min(78, (bottom - top) / Math.max(1, rows.length));
    rows.forEach((cp, i) => {
      const s = st && st.cps && st.cps[i] ? st.cps[i] : { s: 0, v: '' }, y = top + i * rowH, current = st && i === st.cp && st.phase !== 'COMPLETE' && st.phase !== 'STANDBY', id = 'asset:' + cp.id;
      if (current || (ui && ui.hover === id)) { rr(c, pad - 16, y + 3, w - pad * 2 + 32, rowH - 6, 14); c.fillStyle = T.raised; c.fill(); if (ui && ui.hover === id) { c.strokeStyle = '#fff'; c.lineWidth = 3; c.stroke(); } }
      const color = STEP[s.s], filled = s.s >= 3, cy = y + rowH / 2;
      c.beginPath(); c.arc(pad + 22, cy, 21, 0, 7); c.fillStyle = filled ? color : 'transparent'; c.fill(); c.strokeStyle = color; c.lineWidth = 3; c.stroke();
      text(c, String(i + 1), pad + 22, cy + 1, { size: 22, weight: 800, mono: true, color: filled ? T.ink : s.s ? color : T.mute, align: 'center', base: 'middle' });
      const value = s.s && s.s < 3 ? STEP_TEXT[s.s] : s.v || '', vw = value ? text(c, value, w - pad, cy + 1, { size: s.s < 3 ? 20 : 27, weight: s.s < 3 ? 700 : 600, mono: s.s >= 3, color: s.s === 4 ? '#ff7079' : s.s === 6 ? T.warn : s.s < 3 ? T.accent : T.text, align: 'right', base: 'middle', spacing: s.s < 3 ? 1.5 : 0 }) : 0;
      text(c, cp.label, pad + 62, cy + 1, { size: 29, weight: 600, color: s.s === 0 ? T.mute : T.text, base: 'middle', max: w - pad * 2 - 80 - vw });
      hits.push({ id, x: pad - 16, y, w: w - pad * 2 + 32, h: rowH });
    });
  }
  const by = h - 124, bw = (w - pad * 2 - 28) / 3;
  button(c, hits, ui, 'mode', st && st.mode === 'MANUAL' ? 'Autopilot' : 'Take control', pad, by, bw, 84, st && st.mode === 'MANUAL' ? 'primary' : undefined, { size: 26 });
  button(c, hits, ui, 'mission:dock', 'To dock', pad + bw + 14, by, bw, 84, undefined, { size: 26 });
  button(c, hits, ui, 'tab:mission', log ? 'Checklist' : 'Site log', pad + 2 * (bw + 14), by, bw, 84, undefined, { size: 26, on: log });
  return hits;
}

// ---------------------------------------------------------------- asset card / incident / asset list (right of the monitor)

function sparkline(c, card, x, y, w, h) {
  const t = card.trend || []; if (t.length < 2) return;
  const lo = Math.min(...t, card.min), hi = Math.max(...t, card.max), pad = (hi - lo) * 0.12 || 1, a = lo - pad, b = hi + pad;
  const Y = (v) => y + h - (v - a) / (b - a) * h, color = (STATUS[card.status] || STATUS[0])[1];
  if (card.max > card.min) { c.fillStyle = 'rgba(52,199,123,0.14)'; c.fillRect(x, Y(card.max), w, Y(card.min) - Y(card.max)); }
  c.strokeStyle = color; c.lineWidth = 4; c.lineJoin = 'round'; c.beginPath();
  t.forEach((v, i) => { const px = x + i / (t.length - 1) * w; if (i) c.lineTo(px, Y(v)); else c.moveTo(px, Y(v)); }); c.stroke();
  c.fillStyle = color; c.beginPath(); c.arc(x + w, Y(t[t.length - 1]), 7, 0, 7); c.fill();
}

function incidentView(c, w, h, S, ui, a) {
  const hits = [], pad = 44, at = ALERT_STEPS.indexOf(a.state), calm = a.state === 'RESOLVED', tone = calm ? T.ok : a.state === 'ACTIVE' ? T.bad : T.warn;
  frame(c, w, h, calm ? null : tone);
  eyebrow(c, 'Incident · ' + a.severity, pad, 70, { color: tone });
  chip(c, a.state, w - pad, 40, tone, { align: 'right' });
  let y = paragraph(c, a.title, pad, 128, w - pad * 2, { size: 38, weight: 700, maxLines: 2 }) + 4;
  y = paragraph(c, a.detail, pad, y + 8, w - pad * 2, { size: 25, color: T.mute, maxLines: 3 }) + 10;
  const cw = (w - pad * 2 - 4) / 3, cells = [[a.metric, a.value, calm ? T.ok : '#ff7079'], ['Limit', a.limit, T.text], a.eta > 0 && a.state === 'DISPATCHED' ? ['Crew arrives', Math.ceil(a.eta) + ' s', T.text] : ['Elapsed', span((Date.now() - a.since) / 1000), T.text]];
  cells.forEach(([k, v, color], i) => {
    const x = pad + i * (cw + 2); rr(c, x, y, cw, 126, i === 0 ? 14 : 0); c.fillStyle = T.raised; c.fillRect(x, y, cw, 126);
    eyebrow(c, k, x + 20, y + 44, { size: 18, max: cw - 30 }); text(c, v, x + 20, y + 98, { size: 40, weight: 700, mono: true, color, max: cw - 30 });
  });
  y += 170; stepper(c, ALERT_LABELS, at, pad, y, w - pad * 2, calm, T.warn); y += 76;
  if (a.note || (a.crew && at >= 2)) paragraph(c, a.note || a.crew, pad, y + 14, w - pad * 2, { size: 24, color: T.mute, maxLines: 2 });
  const by = h - 134;
  if (a.state === 'ACTIVE') button(c, hits, ui, 'ack', 'Acknowledge alert', pad, by, w - pad * 2, 94, 'danger', { size: 34 });
  else if (a.state === 'ACKNOWLEDGED') button(c, hits, ui, 'dispatch', (S.site && S.site.response) || 'Dispatch response', pad, by, w - pad * 2, 94, 'warn', { size: 34 });
  else text(c, calm ? 'Incident closed · patrol resumes' : 'Response under way', w / 2, by + 52, { size: 28, color: T.mute, align: 'center' });
  return hits;
}

function cardView(c, w, h, S, ui, card) {
  const hits = [], pad = 44, status = STATUS[card.status] || STATUS[0];
  frame(c, w, h, card.status === 2 ? T.bad : card.status === 1 ? T.warn : null);
  eyebrow(c, card.id + (card.instrument ? (card.onRoute ? ' · patrol route' : ' · off route') : ' · visual'), pad, 70, { max: w - pad * 2 - 250 });
  chip(c, card.flagged ? 'FLAGGED' : card.instrument ? status[0] : 'VISUAL', w - pad, 40, card.flagged ? T.warn : card.instrument ? status[1] : T.accent, { align: 'right' });
  text(c, card.label, pad, 130, { size: 40, weight: 700, max: w - pad * 2 });
  let y = 160;
  if (card.instrument) {
    rr(c, pad, y, w - pad * 2, 190, 18); c.fillStyle = T.raised; c.fill();
    eyebrow(c, card.metric, pad + 24, y + 46, { size: 19, max: w - pad * 2 - 360 });
    const number = card.unit && card.value.endsWith(card.unit) ? card.value.slice(0, -card.unit.length).trim() : card.value;
    const nw = text(c, number, pad + 24, y + 122, { size: 74, weight: 700, mono: true, color: card.status ? status[1] : T.text });
    text(c, card.unit || '', pad + 36 + nw, y + 122, { size: 32, color: T.mute });
    text(c, 'Allowed ' + card.band, pad + 24, y + 166, { size: 23, color: T.mute, max: w - pad * 2 - 360 });
    sparkline(c, card, w - pad - 320, y + 34, 290, 122);
    y += 214;
    // where the reading sits against its allowed band
    const span0 = (card.max - card.min) || Math.abs(card.max) || 1, lo = card.min - span0 * 0.35, hi = card.max + span0 * 0.6, pos = (v) => pad + Math.max(0, Math.min(1, (v - lo) / (hi - lo))) * (w - pad * 2);
    rr(c, pad, y, w - pad * 2, 10, 5); c.fillStyle = T.raised; c.fill();
    rr(c, pos(card.min), y, Math.max(8, pos(card.max) - pos(card.min)), 10, 5); c.fillStyle = 'rgba(52,199,123,0.55)'; c.fill();
    rr(c, pos(card.v) - 4, y - 9, 8, 28, 4); c.fillStyle = card.status ? status[1] : T.text; c.fill();
    y += 54;
    stepper(c, ORDER_LABELS, card.order === 0 && card.status === 0 ? -1 : card.order, pad, y, w - pad * 2, card.order === 4, T.accent); y += 84;
    text(c, (card.orderId ? card.orderId + ' · ' : '') + (card.orderText || 'No work order'), pad, y, { size: 25, color: T.mute, max: w - pad * 2 - 170 });
    const ai = insightOf(S, card.id);
    if (ai) {
      const ay = y + 50; chip(c, 'AI', pad, ay - 30, T.accent, { size: 18 });
      healthBar(c, pad + 74, ay - 16, 110, 12, ai.health, ai.risk);
      text(c, ai.health + ' · ' + insightLine(ai), pad + 198, ay, { size: 24, weight: 600, color: ai.forecast ? T.warn : T.text, max: w - pad * 2 - 200 });
    }
  } else {
    y = paragraph(c, card.note || card.check || 'Visual inspection target. Inspect it, photograph it or flag it for follow-up.', pad, y + 40, w - pad * 2, { size: 27, color: T.mute, maxLines: 4 }) + 20;
    text(c, card.inspected ? 'Last check ' + card.inspected : 'Not inspected yet', pad, y + 10, { size: 25, color: T.mute });
  }
  text(c, Math.round(card.dist) + ' m away', w - pad, y, { size: 25, color: T.mute, align: 'right' });
  const step = orderStep(card), by = h - 232, bw = (w - pad * 2 - 3 * 14) / 4;
  if (step) button(c, hits, ui, step.id, step.label, pad, by, w - pad * 2, 88, 'primary', { size: 32 });
  const bw5 = (w - pad * 2 - 4 * 12) / 5;
  [['inspect', 'Inspect'], ['goto', 'Go to'], ['snapshot', 'Photo'], ['flag', card.flagged ? 'Unflag' : 'Flag'], ['deselect', 'Close']].forEach(([id, label], i) => button(c, hits, ui, id, label, pad + i * (bw5 + 12), h - 130, bw5, 86, undefined, { size: 24, on: id === 'flag' && card.flagged }));
  return hits;
}

function listView(c, w, h, S, ui) {
  const hits = [], pad = 44, st = S.state, ranking = S.insights && S.insights.ranking;
  let list = st ? (st.assets || []).slice() : [];
  if (ranking) list.sort((a, b) => ((ranking.indexOf(a.id) + 1) || 99) - ((ranking.indexOf(b.id) + 1) || 99));
  frame(c, w, h);
  eyebrow(c, ranking ? 'Assets · ranked by AI risk' : 'Monitored assets', pad, 70);
  const needy = list.filter((a) => a.s).length;
  if (needy) chip(c, needy + ' NEED ATTENTION', w - pad, 40, T.warn, { align: 'right' });
  const top = 100, rowH = Math.min(88, (h - top - 96) / Math.max(1, list.length));
  list.forEach((a, i) => {
    const y = top + i * rowH, id = 'asset:' + a.id, color = [T.ok, T.warn, T.bad][a.s] || T.ok, cy = y + rowH / 2;
    if (ui && ui.hover === id) { rr(c, pad - 16, y + 3, w - pad * 2 + 32, rowH - 6, 14); c.fillStyle = T.raised; c.fill(); c.strokeStyle = '#fff'; c.lineWidth = 3; c.stroke(); }
    c.fillStyle = color; c.beginPath(); c.arc(pad + 12, cy, 10, 0, 7); c.fill();
    const vw = text(c, a.value, w - pad, cy + 1, { size: 28, weight: 600, mono: true, color: a.s ? color : T.text, align: 'right', base: 'middle' });
    text(c, a.label, pad + 44, cy - 13, { size: 29, weight: 600, base: 'middle', max: w - pad * 2 - 70 - vw });
    const ai = insightOf(S, a.id), k = (st.assets || []).indexOf(a);
    if (ai) { healthBar(c, pad + 44, cy + 14, 90, 10, ai.health, ai.risk); text(c, ai.health + (ai.forecast ? ' · leaves band ' + minutes(ai.forecast.seconds) : ai.trend !== 'stable' ? ' · ' + ai.trend : ''), pad + 146, cy + 21, { size: 20, mono: true, color: ai.forecast ? T.warn : T.dim, base: 'middle', max: w - pad * 2 - 170 - vw }); }
    else text(c, a.id + (k < st.route ? ' · checkpoint ' + (k + 1) : ' · off route') + ' · ' + Math.round(a.d) + ' m', pad + 44, cy + 21, { size: 20, mono: true, color: T.dim, base: 'middle', max: w - pad * 2 - 70 - vw });
    hits.push({ id, x: pad - 16, y, w: w - pad * 2 + 32, h: rowH });
  });
  text(c, 'Point at equipment and pull the trigger to open it', w / 2, h - 44, { size: 24, color: T.dim, align: 'center', max: w - pad * 2 });
  return hits;
}

function summaryView(c, w, h, S, ui) {
  const hits = [], pad = 44, r = S.report;
  frame(c, w, h, T.accent);
  eyebrow(c, 'Mission complete', pad, 70, { color: T.accent });
  paragraph(c, r.mission + ' · ' + r.site, pad, 130, w - pad * 2, { size: 38, weight: 700, maxLines: 2 });
  const cells = [['Checkpoints', r.checkpoints], ['Findings', r.anomalies], ['Alert response', r.incident ? Math.round(r.responseSec) + ' s' : '—'], ['Duration', span(r.duration)], ['Distance', Math.round(r.distance) + ' m'], ['Evidence', r.evidence]];
  const cw = (w - pad * 2 - 8) / 3;
  cells.forEach(([k, v], i) => {
    const x = pad + (i % 3) * (cw + 4), y = 250 + Math.floor(i / 3) * 150; c.fillStyle = T.raised; c.fillRect(x, y, cw, 146);
    eyebrow(c, k, x + 20, y + 48, { size: 18, max: cw - 30 }); text(c, v, x + 20, y + 112, { size: 48, weight: 700, mono: true, max: cw - 30 });
  });
  text(c, 'The inspection report is ready on the wall display.', pad, 600, { size: 25, color: T.mute, max: w - pad * 2 });
  const bw = (w - pad * 2 - 16) / 2;
  button(c, hits, ui, 'ask:Summarise the mission', 'Hear the summary', pad, h - 134, bw, 94, undefined, { size: 28 });
  button(c, hits, ui, 'mission:restart', 'New mission', pad + bw + 16, h - 134, bw, 94, 'primary', { size: 28 });
  return hits;
}

export function drawContext(c, w, h, S, ui) {
  const st = S.state, a = st && st.alert && st.alert.active ? st.alert : null, card = st && st.card && st.card.open ? st.card : null;
  if (st && st.phase === 'COMPLETE' && S.report && !card) return summaryView(c, w, h, S, ui);
  if (a && (a.state === 'ACTIVE' || a.state === 'ACKNOWLEDGED' || (!card && a.state !== 'RESOLVED'))) return incidentView(c, w, h, S, ui, a);
  if (card) return cardView(c, w, h, S, ui, card);
  return listView(c, w, h, S, ui);
}

// ---------------------------------------------------------------- assistant

// The agent's presence: calm when ready, breathing with the microphone level, rippling while it speaks.
export function orb(c, x, y, r, state, level = 0) {
  const t = performance.now() / 1000, color = state === 'listening' ? T.bad : state === 'thinking' ? T.warn : state === 'speaking' ? T.accent : T.mute;
  const swell = state === 'listening' ? 0.25 + level * 0.9 : state === 'speaking' ? 0.3 + 0.25 * Math.sin(t * 9) : state === 'thinking' ? 0.2 + 0.15 * Math.sin(t * 5) : 0;
  c.fillStyle = color + '33'; c.beginPath(); c.arc(x, y, r * (1 + swell), 0, 7); c.fill();
  c.fillStyle = color; c.beginPath(); c.arc(x, y, r * 0.58, 0, 7); c.fill();
}

export function suggestions(S) {
  const st = S.state; if (!st) return [];
  const al = st.alert && st.alert.active ? st.alert.state : '', card = st.card && st.card.open ? st.card : null;
  return al === 'ACTIVE' ? ['What happened?', 'What should I do?'] : al === 'ACKNOWLEDGED' ? ['Dispatch the crew', 'What happened?']
    : st.phase === 'COMPLETE' ? ['Summarise the mission', 'Restart the mission'] : card ? ['Tell me about this asset', card.status ? 'Open a work order' : 'Go to it']
      : ['Status', st.mode === 'MANUAL' ? 'Start the patrol' : "What's next?"];
}

export function drawAssistant(c, w, h, S, ui, voice) {
  frame(c, w, h); const hits = [], pad = 44, a = S.assistant, state = voice && voice.listening ? 'listening' : voice && voice.speaking ? 'speaking' : a.state;
  orb(c, pad + 22, 58, 22, state, voice ? voice.level : 0);
  eyebrow(c, 'AI assistant', pad + 62, 70);
  chip(c, { idle: 'READY', listening: 'LISTENING', thinking: 'THINKING', speaking: 'SPEAKING' }[state] || 'READY', w - pad, 40, state === 'listening' ? T.bad : state === 'idle' ? T.mute : T.accent, { align: 'right' });
  const log = a.log.slice(-4), bottom = h - 250; let y = 124;
  if (!log.length) paragraph(c, 'Ask about the site, or tell the robot what to do. I will guide you through the mission.', pad, y + 10, w - pad * 2, { size: 27, color: T.mute, maxLines: 4 });
  // newest at the bottom: measure from the end and drop what does not fit
  const blocks = log.map((m) => ({ m, rows: lines(c, m.text, w - pad * 2 - 24, 26, m.role === 'user' ? 500 : 550).slice(0, 5) }));
  let room = bottom - y; const shown = [];
  for (let i = blocks.length - 1; i >= 0; i--) { const need = blocks[i].rows.length * 35 + 22; if (need > room) break; room -= need; shown.unshift(blocks[i]); }
  for (const b of shown) {
    const user = b.m.role === 'user';
    if (!user) { c.fillStyle = b.m.role === 'guide' ? T.accent : T.ok; c.fillRect(pad, y - 4, 5, b.rows.length * 35 - 4); }
    b.rows.forEach((l, i) => text(c, l, user ? w - pad : pad + 24, y + 22 + i * 35, { size: 26, weight: user ? 500 : 550, color: user ? T.mute : T.text, align: user ? 'right' : 'left' }));
    y += b.rows.length * 35 + 22;
  }
  const ideas = suggestions(S), bw = (w - pad * 2 - 14) / 2;
  ideas.slice(0, 2).forEach((label, i) => button(c, hits, ui, 'ask:' + label, label, pad + i * (bw + 14), h - 226, bw, 78, undefined, { size: 24 }));
  rr(c, pad, h - 124, w - pad * 2, 84, 16); c.fillStyle = state === 'listening' ? 'rgba(240,69,79,0.2)' : T.raised; c.fill();
  c.fillStyle = state === 'listening' ? T.bad : T.mute; c.beginPath(); c.arc(pad + 44, h - 82, 13, 0, 7); c.fill();
  if (state === 'speaking') { button(c, hits, ui, 'hush', 'Stop talking', w - pad - 230, h - 118, 218, 72, undefined, { size: 24 }); }
  text(c, state === 'listening' ? (voice.mode === 'hold' ? 'Listening… release to send' : 'Listening… I stop when you do') : state === 'speaking' ? 'Tap the grip to interrupt' : voice && voice.micError ? 'Microphone not available here' : 'Tap LEFT GRIP and speak', pad + 76, h - 80, { size: 26, weight: 600, color: state === 'listening' ? T.text : T.mute, base: 'middle', max: w - pad * 2 - (state === 'speaking' ? 330 : 100) });
  return hits;
}

// ---------------------------------------------------------------- map panel, monitor overlay, button bar

export function drawMapPanel(c, w, h, S, now) {
  const strip = 150, st = S.state, sensors = st ? st.sensors || [] : [];
  c.clearRect(0, 0, w, h); c.save(); rr(c, 2, 2, w - 4, h - 4, 30); c.clip();
  c.fillStyle = '#0a1016'; c.fillRect(0, 0, w, h); drawMap(c, w, h - strip, S, now, 2.1);
  c.fillStyle = 'rgba(9,13,18,0.97)'; c.fillRect(0, h - strip, w, strip);
  const cw = w / Math.max(1, sensors.length);
  sensors.forEach((sn, i) => {
    eyebrow(c, sn.label, i * cw + 30, h - strip + 52, { size: 19, max: cw - 40 });
    const vw = text(c, typeof sn.v === 'number' ? sn.v.toFixed(1) : sn.v, i * cw + 30, h - strip + 108, { size: 42, weight: 700, mono: true, color: sn.warn ? T.warn : T.text });
    text(c, sn.unit, i * cw + 40 + vw, h - strip + 108, { size: 22, color: T.mute, max: cw - vw - 50 });
  });
  c.restore();
  rr(c, 2, 2, w - 4, h - 4, 30); c.strokeStyle = T.line; c.lineWidth = 3; c.stroke();
}

export function drawMonitor(c, w, h, S, source) {
  const thermal = source === 'thermal', aerial = source === 'uav';
  c.clearRect(0, 0, w, h); const st = S.state;
  rr(c, 3, 3, w - 6, h - 6, 22); c.strokeStyle = thermal ? T.warn : T.line; c.lineWidth = 6; c.stroke();
  const pill = (label, x, y, align) => { font(c, 24, 700); const tw = c.measureText(label).width + 36; rr(c, align === 'right' ? x - tw : x, y, tw, 46, 10); c.fillStyle = 'rgba(5,9,13,0.78)'; c.fill(); text(c, label, align === 'right' ? x - 18 : x + 18, y + 24, { size: 24, weight: 700, base: 'middle', align, spacing: 1 }); };
  pill(aerial ? 'OVERWATCH' : thermal ? 'THERMAL CAMERA' : 'INSPECTION CAMERA', 24, 22);
  if (!st) return;
  if (aerial) { pill('Aerial view of the robot', 24, h - 68); return; }
  drawVision(c, w, h, st.vision, st);
  pill((50 / Math.max(1, st.fov)).toFixed(1) + '×', w - 24, 22, 'right');
  const sel = (st.assets || []).find((a) => a.sel);
  const ahead = Math.abs(st.pan || 0) < 3 && Math.abs((st.tilt == null ? -4 : st.tilt) + 4) < 3;
  pill(sel ? 'Tracking ' + sel.label + ' · ' + sel.value : st.phase === 'INSPECT' || st.phase === 'ALERT' ? 'Tracking ' + (st.target || 'target')
    : ahead ? 'Straight ahead · raise your right hand to aim it' : 'Follows your raised right hand · right stick zooms', 24, h - 68);
}

// AI vision: what the detector reports in the inspection camera, as corner brackets with label and confidence.
const KIND = { hotspot: T.bad, vapour: T.warn, smoke: T.warn, person: T.accent, vehicle: '#9d8cff', gauge: T.ok };
export function drawVision(c, w, h, vision, st, k = 1) {
  if (!Array.isArray(vision)) return;
  const status = {}; for (const a of (st && st.assets) || []) status[a.id] = a.s;
  for (const v of vision) {
    const [u0, v0, u1, v1] = v.box || [0, 0, 0, 0], x = u0 * w, y = v0 * h, bw = (u1 - u0) * w, bh = (v1 - v0) * h;
    if (bw < 6 || bh < 6) continue;
    const color = v.kind === 'asset' ? [T.ok, T.warn, T.bad][status[v.id] || 0] : KIND[v.kind] || T.text, arm = Math.min(bw, bh) * 0.22;
    c.strokeStyle = color; c.lineWidth = 4 * k; c.beginPath();
    for (const [cx, cy, dx, dy] of [[x, y, 1, 1], [x + bw, y, -1, 1], [x, y + bh, 1, -1], [x + bw, y + bh, -1, -1]]) { c.moveTo(cx + dx * arm, cy); c.lineTo(cx, cy); c.lineTo(cx, cy + dy * arm); }
    c.stroke();
    const label = (v.kind === 'asset' ? v.label : v.label || v.kind) + (v.value ? ' · ' + v.value : '') + '  ' + Math.round((v.conf || 0) * 100) + '%';
    font(c, 21 * k, 650); const tw = c.measureText(label).width + 22 * k, ty = y > 34 * k ? y - 34 * k : y + bh + 4 * k;
    rr(c, x, ty, tw, 30 * k, 7 * k); c.fillStyle = 'rgba(5,9,13,0.82)'; c.fill(); c.fillStyle = color; c.fillRect(x, ty, 5 * k, 30 * k);
    text(c, label, x + 13 * k, ty + 15 * k + 1, { size: 21 * k, weight: 650, base: 'middle' });
  }
}

export function drawBar(c, w, h, S, ui, source) {
  c.clearRect(0, 0, w, h); const hits = [], st = S.state || {}, gap = 14, sw = 250, bw = (w - sw - gap * 4) / 4;
  // Stop is always the first button, always in the same place.
  button(c, hits, ui, 'halt', st.paused ? 'RESUME' : 'STOP', 0, 4, sw, h - 8, st.paused ? 'primary' : 'danger', { size: 40 });
  const x = (i) => sw + gap + i * (bw + gap);
  button(c, hits, ui, 'mode', st.mode === 'MANUAL' ? 'Manual' : 'Autopilot', x(0), 4, bw, h - 8, undefined, { sub: 'Control', on: st.mode !== 'MANUAL', size: 32 });
  button(c, hits, ui, 'source', { ptz: 'Visual', thermal: 'Thermal', uav: 'Overwatch' }[source] || 'Visual', x(1), 4, bw, h - 8, undefined, { sub: 'Monitor', on: source !== 'ptz', size: 32 });
  button(c, hits, ui, 'snapshot', 'Photo', x(2), 4, bw, h - 8, undefined, { sub: 'Evidence', size: 32 });
  button(c, hits, ui, 'menu', 'Menu', x(3), 4, bw, h - 8, undefined, { sub: 'More', size: 32 });
  return hits;
}

export function drawMenu(c, w, h, S, ui, deck) {
  frame(c, w, h, T.accent); const hits = [], pad = 54, site = S.site, st = S.state || {};
  const ids = site && site.siteIds ? site.siteIds : [], now = st.site || (site && site.id);
  if (deck.sitePage && ids.length) return drawSites(c, w, h, S, ui, hits, ids, now);
  text(c, 'Menu', pad, 92, { size: 44, weight: 700 });
  button(c, hits, ui, 'menu', 'Close', w - pad - 190, 40, 190, 74, undefined, { size: 28 });
  eyebrow(c, 'Simulator site', pad, 162);
  const at = Math.max(0, ids.indexOf(now));
  button(c, hits, ui, 'sites', ids.length ? site.siteNames[at] : '—', pad, 182, w - pad * 2, 122, 'primary', { sub: (ids.length > 3 ? ids.length + ' sites · ' : '') + 'press to choose another', size: 34 });
  const full = st.pano === 'full', hw = (w - pad * 2 - 16) / 2;
  eyebrow(c, 'Camera view', pad, 364);
  button(c, hits, ui, 'pano:full', 'Full 360° view', pad, 384, hw, 112, undefined, { sub: 'All around the robot', on: full, size: 30 });
  button(c, hits, ui, 'pano:front', 'Current view', pad + hw + 16, 384, hw, 112, undefined, { sub: 'Front 220°, sharpest', on: !full, size: 30 });
  const bw = (w - pad * 2 - 32) / 3, row = (label, y, items) => { eyebrow(c, label, pad, y); items.forEach(([id, name, o], i) => button(c, hits, ui, id, name, pad + i * (bw + 16), y + 20, bw, 92, o && o.kind, { size: 27, on: o && o.on })); };
  row('Mission', 556, [['mission:restart', 'New mission'], ['mission:dock', 'Return to dock'], [st.paused ? 'resume' : 'stop', st.paused ? 'Resume robot' : 'Stop robot', { kind: st.paused ? 'primary' : 'danger' }]]);
  row('Assistant', 708, [['guide', S.assistant.guide ? 'Guidance on' : 'Guidance off', { on: S.assistant.guide }], ['handsfree', deck.handsFree ? 'Hands-free on' : 'Hands-free off', { on: deck.handsFree }], ['help', 'Show controls']]);
  eyebrow(c, 'Panels · point and hold the right grip to move one', pad, 860);
  const names = [['map', 'Map'], ['mission', 'Mission'], ['monitor', 'Monitor'], ['context', 'Asset'], ['assistant', 'Assistant'], ['reset', 'Reset layout']], pw = (w - pad * 2 - 5 * 12) / 6;
  names.forEach(([id, name], i) => button(c, hits, ui, id === 'reset' ? 'reset' : 'panel:' + id, name, pad + i * (pw + 12), 880, pw, 84, undefined, { size: 23, on: id !== 'reset' && deck.isOpen(id) }));
  row('Headset', 1008, [['recentre', 'Recentre view'], ['real', 'Real robot', { kind: 'primary' }], ['exit', 'Exit headset view', { kind: 'danger' }]]);
  return hits;
}

// The site page: every site as a button large enough to point at, the showcase sites first, then the industrial sectors.
function drawSites(c, w, h, S, ui, hits, ids, now) {
  const pad = 54, site = S.site; text(c, 'Choose a site', pad, 92, { size: 44, weight: 700 }); button(c, hits, ui, 'sites', 'Back', w - pad - 190, 40, 190, 74, undefined, { size: 28 });
  const show = ids.filter((id) => !id.startsWith('gitex-')), more = ids.filter((id) => id.startsWith('gitex-')), cols = 3, gap = 14, bw = (w - pad * 2 - gap * (cols - 1)) / cols;
  const grid = (list, y, bh) => list.forEach((id, i) => { const n = site.siteIds.indexOf(id); button(c, hits, ui, 'site:' + id, site.siteNames[n], pad + (i % cols) * (bw + gap), y + Math.floor(i / cols) * (bh + gap), bw, bh, undefined, { on: now === id, size: 28, sub: id.startsWith('gitex-') ? 'SECTOR ' + id.slice(6) : (SECTORS.find(([re]) => re.test(id + ' ' + site.siteNames[n])) || [0, 'SITE'])[1] }); });
  eyebrow(c, 'Showcase', pad, 150); grid(show, 170, 112);
  if (more.length) { const y = 170 + Math.ceil(show.length / cols) * 126 + 46; eyebrow(c, 'Industrial inspection · simulator', pad, y - 20); grid(more, y, Math.min(112, (h - y - 40) / Math.ceil(more.length / cols) - gap)); }
  return hits;
}

// The strip above each panel: a grip to move it, its name, and its close button, always in the same place.
export function drawHandle(c, w, h, name, state) {
  c.clearRect(0, 0, w, h);
  rr(c, 2, 2, w - 4, h - 4, 18); c.fillStyle = state === 'grab' ? 'rgba(28,171,230,0.9)' : 'rgba(9,13,18,0.9)'; c.fill(); c.strokeStyle = state ? '#fff' : T.line; c.lineWidth = 3; c.stroke();
  c.fillStyle = state === 'grab' ? T.ink : T.dim;
  for (let i = 0; i < 3; i++) for (let j = 0; j < 2; j++) { c.beginPath(); c.arc(28 + i * 14, h / 2 - 7 + j * 14, 4, 0, 7); c.fill(); }
  text(c, name.toUpperCase(), 84, h / 2 + 1, { size: 21, weight: 700, color: state === 'grab' ? T.ink : T.mute, base: 'middle', spacing: 2.4 });
  const x = w - h / 2 - 4; c.strokeStyle = state === 'close' ? '#fff' : T.mute; c.lineWidth = 4; c.beginPath(); c.moveTo(x - 9, h / 2 - 9); c.lineTo(x + 9, h / 2 + 9); c.moveTo(x + 9, h / 2 - 9); c.lineTo(x - 9, h / 2 + 9); c.stroke();
}

// The card that floats beside the selected equipment in the world.
export function drawFloat(c, w, h, S, ui) {
  c.clearRect(0, 0, w, h); const hits = [], st = S.state, card = st && st.card && st.card.open ? st.card : null; if (!card) return hits;
  const status = STATUS[card.status] || STATUS[0], pad = 30, tone = card.status === 2 ? T.bad : card.status === 1 ? T.warn : T.accent;
  rr(c, 3, 3, w - 6, h - 6, 26); c.fillStyle = 'rgba(7,11,16,0.92)'; c.fill(); c.strokeStyle = tone; c.lineWidth = 5; c.stroke();
  eyebrow(c, card.id, pad, 54, { size: 20, max: w - 300 });
  chip(c, card.flagged ? 'FLAGGED' : card.instrument ? status[0] : 'VISUAL', w - pad - 62, 26, card.flagged ? T.warn : card.instrument ? status[1] : T.accent, { align: 'right', size: 20 });
  hits.push({ id: 'deselect', x: w - 74, y: 14, w: 60, h: 60 });
  c.strokeStyle = ui && ui.hover === 'deselect' ? '#fff' : T.mute; c.lineWidth = 4; c.beginPath(); c.moveTo(w - 54, 34); c.lineTo(w - 34, 54); c.moveTo(w - 34, 34); c.lineTo(w - 54, 54); c.stroke();
  text(c, card.label, pad, 104, { size: 36, weight: 700, max: w - pad * 2 });
  if (card.instrument) {
    const number = card.unit && card.value.endsWith(card.unit) ? card.value.slice(0, -card.unit.length).trim() : card.value;
    const nw = text(c, number, pad, 186, { size: 66, weight: 700, mono: true, color: card.status ? status[1] : T.text });
    text(c, card.unit || '', pad + 12 + nw, 186, { size: 28, color: T.mute });
    text(c, card.metric + ' · allowed ' + card.band, pad, 228, { size: 22, color: T.mute, max: w - pad * 2 - 250 });
    sparkline(c, card, w - pad - 230, 128, 210, 92);
    const ai = insightOf(S, card.id);
    if (ai) {
      chip(c, 'AI', pad, 246, T.accent, { size: 17 }); healthBar(c, pad + 62, 259, 80, 10, ai.health, ai.risk);
      text(c, ai.health + ' · ' + insightLine(ai), pad + 154, 270, { size: 21, weight: 600, color: ai.forecast ? T.warn : T.text, max: w - pad * 2 - 160 });
    }
  } else paragraph(c, card.note || 'Visual inspection target', pad, 160, w - pad * 2, { size: 24, color: T.mute, maxLines: 2 });
  const step = orderStep(card), acts = [['inspect', 'Inspect'], ['goto', 'Go to'], ['snapshot', 'Photo'], ['flag', card.flagged ? 'Unflag' : 'Flag']], bw = (w - pad * 2 - (acts.length - 1) * 12) / acts.length;
  if (step) button(c, hits, ui, step.id, step.label, pad, h - 186, w - pad * 2, 76, 'primary', { size: 28 });
  acts.forEach(([id, label], i) => button(c, hits, ui, id, label, pad + i * (bw + 12), h - 98, bw, 74, undefined, { size: 24 }));
  return hits;
}

// ---------------------------------------------------------------- world tags, caption, welcome

export function drawTag(c, w, h, a) {
  c.clearRect(0, 0, w, h); if (!a) return;
  const color = [T.ok, T.warn, T.bad][a.s] || T.ok;
  font(c, 36, 600, true); const vw = c.measureText(a.value).width;
  font(c, 40, 650); const lw = Math.min(c.measureText(a.label).width, w - 150 - vw);
  const tw = Math.min(w - 8, 72 + lw + 26 + vw + 30), x = (w - tw) / 2;
  rr(c, x, 6, tw, h - 12, 20); c.fillStyle = 'rgba(5,9,13,0.84)'; c.fill(); c.strokeStyle = a.sel ? T.accent : 'rgba(255,255,255,0.28)'; c.lineWidth = a.sel ? 7 : 3; c.stroke();
  c.fillStyle = color; c.beginPath(); c.arc(x + 40, h / 2, 13, 0, 7); c.fill();
  text(c, a.label, x + 72, h / 2 + 2, { size: 40, weight: 650, base: 'middle', max: lw + 2 });
  text(c, a.value, x + tw - 30, h / 2 + 2, { size: 36, weight: 600, mono: true, color: a.s ? color : T.mute, base: 'middle', align: 'right' });
}

// What the assistant is saying, or that it is listening. Returns false when there is nothing to show.
export function drawCaption(c, w, h, S, voice, line) {
  c.clearRect(0, 0, w, h);
  const listening = voice && voice.listening, thinking = S.assistant.state === 'thinking';
  if (!listening && !thinking && !line) return false;
  const str = listening ? 'Listening…' : thinking && !line ? 'One moment…' : line.text, size = 34, all = lines(c, str, w - 150, size, 600);
  // A long answer is shown two lines at a time, keeping pace with the voice.
  const pages = Math.ceil(all.length / 2), at = !listening && line && line.until > line.from ? Math.min(pages - 1, Math.floor((performance.now() - line.from) / (line.until - line.from) * pages)) : 0, rows = all.slice(Math.max(0, at) * 2, Math.max(0, at) * 2 + 2);
  font(c, size, 600); const tw = Math.min(w - 8, Math.max(...rows.map((r) => c.measureText(r).width)) + 124), x = (w - tw) / 2, bh = rows.length > 1 ? h - 8 : 80, y = (h - bh) / 2;
  rr(c, x, y, tw, bh, 24); c.fillStyle = 'rgba(5,9,13,0.88)'; c.fill();
  c.fillStyle = listening ? T.bad : T.accent; c.beginPath(); c.arc(x + 44, h / 2, 12, 0, 7); c.fill();
  rows.forEach((r, i) => text(c, r, x + 78, h / 2 + (i - (rows.length - 1) / 2) * 44 + 2, { size, weight: 600, base: 'middle' }));
  return true;
}

export function drawWelcome(c, w, h, S) {
  frame(c, w, h, T.accent); const pad = 70;
  eyebrow(c, 'Tatweer Live Ops · digital twin', pad, 96, { color: T.accent });
  text(c, 'You are on the robot' + (S.site ? ' at ' + S.site.name : ''), pad, 172, { size: 54, weight: 700, max: w - pad * 2 });
  const rows = [['LOOK', 'Turn your head. The live view is all around you.'], ['LEFT STICK', 'Drive the robot. Press the stick in to stop it at once.'], ['TRIGGER', 'Point at equipment or a button and pull to select it.'],
    ['RIGHT STICK', 'Zoom the inspection camera on the monitor below.'], ['LEFT GRIP', 'Tap and speak to the assistant. It answers and can act.'], ['RIGHT GRIP', 'Hold on a panel to move it. Y button puts all back in line.']];
  rows.forEach(([key, what], i) => {
    const y = 218 + i * 74; rr(c, pad, y, 290, 58, 12); c.fillStyle = T.raised; c.fill(); c.strokeStyle = T.line; c.lineWidth = 3; c.stroke();
    text(c, key, pad + 145, y + 31, { size: 25, weight: 750, align: 'center', base: 'middle', spacing: 2 });
    text(c, what, pad + 326, y + 31, { size: 30, color: T.text, base: 'middle', max: w - pad * 2 - 330 });
  });
  text(c, 'Pull the trigger to begin', w / 2, h - 38, { size: 30, weight: 650, color: T.accent, align: 'center' });
}
