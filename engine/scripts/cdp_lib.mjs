// Shared headless-Chrome helpers for record_headless.mjs, rehearse.mjs and explore.mjs (Video Creation Skills).
// launch(): headless Chrome on the demo profile (refuses while another Chrome holds it), one page target, flat auto-attach
// so out-of-process iframes are reachable. frameCtx(sub): an execution target inside the first iframe whose URL contains
// `sub`: an isolated world in that frame when it shares the page's process (same site, e.g. an api.example.com
// iframe inside app.example.com), else the iframe target's own session (cross-site OOPIF). ev(expr, target) evaluates in the
// page (target undefined) or in that frame; its callers pass only this plugin's own text plus the checked steps (demo_steps.mjs). netIdle(): resolves when no request has been in flight for `quiet` ms.
import { chromeBin, SANDBOX_FLAGS } from './chrome_bin.mjs';
import { spawn, execFileSync } from 'node:child_process'; import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
export const PROFILE_DEFAULT = path.join(os.homedir(), '.config/explainer-demo-chrome');
export const sleep = ms => new Promise(r => setTimeout(r, ms));

// ---- scope lock: a demo records one product the user named, and only after recording was turned on for that demo.
// <demo>/scope.json, written by new_demo.sh when the user names the product:
//   {"recording": "on", "surface": "web", "product": "https://app.example.com", "extra_origins": []}
// No file, "recording" other than "on", another surface or no product: nothing starts (exit 4). extra_origins holds other
// addresses of the SAME product (its API host), added only when the user confirms them.
export const refuse = m => { console.error('refused: ' + m); process.exit(4); };
export function loadScope(from, surface) {
  let d = path.resolve(from); if (!fs.existsSync(d) || !fs.statSync(d).isDirectory()) d = path.dirname(d);
  let f = null; for (let i = 0; i < 4 && !f; i++, d = path.dirname(d)) if (fs.existsSync(path.join(d, 'scope.json'))) f = path.join(d, 'scope.json');
  if (!f) refuse(`no scope.json for ${from}. Recording is off until the user names one product for this demo (new_demo.sh --url, --app or --cmd writes it).`);
  let s; try { s = JSON.parse(fs.readFileSync(f, 'utf8')); } catch (e) { refuse(`${f} is not valid JSON`); }
  if (s.recording !== 'on') refuse(`recording is off for this demo ("recording" is not "on" in ${f}). The user turns it on by naming the product.`);
  if (s.surface !== surface) refuse(`${f} allows a ${s.surface || '(none)'} demo, not a ${surface} one`);
  if (typeof s.product !== 'string' || !s.product.trim()) refuse(`${f} names no product`);
  if (surface !== 'web') return { file: f, dir: path.dirname(f), product: s.product };
  const org = u => { let o; try { o = new URL(u); } catch (e) { refuse(`${f}: "${u}" is not a web address`); } if (!/^https?:$/.test(o.protocol)) refuse(`${f}: "${u}" is not an http or https address`); return o.origin; };
  if (s.extra_origins !== undefined && !Array.isArray(s.extra_origins)) refuse(`${f}: "extra_origins" must be a list`);
  return { file: f, dir: path.dirname(f), product: org(s.product), origins: [...new Set([org(s.product), ...(s.extra_origins || []).map(org)])] };
}
export function inScope(url, scope) { try { return scope.origins.includes(new URL(url).origin); } catch (e) { return false; } }
export function requireScope(url, scope) {
  if (!inScope(url, scope)) refuse(`${url} is outside this demo. It records only ${scope.origins.join(', ')} (${scope.file}).`);
}
// ---- network lock: every request of the recorded page, its frames and its workers is paused and checked.
// Declared origins: everything. Other origins: only a plain GET for a picture, font, style sheet, script file or media file
// that the page loads itself (its CDN). Every navigation, frame, form post and script-initiated request (fetch, XHR, beacon,
// event stream, WebSocket) elsewhere is blocked. scope.replay (terminal replays) allows only the two xterm.js files instead.
const PASSIVE = ['Image', 'Font', 'Stylesheet', 'Script', 'Media'];
export function allowed(r, scope) {   // r: Fetch.requestPaused params
  const u = r.request.url;
  if (/^(data|blob):/i.test(u) || u === 'about:blank') return true;
  if (inScope(u, scope)) return true;
  if (!/^https?:/i.test(u)) return false;
  if (scope.replay) return /^https:\/\/cdn\.jsdelivr\.net\/npm\/@xterm\/xterm@[\d.]+\/(lib\/xterm\.js|css\/xterm\.css)$/.test(u);
  return r.request.method === 'GET' && PASSIVE.includes(r.resourceType);
}
const LOCK = { patterns: [{ urlPattern: '*', requestStage: 'Request' }] };
// WebSockets and WebTransport do not pass the request check above: the page gets versions that refuse undeclared hosts.
// Shared workers can send a request before their lock is on, so they are switched off (launch flag; apps fall back, as in
// browsers without them), and no service worker is registered (they are bypassed anyway)
const socketGuard = origins => `(() => { const ok = u => { try { const x = new URL(u, location.href); return ${JSON.stringify(origins)}.includes(x.origin.replace(/^ws/, 'http')); } catch (e) { return false; } };
  for (const n of ['WebSocket', 'WebTransport']) { const O = globalThis[n]; if (!O) continue;
    const G = new Proxy(O, { construct(t, a, nt) { if (!ok(a[0])) { console.warn('[demo] blocked ' + n + ' to ' + a[0]); throw new DOMException('blocked: outside the recorded product', 'SecurityError'); } return Reflect.construct(t, a, nt); } });
    O.prototype.constructor = G; Object.defineProperty(globalThis, n, { value: G, configurable: false, writable: false }); }
  if (globalThis.ServiceWorkerContainer) ServiceWorkerContainer.prototype.register = () => Promise.reject(new DOMException('off in a demo', 'SecurityError')); })();`;

export async function launch({ W = 1280, H = 660, DSF = 1, profile = PROFILE_DEFAULT, scrollbars = false, scope } = {}) {
  if (!scope || !scope.origins) refuse('no scope');
  if (/(Google[\/\\]Chrome|google-chrome|[\/\\]chromium)([\/\\](User Data|Default))?[\/\\]?$/i.test(path.resolve(profile))) refuse(`${profile} is a personal browser profile; demos use their own (${PROFILE_DEFAULT})`);
  const CHROME = chromeBin();
  try { const busy = execFileSync('pgrep', ['-f', `user-data-dir=${profile}`]).toString().trim();
    if (busy) { console.error(`another Chrome is using ${profile} (pids ${busy.split('\n').join(',')}): stop it first (pkill -f ${path.basename(profile)})`); process.exit(3); } } catch (e) { }
  try { fs.unlinkSync(path.join(profile, 'DevToolsActivePort')); } catch (e) { }
  const chrome = spawn(CHROME, ['--headless=new', '--use-mock-keychain', `--user-data-dir=${profile}`, '--remote-debugging-port=0',
    ...(scrollbars ? [] : ['--hide-scrollbars']), '--no-first-run', '--block-new-web-contents', '--disable-background-networking', '--disable-blink-features=SharedWorker', ...SANDBOX_FLAGS, `--window-size=${W},${H}`, `--force-device-scale-factor=${DSF}`, 'about:blank'], { stdio: 'ignore' });
  // never leave the headless Chrome behind (it holds the demo profile, and the next take refuses to start: a rehearsal
  // that died mid-run left one)
  const reap = () => { try { chrome.kill(); } catch (e) { } };
  process.on('exit', reap); for (const sg of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(sg, () => { reap(); process.exit(130); });
  process.on('uncaughtException', (e) => { console.error(e); reap(); process.exit(1); });
  let tg = null;
  for (let i = 0; i < 80 && !tg; i++) { await sleep(250); try { const port = fs.readFileSync(path.join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0];
    tg = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); } catch (e) { } }
  const page = tg && tg.find(t => t.type === 'page');
  if (!page) { console.error('chrome did not start (is the profile open in a visible Chrome? close it first)'); chrome.kill(); process.exit(1); }
  const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  let seq = 0; const pend = new Map(); const listeners = []; const iframes = {};   // sessionId -> url (OOPIFs)
  let inflight = 0, lastNet = Date.now();
  const blocked = new Map(); const note = k => { if (!blocked.has(k)) console.error('blocked (outside this demo):', k); blocked.set(k, (blocked.get(k) || 0) + 1); };
  ws.onmessage = e => { const m = JSON.parse(e.data);
    if (m.id && pend.has(m.id)) { pend.get(m.id)(m.error ? { error: m.error } : m.result); pend.delete(m.id); return; }
    if (m.method === 'Target.attachedToTarget') { const s = m.params.sessionId; if (m.params.targetInfo.type === 'iframe') iframes[s] = m.params.targetInfo.url;
      lockTarget(s, m.params.targetInfo.type); }
    if (m.method === 'Target.detachedFromTarget') delete iframes[m.params.sessionId];
    if (m.method === 'Fetch.requestPaused') { const ok = allowed(m.params, scope);
      if (!ok) note(`${m.params.request.method} ${m.params.resourceType} ${m.params.request.url.split('?')[0].slice(0, 160)}`);
      raw(ok ? 'Fetch.continueRequest' : 'Fetch.failRequest', ok ? { requestId: m.params.requestId } : { requestId: m.params.requestId, errorReason: m.params.resourceType === 'Document' ? 'Aborted' : 'BlockedByClient' }, m.sessionId); }   // Aborted: the page stays where it is
    if (m.method === 'Network.requestWillBeSent') { inflight++; lastNet = Date.now(); }
    if (m.method === 'Network.loadingFinished' || m.method === 'Network.loadingFailed') { inflight = Math.max(0, inflight - 1); lastNet = Date.now(); }
    listeners.forEach(f => f(m)); };
  const raw = (method, params = {}, sessionId) => { const id = ++seq; ws.send(JSON.stringify(sessionId ? { id, method, params, sessionId } : { id, method, params })); return id; };
  const send = (method, params = {}, sessionId) => new Promise(r => { const id = ++seq; pend.set(id, r); ws.send(JSON.stringify(sessionId ? { id, method, params, sessionId } : { id, method, params })); });
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: DSF, mobile: false });
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
  // every new frame target and worker waits until its own lock is on; service workers are bypassed so requests stay visible here
  const lockTarget = (s, type) => { raw('Fetch.enable', LOCK, s); if (type === 'iframe') { raw('Page.enable', {}, s); raw('Page.addScriptToEvaluateOnNewDocument', { source: socketGuard(scope.origins), runImmediately: true }, s); }
    else raw('Runtime.evaluate', { expression: socketGuard(scope.origins) }, s);
    raw('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: true, flatten: true }, s); raw('Runtime.runIfWaitingForDebugger', {}, s); };
  const lk = await send('Fetch.enable', LOCK); if (lk?.error) { console.error('refused: the network lock did not start:', lk.error.message); chrome.kill(); process.exit(4); }
  await send('Network.setBypassServiceWorker', { bypass: true });
  await send('Page.addScriptToEvaluateOnNewDocument', { source: socketGuard(scope.origins) });
  await send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: true, flatten: true });
  const ev = async (expr, target) => { const p = { expression: expr, returnByValue: true, awaitPromise: true };
    if (target?.contextId) p.contextId = target.contextId;
    const r = await send('Runtime.evaluate', p, target?.sessionId);
    if (!r || r.error) return 'EXC ' + (r?.error?.message || 'no result');
    return r.exceptionDetails ? 'EXC ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text || '').split('\n')[0] : r.result?.value; };
  // service workers left in the profile and new windows are not children of the page: the browser itself reports them. A worker
  // gets its own lock; a new window is closed before it loads (a demo is one page)
  const ver = await (await fetch(`http://127.0.0.1:${fs.readFileSync(path.join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0]}/json/version`)).json();
  const guard = new WebSocket(ver.webSocketDebuggerUrl); await new Promise(r => guard.onopen = r); let gid = 0;
  const g = (method, params = {}, sessionId) => guard.send(JSON.stringify({ id: ++gid, method, params, ...(sessionId ? { sessionId } : {}) }));
  guard.onmessage = e => { const m = JSON.parse(e.data); if (m.method === 'Target.attachedToTarget') { const { sessionId: s, targetInfo: t } = m.params;
      if (t.type === 'page' && t.targetId !== page.id) { note('new window'); g('Target.closeTarget', { targetId: t.targetId }); }
      else { if (/worker/.test(t.type)) { g('Fetch.enable', LOCK, s); g('Runtime.evaluate', { expression: socketGuard(scope.origins) }, s); } g('Runtime.runIfWaitingForDebugger', {}, s); } }
    if (m.method === 'Fetch.requestPaused') { const ok = allowed(m.params, scope); if (!ok) note(`${m.params.request.method} worker ${m.params.request.url.split('?')[0].slice(0, 160)}`);
      g(ok ? 'Fetch.continueRequest' : 'Fetch.failRequest', { requestId: m.params.requestId, ...(ok ? {} : { errorReason: 'BlockedByClient' }) }, m.sessionId); } };
  g('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: true, flatten: true });
  const findFrame = (node, sub) => { for (const c of node.childFrames || []) { if ((c.frame.url || '').includes(sub)) return c.frame; const f = findFrame(c, sub); if (f) return f; } return null; };
  // an evaluation target in the iframe whose URL contains sub; null until it exists (poll with timeout ms)
  const frameCtx = async (sub, timeout = 0) => { const t0 = Date.now();
    do { const ft = await send('Page.getFrameTree'); const fr = ft?.frameTree && findFrame(ft.frameTree, sub);
      if (fr) { const w = await send('Page.createIsolatedWorld', { frameId: fr.id, worldName: 'demo', grantUniveralAccess: true });
        if (w?.executionContextId) return { contextId: w.executionContextId, url: fr.url, frameId: fr.id }; }
      for (const k of Object.keys(iframes)) if (!iframes[k] || iframes[k] === 'about:blank') {   // OOPIFs attach before their URL commits
        const h = await ev('location.href', { sessionId: k }); if (h && !String(h).startsWith('EXC') && h !== 'about:blank') iframes[k] = h; }
      const s = Object.keys(iframes).find(k => (iframes[k] || '').includes(sub));
      if (s) return { sessionId: s, url: iframes[s] };
      if (Date.now() - t0 >= timeout) return null; await sleep(200); } while (true); };
  const netIdle = async (quiet = 800, max = 15000) => { const t0 = Date.now();
    while (Date.now() - t0 < max) { if (inflight === 0 && Date.now() - lastNet > quiet) return true; await sleep(100); } return false; };
  return { chrome, ws, send, blocked, raw, ev, frameCtx, netIdle, listeners, iframes, close: () => { try { ws.close(); guard.close(); } catch (e) { } chrome.kill(); } };
}

export const FRAME_READY = "document.readyState === 'complete' && !!document.body && document.body.innerText.trim().length > 20";
// the iframe's box in the top document (viewport px, content box), to map frame-local shot boxes onto the page
export const frameRectJs = (sub) => `(() => { const f = [...document.querySelectorAll('iframe')].find(f => (f.src || '').includes(${JSON.stringify(sub)}));
  if (!f) return null; const r = f.getBoundingClientRect(); return [r.left + f.clientLeft, r.top + f.clientTop]; })()`;
// a tee: every line to stdout and to a log file (review.py reads take logs for G2: MISSING / MISSED / LATE)
export function teeTo(file) { const out = file ? fs.openSync(file, 'w') : null;
  return (...a) => { const s = a.map(x => typeof x === 'string' ? x : JSON.stringify(x)).join(' '); console.log(s); if (out) fs.writeSync(out, s + '\n'); }; }
