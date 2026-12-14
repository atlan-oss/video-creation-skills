#!/usr/bin/env python3
"""Cut a free-running recording (or several) into one raw take on the narration clock, for assemble_live.py.

usage: edl_cut.py <edl.json>

For scenes whose real-world timing can't follow the narration (an AI tool that takes a minute, an install, a build):
record free-running with an event log, voice the narration to the events, then list here which source ranges fill the
narration clock. The output starts with the magenta sync frame assemble_live looks for, so narration t=0 is the first
segment's first frame, and nothing ever jumps: skipped time in a take plays as a visible fast-forward, and a move to another app is a declared
slide ("transition": "app-switch"). Anything else is refused (see plan()).

edl.json:
{
  "out": "raw/take1.mp4",
  "size": [2560, 1320],                 # output size (default: the first source's size); a web take's size when web and
                                        # terminal mix, so the page keeps its frame (a window card is centred, unscaled)
  "pad": "#15171c",                     # fill around a source that doesn't match the aspect
  "ff": 1.2,                            # seconds each skipped span plays as a fast-forward (taken from the segment before)
  "switch": 0.5,                        # slide length for a declared app switch
  "segments": [
    {"src": "bridge.mp4", "in": 14.5, "out": 20.1},
    {"src": "terminal.mp4", "in": 9.0, "out": 20.6, "crop": [282, 90, 1356, 900], "transition": "app-switch", "app": "Claude Code"},
    {"src": "terminal.mp4", "in": 162.5, "out": 170.5, "crop": [282, 90, 1356, 900]},      # 20.6-162.5 fast-forwards
    {"src": "deck.mp4", "in": 0, "out": 12, "speed": 1.33, "pad": "#0f172a", "transition": "app-switch", "app": "Browser"}
  ]
}
Segment times are source seconds; "speed" > 1 plays faster (only for silent, non-speech footage such as a slideshow);
"action": "\u2318V" on a segment marks a jump forward that IS a keystroke (a paste lands at once): no fast-forward, the key
shows as a chip, and the narration must say it ("paste it into Claude Code").
"chip" overrides the pill text (default "Fast-forward xN" on a skip, the app name on a switch). On a segment that simply
continues the previous one (same src, "in" == previous "out") a chip is a 1.6 s keystroke pill with no skip: use it for an
action that changes nothing on screen by itself ("\u2318C" after selecting text, "\u23ce Yes" on an approval).
Narration-anchored timing (a re-voice re-times the cut): "until": "<ref>" on a segment sets its speed so the NEXT segment
starts at that narration time (ref = line id, line@word, line$ = line end, optional +/-seconds, or a number; read from
timeline.json next to edl.json, or "timeline": "<path>"). A speed > 1 is printed as a warning (only silent footage may run fast).
Source times may be written "flash+12.3": 12.3 s of the source take's own narration clock (its magenta flash + 0.5 s), so
an EDL can cut a bridge out of the same web take as the scene before it (story-demo.md, "One take for scene + bridge").
A skipped span under 0.5 s is a hard join (no fast-forward); a fast-forward slower than x2 plays without a chip.
"logs" / "cast" ({"src/x.mp4": "<path stem or file>"}) point review.py at a source's take logs / terminal cast.
Readable speed (reviewers flagged footage that ran too fast to read, and a spotlight nobody could see properly):
  - a fast-forward faster than "ff_max" (default x4: text still readable while it streams) is shown as a JUMP instead: the
    frame before the skip held, then a cut to the frame after it held (a dissolve ghosts two text screens; "jump_transition" picks an xfade instead), with the chip "Jump: N s later";
  - a plain segment may not play faster than real time (an "until" that needs speed > 1 is refused) unless it is marked
    "silent": true (no text the narration reads, e.g. a slideshow). Slow it, cut it, or move the narration ref;
  - no segment may contain a source's magenta sync flash (it once leaked into a bridge for a second): refused.
The first segment must start on the frame the previous scene ended on (stitch.py checks the join).
Window cards (only TWO boxes on screen: the ground and the window): a source whose <take>.meta.json says "card": "window" (a terminal rendered by
term_replay.html with record_headless --fit-el .win) is the window itself. It is never scaled here: alone it IS the output
(leave "size" out), next to web takes it sits centred and unscaled on the web take's canvas. <out>.meta.json lists the
"cards" (narration-clock spans, kind page|window, rect in output px, capture scale) and assemble_live frames each span
as its own card on the ground; a switch between a page and a window is a hard cut at the slide's middle here and the
slide is made by assemble_live with the two finished cards (the whole card moves, never a window inside a page). Chips on
a window source are scaled to its capture (44 px type at 2x = 30 px on the frame). Intermediates are 4:4:4 (crf 12).
Prints the segment start times on the output (narration) clock, to check against timeline.json.
"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from ffrun import run as ffrun   # ffmpeg stall watchdog (ffrun.py)
import brand
from PIL import Image, ImageDraw, ImageFont

E = os.path.dirname(os.path.abspath(__file__))
BR = brand.load(None)   # the video's brand (main() reloads it for the EDL's video folder): chip colour and face


def brand_for(d):
    """The brand of the video an EDL / take folder belongs to: the nearest <dir>/engine/brand.json up to 3 levels, else resolve."""
    x = os.path.abspath(d)
    for _ in range(4):
        if os.path.isfile(os.path.join(x, 'engine', 'brand.json')): return brand.load(x)
        x = os.path.dirname(x)
    return brand.load(d)

SYMS = '/System/Library/Fonts/Apple Symbols.ttf'      # glyphs the brand font lacks (the paste chip's \u2318 rendered as nothing)

def chip_png(text, path, h=80, k=1.0):   # 44 px type on a 2560 px take = ~30 px in the framed 1080p page (2.8%: readable; 30 px read as 1.9%)
    h = round(h * k)                  # k: the source's capture scale / 2 (a 1.375x window card: 0.69, the same 30 px on the frame)
    f = ImageFont.truetype(brand.font_path(BR, 'body'), round(44 * k))
    try: f.set_variation_by_name('SemiBold')
    except Exception: pass
    fs = ImageFont.truetype(SYMS, round(46 * k)) if os.path.exists(SYMS) else f
    runs = []                                         # (text, font) runs: symbols (U+2000 and up) from the fallback
    for ch in text:
        fo = fs if ord(ch) >= 0x2000 else f
        if runs and runs[-1][1] is fo: runs[-1][0] += ch
        else: runs.append([ch, fo])
    w = int(sum(fo.getlength(t) for t, fo in runs)) + round(80 * k)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), h // 2, fill=brand.rgb(BR, 'frame') + (235,)); x = round(40 * k)
    for t, fo in runs:
        d.text((x, round((13 if fo is f else 12) * k)), t, font=fo, fill=(255, 255, 255, 255)); x += fo.getlength(t)
    im.save(path); return w

def nref_fn(tl):
    """narration ref -> seconds on timeline tl (line id, line@word, line$, optional +/-offset, or a number)"""
    import re
    def nref(r):
        if isinstance(r, (int, float)): return float(r)
        off = 0.0; m = re.match(r'^(.*?)([+-]\d+(?:\.\d+)?)$', r)
        if m and not re.match(r'^-?\d+(\.\d+)?$', r): r, off = m.group(1), float(m.group(2))
        lid, _, w = r.partition('@'); end = lid.endswith('$'); lid = lid.rstrip('$')
        l = next(x for x in tl['lines'] if x['id'] == lid)
        if end: return l['start'] + l['dur'] + off
        if not w: return l['start'] + off
        nn = lambda q: re.sub(r'[^a-z0-9]', '', q.lower())
        return next(x['s'] for x in l['words'] if nn(x['w']).startswith(nn(w))) + off
    return nref

_FLASH = {}
def resolve(c, D=None):
    """flash-relative source times and narration-anchored speeds -> plain numbers (a copy of the EDL)"""
    c = json.loads(json.dumps(c)); D = D or '.'
    for s in c['segments']:
        for k in ('in', 'out'):
            v = s[k]
            if isinstance(v, str) and v.startswith('flash'):
                src = os.path.join(D, s['src'])
                if src not in _FLASH:
                    sys.path.insert(0, E); from review import flash_time
                    fl = flash_time(src)
                    if fl is None: sys.exit(f"edl: {s['src']} has no magenta flash, so '{v}' can't be resolved")
                    _FLASH[src] = fl + 0.5
                s[k] = round(_FLASH[src] + float(v[5:] or 0), 3)
    if any('until' in s for s in c['segments']):
        tp = os.path.join(D, c.get('timeline', 'timeline.json')); nref = nref_fn(json.load(open(tp)))
        t = 0.0; SW = float(c.get('switch', 0.5))
        for i, s in enumerate(c['segments']):
            if i and s.get('transition') == 'app-switch': t -= SW
            L = float(s['out']) - float(s['in'])
            if s.get('until') is not None:
                u = nref(s['until'])
                if u - t <= 0.05: sys.exit(f"edl: segment {i} until {s['until']} ({u:.2f}s) is not after its start ({t:.2f}s)")
                s['speed'] = round(L / (u - t), 4); t = u
                if s['speed'] > 1.03: print(f"  WARN segment {i} ({s['src']} {s['in']}-{s['out']}) plays at x{s['speed']:.2f}: only silent footage may run fast")
            else: t += L / float(s.get('speed', 1.0))
    return c

def chip_spot(src, s, crop, fit, W, H, cw, ch, D, i):
    """where a chip goes: the first of top-centre, top-right, top-left, the title-bar corners, bottom-right, bottom-left, bottom-centre whose box
    touches no OCR'd text on the segment's first and last frames (a top-centre chip once sat on the answer it labels)"""
    ocr = os.path.expanduser('~/.cache/video-creation-skills/ocr_find'); boxes = []
    if os.path.exists(ocr):
        for j, t in enumerate((float(s['in']), max(float(s['in']), float(s['out']) - 0.05))):
            p = os.path.join(D, f'.chipframe{i}_{j}.png')
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', src, '-frames:v', '1', '-vf', f'{crop}{fit}', p])
            try: boxes += [l['box'] for l in json.loads(subprocess.run([ocr, p, '--all'], capture_output=True, text=True).stdout or '{}').get('lines', [])]
            except Exception: pass
            try: os.remove(p)
            except OSError: pass
    m = int(W * 0.03); cands = [((W - cw) // 2, int(H * 0.07)), (W - cw - m, int(H * 0.07)), (m, int(H * 0.07)),
                                (W - cw - m, int(H * 0.02)), (m + int(W * 0.06), int(H * 0.02)),   # over a window's title bar
                                (W - cw - m, H - ch - int(H * 0.07)), (m, H - ch - int(H * 0.07)), ((W - cw) // 2, H - ch - int(H * 0.07))]
    # OCR line boxes stop short of trailing punctuation and quotes ("claude-code")): widen each by a glyph on both sides;
    # the chip keeps half its own height of air from any line (a 14 px gap read as the chip touching a line end)
    boxes = [[b[0] - 0.7 * b[3], b[1] - 0.1 * b[3], b[2] + 1.4 * b[3], 1.2 * b[3]] for b in boxes]
    # air: half the chip's height first; a dense screen (a full terminal on both held frames of a jump) relaxes it to 14,
    # then 6 px before giving up: a chip close to a line beats a chip on top of one ("Jump: 5 s later" once sat on
    # the answer's first line because no position kept 40 px of air)
    for g in (max(14, ch // 2), 14, 6):
        clear = lambda x, y: not any(not (x + cw + g <= b[0] or b[0] + b[2] <= x - g or y + ch + g <= b[1] or b[1] + b[3] <= y - g) for b in boxes)
        if boxes:
            # inside the text column (so the chip never straddles a window border into the padding): right, centre, left of
            # the column, scanning rows from the top (the title bar first); the fixed corners when the column has no free row
            tx0 = max(m, int(min(b[0] for b in boxes))); tx1 = min(W - m, int(max(b[0] + b[2] for b in boxes)))
            ty0 = max(4, int(min(b[1] for b in boxes)) - ch); ty1 = min(H - ch - int(H * 0.02), int(max(b[1] + b[3] for b in boxes)))
            if tx1 - tx0 >= cw:
                for y in range(ty0, ty1 + 1, max(8, ch // 4)):
                    for x in (tx1 - cw, (tx0 + tx1 - cw) // 2, tx0):
                        if clear(x, y): return x, y
        for x, y in cands + [(W - cw - m, 4), (m, 4)]:
            if clear(x, y): return x, y
    print(f"  WARN chip '{s.get('chip')}' on segment {i}: every position covers text; placed top-centre")
    return cands[0]

def magenta_spans(src):
    """[(t0, t1)] source seconds that show the magenta sync flash (> 50% of the picture), from a 30 fps 32x16 scan"""
    raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', src, '-vf', 'fps=30,scale=32:16', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True).stdout
    n = 32 * 16 * 3; out = []
    for i in range(len(raw) // n):
        px = raw[i * n:(i + 1) * n]; k = sum(1 for j in range(0, n, 3) if px[j] > 200 and px[j + 2] > 200 and px[j + 1] < 90) / (n // 3)
        if k > 0.5:
            t = i / 30
            if out and t - out[-1][1] < 0.1: out[-1][1] = t + 1 / 30
            else: out.append([t, t + 1 / 30])
    return out

def plan(c, D=None):
    """Continuity: no unexplained screen change, ever (an abrupt screen change can never happen).
    - Same source, later in time: the skipped span is played as a visible fast-forward ("ff" seconds, default 1.2, taken
      from the previous segment's tail so later starts keep their narration-clock times), chip "Fast-forward xN".
    - Same source, contiguous: a hard join (invisible, the picture is continuous).
    - Different source: only with "transition": "app-switch" on the incoming segment (slide + chip naming "app").
    - Anything else (going back in time, a source change with no declared switch) is refused."""
    segs = [dict(s) for s in resolve(c, D)['segments']]; out = []
    mg = {}
    for i, s in enumerate(segs):                       # no sync flash inside the cut, ever (a purple second leaked once)
        src = os.path.join(D or '.', s['src'])
        if src not in mg: mg[src] = magenta_spans(src) if os.path.exists(src) else []
        for a, b in mg[src]:
            if float(s['in']) < b + 0.1 and float(s['out']) > a - 0.05:
                sys.exit(f"edl: segment {i} ({s['src']} {s['in']}-{s['out']}) contains that take's magenta sync flash ({a:.2f}-{b:.2f}s); "
                         f"start it at flash+0 or later")
        if float(s.get('speed', 1.0)) > 1.03 and not s.get('silent') and not s.get('_ff'):   # <= 3% is imperceptible
            sys.exit(f"edl: segment {i} ({s['src']} {s['in']}-{s['out']}) would play at x{float(s['speed']):.2f}: faster than real time "
                     f"reads as a glitch over text. Give it more narration time (move its 'until'), cut its out earlier, or mark it \"silent\": true")
    for i, s in enumerate(segs):
        s['join'] = 'start' if i == 0 else 'cut'
        if i:
            p = out[-1]
            if s['src'] == p['src']:
                gap = float(s['in']) - float(p['out'])
                if gap < -0.05: sys.exit(f"edl: segment {i} goes back in time in {s['src']} ({s['in']} < {p['out']}); re-cut")
                if gap > 0.05 and s.get('action'):     # an instant change caused by a keystroke the viewer is told about
                    s['join'] = 'cont'; s.setdefault('chip', s['action']); out.append(s); continue   # (paste: "\u2318V")
                if 0.05 < gap < 0.5:                   # a tiny skip: a hard join reads as continuous (a "Fast-forward x0" chip read as a bug)
                    print(f"  note segment {i}: {gap:.2f}s skipped in {s['src']} as a hard join (no fast-forward under 0.5 s)")
                    s['join'] = 'cont'; out.append(s); continue
                if gap > 0.05:
                    F = float(s.get('ff', c.get('ff', 1.2))); psp = float(p.get('speed', 1.0)); plen = float(p['out']) - float(p['in'])
                    if psp < 0.95 and plen / psp - F >= 0.5 and plen / (plen / psp - F) <= 1.0:
                        # a held (slowed) segment lends NARRATION time, not source: its picture keeps every frame and plays a
                        # little less slowly (a 0.3 s approval hold could never precede a skip)
                        p['speed'] = round(plen / (plen / psp - F), 4)
                    else:
                        cut = min(F * psp, plen - 0.5)
                        if cut <= 0: sys.exit(f"edl: segment {i - 1} ({plen:.2f}s of source at x{psp:.2f}) can't give {F}s to the fast-forward "
                                              f"before segment {i}: it needs >= 0.5 s + ff x speed of source, or a slower speed (more narration time)")
                        F = cut / psp; p['out'] = round(float(p['out']) - cut, 3)
                    span = float(s['in']) - float(p['out']); x = span / F
                    jump = x > float(s.get('ff_max', c.get('ff_max', 4.0)))
                    out.append({'src': s['src'], 'in': p['out'], 'out': s['in'], 'speed': x, 'crop': s.get('crop', p.get('crop')),
                                'pad': s.get('pad', p.get('pad')),
                                'chip': s.get('chip') or (f"Jump: {span:.0f} s later" if jump else (f"Fast-forward \u00d7{x:.0f}" if x >= 2 else None)),
                                'chip_all': True, 'join': 'cont', '_ff': True, '_jump': jump, '_F': F})   # '_ff': "ff" is the user's length key
                s['join'] = 'cont'
            elif s.get('transition') == 'app-switch':
                s['join'] = 'switch'
            else:
                sys.exit(f"edl: segment {i} changes source ({p['src']} -> {s['src']}) with no declared app switch. Add "
                         f'"transition": "app-switch", "app": "<name>" so the viewer sees the move, or continue the same take')
        out.append(s)
    return out

def main():
    global BR
    p = os.path.abspath(sys.argv[1]); D = os.path.dirname(p); c = json.load(open(p)); BR = brand_for(D)
    PAD = c.get('pad', '#15171c'); SW = float(c.get('switch', 0.5))
    segs = plan(c, D); ins, vf = [], []
    def info(src):                                    # (w, h, capture scale, kind) of a source take, from its meta.json
        m = os.path.splitext(os.path.realpath(src))[0] + '.meta.json'; m = json.load(open(m)) if os.path.exists(m) else {}
        w, h = [int(x) for x in subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                                                         '-of', 'csv=p=0', src]).decode().strip().split(',')[:2]]
        return w, h, float(m.get('scale') or (w / float(m['w']) if m.get('w') else 2)), m.get('card', 'page')
    SRC = {s['src']: info(os.path.join(D, s['src'])) for s in segs}
    W, H = c.get('size') or SRC[segs[0]['src']][:2]
    for k_, (sw_, sh_, _, kd_) in SRC.items():
        if kd_ == 'window' and (sw_ > W or sh_ > H): sys.exit(f"edl: window card {k_} ({sw_}x{sh_}) is larger than the output {W}x{H}: a window is never scaled here; raise \"size\"")
    if any(v[3] == 'window' for v in SRC.values()) and any(v[3] != 'window' for v in SRC.values()) and not c.get('size'):
        sys.exit('edl: web and window-card sources mix: set "size" to the web take\'s size (its canvas)')
    def rect(src):                                    # where a source sits on the output canvas
        sw_, sh_, sc_, kd_ = SRC[src]
        return [(W - sw_) // 2, (H - sh_) // 2, sw_, sh_] if kd_ == 'window' else [0, 0, W, H]
    # the sync flash is 0.25 s of magenta, then 0.25 s of the first frame held: narration t=0 stays at flash + 0.5 s
    # (assemble_live's trim) and a frame-rounding at the trim can never show magenta (reviewers saw a purple screen for a second)
    vf.append(f"color=c=#FF00FF:s={W}x{H}:r=30:d=0.25,format=yuv444p,settb=AVTB[flash]")
    k = 0; lens = []
    for i, s in enumerate(segs):
        src = os.path.join(D, s['src']); ins += ['-i', src]; sp = float(s.get('speed', 1.0))
        L = (float(s['out']) - float(s['in'])) / sp; lens.append(L)
        crop = f"crop={s['crop'][2]}:{s['crop'][3]}:{s['crop'][0]}:{s['crop'][1]}," if s.get('crop') else ''
        if SRC[s['src']][3] == 'window':               # a window card: never resampled, centred on the canvas when smaller
            fit = (f"pad={W}:{H}:{rect(s['src'])[0]}:{rect(s['src'])[1]}:color={s.get('pad') or PAD}," if SRC[s['src']][:2] != (W, H) else '') + "format=yuv444p,settb=AVTB"
        else:
            fit = f"scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color={s.get('pad') or PAD},format=yuv444p,settb=AVTB"
        if s.get('_jump'):                              # a skip too fast to read: held still, dissolve, held still
            a_, b_ = float(s['in']), float(s['out']); h1 = max(0.2, (L - 0.3) / 2)
            ins += ['-i', src]
            vf.append(f"[{k}:v]trim=start={a_:.3f}:duration=0.04,setpts=PTS-STARTPTS,fps=30,{crop}{fit},tpad=stop_mode=clone:stop_duration={L:.3f},trim=duration={h1 + 0.3:.3f}[ja{i}]")
            vf.append(f"[{k + 1}:v]trim=start={max(0, b_ - 0.04):.3f}:duration=0.04,setpts=PTS-STARTPTS,fps=30,{crop}{fit},tpad=stop_mode=clone:stop_duration={L:.3f},trim=duration={L - h1:.3f}[jb{i}]")
            # a cut between the two held screens, under the "Jump: N s later" chip: a dissolve between two text screens ghosts
            # them into doubled text and a slide shows two half windows (critics flagged both); "jump_transition": "slideup"
            jt = c.get('jump_transition', 'cut')
            if jt == 'cut': vf.append(f"[ja{i}]trim=duration={h1 + 0.15:.3f}[jc{i}];[jb{i}]trim=start=0.15,setpts=PTS-STARTPTS[jd{i}];[jc{i}][jd{i}]concat=n=2:v=1:a=0,settb=AVTB[s{i}]")
            else: vf.append(f"[ja{i}][jb{i}]xfade=transition={jt}:duration=0.3:offset={h1:.3f},settb=AVTB[s{i}]")
            k += 2
        else:
            vf.append(f"[{k}:v]trim=start={s['in']}:end={s['out']},setpts=(PTS-STARTPTS)/{sp},fps=30,{crop}{fit}[s{i}]")
            k += 1
        chip = s.get('chip') or (s.get('app') if s['join'] == 'switch' else None)
        if chip:
            ck = SRC[s['src']][2] / 2 if SRC[s['src']][3] == 'window' else 1.0
            cp = os.path.join(D, f'.chip{i}.png'); cw = chip_png(chip, cp, k=ck); ins += ['-i', cp]
            until = L if s.get('chip_all') else 1.6
            cx_, cy_ = chip_spot(src, s, crop, fit, W, H, cw, round(80 * ck), D, i)
            vf.append(f"[s{i}][{k}:v]overlay={cx_}:{cy_}:enable='lt(t,{until:.3f})'[s{i}c]"); k += 1
            lab = f"s{i}c"
        else:
            lab = f"s{i}"
        vf.append(f"[{lab}]" + ("tpad=start_duration=0.25:start_mode=clone," if i == 0 else "") + f"null[q{i}]")
    cur = '[q0]'; t = lens[0]; starts = [0.0]; bounds = [0.0]   # bounds: where each segment's own picture starts
    for i in range(1, len(lens)):
        if segs[i]['join'] == 'switch' and SRC[segs[i]['src']][3] != SRC[segs[i - 1]['src']][3]:
            # page <-> window card: a hard cut at the slide's middle; assemble_live slides the two finished cards (meta "cards")
            # (the chain carries segment 0's 0.25 s held first frame, so the stream's clock is narration + 0.25)
            off = t - SW; vf.append(f"{cur}trim=duration={off + SW / 2 + 0.25:.3f}[xa{i}];[q{i}]trim=start={SW / 2:.3f},setpts=PTS-STARTPTS[xb{i}];"
                                    f"[xa{i}][xb{i}]concat=n=2:v=1:a=0[x{i}]"); starts.append(off); bounds.append(off + SW / 2); t = off + lens[i]
        elif segs[i]['join'] == 'switch':               # a declared move to another app: slide, never a dissolve
            off = t - SW; vf.append(f"{cur}[q{i}]xfade=transition=slideleft:duration={SW}:offset={off:.3f}[x{i}]"); starts.append(off); bounds.append(off); t = off + lens[i]
        else:                                           # same take: continuous picture, a plain join is invisible
            vf.append(f"{cur}[q{i}]concat=n=2:v=1:a=0[x{i}]"); starts.append(t); bounds.append(t); t += lens[i]
        cur = f'[x{i}]'
    vf.append(f"[flash]{cur}concat=n=2:v=1:a=0[v]")
    out = os.path.join(D, c['out']); os.makedirs(os.path.dirname(out), exist_ok=True)
    r = ffrun(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error'] + ins + ['-filter_complex', ';'.join(vf), '-map', '[v]', '-c:v', 'libx264',
                        '-crf', '12', '-preset', 'fast', '-pix_fmt', 'yuv444p', out], capture_output=True, text=True)
    if r.returncode: print(r.stderr[-2500:]); sys.exit(1)
    print(f"wrote {out}: {t:.2f}s after the flash")
    # the canvas's capture scale: the web takes' when they define it, else the window's (a terminal-only cut)
    pages = [v for v in SRC.values() if v[3] != 'window']; csc = pages[0][2] if pages else SRC[segs[0]['src']][2]
    meta = {'w': round(W / csc), 'h': round(H / csc), 'scale': csc, 'edl': os.path.basename(p)}
    if any(v[3] == 'window' for v in SRC.values()):   # narration-clock spans per card (consecutive equal cards merged)
        cards = []
        for i, s in enumerate(segs):
            cd = {'t0': round(bounds[i], 3), 'kind': SRC[s['src']][3], 'rect': rect(s['src']), 'scale': SRC[s['src']][2]}
            if cards and all(cards[-1][k_] == cd[k_] for k_ in ('kind', 'rect', 'scale')): continue
            if cards: cards[-1]['t1'] = cd['t0']
            cards.append(cd)
        cards[-1]['t1'] = round(t, 3); meta['cards'] = cards; meta['switch'] = SW
        if len(cards) == 1 and cards[0]['kind'] == 'window': meta['card'] = 'window'
        print('  cards: ' + ', '.join(f"{x['kind']} {x['t0']:.2f}-{x['t1']:.2f}s" for x in cards))
    json.dump(meta, open(os.path.splitext(out)[0] + '.meta.json', 'w'))
    for i, (st, s) in enumerate(zip(starts, segs)):
        kind = {'start': '', 'cont': ' (continuous)', 'switch': f" (app switch -> {s.get('app', s['src'])})", 'cut': ''}[s['join']]
        print(f"  seg {i}: narration t={st:6.2f}  {s['src']} {s['in']}-{s['out']}" + (f" x{float(s['speed']):.1f} fast-forward" if s.get('_ff') else '') + kind)
    # assemble_live trims at flash + 0.5 s; the flash is 0.5 s long, so narration t=0 = first segment frame

if __name__ == '__main__':
    main()
