"""Post-drawn layers for desktop-app takes (assemble_live.py "cursor": "post", "redact": "post").

A desktop take (deskdrive.swift) is a window capture with no cursor in it: the real pointer is not captured and clicks
are AXPress. This module draws the skill's demo cursor (references/cursor.md: 18x22 rounded dark arrow, white 1.4 px
stroke, soft shadow, 0.7 s ease-out moves, 140 ms press, primary-colour pulse 10 -> 34 px over 450 ms) from the shot log,
and blurs the boxes deskdrive logged for redaction. Both work in capture pixels on the trimmed take (t = narration
seconds), before the camera zoom, so they zoom with the page like a baked-in cursor would.

cursor_layer(shots, sync, scale, total, out_dir[, pulse=(r,g,b)]) -> (sprite.mov path, anchor, x-expression, y-expression)
redact_filters(redact_log, scale, src_label, out_label) -> (filter strings, n boxes)
"""
import json, math, os, re, subprocess
from PIL import Image, ImageDraw, ImageFilter

# the cursor path from choreo_lib.js (keep in step with cursor.md)
PATH = ('M2.6 1.9c0-.8.9-1.2 1.5-.7l11.1 9.4c.6.5.3 1.5-.5 1.6l-4.5.4 2.6 5.8c.25.55 0 1.2-.55 1.45l-1.35.6'
        'c-.55.25-1.2 0-1.45-.55l-2.6-5.9-3.4 3.1c-.6.55-1.6.15-1.6-.7z')
TIP = (2.6, 1.9); MOVE = 0.7; PRESS = 0.14; PULSE = 0.45


def _flatten(d, steps=10):
    toks = re.findall(r'[MmLlCcZz]|-?\d*\.?\d+', d); pts = []; x = y = 0.0; cmd = None; i = 0
    while i < len(toks):
        if re.match(r'[A-Za-z]', toks[i]): cmd = toks[i]; i += 1
        if cmd in 'Zz': break
        n = {'M': 2, 'm': 2, 'L': 2, 'l': 2, 'C': 6, 'c': 6}[cmd]; v = [float(t) for t in toks[i:i + n]]; i += n
        rel = cmd.islower()
        if cmd in 'Mm': x, y = (x + v[0], y + v[1]) if rel else (v[0], v[1]); pts.append((x, y)); cmd = 'l' if rel else 'L'
        elif cmd in 'Ll': x, y = (x + v[0], y + v[1]) if rel else (v[0], v[1]); pts.append((x, y))
        else:
            c = [(x + v[0], y + v[1]), (x + v[2], y + v[3]), (x + v[4], y + v[5])] if rel else [(v[0], v[1]), (v[2], v[3]), (v[4], v[5])]
            p0 = (x, y)
            for k in range(1, steps + 1):
                u = k / steps; a, b, cc, dd = (1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u * u, u ** 3
                pts.append((a * p0[0] + b * c[0][0] + cc * c[1][0] + dd * c[2][0], a * p0[1] + b * c[0][1] + cc * c[1][1] + dd * c[2][1]))
            x, y = c[2]
    return pts


def _cursor(scale, press=1.0, ss=8):
    """RGBA cursor with its tip at (pad, pad) of the returned image; scale = capture px per CSS px."""
    k = scale * ss * press; pad = int(6 * scale)
    W, H = int(22 * scale) + 2 * pad, int(26 * scale) + 2 * pad
    pts = [((px - TIP[0]) * k + pad * ss, (py - TIP[1]) * k + pad * ss) for px, py in _flatten(PATH)]
    shape = Image.new('L', (W * ss, H * ss), 0); ImageDraw.Draw(shape).polygon(pts, fill=255)
    stroke = Image.new('L', (W * ss, H * ss), 0)
    ImageDraw.Draw(stroke).line(pts + [pts[0]], fill=255, width=max(1, round(1.4 * k / 1)), joint='curve')
    outer = Image.composite(Image.new('L', shape.size, 255), shape, stroke)            # shape grown by half the stroke
    img = Image.new('RGBA', shape.size, (0, 0, 0, 0))
    # shadows: drop-shadow(0 2px 3px rgba(0,0,0,.28)) + a 1 px hairline at .35
    for off, blur, op in ((2, 3, 0.28), (0, 1, 0.35)):
        sh = outer.filter(ImageFilter.GaussianBlur(blur * scale * ss / 2)).point(lambda v: int(v * op))
        layer = Image.new('RGBA', shape.size, (0, 0, 0, 0)); layer.putalpha(sh)
        img.alpha_composite(layer, (0, int(off * scale * ss)))
    white = Image.new('RGBA', shape.size, (255, 255, 255, 0)); white.putalpha(outer); img.alpha_composite(white)
    dark = Image.new('RGBA', shape.size, (17, 19, 24, 0)); dark.putalpha(Image.composite(Image.new('L', shape.size, 0), shape, stroke)); img.alpha_composite(dark)
    return img.resize((W, H), Image.LANCZOS), pad


def _ease(u): u = min(max(u, 0.0), 1.0); return 1 - (1 - u) ** 3


def track(shots, start):
    """[(t, x, y)] move starts in window px: every logged move or click aim point (pt), eased over MOVE seconds."""
    ev = sorted([s for s in shots if s.get('kind') in ('move', 'aim', 'click') and s.get('pt')], key=lambda s: s['t'])
    keys = []; cur = tuple(start); last_t = -1e9; last_to = cur
    for s in ev:
        to = tuple(s['pt'])
        if s['kind'] == 'click' and math.hypot(to[0] - last_to[0], to[1] - last_to[1]) < 4: continue   # already there
        t = s['t'] - (0.3 if s['kind'] == 'click' else 0.0)   # a re-aim before a press (target moved) is a short hop
        dur = 0.3 if s['kind'] == 'click' else float(s.get('dur') or MOVE)   # deskdrive logs the distance-scaled travel
        # a move that starts before the previous one landed starts from where the cursor is (CSS transition behaviour)
        if t < last_t + keys[-1][4] if keys else False:
            u = _ease((t - last_t) / keys[-1][4]); p0 = keys[-1][1]; p1 = keys[-1][2]
            cur = (p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u)
        else: cur = last_to
        keys.append((t, cur, to, 'io' if s.get('dur') else None, dur)); last_t = t; last_to = to   # 'io': eased in-out arc
    return keys


def _expr(keys, idx, start):
    # The cursor path as a FLAT sum of disjoint time windows, (gte(t,a)-gte(t,b))*value, with the same semantics as the old
    # nested if() chain (hold at a move's start point until it begins; a running move wins until it ends; then the next).
    # The nested form grew one level per move and ffmpeg failed to configure the overlay ("Cannot allocate memory") on a
    # 110 s desktop take with 46 moves.
    if not keys: return f'{start[idx]:.2f}'
    W = lambda a, b, v: f'(gte(t,{a:.3f})-gte(t,{b:.3f}))*({v})'
    terms = [f'(1-gte(t,{keys[0][0]:.3f}))*({keys[0][1][idx]:.2f})']     # before the first move
    end = keys[0][0]
    for t, p0, p1, style, dur in keys:
        if t > end: terms.append(W(end, t, f'{p0[idx]:.2f}'))            # hold at the next move's start
        a = max(t, end); b = t + dur
        if b > a:
            u = f'((t-{t:.3f})/{dur})'
            if style == 'io':                                   # in-out cubic plus a sideways bulge (cursor.md), as choreo_lib draws it
                dx, dy = p1[0] - p0[0], p1[1] - p0[1]; dist = math.hypot(dx, dy) or 1.0
                bulge = min(40.0, dist * 0.08) * (-1 if dx >= 0 else 1); nrm = (-dy / dist, dx / dist)[idx]
                e = f'if(lt({u},0.5),4*pow({u},3),1-pow(2-2*{u},3)/2)'
                terms.append(W(a, b, f'{p0[idx]:.2f}+({p1[idx] - p0[idx]:.2f})*{e}+({bulge * nrm:.2f})*sin(PI*{u})'))
            else:
                terms.append(W(a, b, f'{p0[idx]:.2f}+({p1[idx] - p0[idx]:.2f})*(1-pow(1-{u},3))'))
        end = max(end, b)
    terms.append(f'gte(t,{end:.3f})*({keys[-1][2][idx]:.2f})')
    return '+'.join(terms)


def cursor_layer(shots, sync, scale, total, out_dir, fps=30, pulse=(15, 118, 110)):
    """pulse: the click pulse colour (the brand primary: brand.rgb(b, 'primary'); the default is brand.DEFAULT's)."""
    start = sync.get('cursor_start') or [640, 400]
    keys = track(shots, start)
    clicks = [s['t'] for s in shots if s.get('kind') == 'click']
    base, pad = _cursor(scale); pressed, _ = _cursor(scale, 0.86)
    S = int(64 * scale); A = S // 2                                   # sprite S x S, tip at (A, A)
    path = os.path.join(out_dir, 'cursor_sprite.mov')
    ff = subprocess.Popen(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{S}x{S}', '-r', str(fps), '-i', '-',
                           '-c:v', 'qtrle', '-pix_fmt', 'argb', path], stdin=subprocess.PIPE)
    cache = {}
    for f in range(int(math.ceil(total * fps)) + 2):
        t = f / fps
        pa = next((t - c for c in clicks if 0 <= t - c < PULSE), None)
        pr = any(-0.02 <= t - c < PRESS for c in clicks)
        key = (None if pa is None else round(pa * fps), pr)
        if key not in cache:
            im = Image.new('RGBA', (S, S), (0, 0, 0, 0))
            if pa is not None:                                         # primary-colour pulse under the cursor
                e = _ease(pa / PULSE); d = 10 * (1 + 2.4 * e) * scale; bw = 2 * (1 + 2.4 * e) * scale; op = 1 - _ease(pa / PULSE)
                ss = 4; L = Image.new('RGBA', (S * ss, S * ss), (0, 0, 0, 0)); dr = ImageDraw.Draw(L); r = d / 2 * ss; c = A * ss
                dr.ellipse((c - r, c - r, c + r, c + r), fill=tuple(pulse) + (int(255 * 0.18 * op),), outline=tuple(pulse) + (int(255 * 0.55 * op),), width=max(1, int(bw * ss)))
                im.alpha_composite(L.resize((S, S), Image.LANCZOS))
            cimg = pressed if pr else base
            im.alpha_composite(cimg, (A - pad, A - pad))
            cache[key] = im.tobytes()
        ff.stdin.write(cache[key])
    ff.stdin.close(); ff.wait()
    X = f'({_expr(keys, 0, start)})*{scale}-{A}'; Y = f'({_expr(keys, 1, start)})*{scale}-{A}'
    return path, X, Y, len(keys), len(clicks)


def redact_intervals(log, q=6, pad_t=0.4, tail_t=0.05, navs=()):
    """[(box, t0, t1)] from deskdrive's redact log: one interval per box while it stays put, padded in time so a panel
    is covered from just before it appears (samples are ~0.33 s apart) until the first sample it is gone from (it
    was already off the page then; a 0.4 s trailing pad left stale blur over the next tab)."""
    log = sorted(log, key=lambda r: r['t']); open_ = {}; out = []
    for k, r in enumerate(log):
        seen = set()
        for b in r['boxes']:
            key = tuple(int(round(v / q)) for v in b); seen.add(key)
            if key not in open_: open_[key] = [b, r['t'], r['t']]
            else: open_[key][2] = r['t']
        for key in [k_ for k_ in open_ if k_ not in seen]:
            b, a, z = open_.pop(key); nt = r['t']
            # a nav click (tab, link) between the last sample that had the box and this one swapped the page: end the
            # blur just after the click instead of up to 0.33 s into the next page
            c = [n for n in navs if z <= n < nt]; out.append((b, a - pad_t, (min(c) + 0.25 if c else nt) + tail_t))   # gone in this sample: already off the page
    for b, a, z in open_.values(): out.append((b, a - pad_t, z + 1e6))
    return out


def redact_filters(log, scale, W, H, src, dst, total, navs=()):
    ivs = [(b, max(a, -1), min(z, total + 5)) for b, a, z in redact_intervals(log, navs=navs) if z > 0 and a < total]
    if not ivs: return [f'[{src}]null[{dst}]'], 0
    f = [f'[{src}]split=2[rd_base][rd_b0]', f'[rd_b0]gblur=sigma={18 * scale / 2:.0f},eq=brightness=0.04:saturation=0.6,split={len(ivs)}' + ''.join(f'[rd_s{i}]' for i in range(len(ivs)))]
    cur = 'rd_base'
    for i, (b, a, z) in enumerate(ivs):
        x, y = max(0, int(b[0] * scale)), max(0, int(b[1] * scale))
        w, h = min(W - x, int(b[2] * scale)), min(H - y, int(b[3] * scale))
        if w < 4 or h < 4: f.append(f'[rd_s{i}]nullsink'); continue
        f.append(f'[rd_s{i}]crop={w}:{h}:{x}:{y}[rd_c{i}]')
        nxt = f'rd_v{i}'
        f.append(f"[{cur}][rd_c{i}]overlay={x}:{y}:enable='between(t,{a:.3f},{z:.3f})'[{nxt}]"); cur = nxt
    f.append(f'[{cur}]null[{dst}]')
    return f, len(ivs)
