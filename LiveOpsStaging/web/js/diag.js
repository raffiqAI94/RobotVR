// Diagnostics overlay for the operator screen: every stage of the stream as measured right now, off by default.
// Toggle with the ` key (or open the page with ?diag). Export saves the last 10 minutes as JSON for offline analysis.
// Nothing here runs while the overlay is closed, except the 1 s sample of what this page already knows.
import { store } from './net.js';

const SAMPLES = 600;
const samples = [];
let box = null, timer = 0, open = false, last = null;

const n = (v, d = 0, unit = '') => (v == null || Number.isNaN(v) ? '—' : Number(v).toFixed(d) + unit);
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

function page() {
  const f = store.frame;
  return { delay_ms: store.latency, decode_fps: store.decodeFps, rtt_ms: store.rtt, picture: f ? f.displayWidth + 'x' + f.displayHeight : null, sent_fps: store.stats.fps, sent_kbps: store.stats.kbps };
}

function row(label, value, warn) { return '<tr' + (warn ? ' class="w"' : '') + '><th>' + esc(label) + '</th><td>' + value + '</td></tr>'; }

function render() {
  if (!box) return;
  const d = last || {}, p = page(), g = d.gpu || {}, v = d.video || {}, r = d.robot || {}, es = d.encoder_settings || {};
  const me = (d.clients || []).find((c) => c.headset) || null;
  const rows = [
    '<tr><td colspan=2 class="h">Simulator (robot node)</td></tr>',
    row('Render rate', n(r.render_fps, 0, ' fps') + ' · target ' + n(v.fps, 0, ' fps'), r.render_fps != null && v.fps && r.render_fps < v.fps * 0.9),
    row('Frame work', n(r.work_ms, 1, ' ms') + ' of ' + n(v.fps ? 1000 / v.fps : null, 1, ' ms'), r.work_ms != null && v.fps && r.work_ms > 1000 / v.fps),
    row('GPU (whole card)', n(g.util, 0, ' %') + ' · ' + n(g.temp, 0, ' °C') + ' · VRAM ' + n(g.vram_used_mb / 1024, 1) + '/' + n(g.vram_total_mb / 1024, 0, ' GB'), g.util > 90),
    '<tr><td colspan=2 class="h">Encoder</td></tr>',
    row('Encoder', esc(d.encoder || '—') + ' · ' + esc(es.preset || '') + ' · buffer ' + n(es.vbv_ms, 0, ' ms')),
    row('Stream', esc(v.w ? v.w + 'x' + v.h : '—') + ' @ ' + n(v.fps) + ' · ' + esc(v.quality || '') + ' · ' + n(v.kbps / 1000, 1, ' Mbit/s') + (d.cap_kbps ? ' (capped ' + n(d.cap_kbps / 1000, 1) + ')' : ''), !!d.cap_kbps),
    row('Sent', n((d.sent || {}).fps, 0, ' fps') + ' · ' + n(((d.sent || {}).kbps || 0) / 1000, 1, ' Mbit/s')),
    row('Capture → encoded', n(d.capture_to_encoded_ms, 1, ' ms') + ' · NVENC ' + n(g.nvenc_latency_us != null ? g.nvenc_latency_us / 1000 : null, 1, ' ms') + ' ' + n(g.nvenc_sessions, 0, ' sessions')),
    '<tr><td colspan=2 class="h">This page</td></tr>',
    row('Transport', esc(d.transport || 'websocket + webcodecs')),
    row('Capture → decoded', n(p.delay_ms, 0, ' ms'), p.delay_ms > 150),
    row('Decoded', n(p.decode_fps, 0, ' fps') + ' · ' + esc(p.picture || '—'), p.sent_fps && p.decode_fps < p.sent_fps * 0.8),
    row('Round trip', n(p.rtt_ms, 0, ' ms'), p.rtt_ms > 120),
  ];
  for (const c of d.clients || []) {
    const ts = c.tailscale;
    rows.push('<tr><td colspan=2 class="h">' + esc(c.device) + ' · ' + esc(c.view) + ' · ' + esc(c.role) + '</td></tr>');
    rows.push(row('Network path', esc(c.relay_page ? 'through the relay page' : c.address_kind) + (ts ? ' · Tailscale ' + esc(ts.path) : ''), ts && ts.path !== 'direct'));
    rows.push(row('Capture → page', n(c.delay_ms, 0, ' ms') + ' · floor ' + n(c.delay_floor_ms, 0, ' ms'), c.delay_ms > 150));
    rows.push(row('Link', n(c.link_kbps / 1000, 1, ' Mbit/s') + ' · got ' + n(c.received_kbps / 1000, 1, ' Mbit/s') + ' · skipped ' + n(c.skipped) + ' · in flight ' + n(c.inflight), c.skipped > 0));
    if (c.headset) rows.push(row('Headset', n(c.headset.fps, 0, ' fps') + ' of ' + n(c.headset.hz, 0, ' Hz') + ' · missed ' + n(c.headset.missed) + '/s · decode ' + n(c.headset.decode, 0, ' fps'), c.headset.missed > 0));
  }
  box.querySelector('tbody').innerHTML = rows.join('');
  box.querySelector('.t').textContent = 'Diagnostics · ' + new Date().toLocaleTimeString('en-GB') + (me ? '' : '');
}

async function poll() {
  try { const r = await fetch('api/diag', { cache: 'no-store' }); last = await r.json(); } catch (e) { last = null; }
  render();
}

function exportJson() {
  const blob = new Blob([JSON.stringify({ exported: new Date().toISOString(), page: location.href, samples }, null, 1)], { type: 'application/json' });
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'tatweer-diagnostics-' + new Date().toISOString().replace(/[:.]/g, '-') + '.json';
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function build() {
  box = document.createElement('div'); box.id = 'diag';
  box.innerHTML = '<style>#diag{position:fixed;right:16px;top:64px;z-index:9999;width:420px;max-height:90vh;overflow:auto;background:rgba(10,14,20,.92);color:#dfe7ef;'
    + 'font:12px/1.35 ui-monospace,Menlo,monospace;border:1px solid #2c3a48;border-radius:8px;padding:10px 12px;box-shadow:0 8px 30px rgba(0,0,0,.5)}'
    + '#diag table{width:100%;border-collapse:collapse}#diag th{text-align:left;font-weight:400;color:#8fa3b8;padding:2px 8px 2px 0;white-space:nowrap;vertical-align:top}'
    + '#diag td{padding:2px 0}#diag td.h{padding-top:8px;color:#fff;font-weight:600;border-bottom:1px solid #2c3a48}#diag tr.w td{color:#ffb454}'
    + '#diag .bar{display:flex;justify-content:space-between;align-items:center;margin-bottom:4px}#diag button{font:inherit;background:#1d2a37;color:#dfe7ef;border:1px solid #3a4b5c;border-radius:4px;padding:3px 8px;cursor:pointer;margin-left:6px}</style>'
    + '<div class="bar"><b class="t">Diagnostics</b><span><button data-x="export">Export</button><button data-x="close">Close</button></span></div><table><tbody></tbody></table>';
  box.addEventListener('click', (e) => { const x = e.target.dataset && e.target.dataset.x; if (x === 'export') exportJson(); else if (x === 'close') toggle(false); });
  document.body.appendChild(box);
}

export function toggle(on = !open) {
  open = on;
  if (open) { if (!box) build(); box.style.display = ''; poll(); timer = setInterval(poll, 1000); }
  else { if (box) box.style.display = 'none'; clearInterval(timer); timer = 0; }
}

// Samples for the export: what this page knows every second, plus the gateway's view while the overlay is open.
setInterval(() => {
  samples.push({ t: Date.now(), page: page(), gateway: open ? last : null });
  if (samples.length > SAMPLES) samples.shift();
}, 1000);

addEventListener('keydown', (e) => { if (e.code === 'Backquote' && !e.repeat && !(e.target && /INPUT|TEXTAREA/.test(e.target.tagName))) toggle(); });
if (new URLSearchParams(location.search).has('diag')) addEventListener('load', () => toggle(true));
