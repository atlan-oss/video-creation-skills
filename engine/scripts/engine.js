// Deterministic stage engine v2. window.setup(timeline) then window.render(t) draws the frame at t seconds (pure function of t).
// Full reference: references/engine.md. Summary:
//   Refs   "b1_2" line start · "b1_2@word" first word starting with "word" · "b1_2@word#2" its 2nd occurrence · "b3" beat start
//          "hook" = already on screen at frame 0 · "2.5" = absolute seconds · "end" = video end. data-d / data-<x>d offsets.
//   Scenes section.scene[data-beats="b1,b2"][data-tr="fade|push|wipe|rise|zoom|iris|dots|cut"]; the first scene is on screen at frame 0.
//   Elements data-at (+data-fx up|down|left|right|pop|spring|fade|blur|wipe|iris|slam|type, data-dur) · data-until · data-on (--on)
//          data-dim · data-grow (bar) · data-fill (--p only) · data-count · data-draw (SVG stroke draw-on) · data-flow (moving dashes)
//          data-kt="b1_0" kinetic type (each word enters on its spoken word) · data-cam='[[ref,scale,fx,fy],...]' camera keys
//          data-pulse (hotspot ring, --pulse 0..1 loop) · data-fit="lines" shrink-to-fit · video[data-sync=ref] plays in sync.
//   Format html[data-fmt] from ?fmt= (16x9, 9x16, 1x1, 4x5). Captions #cap: html[data-caps] box|stroke|plain|pop|none.
(function () {
  let TL = null, L = {}, B = {}, CH = {}, VIDS = [], OUTRO_BEATS = new Set();
  const Q = s => [...document.querySelectorAll(s)];
  const clamp = x => Math.max(0, Math.min(1, x));
  const expo = x => x >= 1 ? 1 : x <= 0 ? 0 : 1 - Math.pow(2, -10 * x);          // expo-out, the "focused" UI feel
  const cubic = x => 1 - Math.pow(1 - clamp(x), 3);
  const spring = x => x <= 0 ? 0 : x >= 1.6 ? 1 : 1 - Math.exp(-6 * x) * Math.cos(9 * x);
  // brand motion curves (references/brand-motion.md, the plugin's default motion language): Enter arrives in motion and
  // decelerates to rest, Exit gathers briefly then accelerates out, Shift (anything already on screen) eases both ends: no hard
  // start or stop. bez() solves cubic-bezier(x1,y1,x2,y2) for y at time x. html[data-ease="legacy"] restores the earlier
  // curves (expo entrances and scene changes, cubic-out exits and camera) to re-render a video shipped before 2026-11-03.
  const bez = (x1, y1, x2, y2) => { const B = (a, b, u) => 3 * a * u * (1 - u) * (1 - u) + 3 * b * u * u * (1 - u) + u * u * u;
    return x => { x = clamp(x); if (x <= 0 || x >= 1) return x; let lo = 0, hi = 1, u = x;
      for (let i = 0; i < 30; i++) { const v = B(x1, x2, u); if (Math.abs(v - x) < 1e-6) break; if (v < x) lo = u; else hi = u; u = (lo + hi) / 2; }
      return B(y1, y2, u); }; };
  const BR_ENTER = bez(0.33, 1, 0.68, 1), BR_EXIT = bez(0.32, 0, 0.67, 0), BR_SHIFT = bez(0.33, 0, 0.67, 1);
  const legacyEase = () => document.documentElement.dataset.ease === 'legacy';
  const enterE = x => legacyEase() ? expo(x) : BR_ENTER(x);
  const shiftE = x => BR_SHIFT(x);
  const norm = s => (s || '').toLowerCase().replace(/[^a-z0-9$.%]/g, '');
  const H = document.documentElement, P = new URLSearchParams(location.search);
  const FMT = P.get('fmt') || H.dataset.fmt || '16x9'; H.dataset.fmt = FMT; window.FMT = FMT;
  if (P.get('seed')) H.dataset.seed = P.get('seed');
  const SIZE = { '16x9': [1920, 1080], '9x16': [1080, 1920], '1x1': [1080, 1080], '4x5': [1080, 1350] }[FMT] || [1920, 1080];
  // safe boxes [left, top, right, bottom] in px, from references/video.md (9:16 content ends above the caption band)
  const SAFE = { '16x9': [80, 80, 1840, 1000], '9x16': [80, 285, 1000, 1520], '1x1': [60, 60, 1020, 1020], '4x5': [60, 80, 1020, 1270] }[FMT];
  window.SAFE = SAFE;

  // music refs (voice-free / music-timed builds, timeline.json "music" from <dir>/music.json; scripts/beatmap.py is the Python
  // twin): "bar:5" start of bar 5 (1-based, fractions allowed: "bar:4.5" = half way into bar 4), "beat:9" beat 9 (1-based),
  // "sec:drop" start of the section named drop, "sec:drop$" its end. Usable wherever a word ref is (data-at, data-cam keys...)
  function musicRef(r) {
    const M = TL.music; if (!M) throw new Error('bad ref ' + r + ': no beat map (music.json) in this timeline');
    const spb = 60 / M.bpm, bpb = M.beats_per_bar || 4, [k, v] = r.split(':');
    if (k === 'bar') return M.offset + (parseFloat(v) - 1) * bpb * spb;
    if (k === 'beat') return M.offset + (parseFloat(v) - 1) * spb;
    const end = v.endsWith('$'), sx = (M.sections || []).find(x => x.name === v.replace(/\$$/, ''));
    if (!sx) throw new Error('bad ref ' + r + ': no section ' + v + ' (have: ' + (M.sections || []).map(x => x.name).join(', ') + ')');
    return end ? sx.end : sx.start;
  }
  function ref(r, d) {
    r = String(r).trim(); let s;
    if (r === 'hook') s = -1;
    else if (r === 'end') s = TL.total;
    else if (/^-?\d+(\.\d+)?$/.test(r)) s = parseFloat(r);
    else if (/^(bar|beat|sec):/.test(r)) s = musicRef(r);
    else {
      const [id, w0] = r.split('@'); const l = L[id];
      // voice-free timeline (no lines): "b2_0" (a card's line ref) means the start of beat b2
      const vb = !l && !w0 && TL.voice === false && /_\d+$/.test(id) ? B[id.replace(/_\d+$/, '')] : null;
      if (vb) s = vb.start;
      else if (!l) { if (B[id] && !w0) s = B[id].start; else throw new Error('bad ref ' + r); }
      else {
        s = l.start;
        if (w0) {
          const [w, nth] = w0.split('#'); const hits = l.words.filter(x => norm(x.w).startsWith(norm(w)));
          const k = hits[(parseInt(nth || 1)) - 1]; if (!k) throw new Error('no word ' + r); s = k.s;
        }
      }
    }
    return s + parseFloat(d || 0);
  }
  // word-triggered visuals LEAD the voice (design pass, critic Pacing): an element on a spoken word settles as the word is
  // spoken, not after it. Lead per attribute (s): entrance = its duration, count / grow / fill 0.8, draw 0.6, on 0.3.
  // html or element data-lead="0" restores on-the-word timing.
  const LEADS = { at: null, count: 0.8, grow: 0.8, fill: 0.8, draw: 0.6, on: 0.3 };
  function leadOf(el, a) { const r = el.dataset[a] || ''; if (!/@/.test(r) || (el.dataset.lead || H.dataset.lead) === '0') return 0;
    if (a === 'at') { const k = el.dataset.fx || 'up'; return Math.min(0.45, parseFloat(el.dataset.dur || (k === 'slam' ? 0.3 : 0.45))); }
    return LEADS[a] || 0; }
  // data-cascade (brand stagger): el._cas is this child's offset in its parent's cascade, added to its entrance time
  const at = (el, a, d) => at0(el, a, d) + (a === 'at' && el._cas ? el._cas : 0);
  const at0 = (el, a, d) => (a === 'at' && el._lead !== undefined) ? el._lead : (el._tc && el._tc[a] !== undefined) ? el._tc[a] : ref(el.dataset[a], el.dataset[d || 'd']) - leadOf(el, a);
  // caption-block lead (critic): the caption shows a whole block at once, so a visual named anywhere in the block
  // must be settled when the BLOCK appears, not when the voice reaches the word; never earlier than its scene's entrance
  function blockLead() {
    Q('[data-at],[data-count],[data-grow],[data-fill],[data-on],[data-draw]').forEach(el => { el._tc = {};
      ['at', 'count', 'grow', 'fill', 'on', 'draw'].forEach(a => { const r = el.dataset[a]; if (!r || !/@/.test(r) || (el.dataset.lead || H.dataset.lead) === '0') return;
        const id = r.split('@')[0], l = L[id], ch = CH[id]; if (!l || !ch || !ch.length) return;
        const t = ref(r, el.dataset[{ at: 'd', count: 'cd', grow: 'gd', fill: 'fd', on: 'od', draw: 'wd' }[a]]); let blk = ch[0].s;
        ch.forEach(c => { if (c.s <= t + 0.05) blk = c.s; });
        const scn = el.closest('.scene'), s0 = scn ? sceneSpan(scn)[0] - 0.3 : 0;
        el._tc[a] = Math.max(s0, Math.min(t - leadOf(el, a), blk - 0.05 - leadOf(el, a))); }); });
  }
  const scenes = () => Q('.scene');
  function sceneSpan(el) { const ids = el.dataset.beats.split(','); return [B[ids[0]].start, B[ids[ids.length - 1]].end, ids]; }

  // kinetic type: wrap each word (keeping inline markup like <em>) and time it to the matching spoken word
  function splitWords(el) {
    const walk = n => { [...n.childNodes].forEach(c => {
      if (c.nodeType === 3) { const parts = c.textContent.split(/(\s+)/); const f = document.createDocumentFragment();
        parts.forEach(p => { if (!p) return; if (/^\s+$/.test(p)) f.appendChild(document.createTextNode(p)); else { const s = document.createElement('span'); s.className = 'ktw'; s.textContent = p; f.appendChild(s); } });
        c.replaceWith(f); }
      else if (c.nodeType === 1 && !c.classList.contains('ktw')) walk(c); }); };
    walk(el);
    const ws = [...el.querySelectorAll('.ktw')], line = L[el.dataset.kt.split('@')[0]];
    // no spoken line (a music-timed or voice-free build): the words ink in from the ref, one per data-kt-step (seconds, or
    // beats with a "b" suffix: "0.5b" = an eighth note at the beat map's tempo); default 0.22 s a word (study: 0.14-0.33)
    if (!line) {
      const T0 = ref(el.dataset.kt, el.dataset.ktd), st = String(el.dataset.ktStep || '0.22');
      const step = /b$/.test(st) ? parseFloat(st) * 60 / ((TL.music || {}).bpm || 120) : parseFloat(st);
      ws.forEach((w, i) => { w.dataset.t = (T0 + i * step).toFixed(3); w.dataset.spoken = (T0 + i * step + 0.4).toFixed(3); });
      return;
    }
    // words LEAD the voice (design-pass rule: kinetic type completes before speech reaches it): word i enters at
    // T0 - 0.3 + pace * (spoken_i - T0), pace 0.55 (data-kt-pace), so the headline is complete by ~55% of its line
    const T0 = ref(el.dataset.kt, el.dataset.ktd), pace = parseFloat(el.dataset.ktPace || 0.55), lead = T0 - 0.3;
    let j = 0, last = lead - 0.06;
    ws.forEach(w => {
      let hit = -1; for (let k = j; k < line.words.length; k++) { const a = norm(line.words[k].w), b = norm(w.textContent); if (a && b && (a.startsWith(b) || b.startsWith(a))) { hit = k; break; } }
      if (hit >= 0) { last = Math.max(last + 0.06, lead + pace * (line.words[hit].s - T0)); j = hit + 1; } else last += parseFloat(el.dataset.stagger || 0.1);
      w.dataset.t = last.toFixed(3); w.dataset.spoken = hit >= 0 ? line.words[hit].s : last + 0.4;
    });
  }
  // shrink-to-fit: data-fit="2" means at most 2 lines inside the element's width; data-fit-min floor in px
  // data-fit-grow="220" first GROWS the type up to that size while it still fits (shorts: headlines fill the safe width)
  function fit(el) {
    const max = parseInt(el.dataset.fit || 2), min = parseFloat(el.dataset.fitMin || 28);
    let fs = parseFloat(getComputedStyle(el).fontSize); const lh = () => parseFloat(getComputedStyle(el).lineHeight) || fs * 1.1;
    // inside a card, the whole block must also fit the card's padding box (an early review: a 3-line grown title pushed the kicker
    // up into the logo band)
    const card = el.closest('.vcard'), roomy = () => !card || card.scrollHeight <= card.clientHeight + 2;
    const ok = () => Math.round(el.scrollHeight / lh()) <= max && el.scrollWidth <= el.clientWidth + 1 && roomy();
    const grow = parseFloat(el.dataset.fitGrow || 0);
    if (grow) { for (let i = 0; i < 80 && fs + 4 <= grow; i++) { el.style.fontSize = (fs + 4) + 'px'; if (!ok()) { el.style.fontSize = fs + 'px'; break; } fs += 4; } }
    for (let i = 0; i < 80 && fs > min; i++) {
      const lines = Math.round(el.scrollHeight / lh()); const wide = el.scrollWidth > el.clientWidth + 1;
      if (lines <= max && !wide && roomy()) break; fs -= 2; el.style.fontSize = fs + 'px';
    }
  }
  window.fitText = () => Q('[data-fit]').forEach(fit);
  // captions: chunk a line's caption words into blocks (box/stroke) or pops (2-5 words), timed by the spoken words
  const CAPMAX = { box: { '16x9': 42, '9x16': 26, '1x1': 30, '4x5': 30 }, stroke: { '16x9': 42, '9x16': 26, '1x1': 30, '4x5': 30 }, pop: { '16x9': 24, '9x16': 18, '1x1': 18, '4x5': 18 } };
  function chunkLine(l, mode) {
    const w = l.capw, maxC = (CAPMAX[mode] || CAPMAX.box)[FMT] || 42, maxW = mode === 'pop' ? 4 : 99, minW = mode === 'pop' ? 2 : 1;
    const out = []; let cur = [];
    const len = ix => ix.map(j => w[j]).join(' ').length;
    w.forEach((x, i) => {
      // pops: a 1-word pop may run up to 8 characters long rather than stand alone (the G5 limit is 26)
      if (cur.length && (len(cur) + 1 + x.length > maxC + (mode === 'pop' && cur.length === 1 ? 8 : 0) || cur.length >= maxW)) { out.push(cur); cur = []; }
      cur.push(i);
      if (/[.,;:!?]$/.test(x) && cur.length >= minW && (mode === 'pop' || len(cur) > maxC * 0.4) && i < w.length - 1) { out.push(cur); cur = []; }
    });
    if (cur.length) { const pv = out[out.length - 1];
      if (mode === 'pop' && cur.length === 1 && pv && len(pv) + 1 + w[cur[0]].length <= maxC + 4) pv.push(...cur);
      else if (mode === 'pop' && cur.length === 1 && pv && pv.length >= 3) { cur.unshift(pv.pop()); out.push(cur); }   // no lone-word pop: 2 + 2
      else { if (mode !== 'pop' && cur.length === 1) for (let q = 0; q < 2 && pv && pv.length > 3; q++) cur.unshift(pv.pop()); out.push(cur); } }   // no one-word last caption: borrow up to two words from the line before
    // never end a pop or block on a dangling function word ("The fix isn't a" / "bigger model."): move it to the next one
    const STOP = /^(a|an|the|of|to|in|on|at|with|and|or|for|by|its|it's|is|isn't|from|your|our|their)$/i;
    for (let k = 0; k < out.length - 1; k++) { const c = out[k], n = out[k + 1];
      if (c.length >= (mode === 'pop' ? 3 : 2) && STOP.test(w[c[c.length - 1]].replace(/[^\w']/g, '')) && (mode !== 'pop' || n.length < 4) && len([c[c.length - 1], ...n]) <= maxC + (mode === 'pop' ? 4 : 0)) n.unshift(c.pop()); }
    const ts = ix => l.words[Math.min(l.words.length - 1, l.capmap[ix[0]])].s;
    let ch = out.map(ix => ({ ix, s: ts(ix) }));
    if (mode !== 'pop') { // blocks need >= 1.2 s on screen and stay ONE line (<= maxC): first hold a short block longer
      // by delaying the next one (<= 0.5 s, if that one keeps 1.2 s), else merge with a neighbour only when the result fits
      const endT = l.start + l.dur + 0.3, J = ix => len(ix);   // (as assemble_live.place; review.py G5 mirrors this)
      for (let guard = 0; guard < 40 && ch.length > 1; guard++) {
        const d = ch.map((c, k) => (k < ch.length - 1 ? ch[k + 1].s : endT) - c.s); const k = d.findIndex(x => x < 1.2 - 1e-3); if (k < 0) break;
        if (k < ch.length - 1) { const need = 1.2 - d[k] + 0.001, nxEnd = k + 2 < ch.length ? ch[k + 2].s : endT;
          if (need <= 0.5 && nxEnd - (ch[k + 1].s + need) >= 1.2) { ch[k + 1].s += need; continue; } }
        else if (k > 0) { const need = 1.2 - d[k] + 0.001;   // a short LAST block starts a little early instead (<= 0.35 s)
          if (need <= 0.35 && d[k - 1] - need >= 1.2) { ch[k].s -= need; continue; } }
        const m = k === ch.length - 1 ? k - 1 : k;
        if (J(ch[m].ix.concat(ch[m + 1].ix)) <= maxC) { ch.splice(m, 2, { ix: ch[m].ix.concat(ch[m + 1].ix), s: ch[m].s }); continue; }
        if (k > 0 && m === k && J(ch[k - 1].ix.concat(ch[k].ix)) <= maxC) { ch.splice(k - 1, 2, { ix: ch[k - 1].ix.concat(ch[k].ix), s: ch[k - 1].s }); continue; }
        break;   // fast speech: a short one-line block beats a two-line one; G5 reports it
      }
    }
    return ch;
  }
  function emphSet(l) {
    const set = new Set(); const bt = (window.BEATS || {}).beats || [];
    const li = parseInt(l.id.split('_').pop()); const bl = ((bt.find(b => b.id === l.beat) || { lines: [] }).lines[li]) || {};
    (bl.emph || []).forEach(e => set.add(norm(e)));
    return x => /\d/.test(x) || set.has(norm(x));
  }

  // ---- icons: <i class="ic" data-i="db"></i> becomes a brand line icon (24-unit grid, stroke = currentColor). Self-drawn.
  const ICONS = {
    db: '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8"/><path d="M4.5 5.5v13c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-13"/><path d="M4.5 12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8"/>',
    table: '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M3 9.5h18M3 15h18M9.5 9.5V20"/>',
    agent: '<rect x="4" y="7" width="16" height="12" rx="3.5"/><path d="M12 3.5V7M8.5 3.5h7"/><circle cx="9" cy="13" r="1.4" fill="currentColor"/><circle cx="15" cy="13" r="1.4" fill="currentColor"/><path d="M1.8 12v3M22.2 12v3"/>',
    check: '<circle cx="12" cy="12" r="9"/><path d="m7.8 12.3 2.9 2.9 5.6-6"/>',
    cert: '<path d="M12 2.8 19.5 6v5.5c0 4.6-3.2 8.3-7.5 9.7-4.3-1.4-7.5-5.1-7.5-9.7V6z"/><path d="m8.6 12 2.4 2.4 4.4-4.6"/>',
    chart: '<path d="M4 20h16"/><rect x="5.5" y="11" width="3" height="7" rx=".8"/><rect x="10.5" y="6" width="3" height="12" rx=".8"/><rect x="15.5" y="13.5" width="3" height="4.5" rx=".8"/>',
    question: '<circle cx="12" cy="12" r="9"/><path d="M9.6 9.4a2.5 2.5 0 1 1 3.4 2.3c-.7.3-1 .9-1 1.6v.6"/><circle cx="12" cy="17" r=".9" fill="currentColor"/>',
    graph: '<circle cx="6" cy="7" r="2.6"/><circle cx="18" cy="6" r="2.6"/><circle cx="12" cy="18" r="2.6"/><path d="M8.5 7.2 15.4 6.2M7.3 9.3l3.5 6.4M16.8 8.3l-3.6 7.4"/>',
    user: '<circle cx="12" cy="8.5" r="3.8"/><path d="M4.5 20.5c.8-4 3.8-6.2 7.5-6.2s6.7 2.2 7.5 6.2"/>',
    team: '<circle cx="9" cy="9" r="3.2"/><circle cx="17" cy="10" r="2.6"/><path d="M3 20c.6-3.4 3-5.3 6-5.3s5.4 1.9 6 5.3M15.5 14.6c2.6-.3 4.8 1.3 5.5 4.6"/>',
    doc: '<path d="M6 3h8l4.5 4.5V21H6z"/><path d="M14 3v4.5h4.5M9 12h6M9 15.5h6"/>',
    search: '<circle cx="10.5" cy="10.5" r="6"/><path d="m15 15 5.5 5.5"/>',
    warn: '<path d="M12 3.5 21.5 20h-19z"/><path d="M12 10v4.5"/><circle cx="12" cy="17.3" r=".9" fill="currentColor"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5.2l3.4 2"/>',
    layers: '<path d="m12 3.5 9 4.8-9 4.8-9-4.8z"/><path d="m3 12.5 9 4.8 9-4.8"/><path d="m3 16.5 9 4.8 9-4.8" opacity=".55"/>',
    arrow: '<path d="M4 12h15M13.5 6.5 19 12l-5.5 5.5"/>',
    link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    chat: '<path d="M4 5.5h16v10.5h-9l-4.5 3.8V16H4z"/><path d="M8 9.5h8M8 12.5h5"/>',
    bolt: '<path d="M13.5 2.8 5.5 13.5h6l-1 7.7 8-10.7h-6z"/>',
    target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.3" fill="currentColor"/>',
    code: '<path d="m8.5 7-5 5 5 5M15.5 7l5 5-5 5M13.4 4.5l-2.8 15"/>',
    lock: '<rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8.2 10.5V8a3.8 3.8 0 0 1 7.6 0v2.5"/>',
    cross: '<circle cx="12" cy="12" r="9"/><path d="m9 9 6 6M15 9l-6 6"/>',
    spark: '<path d="M12 3.5c.6 4.2 2.3 5.9 6.5 6.5-4.2.6-5.9 2.3-6.5 6.5-.6-4.2-2.3-5.9-6.5-6.5 4.2-.6 5.9-2.3 6.5-6.5z"/><path d="M18.5 15.5c.3 1.8 1 2.5 2.8 2.8-1.8.3-2.5 1-2.8 2.8-.3-1.8-1-2.5-2.8-2.8 1.8-.3 2.5-1 2.8-2.8z"/>',
  };
  window.ICON_NAMES = Object.keys(ICONS);
  function icons() { Q('i.ic[data-i]').forEach(el => { const d = ICONS[el.dataset.i]; if (!d) throw new Error('unknown icon ' + el.dataset.i + ' (have: ' + Object.keys(ICONS).join(', ') + ')');
    el.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${el.dataset.sw || 1.7}" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`; }); }
  // restrained line icons (reviewers asked for a "more classy" look): the stroke stays thin at any size. A 24-unit icon drawn at 110 px
  // used to carry a 7.8 px stroke; now the stroke is ~1/28 of the icon's size, between 1.6 and 3 px (data-sw still wins)
  function iconStrokes() { Q('i.ic[data-i]').forEach(el => { if (el.dataset.sw) return; const sv = el.firstElementChild; if (!sv) return;
    const px = sv.getBoundingClientRect().width; if (!px) return; const want = Math.max(1.6, Math.min(3, px / 28)); sv.setAttribute('stroke-width', (want * 24 / px).toFixed(3)); }); }

  // ---- characters (assets/characters/README.md): <div class="char" data-char="agent" data-pose="confident"
  // data-poses='[["b2_0@still","sweat"],["b3_0","shrug"]]'></div>. An original, brand-palette character drawn here (no
  // resemblance to any existing character). Poses: confident, sweat (confused), read (holding a checked card), cheer
  // (relieved / celebrating), shrug. Idle motion: a slow bob and a blink every ~3.7 s; a pose change squashes for 0.25 s
  // so it reads as a movement, not a cut. Props: <i class="prop" data-prop="desk|clock|tables|badge" data-time="9:00">.
  const POSES = ['confident', 'sweat', 'read', 'cheer', 'shrug'];
  const chG = (poses, body) => `<g class="pz ${poses.split(' ').map(p => 'p-' + p).join(' ')}">${body}</g>`;
  // line pass (reviewers asked for "simpler and more refined"): an outline robot, one 3.2-unit primary stroke everywhere (~2 px
  // at 150 px wide, the weight of the house diagrams), white / tint fills, a secondary antenna bulb, ink eyes. Five expressions that
  // differ by arms, brows and mouth only. Original geometry (rounded-rect head on a smaller rounded-rect body), no
  // resemblance to any existing character.
  const SW = 'stroke="var(--primary)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"';
  const ARM = 'fill="none" ' + SW;
  const FACE = 'fill="none" stroke="var(--ink)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"';
  const CHARS = {
    agent: `<svg viewBox="0 0 240 300" class="ch-svg" overflow="visible"><ellipse cx="120" cy="280" rx="40" ry="5" fill="var(--ink)" opacity=".06"/>
<g class="ch-rig">
 <path d="M106 228 V268 H97 M134 228 V268 H143" ${ARM}/>
 ${chG('confident', `<path d="M86 164 Q66 178 82 198" ${ARM}/><path d="M154 164 Q174 178 158 198" ${ARM}/>`)}
 ${chG('sweat', `<path d="M86 162 Q60 146 70 114" ${ARM}/><path d="M154 164 Q166 188 160 210" ${ARM}/>`)}
 ${chG('shrug', `<path d="M86 166 Q64 172 58 152" ${ARM}/><path d="M154 166 Q176 172 182 152" ${ARM}/>`)}
 ${chG('cheer', `<path d="M88 158 Q70 128 78 98" ${ARM}/><path d="M152 158 Q170 128 162 98" ${ARM}/>`)}
 ${chG('read', `<path d="M86 166 Q78 190 96 200" ${ARM}/><path d="M154 166 Q162 190 144 200" ${ARM}/>`)}
 <path d="M120 58 V42" ${ARM}/><circle cx="120" cy="35" r="7" fill="var(--secondary)" ${SW}/>
 <path d="M120 138 V148" ${ARM}/>
 <rect x="86" y="148" width="68" height="80" rx="20" fill="var(--tint-primary)" ${SW}/><circle cx="120" cy="174" r="5" fill="var(--primary)"/>
 <rect x="70" y="58" width="100" height="80" rx="24" fill="#fff" ${SW}/>
 <g class="ch-eyes"><circle class="ch-pupil" cx="102" cy="96" r="6" fill="var(--ink)"/><circle class="ch-pupil" cx="138" cy="96" r="6" fill="var(--ink)"/></g>
 ${chG('confident', `<path d="M110 117 Q120 123 130 117" ${FACE}/>`)}
 ${chG('sweat', `<path d="M93 83 L109 86 M131 86 L147 83" ${FACE}/><path d="M111 120 H129" ${FACE}/>`)}
 ${chG('read', `<path d="M114 119 H126" ${FACE}/>`)}
 ${chG('cheer', `<path d="M108 114 Q120 127 132 114" ${FACE}/>`)}
 ${chG('shrug', `<path d="M93 85 L109 82 M131 82 L147 85" ${FACE}/><path d="M111 121 Q120 116 129 121" ${FACE}/>`)}
 ${chG('read', `<rect x="88" y="180" width="64" height="44" rx="8" fill="#fff" ${SW}/><path d="M98 194 H124 M98 208 H114" fill="none" stroke="var(--line-2)" stroke-width="3.2" stroke-linecap="round"/><path d="m128 206 5 5 9-10" ${ARM}/>`)}
 ${chG('sweat', `<path d="M184 70 q6 10 0 14 q-6 -4 0 -14z" fill="var(--secondary)" ${SW}/>`)}
</g></svg>`
  };
  // props share Chip's line (design pass, after "a lot of blank space": Chip now interacts with props at scene size, so a
  // 5-unit ink prop beside a 3.2-unit primary outline read as two styles): one primary stroke, white / tint fills,
  // and base.css draws every prop stroke at a fixed 3 px (vector-effect: non-scaling-stroke) at any --pw.
  const PS = c => `stroke="${c}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"`, PL = 'fill="none" ' + PS('var(--primary)');
  const PROPS = {
    desk: `<svg viewBox="0 0 240 150"><rect x="118" y="4" width="98" height="64" rx="8" fill="#fff" ${PS('var(--primary)')}/><path d="M134 22h46M134 35h64M134 48h32" fill="none" ${PS('var(--line-2)')}/><path d="M104 72h128" ${PL}/><rect x="6" y="76" width="228" height="16" rx="6" fill="var(--tint-primary)" ${PS('var(--primary)')}/><path d="M28 92v54M212 92v54" ${PL}/></svg>`,
    clock: `<svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="52" fill="#fff" ${PS('var(--primary)')}/><path d="M60 14v8M60 98v8M14 60h8M98 60h8" fill="none" ${PS('var(--line-2)')}/><path class="pr-h" d="M60 60V34" fill="none" ${PS('var(--ink)')}/><path class="pr-m" d="M60 60V20" ${PL}/><circle cx="60" cy="60" r="5" fill="var(--primary)"/></svg>`,
    tables: `<svg viewBox="0 0 160 170"><g fill="#fff" ${PS('var(--primary)')}><rect x="20" y="112" width="120" height="48" rx="8"/><rect x="12" y="64" width="120" height="48" rx="8"/><rect x="26" y="16" width="120" height="48" rx="8"/></g><path d="M20 130h120M58 112v48M12 82h120M50 64v48M26 34h120M64 16v48" fill="none" ${PS('var(--line-2)')}/></svg>`,
    badge: `<svg viewBox="0 0 120 140"><path d="M60 6 108 26v40c0 34-22 58-48 68C34 124 12 100 12 66V26z" fill="var(--tint-secondary)" ${PS('var(--primary)')}/><path d="m38 70 15 15 30-32" ${PL}/></svg>`
  };


  // ---- the scripted character (window.Mascot: the bundled "buddy" from assets/characters/buddy/, or the brand kit's own
  // character script; the scaffold copies whichever applies into the video and loads it after engine.js).
  // <div class="char" data-char="buddy" data-pose="idle" data-poses='[["b3_1@reads","working"]]'> takes the character's own
  // states (window.Mascot.STATES); Chip's pose names map onto them so a template can swap characters. Any data-char that is
  // not a built-in (CHARS) is drawn by window.Mascot when it is loaded. The character carries the voice through
  // envelope.js (scripts/envelope.py), else the word timings; data-voice="off" keeps it quiet.
  const MALIAS = { confident: 'idle', cheer: 'happy', sweat: 'surprised', shrug: 'curious', read: 'focused' };
  function mascotChar(el, i) {
    const MS = window.Mascot; if (!MS) throw new Error('data-char="' + el.dataset.char + '" needs the character script (it defines window.Mascot) loaded after engine.js; the scaffold copies it into engine/');
    const st = p => { const s = MALIAS[p] || p; if (!MS.STATES.includes(s)) throw new Error('unknown character state ' + p + ' (have: ' + MS.STATES.join(', ') + ')'); return s; };
    el.classList.add('m-char');
    el._i = i; el._p0 = st(el.dataset.pose || 'idle');
    el._poses = JSON.parse(el.dataset.poses || '[]').map(([r, p]) => ({ t: ref(r) - 0.2, p: st(p) }));
    el.innerHTML = '<div class="m-host" style="position:relative;width:100%;height:100%"></div>';
    const dark = /^(dark|contrast)$/.test(H.dataset.theme || ''), m = MS.create().mount(el.firstChild, { theme: el.dataset.theme || (dark ? 'dark' : 'light'), glow: el.dataset.glow || 'aurora' });
    m.schedule([{ t: 0, state: el._p0 }, ...el._poses.map(q => ({ t: q.t, state: q.p }))]);
    if (el.dataset.voice !== 'off') { m.lines(TL.lines.map(l => ({ s: l.start, e: l.start + l.dur })));
      const env = window.MASCOT_ENV, key = TL.total.toFixed(3) + '|' + TL.lines.map(l => l.start.toFixed(3)).join(',');
      if (env && env.key !== key) throw new Error('character: envelope.js is stale (voice or timing changed); re-run scripts/envelope.py <dir>');
      if (env) m.voice(env); else m.words(TL.lines.flatMap(l => l.words)); }
    el._m = m;
  }
  function characters() {
    Q('.char[data-char]').forEach((el, i) => { const d = CHARS[el.dataset.char]; if (!d && (el.dataset.char === 'buddy' || window.Mascot)) return mascotChar(el, i); if (!d) throw new Error('unknown character ' + el.dataset.char + ' (have: ' + window.CHAR_NAMES().join(', ') + ')');
      el.innerHTML = d; el._i = i; el._p0 = el.dataset.pose || 'confident';
      el._poses = JSON.parse(el.dataset.poses || '[]').map(([r, p]) => { if (!POSES.includes(p)) throw new Error('unknown pose ' + p + ' (have: ' + POSES.join(', ') + ')'); return { t: ref(r) - 0.2, p }; }); });
    Q('i.prop[data-prop]').forEach(el => { const d = PROPS[el.dataset.prop]; if (!d) throw new Error('unknown prop ' + el.dataset.prop + ' (have: ' + Object.keys(PROPS).join(', ') + ')'); el.innerHTML = d;
      if (el.dataset.prop === 'clock' && el.dataset.time) { const [h, m] = el.dataset.time.split(':').map(Number); const hh = el.querySelector('.pr-h'), mm = el.querySelector('.pr-m');
        hh.setAttribute('transform', `rotate(${((h % 12) + m / 60) * 30} 60 60)`); mm.setAttribute('transform', `rotate(${m * 6} 60 60)`); } });
  }
  window.CHAR_POSES = POSES; window.CHAR_NAMES = () => Object.keys(CHARS).concat(window.Mascot ? ['buddy'] : []); window.PROP_NAMES = Object.keys(PROPS);
  function charFrame(t) {
    Q('.char[data-char]').forEach(el => { let p = el._p0, tc = -1e9; el._poses.forEach(q => { if (t >= q.t) { p = q.p; tc = q.t; } }); if (el.dataset.pose !== p) el.dataset.pose = p;
      if (el._m) { el._m.render(t); return; }   // the scripted character draws itself (pure function of t)
      const rig = el.querySelector('.ch-rig'); if (!rig) return;
      // the bob moves in WHOLE device pixels (k = screen px per SVG unit): the rig, Chip's name tag included, shifts rigidly and is
      // never re-rasterised between pixels (G11 text stability; a sub-pixel bob once shimmered the CHIP tag)
      const svg = el.firstElementChild, k = svg ? (svg.getBoundingClientRect().width / 240) * (window.devicePixelRatio || 1) : 1;
      const b0 = el.dataset.still !== undefined ? 0 : Math.sin((t + el._i * 0.7) * 2 * Math.PI / 2.6) * 3, bob = k > 0 ? Math.round(b0 * k) / k : b0;
      const u = (t - tc) / 0.25, sq = u >= 0 && u < 1 ? 1 - 0.06 * Math.sin(Math.PI * u) : 1;
      rig.setAttribute('transform', sq === 1 ? `translate(0 ${bob.toFixed(4)})` : `translate(0 ${bob.toFixed(4)}) translate(120 284) scale(${(2 - sq).toFixed(3)} ${sq.toFixed(3)}) translate(-120 -284)`);
      const ph = (t + 1.6 + el._i * 1.3) % 3.7, bl = ph < 0.14 ? 0.12 : 1; /* offset: eyes open on frame 0 (the poster) */ el.querySelectorAll('.ch-pupil').forEach(pp => { const cy = +pp.getAttribute('cy'); pp.setAttribute('transform', `translate(0 ${(cy * (1 - bl)).toFixed(2)}) scale(1 ${bl})`); }); });
  }

  // ---- composition: what counts as a focal visual, and the ink box (text ink + visuals) of a scene
  // .focal-v marks a hand-made visual (CSS shapes, a character) so FOCAL counts it; it is NOT the highlight .focal class
  const VISUAL = 'svg,img,video,canvas,.browser,.phone,.shot,.split,.bars,.donut,.term,.kpi,.ic,.bn,.ba,.flowx,.part,.chip,.icon-tile,.focal-v,.char,.cpan,.eq';   // .cpan/.eq: diagram-look code panels and formula rows (diagram.css)
  const HEADSEL = 'h1,h2,h3,.kt-block,[data-kt],.ttl,.cta,.tag,.slam,.quote,.hero-t,.head,.bn-l,.ba-v,.fx-l';
  // minOp: the opacity under which a box is not ink (0.5: readable content; EARLY passes 0.15 so 18% ghosts compose the frame)
  function inkRects(root, visibleOnly, minOp = 0.5) {
    const out = []; const st = document.getElementById('stage').getBoundingClientRect();
    const vis = el => { if (!visibleOnly) return true; let v = el; while (v && v !== root.parentElement) { const cs = getComputedStyle(v); if (parseFloat(cs.opacity) < minOp || cs.visibility === 'hidden') return false; v = v.parentElement; } return true; };
    // clip each box by its overflow:hidden ancestors (a camera-scaled clip inside a clipping viewport once reported its full
    // scaled box, so CAPOVER fired on pixels nobody can see)
    const clipOf = el => { let c = null; for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      const cs = getComputedStyle(a); if (cs.overflowX === 'visible' && cs.overflowY === 'visible') continue;
      const b = a.getBoundingClientRect(); c = c ? { left: Math.max(c.left, b.left), top: Math.max(c.top, b.top), right: Math.min(c.right, b.right), bottom: Math.min(c.bottom, b.bottom) } : { left: b.left, top: b.top, right: b.right, bottom: b.bottom }; }
      return c; };
    const add = (r, el) => { const c = clipOf(el); let L_ = r.left, T_ = r.top, R_ = r.right, B_ = r.bottom;
      if (c) { L_ = Math.max(L_, c.left); T_ = Math.max(T_, c.top); R_ = Math.min(R_, c.right); B_ = Math.min(B_, c.bottom); }
      if (R_ - L_ > 1 && B_ - T_ > 1) out.push({ l: L_ - st.left, t: T_ - st.top, r: R_ - st.left, b: B_ - st.top, el }); };
    const walk = el => {
      if (el.matches('.bgword,.vcard .big,.qm,#cap,.logo-bug,.logo-top,.logo-slot,.hotspot,.g-mosaic,.g-grid,.g-glow,.s-ripple')) return;
      // a composite visual whose parts enter on their own words (.bn columns, .flowx steps, .ba cards) is measured by its parts:
      // counted whole, an empty .bn read as "content" while its numbers were still hidden, so HEAD, SPARSE and HEADONLY
      // all passed a card that showed only its headline for 6 s (an early proof cut)
      if (el.matches(VISUAL) && !(el.matches('.bn,.ba,.flowx,.split,.bars,.kpi,.part') && el.querySelector('[data-at],[data-count]'))) { if (vis(el)) add(el.getBoundingClientRect(), el); return; }
      for (const c of el.childNodes) {
        if (c.nodeType === 3 && c.textContent.trim()) { if (vis(el)) { const rg = document.createRange(); rg.selectNodeContents(c); add(rg.getBoundingClientRect(), el); } }
        else if (c.nodeType === 1) walk(c);
      }
    };
    walk(root); return out;
  }
  window.inkRects = inkRects;   // (debugging: render.mjs --query inkRects:<selector>@<t>)
  const union = rs => rs.length ? rs.reduce((a, r) => ({ l: Math.min(a.l, r.l), t: Math.min(a.t, r.t), r: Math.max(a.r, r.r), b: Math.max(a.b, r.b) }), { l: 1e9, t: 1e9, r: -1e9, b: -1e9 }) : null;
  const contentScene = el => !el.classList.contains('vcard') && !el.querySelector(':scope > .handoff');
  // auto-fit: a content scene's .kb only SHRINKS when it would overflow the safe box; it never grows (reviewers found that
  // larger type and larger images across the whole screen hurt the experience badly: the old auto-fill grew scenes to 72% of the safe height at up to 1.7x). data-k-max="1.2"
  // opts one scene into growth; data-k fixes the factor. data-k="1.2" fixes the factor, data-k="off" skips. (design pass: 16:9 and 1:1
  // scenes were small top-anchored blocks over empty space)
  function refit(root) { root.querySelectorAll('[data-fit]').forEach(x => { x.style.fontSize = ''; fit(x); }); }
  function autoscale(sc) {
    if (!contentScene(sc) || sc.dataset.k === 'off') return;
    const kb = sc.querySelector(':scope > .kb'); if (!kb) return;
    if (sc.dataset.k) { kb.style.zoom = sc.dataset.k; refit(kb); return; }
    const cs = getComputedStyle(sc), st = document.getElementById('stage').getBoundingClientRect(), r = sc.getBoundingClientRect();
    const box = { l: r.left - st.left + parseFloat(cs.paddingLeft), t: r.top - st.top + parseFloat(cs.paddingTop), r: r.right - st.left - parseFloat(cs.paddingRight), b: r.bottom - st.top - parseFloat(cs.paddingBottom) };
    // product scenes (a framed screenshot or clip) never GROW: the zoom would multiply with the camera push and outgrow the
    // safe box (s3: 3.0x key x 1.6 auto-fill read as ~5x). They still shrink if they overflow. data-k-max overrides.
    const product = !!sc.querySelector('.browser,.shot,.phone,.cam,[data-cam]');
    const target = (SAFE[3] - SAFE[1]) * parseFloat(sc.dataset.fillH || 0.52), kmax = parseFloat(sc.dataset.kMax || 1);   // baseline scale: never grow (data-k-max opts in), only shrink to fit
    const fits = k => { kb.style.zoom = k.toFixed(2); refit(kb); const u = union(inkRects(kb, false));
      return [!!u && u.l >= Math.max(box.l - 2, SAFE[0]) && u.r <= Math.min(box.r + 2, SAFE[2]) && u.t >= Math.max(box.t - 40, SAFE[1]) && u.b <= Math.min(box.b + 40, SAFE[3]) && u.b - u.t <= box.b - box.t + 60 && kb.scrollWidth <= kb.clientWidth + 2, u]; };
    let best = 1;
    if (!fits(1)[0]) { best = 0.6; for (let k = 0.95; k >= 0.6; k -= 0.05) if (fits(k)[0]) { best = k; break; } }   // too big: shrink until it fits
    else for (let k = 1.05; k <= kmax + 1e-6; k += 0.05) { const [ok, u] = fits(k); if (!ok) break; best = k; if (u.b - u.t >= target) break; }
    kb.style.zoom = best.toFixed(2); refit(kb); sc.dataset.kAuto = best.toFixed(2);
  }
  // caption de-duplication: a caption chunk whose words are already on screen as a headline is not shown
  const NUMW = { '0': 'zero', '1': 'one', '2': 'two', '3': 'three', '4': 'four', '5': 'five', '6': 'six', '7': 'seven', '8': 'eight', '9': 'nine', '10': 'ten', '1st': 'first', '4th': 'fourth' };
  const wn = x => { const n = norm(x).replace(/[.]+$/, ''); return NUMW[n] || n; };
  const SMALL = /^(a|an|the|of|to|in|on|at|with|and|or|for|by|its|it|is|it's|isn't|from|your|our|their|so|now|just|this|that|be|are|was|we|you)$/;
  function headWords(sc) { const set = new Set(); sc.querySelectorAll(HEADSEL + ',.bullets li,.fx-d,.ba-list li,.bn-s,.label,.sub').forEach(h => h.textContent.split(/\s+/).forEach(w => { const x = wn(w); if (x) set.add(x); })); return set; }
  function dupShare(words, set) { const c = words.map(wn).filter(x => x && !SMALL.test(x)); if (!c.length) return words.map(wn).every(x => !x || set.has(x)) ? 1 : 0; return c.filter(x => set.has(x)).length / c.length; }
  let SCENE_OF = {};

  // ---- text-safe camera helpers: boxes in fractions of the camera layer, windows (s, fx, fy) as in render()
  function camBoxes(el) {
    const TB = window.TEXTBOX || {}, ms = [...el.querySelectorAll('img,video')]; if (!ms.length) return null;
    const cw = el.offsetWidth, ch = el.offsetHeight; if (!cw || !ch) return null;
    // one picture fills the layer (a product still or clip in its frame): its box is the layer's. A layer holding SEVERAL
    // pictures (a wall of tiles under one camera, as in a launch montage) maps each picture's boxes from its own place in
    // the layer; reading the first one as if it filled the layer flagged false CUTTEXT and moved the camera keys
    const r0 = el.getBoundingClientRect(), kk = r0.width / cw || 1, out = [];
    ms.forEach(m => { const tb = TB[m.getAttribute('src')]; if (!tb) return;
      let mx0 = 0, my0 = 0, mw = cw, mh = ch;
      if (ms.length > 1) { const r = m.getBoundingClientRect(); mx0 = (r.left - r0.left) / kk; my0 = (r.top - r0.top) / kk; mw = r.width / kk; mh = r.height / kk; if (!mw || !mh) return; }
      const [iw, ih] = tb.size, k = Math.max(mw / iw, mh / ih);
      const pos = (getComputedStyle(m).objectPosition || '0% 0%').split(/\s+/).map(v => v === 'center' ? 0.5 : v === 'right' || v === 'bottom' ? 1 : v === 'left' || v === 'top' ? 0 : parseFloat(v) / 100 || 0);
      const ox = mx0 + (mw - iw * k) * pos[0], oy = my0 + (mh - ih * k) * (pos[1] === undefined ? pos[0] : pos[1]);
      // glyph boxes: Vision line boxes carry ~15% padding above and below the glyphs (textsafe.glyph)
      // [x0, y0, x1, y1, text, mx, my]: a frame edge keeps a third of a glyph height of air around every line (mx, my in fractions);
      // a line 2 px inside the edge once passed a 0.3% margin yet read as cut to OCR and to the eye
      tb.boxes.forEach(b => { const gh = 0.7 * b[3] * k; out.push([(ox + (b[0] + 1) * k) / cw, (oy + (b[1] + 0.15 * b[3]) * k) / ch, (ox + (b[0] + b[2] - 1) * k) / cw, (oy + (b[1] + 0.85 * b[3]) * k) / ch, b[4] || '', Math.max(0.012, 0.3 * gh / cw), Math.max(0.012, 0.3 * gh / ch)]); }); });
    return out.length ? out : null;
  }
  // vh = the frame's height as a share of the camera layer's (1 normally; < 1 for a .cam.tall layer that scrolls in its frame)
  const clampW = (s, fx, fy, vh = 1) => { const lx = s >= 1 ? 0.5 / s : 0.5, ly = s >= 1 ? 0.5 * vh / s : 0.5 * vh;
    return [Math.min(1 - lx, Math.max(lx, fx)), Math.min(1 - ly, Math.max(ly, fy))]; };
  // a fragment is cut when an edge of the window passes through its glyphs or within a third of a glyph height of them
  function winCuts(B_, s, fx, fy, m = 0.003, vh = 1) {
    [fx, fy] = clampW(s, fx, fy, vh); const h = 0.5 / s, hy = 0.5 * vh / s, x0 = fx - h, x1 = fx + h, y0 = fy - hy, y1 = fy + hy;
    // air on BOTH sides of an edge: a line just outside the frame shows its ascenders / descenders (a pill label once did)
    return B_.filter(b => { const mx = b[5] || m, my = b[6] || m; return !(b[2] <= x0 - mx || b[0] >= x1 + mx || b[3] <= y0 - my || b[1] >= y1 + my) && !(b[0] >= x0 + mx && b[2] <= x1 - mx && b[1] >= y0 + my && b[3] <= y1 - my); });
  }
  function safeWin(B_, s, fx, fy, vh = 1) {
    [fx, fy] = clampW(s, fx, fy, vh); if (!winCuts(B_, s, fx, fy, 0.003, vh).length) return [s, fx, fy];
    const pad = 0.003; let best = null;
    [1, 0.97, 1.03, 0.94, 1.06, 0.91, 1.09, 0.88, 1.12, 0.85, 0.82, 0.79, 0.76].forEach(m => { const s_ = s * m; if (s_ < 1 && s >= 1) return;
      const ws = 1 / s_, wh = vh / s_;
      for (let y0 = 0; y0 <= 1 - wh + 1e-9; y0 += 0.004) { const y1 = y0 + wh; if (fy < y0 + 0.2 * wh || fy > y0 + 0.8 * wh) continue;
        const iv = []; B_.forEach(b => { const px = Math.max(pad, b[5] || 0), py = Math.max(pad, b[6] || 0), bx = b[0] - px, bx1 = b[2] + px, by = b[1] - py, by1 = b[3] + py; if (by1 <= y0 || by >= y1) return;
          if ((by < y0 && y0 < by1) || (by < y1 && y1 < by1)) iv.push([bx - ws, bx1]); else { iv.push([bx, bx1]); iv.push([bx - ws, bx1 - ws]); } });
        const lo = Math.max(0, fx - 0.8 * ws), hi = Math.min(1 - ws, fx - 0.2 * ws); if (hi < lo) continue;
        const want = Math.min(hi, Math.max(lo, fx - ws / 2)), c = [want, lo, hi]; iv.forEach(([a, b]) => { if (a >= lo && a <= hi) c.push(a); if (b >= lo && b <= hi) c.push(b); });
        const okx = c.filter(x => !iv.some(([a, b]) => a < x && x < b)); if (!okx.length) continue;
        const x0 = okx.reduce((p, q) => Math.abs(q - want) < Math.abs(p - want) ? q : p);
        const cand = [s_, x0 + ws / 2, y0 + wh / 2]; if (winCuts(B_, ...cand, 0.003, vh).length) continue;
        const sc = 3 * Math.abs(Math.log(m)) + Math.abs(cand[1] - fx) + Math.abs(cand[2] - fy); if (!best || sc < best[0]) best = [sc, cand]; } });
    return best ? best[1] : null;
  }

  // ---- motion-graphics features (reel style study 2026-10-19, research/vimeo-style-study.md). All pure functions of t.
  const ioc = x => { x = clamp(x); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };   // ease in-out (snap)
  const lerp = (a, b, p) => a + (b - a) * p;
  const hsh = n => { n = Math.sin(n * 127.1 + 311.7) * 43758.5453; return n - Math.floor(n); };          // seeded hash: no Math.random
  const rgb = c => (c.match(/[\d.]+/g) || [0, 0, 0]).slice(0, 3).map(Number);
  const isReel = () => H.dataset.style === 'reel';
  const countEase = u => 1 - Math.pow(2, -10 * u) * (1 - u);   // a count-up's fast ease-out (and a data-ease="count" bar's)
  const lumScene = sc => { let v = sc, bg = ''; while (v && v !== document.documentElement) { const c = getComputedStyle(v).backgroundColor; if (c && !/rgba\([^)]*,\s*0\)$/.test(c) && c !== 'transparent') { bg = c; break; } v = v.parentElement; }
    const [r, g, b] = rgb(bg || 'rgb(246,247,249)'); return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255; };
  // word ink-in (data-kt-fx="ink"): each word appears in place at 35% in the emphasis colour and darkens to its own colour;
  // the layout is reserved from the start (no re-centring as words arrive, so SHIFT stays clean)
  function inkSetup() { Q('[data-kt-fx="ink"]').forEach(el => { const pr = document.createElement('span'); pr.style.color = 'var(--em)'; el.appendChild(pr);
    const em = rgb(getComputedStyle(pr).color); pr.remove();
    el.querySelectorAll('.ktw').forEach(w => { w._fin = rgb(getComputedStyle(w).color); w._from = em; }); }); }
  // giant word that settles into its slot (data-fx="settle", data-settle-scale 3): FLIP from the frame centre at scale s to
  // the word's own place in the headline; translation on whole pixels, the scale lands on exactly 1
  function settleSetup() { const st = document.getElementById('stage').getBoundingClientRect();
    Q('[data-fx="settle"]').forEach(el => { if (getComputedStyle(el).display === 'inline') el.style.display = 'inline-block';
      el.style.transform = 'none'; const r = el.getBoundingClientRect(), z = el.offsetWidth ? r.width / el.offsetWidth : 1;
      el._sx = (st.left + SIZE[0] / 2 - (r.left + r.width / 2)) / (z || 1); el._sy = (st.top + SIZE[1] / 2 - (r.top + r.height / 2)) / (z || 1);
      el._ss = parseFloat(el.dataset.settleScale || 3); el.style.transformOrigin = '50% 50%'; el.style.transform = ''; }); }
  // grounds (data-ground on a scene, or html data-bgx="mosaic" for every scene): "mosaic" square tiles drawn as a function of
  // t from a seeded hash (light scenes: a faint primary grid with a few tiles breathing; dark / primary scenes: twinkling tiles,
  // brighter toward the bottom) and "glow" (a soft primary + secondary glow along the bottom third). No text, so G11 is untouched.
  // brand colours for canvas painting: a token's computed colour as "r,g,b" (brand.css overrides base.css, so this is the
  // video's brand kit), read once per token through a hidden probe so any CSS colour syntax works
  const RGBC = {};
  const tokRGB = name => { if (RGBC[name]) return RGBC[name]; const d = document.createElement('i'); d.style.cssText = `display:none;color:var(${name})`;
    document.body.appendChild(d); const m = (getComputedStyle(d).color.match(/[\d.]+/g) || [0, 0, 0]).slice(0, 3).map(Number); d.remove(); return (RGBC[name] = m.join(',')); };
  function groundSetup() {
    scenes().forEach((sc, i) => { const g = (sc.dataset.ground || (H.dataset.bgx === 'mosaic' && !sc.classList.contains('vcard') ? 'mosaic' : '')).split(/\s+/).filter(Boolean); if (!g.length) return;
      sc.classList.add('has-ground');
      if (g.includes('mosaic') || g.includes('tiles')) { const cv = document.createElement('canvas'); cv.className = 'g-mosaic'; cv.width = SIZE[0]; cv.height = SIZE[1]; sc.insertBefore(cv, sc.firstChild); sc._mos = cv; sc._seed = i * 97; }
      // brand shimmer grids (data-ground="grid-dark | grid-light | ambient"): drawn by gridFrame at <= 50% opacity, 1x-4x speed
      const gm = g.find(x => /^(grid-dark|grid-light|ambient)$/.test(x));
      if (gm) { const cv = document.createElement('canvas'); cv.className = 'g-grid'; cv.width = SIZE[0]; cv.height = SIZE[1];
        cv.style.opacity = Math.min(0.5, parseFloat(sc.dataset.groundOpacity || 0.5)); sc.insertBefore(cv, sc.firstChild);
        if (gm !== 'grid-light') sc.classList.add('contrast', gm === 'ambient' ? 'g-ambient' : 'g-deep');
        sc._grid = { cv, mode: gm, speed: Math.min(4, Math.max(1, parseFloat(sc.dataset.groundSpeed || 1))), seed: i * 131 + 7 }; }
      if (g.includes('glow')) { const gl = document.createElement('div'); gl.className = 'g-glow'; sc.insertBefore(gl, sc._mos ? sc._mos.nextSibling : sc.firstChild); sc._glow = gl; }
      sc._dark = lumScene(sc) < 0.45; });
  }
  function groundFrame(t) { scenes().forEach(sc => { const cv = sc._mos; if (!cv || sc.style.visibility === 'hidden' || +sc.style.opacity === 0) return;
    const g = cv.getContext('2d'); g.clearRect(0, 0, cv.width, cv.height); const s = SIZE[0] >= 1920 ? 48 : 40, nx = Math.ceil(cv.width / s), ny = Math.ceil(cv.height / s), k0 = sc._seed;
    for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) { const k = x * 31 + y * 17 + k0, b = hsh(k);
      if (sc._dark) { if (b < 0.55) continue; const tw = 0.5 + 0.5 * Math.sin(6.283 * (t * 0.6 + hsh(k + 3)));
        g.fillStyle = `rgba(255,255,255,${((0.015 + 0.05 * tw * (b - 0.55) / 0.45) * (0.45 + 0.75 * y / ny)).toFixed(4)})`; g.fillRect(x * s, y * s, s, s); }
      else { let a = 0.012 + 0.016 * b; if (b > 0.88) a += 0.03 * (0.5 + 0.5 * Math.sin(6.283 * (t * 0.35 + hsh(k + 9))));
        g.fillStyle = `rgba(${tokRGB('--primary')},${(a * Math.max(0, 1 - Math.abs(y - ny / 2) / (ny * 0.62))).toFixed(4)})`; g.fillRect(x * s + 2, y * s + 2, s - 4, s - 4); } } }); }
  // brand shimmer grid (references/brand-motion.md "Dynamic backgrounds"): rounded cells across the frame; three ripple fronts
  // from seeded origins light the cells they pass (nothing moves alone: activity spreads through neighbours), and a few cells
  // always breathe (alive by default, never a dead frame). grid-dark: secondary cells on a deep primary field, a little quieter
  // in the centre; grid-light: faint primary cells; ambient: secondary light at the edges only, the centre quiet for titles. Pure function
  // of t (seeded hash, no Math.random); no text, so G11 is untouched
  function gridFrame(t) { scenes().forEach(sc => { const G = sc._grid; if (!G || sc.style.visibility === 'hidden' || +sc.style.opacity === 0) return;
    const cv = G.cv, g = cv.getContext('2d'), W = cv.width, Hh = cv.height, c = W >= 1920 ? 36 : 28, gap = Math.round(c * 0.14);
    const n = Math.ceil(W / c), m = Math.ceil(Hh / c), dark = G.mode !== 'grid-light', amb = G.mode === 'ambient', v = t * G.speed, R = Math.hypot(W, Hh);
    g.clearRect(0, 0, W, Hh);
    const src = [0, 1, 2].map(j => { const per = 7 + 3 * hsh(G.seed + j * 5), ph = (((v + per * hsh(G.seed + j * 11)) / per) % 1 + 1) % 1;
      return [W * hsh(G.seed + j * 13 + 1), Hh * hsh(G.seed + j * 17 + 2), ph * R * 0.9, 1 - ph]; });
    for (let y = 0; y < m; y++) for (let x = 0; x < n; x++) { const k = G.seed + x * 31 + y * 57, b = hsh(k), px = x * c + c / 2, py = y * c + c / 2;
      const ex = Math.max(Math.abs(px / W - 0.5), Math.abs(py / Hh - 0.5)) * 2;
      const edge = amb ? clamp((ex - 0.45) / 0.4) : 0.45 + 0.55 * ex;
      let a = 0; src.forEach(([sx, sy, r, f]) => { const d = Math.hypot(px - sx, py - sy) - r; a += Math.exp(-(d * d) / 16200) * f; });
      a = b > 0.55 ? Math.min(1, a) * (0.3 + 0.7 * b) : 0;
      if (b > 0.95) a += 0.5 * (0.5 + 0.5 * Math.sin(6.283 * (v * 0.25 + hsh(k + 3))));
      const al = ((dark ? 0.07 : 0.05) + (dark ? 0.75 : 0.9) * Math.min(1, a)) * edge;   // light: softer for content-heavy pages
      g.fillStyle = dark ? `rgba(${tokRGB('--secondary')},${al.toFixed(3)})` : `rgba(${tokRGB('--primary')},${(al * 0.22).toFixed(3)})`;
      g.beginPath(); g.roundRect(x * c + gap / 2, y * c + gap / 2, c - gap, c - gap, 3); g.fill(); } }); }
  // ---- stage cursor (.s-cursor, data-path='[[ref,x,y,"click"|"down"|"up"],...]'): coordinates in px of its positioned
  // parent (the scene, a .kb, or a camera layer it rides with). ONE cursor for every path (references/cursor.md "The
  // cursor": the reel arrow, a little less elongated): the same arrow as choreo_lib.js (web takes) and
  // post_layers.py (desktop takes). A dart in a 24-unit box, tip (3,2), tail-to-wing ratio 1.15 (was 1.30), drawn at
  // CUR.scale 35/24 stage px per unit (35 px in a 1080 frame; a web take draws it at 1/1.375 of that in CSS px, so after the
  // 1280 -> 1760 px inset it is the same size), white 1.4-unit stroke, round joins, drop-shadow(0 2px 3px .18), the tip as
  // the hotspot. Each key is an ARRIVAL; a "click" / "down" key arrives CUR.dwell s early and rests on the target first.
  // Moves: in-out cubic on a slight arc (bulge 8% of the distance, at most 40 take px), 0.4 s + 1 s per 1400 take px, clamped
  // 0.45-1.1 s (take px = stage px / 1.375; data-move overrides). "click": a 140 ms press (0.86, eased .12 s) and the soft
  // primary-colour pulse (10 -> 34 take px over 0.45 s, fill .18, border .55, fading). "down" holds the press and drags
  // data-drag="<selector>" (whole pixels) until "up". data-name="Steward" + data-color="primary|secondary|highlight|ink" is a named
  // agent cursor: the SAME arrow in the brand colour plus a name pill (data-avatar="S" adds an initial disc) 24 px right /
  // 28 px below the tip, flipping left / up to stay inside the safe box.
  const CUR_FILL = { ink: 'var(--ink)', primary: 'var(--primary)', secondary: 'var(--secondary)', highlight: 'var(--highlight)' };   // brand tokens
  const CUR = { path: 'M3 2L8.8 20.03L11.81 12.69L19.28 9.73z', box: 24, tipX: 3, tipY: 2, scale: 35 / 24, inset: 1.375,
    dwell: 0.3, press: 0.86, pressT: 0.14, pressEase: 0.12, pulse: 0.45 };
  const curMoveDur = d => Math.min(1.1, Math.max(0.45, 0.4 + d / 1400));   // d in take px (stage px / CUR.inset), as choreo_lib's moveDur
  const eoc = x => 1 - Math.pow(1 - clamp(x), 3);
  function cursorSetup() {
    Q('.s-cursor').forEach(el => { const col = el.dataset.color || (el.dataset.name ? 'primary' : 'ink'); if (!CUR_FILL[col]) throw new Error('s-cursor data-color ' + col + ' (brand: ' + Object.keys(CUR_FILL).join(', ') + ')');
      el.dataset.layer = ''; el.dataset.idle = ''; const S = CUR.scale;
      el.innerHTML = `<svg class="s-arrow" width="${CUR.box * S}" height="${CUR.box * S}" viewBox="0 0 ${CUR.box} ${CUR.box}" style="left:${-CUR.tipX * S}px;top:${-CUR.tipY * S}px;transform-origin:${CUR.tipX * S}px ${CUR.tipY * S}px"><path d="${CUR.path}" fill="${CUR_FILL[col]}" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/></svg>` +
        (el.dataset.name ? `<span class="s-pill" style="background:${CUR_FILL[col]};color:${col === 'secondary' ? 'var(--ink)' : col === 'primary' ? 'var(--on-primary)' : '#fff'}">${el.dataset.avatar ? `<b class="s-av">${el.dataset.avatar}</b>` : ''}${el.dataset.name}</span>` : '');
      const rp = document.createElement('div'); rp.className = 's-ripple'; rp.style.setProperty('--c', CUR_FILL[col === 'ink' ? 'primary' : col]);
      const P = CUR.inset; rp.style.width = rp.style.height = 10 * P + 'px'; rp.style.borderWidth = 2 * P + 'px'; el.parentElement.insertBefore(rp, el); el._rip = rp;
      el._keys = JSON.parse(el.dataset.path || '[]').map(k => ({ t: ref(k[0]), x: +k[1], y: +k[2], a: k[3] || '' })).sort((a, b) => a.t - b.t);
      if (!el._keys.length) throw new Error('s-cursor needs data-path');
      el._drag = el.dataset.drag ? document.querySelector(el.dataset.drag) : null; if (el.dataset.drag && !el._drag) throw new Error('s-cursor data-drag: no element ' + el.dataset.drag);
      el._pill = el.querySelector('.s-pill'); el._from = el.dataset.at ? ref(el.dataset.at, el.dataset.d) : el._keys[0].t - 0.25; el._to = el.dataset.until ? ref(el.dataset.until, el.dataset.ud) : Infinity; });
  }
  function cursorPos(el, t) { const K = el._keys; if (t <= K[0].t) return [K[0].x, K[0].y];
    for (let i = 1; i < K.length; i++) { const a = K[i - 1], b = K[i]; if (t > b.t) continue; const dx = b.x - a.x, dy = b.y - a.y, dist = Math.hypot(dx, dy);
      if (dist < 2) return [b.x, b.y];
      const gap = b.t - a.t, dw = b.a === 'click' || b.a === 'down' ? Math.min(CUR.dwell, Math.max(0, gap - 0.45)) : 0;
      const md = Math.min(gap - dw, parseFloat(el.dataset.move || 0) || curMoveDur(dist / CUR.inset)), t1 = b.t - dw, t0 = t1 - md;
      if (t <= t0) return [a.x, a.y]; if (t >= t1) return [b.x, b.y];
      const u = (t - t0) / md, e = ioc(u), A = Math.min(40 * CUR.inset, dist * 0.08) * (dx >= 0 ? -1 : 1), bulge = A * Math.sin(Math.PI * u);
      return [a.x + dx * e + (-dy / dist) * bulge, a.y + dy * e + (dx / dist) * bulge]; }
    const z = K[K.length - 1]; return [z.x, z.y]; }
  function cursorFrame(t) { const R_ = Math.round;
    Q('.s-cursor').forEach(el => { const vis = t >= el._from && t < el._to + 0.25; el.style.opacity = vis ? (cubic(clamp((t - el._from) / 0.2)) * (1 - cubic(clamp((t - el._to) / 0.25)))).toFixed(3) : 0;
      const [x, y] = cursorPos(el, t), K = el._keys;
      let press = 1, down = null, up = null, rip = null; const dp = 1 - CUR.press;
      K.forEach(k => { const dt = t - k.t;
        if (k.a === 'click' && dt >= 0 && dt < CUR.pressT + CUR.pressEase) press = Math.min(press, dt < CUR.pressT ? 1 - dp * eoc(dt / CUR.pressEase) : CUR.press + dp * eoc((dt - CUR.pressT) / CUR.pressEase));
        if (k.a === 'click' && dt >= 0) rip = k; if (k.a === 'down' && dt >= 0) { down = k; up = null; } if (k.a === 'up' && dt >= 0 && down) up = k; });
      if (down && !up) press = CUR.press;
      el.style.transform = `translate(${R_(x)}px,${R_(y)}px)`; el.firstChild.style.transform = press === 1 ? '' : `scale(${press.toFixed(3)})`;
      if (el._pill) { const pw = el._pill.offsetWidth, ph = el._pill.offsetHeight, sr = el.parentElement.getBoundingClientRect(), st = document.getElementById('stage').getBoundingClientRect();
        const ax = sr.left - st.left + x, ay = sr.top - st.top + y, flipX = ax + 24 + pw > SAFE[2], flipY = ay + 28 + ph > SAFE[3];
        el._pill.style.transform = `translate(${flipX ? -pw - 8 : 24}px,${flipY ? -ph - 6 : 28}px)`; }
      // the click pulse: a 10 take-px disc at the tip grows 3.4x (cubic-bezier(.22,.61,.36,1) ~ ease-out cubic) and fades
      const rp = el._rip, q = rip ? (t - rip.t) / CUR.pulse : 1, r0 = 5 * CUR.inset; rp.style.opacity = q >= 0 && q < 1 && vis ? (1 - eoc(q)).toFixed(3) : 0;
      if (rip) rp.style.transform = `translate(${(R_(rip.x) - r0).toFixed(2)}px,${(R_(rip.y) - r0).toFixed(2)}px) scale(${(1 + 2.4 * eoc(q)).toFixed(3)})`;
      if (el._drag) { let dx = 0, dy = 0; if (down) { const [ex, ey] = up ? [up.x, up.y] : [x, y]; dx = ex - down.x; dy = ey - down.y; }
        el._drag.style.translate = dx || dy ? `${R_(dx)}px ${R_(dy)}px` : ''; } });
  }
  // ---- UI kit behaviours (assets/ui-kit/): a status icon that spins from data-spin and turns into a drawn check at
  // data-done (reasoning steps), and a caret beside a typed field (data-caret on a data-fx="type" element: blinks while idle,
  // solid while typing, gone at data-caret-until)
  function kitSetup() {
    Q('[data-spin],[data-done]').forEach(el => { el.innerHTML = '<svg viewBox="0 0 30 30"><circle class="k-ring" cx="15" cy="15" r="11" fill="none" stroke-width="3"/><path class="k-arc" d="M15 4 a11 11 0 0 1 11 11" fill="none" stroke-width="3" stroke-linecap="round"/><circle class="k-dot" cx="15" cy="15" r="13"/><path class="k-tick" d="M9 15.5l4 4 8-9" fill="none" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="20"/></svg>';
      el.classList.add('k-st'); el._s0 = el.dataset.spin ? ref(el.dataset.spin) : -1e9; el._s1 = el.dataset.done ? ref(el.dataset.done) : 1e9; });
    Q('[data-caret]').forEach(el => { const c = document.createElement('span'); c.className = 'k-caret'; el.after(c); el._caret = c;
      el._c0 = el.dataset.caret ? ref(el.dataset.caret) : at(el, 'at') - 0.6; el._c1 = el.dataset.caretUntil ? ref(el.dataset.caretUntil) : 1e9; });
  }
  function kitFrame(t) {
    Q('.k-st').forEach(el => { const sv = el.firstChild, arc = sv.querySelector('.k-arc'), ring = sv.querySelector('.k-ring'), dot = sv.querySelector('.k-dot'), tick = sv.querySelector('.k-tick');
      const spin = t >= el._s0 && t < el._s1, q = cubic(clamp((t - el._s1) / 0.3));
      ring.style.opacity = spin ? 1 : 0; arc.style.opacity = spin ? 1 : 0; if (spin) arc.setAttribute('transform', `rotate(${(((t - el._s0) * 2.2) % 1 * 360).toFixed(1)} 15 15)`);
      dot.style.opacity = q.toFixed(3); tick.style.opacity = t >= el._s1 ? 1 : 0; tick.style.strokeDashoffset = (20 * (1 - q)).toFixed(2); });
    Q('[data-caret]').forEach(el => { const c = el._caret, typing = el._full !== undefined && t >= at(el, 'at') && t < at(el, 'at') + el._full.length / parseFloat(el.dataset.cps || 28);
      c.style.opacity = t < el._c0 || t >= el._c1 ? 0 : typing ? 1 : (Math.floor((t - el._c0) / 0.53) % 2 === 0 ? 1 : 0); });
  }
  // ---- ambient chips (data-ambient="drift|orbit", data-amp px, data-period s): chips with text that keep moving around a
  // headline. REEL ONLY, an approved exemption from "text never moves": whole-pixel paths, excluded from G11 on
  // type reel via idleRects; on any other type the lint fails AMBIENT
  function ambientFrame(t) { if (!isReel()) return;
    Q('[data-ambient]').forEach((el, i) => { const A = parseFloat(el.dataset.amp || 10), Pd = parseFloat(el.dataset.period || 6), ph = hsh(i + 5) * 6.283, w = 6.283 * t / Pd + ph;
      const [dx, dy] = el.dataset.ambient === 'orbit' ? [Math.cos(w) * A, Math.sin(w) * A * 0.6] : [Math.sin(w) * A, Math.sin(w * 0.7 + 1.3) * A * 0.5];
      el.style.translate = `${Math.round(dx)}px ${Math.round(dy)}px`; }); }
  // text boxes of a camera layer that holds DOM text (re-built vector UI, no screenshot): the same [x0,y0,x1,y1,text,mx,my]
  // fractions camBoxes reads from OCR, so the text-safe framing (never cut text) applies to motion-graphics UI too
  function domBoxes(el) { const cw = el.offsetWidth, ch = el.offsetHeight; if (!cw || !ch || el.querySelector('img,video')) return null;
    const r0 = el.getBoundingClientRect(), k = r0.width / cw || 1, out = [];
    const walk = n => { for (const c of n.childNodes) { if (c.nodeType === 1) { if (!c.matches('.s-cursor,.s-ripple,svg,canvas')) walk(c); continue; }
      if (c.nodeType !== 3 || !c.textContent.trim()) continue; const rg = document.createRange(); rg.selectNodeContents(c);
      [...rg.getClientRects()].forEach(r => { if (r.width < 1) return; const x0 = (r.left - r0.left) / k / cw, x1 = (r.right - r0.left) / k / cw, hh = (r.bottom - r.top) / k, y0 = (r.top - r0.top) / k + 0.12 * hh, y1 = (r.bottom - r0.top) / k - 0.12 * hh;
        out.push([x0, y0 / ch, x1, y1 / ch, c.textContent.trim().slice(0, 40), Math.max(0.006, 0.25 * hh / cw), Math.max(0.006, 0.25 * hh / ch)]); }); } };
    walk(el); return out.length ? out : null; }

  window.setup = tl => {
    TL = tl; L = {}; B = {}; tl.lines.forEach(l => L[l.id] = l); tl.beats.forEach(b => B[b.id] = b);
    Q('[data-at],[data-on],[data-dim],[data-grow],[data-fill],[data-count],[data-until],[data-draw]').forEach(el => {
      ['at', 'on', 'dim', 'grow', 'fill', 'count', 'until', 'draw'].forEach(a => { if (el.dataset[a]) ref(el.dataset[a]); }); });
    icons(); characters();
    SCENE_OF = {}; scenes().forEach(el => el.dataset.beats.split(',').forEach(b => SCENE_OF[b] = el));
    // headline lead: an element triggered on the exact start of its scene's first line ("b2_0", no word, no offset) enters
    // WITH the scene (transition start, 0.3 s before the voice), so no scene opens on a lone eyebrow
    scenes().forEach(sc => { const b0 = sc.dataset.beats.split(',')[0], l0 = tl.lines.find(l => l.beat === b0); if (!l0) return;
      sc.querySelectorAll('[data-at]').forEach(x => { if (x.dataset.at === l0.id && !x.dataset.d && x.closest('.scene') === sc && sc !== scenes()[0]) x._lead = B[b0].start - 0.3; }); });
    // ghosts: template parts (steps, before/after cards, number columns, slide parts) show at 18% from the scene's start so
    // the incoming frame is composed and the layout never reads top-anchored; data-ghost="0" turns it off, "0.3" sets it
    Q('[data-at]').forEach(x => { const gv = x.dataset.ghost; x._ghost = gv !== undefined ? parseFloat(gv) : 0; });   // no auto-ghosts: reviewers found empty placeholder boxes distracting (No empty placeholders)
    Q('[data-kt]').forEach(splitWords); inkSetup();
    // camera on an INNER layer (a final-pass finding: overshoot): a key placed on a frame (.browser, .phone, .shot,
    // .screen, .vp) used to scale the frame itself, sliding the still over the browser bar and past the frame. The engine moves
    // the keys onto a .cam layer inside the clipping screen, so only the picture moves. Keys on an @word lead it by 0.4 s
    // (critic Camera 5: a push starts 0.3-0.5 s before its word); data-lead="0" turns that off.
    Q('[data-cam]').forEach(el0 => {
      let el = el0;
      // the slides-then-demo handoff (a frame inside .handoff, or data-cam-self) scales the FRAME itself to full bleed so the
      // last slide frame equals the demo's first frame: no inner layer, no lead, no drift, no text-safe move (an earlier final pass:
      // the inner-layer rule had turned the handoff into a push inside a fixed browser and the cut to the demo jumped)
      if (el.closest('.handoff') || el.dataset.camSelf !== undefined) {
        el._self = true; el._keys = JSON.parse(el.dataset.cam).map(k => ({ t: ref(k[0]), s: k[1], fx: k[2], fy: k[3] }));
        const scn = el.closest('.scene'); el._end = scn ? sceneSpan(scn)[1] : TL.total; el._dur = parseFloat(el.dataset.camDur || 1.0); el._drift = 0; return;
      }
      if (el.matches('img,video')) {   // keys on the media itself: wrap it in a .cam layer (one camera model, text-safe)
        const cam = document.createElement('div'); cam.className = 'cam'; el.parentNode.insertBefore(cam, el); cam.appendChild(el);
        ['cam', 'camDur', 'camDrift', 'lead'].forEach(k => { if (el.dataset[k] !== undefined) { cam.dataset[k] = el.dataset[k]; delete el.dataset[k]; } });
        el.style.width = '100%'; el.style.height = '100%'; el = cam;
      } else if (el.matches('.browser,.phone,.shot,.screen,.vp,.bleed')) {
        const host = el.matches('.browser,.phone,.shot') ? (el.querySelector('.screen,.vp') || el) : el;
        const cam = document.createElement('div'); cam.className = 'cam';
        [...host.childNodes].forEach(c => { if (!(c.nodeType === 1 && c.matches('.bar,.src'))) cam.appendChild(c); });
        host.appendChild(cam);
        ['cam', 'camDur', 'camDrift', 'lead'].forEach(k => { if (el.dataset[k] !== undefined) { cam.dataset[k] = el.dataset[k]; if (k !== 'lead') delete el.dataset[k]; } });
        el = cam;
      }
      const shiftCam = !isReel() && !legacyEase() && (el.dataset.camEase || 'shift') === 'shift';
      const lead = (el.dataset.lead || H.dataset.lead) === '0' ? 0 : isReel() ? 0.15 : shiftCam ? 0.5 * parseFloat(el.dataset.camDur || 1.6) : 0.4;
      el._keys = JSON.parse(el.dataset.cam).map(k => ({ t: ref(k[0]) - (/@/.test(String(k[0])) ? lead : 0), s: k[1], fx: k[2], fy: k[3] }));
      const scn = el.closest('.scene'); el._end = scn ? sceneSpan(scn)[1] : TL.total;
      // reel (approved exemption): snappy moves, 0.6 s with an in-out ease by default; elsewhere 1.6 s on the brand Shift curve
      // (data-cam-ease="out" or html data-ease="legacy": the earlier cubic-out with a 0.4 s lead).
      // data-cam-ease="snap" outside a reel fails the CAMFAST lint
      el._ease = el.dataset.camEase || (isReel() ? 'snap' : legacyEase() ? 'out' : 'shift');
      el._dur = parseFloat(el.dataset.camDur || (isReel() ? 0.6 : 1.6)); el._drift = parseFloat(el.dataset.camDrift === undefined ? 0 : el.dataset.camDrift);   // held drift OFF by default (text jitter rule below)
    });
    Q('[data-draw]').forEach(el => { try { el._len = el.getTotalLength(); } catch (e) { el._len = 1000; } el.style.strokeDasharray = el._len; el.style.strokeDashoffset = el._len; });
    // arrow heads ride the tip of their line while it draws on (diagram.py edge(), data-tip; engine.md "Diagram look >
    // Arrows"): the head is never early, never a beat late, and lands exactly at its final transform (the static one)
    Q('.edge [data-tip]').forEach(h => { const p = h.parentNode.querySelector('path.draw'); if (!p) return; let len = 0, L = 18;
      try { len = p.getTotalLength(); L = h.getBBox().width || L; } catch (e) {} h._tip = { p, len, L, base: h.getAttribute('transform') || '' }; });
    Q('[data-fx="type"]').forEach(el => { el._full = el.textContent; });
    // a count-up never re-flows its row (reviewers: "the 31.x% moved to the left abruptly": "8.3%" -> "83.2%" grew the
    // column and the centred row slid): tabular figures, and the slot keeps the final value's width from the start
    Q('[data-count]').forEach(el => { const fin = (el.dataset.pre || '') + parseFloat(el.dataset.v).toFixed(parseInt(el.dataset.dec || 0)) + (el.dataset.suf || '');
      el.style.fontVariantNumeric = 'tabular-nums'; const keep = el.textContent; el.textContent = fin;
      if (getComputedStyle(el).display === 'inline') el.style.display = 'inline-block';
      el.style.minWidth = Math.ceil(el.getBoundingClientRect().width) + 'px'; el.textContent = keep; });
    Q('[data-fit]').forEach(fit);
    scenes().forEach(autoscale);
    iconStrokes();
    settleSetup(); groundSetup(); cursorSetup(); kitSetup();
    // TEXT NEVER JITTERS (reviewers saw "a slight jitter in the text"): nothing that carries text moves or scales
    // continuously. A slow scale re-rasterises text every frame and Chrome snaps glyph runs to whole pixels, so lines creep
    // and jump 1 px at random frames (measured on an earlier draft: 46% of text box-seconds changing; review G11). So: no scene (.kb)
    // drift, no card drift, no .textcard drift, no .bgword drift, no held-screenshot drift by default (a held framing simply
    // holds); idle motion (bob, blink) only on characters and props, in whole device pixels; entrances settle on whole pixels.
    // A held screenshot gets an automatic camera layer (so the text-safe framing below applies to it); it drifts only when
    // the author opts in with data-kbz on a picture WITHOUT text (a photo, an illustration)
    Q('.browser .screen, .phone .screen, .shot .vp').forEach(sc_ => { if (sc_.closest('[data-cam]') || sc_.querySelector('[data-cam]') || sc_.dataset.kb === 'off') return;
      const cam = document.createElement('div'); cam.className = 'cam kbw'; while (sc_.firstChild) cam.appendChild(sc_.firstChild); sc_.appendChild(cam);
      const host = sc_.closest('[data-at]'), scn = sc_.closest('.scene'); const [s0, e0] = sceneSpan(scn);
      const o = (sc_.dataset.kbo || '50% 30%').split(/\s+/).map(v => parseFloat(v) / 100);
      cam.dataset.cam = 'auto'; cam._keys = [{ t: (host ? at(host, 'at') : s0 - 0.3) - 0.01, s: 1, fx: o[0], fy: o[1] }]; cam._dur = 0.01; cam._end = e0;
      cam._drift = sc_.dataset.kbz && e0 - cam._keys[0].t > 3 ? parseFloat(sc_.dataset.kbz) - 1 : 0; });
    // a held .textcard holds still: it is all text (no drift; G11)
    // hotspot labels never run past their frame: a tip that would be clipped flips to the left of its dot
    // (a dot in the right half of its frame gets its tip on the left; the camera push only moves it further out)
    Q('.hotspot .tip').forEach(tp => { const hs = tp.closest('.hotspot'), fr = hs.closest('.screen,.vp,.browser,.shot') || hs.parentElement;
      const a = hs.getBoundingClientRect(), b = fr.getBoundingClientRect(); if (a.left > b.left + b.width / 2 && !hs.classList.contains('r')) hs.classList.add('l'); });
    // text-safe framing (the NEVER rule: "a crop or push never cuts through text"): render.mjs hands the OCR boxes
    // of every product still / clip (window.TEXTBOX, from textsafe.py) and each camera key moves to the nearest framing whose
    // four edges cross no text line (scale within -24% / +12%, the focus kept in the middle 60%); the held drift shrinks
    // until its whole sweep stays clear. A key with no safe framing is kept and the lint prints CUTTEXT.
    // a .cam.tall layer is taller than its frame (a narrow capture of a long page): keys then scroll it as well as push
    Q('[data-cam]').forEach(el => { const fh = el.parentElement ? el.parentElement.clientHeight : 0; el._vh = !el._self && fh && el.offsetHeight > fh + 1 ? fh / el.offsetHeight : 1; });
    Q('[data-cam]').forEach(el => { if (el._self) return; const B_ = camBoxes(el) || domBoxes(el); if (!B_ || !el._keys) return; el._tb = B_;
      el._keys.forEach(k => { const w = safeWin(B_, k.s, k.fx, k.fy, el._vh || 1); if (w) { k.req = [k.s, k.fx, k.fy]; k.s = w[0]; k.fx = w[1]; k.fy = w[2]; } else k.unsafe = true; });
      const kl = el._keys[el._keys.length - 1]; let d = el._drift || 0;
      while (d > 0.004) { let ok = true; for (let i = 1; i <= 6 && ok; i++) { const s_ = kl.s * (1 + d * i / 6); ok = !winCuts(B_, s_, kl.fx, kl.fy, 0.003, el._vh || 1).length; } if (ok) break; d /= 2; }
      // no room to drift inside the frame (a still cropped tight to dense lines): the whole frame drifts instead, so the
      // picture keeps moving and no line is ever cut (the text stays inside its frame)
      const want = el._drift || 0, got = d > 0.004 ? d : 0;
      if (want >= 0.02 && got < want / 2) { el._fr = el.closest('.shot,.browser,.phone,.textcard'); el._fdrift = Math.min(0.05, want - got); }
      el._drift = d > 0.004 ? d : 0; });
    window.camPlan = () => Q('[data-cam]').filter(el => el._keys).map(el => { const sc = el.closest('.scene');
      return { scene: sc ? sc.dataset.beats : '', auto: el.dataset.cam === 'auto', dur: el._dur, end: el._end, drift: el._drift || 0, frameDrift: el._fdrift || 0,
        keys: el._keys.map(k => ({ t: +k.t.toFixed(2), s: +k.s.toFixed(3), fx: +k.fx.toFixed(3), fy: +k.fy.toFixed(3), moved: !!k.req, unsafe: !!k.unsafe })) }; });
    // where idle motion is allowed (characters, props, [data-idle] illustrations) at each time: review G11 (text stability)
    // skips OCR'd text inside these boxes (Chip's name tag bobs with Chip, on whole pixels). Stage px = render px.
    window.idleRects = ts => { const st = document.getElementById('stage').getBoundingClientRect();
      return ts.map(t => { window.render(t); const rects = [];
        Q('.char[data-char],i.prop[data-prop],[data-idle]' + (isReel() ? ',[data-ambient]' : '')).forEach(el => { const r = el.getBoundingClientRect();
          if (r.width < 2 || r.height < 2 || (el.checkVisibility && !el.checkVisibility({ opacityProperty: true, visibilityProperty: true }))) return;
          rects.push([Math.round(r.left - st.left), Math.round(r.top - st.top), Math.round(r.width), Math.round(r.height)]); });
        return { t, rects }; }); };
    // rail numbers: a scene's own data-n (a clock time, a step name) is kept; only unlabelled scenes are numbered
    scenes().forEach((el, i) => { if (el.dataset.n === undefined || el.dataset.nAuto) { el.dataset.n = String(i + 1).padStart(2, '0'); el.dataset.nAuto = '1'; } });
    H.style.setProperty('--scenes', scenes().length);
    VIDS = Q('video[data-sync]'); VIDS.forEach(v => { v.muted = true; v.pause(); v.preload = 'auto'; });
    OUTRO_BEATS = new Set(); Q('.scene.vcard').forEach(el => { if (/\bo-(ink|light|pill|wordmark|loop)\b/.test(el.className) && !el.dataset.caps) el.dataset.beats.split(',').forEach(b => OUTRO_BEATS.add(b)); });
    CH = {}; const mode = H.dataset.caps || 'box'; const bt = (window.BEATS || {}).beats || [];
    if (mode !== 'none') tl.lines.forEach(l => { CH[l.id] = chunkLine(l, mode);
      const bl = ((bt.find(b => b.id === l.beat) || { lines: [] }).lines[parseInt(l.id.split('_').pop())]) || {};
      const sc = SCENE_OF[l.beat], hw = sc ? headWords(sc) : new Set();
      CH[l.id].forEach(c => { c.hide = !!bl.nocap || (sc && sc.dataset.dupcap !== 'keep' && dupShare(c.ix.map(i => l.capw[i]), hw) >= 0.6); });
      // a duplicate chunk between two shown chunks of the same line stays: hiding it mid-sentence makes the pill blink off
      // and back on (review G3 reads that as an unexplained change, a viewer reads it as a glitch). Only a leading or
      // trailing run of duplicate chunks is dropped.
      const shown = CH[l.id].map((c, k) => c.hide ? -1 : k).filter(k => k >= 0);
      if (shown.length) CH[l.id].forEach((c, k) => { if (c.hide && !bl.nocap && k > shown[0] && k < shown[shown.length - 1]) { c.hide = false; c.kept = true; } }); });
    // the scene push (1.03, or the kinetic punch-ins up to 1.08) may not carry content out of the scene's content box: a
    // tall product card grew into the caption band (lint CAPOVER). Each scene's cap = what its settled ink allows (>= 1).
    { const stR = document.getElementById('stage').getBoundingClientRect();
      scenes().forEach(sc => { const kb = sc.querySelector(':scope > .kb'); if (!kb) return; kb.style.transform = 'none';
        const cs = getComputedStyle(sc), top = stR.top + parseFloat(cs.paddingTop) - 12, bot = stR.bottom - parseFloat(cs.paddingBottom) + 12;
        const kr = kb.getBoundingClientRect(); let a = Infinity, b = -Infinity;
        kb.querySelectorAll(':scope > *').forEach(c => { const r = c.getBoundingClientRect(); if (!r.height) return; a = Math.min(a, r.top); b = Math.max(b, r.bottom); });
        if (!(b > a)) return; const cy = kr.top + kr.height / 2;
        const zt = a < cy ? (cy - top) / (cy - a) : Infinity, zb = b > cy ? (bot - cy) / (b - cy) : Infinity;
        sc._kbMax = Math.max(1, Math.min(1.08, zt, zb)); kb.style.transform = ''; }); }
    blockLead();
    // brand stagger (references/brand-motion.md: 80-120 ms between elements entering together, in reading order).
    // data-cascade on a parent: its direct children with data-at enter one step apart in DOM order (value = step in s,
    // default 0.1, clamped 0.08-0.12; data-cascade="0" turns the automatic cascade off for that parent). Automatic: peers
    // (same parent, tag and first class: cards in a row, list items, diagram nodes) that would enter at the same instant
    // cascade 0.1 s apart in DOM order. Exempt: frame 0 of the video (the intro builds whole, HOOK), logos, draw-on edges,
    // and kinetic words (they follow the voice)
    Q('[data-cascade]').forEach(p => { const v = parseFloat(p.dataset.cascade); if (v === 0) return; const st = Math.min(0.12, Math.max(0.08, v || 0.1)); let i = 0;
      [...p.children].forEach(c => { if (c.dataset && c.dataset.at) c._cas = i++ * st; }); });
    { const peers = new Map();
      Q('[data-at]').forEach(el => { const p = el.parentNode; if (el._cas !== undefined || (p.dataset && p.dataset.cascade !== undefined)) return;
        if (el.closest('.logo,.logo-bug,.logo-top,.logo-slot,#cap,.char,.edge') || el.matches('[data-draw],[data-kt]')) return;
        const t0 = at(el, 'at'); if (!(t0 > 0.05)) return;
        const key = el.tagName + '.' + ((el.getAttribute('class') || '').trim().split(/\s+/)[0] || '') + '@' + t0.toFixed(3);
        if (!peers.has(p)) peers.set(p, new Map()); const kg = peers.get(p); if (!kg.has(key)) kg.set(key, []); kg.get(key).push(el); });
      peers.forEach(kg => kg.forEach(list => { if (list.length > 1) list.forEach((el, i) => { el._cas = i * 0.1; }); })); }
    window.LOOP = H.dataset.loop === '1' ? Math.min(0.6, Math.max(0.3, tl.total - (B[tl.beats[tl.beats.length - 1].id] || { end: tl.total }).end + 0.3)) : 0;
    return true;
  };

  // the caption blocks as shown (review.py G5 reads this instead of re-implementing the chunker)
  window.capPlan = () => { const out = [], mode = H.dataset.caps || 'box'; if (mode === 'none') return out;
    TL.lines.forEach(l => { if (OUTRO_BEATS.has(l.beat)) return; const ch = CH[l.id] || [];
      ch.forEach((c, k) => { if (c.hide) return; const b = k < ch.length - 1 ? ch[k + 1].s - 0.05 : l.start + l.dur + 0.3;
        out.push({ cap: c.ix.map(i => l.capw[i]).join(' '), a: c.s - 0.05, b, line: l.id, mode, words: c.ix.length, lone: l.capw.length === 1, kept: !!c.kept }); }); });
    return out; };
  // Pacing + safe-zone lint. Pacing: anything settling < hold s before its scene leaves reads as "cut". Safe: settled text
  // outside the format's safe box (9:16: y 285..1520) is covered by platform UI. Callouts over 10 words are flagged.
  window.lint = (hold = 1.6) => {
    const out = [], sc = scenes();
    // CONTENTS (design pass): an entrance on a display:contents box animates nothing (it has no box, so its
    // opacity never reaches its children): the three answers of a grid row showed from the scene's first frame. Put the
    // trigger on the children instead.
    Q('[data-at],[data-on],[data-dim],[data-until]').forEach(x => { if (getComputedStyle(x).display === 'contents') out.push(`CONTENTS ${(x.className || x.tagName).toString().trim()} "${x.textContent.trim().slice(0, 30)}": an entrance on a display:contents element never hides its children; put data-at on each child`); });
    sc.forEach((el, i) => {
      const [, e, ids] = sceneSpan(el), last = i === sc.length - 1, end = e - 0.3;
      el.querySelectorAll('[data-at],[data-grow],[data-count],[data-kt],[data-draw]').forEach(x => {
        if (x.dataset.at === 'hook') return;
        // a montage (items marked data-montage): items replaced in turn on their words, ~1-1.5 s
        // each, then a settled frame that shows them all again (a labelled grid). Nothing is "cut" from the viewer, so the
        // hold applies to that final frame (checked below, MONTAGE), and each item needs >= 0.6 s to be read at all
        if (x.closest('[data-montage]')) return;
        const a = x.dataset.at ? at(x, 'at') + 0.45 : x.dataset.grow ? at(x, 'grow', 'gd') + 1.1 : x.dataset.count ? at(x, 'count', 'cd') + 1.1
          : x.dataset.draw ? at(x, 'draw', 'wd') + 0.9 : Math.max(...[...x.querySelectorAll('.ktw')].map(w => +w.dataset.t)) + 0.3;
        const stop = x.dataset.until ? ref(x.dataset.until, x.dataset.ud) : (last ? TL.total : end);
        const label = (x.textContent || x.tagName).trim().replace(/\s+/g, ' ').slice(0, 48);
        if (stop - a < hold) out.push(`${ids.join('+')}: "${label}" settles ${a.toFixed(1)}s, gone ${stop.toFixed(1)}s (${(stop - a).toFixed(1)}s on screen)`);
      });
      el.querySelectorAll('.callout,.hotspot .tip').forEach(x => { const n = x.textContent.trim().split(/\s+/).length; if (n > 10) out.push(`${ids.join('+')}: callout "${x.textContent.trim().slice(0, 40)}" has ${n} words (max 10)`); });
      // MONTAGE: each item on screen >= 0.6 s (settled, i.e. after its 0.3 s entrance), and after the last item leaves, a settled
      // frame outside the montage (the grid that shows them all) holds >= hold s before the scene leaves
      const mi = [...el.querySelectorAll('[data-montage][data-at]')];
      if (mi.length) {
        let lastStop = 0;
        mi.forEach(x => { const a = at(x, 'at'), stop = x.dataset.until ? ref(x.dataset.until, x.dataset.ud) : (last ? TL.total : end); lastStop = Math.max(lastStop, stop);
          if (stop - a < 0.6) out.push(`MONTAGE ${ids.join('+')}: "${(x.textContent || '').trim().slice(0, 30)}" is on screen ${(stop - a).toFixed(1)}s (min 0.6 s per montage item)`); });
        // the settled frame enters after the montage starts (a grid after the last item, or an overlay such as an iris that
        // opens over the last item, such as a closing wall) and holds >= hold s from the later of its settling and the
        // last item leaving
        const first = Math.min(...mi.map(x => at(x, 'at')));
        const fin = [...el.querySelectorAll('[data-at]')].filter(y => !y.closest('[data-montage]') && !y.querySelector('[data-montage]') && at(y, 'at') > first + 0.05);
        const ok = fin.some(y => { const a = at(y, 'at') + 0.45, stop = y.dataset.until ? ref(y.dataset.until, y.dataset.ud) : (last ? TL.total : end); return a <= lastStop + 0.6 + hold && stop - Math.max(a, lastStop) >= hold; });
        if (!ok) out.push(`MONTAGE ${ids.join('+')}: no settled frame after the montage (its last item leaves ${lastStop.toFixed(1)}s): end on a grid or summary that shows every item for >= ${hold} s`);
      }
    });
    // COUNTFROM: a count-up starts from 0 or its number appears whole, never from another figure
    Q('[data-count][data-from]').forEach(x => out.push(`COUNTFROM "${(x.closest('.ui-stat,.kpi,.bn-col,.part') || x).textContent.trim().replace(/\s+/g, ' ').slice(0, 40)}": data-from="${x.dataset.from}" on a count-up; each number is its own element: count it from 0 (with a bar growing beside it) or show it whole`));
    // HOLD (reel; reviewers noticed "a longish pause around 20 seconds"): no stretch > 2 s without a visual change, each
    // change counted over its own duration, except the closing card's hold (the last scene). review.py G7 measures the render.
    if (isReel()) { const iv = [], last = sc.length ? sceneSpan(sc[sc.length - 1])[0] : TL.total, add = (a, d) => { if (isFinite(a)) iv.push([a, a + d]); };
      sc.forEach(el => add(sceneSpan(el)[0], 0.4));
      Q('[data-at]').forEach(x => { if (x.dataset.at === 'hook') return; add(at(x, 'at'), x.dataset.fx === 'type' ? (x._full || '').length / parseFloat(x.dataset.cps || 14) : parseFloat(x.dataset.dur || 0.45)); });
      Q('[data-on]').forEach(x => add(at(x, 'on', 'od'), 0.4)); Q('[data-dim]').forEach(x => add(at(x, 'dim', 'dd'), 0.5));
      Q('[data-count]').forEach(x => add(at(x, 'count', 'cd'), 1.1)); Q('[data-grow]').forEach(x => add(at(x, 'grow', 'gd'), 1.1));
      Q('[data-fill]').forEach(x => add(at(x, 'fill', 'fd'), parseFloat(x.dataset.dur || 1.1))); Q('[data-draw]').forEach(x => add(at(x, 'draw', 'wd'), parseFloat(x.dataset.dur || 0.9)));
      Q('[data-until]').forEach(x => { try { add(ref(x.dataset.until, x.dataset.ud), 0.35); } catch (e) {} });
      Q('[data-cam]').forEach(x => (x._keys || []).forEach(k => add(k.t - 0.15, 0.6)));
      Q('.ktw').forEach(w => add(+w.dataset.t, 0.3));
      Q('.s-cursor').forEach(c => { (c._keys || []).forEach((k, i) => { if (i) add(k.t - 1.1, 1.1); if (k.a === 'click') add(k.t, 0.45); }); add(c._from, 0.2); if (isFinite(c._to)) add(c._to, 0.25); });
      iv.sort((a, b) => a[0] - b[0]); let end = 0;
      iv.forEach(([a, b]) => { if (a > last) return; if (a - end > 2.05) out.push(`HOLD ${end.toFixed(1)}-${a.toFixed(1)}s: ${(a - end).toFixed(1)}s with no visual change (reel: 2 s at most outside the closing card; move the cursor to the next named thing, light parts in sequence on the beat, or tighten the timing)`); end = Math.max(end, b); });
      if (last - end > 2.05) out.push(`HOLD ${end.toFixed(1)}-${last.toFixed(1)}s: ${(last - end).toFixed(1)}s with no visual change before the closing card (reel: 2 s at most)`); }
    // something must change on screen at least every 3 s on shorts (STATIC) and every 8 s elsewhere (STILL: with the drifts
    // gone, a held scene is truly still; critic Pacing caps a still stretch > 8 s at 3): a scene, an entrance, a kinetic word,
    // a highlight, a count, a grow, a draw, a camera key, a character's pose change (its idle bob does not count)
    { const shortsS = H.dataset.style === 'short-vertical' || (FMT === '9x16' && H.dataset.motion === 'kinetic');
      const ev = [0];
      sc.forEach(el => ev.push(sceneSpan(el)[0]));
      Q('[data-at]').forEach(x => { if (x.dataset.at !== 'hook') ev.push(at(x, 'at')); });
      Q('[data-on]').forEach(x => ev.push(at(x, 'on', 'od'))); Q('[data-dim]').forEach(x => ev.push(at(x, 'dim', 'dd')));
      Q('[data-cam]').forEach(x => (x._keys || []).forEach(k => ev.push(k.t)));
      Q('.ktw').forEach(w => ev.push(+w.dataset.t));
      ['grow', 'count', 'fill', 'draw', 'until'].forEach(k => Q(`[data-${k}]`).forEach(x => { try { ev.push(ref(x.dataset[k])); } catch (e) {} }));
      Q('.char[data-char]').forEach(c => (c._poses || []).forEach(q => ev.push(q.t + 0.2)));
      Q('.s-cursor').forEach(c => (c._keys || []).forEach(k => ev.push(k.t))); Q('.k-st').forEach(e => ev.push(e._s0, e._s1));
      Q('video[data-sync]').forEach(v => { const a = ref(v.dataset.sync, v.dataset.vd); for (let u = a; u < TL.total; u += 1) ev.push(u); });
      if (H.dataset.motion === 'kinetic' && H.dataset.punch === '1') sc.forEach(el => { const [s, e] = sceneSpan(el); TL.lines.filter(l => l.start > s + 0.2 && l.start < e).forEach(l => ev.push(l.start)); });
      if (window.LOOP) ev.push(TL.total - window.LOOP);   // the loop tail back to frame 0 is a visual change
      const ts = ev.filter(x => x >= 0 && x <= TL.total).sort((a, b) => a - b); ts.push(TL.total);
      const lim = shortsS ? 3.05 : 8.05; for (let k = 1; k < ts.length; k++) if (ts[k] - ts[k - 1] > lim) out.push(shortsS ? `STATIC ${ts[k - 1].toFixed(1)}-${ts[k].toFixed(1)}s: ${(ts[k] - ts[k - 1]).toFixed(1)}s with no visual change (shorts: one every 2-3 s; add a beat, a kinetic line, a cut or a clip)` : `STILL ${ts[k - 1].toFixed(1)}-${ts[k].toFixed(1)}s: ${(ts[k] - ts[k - 1]).toFixed(1)}s with nothing new on screen (drifts are gone, so a held scene is still: reveal what the voice names as it names it, a highlight, a pose, a cut)`);
    }
    // safe zone: render each scene settled and measure visible text boxes (skip .bleed, .bgword and framed screenshots)
    const [l0, t0, r0, b0] = SAFE, st = document.getElementById('stage').getBoundingClientRect();
    sc.forEach(el => {
      const [, e, ids] = sceneSpan(el); window.render(Math.max(0, e - 0.6));
      el.style.transform = ''; el.querySelectorAll('.kb').forEach(k => k.style.transform = 'none');   // measure the settled layout
      el.querySelectorAll('h1,h2,h3,p,li,.kicker,.kpi,.body,.callout,.lower3,.chip,.ttl,.cta,[data-kt],.safe,.vl,.label,.bn-n,.bn-l,.fx-l,.ba-v,.tag').forEach(x => {
        if (x.closest('.bleed,.bgword,.browser,.phone,.shot,.pane,.term')) return;
        let vis = x; while (vis && vis !== el) { if (parseFloat(getComputedStyle(vis).opacity) < 0.5) return; vis = vis.parentElement; }
        const rg = document.createRange(); rg.selectNodeContents(x); const r = rg.getBoundingClientRect(); if (!r.width || !r.height) return;
        const L_ = r.left - st.left, T_ = r.top - st.top, R_ = r.right - st.left, B_ = r.bottom - st.top;
        if (L_ < l0 - 2 || T_ < t0 - 2 || R_ > r0 + 2 || B_ > b0 + 2) out.push(`SAFE ${ids.join('+')}: "${x.textContent.trim().slice(0, 36)}" at [${L_ | 0},${T_ | 0},${R_ | 0},${B_ | 0}] outside safe box [${SAFE}]`);
      });
    });
    // CAPS: stroke captions (white + ink outline) over a light ground read as meme text: box (the ink pill) on light themes
    if ((H.dataset.caps || '') === 'stroke') { const lum = c => { const m = (c || '').match(/[\d.]+/g); if (!m) return 0; const [r, g, b] = m.slice(0, 3).map(Number); return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255; };
      const bg = lum(getComputedStyle(document.getElementById('stage')).backgroundColor);
      if (H.dataset.theme === 'contrast') out.push('CAPS stroke captions on the primary (contrast) ground: the ink outline reads as a black border; use data-caps="plain" (white body face, no outline)');
      if (bg > 0.6) out.push(`CAPS stroke captions on a light ground (stage background luminance ${bg.toFixed(2)}): use data-caps="box" (ink pill, white body face) on light themes; stroke only on dark grounds or footage`); }
    return out.concat(window.layoutLint(), window.composeLint(), window.hookLint(), window.camLint(), window.textLint(), window.boxLint(), window.edgeLint(), window.diagramLint(), window.lookLint(), window.motionLint());
  };

  // Composition + reading-order lint (design pass, references/critic.md rows Pacing / Format fit / Legibility):
  //   HEAD     a content scene must show its headline or focal visual by its first line's start + 0.3 s (no lone eyebrow)
  //   SPARSE   a truly empty scene: settled content covers < 20% of the safe box, or only a headline / eyebrow shows
  //            (restraint pass: calm scenes at 45-60% are right; data-sparse-ok on a scene to accept)
  //   FOCAL    (advisory NOTE) an explainer scene with text only: consider one restrained visual; a calm statement is fine
  //   CAPOVER  a shown caption overlaps visible content
  //   DUPCAP   a shown caption repeats words already on screen as a headline (the engine hides those; this is the net)
  window.layoutLint = () => {
    const out = [], sc = scenes(), [l0, t0, r0, b0] = SAFE, safeA = (r0 - l0) * (b0 - t0);
    const shorts = H.dataset.style === 'short-vertical';
    const appear = (x, scn) => { let a = sceneSpan(scn)[0] - 0.3 + 0.45, v = x;
      while (v && v !== scn) { if (v.dataset && v.dataset.at && v.dataset.at !== 'hook') a = Math.max(a, at(v, 'at') + parseFloat(v.dataset.dur || 0.45));
        if (v.dataset && v.dataset.kt) a = Math.max(a, Math.max(...[...v.querySelectorAll('.ktw')].map(w => +w.dataset.t)) + 0.35); v = v.parentElement; }
      return a; };
    let typeScenes = 0;
    sc.forEach((el, i) => {
      if (!contentScene(el)) return;
      const [s, e, ids] = sceneSpan(el), lf = TL.lines.find(l => l.beat === ids[0]);
      if (i > 0 && lf) {
        const c = [...el.querySelectorAll(HEADSEL + ',' + VISUAL + ',.bullets li,.body,p')].filter(x => !x.closest('.bgword,.hotspot') && !x.matches('.chip'));
        const first = c.length ? Math.min(...c.map(x => appear(x, el))) : Infinity;
        if (first > lf.start + 0.3 + 1e-3) out.push(`HEAD ${ids.join('+')}: nothing but an eyebrow until ${first.toFixed(2)}s; the voice starts at ${lf.start.toFixed(2)}s (trigger the headline on "${lf.id}" so it enters with the scene)`);
      }
      // HEADONLY: while the voice speaks, the scene shows nothing but its eyebrow / headline for > 2 s (an early proof: "Share
      // of answers right" over an empty card for 6 s while the voice described the setup). HEAD passes such a scene (the
      // headline is there) and SPARSE measures only the settled frame, so this samples every 0.1 s of spoken time. Fix: a
      // focal visual of what the line says, entering on its words (data-headonly-ok on the scene accepts).
      if (el.dataset.headonlyOk === undefined) {
        const spoken = TL.lines.filter(l => ids.includes(l.beat)); let run = 0, worst = 0, wt = 0, gap = 0;
        for (let t = s; t < e; t += 0.1) {
          if (!spoken.some(l => t >= l.start && t < l.start + l.dur)) { if ((gap += 0.1) > 0.6) run = 0; continue; }
          gap = 0; window.render(t);
          const body = inkRects(el, true).filter(r => !r.el.closest(HEADSEL + ',.kicker,.kick,.eyebrow,.ey'));
          if (body.length) { run = 0; continue; }
          run += 0.1; if (run > worst) { worst = run; wt = t; }
        }
        if (worst > 2) out.push(`HEADONLY ${ids.join('+')}: only the eyebrow / headline shows for ${worst.toFixed(1)} s of speech (until ${wt.toFixed(1)}s): give what the voice says a focal visual that enters on its words (icon chip, grid, step, number; assets/scenes/)`);
      }
      window.render(Math.max(0, e - 0.6));
      el.querySelectorAll('.kb').forEach(k => k.style.transform = 'none');
      const rs = inkRects(el, true), u = union(rs);
      const cov = u ? Math.max(0, Math.min(u.r, r0) - Math.max(u.l, l0)) * Math.max(0, Math.min(u.b, b0) - Math.max(u.t, t0)) / safeA : 0;
      const bodyInk = rs.filter(r => !r.el.closest(HEADSEL + ',.kicker,.kick,.eyebrow,.ey'));
      if ((cov < 0.2 || !bodyInk.length) && el.dataset.sparseOk === undefined) out.push(`SPARSE ${ids.join('+')}: an empty scene: settled content covers ${(cov * 100).toFixed(0)}% of the safe box${bodyInk.length ? '' : ', headline only'} (add what the voice says as a restrained visual; 45-60% is the calm target, never fill for its own sake)`);
      // EARLY: late elements (chips, a closing line) keep their layout space from frame 1, so for most of the scene the
      // visible block sits high or low (a critic note: "top-anchored, 45% empty below"); measured at 30% of the scene's span
      if (u && el.dataset.earlyOk === undefined && e - s > 3) {
        window.render(s + 0.3 * (e - s)); el.querySelectorAll('.kb').forEach(k => k.style.transform = 'none');
        const u0 = union(inkRects(el, true, 0.15));
        if (u0) { const late = Math.max(0, u.b - u0.b) + Math.max(0, u0.t - u.t), cy0 = (u0.t + u0.b) / 2, cyS = (t0 + b0) / 2;
          if (late > 0.25 * (u.b - u.t) && Math.abs(cy0 - cyS) > 0.12 * (b0 - t0)) out.push(`EARLY ${ids.join('+')}: for the first 30% of the scene the visible content sits ${cy0 < cyS ? 'high' : 'low'} (centre y ${cy0 | 0} vs safe centre ${cyS | 0}): later elements reserve ${late | 0} px. Let them enter with the scene or position them absolutely (data-early-ok accepts)`); }
      }
      const hasV = rs.some(r => r.el.closest(VISUAL));
      if (!hasV && !shorts) { if (el.dataset.focal === 'type' && ++typeScenes <= 1) return; out.push(`NOTE FOCAL ${ids.join('+')}: text only; a restrained visual may help (a calm statement is fine)`); }
    });
    const plan = window.capPlan();
    plan.forEach(c => { const l = TL.lines.find(x => x.id === c.line), scn = SCENE_OF[l.beat]; if (!scn) return;
      const share = dupShare(c.cap.split(/\s+/), headWords(scn));
      if (share >= 0.6 && !c.kept) out.push(`DUPCAP ${c.line} "${c.cap}": ${(share * 100) | 0}% of its words are already on screen (cap a shorter remainder, or "nocap": true)`);
      const tm = Math.min(c.b - 0.05, c.a + 0.6); window.render(tm);
      const pill = document.querySelector('#cap .pill'); if (!pill) return; const st = document.getElementById('stage').getBoundingClientRect(), pr = pill.getBoundingClientRect();
      const P = { l: pr.left - st.left - 6, t: pr.top - st.top - 6, r: pr.right - st.left + 6, b: pr.bottom - st.top + 6 };
      const hit = inkRects(scn, true).find(r => r.l < P.r && r.r > P.l && r.t < P.b && r.b > P.t && !r.el.closest('.bleed'));
      if (hit) out.push(`CAPOVER ${c.line} at ${tm.toFixed(1)}s: caption "${c.cap.slice(0, 30)}" overlaps "${(hit.el.textContent || hit.el.className).trim().slice(0, 30)}" (move content up, shrink it, or raise the band)`);
    });
    return out;
  };

  // COMPOSE (reviewers on an early scene: "there is a lot of blank space. we should spend some time on design"; the
  // answer is composition, not scale: a later zoom-up round was a regression). Measured on each 16:9 content scene's settled frame:
  // the ink of the scene (text lines, pictures, the drawn shapes of an SVG, Chip's drawn rig, painted cards; never the
  // header, caption or logo) must span the safe frame like the baseline explainers do:
  //   width  >= 80% of the safe width     (every scene of a liked concept explainer 82-100%; a weak draft 41-71%)
  //   height >= 50% of the safe height    (liked explainer 52-84%)
  //   focal  >= 25% of the safe area: the bbox of everything but the eyebrow / headline (liked explainer 26-77%; weak 18%)
  // A scene that fails is a small block in a corner with leftover emptiness: compose it with a layout template
  // (assets/layouts/compose/: stage = headline over a full-width set, split = text column + visual, diagram = one SVG
  // across the width, chart = bars with Chip beside them), at the baseline type scale (never grow fonts to fill).
  // data-compose-ok on a scene accepts (a deliberate calm one-liner; say why in a comment). 9:16, 1:1 and 4:5 have their
  // own rules (BAND, auto-fit) and are not measured. window.composeStats() returns the numbers per scene.
  const CMP = { w: 0.80, h: 0.50, a: 0.25 };
  function composeRects(root) {
    const out = [], st = document.getElementById('stage').getBoundingClientRect();
    const vis = el => { for (let v = el; v && v !== root.parentElement; v = v.parentElement) { const cs = getComputedStyle(v); if (parseFloat(cs.opacity) < 0.5 || cs.visibility === 'hidden' || cs.display === 'none') return false; } return true; };
    const add = (r, el) => { if (r.width > 1 && r.height > 1) out.push({ l: r.left - st.left, t: r.top - st.top, r: r.right - st.left, b: r.bottom - st.top, el }); };
    const walk = el => {
      if (el.matches('header,#cap,.bgword,.logo-bug,.logo-top,.logo-slot,.vcard .big,.g-mosaic,.g-grid,.g-glow,.s-ripple')) return;
      if (el.matches('.char')) { const rig = el.querySelector('.ch-rig,.m-body'); if (vis(el)) add((rig || el).getBoundingClientRect(), el); return; }
      if (el.matches('img,video,canvas,.ic,.focal-v,.prop')) { if (vis(el)) add(el.getBoundingClientRect(), el); return; }
      if (el instanceof SVGElement && el.matches('rect,path,text,circle,ellipse,line,polyline,polygon,image,use')) { if (vis(el)) add(el.getBoundingClientRect(), el); return; }
      if (!(el instanceof SVGElement) && !el.matches('.scene,.kb')) { const cs = getComputedStyle(el), bg = cs.backgroundColor;
        if (((parseFloat(cs.borderTopWidth) > 0.5 && cs.borderTopStyle !== 'none') || (bg && !/rgba\([^)]*,\s*0\)$/.test(bg) && bg !== 'transparent')) && vis(el)) add(el.getBoundingClientRect(), el); }
      for (const c of el.childNodes) { if (c.nodeType === 3 && c.textContent.trim()) { if (vis(el)) { const rg = document.createRange(); rg.selectNodeContents(c); add(rg.getBoundingClientRect(), el); } } else if (c.nodeType === 1) walk(c); }
    };
    walk(root); return out;
  }
  window.composeStats = () => {
    const [l0, t0, r0, b0] = SAFE, W = r0 - l0, Hh = b0 - t0, res = [];
    const clip = u => u && { l: Math.max(u.l, l0), t: Math.max(u.t, t0), r: Math.min(u.r, r0), b: Math.min(u.b, b0) };
    scenes().forEach(el => { if (!contentScene(el)) return; const [, e, ids] = sceneSpan(el); window.render(Math.max(0, e - 0.6));
      el.querySelectorAll('.kb').forEach(k => k.style.transform = 'none');
      const rs = composeRects(el), u = clip(union(rs)), f = clip(union(rs.filter(r => !r.el.closest(HEADSEL + ',.kicker,.kick,.eyebrow,.ey'))));
      res.push({ id: ids.join('+'), w: u ? (u.r - u.l) / W : 0, h: u ? (u.b - u.t) / Hh : 0, a: f ? Math.max(0, f.r - f.l) * Math.max(0, f.b - f.t) / W / Hh : 0, ok: el.dataset.composeOk !== undefined }); });
    return res;
  };
  // EDGE (the arrow spec, engine.md "Diagram look > Arrows"; reviewers found long arrows "very long and not
  // aesthetic"). On every scene's settled frame (end - 0.6 s), each arrow (an svg .edge with a head .ah):
  //   ends     starts and ends 8-24 px off a box (the 12 px air): never inside a box, never touching, never stopping short
  //            in open space (a free end lands within 24 px of a box or a panel)
  //   cross    never passes through a box it does not connect
  //   long     path <= 480 px (bus 960), <= 1.6 x the clear gap between the two boxes (+24 px air) and <= 2.2 x the
  //            mean long side of the boxes it joins (a longer one wants a re-layout: closer boxes, a spanning root, a bus)
  //   fan      no two arrows to different places leave (or land on) the same point: spread the anchors (diagram.py does)
  // Box = a .node / .card / .hero / .callout / .q rect, a .cyl, a table, an opaque pill, a look primitive's host (.hb: a
  // disc, page, slot, tile, unit stack, scale row label, tree ...; a product card's rect); panels count for free ends only.
  // data-edge-ok on a scene accepts (say why in a comment).
  window.edgeLint = () => { const out = [];
    const SOLID = '.node rect,.card rect,.hero rect,.callout rect,.q rect,.cyl,.tbl2 .tb,.pill:not(.lbl) rect,.hb,.pcard > rect.bc', PANEL = '.panel rect';   // .hb: a look primitive's host box (diagram.py)
    scenes().forEach(sc => { if (sc.dataset.edgeOk !== undefined || sc.classList.contains('vcard')) return;
      const all = [...sc.querySelectorAll('svg .edge')].filter(g => g.querySelector('.ah')); if (!all.length) return;
      const [, e, ids] = sceneSpan(sc); window.render(Math.max(0, e - 0.6)); const id = ids.join('+');
      const shown = el => { for (let v = el; v && v !== sc; v = v.parentElement) if (parseFloat(getComputedStyle(v).opacity) < 0.5 || getComputedStyle(v).visibility === 'hidden') return false; return true; };
      const recs = [], st0 = document.getElementById('stage').getBoundingClientRect();
      // every box of the scene in stage px (an arrow in an overlay svg still knows the card under it)
      const R = el => { const r = el.getBoundingClientRect(); return { l: r.left - st0.left, t: r.top - st0.top, r: r.right - st0.left, b: r.bottom - st0.top, el }; };
      const B = { solid: [...sc.querySelectorAll('svg ' + SOLID.split(',').join(',svg '))].filter(x => !x.closest('.edge') && shown(x)).map(R).filter(b => b.r - b.l > 20 && b.b - b.t > 16),
        panel: [...sc.querySelectorAll('svg .panel rect')].filter(shown).map(R) };
      all.filter(shown).forEach(g => { const m = g.getScreenCTM(), k = m ? Math.hypot(m.a, m.b) : 1;   // the edge's own CTM: a fitted / scaled group maps too
        const px = q => { const pt = new DOMPoint(q.x, q.y).matrixTransform(m); return { x: pt.x - st0.left, y: pt.y - st0.top }; };
        const p = g.querySelector('path'); if (!p) return; let len = 0; try { len = p.getTotalLength(); } catch (x) { return; }
        let S, T; const de = (g.dataset.e || '').split(',').map(Number);
        if (de.length === 4 && de.every(isFinite)) { S = px({ x: de[0], y: de[1] }); T = px({ x: de[2], y: de[3] }); } else { S = px(p.getPointAtLength(0)); T = px(p.getPointAtLength(len)); }
        const dist = (q, b) => { const ins = q.x > b.l && q.x < b.r && q.y > b.t && q.y < b.b; if (ins) return -Math.min(q.x - b.l, b.r - q.x, q.y - b.t, b.b - q.y);
          return Math.hypot(Math.max(b.l - q.x, 0, q.x - b.r), Math.max(b.t - q.y, 0, q.y - b.b)); };
        const near = q => { let best = null; B.solid.forEach(b => { const d = dist(q, b); if (!best || Math.abs(d) < Math.abs(best.d)) best = { b, d }; });
          B.panel.forEach(b => { const d = dist(q, b); if (d >= 0 && (!best || d < Math.abs(best.d))) best = { b, d, panel: true }; }); return best; };
        const nm = b => { const t = (b.el.closest('g') || b.el).textContent.trim().replace(/\s+/g, ' ').slice(0, 24); return t ? `"${t}"` : b.el.closest('g') ? '.' + String(b.el.closest('g').className.baseVal || 'box').split(' ')[0] : 'a box'; };
        const ns = near(S), nt = near(T), lbl = `${ns ? nm(ns.b) : '?'} -> ${nt ? nm(nt.b) : '?'}`;
        const bus = g.dataset.route === 'bus'; recs.push({ g, S, T, lbl, k: 1, bus, sb: ns && !ns.panel ? ns.b.el : null, tb: nt && !nt.panel ? nt.b.el : null });
        [['starts', ns, 24], ['ends', nt, 24]].forEach(([w, n, far]) => { if (!n) { out.push(`EDGE ${id}: ${lbl} ${w} with no box near it (a free end in open space)`); return; }
          if (n.d < -1) out.push(`EDGE ${id}: ${lbl} ${w} inside ${nm(n.b)} (${(-n.d).toFixed(0)} px in): anchor it on the box side, 12 px off`);
          else if (n.d < 7.5) out.push(`EDGE ${id}: ${lbl} ${w} ${n.d.toFixed(0)} px from ${nm(n.b)} (touching): keep 12 px of air`);
          else if (n.d > far) out.push(`EDGE ${id}: ${lbl} ${w} ${n.d.toFixed(0)} px from the nearest box (stops short / floats): end 12 px off the box`); });
        const own = [ns, nt].filter(n => n && !n.panel).map(n => n.b);
        for (let s = 0; s < len; s += 6) { const q = px(p.getPointAtLength(s)), hit = B.solid.find(b => !own.includes(b) && dist(q, b) < -3);
          if (hit) { out.push(`EDGE ${id}: ${lbl} crosses ${nm(hit)}: route around it (anchors on the facing sides, or move the box)`); break; } }
        const ml = own.length ? own.reduce((a, b) => a + Math.max(b.r - b.l, b.b - b.t), 0) / own.length : 0, Lp = len * k;
        const rd = (a, b) => Math.hypot(Math.max(a.l - b.r, 0, b.l - a.r), Math.max(a.t - b.b, 0, b.t - a.b)), gp = own.length === 2 ? rd(own[0], own[1]) : 0;
        if (Lp > (bus ? 960 : 480)) out.push(`EDGE ${id}: ${lbl} is ${Lp.toFixed(0)} px long (max ${bus ? 960 : 480}): bring the boxes closer (the size's rank gap), or route a bus`);
        else if (!bus && own.length === 2 && Lp > 1.6 * Math.max(gp, 80) + 24) out.push(`EDGE ${id}: ${lbl} is ${Lp.toFixed(0)} px for a ${gp.toFixed(0)} px gap between its boxes (max 1.6 x): it wanders sideways; line the boxes up (row / column / fan), give the root the row's width, or route a bus`);
        else if (!bus && ml && Lp > 2.2 * ml && Lp > 240) out.push(`EDGE ${id}: ${lbl} is ${Lp.toFixed(0)} px, ${(Lp / ml).toFixed(1)} x its boxes (max 2.2 x): bring them closer`);
      });
      [['S', 'leave', 'fan-out'], ['T', 'land on', 'fan-in']].forEach(([key, verb, kind]) => { const done = new Set();
        recs.forEach((a, i) => { if (done.has(i)) return; const grp = [i];
          if (a.bus) return; recs.forEach((b, j) => { if (j > i && !b.bus && Math.hypot(a[key].x - b[key].x, a[key].y - b[key].y) * a.k < 4) { const o = key === 'S' ? 'T' : 'S'; if (Math.hypot(a[o].x - b[o].x, a[o].y - b[o].y) * a.k > 40) grp.push(j); } });
          if (grp.length > 1) { grp.forEach(j => done.add(j)); out.push(`EDGE ${id}: ${grp.length} arrows ${verb} one point (${kind} at ${a[key].x.toFixed(0)},${a[key].y.toFixed(0)}: ${grp.map(j => recs[j].lbl).slice(0, 3).join('; ')}): spread the anchors along the box side (diagram.py edge() does it when they share one svg())`); } }); });
      // converging fan: >= 3 arrows from (to) one box to different boxes whose ends span < 1/4 of their far ends' spread
      [['sb', 'S', 'T', 'leave', 'fan-out'], ['tb', 'T', 'S', 'land on', 'fan-in']].forEach(([bk, near_, far_, verb, kind]) => { const by = new Map();
        recs.forEach(r => { if (r[bk] && !r.bus) { if (!by.has(r[bk])) by.set(r[bk], []); by.get(r[bk]).push(r); } });
        by.forEach(rs => { const u = []; rs.forEach(r => { if (!u.some(q => Math.hypot(q[far_].x - r[far_].x, q[far_].y - r[far_].y) < 20)) u.push(r); }); if (u.length < 3) return;
          const span = key => { let m = 0; u.forEach(a => u.forEach(b => { m = Math.max(m, Math.hypot(a[key].x - b[key].x, a[key].y - b[key].y)); })); return m; };
          const sn = span(near_), sf = span(far_);
          if (sf > 4 * sn + 40) out.push(`EDGE ${id}: ${u.length} arrows ${verb} a ${(sn * u[0].k).toFixed(0)} px stretch of one box while their other ends span ${(sf * u[0].k).toFixed(0)} px (${kind} converging on one spot: ${u[0].lbl}): spread the anchors along the side, or route a bus`); }); });
    });
    return out;
  };
  // Diagram design system (engine.md "Diagram look > Design system"), every scene's settled frame, every svg.d:
  //   DIAGRAM-FILL  the drawing is small in its canvas (< 50% of its width AND < 50% of its height), off-balance (its
  //                 centre > 12% of the width off the canvas centre while not anchored left), or sits high (the empty band
  //                 under it > 2.5 x the band above and > 30% of the canvas): compose it (diagram.py svg(fit='center'))
  //   NODE-SIZE     nodes of one class sharing a row (centre y +-4) or column (centre x +-4) differ in width > 12% or in
  //                 height > 8%: one size for siblings (fitw())
  //   ORPHAN-CHIP   a pill (not an edge label, not .free) 28-64 px from the nearest node, card, store or group: the
  //                 ambiguous band (neither attached nor clearly free); attach it (chip(), 10 px) or give a verdict clear space
  // data-diagram-ok on a scene accepts (say why).
  window.diagramLint = () => { const out = [];
    scenes().forEach(sc => { if (sc.dataset.diagramOk !== undefined || sc.classList.contains('vcard')) return;
      const svgs = [...sc.querySelectorAll('svg.d')]; if (!svgs.length) return;
      const [, e, ids] = sceneSpan(sc); window.render(Math.max(0, e - 0.6)); const id = ids.join('+');
      const shown = el => { for (let v = el; v && v !== sc; v = v.parentElement) if (parseFloat(getComputedStyle(v).opacity) < 0.5 || getComputedStyle(v).visibility === 'hidden') return false; return true; };
      const R = el => { const r = el.getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height, cx: r.left + r.width / 2, cy: r.top + r.height / 2, el }; };
      const nm = el => (el.closest('g') || el).textContent.trim().replace(/\s+/g, ' ').slice(0, 24);
      const k0 = svgs[0].getBoundingClientRect().width / (svgs[0].viewBox.baseVal.width || 1728);
      // NODE-SIZE
      const nodes = [...sc.querySelectorAll('svg.d g.node, svg.d g.pcard')].filter(shown).map(g => { const r = g.querySelector(':scope > rect'); return r ? Object.assign(R(r), { cls: g.getAttribute('class') }) : null; }).filter(Boolean);   // product cards of one kind count as siblings too
      const seen = new Set();
      [['cy', 'row'], ['cx', 'column']].forEach(([ax, kind]) => nodes.forEach(a => { const grp = nodes.filter(b => b.cls === a.cls && Math.abs(b[ax] - a[ax]) <= 4 * k0); if (grp.length < 2) return;
        const key = kind + grp.map(g => nodes.indexOf(g)).join(','); if (seen.has(key)) return; seen.add(key);
        const ws = grp.map(g => g.w), hs = grp.map(g => g.h), rw = Math.max(...ws) / Math.min(...ws), rh = Math.max(...hs) / Math.min(...hs);
        if (rw > 1.12 || rh > 1.08) out.push(`NODE-SIZE ${id}: a ${kind} of ${grp.length} "${a.cls}" nodes differ (${ws.map(w => (w / k0).toFixed(0)).join(' / ')} wide, ${hs.map(h => (h / k0).toFixed(0)).join(' / ')} tall: "${nm(grp[0].el)}" ...): one size for siblings (diagram.py fitw())`); }));
      // ORPHAN-CHIP
      const hosts = [...sc.querySelectorAll('svg.d .node > rect, svg.d .cyl, svg.d .card > rect, svg.d .panel > rect, svg.d .frame, svg.d .tbl2 .tb, svg.d .q > rect, svg.d .callout > rect, svg.d .hb, svg.d .pcard > rect.bc')].filter(shown).map(R);
      [...sc.querySelectorAll('svg.d .pill:not(.lbl):not(.free)')].filter(shown).forEach(pg => { const r = pg.querySelector('rect'); if (!r) return; const p = R(r);
        let best = 1e9; hosts.forEach(h => { const d = Math.hypot(Math.max(h.l - p.r, 0, p.l - h.r), Math.max(h.t - p.b, 0, p.t - h.b)); best = Math.min(best, d); });
        const d = best / k0; if (hosts.length && d > 28 && d <= 64) out.push(`ORPHAN-CHIP ${id}: pill "${nm(r)}" sits ${d.toFixed(0)} px from the nearest node: too far to read as attached, too close to read as free (28-64 px); attach it (diagram.py chip(), 10 px off its node) or give a scene verdict clear space (> 64 px, free=True)`); });
      // DIAGRAM-FILL
      // the scene's diagram canvas = the union of its svg.d (an overlay svg stacked on another counts as one drawing)
      const vis = svgs.filter(shown); if (vis.length) { const rs = vis.map(R), c = { l: Math.min(...rs.map(r => r.l)), t: Math.min(...rs.map(r => r.t)), r: Math.max(...rs.map(r => r.r)), b: Math.max(...rs.map(r => r.b)) };
        c.w = c.r - c.l; c.h = c.b - c.t; c.cx = c.l + c.w / 2; if (c.w < 200 || c.h < 120) return;
        const parts = [...sc.querySelectorAll('svg.d .node, svg.d .cyl, svg.d .pill, svg.d .card, svg.d .panel, svg.d .frame, svg.d .edge, svg.d .tag, svg.d .tbl2, svg.d .q, svg.d .callout, svg.d .dp')].filter(x => x.closest('svg.d') && shown(x) && !x.parentElement.closest('.node,.cyl,.pill,.card,.edge,.tbl2,.dp')).map(R).filter(r => r.w > 0 && r.h > 0);   // .dp: one look primitive = one part (a tree, a stack, a card)
        if (parts.length < 2) return;
        const l = Math.min(...parts.map(r => r.l)), t = Math.min(...parts.map(r => r.t)), r_ = Math.max(...parts.map(r => r.r)), b = Math.max(...parts.map(r => r.b));
        const fw = (r_ - l) / c.w, fh = (b - t) / c.h, off = ((l + r_) / 2 - c.cx) / c.w, above = t - c.t, below = c.b - b;
        if (fw < 0.5 && fh < 0.5) out.push(`DIAGRAM-FILL ${id}: the drawing fills ${(fw * 100).toFixed(0)}% x ${(fh * 100).toFixed(0)}% of its canvas: a small cluster in a big frame; use a larger size (s/m/l) or more of the story, and compose it (svg(fit='center')), never bigger type`);
        else if (Math.abs(off) > 0.12 && (l - c.l) / c.w > 0.06) out.push(`DIAGRAM-FILL ${id}: the drawing sits ${(Math.abs(off) * 100).toFixed(0)}% ${off < 0 ? 'left' : 'right'} of centre (max 12%) with ${((off < 0 ? c.r - r_ : l - c.l) / k0).toFixed(0)} px empty on the ${off < 0 ? 'right' : 'left'}: centre it (svg(fit='center')) or anchor it on the left margin`);
        else if (below > 2.5 * Math.max(above, 1) && below / c.h > 0.4) out.push(`DIAGRAM-FILL ${id}: the drawing sits high: ${(below / k0).toFixed(0)} px empty under it vs ${(above / k0).toFixed(0)} above: centre it vertically (svg(fit='center')) or shorten the canvas (svg(body, h))`); }
    });
    return out;
  };
  // Diagram looks (engine.md "Choosing a diagram look"; diagram.py's look primitives carry data-dk = their look):
  //   DLOOK  on a page that chooses looks (any scene has data-dlook): every diagram scene names one (annotated | product |
  //          shapes | boxes); its primitives are all of that look (.node / .cyl count as boxes); the one hybrid is the
  //          payoff switch '<look>+product', where every product card enters at or after the last part of the other look
  //   PCARD  text in a product card under the 22 px body minimum (at 1080p, after any fit scaling), or closer than 20 px
  //          to its card's edge (cards set text 28 px in)
  //   UNITS  a unit stack / field whose squares, data-n and count label disagree (the count is the drawing)
  // A page without data-dlook anywhere (every project before the looks) gets no DLOOK line. data-dlook-ok accepts.
  window.lookLint = () => { const out = [], LK = ['annotated', 'product', 'shapes', 'boxes'];
    const chooses = scenes().some(sc => sc.dataset.dlook !== undefined);
    const stg = document.getElementById('stage'), ss = stg.getBoundingClientRect().width / (stg.offsetWidth || 1);
    const tEl = (el, f, init) => { let m = init; [el, ...el.querySelectorAll('[data-at]')].forEach(x => { if (x.dataset && x.dataset.at && x.dataset.at !== 'hook') { try { m = f(m, at(x, 'at')); } catch (e) {} } }); return m; };
    scenes().forEach(sc => { if (sc.classList.contains('vcard')) return; const svgs = [...sc.querySelectorAll('svg.d')]; if (!svgs.length) return;
      const [, e, ids] = sceneSpan(sc); const id = ids.join('+'), dl = sc.dataset.dlook;
      if (chooses && sc.dataset.dlookOk === undefined) {
        if (!dl) out.push(`DLOOK ${id}: no diagram look chosen: scene(..., look=) writes data-dlook="annotated|product|shapes|boxes" (engine.md "Choosing a diagram look")`);
        else { const parts = dl.split('+');
          parts.filter(p => !LK.includes(p)).forEach(p => out.push(`DLOOK ${id}: unknown look "${p}" (annotated | product | shapes | boxes)`));
          if (parts.length > 2 || (parts.length === 2 && parts[1] !== 'product')) out.push(`DLOOK ${id}: "${dl}": one look per scene; the only hybrid is the payoff switch "<look>+product"`);
          const used = new Set([...sc.querySelectorAll('svg.d [data-dk]')].map(x => x.dataset.dk));
          if (sc.querySelector('svg.d g.node, svg.d g.cyl')) used.add('boxes');
          [...used].filter(u => !parts.includes(u)).forEach(u => out.push(`DLOOK ${id}: ${u} primitives in a "${dl}" scene: one look per scene (redraw them in ${parts[0]}, or make the product card the payoff switch "${parts[0]}+product")`));
          if (parts.length === 2 && parts[1] === 'product') { const prod = [...sc.querySelectorAll('svg.d [data-dk="product"]')], oth = [...sc.querySelectorAll(`svg.d [data-dk="${parts[0]}"]`)];
            if (prod.length && oth.length) { const p0 = Math.min(...prod.map(x => tEl(x, Math.min, Infinity))), o1 = Math.max(...oth.map(x => tEl(x, Math.max, -1)));
              if (isFinite(p0) && p0 < o1 - 0.05) out.push(`DLOOK ${id}: the product card enters at ${p0.toFixed(2)} s, before the ${parts[0]} drawing has finished (${o1.toFixed(2)} s): a hybrid switches to the product only for the payoff, last`); } } } }
      if (!sc.querySelector('svg.d .pcard, svg.d .ustack, svg.d .ufield')) return;
      window.render(Math.max(0, e - 0.6));
      sc.querySelectorAll('svg.d .pcard').forEach(pc => { const card = pc.querySelector(':scope > rect.bc'); if (!card) return; const c = card.getBoundingClientRect(); const seen = new Set();
        pc.querySelectorAll('text').forEach(t => { const m = t.getScreenCTM(); const px = parseFloat(getComputedStyle(t).fontSize) * (m ? Math.hypot(m.a, m.b) : 1) / ss, nm = t.textContent.trim().replace(/\s+/g, ' ').slice(0, 28);
          if (px < 21.5 && !seen.has('f' + nm)) { seen.add('f' + nm); out.push(`PCARD ${id}: "${nm}" is ${px.toFixed(1)} px in a product card (min 22: UI text at the house body minimum; a fitted scene that shrinks wants fewer or narrower cards)`); }
          const r = t.getBoundingClientRect(); if (!r.width) return; const d = Math.min(r.left - c.left, c.right - r.right, r.top - c.top, c.bottom - r.bottom) / ss;
          if (d < 20 && !seen.has('p' + nm)) { seen.add('p' + nm); out.push(`PCARD ${id}: "${nm}" sits ${Math.max(0, d).toFixed(0)} px from its card's edge (min 20; cards set text 28 px in): a wider card or a shorter label`); } }); });
      sc.querySelectorAll('svg.d .ustack[data-n], svg.d .ufield[data-n]').forEach(g => { const n = +g.dataset.n, u = g.querySelectorAll('rect.u').length, lab = g.querySelector('.ucount'), lv = lab ? parseInt(lab.textContent.replace(/[^\d]/g, ''), 10) : n;
        if (u !== n || lv !== n) out.push(`UNITS ${id}: a unit ${g.classList.contains('ufield') ? 'field' : 'stack'} draws ${u} squares for data-n ${n}${lab ? `, labelled ${lv}` : ''}: one square per item and the label the same count`); });
    });
    return out;
  };
  window.composeLint = () => {
    if (FMT !== '16x9') return [];
    // a diagram scene (an svg.d drawing) is judged by DIAGRAM-FILL instead: a compact, proximate drawing beats one
    // stretched to 80% of the width (stretching is what once made a diagram's arrows long)
    const dg = new Set(scenes().filter(sc => sc.querySelector('svg.d .node, svg.d .cyl, svg.d .card, svg.d .dp')).map(sc => sc.dataset.beats.split(',').join('+')));
    return window.composeStats().filter(x => !x.ok && !dg.has(x.id) && (x.w < CMP.w || x.h < CMP.h || x.a < CMP.a)).map(x => {
      const p = v => (v * 100).toFixed(0) + '%', why = [x.w < CMP.w && `spans ${p(x.w)} of the safe width (>= 80%)`, x.h < CMP.h && `${p(x.h)} of its height (>= 50%)`, x.a < CMP.a && `its visual covers ${p(x.a)} of the safe area (>= 25%)`].filter(Boolean).join(', ');
      return `COMPOSE ${x.id}: ${why}: a small block with leftover emptiness. Compose the frame around one visual that owns the stage (assets/layouts/compose/: stage, split, diagram, chart), at the same type scale; data-compose-ok accepts a deliberate calm one-liner`; });
  };

  // MARGIN (a house rule from review: margins are a rule, crowding "should not happen"): nothing touches or
  // overlaps. Measured on every scene's settled frame (end - 0.6 s):
  //   PAD      a painted box (background or border: card, panel, bubble, pill) whose content (text glyph lines, icons,
  //            visuals) sits closer to its edge than the minimum: cards max(24 px, 2.5% of the short side) on every side;
  //            pills (shorter than ~2.2 lines of their own type, or < 110 px) 0.6 em left/right and 0.2 em top/bottom.
  //            A frame (.shot / .browser / .phone / .textcard) holding a screenshot: the OCR'd text of the picture keeps
  //            the card minimum from the frame edge (re-cut the still with air: textsafe.py cut --air 1.8).
  //   OVERLAP  two visible elements (neither inside the other) intersect, or two boxes sit < 8 px apart, unless one of
  //            them (or an ancestor below their common ancestor) carries data-layer (a deliberate stamp / overlay).
  // data-pad-ok / data-overlap-ok on a scene accepts (say why in a comment).
  const PADMIN = Math.max(24, 0.025 * Math.min(...(FMT === '9x16' ? [1080, 1920] : FMT === '16x9' ? [1920, 1080] : [1080, 1080])));
  const NOBOX = '.scene,#stage,.kb,#cap,#cap *,.bgword,.logo,.logo-bug,.logo-top,.logo-slot,.hotspot,.mark,.cam,.vp,.screen,.tr,.fl,.bar,.fx-c,.char,.char *,svg,svg *,.ic,.ic *,.focal-v *,.s-cursor,.k-caret,.g-mosaic,.g-grid,.g-glow,.s-ripple';
  const MEDIA = 'img,video,canvas,.cam,.vp,.screen';
  window.boxLint = () => {
    const out = [], st = () => document.getElementById('stage').getBoundingClientRect();
    const visible = (el, root) => { for (let v = el; v && v !== root.parentElement; v = v.parentElement) { const cs = getComputedStyle(v); if (parseFloat(cs.opacity) < 0.5 || cs.visibility === 'hidden' || cs.display === 'none') return false; } return true; };
    const painted = el => { const cs = getComputedStyle(el); const bg = cs.backgroundColor, bw = parseFloat(cs.borderTopWidth) + parseFloat(cs.borderLeftWidth);
      const hasBg = bg && !/rgba\([^)]*,\s*0\)$/.test(bg) && bg !== 'transparent'; return hasBg || (bw > 0.5 && cs.borderTopStyle !== 'none'); };
    const R = r => { const s0 = st(); return { l: r.left - s0.left, t: r.top - s0.top, r: r.right - s0.left, b: r.bottom - s0.top }; };
    const name = el => (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/)[0] : el.tagName.toLowerCase()) + (el.textContent ? ` "${el.textContent.trim().replace(/\s+/g, ' ').slice(0, 28)}"` : '');
    const layered = (el, stop) => { for (let v = el; v && v !== stop; v = v.parentElement) if (v.dataset && v.dataset.layer !== undefined) return true; return false; };
    scenes().forEach(sc => {
      if (sc.classList.contains('vcard')) return;
      const [, e, ids] = sceneSpan(sc); window.render(Math.max(0, e - 0.6)); const id = ids.join('+');
      // ---- PAD
      if (sc.dataset.padOk === undefined) {
        const boxes = [...sc.querySelectorAll('*')].filter(x => !x.matches(NOBOX) && !x.closest('.char,svg,.ic,.focal-v,#cap,.hotspot') && visible(x, sc) && painted(x));
        boxes.forEach(bx => { const b = R(bx.getBoundingClientRect()); if (b.r - b.l < 40 || b.b - b.t < 24) return;
          const frame = bx.matches(FRAMES), cs = getComputedStyle(bx), fs = parseFloat(cs.fontSize) || 30;
          if (cs.display === 'inline') return;   // an inline highlight (code, mark) is part of its line, not a box
          if (parseFloat(cs.borderTopLeftRadius) >= 0.45 * Math.min(b.r - b.l, b.b - b.t) && Math.abs((b.r - b.l) - (b.b - b.t)) < 4) return;   // a round badge holds one centred icon
          const content = [];
          const walk = el => { for (const c of el.childNodes) {
            if (c.nodeType === 3 && c.textContent.trim()) { if (!visible(el, sc)) continue; const rg = document.createRange(); rg.selectNodeContents(c);
              [...rg.getClientRects()].forEach(r => { if (r.width > 1) { const q = R(r), h = q.b - q.t; content.push({ l: q.l, r: q.r, t: q.t + 0.12 * h, b: q.b - 0.12 * h, el, f: parseFloat(getComputedStyle(el).fontSize) || fs }); } }); }
            else if (c.nodeType === 1) { if (c.matches(MEDIA) || c.matches('.mark,.hotspot,#cap,.s-cursor,.k-caret,.g-mosaic,.g-grid,.g-glow,.s-ripple')) continue;
              if (c.matches('svg,.ic,.char,.focal-v,.icon-tile') && visible(c, sc)) { content.push({ ...R(c.getBoundingClientRect()), el: c, f: fs }); continue; }
              if (painted(c) && !c.matches(NOBOX) && getComputedStyle(c).position !== 'absolute' && R(c.getBoundingClientRect()).r - R(c.getBoundingClientRect()).l > 0.9 * (b.r - b.l)) continue;   // a full-width header band inside a card is part of the card
              walk(c); } } };
          if (!frame) walk(bx);   // a frame's own chrome (browser bar, .src label) is designed; its picture is checked below
          // screenshot text inside a frame keeps the card minimum from the frame's picture edge
          if (frame) bx.querySelectorAll('.vp img, .screen img').forEach(img => { const tb = (window.TEXTBOX || {})[img.getAttribute('src')], vp = img.closest('.vp,.screen'); if (!tb || !vp || bx.matches('.browser')) return;
            { const cm = img.closest('[data-cam]'); if (cm && cm._win && cm._win[0] > 1.01) return; }   // a pushed view of a whole page: CUTTEXT / G10 judge its edges, PAD is for the frame at rest (house-style push)
            const ir = img.getBoundingClientRect(), vr = R(vp.getBoundingClientRect()), s0 = st(), kx = ir.width / tb.size[0], ky = ir.height / tb.size[1];
            tb.boxes.forEach(q => { const g = { l: ir.left - s0.left + q[0] * kx, r: ir.left - s0.left + (q[0] + q[2]) * kx, t: ir.top - s0.top + (q[1] + 0.15 * q[3]) * ky, b: ir.top - s0.top + (q[1] + 0.85 * q[3]) * ky };
              if (g.r <= vr.l || g.l >= vr.r || g.b <= vr.t || g.t >= vr.b) return;   // outside the view (a crop shows part of the still)
              const d = Math.min(g.l - vr.l, vr.r - g.r, g.t - vr.t, vr.b - g.b);
              if (d < PADMIN - 0.5 && d > -2) out.push(`PAD ${id}: screenshot text "${String(q[4]).slice(0, 30)}" sits ${Math.max(0, d).toFixed(0)} px from its frame edge (min ${PADMIN.toFixed(0)}): re-cut the still with air (textsafe.py cut --air 1.8) or give the .vp padding`); }); });
          if (!content.length) return; const u = union(content);
          const pill = !frame && (b.b - b.t < Math.max(110, 2.2 * fs * 1.25)), iconOnly = content.every(c => c.el.matches && c.el.matches('svg,.ic,.char,.focal-v,.icon-tile'));
          // an icon tile / icon circle holds one centred visual: it needs 12% of its size around it, not text padding
          const need = iconOnly ? Object.fromEntries(['l', 'r', 't', 'b'].map(k => [k, 0.12 * Math.min(b.r - b.l, b.b - b.t)]))
            : pill ? { l: 0.6 * fs, r: 0.6 * fs, t: 0.2 * fs, b: 0.2 * fs } : { l: PADMIN, r: PADMIN, t: PADMIN, b: PADMIN };
          const got = { l: u.l - b.l, r: b.r - u.r, t: u.t - b.t, b: b.b - u.b };
          const bad = ['l', 'r', 't', 'b'].filter(k => got[k] < need[k] - 1);
          if (bad.length) out.push(`PAD ${id}: ${name(bx)} content is ${bad.map(k => ({ l: 'left', r: 'right', t: 'top', b: 'bottom' })[k] + ' ' + Math.max(0, got[k]).toFixed(0) + ' px').join(', ')} from its edge (min ${iconOnly ? '12% of the tile' : pill ? '0.6 em sides / 0.2 em top-bottom' : PADMIN.toFixed(0) + ' px'}): more padding, or less content`); });
      }
      // ---- OVERLAP
      if (sc.dataset.overlapOk === undefined) {
        const atoms = [];
        const walk = el => { for (const c of el.children) {
          if (c.matches('#cap,.bgword,.logo,.logo-bug,.logo-top,.logo-slot,.hotspot,.mark,.cam,.k-caret,.g-mosaic,.g-grid,.g-glow,.s-ripple') || !visible(c, sc)) continue;
          const r = R(c.getBoundingClientRect()); if (r.r - r.l < 2 || r.b - r.t < 2) continue;
          const box = painted(c) && !c.matches(NOBOX);
          if (c.matches(VISUAL) || c.matches('.char,.icon-tile,.focal-v')) { atoms.push({ el: c, ...r, box: box || c.matches('.char,.icon-tile') }); continue; }
          const own = [...c.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
          // text atoms: the glyph band (the range rect is the font's whole content area, taller than a tight line box)
          if (box || own) { let q = r; if (own && !box) { const rg = document.createRange(); rg.selectNodeContents(c); q = R(rg.getBoundingClientRect()); const hh = 0.12 * (q.b - q.t); q = { l: q.l, r: q.r, t: q.t + hh, b: q.b - hh }; } atoms.push({ el: c, ...q, box }); }
          walk(c); } };
        walk(sc);
        const seen = new Set();
        for (let i = 0; i < atoms.length; i++) for (let j = i + 1; j < atoms.length; j++) { const a = atoms[i], b = atoms[j];
          if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
          let ca = a.el.parentElement; while (ca && !ca.contains(b.el)) ca = ca.parentElement;
          if (layered(a.el, ca) || layered(b.el, ca)) continue;
          const w = Math.min(a.r, b.r) - Math.max(a.l, b.l), h = Math.min(a.b, b.b) - Math.max(a.t, b.t);
          const key = name(a.el) + '|' + name(b.el); if (seen.has(key)) continue;
          if (w > 2 && h > 2) { seen.add(key); out.push(`OVERLAP ${id}: ${name(a.el)} and ${name(b.el)} intersect (${w | 0}x${h | 0} px): move one, or mark a deliberate overlay data-layer`); }
          else if (a.box && b.box && ((w > 2 && h > -8 && h <= 2) || (h > 2 && w > -8 && w <= 2))) { seen.add(key); out.push(`OVERLAP ${id}: ${name(a.el)} and ${name(b.el)} touch (${Math.max(-w, -h, 0) | 0} px apart, min 8): add a gap`); } }
      }
    });
    return out;
  };

  // HOOK (final pass): frame 0 is the poster and the autoplay frame. When the brief names a stake (brief.json "hook_stake") or
  // the hook line carries a number, frame 0 must show it; a story with numbers elsewhere gets a NOTE (critic Hook 5 needs a
  // number, stake or contrast on frame 0). NOTE lines are advisory: render.mjs --lint does not fail on them.
  window.hookLint = () => {
    const out = [], s0 = scenes()[0], br = window.BRIEF || {}, bt = (window.BEATS || {}).beats || []; if (!s0 || !bt.length) return out;
    window.render(0); s0.querySelectorAll('.kb').forEach(k => k.style.transform = 'none');
    const txt = [...new Set(inkRects(s0, true).map(r => r.el))].map(e => e.textContent || '').join(' ');
    const digit = /\d/.test(txt), stake = (br.hook_stake || (window.BEATS || {}).hook_stake || '').trim();
    const nums = b => (b.lines || []).map(l => l.cap || l.say || '').join(' ').match(/\d[\d.,]*\s*%?/g) || [];
    const hookN = nums(bt[0]), anyN = bt.flatMap(nums);
    if (stake && !digit && !norm(txt).includes(norm(stake))) out.push(`HOOK frame 0 does not show the stake "${stake}" (brief hook_stake) or any number: put it on the first scene with data-at="hook"`);
    else if (!stake && hookN.length && !digit) out.push(`HOOK the hook line says "${hookN[0].trim()}" but frame 0 shows no number: put it on the first scene (data-at="hook"), readable muted`);
    else if (!stake && !digit && anyN.length) out.push(`NOTE HOOK frame 0 carries no number or stake; the story has "${anyN[0].trim()}" (critic Hook 5 needs one on frame 0; set brief "hook_stake" to name the stake)`);
    return out;
  };
  // CAM (final pass): advisory numbers for product pushes. A push above ~2.4x reads as a jump; a focus outside
  // [0.5/s, 1-0.5/s] is clamped (the still has no margin: crop with (s-1)/2 of margin around the target); the still's
  // on-screen scale vs its native width estimates UI text size (data-text-px on the img = source text height; else the
  // median OCR line height x 0.9; else 24 for retina captures >= 1800 px wide, 13 otherwise).
  window.camLint = () => {
    const out = [];
    Q('[data-cam]').forEach(el => { const K = el._keys || []; if (!K.length || el.dataset.cam === 'auto' || el._self) return; const scn = el.closest('.scene'), id = scn ? scn.dataset.beats : '?';
      const smax = Math.max(...K.map(k => k.s));
      if (smax > 1.6) out.push(`NOTE CAM ${id}: push to ${smax}x (restraint: aim <= 1.35-1.6x; a deeper push reads as zoomed in: crop the still to the named region instead)`);
      K.forEach(k0 => { const k = k0.req ? { s: k0.req[0], fx: k0.req[1], fy: k0.req[2] } : k0, lo = k.s >= 1 ? 0.5 / k.s : 0.5, ly = lo * (el._vh || 1);   // a .cam.tall layer scrolls: its y range is wider
        if (k.fx < lo - 0.01 || k.fx > 1 - lo + 0.01 || k.fy < ly - 0.01 || k.fy > 1 - ly + 0.01)
        out.push(`NOTE CAM ${id}: key ${k.s}x at (${k.fx},${k.fy}) is clamped to x [${lo.toFixed(2)}, ${(1 - lo).toFixed(2)}] y [${ly.toFixed(2)}, ${(1 - ly).toFixed(2)}]: the still has no margin there; re-crop with ${(((k.s - 1) / 2) * 100).toFixed(0)}% margin around the target`); });
      const img = el.querySelector('img'); if (!img || !img.naturalWidth || !scn) return;
      window.render(sceneSpan(scn)[1] - 0.6); const fw = el.parentElement.getBoundingClientRect().width; if (!fw) return;
      const tb = (window.TEXTBOX || {})[img.getAttribute('src')], hs = tb ? tb.boxes.map(b => b[3]).sort((a, b) => a - b) : [];
      const k = fw * smax / img.naturalWidth, tp = parseFloat(img.dataset.textPx || (hs.length ? 0.9 * hs[hs.length >> 1] : img.naturalWidth >= 1800 ? 24 : 13)), pct = 100 * tp * k / 1080;
      if (pct < 2.6) out.push(`NOTE CAM ${id}: at its ${smax}x push the still shows at ${k.toFixed(2)}x of native; ${tp.toFixed(0)}px source text (median) reads ~${pct.toFixed(1)}% of the short side (aim >= 2.6%; named UI >= 2.4%: crop to the named region or push further)`);
    });
    return out;
  };

  // Motion lint:
  //   SHIFT   an element already on screen jumps > 8 px between two samples 1/15 s apart (a sibling entering re-flows the
  //           row, a count changes width: "the 31.x% moved to the left abruptly"). Its layout position (offsets, no
  //           transforms) is compared, so entrances, camera moves and the character's bob never count. Fix: reserve the
  //           final layout from the scene's start (ghost or visibility for late elements, fixed-width numbers) or move it
  //           with an eased transition >= 0.4 s. data-shift-ok on a scene accepts.
  //   GROUND  a dark (ink) card on a light or primary video (a video on the primary colour stays on it; no black closing card)
  //   PUSH    shorts: more than one camera push in a scene, a push deeper than 1.45x, or faster than 1 s (reviewers: "weird
  //           zoom ins"; house style: one whole desktop screen per scene, lit with a .mark band, at most one calm push)
  window.motionLint = () => {
    const out = [], shorts = H.dataset.style === 'short-vertical' || FMT === '9x16';
    const lumOf = c => { const m = (c || '').match(/[\d.]+/g); if (!m || (m.length > 3 && +m[3] === 0)) return null; const [r, g, b] = m.slice(0, 3).map(v => +v / 255); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
    scenes().forEach(sc => { if (sc.classList.contains('vcard') || sc.dataset.shiftOk !== undefined) return; const [s, e, ids] = sceneSpan(sc);
      const atoms = [...sc.querySelectorAll('*')].filter(x => !(x instanceof SVGElement) && !x.closest('.char,#cap,.hotspot,.cam,[data-cam],.bgword,.ktw,.logo,.logo-bug,.s-cursor,[data-ambient],.g-mosaic,.g-grid,.g-glow,.s-ripple') &&
        ([...x.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) || x.matches(VISUAL)));
      const pos = el => { if (!el.offsetParent) return null; let x = 0, y = 0, v = el; while (v && v !== sc) { x += v.offsetLeft; y += v.offsetTop; v = v.offsetParent; } return [x, y]; };
      const vis = el => { for (let v = el; v && v !== sc; v = v.parentElement) { const cs = getComputedStyle(v); if (parseFloat(cs.opacity) < 0.3 || cs.visibility === 'hidden') return false; } return true; };
      // positions at every sample; a jump is an ISOLATED step: > 8 px between two samples while the steps before and after
      // are still (< 1.5 px). An eased move (a label riding a growing bar, a slide) moves on neighbouring samples too.
      const T_ = [], P_ = []; for (let t = s + 0.5; t < e - 0.4; t += 1 / 15) { window.render(t); T_.push(t); P_.push(atoms.map(pos)); }
      const seen = new Set(), d = (k, i) => { const a = P_[k - 1] && P_[k - 1][i], b = P_[k] && P_[k][i]; return a && b ? Math.max(Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1])) : 0; };
      for (let k = 1; k < P_.length; k++) atoms.forEach((el, i) => { if (seen.has(el) || d(k, i) <= 8 || d(k - 1, i) >= 1.5 || d(k + 1, i) >= 1.5) return;
        window.render(T_[k]); if (!vis(el)) return; window.render(T_[k - 1]); if (!vis(el)) return;
        const a = P_[k - 1][i], b = P_[k][i]; seen.add(el);
        out.push(`SHIFT ${ids.join('+')} at ${T_[k].toFixed(2)}s: "${(el.textContent || el.className || el.tagName).trim().replace(/\s+/g, ' ').slice(0, 30)}" jumps ${(b[0] - a[0]) | 0},${(b[1] - a[1]) | 0} px in one step (a sibling entering or a number changing width re-flows it): reserve its final layout from the scene start or ease the move >= 0.4 s`); }); });
    const st = lumOf(getComputedStyle(document.getElementById('stage')).backgroundColor);
    Q('.scene.vcard').forEach(sc => { const cs = getComputedStyle(sc); if (/gradient/.test(cs.backgroundImage)) return; const l = lumOf(cs.backgroundColor);
      if (l !== null && st !== null && l < 0.12 && st > 0.25) out.push(`GROUND ${sc.dataset.beats}: a dark card (luminance ${l.toFixed(2)}) on a ${H.dataset.theme || 'light'} video (ground ${st.toFixed(2)}): cards inherit the video's ground (light / sting / paper designs, or data-theme="contrast" for the primary ground)`); });
    // CONTRAST (reviewers: "the link is not even visible with the primary background"; "ensure text is readable based on
    // the colour"): every visible text run, HTML or SVG (diagram labels), at its scene's last
    // settled frame, against what is really behind it: translucent boxes and gradients composited down to the first opaque
    // ground, the text's own and its ancestors' opacity applied, every gradient stop judged (the worst one counts). WCAG:
    // >= 4.5:1 under 24 px (19 px bold), >= 3:1 for large text. A light card on a contrast (primary) video still inherits
    // var(--bg) and var(--muted) in its chrome (a browser url pill went primary on primary).
    { const lin = v => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
      // rgb()/rgba() 0-255, and color(srgb r g b / a) 0-1 (what color-mix() computes to)
      const rgba = c => { const m = (c || '').match(/[\d.]+/g); if (!m || m.length < 3) return null; const k = /^color\(srgb/.test(c) ? 255 : 1; return [+m[0] * k, +m[1] * k, +m[2] * k, m.length > 3 ? +m[3] : 1]; };
      const L = c => 0.2126 * lin(c[0] / 255) + 0.7152 * lin(c[1] / 255) + 0.0722 * lin(c[2] / 255);
      const over = (t, a, b) => [0, 1, 2].map(i => t[i] * a + b[i] * (1 - a));
      const stage = document.getElementById('stage'), stageBg = rgba(getComputedStyle(stage).backgroundColor), sk = stage.getBoundingClientRect().width / (stage.offsetWidth || 1);
      const opUp = (el, stop) => { let o = 1; for (let v = el; v && v !== stop; v = v.parentElement) o *= parseFloat(getComputedStyle(v).opacity); return o; };
      // a CSS gradient's colour at points of its box: radial "W H at X Y" and linear (angle / to side) are sampled where the
      // text sits; any other form returns every stop (judged at its worst)
      const split = t => { const o = []; let d = 0, a = 0; for (let i = 0; i < t.length; i++) { const ch = t[i]; if (ch === '(') d++; else if (ch === ')') d--; else if (ch === ',' && !d) { o.push(t.slice(a, i).trim()); a = i + 1; } } o.push(t.slice(a).trim()); return o; };
      const grad = (cs, bx, pts) => { const SZ = split(cs.backgroundSize), PO = split(cs.backgroundPosition), RP = split(cs.backgroundRepeat);
        return split(cs.backgroundImage).map((g, li) => { const m = g.match(/^(repeating-)?(linear|radial)-gradient\((.*)\)$/s); if (!m) return null;
        // the tile this layer paints: background-size / -position; a no-repeat layer paints nothing outside it
        const sz = (SZ[li % SZ.length] || 'auto').split(/\s+/), po = (PO[li % PO.length] || '0% 0%').split(/\s+/), rep = (RP[li % RP.length] || 'repeat');
        const dim = (v, full) => !v || v === 'auto' ? full : /%$/.test(v) ? parseFloat(v) / 100 * full : parseFloat(v) * sk;
        const tw = sz[0] === 'cover' || sz[0] === 'contain' ? bx.width : dim(sz[0], bx.width), th = sz[0] === 'cover' || sz[0] === 'contain' ? bx.height : dim(sz[1] || 'auto', bx.height);
        const off = (v, full, t) => /%$/.test(v || '0%') ? parseFloat(v || 0) / 100 * (full - t) : parseFloat(v) * sk;
        const box = { left: bx.left + off(po[0], bx.width, tw), top: bx.top + off(po[1], bx.height, th), width: tw, height: th };
        const inT = ([x, y]) => !/no-repeat/.test(rep) || (x >= box.left && x <= box.left + box.width && y >= box.top && y <= box.top + box.height);
        if (tw <= 0 || th <= 0) return { at: pts.map(() => [0, 0, 0, 0]) };
        let args = split(m[3]), geo = /^(rgba?\(|#|transparent)/.test(args[0]) ? '' : args.shift();
        const stops = args.map(a => { const c = rgba(a.replace(/^.*?(rgba?\([^)]*\)).*$/, '$1')) || (/transparent/.test(a) ? [0, 0, 0, 0] : null), q = a.match(/\)\s*([\d.]+)%\s*$/) || a.match(/^\S+\s+([\d.]+)%\s*$/); return c && { c, p: q ? +q[1] : null }; }).filter(Boolean);
        if (!stops.length) return null; if (stops[0].p === null) stops[0].p = 0; if (stops[stops.length - 1].p === null) stops[stops.length - 1].p = 100;
        for (let i = 1; i < stops.length - 1; i++) if (stops[i].p === null) { let j = i; while (stops[j].p === null) j++; stops[i].p = stops[i - 1].p + (stops[j].p - stops[i - 1].p) / (j - i + 1); }
        const at = f => { f *= 100; if (f <= stops[0].p) return stops[0].c; for (let i = 1; i < stops.length; i++) if (f <= stops[i].p) { const A = stops[i - 1], B = stops[i], k = (f - A.p) / Math.max(1e-6, B.p - A.p), a = A.c[3] + (B.c[3] - A.c[3]) * k;
            return a <= 0 ? [0, 0, 0, 0] : [0, 1, 2].map(n => (A.c[n] * A.c[3] + (B.c[n] * B.c[3] - A.c[n] * A.c[3]) * k) / a).concat(a); } return stops[stops.length - 1].c; };
        const W = box.width, H = box.height, pc = (v, u, full) => u === '%' ? +v / 100 * full : +v * sk;
        if (m[2] === 'radial') { const r = geo.match(/^([\d.]+)(%|px)\s+([\d.]+)(%|px)\s+at\s+([\d.]+)(%|px)\s+([\d.]+)(%|px)$/); if (!r) return { all: stops.map(s => s.c), inT };
          const rx = pc(r[1], r[2], W), ry = pc(r[3], r[4], H), cx = pc(r[5], r[6], W), cy = pc(r[7], r[8], H);
          return { at: pts.map(p => inT(p) ? at(Math.hypot((p[0] - box.left - cx) / rx, (p[1] - box.top - cy) / ry)) : [0, 0, 0, 0]) }; }
        const sides = { 'to top': 0, 'to right': 90, 'to bottom': 180, 'to left': 270 }, dg = !geo ? 180 : geo in sides ? sides[geo] : /^-?[\d.]+deg$/.test(geo) ? parseFloat(geo) : null;
        if (dg === null) return { all: stops.map(s => s.c), inT }; const a = dg * Math.PI / 180, len = Math.abs(W * Math.sin(a)) + Math.abs(H * Math.cos(a));
        return { at: pts.map(p => inT(p) ? at(((p[0] - box.left - W / 2) * Math.sin(a) - (p[1] - box.top - H / 2) * Math.cos(a)) / len + 0.5) : [0, 0, 0, 0]) }; }).filter(Boolean); };
      // layers behind el (top first), stopping at the first opaque colour; then composite bottom-up into candidate grounds at
      // the text's centre and corners (the worst one counts). An image ground (url) is not judged here: null.
      const grounds = (el, extra, tr) => { const lay = extra ? [extra] : [], pts = [[.5, .5], [.15, .3], [.85, .3], [.15, .7], [.85, .7]].map(([u, w]) => [tr.left + u * tr.width, tr.top + w * tr.height]);
        for (let v = el; v; v = v.parentElement) { const cs = getComputedStyle(v), o = opUp(v, null);
          if (/url\(/.test(cs.backgroundImage)) return null;
          if (/gradient/.test(cs.backgroundImage)) { const per = grad(cs, v.getBoundingClientRect(), pts); if (per.length) lay.push({ per, o }); }
          const c = rgba(cs.backgroundColor); if (c && c[3] > 0) { lay.push({ c, a: c[3] * o }); if (c[3] * o >= 0.99) break; } }
        // one candidate per sample point; a gradient layer that could not be placed contributes every stop at every point
        let cand = pts.map(() => [stageBg && stageBg[3] > 0 ? stageBg.slice(0, 3) : [255, 255, 255]]);
        for (let i = lay.length - 1; i >= 0; i--) { const l = lay[i];
          cand = cand.map((cs, k) => { if (l.c) return cs.map(b => over(l.c, l.a, b));
            // CSS paints the first listed gradient on top: composite the list bottom-up
            l.per.slice().reverse().forEach(g => { const here = g.at ? [g.at[k]] : g.inT(pts[k]) ? g.all : []; if (here.length) cs = here.flatMap(sc => cs.map(b => over(sc, sc[3] * l.o, b))); });
            return [...new Map(cs.map(c => [c.map(Math.round).join(), c])).values()].slice(0, 24); }); }
        return cand.flat(); };
      const said = new Set();
      scenes().forEach(sc => { const [s, e, ids] = sceneSpan(sc); window.render(Math.max(s, e - 0.5));
        sc.querySelectorAll('*').forEach(x => { if (x.closest('#cap,.s-cursor,.logo,.logo-bug,.bgword,[data-ambient],.cam .shot,img,video,.g-mosaic,.g-grid,.g-glow,defs,mask,clipPath')) return;
          const svg = x instanceof SVGElement; if (svg && x.tagName !== 'text') return;
          if (![...x.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return;
          const r = x.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return;
          for (let v = x; v && v !== sc; v = v.parentElement) { const cs = getComputedStyle(v); if (parseFloat(cs.opacity) < 0.3 || cs.visibility === 'hidden' || cs.display === 'none') return; }
          const cs = getComputedStyle(x); let fg, fa, gs, px;
          if (svg) { const f = rgba(cs.fill); if (!f) return; fg = f; fa = f[3] * parseFloat(cs.fillOpacity || 1) * opUp(x, sc);
            // the box the label sits on: the nearest earlier filled shape in its group whose box holds the label's centre
            let box = null; const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
            for (let g = x.parentElement; g && !box && g.tagName !== 'svg'; g = g.parentElement)
              for (const sh of g.querySelectorAll(':scope > rect, :scope > path, :scope > circle, :scope > ellipse, :scope > polygon')) {
                const b = sh.getBoundingClientRect(), sf = rgba(getComputedStyle(sh).fill);
                if (sf && sf[3] > 0 && b.width > r.width * 0.8 && cx > b.left && cx < b.right && cy > b.top && cy < b.bottom) box = { c: sf, a: sf[3] * parseFloat(getComputedStyle(sh).fillOpacity || 1) * opUp(sh, x.closest('svg')) }; }
            gs = grounds(x.closest('svg'), box, r); px = r.height / sk / 1.2; }
          else { fg = rgba(cs.color); if (!fg) return; fa = fg[3] * opUp(x, sc); gs = grounds(x, null, r); px = parseFloat(cs.fontSize); }
          if (!gs) return;
          if (fa < 0.3) return;
          const need = px >= 24 || (px >= 18.6 && parseInt(cs.fontWeight) >= 600) ? 3 : 4.5;
          let worst = 99, wb = null; gs.forEach(b => { const f = over(fg, fa, b), a = L(f), c = L(b), q = (Math.max(a, c) + 0.05) / (Math.min(a, c) + 0.05); if (q < worst) { worst = q; wb = b; } });
          if (worst >= need) return;
          const t = x.textContent.trim().replace(/\s+/g, ' ').slice(0, 36), k = ids.join('+') + t; if (said.has(k)) return; said.add(k);
          out.push(`CONTRAST ${ids.join('+')}: "${t}" is ${worst.toFixed(1)}:1 on its ground (${svg ? cs.fill : cs.color}${fa < 0.99 ? ' at ' + fa.toFixed(2) : ''} on rgb(${wb.map(Math.round).join(', ')}), ${Math.round(px)} px); needs >= ${need}:1: pick the text colour for this ground (light type on primary or dark grounds, dark on light), or set the container's own --bg/--muted/--panel tokens (a light card on a primary video inherits the primary)`); }); }); }
    if (shorts) { const ps = []; Q('[data-cam]').forEach(el => { if (el.dataset.cam === 'auto' || el._self || !el._keys) return; el._keys.forEach(k => { if (k.s >= 1.05) ps.push([el, k]); }); });
      // house style: a whole desktop screen per scene, the named line lit with a band, at most ONE calm push per scene (<= 1.45x)
      const byScene = {}; ps.forEach(([el, k]) => { const sc = el.closest('.scene'), id = sc ? sc.dataset.beats : '?'; (byScene[id] = byScene[id] || []).push(k); });
      Object.entries(byScene).forEach(([id, ks]) => { if (ks.length > 1) out.push(`PUSH shorts ${id}: ${ks.length} camera pushes in one scene: at most one calm push per scene (<= 1.45x), the named line lit with a .mark band`); });
      ps.forEach(([el, k]) => { if (k.s > 1.46) out.push(`PUSH shorts: a ${k.s.toFixed(2)}x push at ${k.t.toFixed(1)}s: the house limit is 1.45x (a deeper push reads as a zoomed screen)`); });
      ps.forEach(([el, k]) => { if ((el._dur || 1.6) < 1.0) out.push(`PUSH shorts: the push at ${k.t.toFixed(1)}s lasts ${el._dur}s: ease it over >= 1 s (data-cam-dur)`); }); }
    // reel-only features (approved exemptions; styles.md "Reel"): a glow ground on a light scene, moving
    // text chips and snap camera moves are allowed on type reel only
    // Brand motion lint (references/brand-motion.md):
    //   STAGGER    peer siblings (same tag + first class) that enter < 80 ms apart, or out of reading (DOM) order inside a 150 ms run: elements entering
    //              together stagger 80-120 ms in reading order (data-cascade on their parent). Frame-0 intro elements (the
    //              HOOK ruling: logo + claim whole on frame 0) and logos are exempt.
    //   TYPEHEAD   typewriter (data-fx="type") on a heading: per-character typing is for body text only
    //   TILT       a perspective tilt over 4 deg on anything, or an in-plane rotation over 4 deg on a product frame
    //   GROUNDNAME an unknown data-ground token (it silently draws nothing); BGLOUD a shimmer ground over 50% or outside 1x-4x
    { const lab = el => ((el.textContent || '').trim() || el.getAttribute('class') || el.tagName).replace(/\s+/g, ' ').slice(0, 26);
      const scn = el => { const sc = el.closest('.scene'); return sc ? sc.dataset.beats : '?'; };
      const grp = new Map();
      Q('[data-at]').forEach(el => { if (el.closest('.logo,.logo-bug,.logo-top,.logo-slot,#cap,.char,.edge') || el.matches('[data-draw],[data-kt]')) return;
        const t0 = at(el, 'at'); if (!(t0 > 0.05)) return;
        // peers only (same parent, tag and first class: cards in a row, list items, diagram nodes); a node entering with its
        // own edge or label, or a step with its number, is one unit and enters together by design
        const p = el.parentNode, key = el.tagName + '.' + ((el.getAttribute('class') || '').trim().split(/\s+/)[0] || '');
        if (!grp.has(p)) grp.set(p, new Map()); const kg = grp.get(p); if (!kg.has(key)) kg.set(key, []); kg.get(key).push([el, t0]); });
      grp.forEach(kg => kg.forEach(list => { if (list.length < 2) return;
        const byT = list.slice().sort((a, b) => a[1] - b[1]);
        for (let i = 1; i < byT.length; i++) if (byT[i][1] - byT[i - 1][1] < 0.075) {
          out.push(`STAGGER ${scn(byT[i][0])}: "${lab(byT[i - 1][0])}" and "${lab(byT[i][0])}" enter ${((byT[i][1] - byT[i - 1][1]) * 1000) | 0} ms apart (brand: 80-120 ms between elements entering together, in reading order): put data-cascade on their parent or give each its own word`); break; }
        for (let i = 1; i < list.length; i++) { const d = list[i][1] - list[i - 1][1];
          if (d < -0.005 && d > -0.15) { out.push(`STAGGER ${scn(list[i][0])}: "${lab(list[i][0])}" enters before "${lab(list[i - 1][0])}" that precedes it (brand: a cascade follows reading order)`); break; } } }));
      Q('[data-fx="type"]').forEach(el => { const fs = parseFloat(getComputedStyle(el).fontSize) || 0;
        if (el.matches('h1,h2,h3,.ttl,.title,.headline,.hero,.big') || el.closest('h1,h2,h3,.ttl,.title,.headline') || fs >= 44)
          out.push(`TYPEHEAD ${scn(el)}: "${lab(el)}" (${fs | 0} px) types per character: typewriter is for body text only (brand); a heading uses the Settle (data-fx up/down/left/right) or the Emerge (data-fx="blur")`); });
      const seenT = new Set();
      scenes().forEach(sc => { const [s0, e0] = sceneSpan(sc); window.render(Math.max(s0, e0 - 0.1));
        sc.querySelectorAll('*').forEach(x => { if (x instanceof SVGElement || x.closest('.char,.s-cursor,.ring,.rk-ring')) return;
          const tf = getComputedStyle(x).transform; if (!tf || tf === 'none') return; const m = new DOMMatrix(tf);
          const nx = m.m12 * m.m23 - m.m13 * m.m22, ny = m.m13 * m.m21 - m.m11 * m.m23, nz = m.m11 * m.m22 - m.m12 * m.m21;
          const tilt = Math.acos(Math.min(1, Math.abs(nz) / (Math.hypot(nx, ny, nz) || 1))) * 180 / Math.PI;
          const rot = Math.abs(Math.atan2(m.m12, m.m11) * 180 / Math.PI);
          if (seenT.has(x)) return;
          if (tilt > 4.05) { seenT.add(x); out.push(`TILT ${sc.dataset.beats}: "${lab(x)}" is tilted ${tilt.toFixed(1)} deg (brand: perspective tilt <= 4 deg; .tilt-l / .tilt-r on a wrapper)`); }
          else if (rot > 4.05 && rot < 175.95 && x.matches(FRAMES + ',.panel')) { seenT.add(x); out.push(`TILT ${sc.dataset.beats}: product frame "${lab(x)}" is rotated ${rot.toFixed(1)} deg in plane (brand: <= 4 deg)`); } }); });
      const GROUNDS = ['mosaic', 'tiles', 'glow', 'grid-dark', 'grid-light', 'ambient'];
      scenes().forEach(sc => { (sc.dataset.ground || '').split(/\s+/).filter(Boolean).forEach(g => { if (!GROUNDS.includes(g)) out.push(`GROUNDNAME ${sc.dataset.beats}: data-ground "${g}" is not a ground (${GROUNDS.join(', ')}): it draws nothing`); });
        const op = parseFloat(sc.dataset.groundOpacity || 0.5), sp = parseFloat(sc.dataset.groundSpeed || 1);
        // GRIDLOOK (house ruling: never use this background on a non-header slide): grid-dark / ambient go on header
        // slides only (.vcard: intro, chapter, outro). On a content slide the primary field kills contrast (SVG labels escape CONTRAST)
        if (sc._grid && sc._grid.mode !== 'grid-light' && !sc.classList.contains('vcard'))
          out.push(`GRIDLOOK ${sc.dataset.beats}: a ${sc._grid.mode} ground on a non-header slide (house ruling: grid-dark / ambient only on header slides: intro, chapter, outro .vcard): use grid-light or no ground here`);
        if (sc._grid && (op > 0.5 || sp < 1 || sp > 4)) out.push(`BGLOUD ${sc.dataset.beats}: shimmer ground at opacity ${op}, speed ${sp}x (brand: opacity <= 0.5, speed 1x-4x; the engine clamps it, so set what you mean)`); }); }
    if (!isReel()) {
      scenes().forEach(sc => { if (/\bglow\b/.test(sc.dataset.ground || '')) out.push(`GLOW ${sc.dataset.beats}: a glow ground is a reel-only treatment (an exemption); elsewhere it is a second hero gradient: drop "glow" from data-ground`); });
      Q('[data-ambient]').forEach(el => out.push(`AMBIENT "${el.textContent.trim().slice(0, 30)}": moving text chips are reel-only (an exemption); text never moves on other types (G11)`));
      Q('[data-cam-ease="snap"]').forEach(el => { const sc = el.closest('.scene'); out.push(`CAMFAST ${sc ? sc.dataset.beats : '?'}: snap camera moves are reel-only (an exemption); other types ease over data-cam-dur >= 1 s`); });
    }
    return out.concat(cursorLint());
  };
  // cursor pills keep their margin (the MARGIN rule; a style test's pill touched its card): at every rest of a named
  // cursor, the name pill is either inside a painted box with >= 8 px to spare or clear of it by >= 8 px, and inside the
  // safe box. Hard lines OVERLAP / SAFE (review G5)
  function cursorLint() { const out = [], st = () => document.getElementById('stage').getBoundingClientRect();
    Q('.s-cursor').forEach(el => { const pill = el._pill, sc = el.closest('.scene'); if (!pill || !sc || sc.dataset.overlapOk !== undefined) return; const K = el._keys, seen = new Set();
      K.forEach((k, i) => { const nx = K[i + 1]; if (nx && nx.t - k.t < 0.35) return; const t = Math.min(k.t + 0.05, el._to - 0.05); if (t < el._from) return; window.render(t);
        if (+el.style.opacity < 0.5 || sc.style.visibility === 'hidden') return; const s0 = st(), pr = pill.getBoundingClientRect(), P = { l: pr.left - s0.left, t: pr.top - s0.top, r: pr.right - s0.left, b: pr.bottom - s0.top };
        if ((P.l < SAFE[0] - 2 || P.r > SAFE[2] + 2 || P.t < SAFE[1] - 2 || P.b > SAFE[3] + 2) && !seen.has('safe')) { seen.add('safe'); out.push(`SAFE ${sc.dataset.beats}: cursor pill "${el.dataset.name}" at ${t.toFixed(1)}s sits outside the safe box`); }
        sc.querySelectorAll('*').forEach(bx => { if (bx.closest('.s-cursor') || bx.matches(NOBOX) || bx.closest('svg,.char,#cap')) return; const cs = getComputedStyle(bx);
          const bg = cs.backgroundColor, painted = (bg && !/rgba\([^)]*,\s*0\)$/.test(bg) && bg !== 'transparent') || (parseFloat(cs.borderTopWidth) > 0.5 && cs.borderTopStyle !== 'none'); if (!painted) return;
          let v = bx, vis = true; while (v && v !== sc) { const c2 = getComputedStyle(v); if (parseFloat(c2.opacity) < 0.5 || c2.visibility === 'hidden') { vis = false; break; } v = v.parentElement; } if (!vis) return;
          const r = bx.getBoundingClientRect(), Bx = { l: r.left - s0.left, t: r.top - s0.top, r: r.right - s0.left, b: r.bottom - s0.top }; if (Bx.r - Bx.l < 40 || Bx.b - Bx.t < 24) return;
          const inside = P.l >= Bx.l + 8 && P.r <= Bx.r - 8 && P.t >= Bx.t + 8 && P.b <= Bx.b - 8, clear = P.r <= Bx.l - 8 || P.l >= Bx.r + 8 || P.b <= Bx.t - 8 || P.t >= Bx.b + 8;
          const key = bx.className + '|' + i; if (!inside && !clear && !seen.has(bx)) { seen.add(bx); out.push(`OVERLAP ${sc.dataset.beats}: cursor pill "${el.dataset.name}" at ${t.toFixed(1)}s touches the edge of .${String(bx.className).split(' ')[0] || bx.tagName} (keep it >= 8 px inside or clear of the box: move the key)`); } }); }); });
    return out; }
  // CUTTEXT (the NEVER rule): at every camera key's settle, and at the end of each scene, no OCR'd text line may straddle the
  // edge of a product frame. Frames without a sidecar (window.TEXTBOX) are not checked: render.mjs writes them.
  // BAND (9:16): product frames in a scene must be >= 45% of the frame height (otherwise "content sits in a thin middle band").
  const FRAMES = '.browser,.shot,.phone,.textcard,.bleed';
  window.textLint = () => {
    const out = [], seen = new Set();
    Q('[data-cam]').forEach(el => { if (el._self) return; const B_ = el._tb || camBoxes(el), scn = el.closest('.scene'); if (!B_ || !scn) return;
      // settled framings only (a key whose successor starts before it settles is a move, not a framing)
      const K_ = el._keys || [], D_ = el._dur || 1.6, ts = [sceneSpan(scn)[0] + 0.2, ...K_.filter((k, i) => !K_[i + 1] || K_[i + 1].t >= k.t + D_).map(k => k.t + D_ + 0.05), sceneSpan(scn)[1] - 0.35];
      const [s, e, ids] = sceneSpan(scn); ts.splice(0, ts.length, ...ts.filter(x => x > s - 0.3 && x < e));
      ts.forEach(t => { window.render(t); const w = el._win || [1, 0.5, 0.5], c = winCuts(B_, ...w, 0.003, el._vh || 1);
        if (c.length && !seen.has(ids + c[0][4])) { seen.add(ids + c[0][4]); const hc = 0.5 / w[0], cx = Math.min(1 - hc, Math.max(hc, w[1])), b = c[0];
          const cy = Math.min(1 - hc, Math.max(hc, w[2])), mx = b[5] || 0.003, my = b[6] || 0.003;
          const edge = b[0] < cx - hc + mx ? 'left' : b[2] > cx + hc - mx ? 'right' : b[1] < cy - hc + my ? 'top' : 'bottom';
          out.push(`CUTTEXT ${ids.join('+')} at ${t.toFixed(1)}s: "${String(b[4]).slice(0, 40)}" is cut at the ${edge} edge of the frame (${w[0].toFixed(2)}x): crop the source to whole lines (textsafe.py crop), a taller frame, or a .textcard`); } }); });
    // DOM text clipped by its own frame (a hotspot tip past the screen edge, a chip row past a card)
    scenes().forEach(sc => { const [s0, e0, ids] = sceneSpan(sc); window.render(e0 - 0.5); const st = document.getElementById('stage').getBoundingClientRect();
      const walk = el => { for (const c of el.childNodes) { if (c.nodeType === 1) { if (!c.matches('.bgword,.vcard .big,.qm,#cap')) walk(c); continue; }
        if (c.nodeType !== 3 || !c.textContent.trim()) continue; let v = el, vis = true; while (v && v !== sc) { const cs = getComputedStyle(v); if (parseFloat(cs.opacity) < 0.5 || cs.visibility === 'hidden') { vis = false; break; } v = v.parentElement; } if (!vis) continue;
        const rg = document.createRange(); rg.selectNodeContents(c); const r = rg.getBoundingClientRect(); if (!r.width) continue;
        for (let a = el; a && a !== sc.parentElement; a = a.parentElement) { const cs = getComputedStyle(a); if (cs.overflowX === 'visible' && cs.overflowY === 'visible' && a.id !== 'stage') continue;
          const b = a.getBoundingClientRect(); const inside = r.left >= b.left - 2 && r.right <= b.right + 2 && r.top >= b.top - 2 && r.bottom <= b.bottom + 2, outside = r.right <= b.left || r.left >= b.right || r.bottom <= b.top || r.top >= b.bottom;
          if (!inside && !outside) { out.push(`CUTTEXT ${ids.join('+')}: "${c.textContent.trim().slice(0, 36)}" is clipped by its frame (${a.className || a.tagName}) at ${(e0 - 0.5).toFixed(1)}s`); return; } } } };
      walk(sc); });
    // MARKEDGE: a .mark band's side edge within 0.6 of a glyph height of the start or end of a line it lights reads as a
    // container edge touching the text (review G10 flags it as a cut line). Measured on the still's OCR boxes.
    Q('.mark').forEach(mk => { const host = mk.parentElement, img = host && host.querySelector(':scope > img'), tb = img && (window.TEXTBOX || {})[img.getAttribute('src')];
      if (!tb) return; const [W, H] = tb.size, st = mk.style, L = parseFloat(st.left) / 100 * W, R = L + parseFloat(st.width) / 100 * W, T = parseFloat(st.top) / 100 * H, Bm = T + parseFloat(st.height) / 100 * H;
      if (![L, R, T, Bm].every(Number.isFinite)) return; const sc = mk.closest('.scene');
      for (const b of tb.boxes) { const gy0 = b[1] + 0.15 * b[3], gy1 = b[1] + 0.85 * b[3], gh = gy1 - gy0; if (gy1 <= T || gy0 >= Bm) continue;
        const a = 0.6 * gh, x0 = b[0], x1 = b[0] + b[2];
        if ((Math.abs(L - x0) < a) || (Math.abs(R - x1) < a)) { out.push(`MARKEDGE ${sc ? sc.dataset.beats : '?'}: .mark (${mk.dataset.on || ''}) has an edge ${Math.min(Math.abs(L - x0), Math.abs(R - x1)).toFixed(0)} px from the end of "${String(b[4]).slice(0, 30)}" (keep >= ${a.toFixed(0)} px: 0.6 of a glyph; move the edge into clear space)`); break; } } });
    Q('.textcard pre').forEach(pr => { if (pr.scrollWidth > pr.clientWidth + 1) { const sc = pr.closest('.scene'); out.push(`CUTTEXT ${sc ? sc.dataset.beats : '?'}: a .textcard line is wider than the card (${pr.scrollWidth} > ${pr.clientWidth} px): data-fit on the pre, a smaller --tc-fs, or break the line at a space`); } });
    if (FMT === '9x16') scenes().forEach(el => { if (!contentScene(el)) return; const fr = [...el.querySelectorAll(FRAMES)].filter(f => !f.parentElement.closest(FRAMES) && !f.matches('.bleed')); if (!fr.length) return;
      const [, e, ids] = sceneSpan(el); window.render(e - 0.6); el.querySelectorAll('.kb').forEach(k => k.style.transform = 'none');
      // hard, no opt-out: < 45% of the FRAME height fails; aim 50-55% (the content box is 300..1360 =
      // 55% of 1920, so a one-line headline plus a tall card is the ceiling). Record narrow (styles.md) so the card can be tall.
      const hsum = fr.reduce((a, f) => a + f.getBoundingClientRect().height, 0), share = hsum / 1920;
      // house style (reviewers: "It should have been the normal desktop screen"): a WHOLE desktop screen (landscape frame,
      // >= 85% of the frame width) is exempt: it is ~28% of a 9:16 frame by nature, and blowing it up is the regression
      const whole = fr.every(f => { const r = f.getBoundingClientRect(); return r.width >= 0.85 * 1080 * 0.9 && r.width / Math.max(1, r.height) >= 1.4; });
      if (whole) return;
      if (share < 0.45) out.push(`BAND ${ids.join('+')}: product frames are ${(share * 100) | 0}% of the 9:16 frame height (fail < 45%, aim 50-55%: a one-line headline (~58 px) and a tall card from a narrow capture (styles.md "Record narrow"), --shot-ar 4/5 or taller, two stacked panels)`);
      else if (share < 0.5) out.push(`NOTE BAND ${ids.join('+')}: product frames are ${(share * 100) | 0}% of the frame height (aim 50-55%)`); });
    return out;
  };
  // every product frame on screen at t, in stage px (review.py's OCR "text clipped at a frame edge" gate)
  window.mediaFrames = t => { window.render(t); const st = document.getElementById('stage').getBoundingClientRect();
    return Q(FRAMES).filter(f => { let v = f; while (v && v.id !== 'stage') { const cs = getComputedStyle(v); if (cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.5) return false; v = v.parentElement; } return true; })
      .map(f => { const r = (f.querySelector('.screen,.vp') || f).getBoundingClientRect(), sc = f.closest('.scene'); return { scene: sc ? sc.dataset.beats : '', rect: [r.left - st.left, r.top - st.top, r.right - st.left, r.bottom - st.top].map(Math.round) }; }); };

  const trOf = (el, i) => el.dataset.tr || (i % 2 ? (H.dataset.tr || 'push') : 'fade');
  // when a boundary's transition starts: 0.3 s before the scene for fades and pushes (the Enter curve is ~96% in by then); an
  // iris eases IN (slow start), so it starts its whole length + 0.15 s early and is complete before the first word
  // (a launch video review: "the transitions between screens change? or the voice got moved?")
  // dots (the halftone dissolve of the film grammar) starts its whole length early too: a half-grown dot screen over
  // the first word would read as noise
  const trLead = (kind, D) => kind === 'iris' ? D + 0.15 : kind === 'dots' ? D : 0.3;
  function sceneFrame(el, t, i, sc) {
    // one synchronized transition per boundary, typed by the INCOMING scene; window [start-lead, start-lead+D] (trLead)
    const [s, e] = sceneSpan(el), D = parseFloat(el.dataset.trd || 0.45), tin = trOf(el, i);
    const fin = i === 0 ? 1 : tin === 'cut' ? (t >= s ? 1 : 0) : enterE(clamp((t - s + trLead(tin, D)) / D));   // brand Enter in, Exit out
    const nx = sc[i + 1]; let fout = 0, tout = 'fade';
    if (nx) { const [ns] = sceneSpan(nx), nd = parseFloat(nx.dataset.trd || 0.45); tout = trOf(nx, i + 1); fout = tout === 'cut' ? (t >= ns ? 1 : 0) : (legacyEase() ? expo : BR_EXIT)(clamp((t - ns + trLead(tout, nd)) / nd)); }
    let op = 1, tf = '', clip = 'none', mask = '';
    const W = SIZE[0], Hh = SIZE[1];
    if (fin < 1) {
      if (tin === 'fade') { op = fin; tf = `scale(${1 + (1 - fin) * 0.015})`; }
      else if (tin === 'push') { op = fin; tf = `translateX(${(1 - fin) * W * 0.05}px)`; }
      else if (tin === 'rise') { op = fin; tf = `translateY(${(1 - fin) * Hh * 0.06}px)`; }
      else if (tin === 'zoom') { op = fin; tf = `scale(${1.08 - 0.08 * fin})`; }
      else if (tin === 'wipe') clip = `inset(0 ${(1 - fin) * 100}% 0 0)`;
      else if (tin === 'iris') {
        // data-tr-origin="86% 80%": a corner circle wipe (reel study), eased in, its radius reaching the farthest corner
        if (el.dataset.trOrigin) { const [ox, oy] = el.dataset.trOrigin.split(/\s+/).map((v, j) => parseFloat(v) / 100 * SIZE[j]), R0 = Math.max(...[[0, 0], [W, 0], [0, Hh], [W, Hh]].map(([x, y]) => Math.hypot(x - ox, y - oy)));
          clip = `circle(${(R0 * Math.pow(clamp((t - s + trLead('iris', D)) / D), 1.6)).toFixed(1)}px at ${ox.toFixed(0)}px ${oy.toFixed(0)}px)`; }
        else clip = `circle(${fin * 75}% at 50% 50%)`; }
      else if (tin === 'dots') {
        // halftone dissolve (data-tr="dots", for a section change, data-trd ~0.9): the incoming scene appears through a dot
        // screen whose dots grow everywhere while a solid edge sweeps across from data-tr-origin's side ("0% 50%" = from the
        // left); nothing moves, so text is never mid-motion. Pure function of t; the old scene stays whole underneath
        const c = parseFloat(el.dataset.trCell || 18), p = clamp((t - s + trLead('dots', D)) / D), r = (p * c * 0.75).toFixed(2);
        const ox = el.dataset.trOrigin ? parseFloat(el.dataset.trOrigin) : 0, a = (p * 140 - 40).toFixed(1), deg = ox > 50 ? 270 : 90;
        mask = `radial-gradient(circle, #000 ${r}px, transparent ${(+r + 0.8).toFixed(2)}px) 0 0 / ${c}px ${c}px, linear-gradient(${deg}deg, #000 ${a}%, transparent ${(+a + 22).toFixed(1)}%)`; }
      else if (tin === 'cut') op = 0;
    }
    if (fout > 0) {
      if (tout === 'wipe') clip = `inset(0 0 0 ${fout * 100}%)`;
      else if (tout === 'iris' || tout === 'cut' || tout === 'dots') { if (fout >= 1) op = 0; }
      else {
        op = Math.min(op, 1 - fout);
        if (tout === 'push') tf = `translateX(${-fout * W * 0.05}px)`;
        else if (tout === 'rise') tf = `translateY(${-fout * Hh * 0.04}px)`;
        else if (tout === 'zoom') tf = `scale(${1 + 0.06 * fout})`;
      }
    }
    // cards (intro / outro) hold still once built: a title card is text, and a drifting card jitters (G11). Its life comes from
    // the entrances, the logo spring and the voice; review G7 treats the intro and the final card as declared holds
    el.style.opacity = op; el.style.transform = tf; el.style.clipPath = clip;
    if (mask || el._masked) { el.style.webkitMask = mask; el.style.mask = mask; el._masked = !!mask; }
    el.style.visibility = (i > 0 && fin <= 0) || (nx && fout >= 1) ? 'hidden' : 'visible';
    const p = clamp((t - s) / Math.max(1, e - s));
    const kb = el.querySelector(':scope .kb');
    if (kb) {
      // no slow scene push (it was 1.0 -> 1.03 over every scene: the jitter reviewers saw) and, by default, no punch-in on
      // shorts either (reviewers: "weird zoom ins"): a short changes every 2-3 s through kinetic type, cuts and entrances.
      // html[data-punch="1"] brings back the 0.22 s per-line punch-in (it settles and holds)
      let z = 1;
      if (H.dataset.motion === 'kinetic' && H.dataset.punch === '1') { TL.lines.filter(l => l.start > s + 0.2 && l.start < e).forEach(l => { z += 0.035 * expo(clamp((t - l.start) / 0.22)); }); z = Math.min(z, 1.08); }
      kb.style.transform = z === 1 ? '' : `scale(${Math.min(z, el._kbMax || 1.08).toFixed(4)})`;
    }
  }
  function fx(el, p, kind) {
    const q = 1 - p;
    switch (kind) {
      case 'pop': return [p, `scale(${0.9 + 0.1 * p})`];
      case 'spring': return [1, `scale(${0.92 + 0.08 * spring(p * 1.6)})`];   // brand logo entrance: hard cut in, spring 0.92 -> 1
      case 'slam': return [clamp(p * 2.5), `scale(${1 + 0.35 * q})`];
      case 'left': return [p, `translateX(${Math.round(q * -40)}px)`];   // whole pixels: text never sits between two
      case 'right': return [p, `translateX(${Math.round(q * 40)}px)`];
      case 'down': return [p, `translateY(${Math.round(q * -24)}px)`];
      case 'fade': return [p, 'none'];
      case 'settle': return [clamp(p * 4), p >= 1 ? 'none' : `translate(${Math.round(el._sx * (1 - p))}px,${Math.round(el._sy * (1 - p))}px) scale(${(el._ss + (1 - el._ss) * p).toFixed(4)})`];
      case 'type': return [p > 0 ? 1 : 0, 'none'];
      case 'blur': el.style.filter = p < 1 ? `blur(${q * 14}px)` : ''; return [p, 'none'];
      case 'wipe': el.style.clipPath = p < 1 ? `inset(-8% ${q * 100}% -8% -2%)` : ''; return [p > 0 ? 1 : 0, 'none'];
      case 'iris': {   // element circle wipe (launch intros: reveal a layer from a corner, data-fx-origin "86% 80%" of its own box);
        // eased in (p^1.6) like the scene iris, its radius reaching the box's farthest corner; nothing moves, so text stays still
        const w = el.offsetWidth, h = el.offsetHeight, [ox, oy] = (el.dataset.fxOrigin || '86% 80%').split(/\s+/).map((v, j) => parseFloat(v) / 100 * (j ? h : w));
        const R = Math.max(...[[0, 0], [w, 0], [0, h], [w, h]].map(([x, y]) => Math.hypot(x - ox, y - oy)));
        el.style.clipPath = p < 1 ? `circle(${(R * p).toFixed(1)}px at ${ox.toFixed(0)}px ${oy.toFixed(0)}px)` : ''; return [p > 0 ? 1 : 0, 'none']; }
      default: return [p, `translateY(${Math.round(q * 24)}px)`];
    }
  }
  window.render = t0 => {
    const prog = document.getElementById('prog'); if (prog) prog.style.width = (100 * clamp(t0 / TL.total)) + '%';
    const sc = scenes(); sc.forEach((el, i) => sceneFrame(el, t0, i, sc));
    // loop tail (shorts, html[data-loop="1"]): over the last LOOP s the first scene comes back exactly as at frame 0, so the
    // platform's replay is seamless. Elements of scene 1 are drawn at t = 0 during the tail.
    const lp = window.LOOP ? clamp((t0 - (TL.total - window.LOOP)) / window.LOOP) : 0, s0 = sc[0];
    if (lp > 0) { sc.forEach((el, i) => { if (i > 0) el.style.opacity = (parseFloat(el.style.opacity || 1) * (1 - clamp(lp * 2))).toFixed(3); });   // out first,
      s0.style.visibility = 'visible'; s0.style.opacity = cubic(clamp(lp * 2 - 1));                                                                 // then frame 0 in s0.style.transform = ''; s0.style.clipPath = 'none'; s0.style.zIndex = 7;
      const kb0 = s0.querySelector(':scope .kb'); if (kb0) kb0.style.transform = 'scale(1)'; }
    else if (s0) s0.style.zIndex = '';
    const T = el => (lp > 0 && s0.contains(el)) ? 0 : t0;
    const t = t0;
    Q('[data-at]').forEach(el => { const t = T(el);
      const kind = el.dataset.fx || 'up', dur = parseFloat(el.dataset.dur || (kind === 'slam' ? 0.3 : kind === 'settle' ? 0.6 : 0.45));
      const t0 = at(el, 'at'), p = kind === 'spring' ? clamp((t - t0) / 0.9) : kind === 'settle' ? (legacyEase() ? ioc : shiftE)(clamp((t - t0) / dur)) : kind === 'iris' ? Math.pow(clamp((t - t0) / dur), 1.6) : enterE(clamp((t - t0) / dur));
      const u = el.dataset.until ? (legacyEase() ? cubic : BR_EXIT)(clamp((t - ref(el.dataset.until, el.dataset.ud)) / 0.35)) : 0;   // brand Exit
      const [o, tf] = fx(el, p, kind); const g = el._ghost || 0;
      el.style.opacity = (g + (1 - g) * (kind === 'spring' && t < t0 ? 0 : o)) * (1 - u); el.style.transform = g && p < 1 ? 'none' : tf;
      // a ghost reserves its shape, never its words (reviewers: "already on the screen so it's hard to not read"): text in a
      // ghosted element stays transparent until its trigger, so the viewer can't read ahead of the voice
      if (g) el.classList.toggle('ghosting', t < t0);
      if (kind === 'type' && el._full !== undefined) { const cps = parseFloat(el.dataset.cps || 28); el.textContent = el._full.slice(0, Math.max(0, Math.floor((t - t0) * cps))); }
    });
    // data-until without data-at (and without data-on, whose --on it turns off): the element simply leaves at the ref. It
    // used to be ignored, so a block meant to clear the stage (a closing line under the CTA) stayed on top of the wordmark
    Q('[data-until]:not([data-at]):not([data-on]):not(.s-cursor)').forEach(el => { const u = cubic(clamp((T(el) - ref(el.dataset.until, el.dataset.ud)) / 0.35)); el.style.opacity = u > 0 ? (1 - u).toFixed(3) : ''; });
    Q('[data-kt]').forEach(el => { const kf = el.dataset.ktFx || 'rise', t = T(el);
      el.querySelectorAll('.ktw').forEach(w => { const p = expo(clamp((t - +w.dataset.t) / (kf === 'slam' ? 0.22 : 0.35)));
        if (kf === 'ink') { const c = cubic(clamp((t - +w.dataset.t - 0.08) / 0.4)), q = cubic(clamp((t - +w.dataset.t) / 0.32));   // 35% in the emphasis colour, then its own
          w.style.opacity = t < +w.dataset.t ? 0 : (0.35 + 0.65 * q).toFixed(3); w.style.transform = q >= 1 ? '' : `translateY(${Math.round(8 * (1 - q))}px)`;
          w.style.color = c >= 1 || !w._fin ? '' : `rgb(${w._fin.map((v, j) => Math.round(lerp(w._from[j], v, c))).join(',')})`; return; }
        w.style.opacity = kf === 'slam' ? clamp(p * 3) : p;
        w.style.transform = kf === 'pop' ? `scale(${0.8 + 0.2 * p})` : kf === 'slam' ? `scale(${1 + 0.4 * (1 - p)})` : `translateY(${(1 - p) * 0.35}em)`; }); });
    Q('[data-on]').forEach(el => { const tt = T(el), off = el.dataset.until && el.dataset.at === undefined ? cubic(clamp((tt - ref(el.dataset.until, el.dataset.ud)) / 0.35)) : 0;
      el.style.setProperty('--on', (cubic(clamp((tt - at(el, 'on', 'od')) / 0.4)) * (1 - off)).toFixed(3)); });   // data-until turns a lit mark off again
    Q('.edge [data-tip]').forEach(h => { const k = h._tip; if (!k || !k.len) return; const on = parseFloat(k.p.style.getPropertyValue('--on')) || 0;
      if (on >= 0.999) { if (h._last !== 1) { h.setAttribute('transform', k.base); h.style.opacity = ''; h._last = 1; } return; }
      const s = on * k.len, P = k.p.getPointAtLength(s), P0 = k.p.getPointAtLength(Math.max(0, s - 1)), P1 = k.p.getPointAtLength(Math.min(k.len, Math.max(s, 1)));
      const ang = Math.atan2(P1.y - P0.y, P1.x - P0.x) * 180 / Math.PI; h._last = on;
      h.setAttribute('transform', `translate(${P.x.toFixed(1)} ${P.y.toFixed(1)}) rotate(${ang.toFixed(2)})`);
      h.style.opacity = clamp(s / (0.9 * k.L)).toFixed(3); });
    Q('[data-dim]').forEach(el => { const p = cubic(clamp((T(el) - at(el, 'dim', 'dd')) / 0.5)); el.style.filter = p > 0 ? `opacity(${1 - 0.68 * p})` : ''; });
    Q('[data-grow]').forEach(el => {   // data-ease="count": the count-up's curve, so a bar beside its number arrives with it
      const u = clamp((t - at(el, 'grow', 'gd')) / 1.1), p = el.dataset.ease === 'count' ? countEase(u) : cubic(u), v = parseFloat(el.dataset.v) / 100;
      el.style.transform = el.dataset.axis === 'y' ? `scaleY(${p * v})` : `scaleX(${p * v})`;
      el.style.setProperty('--p', p * v); el.parentNode.style.setProperty('--p', p * v);
    });
    Q('[data-fill]').forEach(el => { const p = cubic(clamp((t - at(el, 'fill', 'fd')) / parseFloat(el.dataset.dur || 1.1))); el.style.setProperty('--p', p * parseFloat(el.dataset.v || 100) / 100); });
    Q('[data-count]').forEach(el => {
      // a count-up never holds its start value on screen: before its word the number slot is blank (layout kept), then it
      // ramps with an ease-out, so the first frame shown is already ~20% of the way and the zero never reads as data
      // (an early cut: "0.0%" sat under "bare tables" for a second, then again on the right after the arrow). Every count starts
      // from 0: each number is its own element (a reel review: "the % graph starts at 31% which is odd", the 83.2%
      // counted up from the 31.8 beside it). data-from is ignored and fails the lint (COUNTFROM).
      const t0 = at(el, 'count', 'cd'), b = parseFloat(el.dataset.v);
      const p = t >= t0 ? countEase(clamp((t - t0) / 1.1)) : 0;
      el.textContent = (el.dataset.pre || '') + (b * p).toFixed(parseInt(el.dataset.dec || 0)) + (el.dataset.suf || '');
      el.style.visibility = t < t0 ? 'hidden' : '';
      // reserve the FINAL value's width from frame 0 so a growing count ("8.3%" -> "83.2%") never re-centres its row
      // (31.8% once jumped left as the 83.2% beside it counted up)
      if (!el._minw) { const keep = el.textContent; el.textContent = (el.dataset.pre || '') + b.toFixed(parseInt(el.dataset.dec || 0)) + (el.dataset.suf || '');
        el._minw = el.offsetWidth; el.textContent = keep; if (el._minw) { el.style.minWidth = el._minw + 'px'; el.style.textAlign = el.style.textAlign || 'center'; } }
    });
    Q('[data-draw]').forEach(el => { const p = expo(clamp((t - at(el, 'draw', 'wd')) / parseFloat(el.dataset.dur || 0.9))); el.style.strokeDashoffset = el._len * (1 - p); });
    Q('[data-flow]').forEach(el => { el.style.strokeDashoffset = -t * parseFloat(el.dataset.flow || 60); });
    Q('[data-pulse]').forEach(el => el.style.setProperty('--pulse', ((t * parseFloat(el.dataset.pulse || 1)) % 1).toFixed(3)));
    charFrame(t); groundFrame(t); gridFrame(t); cursorFrame(t); kitFrame(t); ambientFrame(t);
    Q('[data-cam]').forEach(el => {
      // a tall (scrolling) layer starts at its TOP (the page as you open it), so the first key is the first real move
      const K = el._keys; if (!K) return; const y0_ = (el._vh || 1) < 1 ? 0 : 0.5; let s = 1, fx_ = 0.5, fy = y0_;
      // cubic ease over data-cam-dur (default 1.6 s: long enough to read as a move, not a snap)
      K.forEach((k, i) => { const prev = i ? K[i - 1] : { s: 1, fx: 0.5, fy: y0_ }; const p = (el._ease === 'snap' ? ioc : el._ease === 'shift' ? shiftE : cubic)(clamp((t - k.t) / el._dur));
        if (t >= k.t) { s = prev.s + (k.s - prev.s) * p; fx_ = prev.fx + (k.fx - prev.fx) * p; fy = prev.fy + (k.fy - prev.fy) * p; } });
      // held drift after the last key settles (so a held still never freezes; data-cam-drift="0" turns it off)
      const kl = K[K.length - 1], d0 = kl.t + el._dur;
      if (el._drift && t > d0 && el._end - d0 > 1) s *= 1 + el._drift * clamp((t - d0) / (el._end - d0));
      if (el._fr) el._fr.style.scale = (1 + el._fdrift * clamp((t - kl.t) / Math.max(1, el._end - kl.t))).toFixed(4);
      // clamp the focus so the picture always covers its frame: fx in [0.5/s, 1 - 0.5/s] (centre when s < 1)
      const vh = el._vh || 1; [fx_, fy] = clampW(s, fx_, fy, vh);
      // a scrolling layer feathers its frame's top and bottom WHILE it moves, so the lines sliding past the edge read as a
      // scroll, never as a half line against a hard crop (critic checks frames during every move); at rest the mask is off
      if (vh < 1 && el.parentElement) { let mv = 0; K.forEach(k => { const q = (t - k.t) / el._dur; if (q > 0 && q < 1) mv = Math.max(mv, Math.sin(Math.PI * q)); });
        const f = (7 * Math.min(1, mv * 1.6)).toFixed(2), vp = el.parentElement;
        vp.style.maskImage = vp.style.webkitMaskImage = mv > 0.01 ? `linear-gradient(to bottom,transparent 0,#000 ${f}%,#000 ${100 - f}%,transparent 100%)` : ''; }
      const w = el.offsetWidth, h = el.offsetHeight; el.style.transformOrigin = '0 0'; el._win = [s, fx_, fy];
      el.style.transform = `translate(${w * 0.5 - s * w * fx_}px,${h * vh * 0.5 - s * h * fy}px) scale(${s})`;
      // hotspots ride with the picture but keep their size (s3: a 28 px dot pushed 3x read as a cursor over the label)
      if (s !== 1 || el._hs) { el._hs = el._hs || [...el.querySelectorAll('.hotspot')]; el._hs.forEach(hs => { hs.style.scale = (1 / s).toFixed(4); }); }
    });
    // captions
    const cap = document.getElementById('cap'), mode = H.dataset.caps || 'box';
    if (cap && mode !== 'none') {
      // lines spoken over an outro card get no caption (the card already shows the CTA; same rule as assemble_live)
      const cur = lp > 0 ? null : TL.lines.find(l => t >= l.start - 0.05 && t < l.start + l.dur + 0.3 && !OUTRO_BEATS.has(l.beat));
      let k = 0; if (cur) CH[cur.id].forEach((c, j) => { if (t >= c.s - 0.05) k = j; });
      if (!cur || CH[cur.id][k].hide) { cap.innerHTML = ''; cap.dataset.key = ''; }   // hidden: the headline already says it
      else {
        const ch = CH[cur.id];
        const key = cur.id + ':' + k;
        if (cap.dataset.key !== key) { const isE = emphSet(cur);
          cap.dataset.key = key; cap.innerHTML = '<span class="pill">' + ch[k].ix.map(i => `<span class="w${mode === 'pop' && isE(cur.capw[i]) ? ' em' : ''}">${cur.capw[i]}</span>`).join(' ') + '</span>'; }
        if (mode === 'pop') { const p = expo(clamp((t - ch[k].s + 0.05) / 0.14)); const pill = cap.firstChild; pill.style.transform = `scale(${0.8 + 0.2 * p})`; pill.style.opacity = clamp(p * 2); }
      }
    }
    if (!VIDS.length) return true;
    return Promise.all(VIDS.map(v => new Promise(res => {
      const tt = Math.max(0, (t - ref(v.dataset.sync, v.dataset.vd)) * parseFloat(v.dataset.rate || 1)) + parseFloat(v.dataset.from || 0);
      const target = Math.min(tt, (v.duration || 1e9) - 0.04); if (Math.abs(v.currentTime - target) < 0.001) return res();
      const done = () => { v.removeEventListener('seeked', done); res(); }; v.addEventListener('seeked', done); v.currentTime = target; setTimeout(done, 3000);
    }))).then(() => true);
  };
})();
