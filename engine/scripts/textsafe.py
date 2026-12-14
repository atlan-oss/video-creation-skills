#!/usr/bin/env python3
"""Text-safe framing: a crop or a camera push never cuts through text (a NEVER rule: cut text reads as broken).

Uses macOS Vision OCR (no installs) to find every text fragment on a still or a clip, then:
  textsafe.py boxes <img|mp4> [--times 0.5,2,4]   write <media>.text.json {"size":[w,h], "boxes":[[x,y,w,h,"text"],..]}
                                                  (image px, top-left; a clip = the union over 5 frames or --times).
                                                  Cached: rewritten only when the media is newer. render.mjs calls this
                                                  for every product still on a stage; clip9x16.py writes it for its clips.
  textsafe.py crop <img|mp4> --aspect 16:9 [--focus x,y] [--must "text"] [--at T] [--min-w 0.3]
                                                  the tightest crop of that aspect, around the focus / the line containing
                                                  --must, whose four edges cross no text (prints x,y,w,h + the smallest
                                                  text height inside); exit 2 when none exists (use a text card instead)
  textsafe.py check <img> --rect x,y,w,h          list the fragments a rectangle cuts
  textsafe.py cut <img> --rect x,y,w,h --out still.png [--air 1.5]
                                                  crop a still for a stage: refuses a rect that cuts text, then gives every
                                                  side whose nearest glyph sits closer than --air x glyph height to the edge
                                                  a margin in that edge's own background colour (a 40-col terminal or a
                                                  narrow app panel has ~25 px of air; on a card that reads as text touching
                                                  the frame). Writes the output's OCR sidecar.
  textsafe.py mark <img> --must "first line text" [--to "last line text"] [--word "SCORE"]
                                                  the style="left:..;top:..;width:..;height:.." of a .mark band over those
                                                  lines (or one word of the first line): top/bottom at the middle of the gaps to
                                                  the neighbouring lines, sides 0.9 glyph clear of every line end it covers
                                                  (the MARKEDGE lint's rule), clamped to the still
  textsafe.py card <img|mp4> --rect x,y,w,h --source "Settings page" [--at T]
                                                  a .textcard snippet: the OCR'd lines inside the rect, verbatim, in the brand mono face,
                                                  labelled "From <source>". Show the real screenshot first, then the card.
A fragment is "cut" when a crop edge passes through its glyphs (the OCR box minus its ~15% vertical padding) or within a third of a
glyph height of them; fragments wholly inside or outside are fine.
Library: boxes(path) -> (W, H, [(x, y, w, h, text)]); safe_crop(...); cuts(...).
"""
import argparse, html, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.expanduser('~/.cache/video-creation-skills')
SWIFT = r'''
import Foundation
import Vision
import AppKit
let a = CommandLine.arguments
guard a.count >= 2, let img = NSImage(contentsOfFile: a[1]), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { print("{\"error\":\"usage\"}"); exit(1) }
let W = Double(cg.width), H = Double(cg.height)
let req = VNRecognizeTextRequest(); req.recognitionLevel = .accurate; req.usesLanguageCorrection = false; req.minimumTextHeight = 0.006
try VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
var out: [[Any]] = []
for o in (req.results ?? []) {
  guard let c = o.topCandidates(1).first else { continue }
  let b = o.boundingBox
  out.append([Int(b.minX * W), Int((1 - b.maxY) * H), Int(ceil(b.width * W)), Int(ceil(b.height * H)), c.string])
}
print(String(data: try JSONSerialization.data(withJSONObject: ["size": [Int(W), Int(H)], "boxes": out]), encoding: .utf8)!)
'''
VIDEO = ('.mp4', '.mov', '.m4v', '.webm')


def _ocr_bin():
    os.makedirs(CACHE, exist_ok=True)
    src, exe = os.path.join(CACHE, 'ocr_frags.swift'), os.path.join(CACHE, 'ocr_frags')
    if not os.path.exists(exe) or not os.path.exists(src) or open(src).read() != SWIFT:
        open(src, 'w').write(SWIFT)
        subprocess.run(['swiftc', '-O', '-o', exe, src], check=True, capture_output=True)
    return exe


def ocr_image(path):
    """OCR fragments in image px. Small captures (< 2000 px wide: 1x screenshots, cropped stills) are read at 2x, since
    Vision misses small UI text (s3: the sidebar counts "672" / "530" at 12 px were not found, and a push cut them)."""
    src, k = os.path.abspath(path), 1
    w = int(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width', '-of', 'csv=p=0', src]).decode().split(',')[0])
    if w < 2000:
        k = 2; up = os.path.join(tempfile.mkdtemp(prefix='ts_'), 'up.png')
        subprocess.run(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-i', src, '-vf', 'scale=iw*2:ih*2:flags=lanczos', up], check=True); src = up
    r = subprocess.run([_ocr_bin(), src], capture_output=True, text=True, timeout=180)
    j = json.loads(r.stdout or '{}')
    if 'boxes' not in j: raise SystemExit(f'textsafe: OCR failed on {path}: {r.stderr[-300:]}')
    return round(j['size'][0] / k), round(j['size'][1] / k), [tuple([round(v / k) if i < 4 else v for i, v in enumerate(b)]) for b in j['boxes']]


def _dur(path):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path]).decode().strip() or 0)


def frame_png(path, t, out):
    subprocess.run(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-ss', f'{max(0, t):.3f}', '-i', path, '-frames:v', '1', out], check=True)
    return out


def boxes(path, times=None, write=True):
    """(W, H, [(x, y, w, h, text)]) for a still, or the union over frames of a clip. Cached in <path>.text.json."""
    side = path + '.text.json'
    if not times and os.path.exists(side) and os.path.getmtime(side) >= os.path.getmtime(path):
        j = json.load(open(side))
        if j.get('v') == 2: return j['size'][0], j['size'][1], [tuple(b) for b in j['boxes']]
    if os.path.splitext(path)[1].lower() in VIDEO:
        d = _dur(path); ts = times or [d * f for f in (0.02, 0.25, 0.5, 0.75, 0.97)]
        tmp = tempfile.mkdtemp(prefix='ts_'); W = H = 0; allb = []
        for i, t in enumerate(ts):
            W, H, b = ocr_image(frame_png(path, min(t, max(0, d - 0.05)), os.path.join(tmp, f'{i}.png'))); allb += b
        bs = _dedupe(allb)
    else:
        W, H, bs = ocr_image(path)
    if write: json.dump({'v': 2, 'size': [W, H], 'boxes': [list(b) for b in bs]}, open(side, 'w'))
    return W, H, bs


def _dedupe(bs):
    out = []
    for b in sorted(bs, key=lambda b: -b[2] * b[3]):
        if not any(abs(b[0] - o[0]) < 4 and abs(b[1] - o[1]) < 4 and abs(b[2] - o[2]) < 8 and abs(b[3] - o[3]) < 6 for o in out): out.append(b)
    return out


def glyph(b):
    """Vision line boxes carry ~15% padding above and below the glyphs (measured on terminal and app captures): the box an
    edge must not cross is the glyph box"""
    bx, by, bw, bh = b[:4]; return bx + 1, by + 0.15 * bh, bx + bw - 1, by + 0.85 * bh


def cuts(bs, x, y, w, h, margin=None):
    """fragments that a crop rect cuts: an edge passes through the glyphs or within a third of a glyph height of them (a line
    2 px inside an edge reads as cut, to the eye and to review.py's OCR gate)"""
    x1, y1 = x + w, y + h; hit = []
    for b in bs:
        bx, by, bx1, by1 = glyph(b); m = margin if margin is not None else max(2, 0.3 * (by1 - by))
        if bx1 <= x - m or bx >= x1 + m or by1 <= y - m or by >= y1 + m: continue                 # outside (with air)
        if bx >= x + m and bx1 <= x1 - m and by >= y + m and by1 <= y1 - m: continue                # inside
        hit.append(b)
    return hit


def _forbidden(bs, y0, y1, ws, pad):
    """x0 intervals (open) that make a window [x0, x0+ws] x [y0, y1] cut a fragment"""
    iv = []
    for b in bs:
        bx, by, bx1, by1 = glyph(b); p = max(pad, 0.3 * (by1 - by)); bx -= p; by -= p; bx1 += p; by1 += p
        if by1 <= y0 or by >= y1: continue
        if by < y0 < by1 or by < y1 < by1:      # top / bottom edge passes through the box: any horizontal overlap is a cut
            iv.append((bx - ws, bx1)); continue
        iv.append((bx, bx1)); iv.append((bx - ws, bx1 - ws))   # left edge / right edge inside the box
    return iv


def _nearest_free(iv, lo, hi, want):
    """the allowed x in [lo, hi] (outside every open interval) nearest want, or None"""
    if hi < lo: return None
    cands = [min(hi, max(lo, want)), lo, hi] + [e for a, b in iv for e in (a, b) if lo <= e <= hi]
    ok = [c for c in cands if not any(a < c < b for a, b in iv)]
    return min(ok, key=lambda c: abs(c - want)) if ok else None


def safe_crop(W, H, bs, aspect, focus=None, must=None, min_w=0.25, pad=3, step=None):
    """tightest crop of the given aspect (w/h) whose edges cross no fragment, containing the must-box (x, y, w, h) whole and
    keeping the focus point inside its middle 60%. Returns (x, y, w, h) or None."""
    fx, fy = focus if focus else ((must[0] + must[2] / 2, must[1] + must[3] / 2) if must else (W / 2, H / 2))
    wmax = min(W, H * aspect); step = step or max(2, int(H / 300))
    wmin = max(min_w * W, (must[2] + 2 * pad) if must else 0, (must[3] + 2 * pad) * aspect if must else 0)
    w = wmin
    while w <= wmax + 1e-6:
        h = w / aspect; best = None
        ylo, yhi = 0, H - h
        if must: ylo, yhi = max(ylo, must[1] + must[3] - h + pad), min(yhi, must[1] - pad)
        y = ylo; ys = []
        while y <= yhi + 1e-6: ys.append(y); y += step
        ys.sort(key=lambda v: abs(v + h / 2 - fy))
        for y in ys:
            if not (y + 0.2 * h <= fy <= y + 0.8 * h) and not must: continue
            xlo, xhi = 0, W - w
            if must: xlo, xhi = max(xlo, must[0] + must[2] - w + pad), min(xhi, must[0] - pad)
            x = _nearest_free(_forbidden(bs, y, y + h, w, pad), xlo, xhi, fx - w / 2)
            if x is None: continue
            if not must and not (x + 0.2 * w <= fx <= x + 0.8 * w): continue
            best = (int(round(x)), int(round(y)), int(round(w)), int(round(h))); break
        if best and not cuts(bs, *best): return best
        w += max(4, W * 0.01)
    return None


def find(bs, text):
    t = ''.join(c for c in text.lower() if c.isalnum())
    hits = [b for b in bs if t in ''.join(c for c in str(b[4]).lower() if c.isalnum())]
    return min(hits, key=lambda b: (b[1], b[0])) if hits else None


def cut_still(src, bs, rect, out, air=1.5):
    """crop `rect` from `src`; pad each side to `air` x the median glyph height of clear space, in that edge's colour"""
    from PIL import Image
    x, y, w, h = rect
    if cuts(bs, x, y, w, h): return None
    im = Image.open(src).convert('RGB').crop((x, y, x + w, y + h))
    inside = [glyph(b) for b in bs if b[0] >= x and b[1] >= y and b[0] + b[2] <= x + w and b[1] + b[3] <= y + h]
    if not inside: im.save(out); return (0, 0, 0, 0)
    gh = sorted(g[3] - g[1] for g in inside)[len(inside) // 2]; want = int(round(air * gh))
    gap = {'l': min(g[0] for g in inside) - x, 't': min(g[1] for g in inside) - y,
           'r': x + w - max(g[2] for g in inside), 'b': y + h - max(g[3] for g in inside)}
    pad = {k: max(0, int(want - v)) for k, v in gap.items()}
    def edge(box):   # median colour of a 3 px strip along one edge
        c = im.crop(box); px = sorted((c.getpixel((i, j)) for i in range(c.size[0]) for j in range(c.size[1])), key=sum); return px[len(px) // 2]
    W, H = im.size
    col = {'l': edge((0, 0, 3, H)), 'r': edge((W - 3, 0, W, H)), 't': edge((0, 0, W, 3)), 'b': edge((0, H - 3, W, H))}
    o = Image.new('RGB', (W + pad['l'] + pad['r'], H + pad['t'] + pad['b']), col['l'] if pad['l'] else col['r'] if pad['r'] else col['t'])
    for k, box in (('t', (0, 0, o.size[0], pad['t'])), ('b', (0, o.size[1] - pad['b'], o.size[0], o.size[1])),
                   ('l', (0, 0, pad['l'], o.size[1])), ('r', (o.size[0] - pad['r'], 0, o.size[0], o.size[1]))):
        if pad[k]: o.paste(col[k], box)
    o.paste(im, (pad['l'], pad['t'])); o.save(out)
    boxes(out)
    return pad['l'], pad['t'], pad['r'], pad['b']


def mark_style(W, H, bs, first, last=None, word=None):
    """percent box of a .mark band over the OCR lines first..last (substring match, top to bottom)"""
    rows = sorted(bs, key=lambda b: b[1]); a = find(rows, first)
    if not a: return None
    z = find([b for b in rows if b[1] >= a[1]], last) if last else a
    if not z: return None
    g = lambda b: glyph(b); ga, gz = g(a), g(z)
    cover = [b for b in rows if g(b)[1] >= ga[1] - 2 and g(b)[3] <= gz[3] + 2]
    gh = sorted(g(b)[3] - g(b)[1] for b in cover)[len(cover) // 2]
    above = [g(b)[3] for b in rows if g(b)[3] <= ga[1] + 1 and b not in cover]; below = [g(b)[1] for b in rows if g(b)[1] >= gz[3] - 1 and b not in cover]
    top = (max(above) + ga[1]) / 2 if above else max(0, ga[1] - gh); bot = (min(below) + gz[3]) / 2 if below else min(H, gz[3] + gh)
    if word:
        bx, by, bw, bh = a[:4]; i = a[4].find(word)
        if i < 0: return None
        cw = bw / max(1, len(a[4])); l = bx + i * cw - (0.9 if i == 0 else 0.4) * gh; r = bx + (i + len(word)) * cw + (0.9 if i + len(word) >= len(a[4]) else 0.4) * gh
    else:
        l = max(0, min(g(b)[0] for b in cover) - 0.9 * gh); r = min(W, max(g(b)[2] for b in cover) + 0.9 * gh)
    f = lambda v, d: round(100 * v / d, 1)
    return f'left:{f(l, W)}%;top:{f(top, H)}%;width:{f(r - l, W)}%;height:{f(bot - top, H)}%'


def card_html(bs, rect, source):
    x, y, w, h = rect
    inside = sorted([b for b in bs if b[0] >= x - 2 and b[1] >= y - 2 and b[0] + b[2] <= x + w + 2 and b[1] + b[3] <= y + h + 2], key=lambda b: (b[1], b[0]))
    rows = []
    for b in inside:   # one row per visual line (fragments whose centres share a line), left to right
        if rows and abs((rows[-1][0][1] + rows[-1][0][3] / 2) - (b[1] + b[3] / 2)) < min(rows[-1][0][3], b[3]) / 2: rows[-1].append(b)
        else: rows.append([b])
    text = '\n'.join('   '.join(str(f[4]) for f in sorted(r, key=lambda f: f[0])) for r in rows)
    return (f'<div class="textcard" data-at="REF"><div class="src">From {html.escape(source)}</div>'
            f'<pre data-fit="{max(1, len(rows))}">{html.escape(text)}</pre></div>')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['boxes', 'crop', 'check', 'card', 'cut', 'mark']); ap.add_argument('media')
    ap.add_argument('--times'); ap.add_argument('--aspect', default='16:9'); ap.add_argument('--focus'); ap.add_argument('--must')
    ap.add_argument('--at', type=float); ap.add_argument('--rect'); ap.add_argument('--source', default='the product'); ap.add_argument('--min-w', type=float, default=0.25)
    ap.add_argument('--out'); ap.add_argument('--air', type=float, default=1.5); ap.add_argument('--to'); ap.add_argument('--word')
    a = ap.parse_args(); m = a.media
    if a.at is not None and os.path.splitext(m)[1].lower() in VIDEO:
        m = frame_png(m, a.at, os.path.join(tempfile.mkdtemp(prefix='ts_'), 'f.png'))
    times = [float(x) for x in a.times.split(',')] if a.times else None
    W, H, bs = boxes(m, times, write=(m == a.media))
    if a.cmd == 'boxes':
        print(f'{len(bs)} text fragments in {W}x{H} -> {m}.text.json'); return
    if a.cmd == 'check':
        r = [int(v) for v in a.rect.split(',')]; c = cuts(bs, *r)
        print('\n'.join(f'CUT {b[:4]} "{b[4]}"' for b in c) or 'no text cut'); sys.exit(1 if c else 0)
    if a.cmd == 'cut':
        if not a.out or not a.rect: sys.exit('textsafe cut: --rect and --out are required')
        r = [int(v) for v in a.rect.split(',')]; p = cut_still(m, bs, r, a.out, a.air)
        if p is None: print('\n'.join(f'CUT {b[:4]} "{b[4]}"' for b in cuts(bs, *r))); sys.exit('textsafe cut: that rect cuts text (above); move an edge into a gap between lines')
        print(json.dumps({'out': a.out, 'pad_ltrb': p})); return
    if a.cmd == 'mark':
        st = mark_style(W, H, bs, a.must, a.to, a.word)
        if not st: sys.exit(f'textsafe mark: "{a.must}" / "{a.to}" not found by OCR')
        print(st); return
    if a.cmd == 'card':
        print(card_html(bs, [int(v) for v in a.rect.split(',')], a.source)); return
    num, den = [float(v) for v in a.aspect.replace('x', ':').split(':')]
    fo = tuple(float(v) * (W if i == 0 else H) if float(v) <= 1 else float(v) for i, v in enumerate(a.focus.split(','))) if a.focus else None
    mb = find(bs, a.must) if a.must else None
    if a.must and not mb: sys.exit(f'textsafe: "{a.must}" not found by OCR')
    r = safe_crop(W, H, bs, num / den, fo, mb[:4] if mb else None, a.min_w)
    if not r:
        print('NO text-safe crop of that aspect holds the target whole: use a taller/wider aspect, or a text card:')
        if mb: print(card_html(bs, (0, mb[1] - 4, W, mb[3] + 8), a.source))
        sys.exit(2)
    inside = [b for b in bs if b[0] >= r[0] and b[1] >= r[1] and b[0] + b[2] <= r[0] + r[2] and b[1] + b[3] <= r[1] + r[3]]
    th = sorted(b[3] for b in inside)[len(inside) // 2] if inside else 0
    print(json.dumps({'crop': r, 'median_text_px': th, 'fragments_inside': len(inside)}))


if __name__ == '__main__':
    main()
