// buddy: the plugin's default character. An original, brand-neutral procedural character, drawn in SVG.
// A soft rounded-square body on two stubby feet, two simple eyes with eyelids, two brows, a small floor shadow.
// Colours come from the brand kit's CSS variables, read once at mount: --primary (body), --secondary (voice glow and
// accents), --highlight (the 'done' / 'alert' accent), --ink (pupils).
//
// Deterministic: every pose is a pure function of t (seconds), so preview and export match frame for frame.
// No CSS animation, requestAnimationFrame, timers, Date or Math.random (particles and confetti use a seeded PRNG).
//
// With the engine: load after engine.js (the stage loads engine/character.js) and either
//   <div class="char" data-char="buddy" data-pose="idle" data-poses='[["b3_1@reads","working"]]'></div>   (engine.js mounts it)
// or the floating narrator:
//   <div id="mascot" data-states="b1_0:listening, b2_0@five:thinking, b3_1:done"
//        data-place="b1_0:620,560,1.6; b2_0:1660,860,0.8" data-theme="light"></div>
// Refs follow the engine ("b2_1", "b2_1@word", optional "+0.3" offset). setup/render are wrapped automatically.
//
// Voice: the eyes carry emotion only; speech drives a glow behind the body. Its intensity follows envelope.js
// (window.MASCOT_ENV, real narration loudness written by scripts/envelope.py) or, when that file is absent, the word timings.
// Standalone: Mascot.mount(el, {theme, glow, size, colors}); Mascot.schedule([{t, state}]);
//             Mascot.voice({fps, v}) or Mascot.words([{s, e}]); Mascot.lines([{s, e}]);
//             Mascot.place([{t, x, y, scale, dur}]); Mascot.render(t). Mascot.create() makes another instance.
(function () {
  const NS = 'http://www.w3.org/2000/svg';
  const clamp = x => Math.max(0, Math.min(1, x));
  const clampR = (x, a) => Math.max(-a, Math.min(a, x));
  const eio = x => x * x * (3 - 2 * x);
  const eout = x => 1 - Math.pow(1 - x, 3);
  const eback = x => { const c = 1.6; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); };   // small overshoot
  const lerp = (a, b, k) => a + (b - a) * k;
  const f2 = x => (+x).toFixed(2), f3 = x => (+x).toFixed(3);
  const fract = x => x - Math.floor(x);
  // keyframes: [[offset, value], ...] sampled at phase p in [0,1], eased per segment
  const kf = (p, stops) => {
    for (let i = 1; i < stops.length; i++) {
      const [o1, v1] = stops[i - 1], [o2, v2] = stops[i];
      if (p <= o2) return o2 === o1 ? v2 : lerp(v1, v2, eio(clamp((p - o1) / (o2 - o1))));
    }
    return stops[stops.length - 1][1];
  };
  const loop = (t, period, delay = 0) => fract((t - delay) / period);
  const once = (t, dur) => clamp(t / dur);
  function prng(seed) { return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let r = Math.imul(seed ^ seed >>> 15, 1 | seed);
    r = r + Math.imul(r ^ r >>> 7, 61 | r) ^ r; return ((r ^ r >>> 14) >>> 0) / 4294967296; }; }

  // ---------- geometry (200 x 200 artboard; the body is the middle ~55%) ----------
  const BODY = { x: 50, y: 54, w: 100, h: 100, rx: 36 };
  const CX = 100, CY = 104, FOOT_Y = 156;            // body centre; squash anchor at the feet
  const EYE = { l: [81, 100], r: [119, 100], rx: 10, ry: 12.5 };

  // ---------- poses ----------
  // A pose is a flat object of numbers; states blend linearly during the 0.25 s cross-fade.
  const BASE = {
    by: 0, bx: 0, br: 0, bs: 1, bsx: 1, bsy: 1,                 // body offset, tilt (deg), scale, squash
    ex: 0, ey: 0, es: 1,                                         // gaze, eye scale
    lid: 0, blink: 0, lidB: 0,                                   // upper lid (0 open .. 1 closed), blink, lower lid (smile squint)
    bryl: 0, bryr: 0, bra: 0,                                    // brow raise (negative = up), brow tilt (+ = inner ends up)
    sa: 0, sas: .5, sb: 0, sbs: .5, sc: 0, scs: .5,              // twinkles (opacity, scale)
    chk: 0, chks: .4, exc: 0, excs: .4,                          // 'done' check badge, 'alert' mark
    td1: 0, td2: 0, td3: 0,                                      // thought dots
    a1o: 0, a1s: 1, a2o: 0, a2s: 1,                              // listening arcs
    scan: 0, scx: 0,                                             // scan line
    zzz: 0, zx: 0, zy: 0, zs: .6,
    conf: 0, confp: 0,
    pOrbit: 0, pSettle: 0, pSignal: 0,                           // particle scene weights
  };
  const breathe = (t, P = 4, a = .02) => { const k = kf(loop(t, P), [[0, 0], [.5, 1], [1, 0]]); return { bsy: 1 + a * k, bsx: 1 - a * .3 * k }; };
  const blink = (t, P = 4.8) => ({ blink: kf(loop(t, P), [[0, 0], [.93, 0], [.96, 1], [.99, 0], [1, 0]]) });
  const hop = (t, P, h) => { const p = loop(t, P);
    const by = kf(p, [[0, 0], [.12, 0], [.32, -h], [.5, 0], [.6, -h * .25], [.7, 0], [1, 0]]);
    const bsy = kf(p, [[0, 1], [.1, .96], [.2, 1.03], [.32, 1], [.48, 1], [.53, .95], [.64, 1], [1, 1]]);
    return { by, bsy, bsx: 1 + (1 - bsy) * .6 }; };
  const twinkle = (t, P, k, delay = 0) => { const p = loop(t, P, delay); return { ['s' + k]: kf(p, [[0, 0], [.4, 1], [.8, 0], [1, 0]]),
    ['s' + k + 's']: kf(p, [[0, .5], [.4, 1], [.8, .7], [1, .5]]) }; };
  const pop = (t, dur = .5) => eback(once(t, dur));
  const smile = { lidB: .55, bryl: -3, bryr: -3 };

  // state -> (t since state start) => partial pose. Unlisted fields fall back to BASE (+ breathing / blink where listed).
  const S = {
    idle: t => ({}),
    neutral: t => ({}),
    listening: t => { const p1 = loop(t, 1.8), p2 = loop(t, 1.8, .9);
      return { by: kf(loop(t, 3.6), [[0, 0], [.5, -2], [1, 0]]), br: 3, ex: 2.5, ey: -1, bryl: -2.5, bryr: -3.5,
        a1o: kf(p1, [[0, 0], [.25, .8], [1, 0]]), a1s: lerp(.85, 1.35, eout(p1)), a2o: kf(p2, [[0, 0], [.25, .8], [1, 0]]), a2s: lerp(.85, 1.35, eout(p2)) }; },
    thinking: t => { const p = loop(t, 4);
      return { br: kf(loop(t, 4), [[0, -1.5], [.5, 1.5], [1, -1.5]]), ex: kf(p, [[0, -3], [.4, 3.5], [.7, 3.5], [1, -3]]), ey: -4.5,
        bryl: -1, bryr: -5, bra: 3, lid: .12,
        td1: kf(loop(t, 1.5), [[0, .25], [.2, 1], [.55, .25], [1, .25]]), td2: kf(loop(t, 1.5, .2), [[0, .25], [.2, 1], [.55, .25], [1, .25]]),
        td3: kf(loop(t, 1.5, .4), [[0, .25], [.2, 1], [.55, .25], [1, .25]]) }; },
    acting: t => ({ bx: kf(loop(t, .9), [[0, 0], [.25, -2], [.75, 2], [1, 0]]), by: kf(loop(t, .45), [[0, 0], [.5, -1.5], [1, 0]]),
      ex: kf(loop(t, 1.6), [[0, -4], [.45, -4], [.5, 4], [.95, 4], [1, -4]]), ey: 1.5, bra: -5, bryl: 1, bryr: 1 }),
    done: t => ({ ...hop(t, 1.9, 7), ...smile, chk: clamp(t / .15), chks: pop(t), ...twinkle(t, 1.6, 'a', .3) }),
    curious: t => { const k = eout(once(t, .8)); return { br: 7 * k, ex: 3 * k, ey: -2 * k, bryr: -6 * k, bryl: 1 * k, bra: 2 * k }; },
    happy: t => ({ ...hop(t, 1.9, 9), ...smile, bryl: -4, bryr: -4, ...twinkle(t, 1.6, 'a'), ...twinkle(t, 1.6, 'b', .8) }),
    focused: t => { const k = eout(once(t, .6)); return { bs: 1 + .06 * k, lid: .42 * k, bra: -11 * k, bryl: 2.5 * k, bryr: 2.5 * k, ey: 1 * k }; },
    surprised: t => { const p = eout(once(t, .5));
      return { es: kf(p, [[0, 1], [.45, 1.24], [1, 1.15]]), bsy: kf(p, [[0, 1], [.4, 1.05], [1, 1.02]]), bsx: kf(p, [[0, 1], [.4, .97], [1, .99]]),
        bryl: -8 * p, bryr: -8 * p, bra: 3 * p, exc: clamp(t / .12), excs: pop(t, .45) }; },
    scanning: t => { const s = Math.sin(t * 2 * Math.PI / 2.8); return { ex: 4.5 * s, scan: 1, scx: 62 * s, bra: -3, bryl: .5, bryr: .5 }; },
    party: t => ({ ...hop(t, 1.5, 11), ...smile, bryl: -5, bryr: -5, conf: 1, confp: t }),
    allset: t => ({ ...hop(t, 2, 5), ...smile, pSettle: 1, ...twinkle(t, 1.8, 'c', .6) }),
    working: t => ({ pOrbit: 1, ex: 3 * Math.cos(t * .9), ey: 1.5 + 1.5 * Math.sin(t * .9), bra: -3, bryl: .5, bryr: .5 }),
    attentive: t => ({ bs: kf(loop(t, 2.6), [[0, 1.01], [.5, 1.035], [1, 1.01]]), es: 1.05, bryl: -4, bryr: -4, ey: -1, pSignal: 1 }),
    sleeping: t => { const z = loop(t, 2.6);
      return { ...breathe(t, 5, .03), lid: 1, bryl: 2, bryr: 2, bra: 2, zzz: kf(z, [[0, 0], [.3, 1], [1, 0]]),
        zx: 12 * eout(z), zy: -24 * eout(z), zs: lerp(.6, 1.05, z) }; },
  };
  const BLINKS = new Set(['idle', 'neutral', 'listening', 'done', 'curious', 'happy', 'party', 'allset', 'working', 'attentive']);
  const BREATHES = new Set(['idle', 'neutral', 'curious', 'scanning', 'working', 'listening', 'thinking']);

  function pose(state, t) {
    const f = S[state]; if (!f) throw new Error('buddy: unknown state "' + state + '" (known: ' + Object.keys(S).join(', ') + ')');
    return { ...BASE, ...(BREATHES.has(state) ? breathe(t) : {}), ...(BLINKS.has(state) ? blink(t) : {}), ...f(t) };
  }
  const mix = (a, b, k) => { const o = {}; for (const key in BASE) o[key] = lerp(a[key], b[key], k); return o; };

  // ---------- colour (any CSS colour the brand kit uses; resolved to rgb once at mount) ----------
  const DEFAULTS = { primary: '#0F766E', secondary: '#5EEAD4', highlight: '#E2540A', ink: '#15171C' };
  let CTX = null;
  function toRgb(value, fallback) {
    const v = (value || '').trim(); if (!v) return toRgb(fallback);
    if (!CTX) { const c = document.createElement('canvas'); c.width = c.height = 1; CTX = c.getContext('2d', { willReadFrequently: true }); }
    const takes = probe => { CTX.fillStyle = probe; CTX.fillStyle = v; return CTX.fillStyle !== probe; };
    if (!takes('#010203') && !takes('#040506')) return fallback ? toRgb(fallback) : [0, 0, 0];   // not a CSS colour
    CTX.clearRect(0, 0, 1, 1); CTX.fillRect(0, 0, 1, 1); const d = CTX.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2]];
  }
  const hex = c => '#' + c.map(x => Math.round(Math.max(0, Math.min(255, x))).toString(16).padStart(2, '0')).join('');
  const cmix = (a, b, k) => a.map((x, i) => x + (b[i] - x) * k);
  const W = [255, 255, 255], K = [0, 0, 0];
  const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); };
    return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
  function palette(host, theme, over = {}) {
    const cs = getComputedStyle(host), get = k => over[k] || cs.getPropertyValue('--' + k);
    const P = toRgb(get('primary'), DEFAULTS.primary), S2 = toRgb(get('secondary'), DEFAULTS.secondary),
      H = toRgb(get('highlight'), DEFAULTS.highlight), I = toRgb(get('ink'), DEFAULTS.ink);
    const darkBody = lum(P) < .06, dark = theme === 'dark';
    return {
      top: hex(cmix(P, W, .2)), body: hex(P), bottom: hex(cmix(P, K, .16)), feet: darkBody ? hex(cmix(P, W, .1)) : hex(cmix(P, K, .3)),
      feetLift: darkBody ? hex(cmix(P, W, .14)) : null,
      brow: darkBody ? hex(cmix(P, W, .62)) : hex(cmix(P, I, .7)), pupil: hex(cmix(I, P, .12)),
      // a pale glow vanishes on a light ground, so the light theme pulls the secondary toward the primary
      glow: dark || lum(S2) < .45 ? hex(S2) : hex(cmix(S2, P, .4)), glow2: dark ? hex(cmix(S2, W, .35)) : hex(cmix(P, S2, .35)),
      accent: hex(H), ink: dark ? hex(cmix(S2, W, .25)) : hex(cmix(P, I, .25)),
      confetti: [hex(P), hex(S2), hex(H), hex(cmix(P, W, .5))],
      shadow: dark ? '#000000' : hex(cmix(I, P, .2)), shadowA: dark ? .5 : .2,
    };
  }

  // ---------- svg ----------
  let UID = 0;
  const NP = 48, GD = 44;
  const R = prng(20261214);
  const PT = Array.from({ length: NP }, (_, i) => ({ i, a: R() * 6.283, r: 72 + R() * 12, w: .45 + R() * .25, tilt: .3 + R() * .14,
    sx: R() * 220 - 10, sy: R() * 200, z: R(), row: i % 3, j: R() }));
  const CONF = Array.from({ length: 14 }, (_, i) => ({ x: 36 + R() * 128, y: 8 + R() * 30, d: R(), pill: i % 2, rot: R() * 180, c: i % 4 }));
  const superellipse = (k, n, rx, ry) => { const a = k / n * 2 * Math.PI, c = Math.cos(a), s = Math.sin(a), e = .55;
    return [CX + rx * Math.sign(c) * Math.pow(Math.abs(c), e), CY + ry * Math.sign(s) * Math.pow(Math.abs(s), e)]; };

  function build(id, C, glow) {
    const { x, y, w, h, rx } = BODY, bodyRect = (pad, extra = '') => `x="${x - pad}" y="${y - pad}" width="${w + 2 * pad}" height="${h + 2 * pad}" rx="${rx + pad}" ${extra}`;
    const defs = `<defs>
  <linearGradient id="${id}G" gradientUnits="userSpaceOnUse" x1="0" y1="${y}" x2="0" y2="${y + h}"><stop offset="0" stop-color="${C.top}"/><stop offset=".55" stop-color="${C.body}"/><stop offset="1" stop-color="${C.bottom}"/></linearGradient>
  <clipPath id="${id}Cl"><ellipse cx="${EYE.l[0]}" cy="${EYE.l[1]}" rx="${EYE.rx}" ry="${EYE.ry}"/></clipPath>
  <clipPath id="${id}Cr"><ellipse cx="${EYE.r[0]}" cy="${EYE.r[1]}" rx="${EYE.rx}" ry="${EYE.ry}"/></clipPath>
  <filter id="${id}B12" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="12"/></filter>
  <filter id="${id}B5" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="5"/></filter>
  <filter id="${id}B3" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3"/></filter>
  <filter id="${id}B2" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="1.6"/></filter></defs>`;
    const eye = k => { const [ex, ey] = EYE[k];
      return `<g class="b-eye" data-k="${k}">
      <g clip-path="url(#${id}C${k})">
        <ellipse class="b-white" cx="${ex}" cy="${ey}" rx="${EYE.rx + .5}" ry="${EYE.ry + .5}" fill="#ffffff"/>
        <g class="b-pupil"><circle cx="${ex}" cy="${ey + 1}" r="6.3" fill="${C.pupil}"/><circle cx="${ex - 2.2}" cy="${ey - 1.6}" r="1.9" fill="#ffffff" opacity=".9"/></g>
        <ellipse class="b-lidT" cx="${ex}" cy="${ey - EYE.ry - 18.5}" rx="17" ry="16" fill="url(#${id}G)" stroke="${C.brow}" stroke-opacity=".55" stroke-width="1.6"/>
        <ellipse class="b-lidB" cx="${ex}" cy="${ey + EYE.ry + 14.5}" rx="16" ry="12.5" fill="url(#${id}G)" stroke="${C.brow}" stroke-opacity=".55" stroke-width="1.6"/>
      </g>
      <path class="b-shut" d="M${ex - 8.5} ${ey + 1} q8.5 6.5 17 0" fill="none" stroke="${C.brow}" stroke-width="3.2" stroke-linecap="round" opacity="0"/></g>`; };
    const brow = k => `<path class="b-brow" data-k="${k}" d="M-8 1.6 Q0 -2.6 8 1.6" fill="none" stroke="${C.brow}" stroke-width="4" stroke-linecap="round"/>`;
    const halo = `<g class="b-halog"><rect class="b-halo" ${bodyRect(8)} fill="${C.glow}" filter="url(#${id}B12)"/>
      <rect class="b-rim" ${bodyRect(2)} fill="${C.glow}" filter="url(#${id}B5)"/></g>`;
    const pattern = {
      halo: '',
      ripple: Array.from({ length: 5 }, () => `<rect class="b-rip" ${bodyRect(0)} fill="none" stroke="${C.glow}" stroke-width="3" opacity="0" filter="url(#${id}B2)"/>`).join(''),
      aurora: `<circle class="b-aur" r="40" fill="${C.glow}" opacity="0" filter="url(#${id}B12)"/><circle class="b-aur" r="40" fill="${C.glow2}" opacity="0" filter="url(#${id}B12)"/>`,
      dots: `<g class="b-gdots">` + Array.from({ length: GD }, (_, k) => { const [px, py] = superellipse(k, GD, 70, 68);
        return `<circle class="b-gdot" cx="${px.toFixed(2)}" cy="${py.toFixed(2)}" r="2" fill="${C.glow}" opacity="0"/>`; }).join('') + '</g>',
    }[glow];
    if (pattern === undefined) throw new Error('buddy: unknown glow "' + glow + '" (halo, ripple, aurora, dots)');
    const arc = r => `<path class="b-arc" d="M${(158 + r * Math.cos(-.75)).toFixed(2)} ${(98 + r * Math.sin(-.75)).toFixed(2)} A${r} ${r} 0 0 1 ${(158 + r * Math.cos(.75)).toFixed(2)} ${(98 + r * Math.sin(.75)).toFixed(2)}" fill="none" stroke="${C.glow}" stroke-width="3" stroke-linecap="round" opacity="0"/>`;
    const tw = (k, cx, cy, s) => `<g class="b-tw" data-k="${k}" data-x="${cx}" data-y="${cy}" opacity="0"><path d="M${f2(cx - 6 * s)} ${cy}h${f2(12 * s)}M${cx} ${f2(cy - 6 * s)}v${f2(12 * s)}" stroke="${C.accent}" stroke-width="${f2(3 * s)}" stroke-linecap="round"/></g>`;
    return `<svg xmlns="${NS}" viewBox="0 0 200 200" width="100%" height="100%" overflow="visible" style="overflow:visible;display:block">${defs}
  <g class="b-parts">${Array.from({ length: NP }, () => `<circle r="1.7" fill="${C.ink}" opacity="0"/>`).join('')}</g>
  <ellipse class="b-shadow" cx="${CX}" cy="161" rx="40" ry="6.5" fill="${C.shadow}" filter="url(#${id}B3)"/>
  <ellipse class="b-ftint" cx="${CX}" cy="160" rx="46" ry="8" fill="${C.glow}" opacity="0" filter="url(#${id}B5)"/>
  <g class="b-talk">${halo}${pattern}</g>
  <g class="m-body b-body">
    <rect x="68" y="140" width="20" height="18" rx="8" fill="${C.feet}"/><rect x="112" y="140" width="20" height="18" rx="8" fill="${C.feet}"/>
    <rect ${bodyRect(0)} fill="url(#${id}G)"/>
    ${C.feetLift ? `<rect ${bodyRect(0)} fill="none" stroke="${C.feetLift}" stroke-opacity=".5" stroke-width="1.5"/>` : ''}
    <ellipse cx="76" cy="70" rx="17" ry="7" fill="#ffffff" opacity=".22" transform="rotate(-18 76 70)" filter="url(#${id}B2)"/>
    <g class="b-face"><g class="b-eyes">${eye('l')}${eye('r')}</g><g class="b-brows">${brow('l')}${brow('r')}</g></g>
  </g>
  <line class="b-scan" x1="0" y1="40" x2="0" y2="166" stroke="${C.glow}" stroke-width="2.5" stroke-linecap="round" opacity="0"/>
  <line class="b-scanglow" x1="0" y1="40" x2="0" y2="166" stroke="${C.glow}" stroke-width="10" stroke-linecap="round" opacity="0" filter="url(#${id}B5)"/>
  <g class="b-arcs">${arc(12)}${arc(12)}</g>
  <g class="b-think">${[[148, 56, 3.2], [158, 44, 4.3], [171, 31, 5.5]].map(([cx, cy, r]) => `<circle class="b-td" cx="${cx}" cy="${cy}" r="${r}" fill="${C.glow}" opacity="0"/>`).join('')}</g>
  ${tw('a', 166, 64, 1)}${tw('b', 36, 74, .8)}${tw('c', 164, 140, .8)}
  <g class="b-chk" opacity="0"><circle cx="148" cy="58" r="11" fill="${C.accent}"/><path d="M142.6 58.4l3.8 3.8 7-7.6" fill="none" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></g>
  <g class="b-exc" opacity="0"><rect x="146.8" y="22" width="6.4" height="17" rx="3.2" fill="${C.accent}"/><circle cx="150" cy="45.5" r="3.5" fill="${C.accent}"/></g>
  <g class="b-conf" opacity="0">${CONF.map(c => c.pill ? `<rect x="${(c.x - 3.5).toFixed(2)}" y="${(c.y - 1.6).toFixed(2)}" width="7" height="3.2" rx="1.6" fill="${C.confetti[c.c]}"/>`
      : `<circle cx="${c.x.toFixed(2)}" cy="${c.y.toFixed(2)}" r="2.6" fill="${C.confetti[c.c]}"/>`).join('')}</g>
  <text class="b-zzz" x="146" y="60" fill="${C.glow}" font-size="15" font-family="sans-serif" font-weight="700" opacity="0">z</text></svg>`;
  }

  // ---------- particles (seeded; positions are functions of t) ----------
  function particle(p, wt, t, ts) {
    let x = 0, y = 0, o = 0, n = 0;
    const add = (k, px, py, po) => { if (k <= 0) return; x += k * px; y += k * py; o += k * po; n += k; };
    // working: dots drift round one tilted orbit, brighter on the near side
    { const a = p.a + p.w * t, s = Math.sin(a); add(wt.pOrbit, CX + p.r * Math.cos(a), CY + 4 + p.r * p.tilt * s, .25 + .4 * clamp(s + .3) + .15 * p.z); }
    // allset: scattered dots converge into a calm ring around the body over 2.2 s
    { const k = eout(clamp(ts / 2.2)), a = p.i / NP * 2 * Math.PI + .1 * t, rx = CX + 80 * Math.cos(a), ry = CY + 74 * Math.sin(a);
      add(wt.pSettle, lerp(p.sx, rx, k), lerp(p.sy, ry, k), lerp(.2, .5, k)); }
    // attentive: three rows of dots travel past behind the body on a gentle wave
    { const gx = -40 + 280 * fract(p.i / NP + p.j * .02 + t * .05), env = Math.exp(-Math.pow((gx - CX) / 90, 2)), row = p.row - 1;
      add(wt.pSignal, gx, CY + row * 18 + 7 * env * Math.sin(gx * .045 - t * 2.4 + row), .15 + .45 * env); }
    return n ? [x / n, y / n, o * Math.min(1, n)] : [0, 0, 0];
  }

  // ---------- instance ----------
  function make() {
    let L = {};  // refs follow engine.js rules
    const norm = s => s.toLowerCase().replace(/[^a-z0-9$.%]/g, '');
    function ref(r) {
      const m = r.trim().match(/^([^@+\s]+)(?:@([^+\s]+))?(?:\s*\+\s*([-\d.]+))?$/); if (!m) throw new Error('buddy: bad ref ' + r);
      const l = L[m[1]]; if (!l) throw new Error('buddy: bad ref ' + r); let s = l.start;
      if (m[2]) { const k = l.words.find(x => norm(x.w).startsWith(norm(m[2]))); if (!k) throw new Error('buddy: no word ' + r); s = k.s; }
      return s + parseFloat(m[3] || 0);
    }

    const M = { STATES: Object.keys(S), create: make };
    let el = null, svg = null, Q = {}, sched = [{ t: -1e9, state: 'idle' }], voice = null, cum = null, onsets = [], spans = [], places = [], glow = 'aurora', dark = false;
    M.mount = (host, opts = {}) => {
      el = host; const theme = opts.theme || host.dataset.theme || 'light'; glow = opts.glow || host.dataset.glow || 'aurora'; dark = theme === 'dark';
      const C = palette(host, theme, opts.colors || {}), id = 'bd' + (++UID);
      host.innerHTML = build(id, C, glow); svg = host.querySelector('svg');
      const q = s => svg.querySelector(s), qa = s => [...svg.querySelectorAll(s)];
      Q = { body: q('.b-body'), eyes: q('.b-eyes'), shadow: q('.b-shadow'), ftint: q('.b-ftint'), talk: q('.b-talk'), halog: q('.b-halog'), rim: q('.b-rim'),
        rip: qa('.b-rip'), aur: qa('.b-aur'), gdots: qa('.b-gdot'), gdotg: q('.b-gdots'), parts: qa('.b-parts circle'),
        eye: qa('.b-eye').map(g => ({ k: g.dataset.k, cy: EYE[g.dataset.k][1], pupil: g.querySelector('.b-pupil'), lidT: g.querySelector('.b-lidT'), lidB: g.querySelector('.b-lidB'),
          white: g.querySelector('.b-white'), shut: g.querySelector('.b-shut') })),
        brow: Object.fromEntries(qa('.b-brow').map(b => [b.dataset.k, b])),
        tw: Object.fromEntries(qa('.b-tw').map(g => [g.dataset.k, g])),
        chk: q('.b-chk'), exc: q('.b-exc'), td: qa('.b-td'), arcs: qa('.b-arc'), scan: q('.b-scan'), scanglow: q('.b-scanglow'),
        conf: q('.b-conf'), confn: [...q('.b-conf').children], zzz: q('.b-zzz') };
      Q.shadow.setAttribute('opacity', C.shadowA); Q.shadowA = C.shadowA;
      if (!host.style.position) Object.assign(host.style, { position: 'absolute', width: (opts.size || 260) + 'px', height: (opts.size || 260) + 'px', left: '0', top: '0', pointerEvents: 'none', zIndex: 5 });
      return M;
    };
    M.schedule = list => { list.forEach(x => { if (!S[x.state]) pose(x.state, 0); }); sched = [{ t: -1e9, state: list[0]?.state || 'idle' }, ...list].sort((a, b) => a.t - b.t); return M; };
    // Speech glow source. Smoothed once here (fast attack, slow release) so the glow breathes instead of flickering.
    const FPS = 100;
    function smooth(raw) {
      const up = 1 - Math.exp(-1 / (FPS * .06)), down = 1 - Math.exp(-1 / (FPS * .25)), out = new Float32Array(raw.length); let y = 0;
      for (let i = 0; i < raw.length; i++) { const x = raw[i]; y += (x > y ? up : down) * (x - y); out[i] = y; }
      return out;
    }
    function setVoice(raw) {
      voice = smooth(raw); cum = new Float32Array(voice.length); onsets = [];
      for (let i = 1; i < voice.length; i++) cum[i] = cum[i - 1] + voice[i] / FPS;   // speech "distance": patterns move with it
      let last = -1e9;   // syllable onsets: a sharp rise in raw loudness, at most one per 0.2 s
      for (let i = 3; i < raw.length; i++) if (raw[i] - raw[i - 3] > .22 && raw[i] > .3 && i - last >= 20) { onsets.push({ t: i / FPS, a: Math.min(1, raw[i]) }); last = i; }
    }
    const sample = (arr, t) => { if (!arr || !arr.length) return 0; const f = t * FPS, i = Math.max(0, Math.floor(f)); if (i >= arr.length - 1) return arr[arr.length - 1] || 0; return arr[i] + (arr[i + 1] - arr[i]) * (f - i); };
    M.voice = env => { if (env.fps !== FPS) throw new Error('buddy: envelope fps must be ' + FPS); setVoice(env.v); return M; };
    M.words = w => {     // fallback: a soft bump per word, peak in its first third (where the stressed syllable usually sits)
      const end = Math.max(0, ...w.map(x => x.e)) + 1, raw = new Float32Array(Math.ceil(end * FPS));
      w.forEach(x => { const a = Math.round(x.s * FPS), b = Math.max(a + 8, Math.round(x.e * FPS));
        for (let i = a; i < b && i < raw.length; i++) { const p = (i - a) / (b - a); raw[i] = Math.max(raw[i], p < .33 ? p / .33 : 1 - .6 * (p - .33) / .67); } });
      setVoice(raw); return M; };
    M.lines = l => { spans = l.map(x => ({ s: x.s, e: x.e })); return M; };
    M.place = list => { places = list.slice().sort((a, b) => a.t - b.t); return M; };

    function stateAt(t) {   // blended pose at t, cross-fading 0.25 s into each new state
      let i = 0; for (let k = 0; k < sched.length; k++) if (sched[k].t <= t) i = k;
      const cur = sched[i], P = pose(cur.state, t - cur.t);
      if (i > 0) { const prev = sched[i - 1], k = eio(clamp((t - cur.t) / .25)); if (k < 1) return [mix(pose(prev.state, t - prev.t), P, k), t - cur.t]; }
      return [P, t - cur.t];
    }
    function speak(t) {     // 0..1 speech glow at t
      if (!voice) return 0;
      const v = t < 0 || t * FPS >= voice.length ? 0 : sample(voice, t);
      // resting glow through a spoken line, so it never strobes off between words; fully dark only in real pauses
      let rest = 0; for (const l of spans) rest = Math.max(rest, Math.min(clamp((t - l.s + .15) / .15), clamp((l.e + .3 - t) / .3)));
      return Math.min(1, Math.max(v, .16 * eio(rest)));
    }
    function placeAt(t) {
      if (!places.length) return null; let a = places[0];
      for (let i = 1; i < places.length; i++) { const b = places[i]; if (t < b.t) break;
        const k = eio(clamp((t - b.t) / (b.dur || .9))); a = { x: lerp(a.x, b.x, k), y: lerp(a.y, b.y, k), scale: lerp(a.scale ?? 1, b.scale ?? 1, k) }; }
      return a;
    }

    M.render = t => {
      if (!svg) return true;
      const [P, ts] = stateAt(t), v = speak(t), tf = (ox, oy, s) => `translate(${ox} ${oy}) ${s} translate(${-ox} ${-oy})`;
      // body: offset, tilt about the feet, squash anchored at the feet, uniform scale about the centre
      Q.body.setAttribute('transform', `translate(${f2(P.bx)} ${f2(P.by)}) rotate(${f2(P.br)} ${CX} ${FOOT_Y}) ` + tf(CX, FOOT_Y, `scale(${f3(P.bsx)} ${f3(P.bsy)})`) + ' ' + tf(CX, CY, `scale(${f3(P.bs)})`));
      Q.eyes.setAttribute('transform', `translate(${f2(.35 * P.ex)} ${f2(.3 * P.ey)}) ` + tf(CX, 100, `scale(${f3(P.es)})`));
      const lid = P.lid + (1 - P.lid) * clamp(P.blink), px = clampR(P.ex, 4.5), py = clampR(P.ey, 5);
      Q.eye.forEach(e => {
        e.pupil.setAttribute('transform', `translate(${f2(px)} ${f2(py)})`);
        e.lidT.setAttribute('cy', f2(e.cy - EYE.ry - 18.5 + lid * (2 * EYE.ry + 5.5)));   // move by cy, not transform: the lid shares the body's gradient space
        e.lidB.setAttribute('cy', f2(e.cy + EYE.ry + 14.5 - clamp(P.lidB) * (EYE.ry * 1.5 + 1.5)));
        e.white.setAttribute('opacity', f3(1 - clamp((lid - .9) / .1)));
        e.shut.setAttribute('opacity', f3(clamp((lid - .7) / .3)));
      });
      for (const k of ['l', 'r']) { const [bx0, by0] = EYE[k], s = k === 'l' ? -1 : 1;
        Q.brow[k].setAttribute('transform', `translate(${bx0} ${f2(by0 - 21 + (k === 'l' ? P.bryl : P.bryr))}) rotate(${f2(s * P.bra)})`); }
      // shadow: shrinks and fades as the body rises
      const lift = clamp(-P.by / 40);
      Q.shadow.setAttribute('transform', tf(CX, 161, `scale(${f3((1 - .35 * lift) * (P.bsx || 1))} 1)`)); Q.shadow.setAttribute('opacity', f3(Q.shadowA * (1 - .5 * lift)));
      // voice glow, following the body's hops and leans
      Q.talk.setAttribute('transform', `translate(${f2(P.bx)} ${f2(P.by)})`);
      Q.ftint.setAttribute('opacity', f3(.4 * v));
      const base = { halo: 1, ripple: .45, aurora: .3, dots: .3 }[glow];
      Q.halog.setAttribute('opacity', f3(base * v)); Q.halog.setAttribute('transform', tf(CX, CY, `scale(${f3(1 + .06 * v)})`));
      Q.rim.setAttribute('opacity', f3((dark ? .3 : 0) + .45 * v));
      if (glow === 'ripple') {   // a soft ring leaves the body on each stressed syllable
        const live = onsets.filter(o => t >= o.t && t - o.t < 1.1).slice(-Q.rip.length);
        Q.rip.forEach((r, j) => { const o = live[j]; if (!o) { r.setAttribute('opacity', 0); r.setAttribute('transform', ''); r.setAttribute('stroke-width', '3.00'); return; }
          const k = (t - o.t) / 1.1; r.setAttribute('transform', tf(CX, CY, `scale(${f3(1 + .5 * eout(k))})`));
          r.setAttribute('opacity', f3(.85 * o.a * Math.pow(1 - k, 1.5))); r.setAttribute('stroke-width', f2(3 * (1 - .5 * k))); });
      } else if (glow === 'aurora') {   // two soft lights circle behind the body, faster while it talks
        const th = sample(cum, t) * 2.2 + .3 * t;
        Q.aur.forEach((c, j) => { const a = th + j * Math.PI;
          c.setAttribute('cx', f2(CX + 24 * Math.cos(a))); c.setAttribute('cy', f2(CY + 18 * Math.sin(a)));
          c.setAttribute('r', f2(40 + 10 * v)); c.setAttribute('opacity', f3(.85 * v)); });
      } else if (glow === 'dots') {   // a dotted aura; a bright band travels round it with the speech
        const ph = sample(cum, t) * 7;
        Q.gdots.forEach((d, k) => { const a = k / GD * 2 * Math.PI, b = v * (.25 + .75 * Math.pow(.5 + .5 * Math.cos(2 * a - ph), 2));
          d.setAttribute('r', f2(1.2 + 2 * b)); d.setAttribute('opacity', f3(Math.min(1, 1.2 * b))); });
        Q.gdotg.setAttribute('transform', tf(CX, CY, `scale(${f3(1 + .05 * v)})`));
      }
      // accents
      for (const k of ['a', 'b', 'c']) { const g = Q.tw[k], x = +g.dataset.x, y = +g.dataset.y;
        g.setAttribute('opacity', f3(P['s' + k])); g.setAttribute('transform', tf(x, y, `scale(${f3(P['s' + k + 's'])})`)); }
      Q.chk.setAttribute('opacity', f3(P.chk)); Q.chk.setAttribute('transform', `translate(${f2(P.bx)} ${f2(P.by)}) ` + tf(148, 58, `scale(${f3(P.chks)})`));
      Q.exc.setAttribute('opacity', f3(P.exc)); Q.exc.setAttribute('transform', `translate(${f2(P.bx)} ${f2(P.by)}) ` + tf(150, 46, `scale(${f3(P.excs)})`));
      Q.td.forEach((c, i) => c.setAttribute('opacity', f3(P['td' + (i + 1)])));
      Q.td[0].parentNode.setAttribute('transform', `translate(${f2(P.bx)} ${f2(P.by)})`);
      [[P.a1o, P.a1s], [P.a2o, P.a2s]].forEach(([o, s], i) => { Q.arcs[i].setAttribute('opacity', f3(o)); Q.arcs[i].setAttribute('transform', tf(146, 98, `scale(${f3(s)})`)); });
      const sx = CX + P.scx;
      for (const n of [Q.scan, Q.scanglow]) { n.setAttribute('x1', f2(sx)); n.setAttribute('x2', f2(sx)); }
      Q.scan.setAttribute('opacity', f3(.75 * P.scan)); Q.scanglow.setAttribute('opacity', f3(.35 * P.scan));
      Q.conf.setAttribute('opacity', f3(P.conf));
      Q.confn.forEach((n, i) => { const c = CONF[i], p = loop(P.confp, 1.9, c.d * 1.9);
        n.setAttribute('opacity', f3(kf(p, [[0, 0], [.1, 1], [.75, 1], [1, 0]])));
        n.setAttribute('transform', `translate(0 ${f2(lerp(-8, 72, p * p))}) rotate(${f2(c.rot + 160 * p)} ${f2(c.x)} ${f2(c.y)})`); });
      Q.zzz.setAttribute('opacity', f3(P.zzz)); Q.zzz.setAttribute('transform', `translate(${f2(P.zx)} ${f2(P.zy)}) ` + tf(151, 54, `scale(${f3(P.zs)})`));
      const wt = { pOrbit: P.pOrbit, pSettle: P.pSettle, pSignal: P.pSignal };
      Q.parts.forEach((c, i) => { const [x, y, o] = particle(PT[i], wt, t, ts); c.setAttribute('cx', f2(x)); c.setAttribute('cy', f2(y)); c.setAttribute('opacity', f3(o)); });
      const pl = placeAt(t);
      if (pl) el.style.transform = `translate(${pl.x}px, ${pl.y}px) translate(-50%, -50%) scale(${pl.scale})`;
      return true;
    };

    // Narrator mode: from the stage's #mascot data attributes, once the timeline is known
    M.wire = tl => {
      L = {}; tl.lines.forEach(l => L[l.id] = l);
      const host = document.getElementById('mascot'); if (!host) return;
      M.mount(host, {});
      const parse = s => (s || '').split(/[;,]/).map(x => x.trim()).filter(Boolean).map(x => { const i = x.lastIndexOf(':'); return [x.slice(0, i), x.slice(i + 1)]; });
      M.schedule(parse(host.dataset.states).map(([r, st]) => ({ t: ref(r), state: st.trim() })));
      const pl = (host.dataset.place || '').split(';').map(x => x.trim()).filter(Boolean).map(x => {
        const i = x.lastIndexOf(':'), [px, py, s, d] = x.slice(i + 1).split(',').map(Number); return { t: ref(x.slice(0, i)), x: px, y: py, scale: s ?? 1, dur: d }; });
      if (pl.length) M.place(pl);
      M.lines(tl.lines.map(l => ({ s: l.start, e: l.start + l.dur })));
      const env = window.MASCOT_ENV, key = tl.total.toFixed(3) + '|' + tl.lines.map(l => l.start.toFixed(3)).join(',');
      if (env && env.key !== key) throw new Error('buddy: envelope.js is stale (voice or timing changed); re-run envelope.py <videoDir>');
      if (env) M.voice(env); else M.words(tl.lines.flatMap(l => l.words));
    };
    return M;
  }
  const M = make();

  // Auto-hook into engine.js if it is already loaded
  if (window.setup && window.render && !window.__mascotHooked) {
    window.__mascotHooked = true; const s0 = window.setup, r0 = window.render;
    window.setup = tl => { const r = s0(tl); M.wire(tl); return r; };
    window.render = t => { r0(t); return M.render(t); };
  }
  window.Mascot = M;
})();
