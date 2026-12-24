// Live web demo helpers and step runner (Video Creation Skills). demo_steps.mjs checks the step file (plain JSON) and hands
// this file its steps as data: __load(steps) maps each one to a fixed action and finder below. Nothing here runs text as code.
// Provides: redaction for customer viewing (only when asked), an overlay cursor (the real one does not move under CDP
// clicks) with eased, slightly arced, distance-scaled moves and a pre-click dwell, a click pulse, eased scrolling
// (scrollSmooth, scroll-into-view), finders, typing/wait helpers, a settle check (no skeletons, network quiet) used by
// prewarm, and __go(D): a magenta sync flash at D-0.5 s, then every step on the narration clock. Headless takes:
// record_headless.mjs (it can also run a second script inside an iframe: --frame). Motion rules: references/cursor.md.
(() => {
const main = () => document.querySelector((window.__demoCfg || {}).mainSelector || 'main') || document.scrollingElement;
const txt = (e) => (e.textContent || '').trim();
// --- customer redaction: hide internal status and feeds in the recording only (re-applied on every re-render)
function redact() {
  // Configure per page BEFORE injecting: window.__demoCfg = { hideText: ['Pending review'], hideAfterHeading: 'How it works',
  //   mainSelector: '.dashboard-main-scroll' }. Hides badges by exact text, and every block after the section that
  // holds hideAfterHeading (feeds, findings, usage). Tracked with data-demo-hidden and undone on views without that
  // heading, because SPAs reuse containers across tabs (an inline display:none leaks into the next tab).
  const cfg = window.__demoCfg || {};
  // No blur, hiding or redaction unless the user asks. Every rule here is ignored unless the config carries
  // user_asked_redaction: true (set only when the user asked, and tell them exactly what is hidden).
  if (cfg.user_asked_redaction !== true) { if (cfg.hideText || cfg.hideAfterHeading) window.__redactionRefused = true; return; }
  (cfg.hideText || []).forEach(t => document.querySelectorAll('span,div,p').forEach(s => { if (txt(s) === t && s.children.length < 3) s.style.visibility = 'hidden'; }));
  if (!cfg.hideAfterHeading) return;
  const hide = (e) => { if (e && e.style.display !== 'none') { e.style.display = 'none'; e.dataset.demoHidden = '1'; } };
  const m = main(); const head = m && [...m.querySelectorAll('h1,h2,h3,h4')].find(h => txt(h) === cfg.hideAfterHeading);
  if (!head) { document.querySelectorAll('[data-demo-hidden]').forEach(e => { e.style.display = ''; delete e.dataset.demoHidden; }); return; }
  let node = (head.closest('[class*="data-open"]') || head).parentElement;
  while (node && node !== m) { let sib = node.nextElementSibling; while (sib) { hide(sib); sib = sib.nextElementSibling; } node = node.parentElement; }
}
redact(); new MutationObserver(redact).observe(document.body, { childList: true, subtree: true });
// --- overlay cursor: design spec in references/cursor.md (keep the two in step)
const CUR = { w: 18, h: 22, tipX: 2.6, tipY: 1.9, move: 0.7, dwell: 0.3 };   // CSS px; the tip is the hotspot; dwell before a click (s)
// move duration scales with distance (cursor.md): 0.4 s + 1 s per 1400 px, clamped 0.45-1.1 s (~0.7 s for 400 px)
const moveDur = (d) => Math.min(1.1, Math.max(0.45, 0.4 + d / 1400));
let cur = document.getElementById('__cur');
if (!cur) { cur = document.createElement('div'); cur.id = '__cur';
  cur.innerHTML = '<svg width="18" height="22" viewBox="0 0 18 22"><path d="M2.6 1.9c0-.8.9-1.2 1.5-.7l11.1 9.4c.6.5.3 1.5-.5 1.6l-4.5.4 2.6 5.8c.25.55 0 1.2-.55 1.45l-1.35.6c-.55.25-1.2 0-1.45-.55l-2.6-5.9-3.4 3.1c-.6.55-1.6.15-1.6-.7z" fill="#111318" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/></svg>';
  Object.assign(cur.style, { position: 'fixed', left: '640px', top: '330px', zIndex: 2147483647, pointerEvents: 'none', opacity: 0,
    marginLeft: -CUR.tipX + 'px', marginTop: -CUR.tipY + 'px', transformOrigin: `${CUR.tipX}px ${CUR.tipY}px`,
    filter: 'drop-shadow(0 2px 3px rgba(0,0,0,.28)) drop-shadow(0 0 1px rgba(0,0,0,.35))',
    transition: 'transform .12s ease-out' });
  document.body.appendChild(cur); }
// click: a soft pulse in the brand's primary colour at the tip and a short press of the cursor (no hard ring). The colour
// comes from __demoCfg.accent (demo_steps.mjs sets it from the brand kit); default: the neutral house primary.
const ACC = (window.__demoCfg || {}).accent || '#0F766E';
const ring = (x, y) => { const r = document.createElement('div');
  Object.assign(r.style, { position: 'fixed', left: (x - 5) + 'px', top: (y - 5) + 'px', width: '10px', height: '10px', borderRadius: '50%',
    background: `color-mix(in srgb, ${ACC} 18%, transparent)`, border: `2px solid color-mix(in srgb, ${ACC} 55%, transparent)`, zIndex: 2147483646, pointerEvents: 'none',
    transition: 'transform .45s cubic-bezier(.22,.61,.36,1), opacity .45s ease-out' });
  document.body.appendChild(r); requestAnimationFrame(() => { r.style.transform = 'scale(3.4)'; r.style.opacity = 0; });
  cur.style.transform = 'scale(.86)'; setTimeout(() => { cur.style.transform = 'scale(1)'; }, 140); setTimeout(() => r.remove(), 600); };
window.show = () => { cur.style.opacity = 1; };
window.hideCur = () => { cur.style.opacity = 0; };
window.placeCur = (x, y) => { cur.__x = x; cur.__y = y; cur.style.left = x + 'px'; cur.style.top = y + 'px'; };   // jump, no motion (off camera)
// glide: ease-in-out cubic along a slight arc (bulge 8% of the distance, at most 40 px), duration from moveDur
let glideId = 0;
const glide = (x, y, cb) => { const x0 = cur.__x ?? parseFloat(cur.style.left), y0 = cur.__y ?? parseFloat(cur.style.top);
  const dx = x - x0, dy = y - y0, d = Math.hypot(dx, dy), id = ++glideId;
  if (d < 2) { placeCur(x, y); cb && cb(0); return; }
  const T = moveDur(d) * 1000, A = Math.min(40, d * 0.08) * (dx >= 0 ? -1 : 1), nx = -dy / d, ny = dx / d, t0 = performance.now();
  const ease = (u) => u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
  const f = (now) => { if (id !== glideId) return; const u = Math.min(1, (now - t0) / T), e = ease(u), b = A * Math.sin(Math.PI * u);
    cur.__x = x0 + dx * e + nx * b; cur.__y = y0 + dy * e + ny * b; cur.style.left = cur.__x + 'px'; cur.style.top = cur.__y + 'px';
    if (u < 1) requestAnimationFrame(f); else { placeCur(x, y); cb && cb(T / 1000); } };
  requestAnimationFrame(f); return T / 1000; };
// --- shot log for the automatic camera (assemble_live.py "camera": "auto"): every move/click records, on the
// narration clock, the target's box and the box of the card around it, in viewport CSS px. record_headless.mjs saves it.
window.__shotLog = []; window.__t0 = null;
const card = (el) => { let c = el; for (let i = 0; i < 8 && c.parentElement; i++) { c = c.parentElement; const r = c.getBoundingClientRect();
  if (r.height > 80 && r.width > 200 && (getComputedStyle(c).borderRadius !== '0px' || /card|panel|menu|dialog/i.test(c.className + ' ' + (c.getAttribute('role') || '')))) return c; } return el; };
const logShot = (el, kind, dur, at, extra) => { if (window.__t0 === null) return; const box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(v => Math.round(v)); };
  const leafText = [...document.querySelectorAll('span,p,div,li,code')].filter(e => e.children.length === 0 && (e.textContent || '').trim().length > 2);
  const others = [...document.querySelectorAll('h1,h2,h3,h4,[role=tab],[role=menuitem],button,a,label'), ...leafText].filter(e => { const r = e.getBoundingClientRect();
    return r.width > 4 && r.height > 4 && r.width < 900 && r.height < 140 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth && e.id !== '__cur'; })
    .slice(0, 400).map(box);   // landmarks (incl. text lines) the camera must never cut in half (160 dropped a dense page's sidebar counts: an earlier final cut)
  // nav: a click that swaps the page under the camera (tab, menu item, link, row that opens a page) -> the camera resets
  const nav = kind === 'click' && !!el.closest('[role=tab],[role=menuitem],a,tr,[role=row]');
  // fs: the target's text size (CSS px; its largest text leaf): camera.py pushes when it would read under 2.6% of the frame
  const fsz = (() => { const ls = [el, ...el.querySelectorAll('*')].filter(e => e.childElementCount === 0 && (e.textContent || '').trim()).slice(0, 12);
    return Math.max(0, ...ls.map(e => parseFloat(getComputedStyle(e).fontSize) || 0)); })();
  window.__shotLog.push({ t: (performance.now() - window.__t0) / 1000, kind, nav, target: box(el), card: box(card(el)), others, fs: fsz,
    pt: at ? at.map(Math.round) : [Math.round(cur.__x ?? 0), Math.round(cur.__y ?? 0)], ...(dur ? { dur } : {}), label: (txt(el) || el.getAttribute('aria-label') || el.tagName).slice(0, 60), ...(extra || {}) }); };
// move(el, fx, fy, {as: 'owner'}): the word the narration uses for this target when it is not the target's own text
// ("a named owner" -> the owner's name); logged as `named`, so review.py does not count the move as unnamed idle motion
// eased scroll at ~750 px/s (0.35-1.4 s, ease-in-out): browser 'smooth' jumps 400+ px in ~0.3 s, which reads as a cut.
// Logged as a 'scroll' shot so review.py and the camera see it. scrollSmooth(main(), 300) or scrollSmooth(el, dy).
window.scrollSmooth = (box, dy, pps = 750) => { box = box || main(); if (!box || !dy) return 0; const T = Math.min(1400, Math.max(350, Math.abs(dy) / pps * 1000));
  const y0 = box.scrollTop, t0 = performance.now(), ease = (u) => u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
  if (window.__t0 !== null) window.__shotLog.push({ t: (performance.now() - window.__t0) / 1000, kind: 'scroll', dy: Math.round(dy), dur: T / 1000 });
  const f = (now) => { const u = Math.min(1, (now - t0) / T); box.scrollTop = y0 + dy * ease(u); if (u < 1) requestAnimationFrame(f); }; requestAnimationFrame(f);
  return T / 1000; };
// scroll margins: a target within 70 px of the scroller's bottom, or above its top, is scrolled to ~230 px (or 40% of the
// scroller) from its top first.
// Pass {scroll: false} to move()/click() to point at it where it is (V4: a scroll changed the scene's final frame).
// The top margin is measured from the scroller's own top (not the window's): a tab bar already sitting at the top of the
// scroller was scrolled DOWN 230 px and a half-cut line appeared above it (an earlier final pass).
const ensureVisible = (el, o = {}) => { const m = main(); if (!el || !m || o.scroll === false || !m.contains(el)) return 0; const r = el.getBoundingClientRect();   // bars outside main never scroll
  const mr = m === document.scrollingElement ? { top: 0, bottom: innerHeight } : m.getBoundingClientRect();
  if (r.top < mr.top + 4) return scrollSmooth(m, r.top - mr.top - 8);   // above: bring it just under the top edge (nothing half-cut above it)
  if (r.bottom > Math.min(innerHeight, mr.bottom) - 70) return scrollSmooth(m, r.top - mr.top - Math.min(230, (mr.bottom - mr.top) * 0.4)); return 0; };
// settle: wait until the element stops moving (smooth scroll, layout shift) before aiming at it. Reading the rect a fixed
// 350 ms after ensureVisible caught the scroll mid-way: a click on a tab pulsed ~65 px above it.
const settle = (el, cb, n = 0, last = '') => { const r = el.getBoundingClientRect(); const k = Math.round(r.left) + ',' + Math.round(r.top);
  if ((k === last && n > 1) || n > 40) return cb(r); setTimeout(() => settle(el, cb, n + 1, k), 50); };
// fx > 1 parks the tip just RIGHT of the element's box (1.05 -> 10 px past its right edge, whatever its width) so the
// arrow never covers the named text
// (critic: "the cursor sits on the named text", Cursor 3); fy > 1 likewise below it
const aim = (r, fx, fy) => [fx > 1 ? Math.min(innerWidth - 12, r.right + (fx - 1) * 200) : r.left + Math.min(r.width * fx, 240), r.top + Math.min(fy, 1) * r.height + (fy > 1 ? (fy - 1) * 24 : 0)];
const miss = (what) => { (window.__miss = window.__miss || []).push(what); };
// move(el, fx, fy, {scroll}) / click(el, {scroll, then, dwell}): the cursor glides (eased arc, distance-scaled), and a
// click waits CUR.dwell s on the target before pressing (the viewer sees where it will click). `then` runs right after
// the real click (V1: a scroll scheduled on the clock ran before the click landed and the tab switch reset it).
// tc: the narration time the step was CUED (its word), logged with every move/click: the shot's own t lands 0.3-2 s later
// (scroll, settle, travel, dwell), and camera.py leads the cue, not the arrival (an earlier take: pushes started 0.4-0.9 s after their word)
const nowT = () => window.__t0 === null ? null : +((performance.now() - window.__t0) / 1000).toFixed(3);
window.move = (el, fx = 0.5, fy = 0.5, o = {}) => { if (!el) { miss('move: no target'); return; } const tc = o.tc ?? nowT(), sd = ensureVisible(el, o);
  setTimeout(() => settle(el, r => { const [x, y] = aim(r, fx, fy); logShot(el, 'move', glideLen(x, y), [x, y], { tc, ...(o.as ? { named: o.as } : {}) }); glide(x, y); }), 120 + sd * 1000); };
// a demo never signs in and never fills a secret: such a target stops the take (record_headless exits 4)
const refuse = (what) => { window.__refused = what; miss('REFUSED ' + what); };
const SIGNIN = /^((sign|log)[ -]?(in|on|up)( (with|to|now|using)\b.*)?|continue with (google|apple|microsoft|github|sso|saml|okta|e-?mail)\b.*)$/i;
const secretField = (e) => e.type === 'password' || /passw|passcode|passphrase|one-time-code|\botp\b|^cc-|\bcc-(number|csc)/i.test([e.autocomplete, e.name, e.id].join(' '));
window.click = (el, o = {}) => { if (!el) { miss('click: no target'); return; } const lab = txt(el) || el.value || el.getAttribute('aria-label') || '';
  if (SIGNIN.test(lab)) { refuse(`click on "${lab.slice(0, 40)}": the user signs in, never the demo`); return; } const tc = o.tc ?? nowT(), sd = ensureVisible(el, o);
  setTimeout(() => settle(el, r => {
  const pt = r2 => [r2.left + Math.min(40, r2.width / 2), r2.top + r2.height / 2]; let [x, y] = pt(r);
  const tr = glideLen(x, y); glide(x, y, () => setTimeout(() => { const [x2, y2] = pt(el.getBoundingClientRect());           // re-aim if it moved while the cursor travelled
    const go = () => { ring(x2, y2); el.click(); logShot(el, 'click', undefined, undefined, { dwell: o.dwell ?? CUR.dwell, travel: tr, tc }); setTimeout(() => logShot(el, 'after'), 700); if (o.then) setTimeout(o.then, 60); };
    if (Math.hypot(x2 - x, y2 - y) > 4) glide(x2, y2, () => setTimeout(go, 150)); else go(); }, (o.dwell ?? CUR.dwell) * 1000)); }), 120 + sd * 1000); };
const glideLen = (x, y) => { const x0 = cur.__x ?? parseFloat(cur.style.left), y0 = cur.__y ?? parseFloat(cur.style.top); return moveDur(Math.hypot(x - x0, y - y0)); };
// generic finders (any app; exact visible label first, then prefix)
const vis = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
window.main = main;
// btn: a button, link, tab, radio or label; falls back to any leaf with the exact text (segmented toggles like Fields/JSON
// are often not <button>)
window.btn = (n) => { const b = [...document.querySelectorAll('button,a,[role=tab],[role=radio],label')].filter(vis);
  return b.find(x => txt(x) === n) || b.find(x => txt(x).startsWith(n)) || [...document.querySelectorAll('*')].filter(e => vis(e) && txt(e) === n && e.children.length === 0).pop(); };
window.roleTab = (n) => [...document.querySelectorAll('[role=tab]')].filter(vis).find(x => txt(x).startsWith(n));   // any [role=tab], any height
window.leaf = (n, sel = '*') => [...(main() || document).querySelectorAll(sel)].filter(e => vis(e) && txt(e) === n && e.children.length < 2)[0];   // exact label
window.row = (n) => { const t = leaf(n); return t && (t.closest('tr,a,[role=row]') || t); };   // the clickable row whose title is n
window.node = (n) => { const ns = [...document.querySelectorAll('.react-flow__node')].filter(vis); return ns.find(x => txt(x).startsWith(n + 'Live')) || ns.find(x => txt(x).startsWith(n)); };   // graph node
window.jsonKey = (k) => [...(main() || document).querySelectorAll('*')].filter(e => vis(e) && e.children.length <= 4 && txt(e).includes('"' + k + '"'))
  .sort((p, q) => p.getBoundingClientRect().width * p.getBoundingClientRect().height - q.getBoundingClientRect().width * q.getBoundingClientRect().height)[0];   // a key in a JSON view
window.acc = (name) => { const h = [...document.querySelectorAll('h3')].find(x => txt(x) === name || txt(x).startsWith(name)); return h && (h.querySelector('button') || h); };
window.tab = (name) => [...document.querySelectorAll('button')].find(b => txt(b).startsWith(name) && b.getBoundingClientRect().top < 220);
window.fileRow = (name) => [...document.querySelectorAll('button, a, div, span')].filter(e => txt(e) === name && e.children.length < 3).pop();
window.menuItem = (name) => [...document.querySelectorAll('[role="menuitem"], [role="menu"] *')].find(e => txt(e) === name);
window.moveRow = (section, i) => { const h = acc(section); if (!h) return; const item = h.closest('[class*="data-open:bg-card"]') || h.parentElement.parentElement;
  const rows = [...item.querySelectorAll('li, [role="listitem"], p, div')].filter(e => e.children.length <= 2 && txt(e).length > 2 && txt(e).length < 90 && e.getBoundingClientRect().top > h.getBoundingClientRect().bottom - 2);
  const uniq = rows.filter((e, k) => !rows.some((o, j) => j !== k && e.contains(o))); const el = uniq[Math.min(i, uniq.length - 1)]; move(el, 0.55, 0.6); };
// --- helpers every take needed (V1 F3: they lived only in one project, so MISSED never fired elsewhere)
const wait = (ms) => new Promise(r => setTimeout(r, ms));
window.until = async (fn, ms = 3000) => { const t0 = performance.now(); let v; while (!(v = fn()) && performance.now() - t0 < ms) await wait(80); return v; };
// type like a person through React's native value setter (el: the input, or a getter polled up to 2 s). Logged as 'type'.
window.typeInto = async (get, text, ms = 60) => { const inp = typeof get === 'function' ? await until(get, 2000) : get;
  if (!inp) { miss('type: no field for "' + text + '"'); return; }
  if (!(inp instanceof HTMLInputElement || inp instanceof HTMLTextAreaElement)) { miss('type: the target is not a text field'); return; }
  if (secretField(inp)) { refuse('type into a password, one-time code or card field'); return; } inp.focus();
  if (window.__t0 !== null) window.__shotLog.push({ t: (performance.now() - window.__t0) / 1000, kind: 'type', text, dur: text.length * ms / 1000 });
  const proto = inp instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  const set = Object.getOwnPropertyDescriptor(proto, 'value').set;
  for (let k = 1; k <= text.length; k++) { set.call(inp, text.slice(0, k)); inp.dispatchEvent(new Event('input', { bubbles: true })); await wait(ms); } };
// wait-until-ready steps: anything that appears after a search, a tab load or an iframe paint is clicked / pointed at with
// these, never with click()/move() on a fixed clock (earlier takes: the list filtered 1.5-4 s after typing, the row click
// MISSED). They poll up to o.wait ms (default 6000), log MISSED if it never appears, and the take log says so.
window.clickWhen = async (get, o = {}) => { const tc = nowT(), el = await until(get, o.wait ?? 6000); if (!el) { miss('click ' + (o.name || 'target')); return; } click(el, { ...o, tc }); };
window.moveWhen = async (get, fx = 0.5, fy = 0.5, o = {}) => { const tc = nowT(), el = await until(get, o.wait ?? 6000); if (!el) { miss('move ' + (o.name || 'target')); return; } move(el, fx, fy, { ...o, tc }); };
window.navItem = (n) => [...document.querySelectorAll('a,button')].filter(e => e.offsetParent && e.getBoundingClientRect().left < 300).find(e => txt(e) === n);
window.has = (t) => [...(main() || document).querySelectorAll('*')].filter(e => vis(e) && txt(e).includes(t) && e.id !== '__cur').sort((a, b) => txt(a).length - txt(b).length)[0];
window.pressKey = (key) => { const a = document.activeElement || document.body; a.dispatchEvent(new KeyboardEvent('keydown', { key, code: key, bubbles: true })); };
// scrollIntoTop(el, pad): bring el's top to `pad` px under the scroller's top edge. A section scrolled to "about here"
// leaves the line above it half-visible at the edge, which reads as a crop (a final critic note: a half-cut owner line)
window.scrollIntoTop = (el, pad = 8, box) => { box = box || main(); if (!el || !box) { miss('scrollIntoTop'); return 0; }
  return scrollSmooth(box, el.getBoundingClientRect().top - box.getBoundingClientRect().top - pad); };
window.scrollToText = (t, off = 100, sel = '*') => { const m = main(); const e = leaf(t, sel) || has(t); if (!m || !e) { miss('scrollToText ' + t); return; }
  scrollSmooth(m, e.getBoundingClientRect().top - m.getBoundingClientRect().top - off); };
// select visible text (a name to carry to the next app when the page has no copy / Open-in action); the selection
// highlight is the on-screen proof; pair it with a "\u2318C" chip in the EDL (story-demo.md, hand-off)
window.selectText = (el) => { if (!el) { miss('selectText'); return; } const r = document.createRange(); r.selectNodeContents(el); const s = getSelection(); s.removeAllRanges(); s.addRange(r); };
// settled(): resolves when no skeleton/spinner is visible and no resource has finished loading for `quiet` ms (or after max)
const SKEL = '[class*=skeleton i],[class*=shimmer i],[aria-busy=true],[class*=spinner i],[class*=loading i],[data-loading=true]';
window.__lastNet = performance.now();
try { new PerformanceObserver((l) => { window.__lastNet = performance.now(); }).observe({ type: 'resource', buffered: false }); } catch (e) { }
window.settled = async (max = 5000, quiet = 700) => { const t0 = performance.now();
  while (performance.now() - t0 < max) { const sk = [...document.querySelectorAll(SKEL)].filter(vis).filter(e => e.id !== '__cur');
    if (!sk.length && performance.now() - window.__lastNet > quiet) return true; await wait(150); }
  return false; };
// --- the step runner: a step from the checked step file (demo_steps.mjs) -> one of these fixed actions on one fixed finder
const FIND = { acc: q => acc(q.text), tab: q => tab(q.text), btn: q => btn(q.text), roleTab: q => roleTab(q.text), leaf: q => leaf(q.text, q.css || '*'),
  text: q => leaf(q.text, q.css || '*') || has(q.text), has: q => has(q.text), row: q => row(q.text), node: q => node(q.text), jsonKey: q => jsonKey(q.text),
  fileRow: q => fileRow(q.text), menuItem: q => menuItem(q.text), navItem: q => navItem(q.text), main: () => main(),
  css: q => { const es = [...document.querySelectorAll(q.css)].filter(vis); if (!q.text) return es[q.nth || 0];
    const ex = es.filter(e => txt(e) === q.text); return (ex.length ? ex : es.filter(e => txt(e).startsWith(q.text)))[q.nth || 0]; } };
const nameOf = (q) => q.find + " '" + (q.text || q.css || '') + "'";
const get = (s) => () => FIND[s.target.find](s.target);
const late = (s) => until(get(s), (s.wait ?? 6) * 1000);
const DO = { show: () => show(), hide: () => hideCur(), place: s => placeCur(s.x, s.y),
  move: s => moveWhen(get(s), s.fx, s.fy, { wait: (s.wait ?? 6) * 1000, scroll: s.scroll, as: s.as, name: nameOf(s.target) }),
  moveRow: s => moveRow(s.section, s.row),
  click: s => clickWhen(get(s), { wait: (s.wait ?? 6) * 1000, scroll: s.scroll, dwell: s.dwell, name: nameOf(s.target), then: s.then ? () => runAll(s.then) : undefined }),
  type: s => { const f = get(s); return late(s).then(() => typeInto(f, s.text, s.every)); },
  key: s => pressKey(s.key), scroll: s => { const box = s.target && get(s)(); if (s.target && !box) miss('scroll ' + nameOf(s.target)); else scrollSmooth(box, s.by, s.speed); },
  scrollTo: s => late(s).then(el => el ? void scrollIntoTop(el, s.pad) : miss('scrollTo ' + nameOf(s.target))),
  select: s => late(s).then(el => el ? selectText(el) : miss('select ' + nameOf(s.target))),
  open: s => { location.hash = s.hash; }, settled: s => settled((s.max ?? 5) * 1000), wait: s => wait(s.secs * 1000) };
window.__run = async (s) => { try { await DO[s.do](s); } catch (e) { miss(s.do + ': ' + e.message); } };
const runAll = async (list) => { for (const s of list) await window.__run(s); };
window.__load = (steps) => { window.__steps = steps; window.__choreo = steps.map(s => [s.ms, () => window.__run(s)]); return steps.length; };
if ((window.__demoCfg || {}).fakeCopy) try { Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async () => { }, write: async () => { } } }); } catch (e) { }   // headless Chrome refuses clipboard writes and the page would show an error
// steps inside an embedded page start on the top page's narration clock (n = its time now, ms); past ones run at once
window.__armFrame = (n) => { window.__t0 = performance.now() - n; window.__choreo.forEach(([ms, fn]) => setTimeout(fn, Math.max(0, ms - n))); return 'frame armed at narration ' + (n / 1000).toFixed(2) + ' s'; };
// --- run: a 150 ms magenta flash marks t = -0.5 s for trimming, then steps fire on the narration clock
window.__go = (D = 50000) => {
  // start late: Chrome's "started debugging" bar and the agent glow clear ~25 s after the last tool call
  // pre-roll warm-up (trimmed away, before the flash): open each tab in __demoCfg.prewarm once so it renders instantly on
  // cue, then return to __demoCfg.home (default 'Overview') at the top. Without it one demo narrated 3 s of a
  // loading skeleton on the Source tab. Waits for each tab to exist (an earlier warm-up fired while the page still showed
  // "Loading profile" and silently did nothing); window.__prewarm reports what happened, and record_headless prints it.
  // Needs D >= ~9000 so a slow page still finishes before the flash.
  // Each warm step waits for settled() (no skeleton, network quiet) instead of a fixed 2.5 s; the page must be settled
  // again before the flash, or __prewarm says NOT SETTLED. Names resolve as tab() || roleTab() || btn().
  const cfg = window.__demoCfg || {}; const warm = cfg.prewarm || []; window.__prewarm = warm.length ? 'pending' : 'none';
  const find = (n) => tab(n) || roleTab(n) || btn(n);
  (async () => { const t0 = performance.now(); const done = [];
    for (const n of warm) {
      let b = null; while (!(b = find(n)) && performance.now() - t0 < D - 3000) await wait(200);
      if (!b || SIGNIN.test(txt(b))) break; b.click(); done.push(n); await wait(400); await settled(Math.min(5000, Math.max(800, D - 2500 - (performance.now() - t0))));
    }
    if (warm.length) { find(cfg.home || 'Overview')?.click(); await wait(300); main()?.scrollTo(0, 0); }
    const ok = await settled(Math.max(300, D - 900 - (performance.now() - t0)));
    const late = performance.now() - t0 > D - 900;
    window.__prewarm = (warm.length ? (done.length === warm.length ? 'ok: ' : 'MISSED: ') + done.join(',') : 'none') + (ok ? '; settled' : '; NOT SETTLED (skeleton or loading at the flash)') + (late ? ' (LATE: finished after the flash)' : '');
  })();
  setTimeout(() => { const f = document.createElement('div'); Object.assign(f.style, { position: 'fixed', inset: 0, background: '#FF00FF', zIndex: 2147483647 }); document.body.appendChild(f); setTimeout(() => f.remove(), 150); }, D - 500);
  setTimeout(() => { window.__t0 = performance.now(); }, D);
  window.__choreo.forEach(([ms, fn]) => setTimeout(() => { try { fn(); } catch (e) { console.log('[choreo]', e); } }, D + ms));
  return 'scheduled: flash at +' + (D - 500) / 1000 + ' s, ' + window.__choreo.length + ' steps'; };
})();
