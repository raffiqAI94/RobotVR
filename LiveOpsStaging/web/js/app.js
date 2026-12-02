// Control room wall display: the flat-screen view for the operator desk and the audience.
import { store, on, send, tell, start, hello, report, act, tile, orderStep, health, HEALTH_TEXT } from './net.js';
import { sound, unlockAudio, prepareMic, talkDown, talkUp, stopTalking, ask, setGuide } from './voice.js';
import { drawMap, mapPick } from './map.js';
import { Surround } from './surround.js';
import { startHeadset, startSimulation, startMirror, headsetSupport } from './xr.js';
import './diag.js';

const $ = (id) => document.getElementById(id);
const query = new URLSearchParams(location.search);
const viewerOnly = query.has('view');
const onHeadset = /OculusBrowser|Quest/i.test(navigator.userAgent);
if (viewerOnly) document.body.classList.add('viewer-only');
if (onHeadset) document.body.classList.add('on-headset');

// Write only what changed: the state arrives ten times a second.
const set = (el, value) => { const v = String(value == null ? '' : value); if (el.textContent !== v) el.textContent = v; };
const html = (el, value) => { if (el.dataset.h !== value) { el.dataset.h = value; el.innerHTML = value; } };
const cls = (el, name, yes) => { if (el.classList.contains(name) !== !!yes) el.classList.toggle(name, !!yes); };
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));
const span = (seconds) => { const s = Math.max(0, Math.round(seconds || 0)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
const clock = (ms) => new Date(ms).toLocaleTimeString('en-GB');
const setOn = (container, attr, value) => { for (const b of container.querySelectorAll('button')) cls(b, 'on', b.dataset[attr] === String(value)); };

const SECTORS = [[/adnoc|refin|oil|gas/i, 'Energy'], [/civil|fire|defen/i, 'Emergency response'], [/police|traffic|secur/i, 'Public safety']];
const sectorOf = (id, name) => (SECTORS.find(([re]) => re.test(id + ' ' + name)) || [0, 'Site'])[1];
const STEP_TEXT = ['', 'EN ROUTE', 'SCANNING', '', 'CRITICAL', 'RESOLVED', 'ATTENTION'];
const STATUS = [['NORMAL', 'ok'], ['OUT OF BAND', 'warn'], ['CRITICAL', 'bad']];
const VIEWS = { ptz: 'Inspection camera', thermal: 'Thermal camera', surround: 'Surround camera', uav: 'Overwatch' };
const ALERT_STEPS = ['ACTIVE', 'ACKNOWLEDGED', 'DISPATCHED', 'ON SCENE', 'RESOLVED'];
const ALERT_LABELS = ['Detected', 'Acknowledged', 'Dispatched', 'On scene', 'Resolved'];
const ORDER_LABELS = ['Reported', 'Diagnosed', 'In service', 'Verify', 'Closed'];

// ---------------------------------------------------------------- header

const sitesNav = $('sites');
function buildSites() {
  const site = store.site; if (!site || !site.siteIds) return;
  sitesNav.innerHTML = '';
  if (site.siteIds.length > 3) {
    const chooser = document.createElement('select');
    chooser.setAttribute('aria-label', 'Simulator Mode sector');
    site.siteIds.forEach((id, i) => chooser.add(new Option(site.siteNames[i], id)));
    chooser.value = site.id;
    chooser.disabled = viewerOnly;
    chooser.onchange = () => send('site', { s: chooser.value });
    const label = document.createElement('label');
    label.append('Simulator Mode ', chooser); sitesNav.append(label);
  } else {
  site.siteIds.forEach((id, i) => {
    const b = document.createElement('button');
    b.dataset.site = id; b.innerHTML = '<small>' + esc(sectorOf(id, site.siteNames[i])) + '</small>' + esc(site.siteNames[i]);
    b.onclick = () => { if (!viewerOnly) send('site', { s: id }); };
    sitesNav.appendChild(b);
  });
  }
  const industrial = site.id.startsWith('gitex-');
  $('simInspection').hidden = !industrial || viewerOnly;
  if (industrial) $('simBaseline').src = 'assets/gitex-baselines/' + site.id + '.jpg';
  $('simNote').value = '';
  $('simVariant').value = 'changed';
  $('simVariant').querySelector('[value=inconclusive]').disabled = !['gitex-01','gitex-11'].includes(site.id);
  $('simSpeed').hidden = !['gitex-03','gitex-12'].includes(site.id);
  set($('dispatch'), site.response || 'Dispatch response');
  set($('rName'), site.robot || '');
  buildCheckpoints();
}

$('simCart').onclick = () => send('simSafety', { s: $('simSector').value });
$('simRemove').onclick = () => send('simSafety', { s: 'off' });
$('simRelease').onclick = () => send('simSafety', { s: 'release' });
$('simReview').onclick = () => send('review');
$('simReset').onclick = () => send('fixture', { s: $('simVariant').value });
$('simSpeed').onclick = () => send('playback', { a: (store.state || {}).playback > 1 ? 1 : 24 });
$('simCapture').onclick = () => send('snapshot', { s: $('simNote').value.trim() });

function syncHeader() {
  const st = store.state, live = store.connected && store.robot && !!st;
  cls($('link'), 'live', live);
  set($('linkText'), !store.connected ? 'Gateway offline' : !store.robot ? 'Robot offline'
    : (store.latency != null ? Math.round(store.latency) + ' ms' : '— ms') + ' · ' + (store.stats.fps || 0) + ' fps · ' + ((store.stats.kbps || 0) / 1000).toFixed(1) + ' Mbps');
  if (store.site) setOn(sitesNav, 'site', st ? st.site : store.site.id);
  if (st && st.simRun) {
    set($('simStatus'), 'SIM · ' + st.simTime.toFixed(1) + ' s · ' + st.playback + '×' + (st.proximityHold ? ' · Stop · ' + st.proximitySector : ''));
    const ranges = Array.isArray(st.clearances) ? st.clearances : [];
    $('simFootprint').classList.toggle('held', Boolean(st.proximityHold));
    for (const [i, side] of ['Front', 'Rear', 'Left', 'Right'].entries()) {
      const cell = $('sim' + side + 'Range'), metres = ranges[i];
      const known = st.proximityValid && Number.isFinite(metres);
      set(cell.lastElementChild, !known ? '—' : metres < 0 ? '> 3.40 m' : metres.toFixed(2) + ' m');
      cell.classList.toggle('near', known && metres >= 0 && metres <= .5);
    }
    set($('simSpeed'), st.playback > 1 ? 'Real time 1×' : 'Time-lapse 24×');
  }
  const stats = store.stats || {};
  set($('pairBtn'), stats.immersed ? 'Headset live' : stats.headsets ? 'Headset connected' : 'Connect headset');
}

// ---------------------------------------------------------------- left column: mission and robot

function buildCheckpoints() {
  const site = store.site, list = $('checkpoints'); if (!site) return;
  list.innerHTML = '';
  (site.checkpoints || []).forEach((cp, i) => {
    const li = document.createElement('li');
    li.innerHTML = '<i>' + (i + 1) + '</i><span>' + esc(cp.label) + '</span><em></em>';
    li.title = cp.id + ' · ' + cp.metric;
    li.onclick = () => { if (!viewerOnly) send('select', { s: cp.id }); };
    list.appendChild(li);
  });
}

function syncMission() {
  const site = store.site, st = store.state;
  set($('mName'), site ? site.mission : '—');
  if (!st) { set($('mCount'), 'Waiting for the robot'); set($('mDistance'), ''); return; }
  set($('mTimer'), span(st.elapsed));
  $('mBar').style.width = (st.total ? st.done / st.total * 100 : 0) + '%';
  set($('mCount'), st.done + ' of ' + st.total + ' checkpoints');
  set($('mDistance'), Math.round(st.dist) + ' m travelled');
  const rows = $('checkpoints').children;
  (st.cps || []).forEach((cp, i) => {
    const li = rows[i]; if (!li) return;
    const name = 's' + cp.s + (i === st.cp && st.phase !== 'COMPLETE' && st.phase !== 'STANDBY' ? ' current' : '');
    if (li.className !== name) li.className = name;
    set(li.lastChild, STEP_TEXT[cp.s] && cp.s < 3 ? STEP_TEXT[cp.s] : cp.v || (cp.s === 0 ? '' : STEP_TEXT[cp.s]));
  });
  setOn($('modes'), 'mode', st.mode === 'MANUAL' ? 'manual' : 'auto');
}

function syncRobot() {
  const st = store.state; if (!st) return;
  set($('rBatt'), Math.round(st.batt) + ' %'); $('rBattBar').style.width = st.batt + '%';
  $('rBattBar').style.background = st.batt < 25 ? 'var(--bad)' : st.batt < 45 ? 'var(--warn)' : 'var(--ok)';
  const cells = [['Speed', st.spd.toFixed(1), 'm/s'], ['Heading', String(Math.round(st.hdg)).padStart(3, '0'), '°'], ['Delay', store.latency != null ? Math.round(store.latency) : '—', 'ms']];
  for (const s of st.sensors || []) cells.push([s.label, typeof s.v === 'number' ? s.v.toFixed(1) : s.v, s.unit, s.warn]);
  html($('metrics'), cells.map(([k, v, u, warn]) => '<div' + (warn ? ' class="warn"' : '') + '><dt>' + esc(k) + '</dt><dd>' + esc(v) + (u ? '<small>' + esc(u) + '</small>' : '') + '</dd></div>').join(''));
}

// ---------------------------------------------------------------- centre: the stage

const stage = $('stage'), video = $('video'), videoCtx = video.getContext('2d', { alpha: false });
const surround = new Surround($('surround'));
let view = 'ptz', drawnSeq = -1, followHead = true;

const tileOf = (name) => tile(name === 'surround' ? 'pano' : name);
function setView(name) {
  if (name !== 'ptz' && !tileOf(name)) return;
  view = name;
  $('surround').hidden = view !== 'surround'; video.hidden = view === 'surround'; cls(stage, 'surround-view', view === 'surround');
  setOn($('cams'), 'view', view); drawnSeq = -1;
}
$('cams').onclick = (e) => { const b = e.target.closest('button'); if (b) setView(b.dataset.view); };
const thumbs = [...$('cams').querySelectorAll('button')].map((b) => ({ name: b.dataset.view, button: b, canvas: b.querySelector('canvas'), ctx: b.querySelector('canvas').getContext('2d', { alpha: false }) }));

function drawTile(ctx, canvas, frame, t, maxW) {
  // For the surround thumbnail: the middle of the panorama, which is what lies ahead of the robot.
  let sx = t.x, sy = t.y, sw = t.w, sh = t.h;
  if (t.az) { const wide = Math.min(sw, sh * 16 / 9 * 1.6); sx += (sw - wide) / 2; sw = wide; const tall = sw * 9 / 16; if (tall < sh) { sy += (sh - tall) * 0.45; sh = tall; } }
  const w = Math.min(maxW, Math.round(sw)), h = Math.round(w * 9 / 16);
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  ctx.drawImage(frame, sx, sy, sw, sh, 0, 0, w, h);
}

// Asset bearings are relative to the robot's nose now; the picture shows where the nose was a moment ago.
function bearing(a) { const st = store.state; let az = a.az + (st.hdg - store.pose.hdg); az = ((az + 540) % 360) - 180; return { az, el: a.el }; }
function projectPtz(az, el) {
  const pose = store.pose; if (!(pose.fov > 0)) return null;
  const R = Math.PI / 180, p = pose.pan * R, q = pose.tilt * R, a = az * R, e = el * R;
  const d = [Math.cos(e) * Math.sin(a), Math.sin(e), Math.cos(e) * Math.cos(a)];
  const z = d[0] * Math.cos(q) * Math.sin(p) + d[1] * Math.sin(q) + d[2] * Math.cos(q) * Math.cos(p);
  if (z < 0.08) return null;
  const x = d[0] * Math.cos(p) - d[2] * Math.sin(p), y = -d[0] * Math.sin(q) * Math.sin(p) + d[1] * Math.cos(q) - d[2] * Math.sin(q) * Math.cos(p);
  const tv = Math.tan(pose.fov * R / 2), u = 0.5 + x / z / (tv * 16 / 9) / 2, v = 0.5 - y / z / tv / 2;
  return u < 0.07 || u > 0.93 || v < 0.1 || v > 0.98 ? null : { u, v };
}

const tagBox = $('tags'), tagEls = new Map(), floatCard = $('floatCard'), visionBox = $('vision');
// AI vision: the detector's boxes on the inspection or thermal picture (the main picture shows the ptz tile 1:1).
function syncVision() {
  const st = store.state, list = st && Array.isArray(st.vision) && (view === 'ptz' || view === 'thermal') && store.frame ? st.vision : [];
  const status = {}; for (const a of (st && st.assets) || []) status[a.id] = a;
  html(visionBox, list.map((v) => {
    const [u0, v0, u1, v1] = v.box || [0, 0, 0, 0]; if (u1 - u0 < 0.01 || v1 - v0 < 0.01) return '';
    const a = status[v.id], cls2 = 'vbox ' + (v.kind === 'asset' ? 's' + (a ? a.s : 0) + (a && a.sel ? ' sel' : '') : v.kind) + (v0 < 0.12 ? ' low' : '');
    const label = esc(v.kind === 'asset' ? v.label : v.label || v.kind) + (v.value ? ' · ' + esc(v.value) : '');
    return '<div class="' + cls2 + '" data-id="' + esc(v.kind === 'asset' ? v.id : '') + '" style="left:' + (u0 * 100).toFixed(2) + '%;top:' + (v0 * 100).toFixed(2) + '%;width:' + ((u1 - u0) * 100).toFixed(2) + '%;height:' + ((v1 - v0) * 100).toFixed(2) + '%"><span>' + label + '<em>' + Math.round((v.conf || 0) * 100) + '%</em></span></div>';
  }).join(''));
  // Labels must not cover each other or the alert banner: above the box, else below it, else inside it.
  const taken = [], frame = stage.getBoundingClientRect();
  for (const el of [$('alertBanner'), $('stopped').firstChild, $('liveChip'), $('viewName'), $('zoomChip'), stage.querySelector('.stage-bottom'), $('tools')]) {
    if (el && el.offsetParent !== null && !el.closest('[hidden]')) taken.push(el.getBoundingClientRect());
  }
  const hit = (r) => r.top < frame.top + 4 || r.bottom > frame.bottom - 4 || r.left < frame.left + 2 || r.right > frame.right - 2
    || taken.some((p) => r.left < p.right && r.right > p.left && r.top < p.bottom && r.bottom > p.top);
  for (const box of visionBox.children) {
    const label = box.firstChild; label.style.top = '';
    let placed = false;
    for (const mode of ['', 'low', 'inside']) {
      box.classList.remove('low', 'inside'); if (mode) box.classList.add(mode);
      if (!hit(label.getBoundingClientRect())) { placed = true; break; }
    }
    if (!placed) {      // inside the box, stepping down past whatever covers its top
      const height = box.getBoundingClientRect().height;
      for (let offset = 4; offset < height - 20; offset += 12) { label.style.top = offset + 'px'; if (!hit(label.getBoundingClientRect())) break; }
    }
    taken.push(label.getBoundingClientRect());
  }
  return list.length > 0 || (st && Array.isArray(st.vision) && (view === 'ptz' || view === 'thermal'));
}
visionBox.addEventListener('click', (e) => { const b = e.target.closest('.vbox'); if (b && b.dataset.id && !viewerOnly) send('select', { s: b.dataset.id }); });
// Place the floating card beside the selected equipment; it hides when the equipment is out of the picture
// (the full card stays in the right-hand column).
function placeFloat(at, box) {
  if (!at) { floatCard.hidden = true; return; }
  floatCard.hidden = false;
  const r = stage.getBoundingClientRect(), w = floatCard.offsetWidth || 300, h = floatCard.offsetHeight || 170;
  // beside the equipment, never on it: next to its AI-vision box when there is one, else next to its point
  const x0 = (box ? box[0] : at.u) * r.width, x1 = (box ? box[2] : at.u) * r.width, y = (box ? box[1] : at.v) * r.height;
  const gap = box ? 14 : 26, right = x1 + gap + w < r.width - 12, leftFits = x0 - gap - w > 12;
  const top = !$('alertBanner').hidden ? 118 : 52;
  let left = right ? x1 + gap : leftFits ? x0 - gap - w : r.width - w - 12;
  floatCard.style.left = Math.max(12, Math.min(r.width - w - 12, left)) + 'px';
  floatCard.style.top = Math.max(top, Math.min(r.height - h - 56, y - 10)) + 'px';
  cls(floatCard, 'right', right); cls(floatCard, 'left', !right && leftFits);
}
function syncTags() {
  const byVision = syncVision();      // where the detector reports, its boxes stand in for the labels
  const st = store.state, list = st && view !== 'uav' && store.frame && !byVision ? st.assets || [] : [], seen = new Set();
  for (const a of list) {
    const b = bearing(a), at = (a.d < 45 || a.sel) ? (view === 'surround' ? surround.project(b.az, b.el) : projectPtz(b.az, b.el)) : null;
    if (!at) continue;
    seen.add(a.id);
    let el = tagEls.get(a.id);
    if (!el) { el = document.createElement('div'); el.innerHTML = '<i></i><span></span><b></b>'; el.onclick = (e) => { e.stopPropagation(); if (!viewerOnly) send('select', { s: a.id }); }; tagBox.appendChild(el); tagEls.set(a.id, el); }
    const name = 'tag s' + a.s + (a.sel ? ' sel' : ''); if (el.className !== name) el.className = name;
    set(el.children[1], a.label); set(el.children[2], a.value);
    el.style.left = (at.u * 100).toFixed(2) + '%'; el.style.top = (at.v * 100).toFixed(2) + '%';
  }
  for (const [id, el] of tagEls) if (!seen.has(id)) { el.remove(); tagEls.delete(id); }
  const card = st && st.card && st.card.open ? st.card : null, sel = card && ((st && st.assets) || []).find((a) => a.sel);
  let at = null, vbox = null;
  // during an open alert on this asset the banner and the incident panel already say it all
  const alerting = st && st.alert && st.alert.active && (st.alert.state === 'ACTIVE' || st.alert.state === 'ACKNOWLEDGED') && card && card.label === st.alert.asset;
  if (card && store.frame && view !== 'uav' && !alerting && $('summary').hidden) {     // nothing floats over the mission summary
    const v = byVision && (st.vision || []).find((d) => d.kind === 'asset' && d.id === card.id);
    if (v) vbox = v.box;
    const b = sel ? bearing(sel) : { az: card.az || 0, el: card.el || 0 };
    at = view === 'surround' ? surround.project(b.az, b.el) : projectPtz(b.az, b.el);
  }
  placeFloat(at, vbox);
  for (const [id, el] of tagEls) cls(el, 'under-card', !!(sel && id === sel.id && !floatCard.hidden));   // the card stands in for its label
}

function syncStage() {
  const st = store.state, live = store.connected && store.robot && !!st;
  cls($('liveChip'), 'off', !live || !store.frame);
  set($('viewName'), VIEWS[view]);
  // Fallbacks: the last picture stays (dimmed) with the reason on it; the full veil only before any picture arrived.
  const link = health(), veil = $('veil'), showing = !!store.frame && !store.switching && (live || link === 'robot' || link === 'offline');
  $('health').hidden = link === 'ok' || !showing;
  if (link !== 'ok') { set($('hTitle'), HEALTH_TEXT[link]); set($('hDetail'), link === 'offline' ? 'The page reconnects by itself. The robot holds its position when nobody is in control.' : link === 'robot' ? 'The site workstation restarts the robot by itself. The last picture is shown.' : 'The site restarts the encoder by itself. Telemetry and controls still work.'); }
  video.style.opacity = link === 'ok' ? '' : '0.45';
  $('stopped').hidden = !(st && st.paused);
  const stopBtn = $('stopBtn'); cls(stopBtn, 'resume', !!(st && st.paused)); set(stopBtn.lastChild, st && st.paused ? 'Resume robot' : 'Stop robot');
  stopBtn.disabled = !st;
  cls(veil, 'off', showing);
  if (!showing) set($('veilText'), !store.secure ? 'Open the secure address to see live video' : !store.connected ? 'Connecting to the site gateway' : store.switching ? 'Moving to ' + store.switching.name
    : !store.robot ? 'Waiting for the robot at the site' : 'Starting the video link');
  if (!st) return;
  set($('cams').querySelector('[data-view=surround] span'), st.pano === 'full' ? 'Surround · full 360°' : 'Surround · operator view');
  set($('zoomChip'), view === 'surround' ? (store.head && followHead && performance.now() - store.head.at < 1500 ? 'Following the headset' : 'Drag to look around') : view === 'uav' ? 'Aerial' : (50 / Math.max(1, st.fov)).toFixed(1) + '×');
  set($('modeChip'), st.mode === 'MANUAL' ? 'MANUAL' : 'AUTO'); cls($('modeChip'), 'manual', st.mode === 'MANUAL');
  set($('statusText'), st.reading ? st.target + ' · ' + st.reading + (st.verdict ? ' · ' + st.verdict : '') : st.status);
  const a = st.alert || {}, urgent = a.active && (a.state === 'ACTIVE' || a.state === 'ACKNOWLEDGED');
  $('alertBanner').hidden = !urgent;
  if (urgent) {
    cls($('alertBanner'), 'ack', a.state === 'ACKNOWLEDGED');
    set($('abTitle'), a.severity + ' · ' + a.title); set($('abDetail'), a.metric + ' ' + a.value + ' · limit ' + a.limit);
    set($('abAction'), a.state === 'ACTIVE' ? 'Acknowledge' : (store.site && store.site.response) || 'Dispatch response');
  }
  const done = st.phase === 'COMPLETE' && !!store.report;
  $('summary').hidden = !done;
  if (done) {
    const r = store.report;
    set($('sTitle'), r.mission + ' · ' + r.site);
    html($('sFigures'), [['Checkpoints', r.checkpoints], ['Findings', r.anomalies], ['Alert response', r.incident ? Math.round(r.responseSec) + ' s' : '—'], ['Duration', span(r.duration)]]
      .map(([k, v]) => '<div><dt>' + k + '</dt><dd>' + esc(v) + '</dd></div>').join(''));
  }
}
$('abAction').onclick = () => act('primary');
const openReport = () => window.open(store.reportReady ? store.reportReady.url : '/report/current', '_blank');
$('sReport').onclick = openReport;
async function showReports() {
  const st = store.state, done = !!store.reportReady && !!st && st.phase === 'COMPLETE';
  html($('repCurrent'), '<div><span class="eyebrow">' + (done ? 'Finished mission' : 'Mission in progress · interim report') + '</span><b>' + esc(store.site ? store.site.mission + ' · ' + store.site.name : 'Current mission') + '</b><small class="mute">'
    + (st ? st.done + ' of ' + st.total + ' checkpoints · ' + span(st.elapsed) : '') + '</small></div><a class="button primary" target="_blank" href="' + (done ? store.reportReady.url : '/report/current') + '">Open</a><a class="button" target="_blank" href="' + (done ? store.reportReady.pdf : '/report/current.pdf') + '">PDF</a>');
  $('reports').hidden = false;
  try {
    const list = await (await fetch('/api/missions', { cache: 'no-store' })).json();
    const label = { complete: ['Complete', 'ok'], in_progress: ['In progress', 'info'], aborted: ['Interrupted', 'warn'] };
    html($('repList'), list.length ? list.slice(0, 20).map((m) => '<li><div><span>' + esc(m.site) + '</span><br><small>' + esc(m.id) + ' · ' + esc(new Date(m.started).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })) + ' · ' + m.findings + ' findings</small></div>'
      + '<span class="chip ' + (label[m.status] || ['', ''])[1] + '">' + (label[m.status] || [m.status])[0] + '</span><a class="button" target="_blank" href="/report/' + encodeURIComponent(m.id) + '">Open</a><a class="button" target="_blank" href="/report/' + encodeURIComponent(m.id) + '.pdf">PDF</a></li>').join('')
      : '<li><small>No missions recorded yet.</small></li>');
  } catch (e) { html($('repList'), '<li><small>The mission list is not available right now.</small></li>'); }
}
$('reportBtn').onclick = showReports;
$('sAgain').onclick = () => send('mission', { s: 'restart' });

let tick = 0;
function frameLoop() {
  requestAnimationFrame(frameLoop);
  if (document.body.classList.contains('headset')) return;
  const frame = store.frame; tick++;
  if (frame && store.frameSeq !== drawnSeq) {
    const fw = frame.displayWidth, fh = frame.displayHeight;
    if (view === 'surround') {
      const head = store.head && performance.now() - store.head.at < 1500 ? store.head : null;
      if (head && followHead) surround.look(surround.yaw + (((head.az - surround.yaw) + 540) % 360 - 180) * 0.2, surround.pitch + (head.el - surround.pitch) * 0.2);
      surround.draw(frame, store.frameSeq, tile('pano'), fw, fh, tile('focus'), store.pose);
    } else { const t = tile(view) || tile('ptz'); if (t) drawTile(videoCtx, video, frame, t, 1920); }
    // thumbnails at a third of the rate
    if (tick % 3 === 0) for (const th of thumbs) { const t = tileOf(th.name); cls(th.button, 'none', !t); if (t) drawTile(th.ctx, th.canvas, frame, t, 384); }
    drawnSeq = store.frameSeq;
  }
  if (tick % 2 === 0) syncTags();
  if (sound.listening) $('aOrb').style.setProperty('--level', sound.level.toFixed(2));
  if (tick % 15 === 0) { syncStage(); syncAssistant(); }
  if (tick % 4 === 0) paintMap();
}

// pointer on the stage: click selects, drag aims (or looks around the surround view), wheel zooms
let drag = null, dragPan = 0, dragTilt = 0, zoomStep = 0, travel = 0;
stage.addEventListener('pointerdown', (e) => { if (e.target.closest('button, .tag')) return; drag = { x: e.clientX, y: e.clientY }; travel = 0; stage.setPointerCapture(e.pointerId); });
stage.addEventListener('pointermove', (e) => {
  if (!drag) return;
  const r = stage.getBoundingClientRect(), dx = e.clientX - drag.x, dy = e.clientY - drag.y;
  travel += Math.abs(dx) + Math.abs(dy);
  if (travel > 5) {
    if (view === 'surround') { followHead = false; surround.look(surround.yaw - dx / r.height * surround.fov, surround.pitch + dy / r.height * surround.fov); drawnSeq = -1; }
    else if (!viewerOnly && view !== 'uav') { const fov = store.state ? store.state.fov : 50; dragPan -= dx / r.height * fov; dragTilt += dy / r.height * fov; }
  }
  drag = { x: e.clientX, y: e.clientY };
});
stage.addEventListener('pointerup', (e) => {
  if (drag && travel <= 5 && !viewerOnly) {
    const r = stage.getBoundingClientRect(), u = (e.clientX - r.left) / r.width, v = (e.clientY - r.top) / r.height;
    if (view === 'surround') { const d = surround.direction(u, v); send('pickdir', { a: d.az, b: d.el }); }
    else if (view !== 'uav') send('pick', { a: u, b: v });
  }
  drag = null;
});
stage.addEventListener('dblclick', () => { if (view === 'surround') followHead = true; });
stage.addEventListener('wheel', (e) => {
  e.preventDefault();
  if (view === 'surround') { surround.fov = Math.max(30, Math.min(95, surround.fov * Math.exp(e.deltaY * 0.001))); surround.look(surround.yaw, surround.pitch); drawnSeq = -1; }
  else if (!viewerOnly) zoomStep -= e.deltaY * 0.0012;
}, { passive: false });
setInterval(() => { if (dragPan || dragTilt || zoomStep) { send('ptz', { a: dragPan, b: dragTilt, c: zoomStep }); dragPan = dragTilt = zoomStep = 0; } }, 50);

// ---------------------------------------------------------------- map and log

const mapCanvas = $('map'), mapCtx = mapCanvas.getContext('2d'); let mapSize = [0, 0, 1];
new ResizeObserver(() => { const r = mapCanvas.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1); mapSize = [r.width, r.height, dpr]; mapCanvas.width = Math.max(1, Math.round(r.width * dpr)); mapCanvas.height = Math.max(1, Math.round(r.height * dpr)); paintMap(); }).observe(mapCanvas);
function paintMap() { const [w, h, dpr] = mapSize; if (w < 8) return; mapCtx.setTransform(dpr, 0, 0, dpr, 0, 0); drawMap(mapCtx, w, h, store, performance.now()); }
mapCanvas.onclick = (e) => { const r = mapCanvas.getBoundingClientRect(), id = mapPick(r.width, r.height, store, e.clientX - r.left, e.clientY - r.top); if (id && !viewerOnly) send('select', { s: id }); };

function buildEvents() {
  const list = store.events.slice(-40).reverse();
  set($('eCount'), list.length ? list.length + (list.length === 1 ? ' event' : ' events') : '');
  html($('events'), list.length ? list.map((e) => '<li class="' + esc(e.level) + '"><time>' + clock(e.ts) + '</time><i></i><span>' + esc(e.text) + '</span></li>').join('')
    : '<li><time></time><i></i><span class="mute">Events from the site appear here</span></li>');
}

function buildEvidence() {
  const box = $('evidence'), shots = store.shots.slice(-6).reverse();
  set($('evCount'), store.shots.length ? store.shots.length + (store.shots.length === 1 ? ' photo' : ' photos') : '');
  if (!shots.length) { box.innerHTML = '<span class="none">Photos taken by the robot appear here</span>'; return; }
  box.replaceChildren();
  function open(shot, trigger) {
    const lb = $('lightbox'), sim = shot.sim, note = sim && sim.operatorNote;
    const captured = [];
    if (Number.isFinite(shot.ts)) captured.push(new Date(shot.ts).toISOString());
    if (sim) {
      captured.push('SIM', sim.site, sim.asset || sim.fixture, sim.camera || 'PTZ');
      if (Number.isFinite(sim.simTime)) captured.push(sim.simTime.toFixed(2) + ' s at capture');
      if (Number.isFinite(sim.playback)) captured.push(sim.playback + '× playback');
      if (sim.hasReading && Number.isFinite(sim.value)) captured.push(sim.value.toFixed(2) + ' ' + (sim.unit || ''));
      if (sim.variant) captured.push(sim.variant);
      if (sim.run) captured.push('Run ' + sim.run);
    }
    $('frozenImage').src = shot.url;
    set(lb.querySelector('.caption'), [shot.id, shot.caption].filter(Boolean).join(' · '));
    set($('evidenceCaptureTime'), captured.filter(Boolean).join(' · '));
    $('evidenceOperatorNote').hidden = !note;
    set($('evidenceOperatorNote'), note ? 'Operator observation · ' + note : '');
    $('evidenceLive').hidden = !sim;
    lb.hidden = false;
    const closer = $('closeEvidence');
    closer.focus();
    let pending = 0;
    function close() {
      cancelAnimationFrame(pending);
      lb.hidden = true;
      (trigger.isConnected ? trigger : box.querySelector('button'))?.focus();
    }
    lb.onclick = event => { if (event.target === lb || event.target === closer) close(); };
    lb.onkeydown = event => {
      if (event.key === 'Escape') { event.stopPropagation(); close(); }
      if (event.key === 'Tab') { event.preventDefault(); closer.focus(); }
    };
    if (!sim) return;
    const canvas = $('evidenceLiveFrame'), context = canvas.getContext('2d', {alpha:false});
    let sequence = -1, sampledAt = -Infinity;
    function drawLive(now) {
      if (lb.hidden) return;
      if (now - sampledAt >= 70) {
        sampledAt = now;
        const st = store.state, area = tile('ptz');
        const fresh = store.connected && store.robot && !store.switching && store.frame && area && now - store.frameAt < 2500;
        canvas.hidden = !fresh;
        if (fresh && sequence !== store.frameSeq) {
          drawTile(context, canvas, store.frame, area, 480);
          sequence = store.frameSeq;
        }
        if (fresh) {
          const label = ['Live', store.site?.name || st?.site];
          if (Number.isFinite(st?.simTime)) label.push(st.simTime.toFixed(1) + ' s');
          if (st?.proximityHold) label.push('Stop · ' + (st.proximitySector || 'sensor'));
          set($('evidenceLiveState'), label.filter(Boolean).join(' · '));
        } else set($('evidenceLiveState'), 'Waiting for current PTZ video');
      }
      pending = requestAnimationFrame(drawLive);
    }
    pending = requestAnimationFrame(drawLive);
  }
  for (const shot of shots) {
    const button = document.createElement('button'), img = document.createElement('img'), tag = document.createElement('b');
    img.src = shot.url; img.alt = shot.caption || shot.id; tag.textContent = shot.id;
    button.title = shot.caption || shot.id; button.append(img, tag);
    button.onclick = () => open(shot, button);
    box.appendChild(button);
  }
}
$('lightbox').onclick = () => { $('lightbox').hidden = true; };

// ---------------------------------------------------------------- right column: asset, incident, list

let tab = 'asset', lastCardId = '', lastAlertState = '';
function setTab(name) { tab = name; setOn($('ctxTabs'), 'tab', name); $('tabAsset').hidden = name !== 'asset'; $('tabIncident').hidden = name !== 'incident'; $('tabAi').hidden = name !== 'ai'; $('tabList').hidden = name !== 'list'; }
const insightOf = (id) => (store.insights && store.insights.assets ? store.insights.assets.find((a) => a.id === id) : null);
const minutes = (s) => (s < 90 ? Math.round(s) + ' s' : '~' + Math.round(s / 60) + ' min');
function insightLine(i) {
  if (!i) return '';
  const rate = i.trend === 'stable' ? 'Stable' : (i.trend === 'rising' ? 'Rising ' : 'Falling ') + Math.abs(i.rate).toFixed(Math.abs(i.rate) < 1 ? 2 : 1) + ' ' + (i.unit || '') + '/' + (i.per || 'min');
  return rate + (i.forecast && i.forecast.seconds > 0 ? ' · leaves its band in ' + minutes(i.forecast.seconds) : '');
}
function syncInsights() {
  const ins = store.insights, rows = ins && ins.assets ? ins.ranking.map((id) => ins.assets.find((a) => a.id === id)).filter(Boolean) : [];
  $('aiEmpty').hidden = rows.length > 0; $('aiBody').hidden = !rows.length;
  if (!rows.length) return;
  set($('aiSummary'), ins.summary || '');
  html($('aiRanking'), rows.map((i) => '<li class="' + esc(i.risk) + '" data-id="' + esc(i.id) + '"><b>' + Math.round(i.health) + '</b><div><span>' + esc(i.label) + '</span><small class="' + (i.forecast ? 'warn' : '') + '">' + esc(insightLine(i))
    + (i.anomaly >= 0.6 ? ' · unusual behaviour' : '') + '</small></div><em>' + esc(i.value + ' ' + (i.unit || '')) + (i.since ? '<i>' + (i.since.delta >= 0 ? '+' : '') + i.since.delta + ' since last patrol</i>' : '') + '</em></li>').join(''));
}
$('aiRanking').onclick = (e) => { const li = e.target.closest('li'); if (li && !viewerOnly) { send('select', { s: li.dataset.id }); setTab('asset'); } };
$('ctxTabs').onclick = (e) => { const b = e.target.closest('button'); if (b) setTab(b.dataset.tab); };

function sparkline(card) {
  const t = card.trend || []; if (t.length < 2) return '';
  const lo = Math.min(...t, card.min), hi = Math.max(...t, card.max), pad = (hi - lo) * 0.12 || 1, a = lo - pad, b = hi + pad;
  const Y = (v) => (56 - (v - a) / (b - a) * 56).toFixed(1), color = ['#34c77b', '#f5a623', '#f0454f'][card.status] || '#34c77b';
  const pts = t.map((v, i) => (i / (t.length - 1) * 160).toFixed(1) + ',' + Y(v)).join(' ');
  const band = card.max > card.min ? '<rect x="0" y="' + Y(card.max) + '" width="160" height="' + Math.max(1, Y(card.min) - Y(card.max)).toFixed(1) + '" fill="rgba(52,199,123,0.12)"/>' : '';
  return band + '<polyline points="' + pts + '" fill="none" stroke="' + color + '" stroke-width="1.8" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>'
    + '<circle cx="160" cy="' + Y(t[t.length - 1]) + '" r="2.6" fill="' + color + '"/>';
}

function syncFloat(card) {
  if (!card) { floatCard.hidden = true; return; }
  const status = STATUS[card.status] || STATUS[0];
  floatCard.className = 'float s' + card.status + (floatCard.classList.contains('left') ? ' left' : ' right');
  set($('fId'), card.id); set($('fName'), card.label);
  set($('fStatus'), card.flagged ? 'FLAGGED' : card.instrument ? status[0] : 'VISUAL'); $('fStatus').className = 'chip ' + (card.flagged ? 'warn' : card.instrument ? status[1] : 'info');
  set($('fValue'), card.instrument ? card.value : ''); set($('fBand'), card.instrument ? 'allowed ' + card.band : card.note || 'Visual inspection');
  const step = orderStep(card);
  html($('fActions'), (step ? '<button class="wide primary" data-act="' + step.id + '">' + step.label + '</button>' : '') + '<button data-act="inspect">Inspect</button><button data-act="goto">Go to</button><button data-act="snapshot">Photo</button>');
}
$('fActions').onclick = (e) => { const b = e.target.closest('button'); if (b && !viewerOnly) act(b.dataset.act); };
$('fClose').onclick = () => { if (!viewerOnly) act('deselect'); else floatCard.hidden = true; };

function syncAsset() {
  const st = store.state, card = st && st.card && st.card.open ? st.card : null;
  syncFloat(card);
  $('assetEmpty').hidden = !!card; $('assetCard').hidden = !card;
  if (!card) { if (lastCardId && tab === 'asset') setTab('list'); lastCardId = ''; return; }
  if (card.id !== lastCardId) { lastCardId = card.id; if (!(st.alert && st.alert.active && (st.alert.state === 'ACTIVE' || st.alert.state === 'ACKNOWLEDGED'))) setTab('asset'); }
  const status = STATUS[card.status] || STATUS[0];
  set($('cId'), card.id + (card.instrument ? (card.onRoute ? ' · On patrol route' : ' · Off route') : ' · Visual inspection'));
  set($('cName'), card.label);
  set($('cStatus'), card.flagged ? 'FLAGGED' : card.instrument ? status[0] : 'VISUAL'); $('cStatus').className = 'chip ' + (card.flagged ? 'warn' : card.instrument ? status[1] : 'info');
  $('assetCard').querySelector('.reading').hidden = !card.instrument; $('cGauge').hidden = !card.instrument; $('cOrder').hidden = !card.instrument;
  if (card.instrument) {
    set($('cMetric'), card.metric);
    const number = card.unit && card.value.endsWith(card.unit) ? card.value.slice(0, -card.unit.length).trim() : card.value;
    html($('cValue'), esc(number) + (card.unit ? '<small>' + esc(card.unit) + '</small>' : '')); $('cValue').className = 'big mono s' + card.status;
    set($('cBand'), 'Allowed ' + card.band);
    html($('cTrend'), sparkline(card));
    const span0 = (card.max - card.min) || Math.abs(card.max) || 1, lo = card.min - span0 * 0.35, hi = card.max + span0 * 0.6, pos = (v) => Math.max(0, Math.min(100, (v - lo) / (hi - lo) * 100));
    const allowed = $('cGauge').children[0], marker = $('cGauge').children[1];
    allowed.style.left = pos(card.min) + '%'; allowed.style.width = (pos(card.max) - pos(card.min)) + '%';
    marker.style.left = pos(card.v) + '%'; marker.style.background = ['var(--text)', 'var(--warn)', 'var(--bad)'][card.status] || 'var(--text)';
    html($('cOrder').firstElementChild, ORDER_LABELS.map((l, i) => '<li class="' + (card.order > i || card.order === 4 ? 'done' : card.order === i && (card.order > 0 || card.status > 0) ? 'now' : '') + '">' + l + '</li>').join(''));
    set($('cOrderText'), (card.orderId ? card.orderId + ' · ' : '') + (card.orderText || 'No work order'));
  }
  const ai = card.instrument ? insightOf(card.id) : null;
  $('cAi').hidden = !ai;
  if (ai) {
    const bar = $('cAi').querySelector('.hbar'); bar.className = 'hbar ' + ai.risk; bar.firstChild.style.width = Math.max(4, ai.health) + '%';
    cls($('cAi'), 'warn', !!ai.forecast); set($('cAiText'), 'Health ' + Math.round(ai.health) + ' · ' + insightLine(ai) + (ai.since ? ' · ' + (ai.since.delta >= 0 ? '+' : '') + ai.since.delta + ' since last patrol' : ''));
  }
  html($('cFacts'), [['Distance', Math.round(card.dist) + ' m'], ['Last check', card.inspected || '—'], ['Checks', card.inspections], ['Photos', card.photos]]
    .map(([k, v]) => '<div><dt>' + k + '</dt><dd>' + esc(v) + '</dd></div>').join(''));
  const step = orderStep(card), near = card.dist < 14;
  html($('cActions'), (step ? '<button class="wide primary" data-act="' + step.id + '">' + step.label + '</button>' : '')
    + '<button data-act="inspect"' + (near ? '' : ' title="Send the robot closer first"') + '>Inspect</button><button data-act="goto">Go to</button><button data-act="snapshot">Photo</button><button data-act="flag">' + (card.flagged ? 'Unflag' : 'Flag') + '</button>');
  html($('cLog'), (card.note ? ['Note · ' + card.note] : []).concat((card.log || []).slice(-3).reverse()).map((l) => '<li>' + esc(l) + '</li>').join(''));
}
$('cActions').onclick = (e) => { const b = e.target.closest('button'); if (b) act(b.dataset.act); };

function syncIncident() {
  const st = store.state, a = st && st.alert && st.alert.active ? st.alert : null;
  $('incidentEmpty').hidden = !!a; $('incidentCard').hidden = !a;
  cls($('incidentDot'), 'on', !!a && a.state !== 'RESOLVED');
  const state = a ? a.state : '';
  if (state !== lastAlertState) { if (state === 'ACTIVE' || (state === 'ACKNOWLEDGED' && !lastAlertState)) setTab('incident'); lastAlertState = state; }
  if (!a) { set($('incidentWatch'), st ? 'AI monitoring is watching ' + (st.assets || []).length + ' assets on this site.' : 'AI monitoring is watching the site.'); return; }
  const at = ALERT_STEPS.indexOf(a.state), calm = a.state === 'RESOLVED';
  set($('iId'), a.id + ' · ' + a.severity); set($('iTitle'), a.title);
  set($('iState'), a.state); $('iState').className = 'chip ' + (calm ? 'ok' : a.state === 'ACTIVE' ? 'bad' : 'warn');
  set($('iDetail'), a.detail); set($('iMetric'), a.metric); set($('iValue'), a.value); set($('iLimit'), a.limit);
  cls($('incidentCard').querySelector('.versus'), 'calm', calm);
  set($('iClockLabel'), a.eta > 0 && a.state === 'DISPATCHED' ? 'Crew arrives' : 'Elapsed');
  set($('iClock'), a.eta > 0 && a.state === 'DISPATCHED' ? Math.ceil(a.eta) + ' s' : span((Date.now() - a.since) / 1000));
  html($('iSteps'), ALERT_LABELS.map((l, i) => '<li class="' + (i < at || calm ? 'done' : i === at ? 'now' : '') + '">' + l + '</li>').join(''));
  set($('iNote'), a.note || (a.crew && at >= 2 ? a.crew : ''));
  $('ack').disabled = a.state !== 'ACTIVE'; set($('ack'), a.state === 'ACTIVE' ? 'Acknowledge alert' : 'Acknowledged');
  $('dispatch').disabled = !(a.state === 'ACTIVE' || a.state === 'ACKNOWLEDGED'); set($('dispatch'), at >= 2 ? 'Response dispatched' : (store.site && store.site.response) || 'Dispatch response');
}
$('ack').onclick = () => send('ack'); $('dispatch').onclick = () => send('dispatch');

function syncList() {
  const st = store.state, list = st ? st.assets || [] : [], needy = list.filter((a) => a.s).length;
  set($('attention'), needy || '');
  html($('assetList'), list.map((a, i) => '<li class="s' + a.s + (a.sel ? ' sel' : '') + '" data-id="' + esc(a.id) + '"><i></i><div><span>' + esc(a.label) + '</span><small>' + esc(a.id) + (i < st.route ? ' · checkpoint ' + (i + 1) : ' · off route') + (a.flag ? ' · flagged' : '') + '</small></div><em>' + esc(a.value) + '</em></li>').join(''));
}
$('assetList').onclick = (e) => { const li = e.target.closest('li'); if (li && !viewerOnly) { send('select', { s: li.dataset.id }); setTab('asset'); } };

// ---------------------------------------------------------------- assistant

const STATE_TEXT = { idle: 'Ready', listening: 'Listening', thinking: 'Thinking', speaking: 'Speaking' };
function applyUi(msg) {
  for (const action of msg.ui || []) {
    if (action.ui === 'view') setView({ visual: 'ptz', camera: 'ptz', normal: 'ptz', drone: 'uav', overview: 'uav', pano: 'surround' }[action.s] || action.s);
    else if (action.ui === 'tab') setTab(action.s);
  }
}
function buildChat() {
  const log = store.assistant.log.slice(-12), chat = $('chat');
  const link = (m) => ((m.ui || []).some((a) => a.ui === 'report') ? ' <a href="' + (store.reportReady ? store.reportReady.url : '/report/current') + '" target="_blank">Open the report</a>' : '');
  chat.innerHTML = log.length ? log.map((m) => '<li class="' + esc(m.role) + '">' + esc(m.text) + link(m) + '</li>').join('')
    : '<li class="hint">Ask about the site, or tell the robot what to do. Spoken guidance follows the mission.</li>';
  chat.scrollTop = chat.scrollHeight;
}
function syncAssistant() {
  const a = store.assistant, state = sound.listening ? 'listening' : sound.speaking ? 'speaking' : a.state;
  $('aOrb').className = 'orb ' + state;
  const notice = a.ready === false ? 'The assistant is not running on the site workstation. Every control still works without it.'
    : sound.micError ? 'Microphone not available on this address. Type instead, or talk through the headset.' : '';
  set($('aNotice'), notice); $('aNotice').hidden = !notice;
  $('mic').disabled = a.ready === false || !!sound.micError;
  $('hush').hidden = state !== 'speaking';
  if ($('handsFree').checked !== sound.handsFree) $('handsFree').checked = sound.handsFree;
  set($('aState'), STATE_TEXT[state] || 'Ready'); $('aState').className = 'chip small ' + (state === 'listening' ? 'bad' : state === 'idle' ? 'dark' : 'info');
  if ($('guide').checked !== a.guide) $('guide').checked = a.guide;
  cls($('mic'), 'on', sound.listening);
  const st = store.state, al = st && st.alert && st.alert.active ? st.alert.state : '', card = st && st.card && st.card.open ? st.card : null;
  const ideas = !st ? [] : al === 'ACTIVE' ? ['What happened?', 'Acknowledge the alert', 'What should I do?']
    : al === 'ACKNOWLEDGED' ? ['Dispatch the crew', 'What happened?'] : st.phase === 'COMPLETE' ? ['Summarise the mission', 'Generate the report', 'Restart the mission']
      : card ? ['Tell me about this asset', 'Go to it', card.status ? 'Open a work order' : 'Inspect it']
        : ['Status', 'Anything need attention?', st.mode === 'MANUAL' ? 'Start the patrol' : "What's next?"];
  html($('suggest'), ideas.map((t) => '<button type="button">' + esc(t) + '</button>').join(''));
}
$('suggest').onclick = (e) => { const b = e.target.closest('button'); if (b && !viewerOnly) { unlockAudio(); ask(b.textContent); } };
$('askForm').onsubmit = (e) => { e.preventDefault(); ask($('askText').value); $('askText').value = ''; };
$('guide').onchange = () => setGuide($('guide').checked);
// Tap: hands-free (the site hears when you have finished). Hold: talk until you let go.
let micDown = false;
$('mic').addEventListener('pointerdown', (e) => { e.preventDefault(); if (viewerOnly || $('mic').disabled) return; micDown = true; talkDown(); syncAssistant(); });
addEventListener('pointerup', () => { if (micDown) { micDown = false; talkUp(); syncAssistant(); } });
$('hush').onclick = () => ask('stop talking');
$('handsFree').onchange = () => { sound.handsFree = $('handsFree').checked; };

// ---------------------------------------------------------------- operator input

$('newMission').onclick = () => send('mission', { s: 'restart' });
$('stopBtn').onclick = () => act('halt');
$('resumeBtn').onclick = () => act('resume');
$('tools').onclick = (e) => {
  const b = e.target.closest('button'); if (!b) return;
  ({ zoomin: () => send('ptz', { a: 0, b: 0, c: 0.3 }), zoomout: () => send('ptz', { a: 0, b: 0, c: -0.3 }), centre: () => send('centre'), photo: () => send('snapshot') })[b.dataset.tool]();
};

// Panels open and close; the choice is remembered on this screen.
const FOLD_KEY = 'liveops.folded';
let folded = []; try { folded = JSON.parse(localStorage.getItem(FOLD_KEY) || '[]'); } catch (e) { /* private mode */ }
for (const panel of document.querySelectorAll('[data-panel]')) cls(panel, 'folded', folded.includes(panel.dataset.panel));
document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-fold]'); if (!b) return;
  const panel = b.closest('[data-panel]'); panel.classList.toggle('folded');
  folded = [...document.querySelectorAll('[data-panel].folded')].map((p) => p.dataset.panel);
  try { localStorage.setItem(FOLD_KEY, JSON.stringify(folded)); } catch (err) { /* private mode */ }
});
$('dock').onclick = () => send('mission', { s: 'dock' });
$('modes').onclick = (e) => { if (e.target.dataset.mode) send('mode', { s: e.target.dataset.mode }); };
$('present').onclick = () => { $('director').hidden = !$('director').hidden; syncDirector(); };
$('full').onclick = () => { if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen(); };

const keys = new Set();
const driveKeys = { KeyW: [1, 0], KeyS: [-1, 0], KeyA: [0, -1], KeyD: [0, 1] };
const aimKeys = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] };
let driving = false;
addEventListener('keydown', (e) => {
  if (e.repeat || e.metaKey || e.ctrlKey || e.target === $('askText')) return;
  const cam = { Digit1: 'ptz', Digit2: 'thermal', Digit3: 'surround', Digit4: 'uav' }[e.code];
  if (cam) { setView(cam); return; }
  if (e.code === 'KeyF') { $('full').click(); return; }
  if (viewerOnly) return;
  if (driveKeys[e.code] || aimKeys[e.code]) {
    keys.add(e.code); e.preventDefault();
    if (driveKeys[e.code] && store.state && store.state.mode !== 'MANUAL') send('mode', { s: 'manual' });
    return;
  }
  switch (e.code) {
    case 'KeyM': act('mode'); break;
    case 'KeyC': send('centre'); break;
    case 'KeyI': send('inspect'); break;
    case 'KeyG': send('goto'); break;
    case 'KeyV': if (!keys.has('KeyV')) { keys.add('KeyV'); talkDown(); syncAssistant(); } break;
    case 'KeyH': case 'Pause': act('halt'); break;
    case 'Escape': send('select', { s: '' }); break;
    case 'Space': send('snapshot'); e.preventDefault(); break;
    case 'Enter': { const a = store.state && store.state.alert; if (a && a.active && a.state !== 'DISPATCHED') act('primary'); break; }
    case 'KeyP': $('present').click(); break;
    case 'Slash': $('askText').focus(); e.preventDefault(); break;
    case 'Equal': case 'NumpadAdd': send('ptz', { a: 0, b: 0, c: 0.25 }); break;
    case 'Minus': case 'NumpadSubtract': send('ptz', { a: 0, b: 0, c: -0.25 }); break;
  }
});
addEventListener('keyup', (e) => { if (e.code === 'KeyV' && keys.has('KeyV')) { talkUp(); syncAssistant(); } keys.delete(e.code); });
addEventListener('blur', () => { keys.clear(); micDown = false; if (sound.listening && sound.mode === 'hold') stopTalking(); });
setInterval(() => {
  let f = 0, t = 0, p = 0, q = 0;
  for (const k of keys) { if (driveKeys[k]) { f += driveKeys[k][0]; t += driveKeys[k][1]; } if (aimKeys[k]) { p += aimKeys[k][0]; q += aimKeys[k][1]; } }
  if (f || t) { send('drive', { a: f, b: t }); driving = true; } else if (driving) { send('drive', { a: 0, b: 0 }); driving = false; }
  if (p || q) { const fov = store.state ? store.state.fov : 50; send('ptz', { a: p * fov * 0.05, b: q * fov * 0.04, c: 0 }); }
}, 66);

// presenter panel
const director = $('director');
let followHeadset = true, immersedWas = 0;
// While a visitor is in the headset, the wall display shows what they are looking at.
function syncSpectator() {
  const immersed = (store.stats && store.stats.immersed) || 0;
  if (immersed && !immersedWas && followHeadset && tile('pano')) { followHead = true; setView('surround'); }
  if (!immersed && immersedWas && view === 'surround') setView('ptz');
  immersedWas = immersed;
}
function syncDirector() {
  const st = store.state; if (director.hidden || !st) return;
  setOn(director.querySelector('[data-toggle=loop]'), 'a', st.loop ? 1 : 0);
  setOn(director.querySelector('[data-toggle=autoack]'), 'a', st.autoAck);
  setOn(director.querySelector('[data-toggle=quality]'), 's', st.quality);
  setOn(director.querySelector('[data-toggle=pano]'), 's', st.pano || 'front');
}
director.addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.close !== undefined) { director.hidden = true; return; }
  if (b.dataset.on !== undefined) { const seg = b.closest('.seg'); if (seg.id === 'followSeg') followHeadset = b.dataset.on === '1'; else sound.on = b.dataset.on === '1'; setOn(seg, 'on', b.dataset.on); return; }
  const group = b.closest('[data-toggle]'), fields = {};
  if (b.dataset.s !== undefined) fields.s = b.dataset.s;
  if (b.dataset.a !== undefined) fields.a = Number(b.dataset.a);
  if (group) { send(group.dataset.toggle, fields); if (group.dataset.toggle === 'tour') setOn(group, 'a', fields.a); }
  else if (b.dataset.cmd) send(b.dataset.cmd, fields);
});
if (query.has('director')) director.hidden = false;
for (const el of document.querySelectorAll('.overlay [data-close]')) el.onclick = () => { el.closest('.overlay').hidden = true; };

// ---------------------------------------------------------------- headset pairing helper

function syncPair() {
  if ($('pair').hidden) return;
  const stats = store.stats || {}, relay = stats.relay, state = $('pairState'), url = $('pairUrl');
  set($('pairCmd'), 'curl -fsSL http://' + (stats.host || location.hostname) + ':' + (stats.port || 8600) + '/connect.sh | bash');
  if (relay && relay.url) { set(url, relay.url); url.classList.remove('wait'); $('pairStep1').style.opacity = 0.5; }
  else { set(url, 'appears here once the command in step 1 has run'); url.classList.add('wait'); $('pairStep1').style.opacity = 1; }
  state.className = 'pairstate' + (stats.headsets ? ' good' : relay && !relay.ok ? ' bad' : '');
  set(state, stats.immersed ? 'The headset is inside the site. You are live.'
    : stats.headsets ? 'The headset has opened the page. In the headset press "Enter the site".'
      : relay && !relay.ok ? 'The relay on this Mac is not answering. If macOS asked about incoming connections for ssh, allow it and run the command again.'
        : relay ? 'Mac relay ready. Waiting for the headset to open the address below.' : 'No headset has reached the control room yet.');
}
$('pairBtn').onclick = () => { $('pair').hidden = false; syncPair(); };
$('pairCopy').onclick = () => { navigator.clipboard && navigator.clipboard.writeText($('pairCmd').textContent); set($('pairCopy'), 'Copied'); setTimeout(() => set($('pairCopy'), 'Copy command'), 1500); };

// ---------------------------------------------------------------- data flow

function syncAll() { syncHeader(); syncMission(); syncRobot(); syncStage(); syncAsset(); syncIncident(); syncList(); syncAssistant(); syncDirector(); }
on((type, msg) => {
  if (type === 'link' && store.connected) hello(document.body.classList.contains('headset') ? 'headset' : 'screen');
  if (document.body.classList.contains('headset') && !document.body.classList.contains('sim')) return;
  if (type === 'state') syncAll();
  else if (type === 'event') buildEvents();
  else if (type === 'mission') { buildEvents(); buildEvidence(); }
  else if (type === 'snapshot') buildEvidence();
  else if (type === 'site') { buildSites(); buildEvents(); buildEvidence(); syncAll(); }
  else if (type === 'assistant') { applyUi(msg || {}); buildChat(); syncAssistant(); }
  else if (type === 'insights') { syncInsights(); syncAsset(); }
  else if (type === 'assistant_state') syncAssistant();
  else if (type === 'video') setView(tileOf(view) ? view : 'ptz');
  else if (type === 'stats') { syncHeader(); syncPair(); syncSpectator(); }
  else if (type === 'tick' || type === 'link' || type === 'robot' || type === 'report' || type === 'report_ready' || type === 'switching') syncAll();
  else if (type === 'map') paintMap();
});

// ---------------------------------------------------------------- entry points

if (!store.secure) {
  // Opened by plain http on an address that is not localhost: point at the HTTPS listener on the same host.
  set($('gateCmd'), 'curl -fsSL http://' + location.host + '/connect.sh | bash');
  $('gateMac').hidden = onHeadset;
  $('gateLink').href = 'https://' + location.hostname + ':8643/' + (onHeadset ? '?xr=1' : '');
  fetch('/api/status').then((r) => r.json()).then((s) => { if (s.tls) $('gateLink').href = 'https://' + location.hostname + ':' + s.tls + '/' + (onHeadset ? '?xr=1' : ''); }).catch(() => { });
  $('gate').hidden = false;
}

// Which build of the control room this page runs, and whether the site now serves a newer one. A page left
// open on a headset or a laptop picks up an update by itself, but never in the middle of a headset session.
const BUILD_FILES = ['./', 'app.css', 'js/app.js', 'js/net.js', 'js/voice.js', 'js/map.js', 'js/surround.js', 'js/panels.js', 'js/xr.js'];
async function servedBuild() {
  const stamps = await Promise.all(BUILD_FILES.map(async (file) => {
    const r = await fetch(file, { method: 'HEAD', cache: 'no-store' });
    return r.ok ? Date.parse(r.headers.get('last-modified') || '') || 0 : 0;
  }));
  return Math.max(...stamps);
}
let loadedBuild = 0, checking = false;
async function watchBuild() {
  if (checking || query.has('nobuild')) return; checking = true;
  try {
    const served = await servedBuild(), label = (ms) => new Date(ms).toLocaleTimeString('en-GB');
    if (served && !loadedBuild) { loadedBuild = served; store.build = label(served); report('info', 'control room build ' + store.build); }
    else if (served > loadedBuild) {
      store.updateReady = true;
      if (!document.body.classList.contains('headset')) { report('info', 'newer build ' + label(served) + ' on the site · reloading'); setTimeout(() => location.reload(), 400); }
    }
  } catch (e) { /* the site is unreachable: try again on the next round */ }
  checking = false;
}
watchBuild(); setInterval(watchBuild, 15000);

async function setupHeadset() {
  const support = await headsetSupport();
  hello('screen', { ar: support.ar, vr: support.vr });
  if (query.has('mirror')) { document.body.classList.add('sim', 'headset'); startMirror($('xr')); return; }
  if (query.has('simxr')) { document.body.classList.add('sim', 'headset'); startSimulation($('xr'), query.get('simxr') || 'vr'); return; }
  if (!support.ar && !support.vr) return;
  const enter = async (mode) => {
    $('entry').hidden = true; unlockAudio();
    // The microphone prompt has to be answered on the flat page; a refusal only disables talking to the assistant.
    await Promise.race([prepareMic(), new Promise((done) => setTimeout(done, 8000))]);
    try {
      document.body.classList.add('headset'); hello('headset'); report('info', 'entering ' + mode);
      await startHeadset($('xr'), mode, (exited) => { if (!exited) { $('entry').hidden = false; $(mode === 'immersive-ar' ? 'enterAR' : 'enterVR').focus(); set($('entryText'), 'Pull the trigger on the blue button to go back into the headset view.'); } document.body.classList.remove('headset'); hello('screen'); report('info', 'headset session ended'); syncAll(); watchBuild(); });
    } catch (error) {
      document.body.classList.remove('headset'); hello('screen'); report('error', 'headset session failed: ' + error.message);
      set($('entryText'), 'The headset session could not start (' + error.message + '). Try the other mode.'); $('entry').hidden = false;
    }
  };
  $('headset').hidden = false;
  $('headset').onclick = () => { $('entry').hidden = false; };
  $('enterAR').hidden = !support.ar; $('enterVR').hidden = !support.vr;
  $('enterAR').onclick = () => enter('immersive-ar');
  $('enterVR').onclick = () => enter('immersive-vr');
  // coming back from the physical robot's headset view: offer the same mode first (or enter it where the browser grants it)
  const resume = sessionStorage.getItem('xrResume');
  if (resume) {
    sessionStorage.removeItem('xrResume');
    const b = $(resume === 'immersive-ar' ? 'enterAR' : 'enterVR'); if (b) setTimeout(() => b.focus(), 50);
    set($('entryText'), 'Press ' + (resume === 'immersive-ar' ? 'Mixed reality window' : 'Enter the site (VR)') + ' to go back into the headset view.');
    if (navigator.xr && 'onsessiongranted' in navigator.xr) navigator.xr.addEventListener('sessiongranted', () => enter(resume), { once: true });
  }
  if (query.has('xr') || onHeadset) $('entry').hidden = false;
}

setView('ptz'); setTab('list'); buildChat(); buildEvents(); buildEvidence();
start();
requestAnimationFrame(frameLoop);
setupHeadset();
