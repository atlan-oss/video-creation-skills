// Rehearsal without recording (live web demos): check the step file (demo_steps.mjs), then run every step in order on a compressed clock in headless
// Chrome (demo profile), log what each move/click resolved to, and screenshot every click and navigation.
// usage: node rehearse.mjs <url> <steps.json> [--gap 1300] [--nav-gap 3500] [--out <dir>] [--profile DIR]
//        [--frame <url-substring>] [--w 1280 --h 660]   (the take's viewport: same layout)
// A line reading MISSING is a target that did not resolve: fix the selector before any take. Steps that
// can change the page (click, open) get the longer --nav-gap so the next view has rendered.
// --frame: steps marked "in": "frame" run inside the first iframe whose URL contains the
// substring (record_headless.mjs --frame does the same in a take), merged with the top steps by time; rows are marked
// "frame". A frame step whose iframe is not there after 8 s prints MISSING (frame not ready).
// Never run while a take is recording: both use the demo profile (record_headless refuses; so does this).
import fs from 'node:fs'; import path from 'node:path';
import { launch, loadScope, requireScope, sleep, PROFILE_DEFAULT } from './cdp_lib.mjs'; import { loadSteps, pageSource, label } from './demo_steps.mjs';
const a = process.argv.slice(2); const [url, stepsFile] = a;
const opt = (k, d) => { const i = a.indexOf('--' + k); return i >= 0 ? a[i + 1] : d; };
if (!url || !stepsFile) { console.error('usage: node rehearse.mjs <url> <steps.json> [options] (see header)'); process.exit(2); }
const SCOPE = loadScope(stepsFile, 'web'); const PLAN = loadSteps(stepsFile); requireScope(url, SCOPE);
const GAP = +opt('gap', 1300), NAV = +opt('nav-gap', 3500), OUT = opt('out', path.join(path.dirname(path.resolve(stepsFile)), 'out', 'rehearsal'));
const FRAME = opt('frame', null);
fs.mkdirSync(OUT, { recursive: true });
const b = await launch({ W: +opt('w', 1280), H: +opt('h', 660), DSF: 1, profile: opt('profile', PROFILE_DEFAULT), scrollbars: true, scope: SCOPE }); const { send, ev } = b;
await send('Page.navigate', { url }); await sleep(4000); await b.netIdle(1000, 15000);
const where = await ev('location.href + " | " + document.title'); console.log('page:', where);
if (/login|sign.?in|auth/i.test(where || '')) { console.error('not logged in: sign in to the demo profile once'); b.close(); process.exit(2); }
const WRAP = `; window.__t0 = performance.now(); window.__rlog = []; for (const n of ['move','click']) { const f = window[n];
  window[n] = (el, ...x) => { window.__rlog.push(n + ':' + (el ? ((el.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 40) || el.tagName) : 'MISSING')); return f(el, ...x); }; } 'armed'`;
await ev(pageSource(PLAN, 'top') + WRAP);
const frameReady = async () => {                       // (re)inject when the iframe's context is new (it navigated)
  const c = await b.frameCtx(FRAME, 8000); if (!c) return null;
  if (String(await ev('typeof window.__rlog', c)) !== 'object') await ev(pageSource(PLAN, 'frame') + WRAP, c);
  return c; };
const seen = { top: 0, frame: 0 }; const list = PLAN.steps.map(s => ({ doc: s.in, i: seen[s.in]++, ms: s.ms, s }));
if (!FRAME && seen.frame) { console.error('steps marked "in": "frame" need --frame <url-substring>'); b.close(); process.exit(2); }
let missing = 0;
for (const [k, s] of list.entries()) {
  let c; if (s.doc === 'frame') { c = await frameReady(); if (!c) { missing++; console.log(String(k).padStart(2), String(s.ms / 1000).padStart(7), 'MISSING (frame not ready)'.padEnd(48), '| frame step', s.i); continue; } }
  const before = await ev('window.__rlog.length', c);
  const nav = ['click', 'open'].includes(s.s.do); const r = String(await ev(`window.__choreo[${s.i}][1]().then(() => 'ok')`, c));
  await sleep(nav ? NAV : GAP);
  let lg = await ev(`window.__rlog.slice(${before}).join(' | ')`, c);
  if (String(lg).startsWith('EXC')) lg = '(context changed: the step navigated)';
  lg = lg || (r === 'ok' ? '(no move/click)' : r);
  const miss = await ev('JSON.stringify(window.__miss || [])', c); if (miss && miss !== '[]' && !String(miss).startsWith('EXC')) { lg += ' MISSED ' + miss; await ev('window.__miss = []', c); }
  if (/MISSING|MISSED|EXC/.test(lg)) missing++;
  console.log(String(k).padStart(2), String(s.ms / 1000).padStart(7), (s.doc === 'frame' ? 'frame ' : '') + String(lg).padEnd(48).slice(0, 48), '|', label(s.s).slice(0, 70));
  if (nav) fs.writeFileSync(path.join(OUT, `step${String(k).padStart(2, '0')}.png`), Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
}
console.log(`rehearsal: ${list.length} steps, ${missing} missing; screenshots in ${OUT}`);
b.close(); process.exit(missing ? 1 : 0);
