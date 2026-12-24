#!/usr/bin/env python3
"""Baseline measure + pairwise regression sheet (reviewers once found a new round worse than the baseline
even though each element was better; the zooms and the text jitter were the two big causes. Measure, then compare.)

Visual parameters only (voice is out of scope: Kokoro now, ElevenLabs later).

usage: compare.py measure <video.mp4> --out <dir> [--project <videoDir>] [--name N]
         writes <dir>/<N>.metrics.json and <dir>/<N>.strip.png (a frame at every cut + one every ~4 s, labelled)
       compare.py pair <new.mp4> <baseline.mp4> --out <dir> [--project-new D] [--project-base D] [--name N]
         measures both (cached by name) and writes <dir>/<N>.pair.png (new on top, baseline below, matched by relative
         position) and <dir>/<N>.pair.md (the metric table with a verdict per row: ok / LOSS)

Metrics (1080p-equivalent px; "short" = the frame's short side):
  cuts_per_min      scene changes (ffmpeg scene > 0.12 at 4 fps) per minute
  title_px/body_px  OCR line heights: per sampled frame the tallest line and the median line (caption band excluded),
                    median across frames
  lines_per_frame   OCR text lines on screen (density); text_area_pct: share of the frame covered by text boxes
  fill_pct          ink bounding box (pixels off the frame's dominant ground, caption band out) as % of the frame
  caption_px        median OCR height of caption-band lines
  palette           the 6 most used colours (hex, share)
  camera            from the project: moves/min, max zoom, mean move s, mean hold s (live: out/camera.json; stage:
                    window.camPlan via render.mjs)
  text_stability    review.py G11 (unstable box-seconds)
  cursor            review.py craft.cursor (live projects)
  shorts (W <= H): body_px leaves out card frames (<= 4 lines) and each frame's headline lines, and the type rows are judged
                    against the short-form band SHORT below, not the 16:9 baseline
The pairwise bar (review.md, critic.md): the new video may not LOSE to its baseline on look (type scale, fill, density),
motion / zoom (camera rate, max zoom, cuts), cursor, or text stability."""
import argparse, json, os, subprocess, sys, tempfile, statistics
from concurrent.futures import ThreadPoolExecutor
E = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, E)

def sh(a, **k): return subprocess.run(a, capture_output=True, text=True, **k)

def probe(v):
    j = json.loads(sh(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration', '-of', 'json', v]).stdout)
    return j['streams'][0]['width'], j['streams'][0]['height'], float(j['format']['duration'])

def cuts(v):
    o = sh(['ffmpeg', '-nostdin', '-v', 'info', '-i', v, '-vf', "fps=4,scale=320:-2,select='gt(scene,0.12)',metadata=print:key=lavfi.scene_score", '-an', '-f', 'null', '-']).stderr
    import re
    return [float(m) for m in re.findall(r'pts_time:([\d.]+)', o)]

def frame(v, t, d, tag):
    p = os.path.join(d, f'{tag}_{t:07.2f}.png')
    if not os.path.exists(p): sh(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', v, '-frames:v', '1', p])
    return p if os.path.exists(p) else None

def frame_metrics(p, W, H):
    import numpy as np, review
    from PIL import Image
    k = 1080 / min(W, H); cap_y = H * (0.86 if W >= H else 0.72)   # 9:16 captions sit 420 px up (base.css --cap-b): at 0.80 pop captions counted as body text (B1 2026-10-18)
    ls = review.ocr_all(p)
    body = [l for l in ls if l['box'][1] + l['box'][3] < cap_y and l['box'][3] >= 8 and len(l['text'].strip()) >= 2]
    capl = [l for l in ls if l['box'][1] > cap_y]
    im = np.asarray(Image.open(p).convert('RGB').resize((W // 4, H // 4))).astype(int)
    edge = np.concatenate([im[0], im[-1], im[:, 0], im[:, -1]])
    vals, cnt = np.unique((edge // 8) * 8, axis=0, return_counts=True); bg = vals[cnt.argmax()] + 4
    ink = (np.abs(im - bg).sum(axis=2) > 45); ink[int(cap_y / 4):] = False
    ys, xs = np.nonzero(ink)
    fill = 0.0 if not len(xs) else (xs.max() - xs.min()) * (ys.max() - ys.min()) / (ink.shape[0] * ink.shape[1]) * 100
    pal = Image.fromarray(im.astype('uint8')).quantize(6).convert('RGB').getcolors(1 << 16) or []
    bl = [l['box'][3] for l in body]
    if W <= H:   # short-form body (styles.md short-vertical "Type for phones"): a card frame (<= 4 lines: hero intro, statement,
        # wordmark outro) gives no body sample; elsewhere the frame's headline lines (>= 0.8x its tallest, when that is title class) are out
        top = max(bl, default=0); bl = [] if len(bl) <= SHORT['card_lines'] else [h for h in bl if not (top * k >= SHORT['headline_px'] and h >= 0.8 * top)]
    return {'title': max([l['box'][3] for l in body], default=0) * k, 'body': statistics.median(bl) * k if bl else 0,
            'lines': len(body), 'text_area': sum(l['box'][2] * l['box'][3] for l in body) / (W * H) * 100, 'fill': fill, 'ink': ink.mean() * 100,
            'cap': statistics.median([l['box'][3] for l in capl]) * k if capl else 0, 'pal': [(n, '#%02x%02x%02x' % c) for n, c in pal]}

def camera(project, total):
    if not project: return None
    import camera as cam
    keys = None
    cj = os.path.join(project, 'out', 'camera.json')
    if os.path.exists(cj): keys = json.load(open(cj))
    elif os.path.exists(os.path.join(project, 'stage.html')):
        r = sh(['node', os.path.join(E, 'render.mjs'), os.path.join(project, 'stage.html'), '16x9', tempfile.mkdtemp(), '--eval', 'window.camPlan ? window.camPlan() : []'], timeout=180)
        try:
            plan = json.loads(r.stdout.strip().splitlines()[-1]); mv = []; zmax = 1.0
            for c in plan:
                for a, b in zip([{'t': 0, 's': 1}] + c['keys'], c['keys']):
                    if abs(b['s'] - a['s']) > 0.02: mv.append(b['t'])
                    zmax = max(zmax, b['s'])
            return {'moves': len(mv), 'moves_per_min': round(len(mv) / (total / 60), 2), 'max_zoom': round(zmax, 2), 'source': 'stage camPlan',
                    'drifts': sum(1 for c in plan if (c.get('drift') or 0) > 0.004 or (c.get('frameDrift') or 0) > 0.004)}
        except Exception: return None
    if not keys: return None
    mv = cam.moves(keys); holds = [b[0] - a[0] for a, b in zip(keys, keys[1:]) if abs(b[3] - a[3]) < 1e-3 and abs(b[1] - a[1]) < 1]
    return {'moves': len(mv), 'moves_per_min': round(len(mv) / (total / 60), 2), 'max_zoom': round(max(k[3] for k in keys), 2),
            'move_s': round(statistics.mean([m['t1'] - m['t0'] for m in mv]), 2) if mv else None,
            'hold_s': round(statistics.mean(holds), 1) if holds else None, 'source': 'out/camera.json'}

def measure(v, out, name, project=None, stability=True):
    mp = os.path.join(out, f'{name}.metrics.json')
    if os.path.exists(mp) and os.path.getmtime(mp) > os.path.getmtime(v): return json.load(open(mp))
    import review
    if review.ocr_missing(): sys.exit(f'compare: {review.ocr_missing()} (every text measure here is OCR)')
    os.makedirs(out, exist_ok=True); W, H, D = probe(v); tmp = tempfile.mkdtemp(prefix='cmp_')
    cs = cuts(v); ts = sorted(set([round(c + 0.45, 2) for c in cs if c + 0.45 < D - 0.2] + [round(t, 2) for t in [x * 4.0 + 1.0 for x in range(int(D // 4))]]))
    with ThreadPoolExecutor(4) as ex: fr = list(ex.map(lambda t: (t, frame(v, t, tmp, 'f')), ts))
    with ThreadPoolExecutor(4) as ex: fm = list(ex.map(lambda tp: (tp[0], frame_metrics(tp[1], W, H)) if tp[1] else (tp[0], None), fr))
    fm = [m for t, m in fm if m]
    txt = [m for m in fm if m['lines']]
    pal = {}
    for m in fm:
        for n, c in m['pal']: pal[c] = pal.get(c, 0) + n
    tot = sum(pal.values()) or 1
    res = {'video': v, 'name': name, 'size': [W, H], 'duration': round(D, 1), 'cuts_per_min': round(len(cs) / (D / 60), 1),
           'title_px': round(statistics.median([m['title'] for m in txt]), 1) if txt else 0,
           'body_px': round(statistics.median([m['body'] for m in txt if m['body']]), 1) if any(m['body'] for m in txt) else 0, 'short': W <= H,
           'lines_per_frame': round(statistics.median([m['lines'] for m in fm]), 1), 'text_area_pct': round(statistics.median([m['text_area'] for m in fm]), 1),
           'fill_pct': round(statistics.median([m['fill'] for m in fm]), 1), 'ink_pct': round(statistics.median([m['ink'] for m in fm]), 1),
           'caption_px': round(statistics.median([m['cap'] for m in fm if m['cap']]), 1) if any(m['cap'] for m in fm) else 0,
           'palette': [(c, round(n / tot * 100, 1)) for c, n in sorted(pal.items(), key=lambda x: -x[1])[:6]],
           'camera': camera(project, D), 'frames': len(fm)}
    if stability:
        g, info = review.g11_text_stability(v, tmp); res['text_stability'] = {'status': g['status'], **info}
    if project and os.path.isdir(os.path.join(project, 'raw')):
        try:
            rp = os.path.join(tmp, 'r.json'); sh(['python3', os.path.join(E, 'review.py'), project, '--video', os.path.relpath(v, project), '--report', rp, '--warn-ok', '--no-frames'], timeout=1200)
            res['cursor'] = json.load(open(rp))['craft'].get('cursor')
        except Exception: pass
    strip(fr, os.path.join(out, f'{name}.strip.png'), W, H)
    json.dump(res, open(mp, 'w'), indent=1); return res

def strip(fr, path, W, H, cols=6):
    from PIL import Image, ImageDraw, ImageFont
    TW = 320 if W >= H else 180; TH = round(TW * H / W); fr = [(t, p) for t, p in fr if p]
    rows = (len(fr) + cols - 1) // cols; im = Image.new('RGB', (cols * TW, rows * (TH + 20)), (16, 18, 28)); d = ImageDraw.Draw(im)
    try:
        sys.path.insert(0, E); import brand; f = ImageFont.truetype(brand.font_path(brand.load(None), 'body'), 13)
    except Exception: f = ImageFont.load_default()
    for i, (t, p) in enumerate(fr):
        x, y = (i % cols) * TW, (i // cols) * (TH + 20); im.paste(Image.open(p).convert('RGB').resize((TW, TH)), (x, y))
        d.text((x + 4, y + TH + 3), f'{int(t // 60)}:{t % 60:04.1f}', font=f, fill=(150, 200, 255))
    im.save(path)

# Short-form baseline: a 9:16 / 1:1 / 4:5 short is not judged against a 16:9 explainer's type scale (it is
# read on a phone, and its hook / outro cards and pop captions have no 16:9 counterpart). Its type rows use this band instead
# (OCR px at 1080 on the short side; reasoning in styles.md short-vertical "Type for phones"). Camera, stability and cursor
# rows still compare with the baseline, and the pair sheet still shows it for the by-eye look.
SHORT = {'body': (28, 44), 'title_max': 100, 'card_lines': 4, 'headline_px': 52}

ROWS = [  # metric, label, how the new one loses (None = report only)
    ('title_px', 'title px (1080p)', lambda n, b: n > b * 1.2 + 6), ('body_px', 'body px', lambda n, b: n > b * 1.25 + 4),
    ('fill_pct', 'fill % (ink box)', lambda n, b: n > b + 15), ('lines_per_frame', 'text lines / frame', None),
    ('cuts_per_min', 'cuts / min', None), ('caption_px', 'caption px', None)]

def pair(a):
    nm = a.name or os.path.splitext(os.path.basename(a.new))[0]
    N = measure(a.new, a.out, nm + '.new', a.project_new); B = measure(a.base, a.out, nm + '.base', a.project_base)
    md = [f'# {nm}: new vs baseline', '', f'new `{a.new}`  \nbaseline `{a.base}`', '', '| metric | new | baseline | verdict |', '|---|---|---|---|']
    loss = []
    short = N.get('short', N['size'][0] <= N['size'][1])
    if short: md[4] = '| metric | new | baseline (short-form band for type rows) | verdict |'
    for k, lab, bad in ROWS:
        n, b = N.get(k, 0), B.get(k, 0); v = 'LOSS' if bad and b and bad(n, b) else 'ok'
        if short and k in ('title_px', 'body_px', 'fill_pct'):
            lo, hi = SHORT['body'] if k == 'body_px' else (0, SHORT['title_max']) if k == 'title_px' else (None, None)
            if lo is None: md.append(f'| {lab} | {n} | {b} (16:9, report only) | - |'); continue
            v = 'LOSS' if n and not (lo <= n <= hi) else 'ok'; b = f'{lo}-{hi} short band' if lo else f'<= {hi} short band'
        if v == 'LOSS': loss.append(lab)
        md.append(f'| {lab} | {n} | {b} | {v} |')
    cn, cb = N.get('camera') or {}, B.get('camera') or {}
    if cn or cb:
        zl = (cn.get('max_zoom') or 1) > max(1.5, (cb.get('max_zoom') or 1) + 0.1); rl = (cn.get('moves_per_min') or 0) > max(4.6, (cb.get('moves_per_min') or 0) + 1)
        md.append(f"| camera max zoom | {cn.get('max_zoom')} | {cb.get('max_zoom')} | {'LOSS' if zl else 'ok'} |")
        md.append(f"| camera moves / min | {cn.get('moves_per_min')} | {cb.get('moves_per_min')} | {'LOSS' if rl else 'ok'} |")
        md.append(f"| held drifts (stage) | {cn.get('drifts', '-')} | {cb.get('drifts', '-')} | {'LOSS' if (cn.get('drifts') or 0) > 0 else 'ok'} |")
        loss += (['max zoom'] if zl else []) + (['camera rate'] if rl else []) + (['drift'] if (cn.get('drifts') or 0) > 0 else [])
    sn, sb = (N.get('text_stability') or {}), (B.get('text_stability') or {})
    if sn:
        sl = sn.get('status') == 'fail'; md.append(f"| text stability (unstable box-s) | {sn.get('unstable')} | {sb.get('unstable')} | {'LOSS' if sl else 'ok'} |")
        if sl: loss.append('text stability')
    un, ub = N.get('cursor'), B.get('cursor')
    if isinstance(un, dict) and isinstance(ub, dict):
        cl = un.get('peak_speed', 0) > max(3000, ub.get('peak_speed', 0) * 1.2) or len(un.get('whips', [])) > len(ub.get('whips', []))
        md.append(f"| cursor peak px/s, whips | {un.get('peak_speed')}, {len(un.get('whips', []))} | {ub.get('peak_speed')}, {len(ub.get('whips', []))} | {'LOSS' if cl else 'ok'} |")
        if cl: loss.append('cursor')
    md += ['', f"palette new: {N['palette'][:4]}", f"palette base: {B['palette'][:4]}", '',
           f"**{'NOT SHIPPABLE: loses on ' + ', '.join(loss) if loss else 'at least as good on every measured row'}** (then judge the pair sheet by eye: look, motion, cursor)"]
    open(os.path.join(a.out, nm + '.pair.md'), 'w').write('\n'.join(md) + '\n')
    from PIL import Image
    ia, ib = Image.open(os.path.join(a.out, nm + '.new.strip.png')), Image.open(os.path.join(a.out, nm + '.base.strip.png'))
    w = max(ia.width, ib.width); o = Image.new('RGB', (w, ia.height + ib.height + 12), (255, 255, 255)); o.paste(ia, (0, 0)); o.paste(ib, (0, ia.height + 12))
    o.save(os.path.join(a.out, nm + '.pair.png')); print('\n'.join(md)); return 1 if loss else 0

def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest='cmd', required=True)
    m = sp.add_parser('measure'); m.add_argument('video'); m.add_argument('--out', required=True); m.add_argument('--project'); m.add_argument('--name')
    p = sp.add_parser('pair'); p.add_argument('new'); p.add_argument('base'); p.add_argument('--out', required=True)
    p.add_argument('--project-new'); p.add_argument('--project-base'); p.add_argument('--name')
    a = ap.parse_args()
    if a.cmd == 'measure':
        r = measure(a.video, a.out, a.name or os.path.splitext(os.path.basename(a.video))[0], a.project); print(json.dumps({k: v for k, v in r.items() if k != 'palette'}, indent=1)); return 0
    return pair(a)

if __name__ == '__main__':
    sys.exit(main())
