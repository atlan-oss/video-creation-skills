// Shared headless-Chrome helpers for record_headless.mjs, rehearse.mjs and explore.mjs (Video Creation Skills).
// launch(): headless Chrome on the demo profile (refuses while another Chrome holds it), one page target, flat auto-attach
// so out-of-process iframes are reachable. frameCtx(sub): an execution target inside the first iframe whose URL contains
// `sub`: an isolated world in that frame when it shares the page's process (same site, e.g. an api.example.com
// iframe inside app.example.com), else the iframe target's own session (cross-site OOPIF). ev(expr, target) evaluates in the
// page (target undefined) or in that frame. netIdle(): resolves when no request has been in flight for `quiet` ms.
import { spawn, execFileSync } from 'node:child_process'; import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
export const PROFILE_DEFAULT = path.join(os.homedir(), '.config/explainer-demo-chrome');
export const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';   // same override as doctor.sh
export const sleep = ms => new Promise(r => setTimeout(r, ms));

// ---- scope lock: a take records the user's own product and nothing else.
// The product's origins come from <demo>/scope.json ({"origins": ["https://app.example.com"]}), written by
// new_demo.sh --url and edited only by the user. Local pages (localhost, 127.0.0.1, file://) are always in scope. The start
// URL must be in scope, and every page or frame navigation to another origin is blocked in the browser (Fetch domain).
const LOCAL = /^(https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(:\d+)?|file:)/i;
export function loadScope(hints = []) {
  const seen = new Set(); let origins = [];
  for (const h of [process.cwd(), ...hints.filter(Boolean).map(x => path.resolve(String(x)))]) {
    let d = fs.existsSync(h) && fs.statSync(h).isFile() ? path.dirname(h) : h;
    for (let i = 0; i < 5 && d && !seen.has(d); i++) { seen.add(d);
      const f = path.join(d, 'scope.json');
      if (fs.existsSync(f)) { try { origins = origins.concat(JSON.parse(fs.readFileSync(f, 'utf8')).origins || []); } catch (e) { } }
      d = path.dirname(d); } }
  return [...new Set(origins.map(o => { try { return new URL(o).origin; } catch (e) { return null; } }).filter(Boolean))];
}
export function inScope(url, origins) {
  if (!url || /^(about:|data:|blob:|chrome-error:)/.test(url) || LOCAL.test(url)) return true;
  try { return origins.includes(new URL(url).origin); } catch (e) { return false; }
}
export function requireScope(url, origins) {
  if (inScope(url, origins)) return;
  console.error(`out of scope: ${url}\nA demo records only the product declared for it: its origin must be in <demo>/scope.json ` +
    `(new_demo.sh --url writes it; the user adds any other origin of their own product there). Local pages are always allowed.`);
  process.exit(4);
}

export async function launch({ W = 1280, H = 660, DSF = 1, profile = PROFILE_DEFAULT, scrollbars = false, scope = null } = {}) {
  try { const busy = execFileSync('pgrep', ['-f', `user-data-dir=${profile}`]).toString().trim();
    if (busy) { console.error(`another Chrome is using ${profile} (pids ${busy.split('\n').join(',')}): stop it first (pkill -f ${path.basename(profile)})`); process.exit(3); } } catch (e) { }
  try { fs.unlinkSync(path.join(profile, 'DevToolsActivePort')); } catch (e) { }
  const chrome = spawn(CHROME, ['--headless=new', '--use-mock-keychain', `--user-data-dir=${profile}`, '--remote-debugging-port=0',
    ...(scrollbars ? [] : ['--hide-scrollbars']), '--no-first-run', `--window-size=${W},${H}`, `--force-device-scale-factor=${DSF}`, 'about:blank'], { stdio: 'ignore' });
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
  ws.onmessage = e => { const m = JSON.parse(e.data);
    if (m.id && pend.has(m.id)) { pend.get(m.id)(m.error ? { error: m.error } : m.result); pend.delete(m.id); return; }
    if (m.method === 'Target.attachedToTarget') { const s = m.params.sessionId; if (m.params.targetInfo.type === 'iframe') iframes[s] = m.params.targetInfo.url;
      raw('Fetch.enable', { patterns: [{ resourceType: 'Document', requestStage: 'Request' }] }, s);
      raw('Runtime.runIfWaitingForDebugger', {}, s); raw('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: false, flatten: true }, s); }
    if (m.method === 'Target.detachedFromTarget') delete iframes[m.params.sessionId];
    if (m.method === 'Fetch.requestPaused') { const ok = inScope(m.params.request.url, scope || []);
      if (!ok) console.error('blocked out-of-scope navigation:', m.params.request.url.split('?')[0]);
      raw(ok ? 'Fetch.continueRequest' : 'Fetch.failRequest', ok ? { requestId: m.params.requestId } : { requestId: m.params.requestId, errorReason: 'BlockedByClient' }, m.sessionId); }
    if (m.method === 'Network.requestWillBeSent') { inflight++; lastNet = Date.now(); }
    if (m.method === 'Network.loadingFinished' || m.method === 'Network.loadingFailed') { inflight = Math.max(0, inflight - 1); lastNet = Date.now(); }
    listeners.forEach(f => f(m)); };
  const raw = (method, params = {}, sessionId) => { const id = ++seq; ws.send(JSON.stringify(sessionId ? { id, method, params, sessionId } : { id, method, params })); return id; };
  const send = (method, params = {}, sessionId) => new Promise(r => { const id = ++seq; pend.set(id, r); ws.send(JSON.stringify(sessionId ? { id, method, params, sessionId } : { id, method, params })); });
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: DSF, mobile: false });
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
  await send('Fetch.enable', { patterns: [{ resourceType: 'Document', requestStage: 'Request' }] });   // the scope lock
  await send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: false, flatten: true });
  const ev = async (expr, target) => { const p = { expression: expr, returnByValue: true, awaitPromise: true };
    if (target?.contextId) p.contextId = target.contextId;
    const r = await send('Runtime.evaluate', p, target?.sessionId);
    if (!r || r.error) return 'EXC ' + (r?.error?.message || 'no result');
    return r.exceptionDetails ? 'EXC ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text || '').split('\n')[0] : r.result?.value; };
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
  return { chrome, ws, send, raw, ev, frameCtx, netIdle, listeners, iframes, close: () => { try { ws.close(); } catch (e) { } chrome.kill(); } };
}

// the iframe's box in the top document (viewport px, content box), to map frame-local shot boxes onto the page
export const frameRectJs = (sub) => `(() => { const f = [...document.querySelectorAll('iframe')].find(f => (f.src || '').includes(${JSON.stringify(sub)}));
  if (!f) return null; const r = f.getBoundingClientRect(); return [r.left + f.clientLeft, r.top + f.clientTop]; })()`;
// a tee: every line to stdout and to a log file (review.py reads take logs for G2: MISSING / MISSED / LATE)
export function teeTo(file) { const out = file ? fs.openSync(file, 'w') : null;
  return (...a) => { const s = a.map(x => typeof x === 'string' ? x : JSON.stringify(x)).join(' '); console.log(s); if (out) fs.writeSync(out, s + '\n'); }; }
