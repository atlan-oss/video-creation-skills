// Background live-demo take: headless Chrome (a dedicated, already-logged-in profile) runs the choreography and its
// frames are captured over CDP, so nothing appears on the user's screen and no "started debugging" bar is ever drawn.
// usage: node record_headless.mjs <url> <choreo.js> <out.mp4> [--profile DIR] [--w 1280] [--h 660] [--scale 2]
//        [--delay 9000] [--tail 4] [--prewarm <url>,<url>] [--settle 15000] [--serve <dir>] [--wait-busy 900]
//        [--frame <url-substring> [--frame-js choreo_frame.js] [--frame-ready "<js>"]] [--log <file>|--no-log] [--fit-el .win]
// Viewport (Legibility): the framed page is 1760 px wide in a 16:9 frame, so a CSS px becomes 1760 / --w frame px. App UI
// text is 13-15 CSS px; at --w 1280 it read at 1.7-2.2% of the short side and every named label needed a push.
// Natural app scale is the default again (reviewers: the app screen looked "very zoomed in" and not nice):
// --w 1280 --h 660 --scale 2 shows the app as people see it (the earlier liked videos); legibility comes from a few gentle
// pushes (<= 1.35x, camera.py) on the named region, and scale 2 leaves 1.45x of headroom without upscaling. 880x454 @3
// (an earlier default) made the app look browser-zoomed. Explore and rehearse at the same --w/--h (layout changes with width).
// The take writes <out>.meta.json {w, h, scale, url, frame}: assemble_live and camera.py read the capture scale from it.
// Machine sharing: the take holds ~/.cache/video-creation-skills/recording.lock (wait_idle.sh --take-begin) and waits up to
// --wait-busy s for heavy renders (ffmpeg, render.mjs) to finish before it starts; renders started through ffrun.py wait
// for the lock. --serve <dir>: serve that folder on a free 127.0.0.1 port and open <url> relative to it (terminal
// replays: `--serve src 'term_replay.html?cast=terminal.cast'`), no background http.server to remember or collide with.
// Take log: every line is also written to <out>.log (review.py reads MISSING / MISSED / LATE from it); no tee needed.
// Prewarm: --prewarm visits each URL first (network idle + 1 s) so the take's first visit renders from cache; the page
// itself loads to network idle (up to --settle ms) before arming. In-page tab prewarm: __demoCfg.prewarm (choreo_lib).
// Iframe apps (--frame): the choreography in <choreo.js> drives the top document; <choreo_frame.js> (default: next to
// choreo.js) holds choreo_lib + the frame's own steps (window.__choreo, no __go) and is injected into the first iframe
// whose URL contains the substring, as soon as it is ready, on the SAME narration clock (its __t0 is the top page's).
// Frame steps already past at injection run at once and print LATE. Both shot logs are merged into <out>.shots.json, frame
// boxes offset by the iframe's position, so camera.py, soft transitions and review.py see one page.
// Window cards (--fit-el <selector>, terminal replays: --fit-el .win): after the page is ready (window.__ready), the
// viewport is resized to that element's box (window.__win when the page sets it), so the capture IS the window, edge to
// edge, with no page around it; the meta gets "card": "window" and assemble_live / edl_cut place it on the video ground
// as its own card (two layers, the ground and the window). Terminal renders use --scale 1.375 (16:9): one
// CSS px = 1760 / 1280 frame px, the app screens' scale, so the capture is the final pixels and nothing resamples the
// text (DSF 2 + a 0.69x downscale measured 0.80 edge acutance against 0.93 native; app screens 0.83-0.85). The take is
// encoded 4:4:4 (crf 10) so coloured terminal text keeps its edges through the cut.
// Sharpness: --force-device-scale-factor makes the screencast deliver 2x frames (DSF in Emulation alone is ignored),
// and PNG avoids JPEG artefacts; an earlier demo looked pixelated at 1280x660 JPEG upscaled 1.4-2.2x.
// The choreography must call __go(D) itself (choreo.py appends it); --delay replaces its D so the flash lands early.
// Frames come from Page.startScreencast with their own timestamps (frames arrive only when pixels change); they are
// rebuilt into a constant 30 fps MP4 with ffmpeg's concat durations, so assemble_live.py finds the flash as usual.
import { execFileSync } from 'node:child_process'; import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'; import http from 'node:http';
import { fileURLToPath } from 'node:url';
import { launch, loadScope, requireScope, sleep, frameRectJs, teeTo, PROFILE_DEFAULT } from './cdp_lib.mjs';
const a = process.argv.slice(2); let [url, choreo, out] = a;
const opt = (k, d) => { const i = a.indexOf('--' + k); return i >= 0 ? a[i + 1] : d; };
if (!url || !choreo || !out) { console.error('usage: node record_headless.mjs <url> <choreo.js> <out.mp4> [options] (see header)'); process.exit(2); }
const PROFILE = opt('profile', PROFILE_DEFAULT);
let W = +opt('w', 1280), H = +opt('h', 660); const DSF = +opt('scale', 2), FITEL = opt('fit-el', /term_replay\.html/.test(url) && !/[?&]edge=0/.test(url) ? '.win' : null) /* terminal replays: window cards by default */, DELAY = +opt('delay', 9000), TAIL = +opt('tail', 4);   // 9 s lead: prewarm needs it
const FRAME = opt('frame', null); const FRAMEJS = opt('frame-js', path.join(path.dirname(path.resolve(choreo)), 'choreo_frame.js'));
const READY = opt('frame-ready', "document.readyState === 'complete' && !!document.body && document.body.innerText.trim().length > 20");
const log = teeTo(a.includes('--no-log') ? null : opt('log', out.replace(/\.mp4$/, '') + '.log'));
const HERE = path.dirname(fileURLToPath(import.meta.url));
const idle = (args) => { try { execFileSync('bash', [path.join(HERE, 'wait_idle.sh'), ...args], { stdio: ['ignore', 'inherit', 'inherit'] }); return true; } catch (e) { return false; } };
if (!idle(['--take-begin', 'record_headless ' + path.basename(out), '--max', opt('wait-busy', '900')])) { console.error('take refused: the machine is busy (wait_idle.sh --status)'); process.exit(6); }
const release = () => idle(['--take-end']); process.on('exit', release);
let server = null;
if (opt('serve', null)) {                              // serve a folder (terminal replay) on a free port
  const root = path.resolve(opt('serve', '.'));
  server = http.createServer((req, res) => { const f = path.join(root, decodeURIComponent(req.url.split('?')[0]));
    if (!f.startsWith(root) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'Content-Type': f.endsWith('.html') ? 'text/html' : f.endsWith('.js') ? 'text/javascript' : 'application/octet-stream' }); fs.createReadStream(f).pipe(res); });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  url = `http://127.0.0.1:${server.address().port}/${url.replace(/^\//, '')}`; log('serving', root, 'at', url);
}
fs.writeFileSync(out.replace(/\.mp4$/, '') + '.meta.json', JSON.stringify({ w: W, h: H, scale: DSF, url, frame: FRAME }));
const SCOPE = loadScope([choreo, out]); requireScope(url, SCOPE);
const b = await launch({ W, H, DSF, profile: PROFILE, scope: SCOPE }); const { send, ev } = b;
const frames = []; const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'take-'));
b.listeners.push(m => { if (m.method === 'Page.screencastFrame' && !m.sessionId) { const f = path.join(dir, `f_${String(frames.length).padStart(6, '0')}.${opt('format', 'png') === 'png' ? 'png' : 'jpg'}`);
  fs.writeFileSync(f, Buffer.from(m.params.data, 'base64')); frames.push({ f, ts: m.params.metadata.timestamp });
  b.raw('Page.screencastFrameAck', { sessionId: m.params.sessionId }); } });
for (const u of (opt('prewarm', '') || '').split(',').filter(Boolean)) {   // visit first so the take's own visit is warm
  await send('Page.navigate', { url: u }); await sleep(1500); const ni = await b.netIdle(800, 15000);
  // iframe apps keep polling, so "network idle" never comes: the frame being ready (its text rendered) is the signal
  let fr = null; if (FRAME) { const c = await b.frameCtx(FRAME, 15000); if (c) for (let k = 0; k < 40 && String(await ev(READY, c)) !== 'true'; k++) await sleep(250); fr = c && String(await ev(READY, c)) === 'true'; }
  await sleep(1000); log('prewarm url:', u, ni ? 'idle' : (fr ? 'ready (frame rendered; the app keeps polling, which is fine)' : (FRAME ? 'NOT READY: the frame did not render in 25 s' : 'still loading after 15 s (polling apps never go idle; check the frame)'))); }
await send('Page.navigate', { url }); await sleep(4000);
const netq = await b.netIdle(1000, +opt('settle', 15000));
const where = await ev('location.href + " | " + document.title');
log('page:', where, netq ? '(network idle)' : '(network still busy: raise --settle or prewarm)');
if (FITEL) {                                           // the capture is the element (a terminal window), edge to edge
  for (let k = 0; k < 80 && String(await ev('!!window.__ready')) !== 'true'; k++) await sleep(250);
  const wh = JSON.parse(String(await ev(`JSON.stringify(window.__win || (r => r ? [Math.ceil(r.width), Math.ceil(r.height)] : null)(document.querySelector(${JSON.stringify(FITEL)})?.getBoundingClientRect()))`)) || 'null');
  if (!wh) { console.error(`--fit-el ${FITEL}: no such element`); b.close(); process.exit(2); }
  [W, H] = wh; await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: DSF, mobile: false }); await sleep(400);
  const got = JSON.parse(String(await ev('JSON.stringify([innerWidth, innerHeight, devicePixelRatio])')));
  log(`viewport fitted to ${FITEL}: ${W}x${H} CSS px @${DSF} (${Math.round(W * DSF)}x${Math.round(H * DSF)} px; page reports ${got.join(' x ')})`);
  fs.writeFileSync(out.replace(/\.mp4$/, '') + '.meta.json', JSON.stringify({ w: W, h: H, scale: DSF, url, frame: FRAME, card: 'window' }));
}
if (/login|sign.?in|auth/i.test(where || '')) { console.error('not logged in: open the profile visibly and sign in once'); b.close(); process.exit(2); }
let js = fs.readFileSync(choreo, 'utf8').replace(/window\.__go\(\d*\);?\s*$/, `window.__go(${DELAY});`);
const stepsOf = s => [...s.matchAll(/\[(-?\d+), \(\) =>/g)].map(m => +m[1]);
const fjs = FRAME ? fs.readFileSync(FRAMEJS, 'utf8').replace(/window\.__go\(\d*\);?\s*$/, '') : '';
const fsteps = FRAME ? stepsOf(fjs) : []; const firstFrame = fsteps.length ? Math.min(...fsteps) : 0;
const lastMs = Math.max(...stepsOf(js), ...fsteps, 0);
await send('Page.startScreencast', { format: opt('format', 'png'), maxWidth: Math.round(W * DSF), maxHeight: Math.round(H * DSF), everyNthFrame: 1 });
await sleep(500);
log('armed:', await ev(js));
// keep the page painting steadily so idle stretches still produce frames (a 1x1 element toggling outside the viewport)
await ev("setInterval(()=>{const d=document.getElementById('__tick')||document.body.appendChild(Object.assign(document.createElement('div'),{id:'__tick'}));d.style.cssText='position:fixed;left:-2px;top:0;width:1px;height:1px;background:'+(Date.now()%2?'#000':'#fff');},100)");
const endWall = Date.now() + DELAY + lastMs + TAIL * 1000;
let fctx = null, injected = false; const late = [];
const narr = async () => +(await ev('window.__t0 === null || window.__t0 === undefined ? -1 : performance.now() - window.__t0'));   // narration ms, top clock
while (Date.now() < endWall) {
  if (FRAME && !injected) {
    const c = await b.frameCtx(FRAME, 0);
    if (c && String(await ev(READY, c)) === 'true') {
      const n = await narr();
      if (n >= 0) {                                        // inject once the narration clock runs (after the flash)
        const r = await ev(fjs + `; window.__t0 = performance.now() - ${n}; window.__choreo.forEach(([ms, fn], i) => setTimeout(() => { try { fn(); } catch (e) { console.log('[choreo frame]', e); } }, Math.max(0, ms - ${n}))); 'frame armed at narration ' + (${n} / 1000).toFixed(2) + ' s'`, c);
        fctx = c; injected = true; log(r, `(${c.contextId ? 'isolated world' : 'OOPIF session'}; first frame step at ${(firstFrame / 1000).toFixed(2)} s)`);
        fsteps.forEach((ms, i) => { if (ms < n - 50) late.push(`LATE frame step ${i} (${(ms / 1000).toFixed(2)} s) ran ${((n - ms) / 1000).toFixed(2)} s late: the frame was not ready`); });
      }
    }
  }
  await sleep(250);
}
const pw = await ev('window.__prewarm || "none"'); log('prewarm:', pw);
let shots = JSON.parse((await ev('JSON.stringify(window.__shotLog || [])')) || '[]');
// steps whose target never appeared (clickWhen / typeInto / move / click log to window.__miss): a missed click leaves the
// page where it was while the voice moves on (a take once narrated a page that never opened), so say it loudly
let missed = JSON.parse((await ev('JSON.stringify(window.__miss || [])')) || '[]');
if (FRAME) {
  if (!injected) late.push(`LATE frame never ready: no iframe matching "${FRAME}" (or the ready check stayed false); its steps did not run`);
  else {
    const fs_ = await ev('JSON.stringify([window.__shotLog || [], window.__miss || []])', fctx);
    const [flog, fmiss] = String(fs_).startsWith('EXC') ? [[], ['frame context lost (the iframe navigated or reloaded during the take)']] : JSON.parse(fs_);
    const [ox, oy] = (await ev(frameRectJs(FRAME))) || [0, 0]; const mv = bx => bx && [bx[0] + ox, bx[1] + oy, bx[2], bx[3]];
    // the app shell around the iframe (its sidebar, header) is a landmark too: frame shots only saw the frame's own
    // elements, so a push cut the shell's sidebar counts in half (seen in an earlier final take); add the top document's landmarks
    // outside the iframe, taken at the end of the take (the shell does not change while the frame is driven)
    const topLm = JSON.parse(String(await ev(`JSON.stringify((() => { const f = [...document.querySelectorAll('iframe')].find(f => (f.src || '').includes(${JSON.stringify(FRAME)})); const fr = f ? f.getBoundingClientRect() : null;
      return [...document.querySelectorAll('h1,h2,h3,h4,[role=tab],button,a,label,span,p,li')].filter(e => { const r = e.getBoundingClientRect();
        return r.width > 4 && r.height > 4 && r.width < 900 && r.height < 140 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth && (e.children.length === 0 || /^(H\\d|BUTTON|A|LABEL)$/.test(e.tagName))
          && !(fr && r.left >= fr.left - 1 && r.right <= fr.right + 1 && r.top >= fr.top - 1 && r.bottom <= fr.bottom + 1); }).slice(0, 200).map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(Math.round); }); })())`)) || '[]');
    shots = [...shots, ...flog.map(s => ({ ...s, frame: true, ...(s.target ? { target: mv(s.target), card: mv(s.card), others: [...(s.others || []).map(mv), ...topLm] } : {}),
      ...(s.pt ? { pt: [s.pt[0] + ox, s.pt[1] + oy] } : {}) }))].sort((p, q) => p.t - q.t);
    missed = [...missed, ...fmiss.map(m => 'frame: ' + m)]; log(`frame shots merged: ${flog.length} (iframe at ${Math.round(ox)},${Math.round(oy)}; ${topLm.length} app-shell landmarks added)`);
  }
}
fs.writeFileSync(out.replace(/\.mp4$/, '') + '.shots.json', JSON.stringify(shots));
for (const l of late) log(l);
if (missed.length) log(`MISSED ${missed.length} step(s): ${missed.join(' | ')}  -- the take does not match the narration; fix and re-record`);
if (/NOT SETTLED|MISSED/.test(String(pw))) log(`WARN prewarm: ${pw}`);
const stopTs = Date.now() / 1000;   // screencast sends frames only on change: hold the last frame until the stop
await send('Page.stopScreencast'); b.close();
// rebuild a constant-rate video from the timestamped frames
frames.sort((x, y) => x.ts - y.ts);   // screencast frames can arrive slightly out of order
const list = frames.map((x, i) => `file '${x.f}'\nduration ${Math.max(0.0005, (frames[i + 1]?.ts ?? Math.max(stopTs, x.ts + 1 / 30)) - x.ts).toFixed(4)}`).join('\n') + `\nfile '${frames.at(-1).f}'\n`;
fs.writeFileSync(path.join(dir, 'list.txt'), list);
execFileSync('ffmpeg', ['-nostdin', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', path.join(dir, 'list.txt'), '-vf', FITEL ? 'fps=30,format=yuv444p' : 'fps=30,format=yuv420p',
  '-c:v', 'libx264', '-crf', FITEL ? '10' : '14', '-preset', 'fast', out]);
fs.rmSync(dir, { recursive: true, force: true });
log(`recorded ${frames.length} frames over ${(frames.at(-1).ts - frames[0].ts).toFixed(1)}s -> ${out}`);
log(`recording done: ${missed.length} missed step(s), ${late.length} late frame step(s)`);
if (server) server.close();
if (FRAME && !injected) process.exit(5);   // the frame's steps never ran: the take is unusable
process.exit(0);
