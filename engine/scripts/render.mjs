// Deterministic renderer: loads a local stage page (an existing .html file, network blocked: local_page.mjs), calls window.setup(timeline) then window.render(t) per frame, screenshots each.
// usage: node render.mjs <page.html> <fmt 16x9|9x16|1x1|4x5> <outDir> [--fps 30] [--at t1,t2,...  (stills as PNG instead of a frame sequence)]
// [--media t1,t2] prints the product frame rectangles on screen at each time (window.mediaFrames, JSON; review.py's
// clipped-text gate). [--query <name>[:<data>]] answers one of the fixed measurements in QUERIES below after setup (JSON); no script is accepted.
// [--lint] runs window.lint() (lines starting "NOTE" are advisory and do not fail it); [--plan] prints the caption blocks as shown (window.capPlan(), JSON) for review.py G5. beats.json next to the page (if any) is exposed as window.BEATS (caption emphasis), brief.json (or ../brief.json) as window.BRIEF (hook lint). FPS env = default fps.
import { spawn, execFileSync } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { chromeBin, SANDBOX_FLAGS } from './chrome_bin.mjs'; import { localPage, blockNetwork, OFFLINE_FLAGS } from './local_page.mjs';
const HERE = path.dirname(new URL(import.meta.url).pathname);
const args = process.argv.slice(2); const [pageRel, fmt, outDir] = args; const pageURL = localPage(pageRel, 'render.mjs');
const opt = k => { const i = args.indexOf(k); return i > 0 ? args[i + 1] : null; };
const FPS = parseFloat(opt('--fps') || process.env.FPS || 30), AT = opt('--at');
const [W, H] = { '9x16': [1080, 1920], '4x5': [1080, 1350], '1x1': [1080, 1080] }[fmt] || [1920, 1080];
const QUERIES = {   // name -> the plugin's own measurement; its argument is data (a list, or "<element id or selector>@<seconds>")
  camPlan: '() => window.camPlan ? window.camPlan() : []', composeStats: '() => window.composeStats()', idleRects: 'ts => window.idleRects ? window.idleRects(ts) : []',
  rect: "id => { const e = document.getElementById(id); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }",
  inkRects: 'css => { const e = document.querySelector(css); return e && window.inkRects ? window.inkRects(e) : null; }',
  // launch_stage.py: the boxes of these ids, and the texts that do not fit their box
  fitBoxes: String.raw`ids => { const T={};for(const i of ids){const e=document.getElementById(i);if(!e)continue;const r=e.getBoundingClientRect();T[i]=[r.left,r.top,r.width,r.height]}
const F=[];for(const e of document.querySelectorAll('.cq,.lr>div,.rowc>div,.kr>div,.in,.rr,.rep,.tbl,.scr,.hl,.new,.fld,.card>div,.prev,.stp,.bc>div,.ab b,.sb,.rec p,.nh,.pane,.by,.repo,.wm')){if(!e.clientWidth)continue;
const x=e.scrollWidth-e.clientWidth,y=e.scrollHeight-e.clientHeight,s=e.closest('.scene');if(x>2||(y>2&&e.matches('.new,.rep,.scr,.pane,.prev')))F.push([s?s.dataset.beats:'',(e.querySelector('.ty')||e).textContent.trim().replace(/\s+/g,' ').slice(0,60),x>2?x:y,x>2?'wide':'tall'])}return [T,F] }` };
const sleep = ms => new Promise(r => setTimeout(r, ms));
fs.mkdirSync(outDir, { recursive: true });
const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'ev-chrome-'));   // never inside the skill (an rsync --delete of scripts/ killed a live profile)
const chrome = spawn(chromeBin(), [...SANDBOX_FLAGS, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run', ...OFFLINE_FLAGS, `--remote-debugging-port=0`, `--window-size=${W},${H}`, `--user-data-dir=${prof}`, 'about:blank'], { stdio: 'ignore' });
let targets = null; for (let i = 0; i < 60 && !targets; i++) { await sleep(300); try { const port = fs.readFileSync(path.join(prof, 'DevToolsActivePort'), 'utf8').split('\n')[0]; targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); } catch (e) { } }
const pg = targets.find(t => t.type === 'page'); const ws = new WebSocket(pg.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let seq = 0; const pend = new Map();
ws.onmessage = ev => { const m = JSON.parse(ev.data); if (m.id && pend.has(m.id)) { const p = pend.get(m.id); pend.delete(m.id); m.error ? p.rej(new Error(m.error.message)) : p.res(m.result); } };
const send = (method, params = {}) => new Promise((res, rej) => { const id = ++seq; pend.set(id, { res, rej }); ws.send(JSON.stringify({ id, method, params })); });
const ev = async e => { const r = await send('Runtime.evaluate', { expression: e, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails)); return r.result.value; };
await send('Page.enable'); await send('Runtime.enable'); await blockNetwork(send);
await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: pageURL + `?fmt=${fmt}${process.env.SEED ? '&seed=' + process.env.SEED : ''}` });
for (let i = 0; i < 100; i++) { await sleep(100); if (await ev("document.readyState==='complete'")) break; }
await ev('document.fonts.ready.then(()=>document.fonts.size)'); await sleep(300);
const tl = JSON.parse(fs.readFileSync(path.join(path.dirname(path.resolve(pageRel)), 'timeline.json'), 'utf8'));
const bj = path.join(path.dirname(path.resolve(pageRel)), 'beats.json'); if (fs.existsSync(bj)) await ev(`window.BEATS=${JSON.stringify(JSON.parse(fs.readFileSync(bj, 'utf8')))};true`);
for (const bp of ['brief.json', '../brief.json'].map(f => path.join(path.dirname(path.resolve(pageRel)), f))) if (fs.existsSync(bp)) { await ev(`window.BRIEF=${JSON.stringify(JSON.parse(fs.readFileSync(bp, 'utf8')))};true`); break; }
// text-safe framing: the OCR boxes of every product still / clip in a frame (textsafe.py sidecar <media>.text.json, written
// here on first use and cached by mtime) go to window.TEXTBOX, so engine.js frames camera keys between text lines. TEXTSAFE=0 skips.
if (process.env.TEXTSAFE !== '0') {
  const srcs = await ev(`[...new Set([...document.querySelectorAll('.cam img,.cam video,.screen img,.screen video,.vp img,.vp video,.bleed img,.bleed video,[data-cam] img,[data-cam] video,img[data-cam],video[data-cam]')].map(e=>e.getAttribute('src')).filter(Boolean))]`);
  const TB = {}; const pdir = path.dirname(path.resolve(pageRel));
  for (const src of srcs || []) { const f = path.resolve(pdir, src); if (!fs.existsSync(f)) continue; const side = f + '.text.json';
    const stale = () => !fs.existsSync(side) || fs.statSync(side).mtimeMs < fs.statSync(f).mtimeMs || JSON.parse(fs.readFileSync(side, 'utf8')).v !== 2;
    try { if (stale()) execFileSync('python3', [path.join(HERE, 'textsafe.py'), 'boxes', f], { stdio: 'ignore', timeout: 180000 });
      TB[src] = JSON.parse(fs.readFileSync(side, 'utf8')); } catch (e) { console.error('textsafe: no OCR for', src, String(e).slice(0, 120)); } }
  await ev(`window.TEXTBOX=${JSON.stringify(TB)};true`);
}
await ev(`window.setup ? window.setup(${JSON.stringify(tl)}) : true`);
const shoot = async (t, file, fmtImg) => { await ev(`window.render ? window.render(${t}) : true`); const s = await send('Page.captureScreenshot', { format: fmtImg, quality: fmtImg === 'jpeg' ? 92 : undefined, clip: { x: 0, y: 0, width: W, height: H, scale: 1 } }); fs.writeFileSync(file, Buffer.from(s.data, 'base64')); };
if (opt('--query')) { const [, q, x] = opt('--query').match(/^(\w+):?([\s\S]*)$/) || []; const [el, at] = (x || '').split('@');
  if (!Object.hasOwn(QUERIES, q)) { console.error(`unknown --query (allowed: ${Object.keys(QUERIES).join(', ')})`); ws.close(); chrome.kill(); process.exit(4); }
  if (at) await ev(`window.render(${parseFloat(at) || 0})`);
  const data = ['idleRects', 'fitBoxes'].includes(q) ? JSON.parse(x) : el || null;
  console.log(JSON.stringify(await ev(`(${QUERIES[q]})(${JSON.stringify(data)})`))); ws.close(); chrome.kill(); await sleep(300); fs.rmSync(prof, { recursive: true, force: true }); process.exit(0); }
if (opt('--media')) { const r = []; for (const t of opt('--media').split(',')) r.push({ t: parseFloat(t), frames: await ev(`window.mediaFrames ? window.mediaFrames(${parseFloat(t)}) : []`) }); console.log(JSON.stringify(r)); ws.close(); chrome.kill(); await sleep(300); fs.rmSync(prof, { recursive: true, force: true }); process.exit(0); }
if (args.includes('--plan')) { const r = await ev(`window.capPlan ? window.capPlan() : null`); console.log(JSON.stringify(r)); ws.close(); chrome.kill(); await sleep(300); fs.rmSync(prof, { recursive: true, force: true }); process.exit(0); }
if (args.includes('--lint')) { const r = await ev(`window.lint ? window.lint(${parseFloat(process.env.HOLD || 1.6)}) : ['ENGINE did not load (window.lint missing): a syntax or setup error in engine.js; the page renders blank']`); const hard = r.filter(x => !/^NOTE /.test(x));
  // --lint-summary (build_video.sh): the full list goes to <outDir>/lint.txt and the console groups it by code: a code with
  // <= 3 lines prints them all, a bigger one its first 2 + a count and its scenes. Same findings, same exit code; review.py
  // reads the full list (no flag)
  let shown = r;
  if (args.includes('--lint-summary') && r.length) { fs.mkdirSync(outDir, { recursive: true }); fs.writeFileSync(path.join(outDir, 'lint.txt'), r.join('\n') + '\n');
    const by = new Map(); r.forEach(x => { const c = (x.match(/^(NOTE [A-Z-]+|[A-Z][A-Z0-9-]*)/) || ['?'])[0]; if (!by.has(c)) by.set(c, []); by.get(c).push(x); });
    shown = []; by.forEach((ls, c) => { if (ls.length <= 3) { shown.push(...ls); return; }
      const sc = [...new Set(ls.map(x => (x.slice(c.length).match(/^\s+([^\s:]+)/) || [, ''])[1]).filter(Boolean))];
      shown.push(...ls.slice(0, 2), `${c} +${ls.length - 2} more (${ls.length} total; scenes: ${sc.join(' ')}): full list in out/lint.txt`); }); }
  console.log(r.length ? shown.join('\n') + (hard.length ? '' : '\nlint: clean (notes only)') : 'lint: clean'); ws.close(); chrome.kill(); await sleep(300); fs.rmSync(prof, { recursive: true, force: true }); process.exit(hard.length ? 3 : 0); }
if (AT) { for (const [i, t] of AT.split(',').entries()) await shoot(parseFloat(t), path.join(outDir, `still_${fmt}_${String(i + 1).padStart(2, '0')}.png`), 'png'); }
else { const n = Math.ceil(tl.total * FPS); for (let i = 0; i < n; i++) { await shoot(i / FPS, path.join(outDir, `f_${String(i).padStart(5, '0')}.jpg`), 'jpeg'); if (i % 250 === 0) console.log(fmt, 'frame', i, '/', n); } }
ws.close(); chrome.kill(); await sleep(300); fs.rmSync(prof, { recursive: true, force: true }); console.log('done', fmt);
