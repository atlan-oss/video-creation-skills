/* Plugin-launch look (references/launch-film.md): draws what the engine has no attribute for. Loaded after engine.js and
   reel-kit.js; it wraps window.render, so frames stay a pure function of t.
   1. Shades: every blue-in-the-reference of this look is the kit's --primary with a fixed hue / saturation / lightness shift,
      written to CSS variables (--lk-*) that launch-kit.css reads. Change the brand kit and the ground, wallpapers and dots follow.
   2. Ground: a tiled primary ground on <canvas id="bgm">, tiles in white and --secondary that breathe slowly.
   3. Film keys: <script type="application/json" id="lk-film">[{"s":"#id","k":[[t,{o,y,z,l,t,w,h}],...]}]</script>, written by
      launch_stage.py: opacity (o), vertical move in px (y), scale (z), or a box (l,t,w,h), eased between keys. */
(() => {
  const FILM = JSON.parse((document.getElementById('lk-film') || {}).textContent || '[]');
  const CV = document.getElementById('bgm'), G = CV.getContext('2d'), H = document.documentElement;
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const ease = x => { x = clamp(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
  const hash = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

  const rgb = name => { G.fillStyle = '#000'; G.fillStyle = getComputedStyle(H).getPropertyValue(name).trim() || '#000'; const s = G.fillStyle;   // the canvas normalises any CSS colour
    return s[0] === '#' ? [1, 3, 5].map(i => parseInt(s.slice(i, i + 2), 16)) : s.match(/[\d.]+/g).slice(0, 3).map(Number); };
  const toHsl = c => { const [r, g, b] = c.map(v => v / 255), mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn, l = (mx + mn) / 2;
    if (!d) return [0, 0, l];
    const h = mx === r ? ((g - b) / d + 6) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
    return [h * 60, l > .5 ? d / (2 - mx - mn) : d / (mx + mn), l]; };
  const toHex = ([h, s, l]) => { const a = s * Math.min(l, 1 - l), f = n => { const k = (n + h / 30) % 12; return Math.round(255 * (l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))).toString(16).padStart(2, '0'); }; return '#' + f(0) + f(8) + f(4); };
  const P = toHsl(rgb('--primary')), TILE = rgb('--secondary');
  const shade = (dh, ks, dl) => toHex([(P[0] + dh + 360) % 360, clamp(P[1] * ks), clamp(P[2] + dl, .03, .97)]);
  // name: [hue shift in degrees, saturation factor, lightness shift]
  const SHADES = { g0: [.4, 1.032, -.1], g1: [0, 1, 0], g2: [0, .979, .035], g4: [.6, 1.026, -.139],              // ground, left to right
    w0: [-18.2, 1.267, .294], w1: [-12.5, 1.141, .208], w2: [-7.5, .949, .084], w3: [-3.6, .816, -.024],          // laptop wallpaper
    p0: [-12.6, 1.221, .257], p1: [-7.5, .984, .114], p3: [.5, .964, -.259],                                      // phone wallpaper
    field: [-6.2, 1.048, .098], dot: [-8, .68, .455], shadow: [-.2, 1.112, -.345] };
  const S = {}; for (const k in SHADES) { S[k] = shade(...SHADES[k]); H.style.setProperty('--lk-' + k, S[k]); }

  function ground(t) { const W = 1920, Hh = 1080, Z = 96, g = G.createLinearGradient(0, 0, W, 0);
    [[0, S.g0], [.24, S.g1], [.5, S.g2], [.76, S.g1], [1, S.g4]].forEach(([p, c]) => g.addColorStop(p, c)); G.fillStyle = g; G.fillRect(0, 0, W, Hh);
    for (let y = 0; y < 12; y++) for (let x = 0; x < 20; x++) { const k = x * 7.31 + y * 23.17, b = hash(k); if (b < .62) continue;
      const tw = .5 + .5 * Math.sin(6.283 * (t * .16 + hash(k + 3))), a = ((b - .62) / .38) * (.03 + .13 * tw);
      G.fillStyle = `rgba(${hash(k + 7) > .8 ? TILE.join(',') : '255,255,255'},${a.toFixed(4)})`; G.fillRect(x * Z, y * Z, Z, Z); } }

  function film(t) { ground(t);
    for (const f of FILM) { const el = document.querySelector(f.s); if (!el) continue; const K = f.k; let a = K[0][1], b = a, p = 0;
      for (let i = 0; i < K.length; i++) if (t >= K[i][0]) { a = K[i][1]; b = (K[i + 1] || K[i])[1]; p = K[i + 1] ? ease((t - K[i][0]) / (K[i + 1][0] - K[i][0])) : 0; }
      const v = n => a[n] + ((b[n] === undefined ? a[n] : b[n]) - a[n]) * p, px = n => Math.round(v(n)) + 'px';
      if (a.o !== undefined) { el.style.opacity = v('o').toFixed(3); el.style.visibility = v('o') < .005 ? 'hidden' : ''; }
      if (a.y !== undefined) el.style.transform = `translateY(${px('y')})`;
      if (a.z !== undefined) el.style.transform = v('z') === 1 ? '' : `scale(${v('z').toFixed(4)})`;
      if (a.l !== undefined) { el.style.left = px('l'); el.style.top = px('t'); el.style.width = px('w'); el.style.height = px('h'); } } }
  const draw = window.render; window.render = t => { const r = draw(t); film(t); return r; };
})();
