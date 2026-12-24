// Screenshot a local page this plugin wrote (an existing .html file: brand previews, stages, icons) after load, network blocked (local_page.mjs).
// usage: node shot.mjs <file://...html> <out.png> [width] [height] [scrollToSelector]
import { spawn } from 'node:child_process'; import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import { chromeBin, SANDBOX_FLAGS } from './chrome_bin.mjs'; import { localPage, blockNetwork, OFFLINE_FLAGS } from './local_page.mjs';
const [, , page, out, W = '1440', H = '1500', sel] = process.argv;
const url = localPage(page, 'shot.mjs');
const sleep = ms => new Promise(r => setTimeout(r, ms)); const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'shot-'));
const chrome = spawn(chromeBin(), [...SANDBOX_FLAGS, '--headless=new', '--disable-gpu', '--hide-scrollbars', ...OFFLINE_FLAGS, `--remote-debugging-port=0`, `--user-data-dir=${prof}`, 'about:blank'], { stdio: 'ignore' });
let tg = null; for (let i = 0; i < 60 && !tg; i++) { await sleep(300); try { const port = fs.readFileSync(path.join(prof, 'DevToolsActivePort'), 'utf8').split('\n')[0]; tg = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); } catch (e) { } }
const ws = new WebSocket(tg.find(t => t.type === 'page').webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let seq = 0; const pend = new Map(); ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { const p = pend.get(m.id); pend.delete(m.id); m.error ? p.rej(new Error(m.error.message)) : p.res(m.result); } };
const send = (method, params = {}) => new Promise((res, rej) => { const id = ++seq; pend.set(id, { res, rej }); ws.send(JSON.stringify({ id, method, params })); });
await send('Emulation.setDeviceMetricsOverride', { width: +W, height: +H, deviceScaleFactor: 1, mobile: false });
await send('Page.enable'); await blockNetwork(send); await send('Page.navigate', { url }); await sleep(2500);
if (sel) { await send('Runtime.evaluate', { expression: `document.querySelector(${JSON.stringify(sel)})?.scrollIntoView({block:'start'})` }); await sleep(800); }
const s = await send('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(out, Buffer.from(s.data, 'base64'));
ws.close(); chrome.kill(); console.log('shot', out);
