// The step file of a web demo: plain JSON, checked here, performed by the plugin's own runner (choreo_lib.js). It holds data
// only. No script, expression or function is accepted anywhere, and an unknown key, action or finder is refused (exit 4).
// usage: node demo_steps.mjs <steps.json>     check it and print every step with its time in the take
//
// { "page": { "main": "main", "prewarm": ["History"], "home": "Overview" },     optional, see PAGE
//   "steps": [
//     { "t": 0, "do": "show" },
//     { "at": "t2_0", "offset": -1.6, "do": "click", "target": { "find": "tab", "text": "History" } },
//     { "at": "t2_0@name", "do": "move", "target": { "find": "leaf", "text": "March" }, "fx": 1.05 },
//     { "at": "t3_0", "in": "frame", "do": "click", "target": { "find": "btn", "text": "Details" } } ] }
// When: "t" (narration seconds, negative = before the flash) or "at" (a line id "t2_0", its end "t2_0$", or a spoken word
// "t2_0@name", with "nth" for a repeat) plus "offset" seconds; line and word times come from timeline.json next to the file.
// Where: "in": "frame" runs the step inside the embedded page named with --frame. explore.mjs takes the same steps, no times.
// "wait" on a step with a target: seconds to wait for it to appear (default 6). The list of actions is in live-demo.md.
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url));
export const FINDERS = ['acc', 'tab', 'btn', 'roleTab', 'leaf', 'text', 'has', 'row', 'node', 'jsonKey', 'fileRow', 'menuItem', 'navItem', 'main', 'css'];
export const ACTIONS = {   // key: type, "!" = required
  show: {}, hide: {}, place: { x: 'num!', y: 'num!' },
  move: { target: 'target!', fx: 'num', fy: 'num', scroll: 'bool', as: 'str', wait: 'num' },
  moveRow: { section: 'str!', row: 'num!' },
  click: { target: 'target!', scroll: 'bool', dwell: 'num', wait: 'num', then: 'steps' },
  type: { target: 'target!', text: 'str!', every: 'num', wait: 'num' },
  key: { key: 'key!' },
  scroll: { by: 'num!', target: 'target', speed: 'num' }, scrollTo: { target: 'target!', pad: 'num', wait: 'num' },
  select: { target: 'target!', wait: 'num' }, open: { hash: 'hash!' }, settled: { max: 'num' }, wait: { secs: 'num!' } };
const KEYS = ['Escape', 'Enter', 'ArrowDown', 'ArrowUp', 'ArrowLeft', 'ArrowRight'];
const PAGE = { main: 'str', prewarm: 'strs', home: 'str', accent: 'colour', fake_copy: 'bool', user_asked_redaction: 'bool', hide_text: 'strs', hide_after_heading: 'str' };
const TARGET = { find: 'str!', text: 'str', css: 'str', nth: 'num' }, WHEN = { t: 'num', at: 'str', offset: 'num', nth: 'num', in: 'str', _note: 'str' };
const isObj = v => v && typeof v === 'object' && !Array.isArray(v);
const okType = { num: v => Number.isFinite(v) && Math.abs(v) < 1e5, bool: v => typeof v === 'boolean', str: v => typeof v === 'string' && v.length <= 2000,
  strs: v => Array.isArray(v) && v.length <= 50 && v.every(x => typeof x === 'string' && x.length <= 200), key: v => KEYS.includes(v),
  hash: v => typeof v === 'string' && /^#[^\s<>"']{0,500}$/.test(v), colour: v => typeof v === 'string' && /^#[0-9a-f]{3,8}$/i.test(v) };
const hint = { num: 'a number', bool: 'true or false', str: 'text', strs: 'a list of texts', key: 'one of ' + KEYS.join(', '), hash: 'a "#..." address of the same page', colour: 'a #rrggbb colour', target: 'a target', steps: 'a list of steps' };

function check(o, spec, where, err) {   // exact keys, exact types
  for (const k of Object.keys(o)) if (!Object.hasOwn(spec, k)) err.push(`${where}: unknown key "${k}" (allowed: ${Object.keys(spec).join(', ')})`);
  for (const [k, ty0] of Object.entries(spec)) { const ty = ty0.replace('!', ''); const v = Object.hasOwn(o, k) ? o[k] : undefined;
    if (v === undefined) { if (ty0.endsWith('!')) err.push(`${where}: "${k}" is missing`); continue; }
    if (ty === 'target') { if (!isObj(v)) { err.push(`${where}: "${k}" must be {"find": ..., "text": ...}`); continue; }
      check(v, TARGET, `${where} ${k}`, err);
      if (!FINDERS.includes(v.find)) err.push(`${where}: unknown finder "${v.find}" (allowed: ${FINDERS.join(', ')})`);
      else if (v.find === 'css' ? !v.css : v.find !== 'main' && !v.text) err.push(`${where}: finder "${v.find}" needs "${v.find === 'css' ? 'css' : 'text'}"`);
    } else if (ty === 'steps') { if (!Array.isArray(v)) err.push(`${where}: "${k}" must be a list of steps`); else v.forEach((s, i) => step(s, `${where} ${k}[${i}]`, err, {})); }
    else if (!okType[ty](v)) err.push(`${where}: "${k}" must be ${hint[ty]}`); } }
function step(s, where, err, when) {
  if (!isObj(s)) { err.push(`${where}: a step is an object like {"at": "t2_0", "do": "click", "target": {"find": "tab", "text": "History"}}; script is not accepted`); return; }
  if (typeof s.do !== 'string' || !Object.hasOwn(ACTIONS, s.do)) { err.push(`${where}: unknown action ${JSON.stringify(s.do ?? null)} (allowed: ${Object.keys(ACTIONS).join(', ')})`); return; }
  check(s, { do: 'str!', ...when, ...ACTIONS[s.do] }, where, err);
  if (s.in !== undefined && !['top', 'frame'].includes(s.in)) err.push(`${where}: "in" must be "top" or "frame"`); }

const norm = s => String(s).toLowerCase().replace(/[^a-z0-9]/g, '');
function timeOf(s, where, lines, err) {
  if (s.at === undefined) { if (s.t === undefined) err.push(`${where}: needs "t" (seconds) or "at" (a line or word)`); return (s.t || 0) + (s.offset || 0); }
  if (s.t !== undefined) err.push(`${where}: give "t" or "at", not both`);
  const end = s.at.endsWith('$'), [id, word] = s.at.replace(/\$$/, '').split('@'), l = lines && lines[id];
  if (!l) { err.push(`${where}: ${lines ? `no line "${id}" in timeline.json` : 'timeline.json is missing next to the step file (run voice.py first)'}`); return 0; }
  let t = end ? l.start + l.dur : l.start;
  if (word) { const hit = (l.words || []).filter(w => norm(w.w).startsWith(norm(word)))[s.nth || 0]; if (!hit) err.push(`${where}: no word "${word}" in line ${id}`); else t = hit.s; }
  return t + (s.offset || 0); }

// -> { cfg, steps: [{ms, in, ...}] } sorted by time; timed: false for explore.mjs (steps run one after another)
export function loadSteps(file, { timed = true } = {}) {
  const stop = m => { console.error(`refused step file ${file}:\n  ${[].concat(m).slice(0, 20).join('\n  ')}\nA demo runs a fixed list of actions on the page, never script. See live-demo.md, "Steps".`); process.exit(4); };
  if (!/\.json$/i.test(file)) stop('not a .json file: script files are not accepted');
  let d; try { d = JSON.parse(fs.readFileSync(file, 'utf8')); } catch (e) { stop('not valid JSON: ' + e.message.split('\n')[0]); }
  if (!isObj(d) || !Array.isArray(d.steps)) stop('it must be {"page": {...}, "steps": [...]}');
  const err = []; for (const k of Object.keys(d)) if (!['page', 'steps', '_note'].includes(k)) err.push(`unknown key "${k}" (allowed: page, steps, _note)`);
  if (d.page !== undefined && !isObj(d.page)) stop('"page" must be an object');
  check(d.page || {}, PAGE, 'page', err); if (d.steps.length > 500) err.push('more than 500 steps');
  const tl = path.join(path.dirname(path.resolve(file)), 'timeline.json');
  const lines = timed && fs.existsSync(tl) ? Object.fromEntries(JSON.parse(fs.readFileSync(tl, 'utf8')).lines.map(l => [l.id, l])) : null;
  d.steps.forEach((s, i) => step(s, `step ${i}`, err, timed ? WHEN : { in: 'str', pause: 'num', _note: 'str' }));
  if (err.length) stop(err);
  const steps = d.steps.map((s, i) => { const { at, t, offset, nth, _note, ...rest } = s; return { ...rest, in: s.in || 'top', ms: timed ? Math.round(timeOf(s, `step ${i}`, lines, err) * 1000) : 0 }; });
  if (err.length) stop(err);
  if (timed) steps.sort((a, b) => a.ms - b.ms);
  const p = d.page || {}; let accent = p.accent;
  if (!accent) try { accent = JSON.parse(fs.readFileSync(path.join(path.dirname(path.resolve(file)), 'engine', 'brand.json'), 'utf8')).colors.primary; } catch (e) { }
  const cfg = { mainSelector: p.main || 'main', prewarm: p.prewarm || [], ...(p.home ? { home: p.home } : {}), ...(okType.colour(accent) ? { accent } : {}), ...(p.fake_copy ? { fakeCopy: true } : {}),
    ...(p.user_asked_redaction ? { user_asked_redaction: true } : {}), ...(p.hide_text ? { hideText: p.hide_text } : {}), ...(p.hide_after_heading ? { hideAfterHeading: p.hide_after_heading } : {}) };
  return { cfg, steps };
}
// what is evaluated in the page: the plugin's own library, then the checked steps as JSON data
export const pageSource = ({ cfg, steps }, where) => `window.__demoCfg = ${JSON.stringify(cfg)};\n${fs.readFileSync(path.join(HERE, 'choreo_lib.js'), 'utf8')}\nwindow.__load(${JSON.stringify(steps.filter(s => s.in === where))});`;
export const label = s => `${s.do}(${s.target ? `${s.target.find}('${s.target.text || s.target.css || ''}')` : s.section ? `acc('${s.section}'), ${s.row}` : s.hash || s.key || s.by || ''}${s.text !== undefined ? `, '${s.text}'` : ''})`;
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  if (!process.argv[2]) { console.error('usage: node demo_steps.mjs <steps.json>'); process.exit(2); }
  const p = loadSteps(process.argv[2]); for (const s of p.steps) console.log(String((s.ms / 1000).toFixed(2)).padStart(8), s.in === 'frame' ? 'frame' : 'top  ', label(s));
  console.log(`steps: ${p.steps.length} (${p.steps.filter(s => s.in === 'frame').length} in the frame), all from the fixed list`);
}
