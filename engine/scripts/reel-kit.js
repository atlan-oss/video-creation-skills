/* Reel kit: the launch reel grammar's stage components (styles.md type 10 "Shot grammar"; assets/ui-kit/README.md "Reel kit").
   Loaded AFTER engine.js (`<script src="engine/reel-kit.js">`): it wraps window.setup / render / lint, so engine.js stays
   untouched. Every component is expanded at setup into the engine's own attributes (data-at, data-until, data-kt, data-d,
   data-count, data-grow), so the pacing, HOLD, SHIFT and review gates see it like any other element; the kit only draws what
   the engine has no attribute for (a pause caret, the ring's icon orbit, the heart's beat, the faint wall). Frames stay a
   pure function of t: no timers, no Math.random, whole pixels.

   (a) .rk-swap        fixed line 1 + line 2 cycling payoffs on given refs (all payoffs share one grid cell: the widest
                       reserves the width, so nothing shifts)
   (b) .rk-half        a half-written line: the head inks in, a caret blinks through the pause, the rest lands on its ref
   (c) .rk-wall        a faint (dimmed, never blurred) product wall of skeleton cards behind .rk-stat / .rk-quote cards
   (d) .rk-ring        recap ring: logo hub, 6-8 feature chips placed on an ellipse, icons orbiting slowly inside (text
                       never rotates)
   (e) .rk-signoff     a warm sign-off card: one or two lines ink in, then a heart pops and beats on the bar
   (f) .scene.rk-turn  the ground switch: a primary (contrast) scene with the mosaic ground entered by a corner iris;
       .scene.rk-light the light scene that follows (mosaic + glow)
   Film grammar (styles.md type 10 "Film grammar", learned on a product launch film):
   (g) .rk-rail        one headline slot above the product: each .rk-say line builds in phrase chunks (data-d per chunk),
                       stays until the next line, all lines share one grid cell (no SHIFT); each line counts as a shot
   (h) .rk-marquee     an activity wall: rows of chips scroll sideways at a constant whole-pixel speed, alternate rows the
                       other way, an optional .rk-mq-mid status line on a band in the middle (reel-only moving text, idleRects)
   (i) .rk-cast        the cast lockup (open and close the film on it): a hub in the middle, four corner groups (people,
                       agents, tools, artifacts) popping in turn, hairline links drawn hub to group
   (j) .scene.rk-desk  a desktop: primary ground + one wave band, .rk-dock (tiles lift on data-on, a label above), .rk-toast
                       (a message notification dropping in top-right): the in-world turn between surfaces
   Lint RHYTHM (window.rhythm() has the data): one idea per shot, none held > 6 s (the closing card <= 8 s), shots per
   minute >= 12 on a reel of 45 s or more (reference: ~13/min). Shots: [data-shot] elements, each .rk-swap payoff, else
   each scene. */
(() => {
  const Q = s => [...document.querySelectorAll(s)], H = document.documentElement;
  const isReel = () => H.dataset.style === 'reel';
  let TL = null;
  // refs for voice-free timelines (the engine's resolver is private): hook, end, seconds, bar: / beat: / sec:, beat ids and
  // card line refs (b_0 = the beat's start). Word refs (voiced videos) are not resolved here (the kit's shots then fall back
  // to their scene's start).
  function ref(r, d) {
    r = String(r || '').trim(); let s; const B = {}; (TL.beats || []).forEach(b => B[b.id] = b);
    if (r === 'hook' || r === '') s = 0; else if (r === 'end') s = TL.total;
    else if (/^-?\d+(\.\d+)?$/.test(r)) s = parseFloat(r);
    else if (/^(bar|beat|sec):/.test(r)) { const M = TL.music; if (!M) return NaN; const spb = 60 / M.bpm, bpb = M.beats_per_bar || 4, [k, v] = r.split(':');
      if (k === 'bar') s = M.offset + (parseFloat(v) - 1) * bpb * spb; else if (k === 'beat') s = M.offset + (parseFloat(v) - 1) * spb;
      else { const sx = (M.sections || []).find(x => x.name === v.replace(/\$$/, '')); if (!sx) return NaN; s = v.endsWith('$') ? sx.end : sx.start; } }
    else { const id = r.split('@')[0].replace(/_\d+$/, ''); if (!B[id] || /@/.test(r)) return NaN; s = B[id].start; }
    return s + parseFloat(d || 0);
  }
  const step = v => { v = String(v || '0.25b'); const M = TL.music; return v.endsWith('b') ? parseFloat(v) * (M ? 60 / M.bpm : 0.5) : parseFloat(v); };
  const span = sc => { const ids = sc.dataset.beats.split(','), B = {}; TL.beats.forEach(b => B[b.id] = b); return [B[ids[0]].start, B[ids[ids.length - 1]].end]; };
  const set = (el, k, v) => { if (el.dataset[k] === undefined) el.dataset[k] = v; };

  function expand() {
    // (f) ground switch: primary turn scenes and the light scenes around them
    Q('.scene.rk-turn').forEach(sc => { sc.classList.add('contrast'); set(sc, 'ground', 'mosaic glow'); set(sc, 'tr', 'iris'); set(sc, 'trOrigin', '86% 80%'); set(sc, 'trd', '0.4'); sc.setAttribute('data-sparse-ok', ''); sc.setAttribute('data-compose-ok', ''); });
    Q('.scene.rk-light').forEach(sc => set(sc, 'ground', 'mosaic glow'));
    // (a) swap headline: <div class="rk-swap" data-at="R"><div class="rk-l1">Now the library</div>
    //     <div class="rk-l2"><em data-swap="R1">holds every skill.</em><em data-swap="R2">...</em></div></div>
    Q('.rk-swap').forEach(sw => { const l1 = sw.querySelector('.rk-l1'), opts = [...sw.querySelectorAll('[data-swap]')];
      if (l1 && !l1.dataset.at && !l1.dataset.kt) { l1.dataset.kt = sw.dataset.at || opts[0]?.dataset.swap || 'hook'; set(l1, 'ktFx', 'ink'); set(l1, 'ktStep', '0.5b'); }
      opts.forEach((o, i) => { o.classList.add('rk-opt'); set(o, 'at', o.dataset.swap); set(o, 'fx', 'up'); set(o, 'dur', '0.35');
        if (i) set(o, 'd', '0.1'); if (opts[i + 1]) set(o, 'until', opts[i + 1].dataset.swap); }); });
    // (b) half-written line: <h2 class="rk-half" data-at="R" data-land="R2">Different <i class="rk-gap"></i>modes for <em>needs.</em></h2>
    Q('.rk-half').forEach(h => { if (h._rk) return; h._rk = 1; const gap = h.querySelector('.rk-gap'); if (!gap) return;
      const a = document.createElement('span'), b = document.createElement('span');
      while (h.firstChild && h.firstChild !== gap) a.appendChild(h.firstChild);
      gap.remove(); while (h.firstChild) b.appendChild(h.firstChild);
      a.dataset.kt = h.dataset.at || 'hook'; b.dataset.kt = h.dataset.land; [a, b].forEach(x => { x.dataset.ktFx = 'ink'; x.dataset.ktStep = h.dataset.step || '0.5b'; });
      const c = document.createElement('i'); c.className = 'rk-caret'; c.setAttribute('aria-hidden', 'true');
      h.append(a, c, b); h._a = a; h._b = b; h._c = c; delete h.dataset.at; });
    // (c) faint product wall: <div class="rk-wall" data-cols="6"></div> fills its scene with skeleton cards (no text)
    Q('.rk-wall').forEach(w => { w.dataset.layer = ''; if (w.childElementCount) return; const n = parseInt(w.dataset.cols || 6), rows = parseInt(w.dataset.rows || 4);
      let k = 7; const rnd = () => { k = (k * 9301 + 49297) % 233280; return k / 233280; };
      for (let c = 0; c < n; c++) { const col = document.createElement('div'); col.className = 'rk-col';
        for (let r = 0; r < rows + 1; r++) { const card = document.createElement('div'); card.className = 'rk-sk';
          card.innerHTML = `<b></b><i style="width:${40 + Math.round(rnd() * 45)}%"></i>` + Array.from({ length: 2 + Math.round(rnd() * 3) }, () => `<s style="width:${55 + Math.round(rnd() * 40)}%"></s>`).join('');
          col.appendChild(card); }
        w.appendChild(col); } });
    // stat cards: <div class="rk-stat" data-at="R"><span class="v" data-v="320"></span><span class="lb">skills</span></div>
    // the number counts from 0 on R with a bar growing beside it (COUNTFROM rule), unless they carry their own refs
    Q('.rk-stat').forEach(s => { const v = s.querySelector('.v'), r = s.dataset.at || 'hook'; set(s, 'fx', 'pop');
      if (v) { set(v, 'count', r); set(v, 'cd', '0.15'); }
      let bar = s.querySelector('.ui-bar'); if (!bar && v) { bar = document.createElement('span'); bar.className = 'ui-bar'; bar.innerHTML = '<i></i>'; s.appendChild(bar); }
      const i = bar && bar.querySelector('i'); if (i) { set(i, 'grow', r); set(i, 'gd', '0.15'); set(i, 'v', s.dataset.bar || '100'); set(i, 'ease', 'count'); } });
    // (d) recap ring: <div class="rk-ring" data-at="R" data-step="0.25b"><div class="rk-hub"><div class="logo"></div></div>
    //     <div class="rk-node" data-i="lock">Scans every bundle</div>...</div>
    Q('.rk-ring').forEach(rg => { if (rg._rk) return; rg._rk = 1; const nodes = [...rg.querySelectorAll('.rk-node')], n = nodes.length;
      const W = rg.offsetWidth || 1600, Hh = rg.offsetHeight || 840, rx = parseFloat(rg.dataset.rx || W * 0.4), ry = parseFloat(rg.dataset.ry || Hh * 0.39);
      const r0 = rg.dataset.at || 'hook', st = rg.dataset.step || '0.25b';
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.setAttribute('viewBox', `0 0 ${W} ${Hh}`); svg.setAttribute('class', 'rk-orbit'); svg.setAttribute('data-layer', '');
      const irx = rx * 0.52, iry = ry * 0.52;
      svg.innerHTML = `<ellipse cx="${W / 2}" cy="${Hh / 2}" rx="${rx}" ry="${ry}" class="o1"/><ellipse cx="${W / 2}" cy="${Hh / 2}" rx="${irx}" ry="${iry}" class="o2"/>`;
      rg.prepend(svg); [...svg.children].forEach((e, j) => { e.dataset.at = r0; e.dataset.fx = 'fade'; e.dataset.d = String(0.1 * j); });
      const hub = rg.querySelector('.rk-hub'); if (hub) { set(hub, 'at', r0); set(hub, 'fx', 'pop'); }
      nodes.forEach((nd, i) => { const a = -Math.PI / 2 + i * 2 * Math.PI / n;
        if (nd.dataset.i && !nd.querySelector('.ic')) nd.insertAdjacentHTML('afterbegin', `<i class="ic" data-i="${nd.dataset.i}"></i>`);
        // centred on its point of the ellipse, on whole pixels (a translate(-50%) would land on half pixels)
        nd.style.left = Math.round(W / 2 + rx * Math.cos(a) - nd.offsetWidth / 2) + 'px'; nd.style.top = Math.round(Hh / 2 + ry * Math.sin(a) - nd.offsetHeight / 2) + 'px';
        set(nd, 'at', r0); set(nd, 'd', (0.35 + i * step(st)).toFixed(3)); set(nd, 'fx', 'pop');
        // an orbiting icon dot per node on the inner ellipse (icons only: text never rotates)
        const o = document.createElement('i'); o.className = 'rk-orb'; o.dataset.layer = ''; o.innerHTML = `<i class="ic" data-i="${nd.dataset.i || 'spark'}"></i>`;
        o._a0 = a + Math.PI / n; o._rx = irx; o._ry = iry; o._cx = W / 2; o._cy = Hh / 2; o.dataset.at = r0; o.dataset.d = (0.35 + i * step(st) + 0.1).toFixed(3); o.dataset.fx = 'fade';
        rg.appendChild(o); });
      rg._period = parseFloat(rg.dataset.period || 48); });
    // (e) warm sign-off: <div class="rk-signoff" data-at="R"><div class="rk-so">A labor of love,<br>built with <em>you.</em></div><i class="rk-heart"></i></div>
    Q('.rk-signoff').forEach(so => { const line = so.querySelector('.rk-so'), heart = so.querySelector('.rk-heart'), r = so.dataset.at || 'hook';
      if (line) { set(line, 'kt', r); set(line, 'ktFx', 'ink'); set(line, 'ktStep', so.dataset.step || '0.5b'); }
      if (heart) { const words = line ? line.textContent.trim().split(/\s+/).length : 0;
        if (!heart.innerHTML) heart.innerHTML = '<svg viewBox="0 0 24 22"><path d="M12 21s-8.5-5.2-10.6-10.3C.1 7.4 2.2 3.6 5.9 3.2c2.3-.2 4.1 1 5.1 2.6 1-1.6 2.8-2.8 5.1-2.6 3.7.4 5.8 4.2 4.5 7.5C20.5 15.8 12 21 12 21z"/></svg>';
        set(heart, 'at', r); set(heart, 'd', (words * step(so.dataset.step || '0.5b') + 0.15).toFixed(3)); set(heart, 'fx', 'pop'); heart._t = () => ref(r, heart.dataset.d); } });
    Q('.rk-signoff').forEach(so => delete so.dataset.at);
    // (g) headline rail: <div class="rk-rail"><h2 class="rk-say" data-at="R"><span>Map your business</span> <span data-d="0.6">with</span>
    //     <em data-d="1.1">ontologies</em></h2><h2 class="rk-say" data-at="R2">...</h2></div> above a product window that stays put.
    //     Chunks without data-d ink in with the line; data-d is seconds or beats ("2b") after the line's ref. A line leaves on the next one's ref.
    Q('.rk-rail').forEach(rl => { if (rl._rk) return; rl._rk = 1; const says = [...rl.querySelectorAll(':scope > .rk-say')];
      says.forEach((sy, i) => { const r = sy.dataset.at || 'hook'; set(sy, 'fx', 'fade'); set(sy, 'dur', '0.3');
        if (says[i + 1]) set(sy, 'until', says[i + 1].dataset.at);
        const kids = [...sy.children].filter(c => /^(SPAN|EM|B)$/.test(c.tagName));
        if (!kids.length) { set(sy, 'kt', r); set(sy, 'ktFx', 'ink'); set(sy, 'ktStep', sy.dataset.step || '0.25b'); return; }
        kids.forEach(c => { c.dataset.kt = r; c.dataset.ktd = String(c.dataset.d ? step(c.dataset.d) : 0); c.dataset.ktFx = 'ink'; c.dataset.ktStep = sy.dataset.step || '0.25b'; delete c.dataset.d; });
        sy.classList.add('rk-opt'); set(sy, 'shot', 'rail'); }); });
    // (h) activity wall: <div class="rk-marquee" data-at="R" data-speed="70"><div class="rk-mq-row"><span class="rk-chip"><i class="ic" data-i="spark"></i>Fix the chart colours</span>...</div>
    //     ... <div class="rk-mq-mid" data-at="R2">Collecting <b>64 sessions</b></div></div>. Rows are cloned until they loop seamlessly.
    Q('.rk-marquee').forEach(mq => { if (mq._rk) return; mq._rk = 1; const r = mq.dataset.at || 'hook', sp = parseFloat(mq.dataset.speed || 70), W = mq.offsetWidth || 1920;
      mq.dataset.layer = ''; delete mq.dataset.at;
      [...mq.querySelectorAll(':scope > .rk-mq-row')].forEach((row, i) => { const one = row.scrollWidth || W; let n = 0;
        const orig = [...row.children]; while (row.scrollWidth < 2 * Math.max(W, one) + 400 && n++ < 8) orig.forEach(c => row.appendChild(c.cloneNode(true)));
        row._loop = Math.max(1, one + parseFloat(getComputedStyle(row).columnGap || 0)); row._dir = i % 2 ? 1 : -1; row._sp = sp * (1 + 0.12 * (i % 3));
        row._x0 = -Math.round((i * 137) % row._loop);   // stagger the rows so no two chips line up in a column
        row.dataset.ambient = 'marquee'; row.dataset.amp = '0'; });   // rows arrive with the scene (no entrance): a dots / fade transition reveals a full wall, never an empty ground
      // status lines share one band (one grid cell, no SHIFT); each enters on its data-at (the first with the wall) and leaves on
      // the next one's: swap or count every ~2 s so the wall's scene is never a hold (the scroll itself does not count for HOLD)
      const mids = [...mq.querySelectorAll(':scope > .rk-mq-mid')];
      if (mids.length) { const band = document.createElement('div'); band.className = 'rk-mq-band'; mids[0].before(band);
        mids.forEach((m, i) => { band.appendChild(m); set(m, 'at', r); if (!i) set(m, 'd', '0.3'); set(m, 'fx', 'pop');
          if (mids[i + 1] && mids[i + 1].dataset.at) set(m, 'until', mids[i + 1].dataset.at); }); } });
    // (i) cast lockup: <div class="rk-cast" data-at="R" data-step="0.25b"><div class="rk-hub"><div class="logo"></div></div>
    //     <div class="rk-group" data-corner="tl"><span class="rk-av">MO</span>...</div> (tl / tr / bl / br; .rk-tile > .ic for icons)</div>
    Q('.rk-cast').forEach(cs => { if (cs._rk) return; cs._rk = 1; const r = cs.dataset.at || 'hook', st = cs.dataset.step || '0.25b', W = cs.offsetWidth || 1600, Hh = cs.offsetHeight || 800;
      const groups = [...cs.querySelectorAll(':scope > .rk-group')], hub = cs.querySelector(':scope > .rk-hub');
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.setAttribute('viewBox', `0 0 ${W} ${Hh}`); svg.setAttribute('class', 'rk-links'); svg.setAttribute('data-layer', ''); cs.prepend(svg);
      // the hub is centred on whole pixels here (the entrance owns its transform, so no translate(-50%) in CSS)
      if (hub) { set(hub, 'at', r); set(hub, 'fx', 'pop'); hub.style.left = Math.round(W / 2 - hub.offsetWidth / 2) + 'px'; hub.style.top = Math.round(Hh / 2 - hub.offsetHeight / 2) + 'px'; }
      const ix = parseFloat(cs.dataset.ix || 0.2), iy = parseFloat(cs.dataset.iy || 0.16);
      groups.forEach((g, i) => { const c = g.dataset.corner || ['tl', 'tr', 'bl', 'br'][i % 4], gx = c[1] === 'l' ? W * ix : W * (1 - ix), gy = c[0] === 't' ? Hh * iy : Hh * (1 - iy);
        g.style.left = Math.round(gx - g.offsetWidth / 2) + 'px'; g.style.top = Math.round(gy - g.offsetHeight / 2) + 'px';
        const d0 = 0.35 + i * step(st);
        // the link stops short of the hub and of the group, so the hairline never runs under a logo or an avatar
        const dx = gx - W / 2, dy = gy - Hh / 2, L = Math.hypot(dx, dy), a0 = 130 / L, a1 = 1 - (Math.max(g.offsetWidth, g.offsetHeight) / 2 + 30) / L;
        const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        p.setAttribute('d', `M${(W / 2 + dx * a0).toFixed(1)} ${(Hh / 2 + dy * a0).toFixed(1)} L${(W / 2 + dx * a1).toFixed(1)} ${(Hh / 2 + dy * a1).toFixed(1)}`);
        p.dataset.draw = r; p.dataset.dd = d0.toFixed(3); svg.appendChild(p);
        set(g, 'at', r); set(g, 'd', (d0 + 0.15).toFixed(3)); set(g, 'fx', 'pop');
        // members overlap on purpose (a stack of avatars): each is a deliberate layer; 100 ms apart in reading order (STAGGER)
        [...g.children].forEach((m, j) => { m.dataset.layer = ''; set(m, 'at', r); set(m, 'd', (d0 + 0.2 + j * 0.1).toFixed(3)); set(m, 'fx', 'pop'); }); });
      // then each group's halo lights for a beat, in turn, every data-light (default 1b) until the scene ends (HOLD)
      const land = 0.35 + groups.length * step(st) + 0.2 + 4 * 0.1 + 0.5, lt = step(cs.dataset.light || '1b'), sc = cs.closest('.scene');
      const end = sc && sc.dataset.beats ? span(sc)[1] - ref(r) : 8;
      for (let k = 0, at0 = land; at0 + lt < end - 0.6 && k < 64; k++, at0 += lt) { const g = groups[k % groups.length]; if (!g) break;
        const h = document.createElement('i'); h.className = 'rk-halo'; h.dataset.layer = ''; h.dataset.on = r; h.dataset.od = at0.toFixed(3); h.dataset.until = String((ref(r) + at0 + lt).toFixed(3)); g.prepend(h); }
      delete cs.dataset.at; });
    // (j) desktop: <section class="scene rk-desk"><div class="rk-wave"></div><div class="rk-dock"><span class="rk-dk" data-label="App" data-on="R"><i class="ic" data-i="spark"></i></span>...</div>
    //     <div class="rk-toast" data-at="R"><span class="rk-av">JR</span><div><b>Jonah Reyes</b><small>Direct message</small><p>Message</p></div></div></section>
    Q('.scene.rk-desk').forEach(sc => { sc.classList.add('contrast'); sc.setAttribute('data-sparse-ok', ''); sc.setAttribute('data-compose-ok', '');
      const wv = sc.querySelector('.rk-wave'); if (wv) { wv.dataset.layer = ''; if (!wv.innerHTML) wv.innerHTML = '<svg viewBox="0 0 1920 1080" preserveAspectRatio="none"><defs><linearGradient id="rkwv" x1="0" x2="1"><stop offset="0" style="stop-color:var(--highlight)" stop-opacity=".8"/><stop offset=".55" style="stop-color:var(--highlight)" stop-opacity=".5"/><stop offset="1" style="stop-color:var(--tint-primary)" stop-opacity=".35"/></linearGradient></defs><path d="M0 250 C 420 120 760 420 1180 300 S 1720 140 1920 220 L1920 470 C 1700 400 1500 560 1120 560 S 380 360 0 520 Z" fill="url(#rkwv)"/></svg>'; }
      sc.querySelectorAll('.rk-toast').forEach(ts => { set(ts, 'fx', 'down'); set(ts, 'dur', '0.45'); ts.dataset.layer = ''; });
      // a tile's label is its own element on the scene (outside the dock, so PAD judges neither box), placed above the lifted tile
      // on whole pixels, lit by the tile's own data-on
      const k = (sc.getBoundingClientRect().width / sc.offsetWidth) || 1, S0 = sc.getBoundingClientRect();
      sc.querySelectorAll('.rk-dk[data-label]').forEach(dk => { if (dk._tip) return; const tip = document.createElement('span'); tip.className = 'rk-tip'; tip.textContent = dk.dataset.label; sc.appendChild(tip); dk._tip = tip;
        const R = dk.getBoundingClientRect(), x = (R.left + R.width / 2 - S0.left) / k, y = (R.top - S0.top) / k - 18 - R.height / k * 0.14;
        tip.style.left = Math.round(x - tip.offsetWidth / 2) + 'px'; tip.style.top = Math.round(y - tip.offsetHeight - 14) + 'px';
        if (dk.dataset.on) { tip.dataset.on = dk.dataset.on; if (dk.dataset.od) tip.dataset.od = dk.dataset.od; } }); });
  }

  function frame(t) {
    // (b) the pause caret: shown from the head's last word until the rest lands, blinking on the beat (whole opacity steps)
    Q('.rk-half').forEach(h => { if (!h._c) return; const ws = [...h._a.querySelectorAll('.ktw')], wb = [...h._b.querySelectorAll('.ktw')];
      const t0 = ws.length ? +ws[ws.length - 1].dataset.t + 0.3 : 0, t1 = wb.length ? +wb[0].dataset.t : 0, bl = TL.music ? 60 / TL.music.bpm : 0.5;
      h._c.style.opacity = t < t0 || t >= t1 ? 0 : (Math.floor((t - t0) / bl) % 2 === 0 ? 1 : 0.15); });
    // (d) ring orbit: icon dots move on whole pixels along the inner ellipse; the text chips never move
    Q('.rk-ring').forEach(rg => { const w = 2 * Math.PI * t / rg._period;
      rg.querySelectorAll('.rk-orb').forEach(o => { const a = o._a0 + w; o.style.left = Math.round(o._cx + o._rx * Math.cos(a) - 28) + 'px'; o.style.top = Math.round(o._cy + o._ry * Math.sin(a) - 28) + 'px'; }); });
    // (e) the heart beats on every beat after it lands (a 6% pulse on the downbeat)
    Q('.rk-heart').forEach(hh => { const a = hh._t ? hh._t() : 0; if (!(t > a + 0.45)) return; const bl = TL.music ? 60 / TL.music.bpm : 0.5, ph = ((t - a) % bl) / bl;
      hh.style.transform = `scale(${(1 + 0.06 * Math.exp(-ph * 6)).toFixed(3)})`; });
    // (h) marquee rows: a constant speed on whole pixels, looping on one copy's width (frames stay a pure function of t)
    Q('.rk-mq-row').forEach(row => { if (!row._loop) return; const x = row._x0 + row._dir * row._sp * t, L = row._loop, m = ((x % L) + L) % L;
      row.style.transform = `translateX(${-Math.round(m)}px)`; });
  }

  // RHYTHM: the shots, the longest hold, shots per minute, ground share
  function shots() {
    const sc = Q('.scene'), out = [];
    sc.forEach((s, i) => { const [a] = span(s), own = [...s.querySelectorAll('[data-shot],.rk-opt')].filter(x => x.closest('.scene') === s);
      const ground = s.classList.contains('contrast') || s.classList.contains('dark') || s.closest('[data-theme="contrast"]') && !s.classList.contains('light') ? 'primary' : 'light';
      if (!own.some(x => Math.abs((ref(x.dataset.shotAt || x.dataset.at || x.dataset.kt || 'hook', x.dataset.d) || a) - a) < 0.6))
        out.push({ t: a, type: s.dataset.shot || (i === 0 ? 'hook' : i === sc.length - 1 ? 'logo' : 'scene'), label: (s.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 36), ground });
      own.forEach(x => { let t = ref(x.dataset.shotAt || x.dataset.at || x.dataset.kt, x.dataset.shotAt ? 0 : x.dataset.d); if (!isFinite(t)) t = a;
        out.push({ t: Math.max(a, t), type: x.dataset.shot || 'swap', label: (x.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 36), ground }); }); });
    out.sort((p, q) => p.t - q.t); out.forEach((s, i) => s.dur = (i + 1 < out.length ? out[i + 1].t : TL.total) - s.t);
    return out;
  }
  window.rhythm = () => { const s = shots(), tot = TL.total, ind = s.filter(x => x.ground === 'primary').reduce((a, x) => a + x.dur, 0);
    return { shots: s, perMin: s.length / tot * 60, total: tot, primaryShare: ind / tot }; };
  function rhythmLint() {
    if (!isReel()) return []; const out = [], R = window.rhythm(), s = R.shots;
    s.forEach((x, i) => { const lim = i === s.length - 1 ? 8.05 : 6.05;
      if (x.dur > lim) out.push(`RHYTHM shot ${i + 1} (${x.type}) "${x.label}" holds ${x.dur.toFixed(1)}s at ${x.t.toFixed(1)}s: one idea every 3-5 s (max 6 s; the closing card 8 s): split it with a push into the control in use, a swap payoff or a type card`); });
    for (let i = 2; i < s.length; i++) if (s[i].type === s[i - 1].type && s[i].type === s[i - 2].type && !['swap', 'scene'].includes(s[i].type)) out.push(`NOTE RHYTHM shots ${i - 1}-${i + 1} are all "${s[i].type}": rotate type card / product hero / proof / turn`);
    const msg = `${s.length} shots in ${R.total.toFixed(1)} s = ${R.perMin.toFixed(1)}/min (target >= 12/min; the launch reel reference ~13/min), longest ${Math.max(...s.slice(0, -1).map(x => x.dur)).toFixed(1)}s, primary ground ${(100 * R.primaryShare).toFixed(0)}% of the runtime`;
    out.push(R.perMin < 12 && R.total >= 45 ? `RHYTHM ${msg}: too few ideas; cut long holds into 3-5 s shots` : `NOTE RHYTHM ${msg}`);
    return out;
  }

  const _setup = window.setup, _render = window.render, _lint = window.lint;
  window.setup = tl => { TL = tl; expand(); const r = _setup(tl); return r; };
  window.render = t => { const r = _render(t); if (TL) frame(t); return r; };
  window.lint = h => { const r = _lint(h); return r.concat(rhythmLint()); };
})();
