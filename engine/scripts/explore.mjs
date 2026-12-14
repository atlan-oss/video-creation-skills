// UI discovery (live web demos), headless with the demo profile: open a page, run optional JS steps, and save a
// screenshot + the visible text after each, so the script and choreography are written from what the page really says.
// usage: node explore.mjs <url> <outPrefix> [steps.json] [--frame <url-substring>] [--timeout 180] [--profile DIR]
//        [--w 1280 --h 660 --scale 1]   (explore at the TAKE's viewport: a smaller viewport can change the app's layout)
//   steps.json: [["<js run in the page>", waitMs, "top"|"frame"], ...]   e.g. [["[...document.querySelectorAll('[role=tab]')].find(t => t.textContent.trim() === 'History').click()", 3000]]
// Writes <outPrefix>_0.png/.txt (after load) and _<k>.png/.txt after each step; with --frame each .txt also holds the
// iframe's own text (FRAME section), and steps marked "frame" run inside it. Read-only: never submit forms or click
// anything that writes to the server. Iframe apps (a tool embedded in app.example.com): explore through the app with
// --frame "<url-substring of the iframe>"; the frame's standalone URL needs its own sign-in (it gets its token from the host app).
// Many list pages take a query parameter (e.g. &q=CSAT): try it before typing into a search box.
// The whole run is killed after --timeout seconds (macOS has no `timeout`), so a hung page can't block the session.
import fs from 'node:fs';
import { launch, loadScope, requireScope, sleep, PROFILE_DEFAULT } from './cdp_lib.mjs';
const a = process.argv.slice(2); const [url, out, stepsFile] = a;
const opt = (k, d) => { const i = a.indexOf('--' + k); return i >= 0 ? a[i + 1] : d; };
if (!url || !out) { console.error('usage: node explore.mjs <url> <outPrefix> [steps.json] [--frame <sub>] [--timeout 180]'); process.exit(2); }
const steps = stepsFile && !stepsFile.startsWith('--') ? JSON.parse(fs.readFileSync(stepsFile, 'utf8')) : [];
const FRAME = opt('frame', null);
const SCOPE = loadScope([out, stepsFile]); requireScope(url, SCOPE);
const b = await launch({ W: +opt('w', 1280), H: +opt('h', 660), DSF: +opt('scale', 1), profile: opt('profile', PROFILE_DEFAULT), scrollbars: true, scope: SCOPE });
setTimeout(() => { console.error(`explore: timed out after ${opt('timeout', 180)} s`); b.close(); process.exit(4); }, +opt('timeout', 180) * 1000).unref();
await b.send('Page.navigate', { url }); await sleep(4000); await b.netIdle(1000, 15000);   // SPAs here take 8-15 s to render
const snap = async (k) => { const c = FRAME ? await b.frameCtx(FRAME, 3000) : null;
  fs.writeFileSync(`${out}_${k}.png`, Buffer.from((await b.send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
  let t = await b.ev(`location.href + '\\n' + document.body.innerText.slice(0, 4000)`);
  if (FRAME) t += '\n\n===== FRAME ' + (c ? await b.ev(`location.href + '\\n' + document.body.innerText.slice(0, 6000)`, c) : `none matching "${FRAME}"`);
  fs.writeFileSync(`${out}_${k}.txt`, String(t)); };
await snap(0);
for (let k = 0; k < steps.length; k++) { const [js, wait, where] = steps[k]; const c = where === 'frame' ? await b.frameCtx(FRAME, 8000) : undefined;
  if (where === 'frame' && !c) console.log(k + 1, 'frame not found:', FRAME);
  console.log(k + 1, where || 'top', js.slice(0, 70), '->', String(await b.ev(js, c)).slice(0, 300)); await sleep(wait || 3000); await snap(k + 1); }
b.close(); console.log(`saved ${steps.length + 1} snapshots: ${out}_*.png/.txt`); process.exit(0);
