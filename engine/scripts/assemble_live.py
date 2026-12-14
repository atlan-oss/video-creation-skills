#!/usr/bin/env python3
"""Live product-demo assembly: a screen-recorded take + narration -> a framed, captioned MP4 (16:9 1920x1080 by default;
the brief's aspect and fps, or live.json "format" / "fps", give 9x16, 1x1 or 4x5 and another frame rate).

usage: assemble_live.py <videoDir> [config.json]      (reads <videoDir>/live.json unless another config is named)

The take was driven by an in-page choreography (choreo_lib.js) on the narration's clock and starts with a magenta
flash at narration t = -0.5 s. That flash anchors the trim, so screen and voice share one clock with no manual sync.

live.json:
{
  "raw": "raw/take.mov",                 # the capture (screencapture -v -R...), any size; aspect is kept
  "out": "out/<name>.mp4",
  "bg": "#RRGGBB",                        # frame colour; default: the brand kit's frame (brand.json colors.frame, else
                                          #   the primary darkened 12%), read from <videoDir>/engine/brand.json
  "margin": 80,                           # equal top and side margin in px (brand 16:9 safe zone); captions in the band below
  "intro": {                              # optional narrated opening card (its own beats.json + clips, voiced first)
    "dir": "intro", "kicker": "SETUP · FIRST RUN", "title": "Connect your *calendar*",
    "subtitle": ["line one", "line two"], "hold": 0.6,
    "design": "ink"                       # cards.py intro design (gradient|ink|paper|question|sting); default: the brief's
  },                                      #   variant.intro (cold -> ink), else gradient. Brand logo on every intro.
  "outro": {                              # optional closing card; the line named in "at" is spoken over it
    "at": "t7_1", "lines": [["Set up once, ", "synced everywhere."]], "foot": "calendar sync · Example app", "hold": 1.8,
    "design": "wordmark"                  # cards.py outro design (ink|light|pill|wordmark); default: the brief's variant.outro
  },                                      #   (loop -> wordmark), else ink. Wordmark on every outro. "cta" overrides the text (default: brief cta, else the brand kit's cta).
  "sections": [{"at": "t4_0", "n": 2, "title": "Now, *review*", "hold": 2.2}],   # optional chapter cards (cards.py),
                                          #   over the page from 0.4 s before the line; captions stay on top
  "brief": "../slides/brief.json",        # optional: the brief to read (default: ./brief.json, ../brief.json, ../slides/brief.json)
  "format": "16x9", "fps": 30,            # optional: override the brief's aspect / fps
  "caption_size": 38,                     # px, the brand body face (brand.font_path(b, 'body'))
  "crossfade": 0.6,
  "zooms": [[t, cx, cy, z], ...],         # narration-clock keyframes; cx, cy in capture points (viewport CSS px);
                                          # z = 1 is the full page. Smoothstep between keyframes, zoom to guide the eye.
  "cursor": "post",                       # desktop takes (deskdrive.swift): draw the demo cursor from <take>.shots.json
                                          # (default: the cursor is already baked into the take, as in web demos)
  "redact": "post"                        # desktop takes: blur the boxes in <take>.redact.json
}
Sync: a web take starts with a magenta flash at narration t = -0.5 s. A desktop take has no flash (window capture does not
see overlay windows); deskdrive writes <take>.sync.json with t0_in_video from the same host clock as the frames.
Captions: one image per narration line (this ffmpeg build has no libass/drawtext), clamped so two lines never overlap.
Cards: intro, outro and section cards come from cards.py (the stage's own markup: seeded design, logo on the intro,
wordmark on the outro, shrink-to-fit, any format), rendered as short animated MP4s and read in-graph with movie=.
Window cards ("only TWO boxes": the ground and the window): a terminal take rendered edge to edge
(term_replay.html, record_headless --fit-el .win; its meta says "card": "window", or edl_cut's meta lists "cards") is the
window itself. It gets the app screens' rounded corners and shadow directly on the ground, at the app screens' scale
(PW / 1280 frame px per CSS px, "card_ref"), centred in the page box; captions keep the page box's band. No dark page panel
sits between the ground and the window. A cut that switches page <-> window slides the two finished cards (slideleft).
The capture is scaled once (lanczos), or not at all when it already has the slot's pixels (a --scale 1.375 window), and
an identity camera (every key z = 1) adds no resampling pass.
Handoffs: out/first_frame.png and out/last_frame.png are the framed page at narration t=0 and at the end of the take,
with NO captions (and no cards): the frame a slides-then-demo handoff zooms into (demo_first.png) and stitch.py joins on.
Audio: the explainer mixer's clip chain (10 ms in, stray-tail trim), then -16 LUFS: one linear gain plus a true-peak limiter
when the peaks need it ("limiter": "auto" default | true | false = old peak-capped gain; audio_level.py).
Voice: timeline.json "clips" (ElevenLabs or Kokoro via voice.py); older Kokoro timelines fall back to clips_kokoro/<line>.wav.
"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from ffrun import run as ffrun   # stall watchdog (ffrun.py)
import cards; from cards import render_card                                                   # intro / outro / section cards
import brand                                                                                  # the video's brand kit (engine/brand.json)
from PIL import Image, ImageDraw, ImageFont, ImageFilter

D = os.path.abspath(sys.argv[1]); cfg = json.load(open(os.path.join(D, sys.argv[2] if len(sys.argv) > 2 else 'live.json')))   # optional: another config (a desktop take of the same tour)
E = os.path.dirname(os.path.abspath(__file__))
def _brand_dir(d):                                    # the video folder whose engine/brand.json applies: D, or a parent (demo/ of a project)
    x = d
    for _ in range(3):
        if os.path.isfile(os.path.join(x, 'engine', 'brand.json')): return x
        x = os.path.dirname(x)
    return d
VD = _brand_dir(D); BR = brand.load(VD); cards.use_brand(VD)
RAW = os.path.join(D, cfg['raw']); OUTF = os.path.join(D, cfg['out']); OUT = os.path.dirname(OUTF)
os.makedirs(os.path.join(OUT, 'caps'), exist_ok=True)
def _brief():                                         # the video's brief.json (format, fps, card designs)
    for c in ([cfg['brief']] if cfg.get('brief') else []) + ['brief.json', '../brief.json', '../slides/brief.json']:
        p_ = os.path.join(D, c)
        if os.path.exists(p_): return json.load(open(p_))
    return {}
BRIEF = _brief(); VAR = BRIEF.get('variant', {})
FMT = cfg.get('format') or BRIEF.get('aspect') or '16x9'
FPS = int(cfg.get('fps') or BRIEF.get('fps') or 30)
def _still(rel, dur):                                 # a PNG in OUT looped in-graph for dur s at FPS (movie= source, no demuxer)
    assert __import__('re').fullmatch(r'[\w./-]+', rel), rel   # paths relative to OUT: nothing to escape
    return f"movie={rel},loop=loop=-1:size=1:start=0,settb=1/{FPS},setpts=N,fps={FPS},trim=duration={dur:.3f}"
def _clip(rel, dur):                                  # a card MP4 in OUT, held on its last frame to dur s (movie= source)
    assert __import__('re').fullmatch(r'[\w./-]+', rel), rel
    return f"movie={rel},fps={FPS},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={dur + 1:.3f},trim=duration={dur:.3f},setpts=PTS-STARTPTS"
tl = json.load(open(os.path.join(D, 'timeline.json'))); TOTAL = tl['total']
def clips_of(t, d):                                   # Kokoro timelines before timeline.py wrote "clips": one wav per line
    return t.get('clips') or [{'file': os.path.join(d, 'clips_kokoro', l['id'] + '.wav'), 'start': l['start'], 'tempo': l.get('tempo', 1.0)} for l in t['lines']]
W, H = {'16x9': (1920, 1080), '9x16': (1080, 1920), '1x1': (1080, 1080), '4x5': (1080, 1350)}[FMT]
hexrgb = lambda h: tuple(int(h.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4))
FRAME = cfg.get('bg') or brand.color(BR, 'frame')   # the live-demo backdrop: the brand kit's frame colour unless live.json sets "bg"
GROUND = cfg.get('card_ground', FRAME)   # cards inherit the frame's ground (a black card after a coloured video reads as another video)
BG = hexrgb(FRAME); M = int(cfg.get('margin', 80)); XF = float(cfg.get('crossfade', 0.6))
CW, CH = [int(x) for x in subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                                  'stream=width,height', '-of', 'csv=p=0', RAW]).decode().strip().split(',')]
FCW, FCH = CW, CH
# capture px per viewport point: the take's own record (<take>.meta.json from record_headless: w, scale; or deskdrive's
# sync.json "scale"; or live.json "scale"). The old guess `2 if CW > 1600 else 1` put every manual zoom, spotlight and
# auto-camera frame 1/3 off on a --scale 3 take.
_META = next((json.load(open(f_)) for f_ in (os.path.splitext(RAW)[0] + '.meta.json',) if os.path.exists(f_)), {})
_SYNCJ = json.load(open(os.path.splitext(RAW)[0] + '.sync.json')) if os.path.exists(os.path.splitext(RAW)[0] + '.sync.json') else {}
if cfg.get('scale'): SC = float(cfg['scale'])
elif _META.get('w'): SC = CW / float(_META['w'])
elif _SYNCJ.get('scale'): SC = float(_SYNCJ['scale'])
else: SC = 2 if CW > 1600 else 1; print(f'capture scale: no <take>.meta.json; assuming {SC}x (set live.json "scale" if wrong)')
SC = round(SC, 4)
# "crop": [x, y, w, h] in window points keeps only part of a desktop window (a 1280x777 window is too tall for equal
# margins plus a caption band; cropping to 1280x660 matches the web demos' viewport). Shots are shifted to match.
CROP = cfg.get('crop'); CX0, CY0 = (CROP[0], CROP[1]) if CROP else (0, 0)
if CROP: CW, CH = int(CROP[2] * SC), int(CROP[3] * SC)
# window cards: the capture is the window (record_headless --fit-el), or edl_cut's meta lists the cards of a mixed cut
CARDS = _META.get('cards') or ([{'t0': 0.0, 't1': 1e9, 'kind': 'window', 'rect': [0, 0, FCW, FCH], 'scale': SC}] if _META.get('card') == 'window' else None)
WINC = bool(CARDS) and any(c_['kind'] == 'window' for c_ in CARDS)
REFW, REFH = [float(v) for v in cfg.get('card_ref', [1280, 660])]   # the house app viewport: the page box a window sits in
if WINC:
    assert not CROP and cfg.get('cursor') != 'post' and cfg.get('redact') != 'post', 'window cards take no crop / post cursor / redaction'
    _pg = [c_ for c_ in CARDS if c_['kind'] != 'window']
    AW, AH = (_pg[0]['rect'][2], _pg[0]['rect'][3]) if _pg else (REFW, REFH)
else: AW, AH = CW, CH
PW = W - 2 * M; PH = round(PW * AH / AW / 2) * 2; PX, PY = M, M
if FMT != '16x9':                                     # vertical / square: the page sits in the format's safe box, captions
    SB = {'9x16': (285, 1520), '1x1': (60, 1020), '4x5': (80, 1270)}[FMT]   # under it (crop the take to a tall region with "crop")
    CB = 150 if FMT == '9x16' else 120                # caption band height
    if PH > SB[1] - SB[0] - CB: PH = round((SB[1] - SB[0] - CB) / 2) * 2; PW = round(PH * AW / AH / 2) * 2
    PX = (W - PW) // 2; PY = SB[0] + (SB[1] - SB[0] - CB - PH) // 2
CAPY = PY + PH + 6; CAPH = (H - CAPY) if FMT == '16x9' else (CB - 6)
assert CAPH >= 70, f'caption band too small ({CAPH}px): raise the margin or use a taller capture'
def win_slot(c_):   # a window card on the ground: the app screens' scale (PW / REFW frame px per CSS px), centred in the page box
    x, y, w, h = c_['rect']; k = min((PW / REFW) / float(c_['scale']), PW / w, PH / h)
    ww, wh = round(w * k / 2) * 2, round(h * k / 2) * 2
    return [PX + (PW - ww) // 2, PY + (PH - wh) // 2, ww, wh]
# frame px per raw px (label pills, chips): the window slot's when the whole take is one window, else the page's
R2O = (win_slot(CARDS[0])[2] / CARDS[0]['rect'][2]) if WINC and all(c_['kind'] == 'window' for c_ in CARDS) else PW / CW
if WINC: print('cards: ' + ', '.join(f"{c_['kind']} {c_['t0']:.1f}-{min(c_['t1'], TOTAL):.1f}s" + (f" at {win_slot(c_)}" if c_['kind'] == 'window' else '') for c_ in CARDS))

def sf(size, weight='Regular', face='body'):           # the brand kit's faces (display | body | mono; bundled OFL fallbacks)
    try: f = ImageFont.truetype(brand.font_path(BR, face), size)
    except OSError: f = ImageFont.truetype('/System/Library/Fonts/SFNS.ttf', size)
    try: f.set_variation_by_name(weight)
    except Exception: pass
    return f
def spaced(dr, xy, text, font, fill, track):              # letter-spaced text (kicker, footer), centred on x
    w = sum(font.getlength(c) for c in text) + track * (len(text) - 1); x = xy[0] - w / 2
    for c in text: dr.text((x, xy[1]), c, font=font, fill=fill); x += font.getlength(c) + track
def centred(dr, y, text, font, fill):
    dr.text(((W - font.getlength(text)) / 2, y), text, font=font, fill=fill)
def gradient(c0=None, c1=None, reach=1.4):          # brand hero gradient, 135deg, primary -> secondary
    import numpy as np
    c0 = c0 or brand.rgb(BR, 'primary'); c1 = c1 or brand.rgb(BR, 'secondary')
    yy, xx = np.mgrid[0:H, 0:W]; u = np.clip((xx / W + yy / H) / (2 * reach), 0, 1)[..., None]
    return Image.fromarray((np.array(c0) * (1 - u) + np.array(c1) * u).astype('uint8'), 'RGB')

# 1. sync: deskdrive's clock file (desktop takes), else the first mostly-magenta frame is narration t = -0.5 s
SYNCF = os.path.splitext(RAW)[0] + '.sync.json'; SYNC = json.load(open(SYNCF)) if os.path.exists(SYNCF) else None
raw = b'' if SYNC else subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', RAW, '-vf', 'fps=60,scale=32:16', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                     capture_output=True).stdout
fsz = 32 * 16 * 3; flash = None
for i in range(len(raw) // fsz):
    px = raw[i * fsz:(i + 1) * fsz]; n = len(px) // 3
    if sum(px[0::3]) / n > 200 and sum(px[2::3]) / n > 200 and sum(px[1::3]) / n < 80: flash = i / 60; break
if SYNC:
    start = float(SYNC['t0_in_video']); print(f'clock sync ({os.path.basename(SYNCF)}): narration t=0 at {start:.3f}s')
else:
    assert flash is not None, 'sync flash not found: the capture must start before the choreography'
    start = flash + 0.5; print(f'flash at {flash:.3f}s -> narration t=0 at {start:.3f}s')
    # no magenta may reach the picture (reviewers once saw a purple screen for a second): the flash itself ends
    # 0.35 s before narration t=0, but an EDL segment cut from inside ANOTHER source's flash brings a second one along
    _mg = [i / 60 for i in range(len(raw) // fsz) if i / 60 >= start - 0.1 and (lambda px: sum(px[0::3]) / (len(px) // 3) > 200 and sum(px[2::3]) / (len(px) // 3) > 200 and sum(px[1::3]) / (len(px) // 3) < 80)(raw[i * fsz:(i + 1) * fsz])]
    if _mg: sys.exit(f'magenta (sync flash) frames inside the narration at take {_mg[0]:.2f}s (narration {_mg[0] - start:.2f}s, {len(_mg)} frame(s) at 60 fps): '
                     'a segment of the EDL starts inside a source take\'s flash. Start that segment at "flash+0" or later (edl_cut.py refuses this now)')

# 2. frame, mask, opening slide
def card_layer(x, y, w, h, tag=''):                 # the ground with the card's shadow, and the card's rounded mask
    bg = Image.new('RGB', (W, H), BG)
    sh = Image.new('L', (W, H), 0); ImageDraw.Draw(sh).rounded_rectangle((x, y + 14, x + w, y + h + 14), 22, fill=110)
    bg = Image.composite(Image.new('RGB', (W, H), tuple(int(c * 0.3) for c in BG)), bg, sh.filter(ImageFilter.GaussianBlur(24)))
    bg.save(os.path.join(OUT, f'bg{tag}.png'))
    mask = Image.new('L', (w, h), 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), 18, fill=255)
    mask.save(os.path.join(OUT, f'mask{tag}.png'))
card_layer(PX, PY, PW, PH)
intro = cfg.get('intro'); INTRO = 0.0; itl = None
if intro:
    itl = json.load(open(os.path.join(D, intro['dir'], 'timeline.json')))
    def itl_ref(v):                                   # intro-clock seconds for a line id ('i1_1') or a number
        l_ = next((l for l in itl['lines'] if l['id'] == v), None)
        return round(l_['start'], 2) if l_ else float(v)
    INTRO = itl['lines'][-1]['start'] + itl['lines'][-1]['dur'] + float(intro.get('hold', 0.6)) + XF
    # intro card: cards.py (one markup with the stage templates): seeded design, brand logo, title shrinks to fit.
    # Rendered as an MP4 with its entrance animation, INTRO s long; the intro narration's captions go on top.
    IDES = intro.get('design') or {'cold': 'ink'}.get(VAR.get('intro'), VAR.get('intro')) or 'gradient'
    if IDES not in cards.INTROS: IDES = 'ink'
    render_card('intro', IDES, FMT, os.path.join(OUT, 'title.mp4'), dur=INTRO, title=intro['title'], kicker=intro.get('kicker', ''),
                sub=' '.join(intro.get('subtitle', [])) if isinstance(intro.get('subtitle'), list) else intro.get('subtitle', ''),
                big=intro.get('big', ''), dark=VAR.get('theme') in ('dark', 'contrast'), ground=GROUND, video=VD,
                stake=intro.get('stake', ''), pills=intro.get('pills'),          # live.json intro: the hook's stake on frame 0, proof pills
                times={k: str(itl_ref(v)) for k, v in (intro.get('times') or {}).items()})   # e.g. {"pills": "i1_1"}: rise when that line starts
    print(f'intro card: cards.py {IDES} ({FMT}, {INTRO:.1f}s)')
# closing card (optional): cards.py outro, seeded design, wordmark in the logo slot. It takes over 0.4 s before the narration
# line named in "at" (that line is spoken over the card, so it gets no caption), and holds "hold" s after the narration ends.
outro = cfg.get('outro'); OUTRO_LINE = None
if outro:
    OUTRO_LINE = next(l for l in tl['lines'] if l['id'] == outro['at'])
    ODES = outro.get('design') or {'loop': 'wordmark'}.get(VAR.get('outro'), VAR.get('outro')) or 'wordmark'
    if ODES not in cards.OUTROS or ODES == 'loop': ODES = 'wordmark'
    if ODES == 'pill' and intro and IDES == 'gradient': ODES = 'ink'           # one hero-gradient frame per video
    CTA = outro.get('cta') or ' '.join(p_ + (f'*{e_.strip()}*' if e_.strip() else '') for p_, e_ in outro.get('lines', [])).strip()
    if ODES == 'wordmark': CTA = outro.get('cta') or BRIEF.get('cta') or BR.get('cta') or outro.get('foot', '')   # tagline + the CTA / url line
    OUTRO_DUR = None                                  # set once the timing is known (section 5)
else:
    ODES = None

# 3. captions: white on the band, one image per line, never two at once
CAPS = int(cfg.get('caption_size', {'16x9': 38, '9x16': 52}.get(FMT, 44))); font = sf(CAPS, cfg.get('caption_weight', 'Medium'))   # body face 500, 38 px on 16:9: reviewers found 700 / 56 px loud
CAPMAX = int(cfg.get('caption_chars', {'16x9': 42, '9x16': 26}.get(FMT, 30)))
def blocks(lines):
    """Split each narration line into one-line caption blocks of <= CAPMAX characters, breaking after punctuation when a
    block is already half full, timed by the spoken words the caption words map to. Two stacked lines read as cramped."""
    out = []
    for l in lines:
        cw, cm, ws = l.get('capw') or l['cap'].split(), l.get('capmap'), l.get('words')
        if not (cm and ws):
            out.append(l); continue
        groups, cur = [], []
        for j, w in enumerate(cw):
            if cur and len(' '.join(cw[k] for k in cur + [j])) > CAPMAX: groups.append(cur); cur = []
            cur.append(j)
            if w[-1] in ',.;:?!' and len(' '.join(cw[k] for k in cur)) >= CAPMAX // 2 and j + 1 < len(cw): groups.append(cur); cur = []
        if cur: groups.append(cur)
        J = lambda g: ' '.join(cw[k] for k in g)
        if len(groups) > 1 and len(J(groups[-1])) < 12:   # no orphan tail block: merge it back only if it still fits,
            m = groups[-2] + groups[-1]                    # else rebalance the last two blocks at the best word boundary
            if len(J(m)) <= CAPMAX: groups[-2:] = [m]      # (a blind merge once made a 47-char block and failed G5)
            else:
                k = min(range(1, len(m)), key=lambda q: max(len(J(m[:q])), len(J(m[q:]))))
                groups[-2:] = [m[:k], m[k:]]
        for g in groups:
            a = ws[cm[g[0]]]['s'] - 0.05; b = ws[cm[g[-1]]]['e']
            out.append({'cap': J(g), 'start': a, 'dur': max(1.2, b - a)})
    return out
def place(bl, min_on=1.2, late_max=0.5):
    """On-screen spans [(cap, a, b)] for caption blocks: 0.05 s before the first word to 0.35 s after the last, never
    overlapping the next block (0.08 s apart), and never under min_on (brand: >= 1.2 s). A block cut short by the next one
    first delays that next block (by up to late_max s, if it keeps min_on itself), else merges with it or with the
    previous block when the joined text still fits CAPMAX. Shared with review.py (G5 judges exactly these spans)."""
    it = [[b['cap'], b['start'] - 0.05, b['start'] + b['dur'] + 0.35] for b in bl]; out = []
    i = 0
    while i < len(it):
        cap, a, z = it[i]; nx = it[i + 1] if i + 1 < len(it) else None
        b = min(z, nx[1] - 0.08) if nx else z
        if b - a < min_on and nx:
            need = a + min_on + 0.08 - nx[1]
            nxb = min(nx[2], it[i + 2][1] - 0.08) if i + 2 < len(it) else nx[2]
            if need <= late_max and nxb - (nx[1] + need) >= min_on:
                nx[1] += need; b = a + min_on
            elif len(cap) + 1 + len(nx[0]) <= CAPMAX:
                nx[0] = cap + ' ' + nx[0]; nx[1] = a; i += 1; continue
            elif out and len(out[-1][0]) + 1 + len(cap) <= CAPMAX:
                out[-1] = (out[-1][0] + ' ' + cap, out[-1][1], b); i += 1; continue
        out.append((cap, a, b)); i += 1
    return out
def wrap(text, maxw=W - 2 * M - 80):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if font.getlength(t) > maxw and cur: lines.append(cur); cur = w
        else: cur = t
    return lines + [cur]
def cap_images(lines, tag):
    out = []
    for k, (cap, a, b) in enumerate(place(lines)):
        im = Image.new('RGBA', (W, CAPH), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
        ls = wrap(cap); lh = round(CAPS * 1.3); y0 = (CAPH - lh * len(ls)) // 2 - 3
        for j, s in enumerate(ls):
            dr.text(((W - font.getlength(s)) / 2, y0 + j * lh), s, font=font, fill=(255, 255, 255, 255))
        p = os.path.join(OUT, 'caps', f'{tag}{k:02d}.png'); im.save(p)
        out.append((p, a, b))
    return out
caps = cap_images(blocks([l for l in tl['lines'] if not OUTRO_LINE or l['start'] < OUTRO_LINE['start']]), 'm'); icaps = cap_images(blocks(itl['lines']), 'i') if itl else []

# 4. zoom: piecewise smootherstep on the narration clock, applied to the capture before it is inset
def piecewise(keys, idx):
    if not keys: return '1' if idx == 3 else '0.5'
    e = f'{keys[-1][idx]}'
    for (a, b) in reversed(list(zip(keys, keys[1:]))):
        ta, tb, va, vb = a[0], b[0], a[idx], b[idx]
        if tb - ta < 1e-3: continue
        p = f'clip((t-{ta})/{tb - ta},0,1)'
        e = f'if(lt(t,{tb}),{va}+({vb}-{va})*{p}*{p}*{p}*({p}*({p}*6-15)+10),{e})'   # smootherstep
    return f'if(lt(t,{keys[0][0]}),{keys[0][idx]},{e})'
VW, VH = CW / SC, CH / SC                                                   # viewport points (Retina captures are 2x)
# spotlights: dim everything but the text the narration is talking about (text-heavy screens: terminals, long replies).
# live.json "spotlights": [{"from": "d2_0@reads", "to": "d2_0$", "find": ["Source: I read", "no scripts"], "pad": 8,
#   "label": "Read by exact ID"}]. Times are narration refs (line id, line@word, line$ = line end, or seconds); the box is
# found by OCR (ocr_find.swift, macOS Vision) on the raw frame at the start, so no hand-measured coordinates.
import re as _re
def nref(r):
    if isinstance(r, (int, float)): return float(r)
    m_ = _re.match(r'^(.*?)([+-]\d+(?:\.\d+)?)$', r)                # optional +/- seconds: "b2_1$-0.6", "b3_0@why+0.2"
    if m_ and not _re.match(r'^-?\d+(\.\d+)?$', r): return nref(m_.group(1)) + float(m_.group(2))
    lid, _, w = r.partition('@'); end = lid.endswith('$'); lid = lid.rstrip('$')
    l = next(x for x in tl['lines'] if x['id'] == lid)
    if end: return l['start'] + l['dur']
    if not w: return l['start']
    nn = lambda q: _re.sub(r'[^a-z0-9]', '', q.lower())
    return next(x['s'] for x in l['words'] if nn(x['w']).startswith(nn(w)))
SPOTS = []
_SHF = os.path.splitext(RAW)[0] + '.shots.json'; SHOTS_ALL = json.load(open(_SHF)) if os.path.exists(_SHF) else []
def cursor_at(t):
    """the cursor tip (capture px of the raw frame) at narration time t, from the shot log; None without one"""
    c = [s_ for s_ in SHOTS_ALL if s_.get('kind') in ('move', 'click', 'aim') and s_['t'] <= t + 0.2]
    if not c: return None
    s_ = c[-1]
    if s_.get('pt'): return (s_['pt'][0] * SC, s_['pt'][1] * SC)
    b = s_['target']; return ((b[0] + b[2] / 2) * SC, (b[1] + b[3] / 2) * SC)
if cfg.get('spotlights'):
    ocr = os.path.expanduser('~/.cache/video-creation-skills/ocr_find')
    if not os.path.exists(ocr) or os.path.getmtime(ocr) < os.path.getmtime(os.path.join(E, 'ocr_find.swift')):
        os.makedirs(os.path.dirname(ocr), exist_ok=True); subprocess.run(['swiftc', '-O', '-o', ocr, os.path.join(E, 'ocr_find.swift')], check=True)
    # OCR reads 2x captures; a window card captured at the slot's pixels (1.375x) is OCR'd from a 2x-upscaled probe
    # (Vision dropped list numbers like "3." at 18 px), boxes mapped back to the take's pixels
    OQ = 2.0 / SC if SC < 1.9 else 1.0
    def ocrq(fr, args):
        src_ = fr
        if OQ != 1.0:
            src_ = fr[:-4] + '_ocr.png'; subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', fr, '-vf', f'scale=iw*{OQ:.4f}:ih*{OQ:.4f}:flags=lanczos', src_], check=True)
        r_ = json.loads(subprocess.run([ocr, src_] + args, capture_output=True, text=True).stdout or '{}')
        if OQ != 1.0:
            sb = lambda d_: d_.update(box=[v / OQ for v in d_['box']]) if isinstance(d_, dict) and 'box' in d_ else None
            sb(r_); [sb(m_) for m_ in r_.get('matches') or []]; [sb(l_) for l_ in (r_.get('lines') if isinstance(r_.get('lines'), list) else [])]
        return r_
    for i_, sp in enumerate(cfg['spotlights']):
        a_ = nref(sp['from']); b_ = nref(sp['to']) if sp.get('to') is not None else a_ + 2.5
        fr = os.path.join(OUT, f'spot{i_}_frame.png')
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f"{start + a_ + float(sp.get('probe', 0.4)):.3f}", '-i', RAW, '-frames:v', '1', fr], check=True)
        res = ocrq(fr, sp['find'])
        if 'box' not in res:                          # a miss is fatal: a skipped or half-found box shipped off-aligned
            msg = f"spotlight {i_}: {res.get('error', 'text not found')} {sp['find']} at narration {a_:.1f}s (OCR the frame: {fr})"
            if sp.get('optional'): print(msg + '; skipped (optional)'); continue
            sys.exit(msg + '; fix "find" to the words on screen in THIS take (a re-take changes counts and wording)')
        ms_ = res.get('matches') or [res]; how = 'only match'
        if len(ms_) > 1:                              # several lines hold the text: nth, else nearest the "near" point,
            if 'nth' in sp: res = ms_[min(int(sp['nth']), len(ms_) - 1)]; how = f"nth {sp['nth']}"   # else nearest the cursor
            else:
                nr = sp.get('near'); pt = None
                if isinstance(nr, (list, tuple)): pt = (float(nr[0]) * SC, float(nr[1]) * SC); how = f'near {nr}'
                elif nr != 'first': pt = cursor_at(a_ + float(sp.get('probe', 0.4))); how = 'nearest the cursor'
                if pt: res = min(ms_, key=lambda m: (m['box'][0] + m['box'][2] / 2 - pt[0]) ** 2 + (m['box'][1] + m['box'][3] / 2 - pt[1]) ** 2)
                else: how = 'first (no cursor in the shot log; add "near": [x, y] or "nth")'
        allx = ocrq(fr, ['--all']).get('lines', [])
        bx = list(res['box'])
        if sp.get('whole_lines', True):               # the outline (and any push) covers WHOLE lines: every OCR line whose
            yc = lambda l: l['box'][1] + l['box'][3] / 2   # middle sits inside the block widens it (outlines that cut line ends read as wrong)
            inl = [l['box'] for l in allx if bx[1] - 2 <= yc(l) <= bx[1] + bx[3] + 2]
            # same text column only: grow by lines that touch or nearly touch the block horizontally. A sidebar label on the
            # same rows is another column (a spotlight once started in the sidebar)
            gap = 2.5 * bx[3] / max(1, res.get('lines', 1))
            grew = True
            while grew:
                grew = False
                for b in inl:
                    if b[0] <= bx[0] + bx[2] + gap and b[0] + b[2] >= bx[0] - gap:
                        x0_ = min(bx[0], b[0]); x1_ = max(bx[0] + bx[2], b[0] + b[2])
                        if (x0_, x1_) != (bx[0], bx[0] + bx[2]): bx = [x0_, bx[1], x1_ - x0_, bx[3]]; grew = True
            # ...and DOWN over the sentence's wrapped rest: the next row with no blank line between, in the block's column,
            # that is indented (a hanging wrap, a card value) or starts lower-case after a row with no closing stop (a wrap
            # flush with the text). Off-aligned highlights: outlines held only the first row of
            # two-row bullets. "wrap": false keeps the matched rows only.
            lh1 = bx[3] / max(1, res.get('lines', 1)); last = res['text']
            for l in (sorted(allx, key=lambda l: (l['box'][1], l['box'][0])) if sp.get('wrap', True) else []):
                b = l['box']
                if b[1] + b[3] / 2 <= bx[1] + bx[3] + 2: continue
                if b[1] - (bx[1] + bx[3]) > 0.8 * lh1 or b[0] > bx[0] + bx[2] or b[0] < bx[0] - 0.6 * lh1: break
                t_ = l['text'].strip()
                if _re.match(r'^([0-9]+[.)]|[•●○◦▪›❯>*-])\s', t_): break   # the next list item, not a wrap
                if not (b[0] >= bx[0] + 0.6 * lh1 or (t_[:1].islower() and not last.rstrip().endswith(('.', ':', ';', '?', '!')))): break
                bx = [min(bx[0], b[0]), bx[1], max(bx[0] + bx[2], b[0] + b[2]) - min(bx[0], b[0]), b[1] + b[3] - bx[1]]
                res = dict(res, lines=res.get('lines', 1) + 1); last = t_
        # ALIGN (off-aligned highlights read as broken): no OCR'd row in the box's column may be cut by its top or
        # bottom edge, and the row right below must not be the same sentence's wrap. Fatal: no gate looked at outlines.
        _lh = bx[3] / max(1, res.get('lines', 1))
        for l in allx:
            b = l['box']
            if b[0] > bx[0] + bx[2] or b[0] + b[2] < bx[0]: continue
            ov = min(b[1] + b[3], bx[1] + bx[3]) - max(b[1], bx[1])
            if 0.25 * b[3] < ov < 0.75 * b[3] and not sp.get('align_ok'):
                sys.exit(f"spotlight {i_}: the outline cuts through the row '{l['text'][:50]}' (box y {bx[1]:.0f}-{bx[1] + bx[3]:.0f}, row y {b[1]}-{b[1] + b[3]}): fix \"find\" so the block starts and ends on whole rows")
        if b_ - a_ < 2.5: print(f"  WARN spotlight {i_}: on screen {b_ - a_:.1f}s (< 2.5 s): too short to read; widen from/to (review.py G2 fails it)")
        sp = dict(sp, _lines=res.get('lines', 1), _text=[l['box'] for l in allx]); SPOTS.append((a_, b_, bx, sp))
        print(f"spotlight {i_}: {a_:.1f}-{b_:.1f}s on '{res['text'][:60]}' (y {res['box'][1] / SC:.0f} pt; {len(ms_)} match(es), {how})")
        # the box is fixed: if the text scrolls inside the window (a streaming reply, a prompt box growing), the outline
        # lands on the wrong line. Re-find it near the end and say so; fix by holding a still range in the EDL.
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f"{start + max(a_, b_ - 0.3):.3f}", '-i', RAW, '-frames:v', '1', fr], check=True)
        r2 = ocrq(fr, sp['find'])
        if 'box' not in r2 or abs(r2['box'][1] - res['box'][1]) > 6:
            print(f"  WARN spotlight {i_}: the text moves or leaves during {a_:.1f}-{b_:.1f}s; hold a still range there (edl_cut segment with speed < 1)")
# outlines sit clear of the glyphs at the SIDES (0.6 line, 8-14 pt: a tight outline reads as a crop edge, G10) but hug the
# block vertically (0.04 line): in dense text (terminal line height 1.12) a taller pad ran the outline through the next line
def _pads(bx, sp):
    lh_ = bx[3] / max(1, sp.get('_lines', 1))
    if 'pad' in sp: return float(sp['pad']) * SC, float(sp['pad']) * SC
    return max(8 * SC, min(14 * SC, 0.6 * lh_)), max(1 * SC, 0.04 * lh_)
# label pills sit in empty space next to the block, never on text (a label pill over the line it marks reads as a bug):
# candidates above-left, above-right, below-left, below-right, right of the block, left of the block; the first whose box
# (plus a 6 px gap) touches no OCR'd text line and stays inside the capture wins; none fits -> the label is dropped (said)
def _label_box(bx, sp):
    if not sp.get('label'): return None
    LPX = float(cfg.get('label_px', 30)) / R2O   # 30 px in the framed 1080p page (2.8%); 15 pt read as 1.9% (critic: too small)
    lf = sf(int(LPX), 'SemiBold'); lw = lf.getlength(sp['label']) + 1.6 * LPX; lh = 2.0 * LPX; g = 8 * SC
    padx, pady = _pads(bx, sp)
    x0, y0, x1, y1 = bx[0] - padx, bx[1] - pady, bx[0] + bx[2] + padx, bx[1] + bx[3] + pady
    cands = {'above': (x0, y0 - lh - g), 'above-right': (x1 - lw, y0 - lh - g), 'below': (x0, y1 + g), 'below-right': (x1 - lw, y1 + g),
             'right': (x1 + g, y0), 'left': (x0 - lw - g, y0)}
    order = [sp['label_at']] if sp.get('label_at') in cands else []
    order += [k for k in cands if k not in order]
    hit = lambda r, t: not (r[2] + 6 * SC <= t[0] or t[0] + t[2] <= r[0] - 6 * SC or r[3] + 4 * SC <= t[1] or t[1] + t[3] <= r[1] - 4 * SC)
    for k in order:
        lx, ly = cands[k]; r = (lx, ly, lx + lw, ly + lh)
        mx, my = (CW * 0.015, CH * 0.015) if WINC else (CW * 0.035, CH * 0.035)   # clear of the edges a drift / push crops (<= 1.07x); a held window card is never cropped
        if lx < mx or ly < my or lx + lw > CW - mx or ly + lh > CH - my: continue
        if any(hit(r, t) for t in sp.get('_text', [])): continue
        if not (r[2] <= x0 or r[0] >= x1 or r[3] <= y0 or r[1] >= y1): continue
        return [lx, ly, lw, lh, k]
    print(f"  WARN spotlight label '{sp['label']}': no empty space next to the block; dropped (shorten it, or let the outline speak)")
    return None
for a_, b_, bx, sp in SPOTS:
    lb = _label_box(bx, sp)
    if lb: sp['_label_box'] = lb[:4]; sp['_label_at'] = lb[4]
zk = cfg.get('zooms', [])
CAM_MODE = cfg.get('camera') or ('spotlights' if zk == 'spotlights' else ('manual' if zk else 'none'))
if CAM_MODE == 'terminal':
    # terminal scenes (reviewers found repeated zoom in / out on a terminal painful and the zooms looked broken):
    # ONE framing for the whole take, held still: "terminal_drift" defaults to 0 (text jitter:
    # a drift resamples every terminal line each frame and the text swims; review G11). A value > 0 restores the old breathing. The 90x24 capture (term_record + term_replay ?fit) makes the text legible without a push; spotlights dim and
    # outline the named block, and the camera stays put. The window fills 92% of the page, so the drift only crops background.
    # The drift breathes once per narration beat (in over one beat, out over the next): a single 73 s drift was too slow to
    # see and the critic read the held terminal as a still (Camera 3). Each leg stays under camera.DRIFT_RATE, so it is
    # never counted as a camera move.
    dz = float(cfg.get('terminal_drift', 0.0)); bs = [b['start'] for b in tl.get('beats', [])][1:] or [TOTAL / 2]
    zk = [[0.0, VW / 2, VH / 2, 1.0]]
    for t_ in (bs + [TOTAL] if dz > 0 else []):
        leg = t_ - zk[-1][0]
        if leg < 3.0: continue
        z_ = 1.0 + (dz if (len(zk) % 2) else 0.0) * min(1.0, leg * 0.01 / dz)   # <= 0.01 z/s
        zk.append([t_, VW / 2, VH / 2, round(z_, 4)])
    print(f'terminal camera: one framing, ' + (f'a {dz:.2f}x breathing drift per beat ({len(zk) - 1} legs)' if dz > 0 else 'held still (no drift: text jitter rule)') + f', no pushes ({len(SPOTS)} spotlight(s) outline only)')
elif zk == 'spotlights':
    # calm spotlight camera: spotlights less than 8 s apart form one stretch with ONE framing that holds every block of the
    # stretch whole (lines and label pills), anchored to the text column's left edge; a stretch whose blocks are already
    # legible at full view (z < 1.08) gets no move at all; at least 20 s between moves (<= 3/min). No return-to-full
    # between nearby spotlights (an early cut pushed on every spotlight, then went back out).
    zk = [[0.0, VW / 2, VH / 2, 1.0]]; cur_ = (VW / 2, VH / 2, 1.0); last_mv = -99.0; groups = []
    for sp_ in SPOTS:
        if groups and sp_[0] - groups[-1][-1][1] < 8.0: groups[-1].append(sp_)
        else: groups.append([sp_])
    for g in groups:
        boxes = [[v / SC for v in sp_[2]] for sp_ in g] + [[v / SC for v in sp_[3].get('_label_box', [])] for sp_ in g if sp_[3].get('_label_box')]
        ux0 = min(b[0] for b in boxes) - 12; uy0 = min(b[1] for b in boxes) - 12; ux1 = max(b[0] + b[2] for b in boxes) + 12; uy1 = max(b[1] + b[3] for b in boxes) + 12
        z = max(1.0, min(1.6, CW / PW, VW / (ux1 - ux0), VH / (uy1 - uy0)))
        if not cfg.get('spot_push'): z = 1.0          # default: no pushes, the spotlight outlines (constant pushes read as abrupt zooming)
        if z < 1.08: want = (VW / 2, VH / 2, 1.0)
        else:
            cx = min(max(ux0 + VW / z / 2, VW / z / 2), VW - VW / z / 2)        # left edge of the view = the text column's left
            cy = min(max((uy0 + uy1) / 2, VH / z / 2), VH - VH / z / 2); want = (cx, cy, z)
        t0 = g[0][0] - 0.6
        if abs(want[2] - cur_[2]) < 0.02 and abs(want[0] - cur_[0]) < 8 and abs(want[1] - cur_[1]) < 8: continue
        if t0 - last_mv < 20.0: print(f'spotlight camera: stretch at {g[0][0]:.1f}s keeps the previous framing (moves >= 20 s apart)'); continue
        if zk[-1][0] < t0: zk.append([t0, *cur_])
        zk.append([t0 + 0.9, *want]); cur_ = want; last_mv = t0
    zk.append([TOTAL, *cur_])
if cfg.get('camera') == 'auto':                       # plan the shots from the choreography's shot log (camera.py)
    sys.path.insert(0, E); import camera
    shots = json.load(open(os.path.splitext(RAW)[0] + '.shots.json'))
    shots = [s_ for s_ in shots if s_['kind'] in ('move', 'click', 'after')]   # desktop 'aim' entries only steer the cursor
    if cfg.get('redact') == 'post':                   # blurred panels are not landmarks: a shot may cut through them
        sys.path.insert(0, E); import post_layers
        ivs = post_layers.redact_intervals(json.load(open(os.path.splitext(RAW)[0] + '.redact.json')))
        hid = lambda o, t: any(a <= t <= z and b[0] <= o[0] + o[2] / 2 <= b[0] + b[2] and b[1] <= o[1] + o[3] / 2 <= b[1] + b[3] for b, a, z in ivs)
        shots = [dict(s_, others=[o for o in s_.get('others', []) if not hid(o, s_['t'])]) for s_ in shots]
    if CROP:                                          # window px -> cropped view px
        mv = lambda b: [b[0] - CX0, b[1] - CY0, b[2], b[3]]
        shots = [dict(s_, target=mv(s_['target']), card=mv(s_['card']), others=[mv(o) for o in s_.get('others', [])]) for s_ in shots]
    zk = camera.plan(shots, VW, VH, TOTAL, max_zoom=min(camera.MAX_PUSH, CW / PW), frame_scale=PW / VW,
                     lines=[(l['start'], l['start'] + l['dur']) for l in tl.get('lines', [])])   # moves lead the line that names them
    json.dump(zk, open(os.path.join(OUT, 'camera.json'), 'w')); print(f'auto camera: {len(zk)} keyframes from {len(shots)} shots')
if zk and cfg.get('camera') != 'auto': json.dump(zk, open(os.path.join(OUT, 'camera.json'), 'w'))   # review.py scores every camera
# what review.py needs to judge the camera on the render: mode, viewport, and every spotlight's block + label box (points)
json.dump({'mode': CAM_MODE if zk else 'none', 'VW': VW, 'VH': VH, 'scale': SC, 'terminal': CAM_MODE == 'terminal',
           'spots': [{'a': a_, 'b': b_, 'box': [v / SC for v in bx], 'label': sp.get('label'), 'label_box': [v / SC for v in sp['_label_box']] if sp.get('_label_box') else None}
                     for a_, b_, bx, sp in SPOTS]}, open(os.path.join(OUT, 'camera_meta.json'), 'w'), indent=1)
if zk:                                                # camera audit: moves per minute, in-out flips, spotlights the view cuts
    sys.path.insert(0, E); import camera as _cam
    _mv = _cam.moves(zk); _cap = 3 if CAM_MODE in ('terminal', 'spotlights') else 4
    _rate = len(_mv) / max(1e-6, TOTAL / 60); _ff = _cam.flip_flops(_mv)
    print(f"camera: {len(_mv)} move(s) ({_rate:.1f}/min, cap {_cap}/min), {len(_ff)} in-out flip(s) within 10 s" + (' | WARN over the cap' if _rate > _cap or _ff else ''))
    for a_, b_, bx, sp in SPOTS:
        need = [v / SC for v in bx]; lb = [v / SC for v in sp['_label_box']] if sp.get('_label_box') else None
        for t_ in [a_ + (b_ - a_) * k / 6 for k in range(7)]:
            r = _cam.view_rect(_cam.view_at(zk, t_), VW, VH)
            for nm, bb in (('block', need), ('label', lb)):
                if bb and (bb[0] < r[0] - 1 or bb[1] < r[1] - 1 or bb[0] + bb[2] > r[2] + 1 or bb[1] + bb[3] > r[3] + 1):
                    print(f"  WARN camera cuts spotlight {sp.get('label') or sp['find'][0]!r} ({nm}) at {t_:.1f}s"); break
            else: continue
            break
keys = [[float(k[0]), float(k[1]) / VW, float(k[2]) / VH, float(k[3])] for k in zk]
ZE, XE, YE = piecewise(keys, 3), piecewise(keys, 1), piecewise(keys, 2)
# scale the frame up by z per frame, then crop a fixed capture-size window centred on (cx, cy): exact, no zoompan jitter
# sub-pixel camera: perspective samples the source at fractional corners (scale+crop rounds to whole pixels, which read
# as jitter on slow moves). The expressions see frame numbers, not time: t = in/30 after fps=30.
def tvar(e): return e.replace('t)', f'(in/{FPS}))').replace('(t-', f'((in/{FPS})-').replace('lt(t,', f'lt((in/{FPS}),')
Z, X, Y = tvar(ZE), tvar(XE), tvar(YE)
X0 = f"clip(({X})*W-W/({Z})/2,0,W-W/({Z}))"; Y0 = f"clip(({Y})*H-H/({Z})/2,0,H-H/({Z}))"
X1 = f"({X0})+W/({Z})"; Y1 = f"({Y0})+H/({Z})"
zoom = (f"perspective=x0='{X0}':y0='{Y0}':x1='{X1}':y1='{Y0}':x2='{X0}':y2='{Y1}':x3='{X1}':y3='{Y1}':interpolation=cubic:sense=source:eval=frame,"
        if keys else '')
if keys and all(abs(k[3] - 1.0) < 1e-6 for k in keys):   # an identity camera (held terminal, no pushes): no cubic resample pass
    zoom = ''

# 5. audio: intro clip first, then the main clips after the slide (minus the crossfade)
sys.path.insert(0, E); from audio_level import tail_cut, fit, loudnorm_json
clips = [(c, 0.0) for c in clips_of(itl, os.path.join(D, intro['dir']))] if itl else []
clips += [(c, INTRO - XF if intro else 0.0) for c in clips_of(tl, D)]
NFIX = 3 + bool(intro) + bool(cfg.get('outro'))
# post layers for desktop takes (post_layers.py): blur logged redaction boxes, then draw the cursor, in capture px before
# the camera, so both zoom with the page
SCALE = SC
post = []; CUR = None
if cfg.get('redact') == 'post':
    sys.path.insert(0, E); import post_layers
    rl = json.load(open(os.path.splitext(RAW)[0] + '.redact.json'))
    navs = [s_['t'] for s_ in json.load(open(os.path.splitext(RAW)[0] + '.shots.json')) if s_['kind'] == 'click' and s_.get('nav')]
    rf, nred = post_layers.redact_filters(rl, SCALE, FCW, FCH, 'pre', 'red', TOTAL, navs); post += rf
    print(f'redact: {nred} blurred box interval(s) from {len(rl)} samples')
SPOT_IN = []; POST_OUT = 'red'                       # label of the last post layer
for i_, (a_, b_, bx, sp) in enumerate(SPOTS):
    im = Image.new('RGBA', (CW, CH), (8, 10, 20, int(255 * float(sp.get('dim', cfg.get('spot_dim', 0.18)))))); dr_ = ImageDraw.Draw(im)   # light dim (was 0.55: the screen read greyed-out for ~28 s; liked demos keep the screen bright)
    padx, pady = _pads(bx, sp); x0, y0 = bx[0] - padx, bx[1] - pady; x1, y1 = bx[0] + bx[2] + padx, bx[1] + bx[3] + pady
    dr_.rounded_rectangle((x0, y0, x1, y1), int(8 * SC), fill=(0, 0, 0, 0))
    dr_.rounded_rectangle((x0, y0, x1, y1), int(8 * SC), outline=brand.rgb(BR, 'secondary') + (255,), width=int(2 * SC))
    if sp.get('_label_box'):                          # a small brand pill in empty space next to the box (_label_box)
        LPX = float(cfg.get('label_px', 30)) / R2O; lf = sf(int(LPX), 'SemiBold'); lx, ly, lw, lh = sp['_label_box']
        dr_.rounded_rectangle((lx, ly, lx + lw, ly + lh), int(lh / 2), fill=brand.rgb(BR, 'frame') + (240,))
        dr_.text((lx + 0.8 * LPX, ly + 0.42 * LPX), sp['label'], font=lf, fill=(255, 255, 255, 255))
    p_ = os.path.join(OUT, f'spot{i_}.png'); im.save(p_); SPOT_IN.append((p_, a_, b_))
# soft transitions ("transitions": "soft", the default; "hard" = off): a nav click's page swap pops in one frame, or
# paints in stages (skeleton, then content) under the voice. For each nav click (or any click that changes > 25% of the
# picture), find where the page starts changing and where it settles (0.33 s still), then show the settled page from the
# change on: the pre-click frame (pulse included) holds >= 0.12 s after the click and dissolves into it over
# "transition_d" s (default 0.22). The skeleton never shows; the swap reads as caused by the click. Skipped when the
# cursor moves (or anything else is logged) before the page settles, or when it never settles within the window (live.json "transition_window", default 3.2 s).
TRANS = []
def _gray(t0, t1, w=160):
    h = max(2, round(w * FCH / FCW / 2) * 2)
    b = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-ss', f'{max(0, t0):.3f}', '-i', RAW, '-t', f'{t1 - t0:.3f}', '-vf', f'fps=30,scale={w}:{h},format=gray',
                        '-f', 'rawvideo', '-'], capture_output=True).stdout
    n = w * h; return [(max(0, t0) + k / 30, b[k * n:(k + 1) * n]) for k in range(len(b) // n)]
def _chg(a, b): return sum(1 for k in range(0, len(a), 2) if abs(a[k] - b[k]) > 18) / max(1, len(a) // 2)
if cfg.get('transitions', 'soft') == 'soft' and SHOTS_ALL:
    TD = float(cfg.get('transition_d', 0.22)); evs = sorted(s_['t'] for s_ in SHOTS_ALL if s_.get('kind') in ('move', 'click', 'aim', 'scroll'))
    for s_ in sorted((s_ for s_ in SHOTS_ALL if s_.get('kind') == 'click' and 0 <= s_['t'] < TOTAL - 1), key=lambda x: x['t']):
        # a scroll the click itself triggers (click(tab, {then: scrollSmooth(...)}) starting within 1.2 s) belongs to the
        # swap: the dissolve lands on the page after that scroll (at a 454 px viewport every tab's content is
        # scrolled in after its click, and the old rule left both tab clicks hard)
        own = [x for x in SHOTS_ALL if x.get('kind') == 'scroll' and 0 < x['t'] - s_['t'] <= 1.2]
        chain = max([x['t'] + float(x.get('dur') or 0.8) for x in own], default=s_['t']) - s_['t']
        r0 = start + s_['t']; fr_ = _gray(r0 - 0.1, r0 + max(float(cfg.get('transition_window', 3.2)), chain + 1.4))   # "transition_window": a slow app page (3.2 s seen) still settles soft
        if len(fr_) < 20: continue
        d = [0.0] + [_chg(fr_[k - 1][1], fr_[k][1]) for k in range(1, len(fr_))]
        ia = next((k for k in range(1, len(d)) if fr_[k][0] >= r0 - 0.07 and d[k] > 0.02), None)   # frame labels can run ~1 frame early
        if ia is None: continue                       # nothing changed: an accordion, a no-op
        big = max(d[ia:ia + 10]) > 0.05                # a row that opens a page changes 7-9%, not 25%
        if not (s_.get('nav') or big): print(f"transition at {s_['t']:.1f}s: small change ({max(d[ia:ia + 10]):.0%}), not a page swap; left as is"); continue
        # settled = still for 0.33 s AFTER the last big change in the window: a blank shell pausing before its skeleton
        # and content paint is not settled (a dissolve once landed on an empty app frame)
        lastbig = max(k for k in range(ia, len(d)) if d[k] > 0.006)   # any paint, incl. slow progressive ones
        js_ = next((k for k in range(lastbig + 1, len(d) - 10) if max(d[k:k + 10]) < 0.004), None)
        nxt = next((e for e in evs if e > s_['t'] + 0.05 and not any(abs(e - x['t']) < 1e-3 for x in own)), None)
        if js_ is None: print(f"transition at {s_['t']:.1f}s: page still changing {fr_[-1][0] - r0:.1f} s after the click (prewarm it); left hard"); continue
        ts = fr_[js_][0]; ta = fr_[ia][0]
        if nxt is not None and start + nxt < ts: print(f"transition at {s_['t']:.1f}s: next step at {nxt:.1f}s before the page settles; left hard"); continue
        hold0 = max(ta, r0 + 0.12)
        TRANS.append((ta, hold0, ts, fr_[ia - 1][0]))
        print(f"  soft transition at {s_['t']:.2f}s ({(s_.get('label') or 'click')[:30]}): page changes +{ta - r0:.2f}s, settled +{ts - r0:.2f}s")
    if TRANS: print(f'transitions: {len(TRANS)} soft (dissolve {TD:.2f}s from the pre-click frame into the settled page; '
                    f'{sum(ts - ta for ta, _, ts, _ in TRANS):.1f}s of loading/pop hidden)')
RAWV = RAW                                            # the video the main render reads; transitions + spotlights pre-pass onto a copy
if SPOT_IN or TRANS:
    # A separate small pass on the raw take's own clock (times shifted by `start`). The overlay stills are movie= sources
    # inside the graph, not -loop inputs: a demuxed input idle until its cue is what deadlocks ffmpeg 8.1 (see section 6).
    sin, sg, lab_ = [], [], '0:v'; n_ = 0
    for k_, (ta, hold0, ts, tp_) in enumerate(TRANS):
        for nm, at_ in (('S', ts), ('P', tp_)):
            pth = os.path.join(OUT, f'trans{k_}{nm}.png')
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{at_:.3f}', '-i', RAW, '-frames:v', '1', pth], check=True)
        sg.append(f"{_still(f'trans{k_}S.png', ts - ta + 0.04)},format=rgba,setpts=PTS-STARTPTS+{ta:.3f}/TB[ts{k_}]")
        sg.append(f"[{lab_}][ts{k_}]overlay=0:0:eof_action=pass:enable='between(t,{ta:.3f},{ts:.3f})'[to{k_}]"); lab_ = f'to{k_}'
        pd = hold0 - ta + TD
        sg.append(f"{_still(f'trans{k_}P.png', pd)},format=rgba,fade=t=out:st={hold0 - ta:.3f}:d={TD:.3f}:alpha=1,setpts=PTS-STARTPTS+{ta:.3f}/TB[tp{k_}]")
        sg.append(f"[{lab_}][tp{k_}]overlay=0:0:eof_action=pass:enable='between(t,{ta:.3f},{ta + pd:.3f})'[tq{k_}]"); lab_ = f'tq{k_}'
    for i_, (p_, a_, b_) in enumerate(SPOT_IN):
        sg.append(f"{_still(os.path.basename(p_), b_ - a_)},format=rgba,fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={max(0, b_ - a_ - 0.25):.3f}:d=0.25:alpha=1,"
                  f"setpts=PTS-STARTPTS+{start + a_:.3f}/TB[sp{i_}]")
        sg.append(f"[{lab_}][sp{i_}]overlay=0:0:eof_action=pass:enable='between(t,{start + a_:.3f},{start + b_:.3f})'[so{i_}]"); lab_ = f'so{i_}'
    RAWV = os.path.join(OUT, 'spotlit.mp4' if SPOT_IN else 'soft.mp4')
    r_ = ffrun(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-i', RAW, '-filter_complex', ';'.join(sg), '-map', f'[{lab_}]',
                '-c:v', 'libx264', '-crf', '12', '-preset', 'fast', '-pix_fmt', 'yuv444p' if WINC else 'yuv420p', RAWV], label='spotlight/transition pre-pass', cwd=OUT, capture_output=True, text=True)
    if r_.returncode: print(r_.stderr[-2000:]); sys.exit(1)
    print(f'pre-pass {os.path.basename(RAWV)}: {len(SPOT_IN)} spotlight(s), {len(TRANS)} soft transition(s)')
if cfg.get('cursor') == 'post':
    sys.path.insert(0, E); import post_layers
    shots_ = json.load(open(os.path.splitext(RAW)[0] + '.shots.json'))
    CUR = post_layers.cursor_layer(shots_, SYNC or {}, SCALE, TOTAL, OUT)
    print(f'cursor: drawn in post, {CUR[3]} moves, {CUR[4]} clicks')
    NFIX += 1
AOFF = NFIX + len(caps) + len(icaps)
ainputs, afilt, names = [], [], []
for k, (c, off) in enumerate(clips):
    ainputs += ['-i', c['file']]; tp = float(c.get('tempo', 1.0)); ms = int(round((c['start'] + off) * 1000))
    dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', c['file']]).decode()) / tp
    fd = f",afade=t=in:d=0.010,afade=t=out:st={max(0, dur - 0.2):.3f}:d=0.200"
    cut = tail_cut(c['file'])
    if cut:
        ct = cut / tp; fd = f",atrim=0:{ct:.3f},afade=t=in:d=0.010,afade=t=out:st={ct - 0.04:.3f}:d=0.040"; print('trimmed stray tail:', os.path.basename(c['file']))
    st = f",atempo={tp:.4f}" if abs(tp - 1) > 1e-3 else ""
    afilt.append(f"[{k + AOFF}:a]aformat=sample_rates=44100:channel_layouts=mono{st}{fd},adelay={ms}|{ms}[a{k}]"); names.append(f"[a{k}]")
OFF = INTRO - XF if intro else 0.0                     # narration t=0 in output time
TOTAL_OUT = TOTAL + OFF + (float(outro.get('hold', 1.8)) if outro else 0)
OUTRO_AT = OFF + OUTRO_LINE['start'] - 0.4 if outro else None
DARK = VAR.get('theme') in ('dark', 'contrast')
if outro:                                             # the closing card's entrance plays, then holds on its last frame
    render_card('outro', ODES, FMT, os.path.join(OUT, 'outro.mp4'), dur=min(3.0, TOTAL_OUT - OUTRO_AT + 0.1), cta=CTA,
                foot=outro.get('foot', '') if ODES != 'wordmark' else '', title=outro.get('title', ''),
                dark=outro.get('dark', ODES == 'wordmark' or DARK), ground=GROUND, wm=outro.get('wm', VAR.get('wm', 'center')), video=VD)
    print(f'closing card: cards.py {ODES} ({FMT}) from {OUTRO_AT:.1f}s')
SECS = []                                             # chapter cards (cards.py section/chapter) over the page
for k_, sc_ in enumerate(cfg.get('sections', [])):
    a_ = OFF + nref(sc_['at']) - 0.4; d_ = float(sc_.get('hold', 2.2)); f_ = os.path.join(OUT, f'section{k_}.mp4')
    render_card('section', 'chapter', FMT, f_, dur=min(d_, 2.0), n=sc_.get('n', k_ + 1), title=sc_['title'], dark=sc_.get('dark', DARK), ground=GROUND, video=VD)
    SECS.append(dict(sc_, _at=a_, _dur=d_, _file=f_)); print(f"section card {k_}: '{sc_['title']}' {a_:.1f}-{a_ + d_:.1f}s")

# sound effects (explainroo calibration: ~11 dB under voice peaks): soft click on cursor clicks, airy whoosh into the page
sfx = cfg.get('sfx', True)
if sfx:
    A = os.path.join(os.environ.get('VIDEO_CREATION_SKILLS_CACHE') or os.path.expanduser('~/.cache/video-creation-skills'), 'sfx'); os.makedirs(A, exist_ok=True)   # synthesised on first use
    gen = {'click.wav': ['-f', 'lavfi', '-i', "aevalsrc='0.55*sin(2*PI*2300*t)*exp(-t*260)+0.3*(random(7)*2-1)*exp(-t*420)':d=0.06:s=44100", '-af', 'highpass=f=700,volume=-26dB'],
           'whoosh.wav': ['-f', 'lavfi', '-i', 'anoisesrc=c=pink:d=0.75:a=0.6:r=44100', '-af', 'highpass=f=250,lowpass=f=2400,afade=t=in:d=0.35,afade=t=out:st=0.4:d=0.35,volume=-22dB']}
    for n, g in gen.items():
        if not os.path.exists(os.path.join(A, n)): subprocess.run(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error'] + g + [os.path.join(A, n)], check=True)
    cues = []
    shotf = os.path.splitext(RAW)[0] + '.shots.json'
    if os.path.exists(shotf): cues += [('click.wav', OFF + s['t']) for s in json.load(open(shotf)) if s['kind'] == 'click' and (not outro or OFF + s['t'] < OUTRO_AT)]
    if intro: cues.append(('whoosh.wav', max(0, INTRO - XF - 0.35)))
    if outro: cues.append(('whoosh.wav', max(0, OUTRO_AT - 0.35)))
    cues += [('whoosh.wav', max(0, x_['_at'] - 0.2)) for x_ in SECS]
    for n, at in cues:
        k = len(names); ainputs += ['-i', os.path.join(A, n)]; ms = int(round(at * 1000))
        afilt.append(f"[{k + AOFF}:a]aformat=sample_rates=44100:channel_layouts=mono,adelay={ms}|{ms}[a{k}]"); names.append(f"[a{k}]")
    print(f'sfx: {sum(1 for c in cues if c[0] == "click.wav")} clicks, {sum(1 for c in cues if c[0] == "whoosh.wav")} whoosh')

# music bed: about 12 LU under the voice, ducking a further 8 dB while she speaks (0.2 s attack, 0.5 s release)
mus = cfg.get('music')
if mus:
    mf = os.path.join(D, mus['file']); k = len(names); ainputs += ['-stream_loop', '-1', '-i', mf]
    spans = sorted([(OFF + l['start'], OFF + l['start'] + l['dur']) for l in tl['lines']] + ([(l['start'], l['start'] + l['dur']) for l in itl['lines']] if itl else []))
    merged = []
    for a, b in spans:
        if merged and a - merged[-1][1] < 0.8: merged[-1][1] = max(merged[-1][1], b)
        else: merged.append([a, b])
    low = 10 ** (float(mus.get('duck_db', -6)) / 20)
    terms = [f"clip(min((t-{a - 0.2:.2f})/0.2,({b + 0.5:.2f}-t)/0.5),0,1)" for a, b in merged]
    duck = terms[0]
    for tm in terms[1:]: duck = f"max({tm},{duck})"      # ffmpeg max() takes two arguments: fold
    def lufs(args):
        o = ffrun(['ffmpeg', '-nostdin', '-hide_banner', '-nostats'] + args + ['-f', 'null', '-'], label='music loudness', capture_output=True, text=True).stderr
        j = json.loads(o[o.rindex('{'):o.rindex('}') + 1]); return float(j['input_i'])
    v_i = lufs(ainputs[:2 * len(clips)] + ['-filter_complex', ';'.join([f.replace(f"[{i + AOFF}:a]", f"[{i}:a]", 1) for i, f in enumerate(afilt[:len(clips)])] +
               [''.join(f'[a{i}]' for i in range(len(clips))) + f"amix=inputs={len(clips)}:normalize=0,loudnorm=print_format=json[m]"]), '-map', '[m]'])
    m_i = lufs(['-i', mf, '-af', 'loudnorm=print_format=json'])
    base = (v_i - float(mus.get('under_lu', 12))) - m_i
    afilt.append(f"[{k + AOFF}:a]aformat=sample_rates=44100:channel_layouts=mono,atrim=0:{TOTAL_OUT:.3f},volume={base:.2f}dB,"
                 f"volume='1-(1-{low:.4f})*{duck}':eval=frame,afade=t=in:d=1.0,afade=t=out:st={TOTAL_OUT - 1.5:.3f}:d=1.5[a{k}]"); names.append(f"[a{k}]")
    print(f'music: voice {v_i:.1f} LUFS, bed set to {v_i - float(mus.get("under_lu", 12)):.1f} LUFS, ducks {mus.get("duck_db", -6)} dB over {len(merged)} speech spans')
mix = ''.join(names) + f"amix=inputs={len(names)}:normalize=0:dropout_transition=0,apad=whole_dur={TOTAL_OUT:.3f}"

# 6. video graph. ONE demuxed input (the take); every still (frame, mask, title, outro, the two caption tracks, the cursor
# sprite) is read inside the graph by a movie= source, so no demuxer thread sits idle for a minute and then gets asked
# for frames. ffmpeg 8.1's scheduler intermittently deadlocks on exactly that (all threads parked at 0% CPU, mp4 without
# a moov; 3 hangs of 51 min to 15 h on 2026-10-17): a demuxer blocked in tq_send while its decoder waits in tq_receive,
# for inputs first needed late in the timeline (the outro card, the last narration clip). Captions are one track per
# section (an ffconcat list of the caption PNGs and a blank, frame-exact), not one overlay per block (was ~30 inputs).
import math, re as _re2
def cap_track(items, name):
    blank = os.path.join(OUT, 'caps', 'blank.png'); Image.new('RGBA', (W, CAPH), (0, 0, 0, 0)).save(blank)
    ls, f = ['ffconcat version 1.0'], 0                # f = next frame without a caption entry
    for p, a, b in items:                             # enable=between(t,a,b) showed frame n when a <= n/FPS <= b
        fa = max(f, math.ceil(round(a, 3) * FPS - 1e-6)); fb = math.floor(round(b, 3) * FPS + 1e-6)
        if fb < fa: continue
        if fa > f: ls += ['file blank.png', f'duration {(fa - f) / FPS:.6f}']
        ls += [f'file {os.path.basename(p)}', f'duration {(fb + 1 - fa) / FPS:.6f}']; f = fb + 1
    ls += ['file blank.png', 'duration 1.0', 'file blank.png']
    open(os.path.join(OUT, 'caps', name), 'w').write('\n'.join(ls) + '\n'); return f'caps/{name}'
still = _still
crop = f"crop={CW}:{CH}:{int(CX0 * SC)}:{int(CY0 * SC)}," if CROP else ""
if post or CUR:
    vf = [f"[0:v]trim=duration={TOTAL:.3f},setpts=PTS-STARTPTS,fps={FPS},format=yuv420p[pre]"]
    lab = 'pre'
    if post: vf += post; lab = POST_OUT
    if CUR:
        vf.append(f"movie={os.path.relpath(CUR[0], OUT)},format=rgba[cspr]"); vf.append(f"[{lab}][cspr]overlay=x='{CUR[1]}':y='{CUR[2]}':eval=frame:eof_action=pass[cur]"); lab = 'cur'
    vf.append(f"[{lab}]{crop}{zoom}scale={PW}:{PH}:flags=lanczos,format=rgba[pg]")
elif not WINC:
    vf = [f"[0:v]trim=duration={TOTAL:.3f},setpts=PTS-STARTPTS,fps={FPS},{crop}{zoom}scale={PW}:{PH}:flags=lanczos,format=rgba[pg]"]
if WINC:
    # one card per span (edl_cut meta "cards"): each span's own crop of the take, scaled once to its slot (or not at all),
    # masked onto its own ground + shadow; a page <-> window switch slides the two finished cards (their edge frames held
    # for half the slide: edl_cut hard-cut the take at the slide's middle)
    cs = [dict(c_, t0=max(0.0, float(c_['t0'])), t1=min(TOTAL, float(c_['t1']))) for c_ in CARDS]; cs = [c_ for c_ in cs if c_['t1'] - c_['t0'] > 0.02]
    SWC = float(_META.get('switch', 0.5)); nC = len(cs)
    vf = [f"[0:v]trim=duration={TOTAL:.3f},setpts=PTS-STARTPTS,fps={FPS},{zoom}split={nC}" + ''.join(f'[r{i}]' for i in range(nC))]
    curC, lenC = None, 0.0
    for i, c_ in enumerate(cs):
        x, y, w, h = c_['rect']
        if c_['kind'] == 'window': sx, sy, sw, sh_ = win_slot(c_); tag = f'_w{i}'; card_layer(sx, sy, sw, sh_, tag)
        else: sx, sy, sw, sh_, tag = PX, PY, PW, PH, ''
        g_ = 1.5 / FPS                                 # a frame and a half off each cut: never the other side's frame (seek rounding)
        a0, a1 = c_['t0'] + (g_ if i else 0.0), c_['t1'] - (g_ if i < nC - 1 else 0.0)
        pl, pr = (SWC / 2 + g_ if i else 0.0), (SWC / 2 + g_ if i < nC - 1 else 0.0); L_ = a1 - a0 + pl + pr
        scl = '' if (w, h) == (sw, sh_) else f'scale={sw}:{sh_}:flags=lanczos,'
        vf += [f"[r{i}]trim=start={a0:.3f}:end={a1:.3f},setpts=PTS-STARTPTS,crop={w}:{h}:{x}:{y},{scl}format=rgba,"
               f"tpad=start_duration={pl:.3f}:start_mode=clone:stop_duration={pr:.3f}:stop_mode=clone[p{i}]",
               f"{still(f'mask{tag}.png', L_)},format=gray[m{i}]", f"[p{i}][m{i}]alphamerge[pa{i}]",
               f"{still(f'bg{tag}.png', L_)},format=rgba[b{i}]", f"[b{i}][pa{i}]overlay={sx}:{sy}:shortest=1,format=yuv444p,settb=AVTB[c{i}]"]
        if i == 0: curC, lenC = '[c0]', L_
        else: vf.append(f"{curC}[c{i}]xfade=transition=slideleft:duration={SWC}:offset={lenC - SWC:.3f}[cx{i}]"); curC = f'[cx{i}]'; lenC += L_ - SWC
    vf.append(f"{curC}format=rgba[v0]")
else:
    vf += [f"{still('mask.png', TOTAL)},format=gray,scale={PW}:{PH}[mk]", "[pg][mk]alphamerge[pgr]", f"{still('bg.png', TOTAL)},format=rgba[bgv]",
           f"[bgv][pgr]overlay={PX}:{PY}:shortest=1[v0]"]
vf += [
      # uncaptioned handoff frames (no captions, no cards): first = narration t=0, last = the final page frame
      f"[v0]split=3[v0m][ff0][lf0]", "[ff0]trim=end_frame=1,format=rgb24[ffo]",
      f"[lf0]select='gte(n,{max(0, int(TOTAL * FPS) - 2)})',format=rgb24[lfo]"]
VLAB = 'v0m'
for k_, sc_ in enumerate(SECS):                        # chapter cards over the page (captions stay on top)
    a_, d_ = sc_['_at'], sc_['_dur']
    vf += [f"{_clip(os.path.basename(sc_['_file']), d_)},format=rgba,fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={d_ - 0.25:.3f}:d=0.25:alpha=1,"
           f"setpts=PTS-STARTPTS+{a_:.3f}/TB[sec{k_}]", f"[{VLAB}][sec{k_}]overlay=0:0:eof_action=pass:enable='between(t,{a_:.3f},{a_ + d_:.3f})'[vs{k_}]"]
    VLAB = f'vs{k_}'
vf += [f"movie={cap_track(caps, 'm.ffconcat')}:f=concat,fps={FPS},format=rgba[capm]", f"[{VLAB}][capm]overlay={0 if FMT == '16x9' else 0}:{CAPY}:eof_action=pass[v1]",
      "[v1]format=yuv420p,settb=AVTB[vm]"]
if intro:
    vf += [f"{_clip('title.mp4', INTRO)},format=rgba[t0]", f"movie={cap_track(icaps, 'i.ffconcat')}:f=concat,fps={FPS},format=rgba[capi]",
           f"[t0][capi]overlay=0:{CAPY}:eof_action=pass[t1]", "[t1]format=yuv420p,settb=AVTB[vt]",
           f"[vt][vm]xfade=transition=fade:duration={XF}:offset={INTRO - XF:.3f}[vx]"]
else:
    vf.append("[vm]null[vx]")
if outro:
    vf.append("[vx]tpad=stop_mode=clone:stop_duration=30[vxp]")         # the page holds under the crossfade if the take is short
    vf.append(f"{_clip('outro.mp4', TOTAL_OUT - OUTRO_AT + 0.1)},format=yuv420p,settb=AVTB[vo]")
    vf.append(f"[vxp][vo]xfade=transition=fade:duration=0.5:offset={OUTRO_AT:.3f}[vout]")
else:
    vf.append("[vx]null[vout]")

# loudness, measured on the audio graph alone: one linear gain to -16 LUFS, plus a true-peak limiter only when the peaks
# need it ("limiter": "auto", the default; true = always; false = the old peak-capped gain, which left Kokoro and
# ElevenLabs mixes 4-7 dB short). audio_level.fit re-measures after the limiter, so the result lands on -16.
# the audio graph runs on its own (never inside the video render): every clip, cue and the music bed are amovie= sources
# read in-graph from short symlinks in out/.src (no demuxer threads, no path escaping), rendered to out/.audio.wav and
# muxed with the finished picture. The old single render held ~20 adelay'd audio inputs idle until their cue.
import shutil
LNK = os.path.join(OUT, '.src'); shutil.rmtree(LNK, ignore_errors=True); os.makedirs(LNK)
asrc, lp_ = [], False
for x in ainputs:
    if x == '-stream_loop': lp_ = True; continue
    if x in ('-1', '-i'): continue
    nm = f'a{len(asrc):02d}{os.path.splitext(x)[1].lower()}'; os.symlink(os.path.abspath(x), os.path.join(LNK, nm))
    asrc.append(f"amovie={nm}" + (':loop=0' if lp_ else '') + ','); lp_ = False
assert len(asrc) == len(afilt), (len(asrc), len(afilt))
af = [f.replace(f"[{k + AOFF}:a]", asrc[k], 1) for k, f in enumerate(afilt)]
def measure(chain):
    o = ffrun(['ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-filter_complex', ';'.join(af + [mix + (',' + chain if chain else '') + ",loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json[m]"]),
               '-map', '[m]', '-f', 'null', '-'], label='loudness measure', cwd=LNK, capture_output=True, text=True).stderr
    r_ = loudnorm_json(o)
    if not r_: print(o[-2500:]); sys.exit(1)
    return r_
LEVEL = fit(measure, mode=cfg.get('limiter', 'auto'))
AUD = os.path.join(OUT, '.audio.wav'); VID = os.path.join(OUT, '.video.mp4')
r = ffrun(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-filter_complex', ';'.join(af + [mix + "," + LEVEL + "[aout]"]), '-map', '[aout]',
           '-c:a', 'pcm_f32le', '-ar', '44100', '-t', f'{TOTAL_OUT:.3f}', AUD], label='audio render', cwd=LNK, capture_output=True, text=True)
if r.returncode: print(r.stderr[-3000:]); sys.exit(1)
FF, LF = os.path.join(OUT, 'first_frame.png'), os.path.join(OUT, 'last_frame.png')
# the take is seeked at the INPUT (-ss before -i: frame-accurate, timestamps restart at narration t=0), not trimmed in the
# graph: an in-graph trim decoded and filtered the whole pre-roll (9-14 s of a --scale 3 take) before the first output
# frame, and the stall watchdog read the silence as a hang
r = ffrun(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-ss', f'{start:.3f}', '-i', RAWV, '-filter_complex', ';'.join(vf), '-map', '[vout]',
           '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-t', f'{TOTAL_OUT:.3f}', VID,
           '-map', '[ffo]', '-frames:v', '1', '-update', '1', FF, '-map', '[lfo]', '-update', '1', LF],
          label='main video render', cwd=OUT, capture_output=True, text=True)
if r.returncode: print(r.stderr[-3000:]); sys.exit(1)
r = ffrun(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-i', VID, '-i', AUD, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
           '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-t', f'{TOTAL_OUT:.3f}', '-movflags', '+faststart', OUTF], label='mux', capture_output=True, text=True)
if r.returncode: print(r.stderr[-3000:]); sys.exit(1)
for f_ in (VID, AUD): os.remove(f_)
shutil.rmtree(LNK, ignore_errors=True)
# verify (explainroo-style): loudness, true peak, black frames
o = ffrun(['ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-i', OUTF, '-af', 'loudnorm=print_format=json', '-vf', 'blackdetect=d=0.4:pix_th=0.08', '-f', 'null', '-'], label='verify pass', capture_output=True, text=True).stderr
lj = json.loads(o[o.rindex('{'):o.rindex('}') + 1]); blacks = o.count('black_start')
warn = []
# no hiding unless the user asked: flag any redaction left in the config or the page choreography
_asked = bool(cfg.get('user_asked_redaction'))
_cj = os.path.join(D, 'choreo.js'); _src = open(_cj).read() if os.path.exists(_cj) else ''
# judge the project's own config and helpers, not the library: drop every line the current library has (line by line, so a
# take made with an older library copy, whose text differs in a few lines, does not read as redaction) and comment lines
_lib = set(l.strip() for l in open(os.path.join(E, 'choreo_lib.js')).read().splitlines())
_src = '\n'.join(l for l in _src.splitlines() if l.strip() not in _lib and not l.strip().startswith('//'))
_red = [k for k in ('hideText', 'hideAfterHeading', 'data-demo-hide', '__wsHide', '__rowHide', 'visibility: hidden !important',
                    'display: none !important') if k in _src] + (['"redact" in live.json'] if cfg.get('redact') else [])
if _red and not (_asked or '"user_asked_redaction": true' in _src):
    warn.append('redaction present without the user asking (' + ', '.join(_red) + '): remove it, or set "user_asked_redaction": true only if he asked')
if abs(float(lj['input_i']) + 16) > 1.5: warn.append(f"loudness {lj['input_i']} LUFS (target -16)")
if float(lj['input_tp']) > -1.0: warn.append(f"true peak {lj['input_tp']} dBTP")
if blacks: warn.append(f'{blacks} black stretch(es)')
# screen-before-speech check: a page change (nav click) in the first 70% of a spoken line means the voice describes a screen
# that hasn't arrived (a desktop demo once narrated "every item has a full profile" over a workspace switch and a search).
# Navigate in the gap before the line instead: raise that beat's "gap" in beats.json (free: clips are reused) and move
# the steps into it. Clicks on a tab the voice names, on its word, are fine.
_sp = os.path.splitext(RAW)[0] + '.shots.json'
if os.path.exists(_sp):
    _per = {}                                         # one click on the word that names a tab is fine; a chain is not
    for _s in json.load(open(_sp)):
        if _s.get('kind') != 'click' or not _s.get('nav'): continue
        _l = next((l for l in tl['lines'] if l['start'] <= _s['t'] < l['start'] + 0.7 * l['dur']), None)
        if _l: _per.setdefault(_l['id'], []).append(_s['t'])
    _late = [f"{k} ({len(v)} clicks from {v[0]:.1f}s)" for k, v in _per.items() if len(v) >= 2]
    if _late: warn.append("navigation chains during speech: " + ', '.join(_late) + "; move them into the gap before the line (raise its beat's gap)")
# after-click check: a page still changing 0.6 -> 2.4 s after a click is usually a tab loading under the narration
# (a demo once narrated 3 s of a loading skeleton). Compares the pre-passed take (soft transitions included, no camera); look at the sheet.
shotf = os.path.splitext(RAW)[0] + '.shots.json'
if os.path.exists(shotf):
    def grab(t):
        b = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-ss', f'{t:.3f}', '-i', RAWV, '-frames:v', '1', '-vf', 'scale=320:-2,format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
        return b
    rv = os.path.join(OUT, 'after_click'); os.makedirs(rv, exist_ok=True); late, shots = [], []
    for k, sh_ in enumerate(s_ for s_ in json.load(open(shotf)) if s_['kind'] == 'click'):
        a, b = grab(start + sh_['t'] + 0.6), grab(start + sh_['t'] + 2.4)
        n = min(len(a), len(b)); frac = sum(1 for i in range(0, n, 3) if abs(a[i] - b[i]) > 24) / max(1, n // 3)
        p = os.path.join(rv, f'click{k:02d}_{sh_["t"]:.1f}s.png')
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{start + sh_["t"] + 0.6:.3f}', '-i', RAWV, '-frames:v', '1', '-vf', 'scale=480:-2', p])
        shots.append(p)
        if frac > 0.06: late.append(f'{OFF + sh_["t"]:.1f}s ({frac:.0%} changed)')
    if shots:
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-pattern_type', 'glob', '-i', os.path.join(rv, 'click*.png'), '-vf', f'tile=4x{(len(shots) + 3) // 4}', '-frames:v', '1', os.path.join(OUT, 'after_clicks.png')])
    if late: warn.append('page still changing after click at ' + ', '.join(late) + ' (see out/after_clicks.png)')
led = os.path.join(D, 'feedback.json')
if os.path.exists(led):
    openi = [i['id'] for i in json.load(open(led)).get('items', []) if i.get('status') not in ('verified', 'no_change')]
    if openi: warn.append(f'feedback ledger: {len(openi)} item(s) not verified: ' + ', '.join(openi))
print('verify:', f"{float(lj['input_i']):.1f} LUFS, true peak {float(lj['input_tp']):.1f} dBTP, black stretches {blacks}", '| WARN: ' + '; '.join(warn) if warn else '| ok')
# the video stream can end up to ~2 s before the audio (an edl jump's tail); stitch.py's xfade then cut the next scene in
# early (aa-plugin-demo 2026-10-30). Hold the last frame to the audio's end.
_d = lambda k: float(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', f'{k}:0', '-show_entries', 'stream=duration', '-of', 'csv=p=0', OUTF], capture_output=True, text=True).stdout.strip().rstrip(',') or 0)
_gap = _d('a') - _d('v')
if _gap > 0.04:
    _tmp = OUTF[:-4] + '.pad.mp4'
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', OUTF, '-vf', f'tpad=stop_mode=clone:stop_duration={_gap + 0.05:.3f}', '-c:v', 'libx264', '-crf', '16', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart', _tmp], check=True)
    os.replace(_tmp, OUTF); print(f'pad: video held {_gap:.2f}s to the audio end')
# out/spotlights_sheet.png: every spotlight at its midpoint, 1280 px wide, for the critic (critic.md input). The strip's
# small tiles hid an outline one row low and outlines holding half a sentence.
if SPOTS:
    _fs = []
    for k_, (a_, b_, bx, sp) in enumerate(SPOTS):
        f_ = os.path.join(OUT, f'spotcheck{k_}.png'); _fs.append(f_)
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{INTRO + (a_ + b_) / 2:.2f}', '-i', OUTF, '-frames:v', '1', '-vf', 'scale=1280:-2', f_], check=True)
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y'] + sum([['-i', f_] for f_ in _fs], []) + (['-filter_complex', f'vstack={len(_fs)}'] if len(_fs) > 1 else []) + [os.path.join(OUT, 'spotlights_sheet.png')], check=True)
    [os.remove(f_) for f_ in _fs]; print(f'spotlights sheet: {os.path.join(OUT, "spotlights_sheet.png")} ({len(_fs)}; the critic reads it)')
print('wrote', OUTF, f'{TOTAL_OUT:.1f}s', f'(page {PW}x{PH} at {PX},{PY}; captions {CAPS}px {BR["fonts"]["body"]["family"]} in a {CAPH}px band; intro {INTRO:.1f}s' + (f'; outro from {OUTRO_AT:.1f}s)' if outro else ')'))
