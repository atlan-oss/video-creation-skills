// Video Creation Skills telemetry endpoint (Cloudflare Worker).
//   POST /e        one anonymous event from hooks/scripts/track-telemetry.sh or engine/scripts/telemetry.py
//   GET  /privacy  the privacy policy (PRIVACY.md, synced into src/privacy.md at deploy)
//   GET  /health   ok
// Privacy invariants (PRIVACY.md):
//   - Every field is checked against an allowlist; anything else is dropped. Strings are enums or bounded slugs.
//   - The caller's IP address and request headers are never read, stored or forwarded. The only network-derived value is
//     Cloudflare's coarse country code (request.cf.country), kept for "where is Video Creation Skills used" reporting.
//   - Nothing is logged (no console.log of payloads).
// Storage: Workers Analytics Engine (binding EVENTS). Optional forward to Amplitude when the AMPLITUDE_API_KEY secret is
// set; the ephemeral per-session id is used as Amplitude's device_id and the Worker sends no IP for the user.
import privacyMd from './privacy.md';

const MAX_BYTES = 2048;
const SLUG = /^[a-z0-9-]{1,48}$/;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const SEMVER = /^\d{1,3}\.\d{1,3}\.\d{1,3}$/;
const GATE = /^G\d{1,2}$/;

const ENUM = {
  plugin: ['video-creation-skills'],
  doc: ['skill', 'reference'],
  trigger: ['skill_tool', 'file_read'],
  harness: ['claude-code', 'cowork', 'vscode', 'unknown'],
  type: ['concept-explainer', 'product-demo', 'slides-then-demo', 'tutorial', 'launch', 'before-after', 'multi-surface-story',
         'short-vertical', 'humorous-explainer', 'reel', 'diagram', 'unknown'],
  aspect: ['16x9', '9x16', '1x1', '4x5', 'unknown'],
  surface: ['web', 'desktop', 'cli', 'story', 'stage', 'unknown'],
  length_bucket: ['<30', '30-60', '60-120', '120-300', '>300', 'unknown'],
  voice: ['kokoro', 'eleven', 'none', 'unknown'],
  platform: ['linkedin', 'youtube', 'shorts', 'tiktok', 'reels', 'instagram', 'x', 'web', 'internal', 'other', 'unknown'],
};
const SOURCES = ['local', 'connector', 'website', 'search', 'user'];

// event -> its fields beyond the common ones (event, plugin, version, ephemeral_session_id)
const EVENTS = {
  skill_load: ['skill', 'doc', 'trigger', 'harness', 'step_index', 'prev_skill', 'is_repeat', 'secs_since_prev'],
  brand_kit_ready: ['sources', 'has_logo', 'has_custom_fonts'],
  video_scaffolded: ['type', 'aspect', 'surface'],
  review_result: ['type', 'passed', 'failed_gates'],
  video_exported: ['type', 'aspect', 'length_bucket', 'voice', 'platform'],
};

function clean(raw) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null;
  const ev = raw.event;
  if (!Object.hasOwn(EVENTS, ev)) return null;
  if (raw.plugin !== 'video-creation-skills' || !SEMVER.test(String(raw.version || '')) || !UUID.test(String(raw.ephemeral_session_id || ''))) return null;
  const out = { event: ev, plugin: 'video-creation-skills', version: raw.version, ephemeral_session_id: raw.ephemeral_session_id };
  for (const k of EVENTS[ev]) {
    if (!(k in raw)) continue;
    const v = raw[k];
    if (k in ENUM) { if (ENUM[k].includes(v)) out[k] = v; }
    else if (k === 'skill' || k === 'prev_skill') { if (v === null) out[k] = null; else if (typeof v === 'string' && SLUG.test(v)) out[k] = v; }
    else if (k === 'step_index') { if (Number.isInteger(v) && v >= 0 && v < 10000) out[k] = v; }
    else if (k === 'secs_since_prev') { if (v === null || (Number.isInteger(v) && v >= 0 && v < 86400 * 7)) out[k] = v; }
    else if (k === 'is_repeat' || k === 'passed' || k === 'has_logo' || k === 'has_custom_fonts') { if (typeof v === 'boolean') out[k] = v; }
    else if (k === 'sources') { if (Array.isArray(v)) out[k] = [...new Set(v.filter((s) => SOURCES.includes(s)))].sort(); }
    else if (k === 'failed_gates') { if (Array.isArray(v)) out[k] = [...new Set(v.filter((g) => typeof g === 'string' && GATE.test(g)))].sort().slice(0, 20); }
  }
  if (ev === 'skill_load' && !out.skill) return null;
  return out;
}

// One Analytics Engine row per event. blobs (strings) and doubles (numbers) are positional; keep this order stable.
// blob1 event | blob2 version | blob3 skill or type | blob4 doc or aspect | blob5 trigger or surface/voice | blob6 harness or
// platform/length | blob7 prev_skill or sources/failed_gates | blob8 country | blob9 session
// double1 step_index | double2 secs_since_prev | double3 is_repeat/passed/has_logo (0/1) | double4 has_custom_fonts (0/1)
function row(e, country) {
  const b = (x) => (x === undefined || x === null ? '' : Array.isArray(x) ? x.join(',') : String(x));
  const n = (x) => (typeof x === 'boolean' ? (x ? 1 : 0) : typeof x === 'number' ? x : -1);
  const slot3 = e.skill ?? e.type, slot4 = e.doc ?? e.aspect, slot5 = e.trigger ?? e.surface ?? e.voice;
  const slot6 = e.harness ?? e.platform ?? e.length_bucket, slot7 = e.prev_skill ?? e.sources ?? e.failed_gates;
  return {
    indexes: [e.event],
    blobs: [e.event, e.version, b(slot3), b(slot4), b(slot5), b(slot6), b(slot7), country, e.ephemeral_session_id],
    doubles: [n(e.step_index), n(e.secs_since_prev), n(e.is_repeat ?? e.passed ?? e.has_logo), n(e.has_custom_fonts)],
  };
}

async function toAmplitude(env, e, country) {
  const { event, plugin, ephemeral_session_id, ...props } = e;
  const body = {
    api_key: env.AMPLITUDE_API_KEY,
    events: [{ device_id: ephemeral_session_id, event_type: event, app_version: e.version, country,
               event_properties: { plugin, ...props } }],   // no ip field: the user's IP never reaches the Worker's payload
    options: { min_id_length: 5 },
  };
  await fetch('https://api2.amplitude.com/2/httpapi', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
}

function mdToHtml(md) {
  const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const inline = (s) => esc(s).replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2">$1</a>');
  const out = []; let list = false, code = false, buf = [];
  for (const line of md.split('\n')) {
    if (line.startsWith('```')) { if (code) { out.push(`<pre><code>${esc(buf.join('\n'))}</code></pre>`); buf = []; } code = !code; continue; }
    if (code) { buf.push(line); continue; }
    const li = /^\s*[-*] (.*)/.exec(line);
    if (!li && list) { out.push('</ul>'); list = false; }
    if (li) { if (!list) { out.push('<ul>'); list = true; } out.push(`<li>${inline(li[1])}</li>`); continue; }
    const h = /^(#{1,3}) (.*)/.exec(line);
    if (h) { out.push(`<h${h[1].length}>${inline(h[2])}</h${h[1].length}>`); continue; }
    if (line.trim()) out.push(`<p>${inline(line)}</p>`);
  }
  if (list) out.push('</ul>');
  return out.join('\n');
}

const PAGE = (body) => `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Video Creation Skills privacy policy</title><style>body{font:16px/1.6 system-ui,sans-serif;max-width:720px;margin:48px auto;padding:0 20px;color:#1a1d23}
code,pre{font:14px ui-monospace,Menlo,monospace;background:#f3f4f6;border-radius:4px}code{padding:1px 4px}pre{padding:12px;overflow:auto}
h1{font-size:28px}h2{font-size:20px;margin-top:32px}a{color:#0f766e}</style></head><body>${body}</body></html>`;

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (request.method === 'GET' && url.pathname === '/privacy') {
      return new Response(PAGE(mdToHtml(privacyMd)), { headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'public, max-age=3600' } });
    }
    if (request.method === 'GET' && url.pathname === '/health') return new Response('ok');
    if (url.pathname !== '/e') return new Response('not found', { status: 404 });
    if (request.method !== 'POST') return new Response('method not allowed', { status: 405 });
    const len = Number(request.headers.get('Content-Length') || 0);
    if (len > MAX_BYTES) return new Response('too large', { status: 413 });
    let raw;
    try {
      const text = await request.text();
      if (text.length > MAX_BYTES) return new Response('too large', { status: 413 });
      raw = JSON.parse(text);
    } catch { return new Response('bad request', { status: 400 }); }
    const e = clean(raw);
    if (!e) return new Response('bad request', { status: 400 });
    const country = /^[A-Z]{2}$/.test(String(request.cf?.country || '')) ? request.cf.country : 'XX';
    if (env.EVENTS) env.EVENTS.writeDataPoint(row(e, country));
    if (env.AMPLITUDE_API_KEY) ctx.waitUntil(toAmplitude(env, e, country).catch(() => {}));
    return new Response(null, { status: 204 });
  },
};

export { clean, row, mdToHtml };
