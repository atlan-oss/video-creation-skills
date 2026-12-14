// Rehearsal without recording (live web demos): run every choreography step in order on a compressed clock in headless
// Chrome (demo profile), log what each move/click resolved to, and screenshot every click and navigation.
// usage: node rehearse.mjs <url> <choreo.js> [--gap 1300] [--nav-gap 3500] [--out <dir>] [--profile DIR]
//        [--frame <url-substring> [--frame-js choreo_frame.js]] [--w 1280 --h 660]   (the take's viewport: same layout)
// A line reading MISSING is a target that did not resolve: fix the selector before any take. Navigation steps
// (location.hash, tab clicks, view toggles) get the longer --nav-gap so the next view has rendered.
// --frame: steps of <choreo_frame.js> (default next to choreo.js) run inside the first iframe whose URL contains the
// substring (record_headless.mjs --frame does the same in a take), merged with the top steps by time; rows are marked
// "frame". A frame step whose iframe is not there after 8 s prints MISSING (frame not ready).
// Never run while a take is recording: both use the demo profile (record_headless refuses; so does this).
import fs from 'node:fs'; import path from 'node:path';
import { launch, loadScope, requireScope, sleep, PROFILE_DEFAULT } from './cdp_lib.mjs';
const a = process.argv.slice(2); const [url, choreo] = a;
const opt = (k, d) => { const i = a.indexOf('--' + k); return i >= 0 ? a[i + 1] : d; };
const GAP = +opt('gap', 1300), NAV = +opt('nav-gap', 3500), OUT = opt('out', path.join(path.dirname(path.resolve(choreo)), 'out', 'rehearsal'));
const FRAME = opt('frame', null); const FRAMEJS = opt('frame-js', path.join(path.dirname(path.resolve(choreo)), 'choreo_frame.js'));
fs.mkdirSync(OUT, { recursive: true });
const SCOPE = loadScope([choreo]); requireScope(url, SCOPE);
const b = await launch({ W: +opt('w', 1280), H: +opt('h', 660), DSF: 1, profile: opt('profile', PROFILE_DEFAULT), scrollbars: true, scope: SCOPE }); const { send, ev } = b;
await send('Page.navigate', { url }); await sleep(4000); await b.netIdle(1000, 15000);
const where = await ev('location.href + " | " + document.title'); console.log('page:', where);
if (/login|sign.?in|auth/i.test(where || '')) { console.error('not logged in: sign in to the demo profile once'); b.close(); process.exit(2); }
const WRAP = `; window.__t0 = performance.now(); window.__rlog = []; for (const n of ['move','click']) { const f = window[n];
  window[n] = (el, ...x) => { window.__rlog.push(n + ':' + (el ? ((el.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 40) || el.tagName) : 'MISSING')); return f(el, ...x); }; } 'armed'`;
const js = fs.readFileSync(choreo, 'utf8').replace(/window\.__go\(\d*\);?\s*$/, '');
await ev(js + WRAP);
const fjs = FRAME ? fs.readFileSync(FRAMEJS, 'utf8').replace(/window\.__go\(\d*\);?\s*$/, '') : '';
let fctx = null;
const frameReady = async () => {                       // (re)inject when the iframe's context is new (it navigated)
  const c = await b.frameCtx(FRAME, 8000); if (!c) return null;
  if (String(await ev('typeof window.__rlog', c)) !== 'object') await ev(fjs + WRAP, c);
  fctx = c; return c; };
const list = [];
const nTop = await ev('window.__choreo.length');
for (let i = 0; i < nTop; i++) list.push({ doc: 'top', i, ms: await ev(`window.__choreo[${i}][0]`) });
if (FRAME) { const steps = [...fjs.matchAll(/\[(-?\d+), \(\) =>/g)].map(m => +m[1]); steps.forEach((ms, i) => list.push({ doc: 'frame', i, ms })); }
list.sort((p, q) => p.ms - q.ms || (p.doc === 'top' ? -1 : 1));
let missing = 0;
for (const [k, s] of list.entries()) {
  let c; if (s.doc === 'frame') { c = await frameReady(); if (!c) { missing++; console.log(String(k).padStart(2), String(s.ms / 1000).padStart(7), 'MISSING (frame not ready)'.padEnd(48), '| frame step', s.i); continue; } }
  const src = await ev(`String(window.__choreo[${s.i}][1])`, c); const before = await ev('window.__rlog.length', c);
  const r = await ev(`(() => { try { window.__choreo[${s.i}][1](); return 'ok'; } catch (e) { return 'EXC ' + e.message; } })()`, c);
  await sleep(/location|tab\(|mtab\(|JSON|Fields|\.click\(\)|click\(/.test(src) ? NAV : GAP);
  let lg = await ev(`window.__rlog.slice(${before}).join(' | ')`, c);
  if (String(lg).startsWith('EXC')) lg = '(context changed: the step navigated)';
  lg = lg || (r === 'ok' ? '(no move/click)' : r);
  const miss = await ev('JSON.stringify(window.__miss || [])', c); if (miss && miss !== '[]' && !String(miss).startsWith('EXC')) { lg += ' MISSED ' + miss; await ev('window.__miss = []', c); }
  if (/MISSING|MISSED|EXC/.test(lg)) missing++;
  console.log(String(k).padStart(2), String(s.ms / 1000).padStart(7), (s.doc === 'frame' ? 'frame ' : '') + String(lg).padEnd(48).slice(0, 48), '|', String(src).replace(/^\(\) => \{\s*|\s*\}$/g, '').slice(0, 70));
  if (/click|location/.test(src)) fs.writeFileSync(path.join(OUT, `step${String(k).padStart(2, '0')}.png`), Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
}
console.log(`rehearsal: ${list.length} steps, ${missing} missing; screenshots in ${OUT}`);
b.close(); process.exit(missing ? 1 : 0);
