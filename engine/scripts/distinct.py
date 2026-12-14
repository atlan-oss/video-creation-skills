#!/usr/bin/env python3
"""Distinctness check across videos of a series: do any two look alike at a glance?

usage: distinct.py <videoDir> <videoDir> ... [--min-dims 3] [--max-sim 0.80]

Two signatures per video, compared pairwise:
  look    the brief's variant (intro, outro, signature transition, background, layout, theme, caption mode) plus the aspect:
          pairs that differ on fewer than --min-dims of these read as the same template
  pixels  from the render (newest out/*.mp4, or the brief's "final"): a palette histogram of the CONTENT pixels only (12 hue x
          3 lightness bins + grey; the frame's own ground is excluded, so two dark videos are not alike just for being dark)
          and a layout map (where the ink sits on an 8x8 grid), averaged over 12 frames; similarity 0..1
  structure from stage.html: the scene sequence as component signatures (intro/outro card designs, browser / shot / big number /
          before-after / step flow / statement / kinetic type / diagram ...): Jaccard of scene signatures and of components
A pair is ALIKE when it differs on fewer than --min-dims look dimensions, or when BOTH its pixels exceed --max-sim (+0.10
when the aspects differ: a reel and a 16:9 video never share a feed row) AND its structure exceeds --max-struct (0.6):
looking alike in a thumbnail is only a problem when the videos are also built the same way (final pass: any two dark 1:1
launches used to be flagged on pixels alone).
Exit 1 when any pair is flagged. round 2 (2026-10-17): s1 concept and s5 humour both read light / left / box / small wordmark;
this check is what catches that before a reviewer does. brief.py scaffold prints the same look distance to the nearest sibling.
"""
import argparse, glob, json, os, re, subprocess, sys
COMP = ['browser', 'shot', 'phone', 'textcard', 'bleed', 'bn', 'ba', 'flowx', 'stmt', 'kt-block', 'split', 'bars', 'donut', 'term',
        'dg', 'bullets', 'icon-tile', 'chip', 'hotspot', 'quote', 'lower3', 'step', 'scatter', 'pills', 'kpi']
DIMS = ('intro', 'outro', 'tr', 'bgx', 'layout', 'theme', 'caps')


def brief(d):
    try: return json.load(open(os.path.join(d, 'brief.json')))
    except Exception: return {}


def look(d):
    b = brief(d); v = b.get('variant', {}); return {**{k: v.get(k) for k in DIMS}, 'aspect': b.get('aspect')}


def look_diff(a, b):
    return [k for k in DIMS + ('aspect',) if a.get(k) != b.get(k)]


def structure(d):
    p = next((x for x in (os.path.join(d, 'stage.html'), os.path.join(d, 'slides', 'stage.html')) if os.path.exists(x)), None)
    if not p: return None
    sc = re.findall(r'<section class="scene([^"]*)"[^>]*>(.*?)</section>', open(p).read(), flags=re.S); out = []
    for cls, body in sc:
        card = re.findall(r'\b(?:i|o|s|wm)-[a-z]+\b', cls)
        comps = sorted({c for c in COMP if re.search(r'class="(?:[^"]*\s)?' + re.escape(c) + r'(?=[\s"])', body)} | ({'video'} if '<video' in body else set()) | ({'img'} if '<img' in body else set()))
        out.append('|'.join(card + comps) or 'text')
    return out


def struct_sim(a, b):
    if not a or not b: return None
    from collections import Counter
    ca, cb = Counter(a), Counter(b); seq = sum((ca & cb).values()) / max(1, sum((ca | cb).values()))
    ta = {t for x in a for t in x.split('|')}; tb = {t for x in b for t in x.split('|')}
    return round(0.5 * seq + 0.5 * len(ta & tb) / max(1, len(ta | tb)), 3)


def render_of(d):
    b = brief(d)
    if b.get('final') and os.path.exists(os.path.join(d, b['final'])): return os.path.join(d, b['final'])
    c = [f for f in glob.glob(os.path.join(d, 'out', '*.mp4')) if not os.path.basename(f).startswith('.')]
    return max(c, key=os.path.getmtime) if c else None


def pixel_sig(video, n=12):
    import numpy as np
    dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video]).decode())
    hist = np.zeros(39); lay = np.zeros(64)
    for k in range(n):
        t = dur * (k + 0.5) / n
        raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-ss', f'{t:.2f}', '-i', video, '-frames:v', '1', '-vf', 'scale=64:64,format=rgb24',
                              '-f', 'rawvideo', '-'], capture_output=True).stdout
        if len(raw) < 64 * 64 * 3: continue
        px = np.frombuffer(raw, np.uint8).reshape(64, 64, 3).astype(float) / 255
        mx, mn = px.max(2), px.min(2); sat = (mx - mn) / (mx + 1e-6); lum = px.mean(2)
        r, g, b = px[..., 0], px[..., 1], px[..., 2]
        hue = (np.degrees(np.arctan2(np.sqrt(3) * (g - b), 2 * r - g - b)) + 360) % 360
        col = sat > 0.25
        hb = (hue // 30).astype(int).clip(0, 11); lb = (lum * 3).astype(int).clip(0, 2)
        # ink map: distance from the frame's own background (its median colour), on an 8x8 grid
        bg = np.median(px.reshape(-1, 3), 0); ink = np.abs(px - bg).sum(2) > 0.25
        lay += ink.reshape(8, 8, 8, 8).mean((1, 3)).ravel()
        # palette of the CONTENT pixels only (the ground is the theme, which the look signature already compares);
        # 12 hues x 3 lightness for colour, 3 lightness bins for greys
        m = ink if ink.sum() > 20 else np.ones_like(ink)
        h = np.zeros(39); np.add.at(h, hb[col & m] * 3 + lb[col & m], 1); np.add.at(h, 36 + lb[~col & m], 1); hist += h / max(1, h.sum())
    hist /= max(1, hist.sum()); lay /= max(1e-6, np.linalg.norm(lay))
    return hist, lay


def sim(sa, sb):
    import numpy as np
    (ha, la), (hb, lb) = sa, sb
    pal = float(np.minimum(ha, hb).sum())                # histogram intersection
    lay = float((la * lb).sum())                         # cosine of the ink maps
    return round(0.5 * pal + 0.5 * lay, 3), round(pal, 3), round(lay, 3)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('dirs', nargs='+'); ap.add_argument('--min-dims', type=int, default=3); ap.add_argument('--max-sim', type=float, default=0.80)
    ap.add_argument('--max-struct', type=float, default=0.6)
    a = ap.parse_args()
    ds = [os.path.abspath(d) for d in a.dirs]; looks = {d: look(d) for d in ds}; sigs = {}; sts = {d: structure(d) for d in ds}
    for d in ds:
        v = render_of(d)
        if v: sigs[d] = pixel_sig(v)
    bad = 0
    print(f"{'pair':<44} {'look dims differing':<46} {'pixels (all / palette / layout)':<26} structure")
    for i, x in enumerate(ds):
        for y in ds[i + 1:]:
            diff = look_diff(looks[x], looks[y]); s = sim(sigs[x], sigs[y]) if x in sigs and y in sigs else None
            st = struct_sim(sts[x], sts[y])
            # thumbnails are squashed to 64x64, so the pixel score cannot see the frame's shape: a 9:16 reel and a 16:9 video
            # on the same ground score high yet never sit side by side in one feed; different aspects get a 0.10 higher bar
            bar = a.max_sim + (0.10 if 'aspect' in diff else 0.0)
            flag = len(diff) < a.min_dims or (s and s[0] > bar and (st is None or st > a.max_struct))
            bad += bool(flag)
            print(f"{os.path.basename(x) + ' ~ ' + os.path.basename(y):<44} {len(diff)}: {','.join(diff)[:40]:<43} "
                  f"{(str(s) if s else 'n/a (no render)'):<26} {st if st is not None else 'n/a'}{'  ALIKE' if flag else ''}")
    print(f'{bad} pair(s) look alike' if bad else 'all pairs distinct')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
