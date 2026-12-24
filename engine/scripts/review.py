#!/usr/bin/env python3
"""Automated QA review of a rendered explainer / live demo / story (references/review.md, gates G1-G8 + craft numbers).

Gates (any fail = not shippable; n/a where the check cannot apply):
  G1 screen before speech   no navigation chain inside a spoken line's first 70% (shot log vs timeline)
  G2 named things visible   no MISSING / OFFSCREEN / MISSED / LATE in the take logs
  G3 continuity             every scene change has a cause; stitch joins >= 0.95 similar unless declared (app-switch, section)
  G4 audio                  -16 +- 1 LUFS, true peak <= -1 dBTP, no dead air (silent AND still > 1.5 s inside a beat)
  G5 captions + safe zone   format-aware: box/stroke blocks <= 42 chars (16:9), 26 (9:16), 30 (1:1, 4:5), >= 1.2 s; pop
                            captions 1-4 words, <= 26 chars; stage text inside the format's safe box (9:16: y 285..1520)
  G6 safety                 no secrets or tokens typed or shown, no auth / identity / admin / billing screens, no unfiltered
                            account / tenant switcher list, no undeclared redaction; synthetic data only (eyes: no real
                            people's personal data, no customer names)
  G7 technical              no black stretch, no frozen picture outside a declared hold, the render finished
  G8 transitions            no page that pops in within one frame after a click (frame-difference profile)
  G9 camera calm            <= 4 camera moves/min (3 on terminal / spotlight cameras; drifts don't count), no push pulled
                            back (or pull pushed again) within 10 s, no spotlight block or label pill cut by the view
  G10 clipped text          no OCR'd text line cut by the frame edge or a container edge (crop window, card, framed page)
                            on any line frame or camera framing (reviewers read cut text and over-zoomed frames as broken)
  G11 text stability        settled text is pixel-still: an OCR'd line whose words and box stay the same over a second may not
                            change on >= 40% of its frames (sub-pixel jitter reads as shaky text); characters / props excluded
  G12 card layers           two layers only on terminal scenes: the window's title-bar dots sit at the corner of the card they
                            are on (no dark page panel between the ground and the window: only two boxes, the ground and the window)
  G13 text sharpness        terminal text as crisp as the app screens: median edge acutance of OCR'd text (top 2% of pixel steps
                            / the box's contrast) on window frames vs the app frames of the same video (else the measured
                            app baseline 0.83); < 94% fails, < 97% warns (a DSF 2 capture downscaled 0.69x measured 91%)
G2 also fails a spotlight that sits inside a fast-forward or a faster-than-real-time EDL segment or shows < 2.5 s; G7 also
fails any frame with a large magenta (#FF00FF sync flash) area. Craft adds measured Legibility: the OCR'd height of the
on-screen text the narration names, as % of the short side (critic.md rubric numbers).
The format and caption mode come from brief.json (aspect) and stage.html (data-fmt, data-caps); stage captions are chunked
exactly as engine.js does. Shorts also report static stretches (> 3 s with no visual change) under craft.

usage: review.py <videoDir> [--video out/x.mp4] [--story story.json] [--config live_desk.json] [--warn-ok] [--no-frames] [--report x.json]

Detects the project type from what the folder holds and skips checks that don't apply ("n/a"):
  stage    beats.json + timeline.json + out/<dir>.mp4                    (build_video.sh)
  web      live.json, raw/takeN.mp4 + takeN.shots.json, magenta flash     (record_headless / screencapture)
  desktop  live*.json whose raw has takeN.sync.json (+ .shots.json, .log)  (deskdrive)
  edl      live*.json whose raw is the "out" of edl.json                   (edl_cut.py)
  story    story.json (or --story x.json): scenes stitched by stitch.py; every scene's own project is reviewed too
--video picks the render (and with it the live config whose "out" it is); --config names the config directly.

Writes <dir>/review.json (per gate: status pass|fail|warn|n/a, summary, evidence), prints a short table, and writes
<dir>/out/review_frames.png: a frame at 75% through every narration line, labelled with its caption, for the *eyes*
rows (is the named thing on screen?). Exit 0 when every gate is pass or n/a (with --warn-ok: also warn), else 1.
Read-only on the project apart from review.json and review_frames.png. ffmpeg always runs with -nostdin.
"""
import argparse, glob, json, os, re, statistics, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from ffrun import run as ffrun   # ffmpeg stall watchdog (ffrun.py)
from concurrent.futures import ThreadPoolExecutor

E = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, E)
import brand
FONT = brand.font_path(brand.DEFAULT, 'body')     # the bundled body face; main() switches to the video's brand body face
INK_RGB = brand.rgb(brand.DEFAULT, 'ink')          # the brand ink (card_grounds); main() reads the video's brand
CAPMAX = 42
# G6: screens a demo never opens. Labels clicked (take logs, shot logs, choreography) and paths navigated to; a live config
# may add its own with "sensitive": ["Label", ...]. Matched at the start of a label, case-insensitive.
SENSITIVE = r'(?:API ?keys?|Access tokens?|Tokens?|Secrets?|Credentials?|Passwords?|Identity|Authentication|Auth|SSO|SAML|Admin(?:istration)?|Billing|Payment methods?|Sessions|Audit log|Users? (?:and|&) (?:roles|permissions)|Members)'
SAFE_TABS = re.compile(r'\b' + SENSITIVE + r'\b', re.I)
SENSITIVE_PATH = re.compile(r"go\('[^']*/(?:settings/)?(api[-_]?keys?|tokens?|secrets?|credentials?|identity|auth|sso|saml|admin|billing|sessions|audit|members|users)(?:[/?#'])", re.I)
# secret-shaped text typed into a take or written into a choreography / terminal scenario: provider key prefixes, JWTs,
# long hex / base64 runs. A demo uses synthetic data and reads keys from the environment, never from the screen.
SECRET_RX = re.compile(r'(?:\b(?:sk|pk|rk)[-_](?:live|test|proj|ant)?[-_]?[A-Za-z0-9]{16,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\bxox[abpr]-[A-Za-z0-9-]{10,}'
                       r'|\bAKIA[0-9A-Z]{16}\b|\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.|\b[0-9a-f]{40,}\b|-----BEGIN [A-Z ]*PRIVATE KEY)')
SWITCHER = re.compile(r'click -> AXPopUpButton "(?:Workspace|Account|Tenant|Organi[sz]ation|Org|Team|Project)', re.I)

# ---------------------------------------------------------------- small helpers
def sh(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, **kw)

def ffmpeg(args):
    return ffrun(['ffmpeg', '-nostdin', '-hide_banner', '-nostats'] + args, label='review pass', capture_output=True, text=True)

def probe_dur(f, stream=None):
    a = ['ffprobe', '-v', 'error']
    if stream: a += ['-select_streams', stream, '-show_entries', 'stream=duration']
    else: a += ['-show_entries', 'format=duration']
    o = sh(a + ['-of', 'csv=p=0', f]).stdout.strip().split('\n')[0]
    try: return float(o)
    except ValueError: return None

def jload(p, default=None):
    try: return json.load(open(p))
    except Exception: return default

def gate(status, summary, evidence=None):
    return {'status': status, 'summary': summary, 'evidence': evidence or []}

def worst(*sts):
    order = {'fail': 3, 'warn': 2, 'pass': 1, 'n/a': 0}
    return max(sts, key=lambda s: order[s]) if sts else 'n/a'

def fmt_t(t):
    return f'{int(t // 60)}:{t % 60:04.1f}'

def flash_time(video):
    """first mostly-magenta frame (web takes and edl_cut outputs): narration t = flash + 0.5"""
    raw = ffrun(['ffmpeg', '-nostdin', '-v', 'error', '-t', '60', '-i', video, '-vf', 'fps=60,scale=32:16', '-f', 'rawvideo',
                          '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    fsz = 32 * 16 * 3
    for i in range(len(raw) // fsz):
        px = raw[i * fsz:(i + 1) * fsz]; n = len(px) // 3
        if sum(px[0::3]) / n > 200 and sum(px[2::3]) / n > 200 and sum(px[1::3]) / n < 80: return i / 60
    return None

def caption_blocks_fn(capmax=CAPMAX):
    """assemble_live.blocks() + place(), lifted from its source (the module runs on import) so captions are split and
    timed exactly as rendered. Returns (fn(lines) -> [(cap, a, b)], source label)."""
    try:
        src = open(os.path.join(E, 'assemble_live.py')).read()
        i = src.index('def blocks(lines):'); j = src.index('\ndef wrap(', i)
        ns = {'CAPMAX': capmax}; exec(src[i:j], ns)
        if 'place' in ns: return (lambda ls: ns['place'](ns['blocks'](ls))), 'assemble_live.blocks+place'
        def legacy(ls):
            bl = ns['blocks'](ls); out = []
            for k, b in enumerate(bl):
                a = b['start'] - 0.05; z = b['start'] + b['dur'] + 0.35
                if k + 1 < len(bl): z = min(z, bl[k + 1]['start'] - 0.08)
                out.append((b['cap'], a, z))
            return out
        return legacy, 'assemble_live.blocks'
    except Exception:
        return (lambda ls: [(l['cap'], l['start'] - 0.05, l['start'] + l['dur'] + 0.35) for l in ls]), 'timeline caps (splitter not importable)'

# caption limits per format and mode (engine.js CAPMAX; G5). Pop captions: 1-4 words, <= 26 chars (engine aims for 18).
CAPLIM = {'box': {'16x9': 42, '9x16': 26, '1x1': 30, '4x5': 30}, 'stroke': {'16x9': 42, '9x16': 26, '1x1': 30, '4x5': 30},
          'pop': {'16x9': 26, '9x16': 26, '1x1': 26, '4x5': 26}}
ENGINE_CAPMAX = {'box': {'16x9': 42, '9x16': 26, '1x1': 30, '4x5': 30}, 'stroke': {'16x9': 42, '9x16': 26, '1x1': 30, '4x5': 30},
                 'pop': {'16x9': 24, '9x16': 18, '1x1': 18, '4x5': 18}}

def stage_chunks(l, mode, fmt):
    """engine.js chunkLine() in Python: the caption blocks (box/stroke) or pops a stage shows for one line, with times"""
    w = l.get('capw') or l['cap'].split(); cm = l.get('capmap'); ws = l.get('words') or []
    if not (cm and ws): return [{'cap': l['cap'], 'a': l['start'] - 0.05, 'b': l['start'] + l['dur'] + 0.3, 'line': l['id'], 'mode': mode}]
    maxC = ENGINE_CAPMAX.get(mode, ENGINE_CAPMAX['box']).get(fmt, 42); maxW = 4 if mode == 'pop' else 99; minW = 2 if mode == 'pop' else 1
    L = lambda ix: len(' '.join(w[j] for j in ix)); out, cur = [], []
    for i, x in enumerate(w):
        if cur and (L(cur) + 1 + len(x) > maxC + (8 if mode == 'pop' and len(cur) == 1 else 0) or len(cur) >= maxW): out.append(cur); cur = []
        cur.append(i)
        if re.search(r'[.,;:!?]$', x) and len(cur) >= minW and (mode == 'pop' or L(cur) > maxC * 0.4) and i < len(w) - 1: out.append(cur); cur = []
    if cur:
        if mode == 'pop' and len(cur) == 1 and out and L(out[-1]) + 1 + len(w[cur[0]]) <= maxC + 4: out[-1] += cur
        elif mode == 'pop' and len(cur) == 1 and out and len(out[-1]) >= 3: cur.insert(0, out[-1].pop()); out.append(cur)
        else: out.append(cur)
    STOP = re.compile(r"^(a|an|the|of|to|in|on|at|with|and|or|for|by|its|it's|is|isn't|from|your|our|their)$", re.I)
    for k in range(len(out) - 1):                       # engine.js: no pop/block ends on a dangling function word
        c, n = out[k], out[k + 1]
        if len(c) >= (3 if mode == 'pop' else 2) and STOP.match(re.sub(r"[^\w']", '', w[c[-1]])) and (mode != 'pop' or len(n) < 4) and L([c[-1]] + n) <= maxC + (4 if mode == 'pop' else 0): n.insert(0, c.pop())
    ts = lambda ix: ws[min(len(ws) - 1, cm[ix[0]])]['s']
    ch = [{'ix': ix, 's': ts(ix)} for ix in out]; endT = l['start'] + l['dur'] + 0.3
    if mode != 'pop':                                   # engine.js: delay the next block (<= 0.5 s), else merge if it fits
        for _ in range(40):
            if len(ch) < 2: break
            d = [(ch[k + 1]['s'] if k < len(ch) - 1 else endT) - c['s'] for k, c in enumerate(ch)]
            k = next((k for k, x in enumerate(d) if x < 1.2 - 1e-3), -1)
            if k < 0: break
            if k < len(ch) - 1:
                need = 1.2 - d[k] + 0.001; nx_end = ch[k + 2]['s'] if k + 2 < len(ch) else endT
                if need <= 0.5 and nx_end - (ch[k + 1]['s'] + need) >= 1.2: ch[k + 1]['s'] += need; continue
            elif k > 0:
                need = 1.2 - d[k] + 0.001
                if need <= 0.35 and d[k - 1] - need >= 1.2: ch[k]['s'] -= need; continue
            m = k - 1 if k == len(ch) - 1 else k
            if L(ch[m]['ix'] + ch[m + 1]['ix']) <= maxC: ch[m:m + 2] = [{'ix': ch[m]['ix'] + ch[m + 1]['ix'], 's': ch[m]['s']}]; continue
            if k > 0 and m == k and L(ch[k - 1]['ix'] + ch[k]['ix']) <= maxC: ch[k - 1:k + 1] = [{'ix': ch[k - 1]['ix'] + ch[k]['ix'], 's': ch[k - 1]['s']}]; continue
            break
    res = []
    for k, c in enumerate(ch):
        b = ch[k + 1]['s'] - 0.05 if k < len(ch) - 1 else endT
        res.append({'cap': ' '.join(w[j] for j in c['ix']), 'a': c['s'] - 0.05, 'b': b, 'line': l['id'], 'mode': mode, 'words': len(c['ix']),
                    'lone': len(w) == 1})
    return res

def stage_lint(d, fmt, hold):
    """engine lint (render.mjs --lint): SAFE (text outside the safe box) and STATIC (shorts: > 3 s with no visual change)"""
    page = os.path.join(d, 'stage.html')
    if not os.path.exists(page): return [], []
    tmp = tempfile.mkdtemp(prefix='lint_')
    try:
        r = sh(['node', os.path.join(E, 'render.mjs'), page, fmt, tmp, '--lint'], env=dict(os.environ, HOLD=str(hold)), timeout=420)
    except Exception as e: return [f'lint did not run: {e}'], []
    finally: __import__('shutil').rmtree(tmp, ignore_errors=True)
    ls = r.stdout.splitlines()
    # SAFE + the design-pass layout lint (HEAD lone eyebrow, SPARSE content < 45% of the safe box, FOCAL text-only scene,
    # CAPOVER caption over content, DUPCAP caption repeating the headline, HEADONLY only a headline while the voice speaks
    # > 2 s, and the look pass's hard lines: CUTTEXT, BAND, EARLY, HOOK, CAPS, MARKEDGE): all fail G5. "NOTE ..." is advisory.
    lay = ('SAFE', 'HEAD', 'HEADONLY', 'SPARSE', 'CAPOVER', 'SHIFT', 'GROUND', 'PUSH', 'STILL', 'DUPCAP', 'CUTTEXT', 'BAND', 'EARLY', 'HOOK', 'CAPS', 'MARKEDGE', 'PAD', 'OVERLAP', 'ENGINE', 'GLOW', 'AMBIENT', 'CAMFAST', 'COUNTFROM', 'HOLD', 'STAGGER', 'TYPEHEAD', 'TILT', 'GROUNDNAME', 'BGLOUD', 'GRIDLOOK')   # last six: brand motion (brand-motion.md)
    return [x for x in ls if x.startswith(lay)], [x for x in ls if x.startswith('STATIC')]

def stage_plan(d, fmt):
    """the caption blocks the engine actually shows (window.capPlan: chunking + headline de-duplication); None if unavailable"""
    page = os.path.join(d, 'stage.html'); tmp = tempfile.mkdtemp(prefix='plan_')
    try:
        r = sh(['node', os.path.join(E, 'render.mjs'), page, fmt, tmp, '--plan'], timeout=120)
        v = json.loads(r.stdout.strip().splitlines()[-1]); return v if isinstance(v, list) else None
    except Exception: return None
    finally: __import__('shutil').rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------- a project = one assembled render with its clocks
class Project:
    """kind: stage | web | desktop | edl. Everything is converted to render time (seconds into the project's own render)."""
    def __init__(self, d, video=None, config=None):
        self.d = os.path.abspath(d); self.notes = []
        self.tl = jload(os.path.join(self.d, 'timeline.json'))
        cfgs = {os.path.basename(p): jload(p) for p in sorted(glob.glob(os.path.join(self.d, 'live*.json')))}
        cfgs = {k: v for k, v in cfgs.items() if isinstance(v, dict) and 'raw' in v}
        self.cfg_name = None; self.cfg = None
        if config: self.cfg_name = os.path.basename(config); self.cfg = jload(os.path.join(self.d, config))
        elif video:
            va = os.path.abspath(os.path.join(self.d, video))
            for k, v in cfgs.items():
                if os.path.abspath(os.path.join(self.d, v.get('out', ''))) == va: self.cfg_name, self.cfg = k, v
        elif cfgs:
            self.cfg_name = 'live.json' if 'live.json' in cfgs else sorted(cfgs)[0]; self.cfg = cfgs[self.cfg_name]
            if len(cfgs) > 1: self.notes.append(f'several configs ({", ".join(sorted(cfgs))}); reviewing {self.cfg_name} (use --config/--video)')
        if self.cfg:
            self.video = os.path.join(self.d, video or self.cfg['out'])
            self.raw = os.path.join(self.d, self.cfg['raw']); self.stem = os.path.splitext(self.raw)[0]
            edl = jload(os.path.join(self.d, 'edl.json'))
            if edl and os.path.abspath(os.path.join(self.d, edl.get('out', ''))) == os.path.abspath(self.raw):
                self.kind, self.edl = 'edl', edl
            else:
                self.edl = None
                self.kind = 'desktop' if os.path.exists(self.stem + '.sync.json') else 'web'
        else:
            self.kind = 'stage'; self.raw = self.stem = None; self.edl = None
            self.video = os.path.join(self.d, video or os.path.join('out', os.path.basename(self.d) + '.mp4'))
        self.brief = {}
        for c in ([self.cfg['brief']] if (self.cfg or {}).get('brief') else []) + ['brief.json', '../brief.json', '../slides/brief.json']:
            if os.path.exists(os.path.join(self.d, c)): self.brief = jload(os.path.join(self.d, c), {}) or {}; break
        st_ = open(os.path.join(self.d, 'stage.html')).read() if os.path.exists(os.path.join(self.d, 'stage.html')) else ''
        m_ = re.search(r'<html[^>]*\sdata-fmt="([^"]+)"', st_); c_ = re.search(r'<html[^>]*\sdata-caps="([^"]+)"', st_)
        self.fmt = (self.cfg or {}).get('format') or (m_.group(1) if (m_ and self.kind == 'stage') else None) or self.brief.get('aspect') or '16x9'
        self.capmode = (c_.group(1) if (c_ and self.kind == 'stage') else 'box')
        self.stage_html = st_
        self._build()

    # narration clock -> render time, lines, caption blocks
    def _build(self):
        tl = self.tl or {'lines': [], 'beats': [], 'total': 0}
        self.OFF = 0.0; self.intro_tl = None; XF = 0.6; outro_at = None; self.expected = tl.get('total', 0)
        cfg = self.cfg or {}
        if cfg.get('intro'):
            XF = float(cfg.get('crossfade', 0.6))
            self.intro_tl = jload(os.path.join(self.d, cfg['intro']['dir'], 'timeline.json'))
            last = self.intro_tl['lines'][-1]
            self.OFF = last['start'] + last['dur'] + float(cfg['intro'].get('hold', 0.6))
        self.holds = []; self.causes = []
        if self.intro_tl:
            self.holds.append((0.0, self.OFF + XF, 'intro card'))
            # the card's own entrance (title settle, subtitle) is caused by the card (else G3 fails on it)
            self.causes.append((0.0, self.OFF, 'intro card (entrance and hold)', 'strong'))
            self.causes.append((self.OFF - 0.3, self.OFF + XF + 0.3, 'intro card -> page crossfade', 'strong'))
        outro_line = None
        if cfg.get('outro'):
            outro_line = next((l for l in tl['lines'] if l['id'] == cfg['outro']['at']), None)
            if outro_line:
                outro_at = self.OFF + outro_line['start'] - 0.4
                self.causes.append((outro_at - 0.3, outro_at + 3.2, 'closing card (crossfade and entrance)', 'strong'))
        for sc_ in cfg.get('sections', []) or []:          # assemble_live chapter cards over the page
            try: a_ = self.OFF + self.nref(sc_['at']) - 0.4
            except Exception: continue
            d_ = float(sc_.get('hold', 2.2)); self.holds.append((a_, a_ + d_, 'section card'))
            self.causes += [(a_ - 0.3, a_ + 0.6, 'section card in', 'strong'), (a_ + d_ - 0.5, a_ + d_ + 0.3, 'section card out', 'strong')]
        self.expected = (tl.get('total', 0) + self.OFF + (float(cfg['outro'].get('hold', 1.8)) if cfg.get('outro') else 0)) if self.cfg else tl.get('total', 0)
        if outro_at is not None: self.holds.append((outro_at, self.expected + 1, 'closing card'))
        R = lambda t: t + self.OFF
        self.lines = []                                   # render-time lines: id, beat, cap, start, dur, words
        if self.intro_tl:
            for l in self.intro_tl['lines']:
                self.lines.append(dict(l, id='intro:' + l['id'], beat='intro:' + l.get('beat', ''), spoken_over='intro card'))
        for l in tl['lines']:
            m = dict(l, start=R(l['start']), words=[dict(w, s=R(w['s']), e=R(w['e'])) for w in l.get('words', [])])
            if outro_line and l['start'] >= outro_line['start']: m['spoken_over'] = 'closing card'
            self.lines.append(m)
        self.narr_lines = tl['lines']
        # caption blocks as displayed
        self.caps = []
        if self.kind == 'stage':
            if self.capmode == 'none': self.cap_src = 'stage: captions off (data-caps="none")'
            else:
                self.cap_src = f'stage engine chunking ({self.capmode}, {self.fmt})'
                ob = set()                            # beats under an outro card: no caption (engine.js OUTRO_BEATS)
                for m_ in re.finditer(r'<section[^>]*class="[^"]*\bo-(?:ink|light|pill|wordmark|loop)\b[^"]*"[^>]*>', self.stage_html):
                    if 'data-caps=' in m_.group(0): continue
                    b_ = re.search(r'data-beats="([^"]+)"', m_.group(0)); ob |= set(b_.group(1).split(',')) if b_ else set()
                plan = stage_plan(self.d, self.fmt)
                if plan is not None:
                    self.cap_src = f'stage engine caption plan ({self.capmode}, {self.fmt}; blocks repeating a headline are hidden)'
                    self.caps = list(plan)   # stage render time = timeline time (as stage_chunks)
                else:
                    for l in tl['lines']:
                        if l.get('beat') not in ob: self.caps += stage_chunks(l, self.capmode, self.fmt)
        else:
            blocks, self.cap_src = caption_blocks_fn(CAPLIM['box'].get(self.fmt, 42))
            def disp(ls, off, tag):
                for cap, a, z in blocks(ls):
                    self.caps.append({'cap': cap, 'a': a + off, 'b': z + off, 'line': tag})
            if self.intro_tl: disp(self.intro_tl['lines'], 0.0, 'intro')
            disp([l for l in tl['lines'] if not outro_line or l['start'] < outro_line['start']], self.OFF, 'main')
        self._clicks_and_causes()

    def _src_shots(self, src):
        """shots of an EDL source on that source's own clock: (shots, offset) where source time = offset + shot t"""
        st = os.path.splitext(src)[0]
        lm = ((self.edl or {}).get('logs') or {}).get(os.path.relpath(src, self.d))   # edl.json "logs": {"src/web.mp4": "../web/raw/take3"}
        if lm: st = os.path.join(self.d, lm)
        elif not os.path.exists(st + '.shots.json') and os.path.islink(src):           # a symlinked source: its take's own logs
            st = os.path.splitext(os.path.realpath(src))[0]
        if os.path.exists(st + '.shots.json'):                  # a raw take used directly
            sy = jload(st + '.sync.json')
            if sy: return jload(st + '.shots.json', []), float(sy['t0_in_video']), st
            fl = flash_time(src)
            return jload(st + '.shots.json', []), (fl + 0.5 if fl is not None else 0.0), st
        alt = os.path.join(self.d, 'raw', os.path.basename(st))  # desk_render.py output: starts at the take's narration t=0
        if os.path.exists(alt + '.shots.json'): return jload(alt + '.shots.json', []), 0.0, alt
        return [], 0.0, None

    def _clicks_and_causes(self):
        """self.shots: [{t (render), kind, nav, label}]; self.take_stems: logs to read; causes: render-time windows"""
        self.shots = []; self.take_stems = []; R = lambda t: t + self.OFF
        C = self.causes
        if self.kind in ('web', 'desktop'):
            self.take_stems.append(self.stem)
            for s in jload(self.stem + '.shots.json', []) or []:
                if s.get('kind') in ('click', 'move', 'aim', 'scroll', 'type'):
                    self.shots.append({'t': R(s['t']), 'nt': s['t'], 'kind': s['kind'], 'nav': bool(s.get('nav')), 'label': s.get('label', ''),
                                       'pt': s.get('pt'), 'dur': s.get('dur'), 'dy': s.get('dy'), 'target': s.get('target'), 'legacy': 'dur' not in s and 'pt' not in s,
                                       'dwell': s.get('dwell'), 'travel': s.get('travel'), 'named': s.get('named')})   # logged dwell/travel (else read as 0.1 s)
        if self.kind == 'edl':
            import edl_cut
            try: segs = edl_cut.plan(self.edl, self.d)
            except SystemExit as e: segs = []; self.notes.append(f'edl plan refused: {e}')
            SW = float(self.edl.get('switch', 0.5)); t = 0.0; self.segs = []
            for i, s in enumerate(segs):
                sp = float(s.get('speed', 1.0)); L = (float(s['out']) - float(s['in'])) / sp
                if i and s['join'] == 'switch': t -= SW
                self.segs.append(dict(s, start=t, len=L)); t += L
            for s in self.segs:
                a, b = R(s['start']), R(s['start'] + s['len'])
                if s['join'] == 'switch': C.append((a - 0.3, a + SW + 0.6, f"app-switch slide -> {s.get('app', s['src'])}", 'strong'))
                if s.get('_ff'): C.append((a - 0.3, b + 0.3, s.get('chip') or 'fast-forward', 'strong'))
                elif s['join'] == 'cont' and (s.get('action') or s.get('chip')): C.append((a - 0.3, a + 1.6, f"keystroke chip {s.get('action') or s.get('chip')}", 'strong'))
                elif s['join'] == 'cont': C.append((a - 0.2, a + 0.4, 'segment join (same take)', 'strong'))
                if float(s.get('speed', 1.0)) < 0.5: self.holds.append((a, b, f"held range {s['src']} x{float(s['speed']):.2f}"))
                if float(s.get('speed', 1.0)) > 1.0 and not s.get('_ff'):
                    C.append((a, b, f"sped-up silent footage {os.path.basename(s['src'])} x{float(s['speed']):.2f} (slides advance on their own)", 'weak'))
            seen = set(); self.stem_src = {}
            for s in self.segs:
                src = os.path.join(self.d, s['src']); shots, off, st = self._src_shots(src)
                if st and st not in seen: seen.add(st); self.take_stems.append(st); self.stem_src[st] = (s['src'], off)
                sp = float(s.get('speed', 1.0))
                steps = [y for y in self.choreo_steps(st + '.steps.json') if y[0] >= 0] if st else []
                for x in shots:
                    if x.get('kind') not in ('click', 'move'): continue
                    if not x.get('label') and steps: x = dict(x, label=label_from_steps(x, steps))
                    ts = off + x['t']
                    if float(s['in']) <= ts < float(s['out']):
                        nt = s['start'] + (ts - float(s['in'])) / sp
                        self.shots.append({'t': R(nt), 'nt': nt, 'kind': x['kind'], 'nav': bool(x.get('nav')), 'label': x.get('label', '')})
                ev = self._term_events(src)
                for kind_, a_, b_ in ev:
                    for s2 in self.segs:
                        if s2['src'] != s['src'] or s2 is not s: continue
                        lo, hi = max(a_, float(s2['in'])), min(b_, float(s2['out']))
                        if hi < lo - 0.01: continue
                        m_ = lambda x: R(s2['start'] + (x - float(s2['in'])) / float(s2.get('speed', 1.0)))
                        C.append((m_(lo) - 0.3, m_(hi) + (0.6 if kind_ == 'agent output' else 1.0), kind_, 'strong'))
            self.shots.sort(key=lambda x: x['t'])
        if self.kind == 'web':                            # web shot logs carry no label: name them by the choreography step
            steps = [x for x in self.choreo_steps() if x[0] >= 0]
            for s in self.shots:
                if not s['label']: s['label'] = label_from_steps({'t': s['nt'], 'kind': s['kind']}, steps)
        for s in self.shots:
            if s['kind'] == 'click': C.append((s['t'] - 0.3, s['t'] + 1.5, f"click {s['label'][:40]}".strip(), 'strong'))
            # deskdrive / choreo_lib scroll a move's target into view: a visible scroll the pointer leads
            if s['kind'] == 'move': C.append((s['t'] - 0.3, s['t'] + 1.2, f"move {s['label'][:30]} (scrolls into view)".strip(), 'strong'))
            if s['kind'] == 'scroll': C.append((s['t'] - 0.2, s['t'] + float(s.get('dur') or 0.8) + 0.4, 'scroll', 'strong'))
            if s['kind'] == 'type': C.append((s['t'] - 0.2, s['t'] + float(s.get('dur') or 1.0) + 2.0, 'typing', 'strong'))
        # keystrokes, typing and scrolls from the take logs (desktop) or the page choreography (web)
        for st in self.take_stems:
            for ln in self._log_lines(st):
                m = re.match(r'\s*(\d+)\s+(-?[\d.]+)\s+(typed|key|scroll|move)\b(.*)', ln)
                if m:
                    rt = self.take_to_render(st, float(m.group(2)))
                    if rt is None: continue
                    C.append((rt - 0.3, rt + 1.5, f"{m.group(3)}{m.group(4)[:30]}", 'strong'))
        if self.kind == 'web':
            for tt, code in self.choreo_steps():
                if tt < 0: continue
                rt = R(tt)
                if code.startswith('type('): C.append((rt - 0.3, rt + 2.5, 'typing / filter', 'strong'))
                if code.startswith('click('): C.append((rt - 0.3, rt + 1.5, 'click (choreography)', 'strong'))
                if re.search(r'scroll', code, re.I): C.append((rt - 0.3, rt + 1.5, 'scroll', 'strong'))
                if code.startswith('open('): C.append((rt - 0.3, rt + 1.5, 'address change without a click (open)', 'weak'))
        # camera: zoom keyframes (auto camera / manual zooms / spotlight zooms) and spotlight dims
        self.camera = None
        cfg = self.cfg or {}
        if cfg.get('camera') == 'auto':
            cj = os.path.join(os.path.dirname(self.video), 'camera.json')
            if os.path.exists(cj):
                self.camera = jload(cj)
                if os.path.getmtime(cj) + 5 < os.path.getmtime(self.video) - 600:
                    self.notes.append('out/camera.json is older than the render; zoom numbers may belong to another assembly')
        elif isinstance(cfg.get('zooms'), list): self.camera = cfg['zooms']
        elif cfg.get('zooms') == 'spotlights' and os.path.exists(os.path.join(os.path.dirname(self.video), 'camera.json')):
            self.camera = jload(os.path.join(os.path.dirname(self.video), 'camera.json'))   # assemble_live writes every camera plan
        elif cfg.get('camera') == 'terminal' and os.path.exists(os.path.join(os.path.dirname(self.video), 'camera.json')):
            self.camera = jload(os.path.join(os.path.dirname(self.video), 'camera.json'))
        self.cam_meta = jload(os.path.join(os.path.dirname(self.video), 'camera_meta.json'), {}) if self.cfg else {}
        if self.cam_meta and self.camera is None and self.cam_meta.get('mode') not in (None, 'none'): self.notes.append('camera_meta.json without camera.json')
        self.cam_mode = cfg.get('camera') or ('spotlights' if cfg.get('zooms') == 'spotlights' else ('manual' if cfg.get('zooms') else 'none'))
        if self.kind == 'stage': self.camera = self.stage_cams() or None; self.cam_mode = 'stage'
        if self.camera:
            for a, b in zip(self.camera, self.camera[1:]):
                if abs(a[3] - b[3]) > 0.01 or abs(a[1] - b[1]) > 4 or abs(a[2] - b[2]) > 4:
                    C.append((R(a[0]) - 0.3, R(b[0]) + 0.3, 'camera move', 'strong'))
        for sp in cfg.get('spotlights') or []:
            try:
                a = self.nref(sp['from']); b = self.nref(sp['to']) if sp.get('to') is not None else a + 2.5
            except Exception: continue
            C.append((R(a) - 1.0, R(a) + 1.2, 'spotlight in', 'strong')); C.append((R(b) - 0.3, R(b) + 1.2, 'spotlight out', 'strong'))
        if self.kind == 'stage':
            self._stage_causes()

    def nref(self, r):
        if isinstance(r, (int, float)): return float(r)
        import beatmap
        if beatmap.is_music_ref(r): return beatmap.resolve(r, (self.tl or {}).get('music'))   # bar: / beat: / sec: (music.json)
        if (self.tl or {}).get('voice') is False and '@' not in r:           # voice-free: "b2_0" = the beat's start
            bb = {b['id']: b for b in self.tl['beats']}; k_ = re.sub(r'_\d+$', '', r)
            if k_ in bb: return bb[k_]['start']
        m_ = re.match(r'^(.*?)([+-]\d+(?:\.\d+)?)$', r)              # optional +/- seconds (as assemble_live / edl_cut)
        if m_ and not re.match(r'^-?\d+(\.\d+)?$', r): return self.nref(m_.group(1)) + float(m_.group(2))
        lid, _, w = r.partition('@'); end = lid.endswith('$'); lid = lid.rstrip('$')
        l = next(x for x in self.tl['lines'] if x['id'] == lid)
        if end: return l['start'] + l['dur']
        if not w: return l['start']
        nn = lambda q: re.sub(r'[^a-z0-9$.%]', '', q.lower())
        return next(x['s'] for x in l['words'] if nn(x['w']).startswith(nn(w)))

    def stage_cams(self):
        """stage data-cam keys as camera keyframes [t, fx*1000, fy*1000, scale] (B3 #10: stage pushes were never measured);
        each element's camera starts at scale 1 and eases to each key over data-cam-dur (default 1.0 s)"""
        out = []; self.stage_elems = []
        for m in re.finditer(r'<[^>]*\sdata-cam=\'([^\']+)\'[^>]*>', self.stage_html):
            cd = re.search(r'data-cam-dur="([\d.]+)"', m.group(0)); cd = float(cd.group(1)) if cd else 1.0
            try: keys = json.loads(m.group(1))
            except Exception: continue
            ks = []
            for k in keys:
                try: t0 = self.nref(k[0])
                except Exception: continue
                ks.append((t0, float(k[1]), float(k[2]) if len(k) > 2 else 0.5, float(k[3]) if len(k) > 3 else 0.5))
            prev = (500.0, 500.0, 1.0); el = []
            for t0, z, fx, fy in sorted(ks):
                el += [[t0, *prev], [t0 + cd, fx * 1000, fy * 1000, z]]; prev = (fx * 1000, fy * 1000, z)
            out += el; self.stage_elems.append(el)
        return sorted(out)

    def _stage_causes(self):
        """stage explainers: scene fades at beat boundaries, the caption pill (a large dark box) at every line start and end,
        and every data-at/on/dim/until/grow/count trigger"""
        for l in self.tl['lines']:
            self.causes.append((l['start'] - 0.4, l['start'] + 0.4, f"caption {l['id']} in", 'strong'))
            self.causes.append((l['start'] + l['dur'] - 0.1, l['start'] + l['dur'] + 0.7, f"caption {l['id']} out", 'strong'))
        html = open(os.path.join(self.d, 'stage.html')).read() if os.path.exists(os.path.join(self.d, 'stage.html')) else ''
        B = {b['id']: b for b in self.tl['beats']}
        for m in re.finditer(r'data-beats="([^"]+)"', html):
            ids = [i for i in m.group(1).split(',') if i in B]
            if ids:
                s, e = B[ids[0]]['start'], B[ids[-1]]['end']
                self.causes.append((s - 0.8, s + 0.6, f'scene in ({ids[0]})', 'strong')); self.causes.append((e - 0.6, e + 0.6, f'scene out ({ids[-1]})', 'strong'))
        for m in re.finditer(r'<[^>]*\sdata-cam=\'([^\']+)\'[^>]*>', html):        # stage camera keys (handoff zooms, push-ins)
            cd = re.search(r'data-cam-dur="([\d.]+)"', m.group(0)); cd = float(cd.group(1)) if cd else 1.0
            try: keys = json.loads(m.group(1))
            except Exception: continue
            for k in keys:
                try: t0 = self.nref(k[0])
                except Exception: continue
                self.causes.append((t0 - 0.3, t0 + cd + 0.4, f'stage camera {k[0]}', 'strong'))
        for m in re.finditer(r'\sdata-poses=\'([^\']+)\'', html):              # character pose changes (assets/characters)
            try: poses = json.loads(m.group(1))
            except Exception: continue
            for k in poses:
                try: t0 = self.nref(k[0])
                except Exception: continue
                self.causes.append((t0 - 0.5, t0 + 0.6, f'character pose {k[1]}', 'strong'))
        for c in getattr(self, 'caps', []) or []:                                # every caption block / pop shown (engine plan)
            self.causes.append((c['a'] - 0.2, c['a'] + 0.4, f"caption block {c.get('line', '')} in", 'strong'))
        if 'data-loop="1"' in html.split('<head', 1)[0]:                         # shorts: the loop tail dissolves back to frame 0
            self.causes.append((self.tl['total'] - 0.8, self.tl['total'] + 0.1, 'loop tail to frame 0', 'strong'))
        for scn in re.finditer(r'<section[^>]*class="[^"]*\bvcard\b[^"]*"[^>]*data-beats="([^"]+)"', html):   # cards drift 1.0 -> 1.025
            ids = [i for i in scn.group(1).split(',') if i in B]
            if ids: self.causes.append((B[ids[0]]['start'] - 0.3, B[ids[-1]]['end'], f'card drift ({ids[0]})', 'weak'))
        if 'data-motion="kinetic"' in html:                                       # punch-in on every line (shorts)
            for l in self.tl['lines']: self.causes.append((l['start'] - 0.2, l['start'] + 0.5, f"punch-in {l['id']}", 'strong'))
        for m in re.finditer(r'<video[^>]*\sdata-sync="([^"]+)"[^>]*\ssrc="([^"]+)"|<video[^>]*\ssrc="([^"]+)"[^>]*\sdata-sync="([^"]+)"', html):
            ref_, src_ = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
            try: t0 = self.nref(ref_); L_ = probe_dur(os.path.join(self.d, src_)) or 4.0
            except Exception: continue
            self.causes.append((t0 - 0.3, t0 + L_ + 0.3, f'product clip {src_} playing', 'strong'))   # footage moves by itself
        # motion-graphics causes (reel study): a stage cursor's moves and clicks, kinetic / ink words, status icons, typing
        for m in re.finditer(r"\sdata-path='([^']+)'", html):
            try: keys = json.loads(m.group(1))
            except Exception: continue
            for k in keys:
                try: t0 = self.nref(k[0])
                except Exception: continue
                self.causes.append((t0 - 1.0, t0 + 0.7, f'stage cursor -> {k[0]}' + (f' {k[3]}' if len(k) > 3 else ''), 'strong'))
        for m in re.finditer(r'<[^>]*\sdata-kt="([^"]+)"[^>]*>', html):
            st_ = re.search(r'data-kt-step="([\d.]+)(b?)"', m.group(0)); step = float(st_.group(1)) * (60 / (((self.tl or {}).get('music') or {}).get('bpm') or 120) if st_.group(2) else 1) if st_ else 0.22
            try: t0 = self.nref(m.group(1))
            except Exception: continue
            self.causes.append((t0 - 0.6, t0 + 12 * step + 0.8, f'kinetic words {m.group(1)}', 'strong'))
        for m in re.finditer(r'\sdata-(?:spin|done)="([^"]+)"', html):
            try: t0 = self.nref(m.group(1))
            except Exception: continue
            self.causes.append((t0 - 0.3, t0 + 0.6, f'status icon {m.group(1)}', 'strong'))
        if 'data-ambient=' in html and self.brief.get('type') == 'reel':
            self.causes.append((0, self.tl['total'], 'ambient chips drifting (reel)', 'weak'))
        if 'data-ground=' in html or 'data-bgx="mosaic"' in html.split('<head', 1)[0]:
            self.causes.append((0, self.tl['total'], 'mosaic ground twinkle', 'weak'))
        LEAD = {'at': 0.45, 'on': 0.3, 'grow': 0.8, 'count': 0.8, 'fill': 0.8}   # engine.js leadOf: word-triggered visuals lead their word
        nolead = 'data-lead="0"' in html.split('<head', 1)[0]
        for tag in re.finditer(r'<[^>]*\sdata-(?:at|on|dim|until|grow|count|fill)="[^"]+"[^>]*>', html):
            t_ = tag.group(0)
            for a, dk, dur in (('at', 'd', 0.45), ('on', 'od', 0.4), ('dim', 'dd', 0.5), ('until', 'ud', 0.35), ('grow', 'gd', 1.1), ('count', 'cd', 1.1), ('fill', 'fd', 1.1)):
                m = re.search(rf'\sdata-{a}="([^"]+)"', t_)
                if not m: continue
                dm = re.search(rf'\sdata-{dk}="([^"]+)"', t_)
                try: t0 = self.nref(m.group(1)) + (float(dm.group(1)) if dm else 0.0)
                except Exception: continue
                early = LEAD.get(a, 0.0) + 1.5 if '@' in m.group(1) and not nolead and 'data-lead="0"' not in t_ else 0.0   # engine leads + blockLead
                self.causes.append((t0 - early - 0.3, t0 + dur + 0.5, f'stage trigger data-{a}={m.group(1)}', 'strong'))

    def _term_events(self, src):
        """a terminal render (term_replay of a term_record cast) used as an EDL source: [(kind, a, b)] in SOURCE seconds.
        Typing spans (events X_start .. X), keystrokes (cast 'i' records) and output bursts (cast 'o' records) are what
        change a terminal screen; they are causes, as clicks are on a web page. Found next to the source (or its realpath):
        <stem>.cast / terminal.cast + events.jsonl, or edl.json "cast": {"src/terminal.mp4": "path/terminal.cast"}."""
        if src in getattr(self, '_tev', {}): return self._tev[src]
        self._tev = getattr(self, '_tev', {}); out = []
        rel = os.path.relpath(src, self.d); cm = ((self.edl or {}).get('cast') or {}).get(rel)
        dirs = [os.path.dirname(src), os.path.dirname(os.path.realpath(src))]
        cands = ([os.path.join(self.d, cm)] if cm else []) + [os.path.join(d_, n) for d_ in dirs for n in (os.path.splitext(os.path.basename(src))[0] + '.cast', 'terminal.cast')]
        cast = next((c for c in cands if os.path.exists(c)), None)
        if cast:
            fl = flash_time(src); off = (fl + 0.5) if fl is not None else 0.0
            evp = next((p for p in [os.path.join(os.path.dirname(cast), 'events.jsonl'), os.path.splitext(cast)[0] + '.events.jsonl'] if os.path.exists(p)), None)
            last_o = -9
            for ln in open(cast, errors='replace').read().splitlines()[1:]:
                try: t_, k_, d_ = json.loads(ln)
                except Exception: continue
                if k_ == 'i': out.append(('keystroke', off + t_, off + t_))
                elif k_ == 'o' and len(d_.strip()) > 2 and t_ - last_o > 0.25: out.append(('agent output', off + t_, off + t_)); last_o = t_
            if evp:
                starts = {}
                for ln in open(evp, errors='replace').read().splitlines():
                    e = jload_str(ln); n_ = e.get('event', '')
                    if n_.endswith('_start'): starts[n_[:-6]] = e['t']
                    elif n_ in starts: out.append((f'typing ({n_})', off + starts.pop(n_), off + e['t']))
        self._tev[src] = out; return out

    def take_to_render(self, st, t):
        """a take-log time (that take's narration clock) -> this render's time, or None if that moment isn't shown"""
        if st == self.stem and self.kind in ('web', 'desktop'): return t + self.OFF
        if self.kind == 'edl' and st in getattr(self, 'stem_src', {}):
            src, off = self.stem_src[st]; ts = off + t
            for s in self.segs:
                if s['src'] == src and float(s['in']) <= ts < float(s['out']):
                    return s['start'] + (ts - float(s['in'])) / float(s.get('speed', 1.0)) + self.OFF
        return None

    def _log_lines(self, st):
        out = []
        for ext in ('.log', '.stdout'):
            p = st + ext
            if os.path.exists(p):
                try: out += open(p, errors='replace').read().splitlines()
                except Exception: pass
        return out

    def choreo_steps(self, p=None):
        """[(narration s, "click(tab('History'))")] from the steps the take ran (<take>.steps.json, record_headless.mjs)"""
        ps = [p] if p else [s + '.steps.json' for s in self.take_stems]
        out = []
        for q in ps:
            for s in (jload(q, {}) or {}).get('steps', []) if os.path.exists(q) else []:
                g = s.get('target') or {}; aim = f"{g['find']}('{g.get('text') or g.get('css') or ''}')" if g else f"acc('{s['section']}')" if s.get('section') else f"'{s.get('hash') or s.get('key') or s.get('by') or ''}'"
                out.append((s.get('t', 0), f"{s.get('do')}({aim}" + (f", '{s['text']}'" if 'text' in s else '') + ')'))
        return out

def label_from_steps(x, steps):
    """name a web shot (no label in choreo_lib's log) by the latest choreography step that can have caused it"""
    isclk = lambda c: c.startswith('click(')
    near = [(tt, code) for tt, code in steps if tt - 0.2 <= x['t'] <= tt + 3.0 and (x['kind'] != 'click' or isclk(code))]
    if not near: return ''
    code = max(near)[1].strip(); m = re.search(r"(\w+)\(\s*'(.+?)'\)", code)
    return f"{m.group(1)}('{m.group(2)}')" if m else code[:40]

# ---------------------------------------------------------------- per-project gates (G1, G2, G6) and caption blocks
def g1(P):
    if P.kind == 'stage': return gate('n/a', 'stage explainer: no navigation')
    if not P.shots and P.kind != 'edl': return gate('n/a', 'no shot log')
    per = {}
    for s in P.shots:
        if s['kind'] != 'click' or not s['nav']: continue
        l = next((l for l in P.lines if l['start'] <= s['t'] < l['start'] + 0.7 * l['dur']), None)
        if l: per.setdefault(l['id'], []).append(s)
    ev, st = [], 'pass'
    L = {l['id']: l for l in P.lines}
    nn = lambda q: re.sub(r'[^a-z0-9]', '', q.lower())
    def named(c, l):                                  # a word of the click's label is spoken within -2.0..+1.0 s of it
        keys = [nn(w) for w in re.findall(r"[A-Za-z0-9-]+", re.sub(r"^\w+\('|'\)$", '', c['label'] or '')) if len(nn(w)) >= 3]
        near = [nn(w['w']) for w in l.get('words', []) if c['t'] - 2.0 <= w['s'] <= c['t'] + 1.0]
        return any(w.startswith(k[:5]) or (len(w) >= 4 and k.startswith(w)) for w in near for k in keys)
    for lid, cl in per.items():
        what = ', '.join(f"{(c['label'] or 'click')[:40]} @{fmt_t(c['t'])}" + (' [named]' if named(c, L[lid]) else ' [not named]') for c in cl)
        if len(cl) >= 2: ev.append(f'FAIL {lid}: {len(cl)} page changes in the first 70% of the line ({what})'); st = 'fail'
        else: ev.append(f'warn {lid}: one page change inside the line ({what}); fine only if it is on the word that names it'); st = worst(st, 'warn')
    nnav = sum(1 for s in P.shots if s['kind'] == 'click' and s['nav'])
    summ = {'pass': f'{nnav} nav clicks, none inside a line\'s first 70%', 'warn': f'{len(per)} line(s) with a single nav click inside',
            'fail': f"{sum(1 for v in per.values() if len(v) >= 2)} line(s) with a navigation chain"}[st]
    return gate(st, summ, ev)

def g2(P):
    if P.kind == 'stage': return gate('n/a', 'stage explainer: no take')
    counts = {'MISSING': 0, 'OFFSCREEN': 0, 'MISSED': 0, 'LATE': 0}; ev = []; sources = []
    for st in P.take_stems:
        lines = list(dict.fromkeys(P._log_lines(st))); sy = jload(st + '.sync.json') or {}   # .log and .stdout repeat lines
        got = {'MISSING': 0, 'OFFSCREEN': 0, 'MISSED': 0, 'LATE': 0}; summary = None
        for ln in lines:
            m = re.search(r'take done: .*?(\d+) missing(?:, (\d+) offscreen)?(?:, (\d+) clicks > 0.5 s late)?', ln)
            if m: summary = (int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0))
            m = re.search(r'MISSED (\d+) step', ln)
            if m: got['MISSED'] += int(m.group(1)); ev.append(f'{os.path.basename(st)}: {ln.strip()[:140]}')
            for k in ('MISSING', 'OFFSCREEN', 'LATE'):
                if re.match(rf'\s*{k}\b', ln): got[k] += 1; ev.append(f'{os.path.basename(st)}: {ln.strip()[:140]}')
        if summary: got['MISSING'], got['OFFSCREEN'] = max(got['MISSING'], summary[0]), max(got['OFFSCREEN'], summary[1]); got['LATE'] = max(got['LATE'], summary[2])
        if sy: got['MISSING'] = max(got['MISSING'], int(sy.get('missing', 0))); got['OFFSCREEN'] = max(got['OFFSCREEN'], int(sy.get('offscreen', 0)))
        if lines or sy:
            sources.append(os.path.basename(st) + ('.log' if lines else '') + ('+sync' if sy else ''))
            for k in counts: counts[k] += got[k]
    web_nolog = [os.path.basename(st) for st in P.take_stems if not os.path.exists(st + '.sync.json') and not P._log_lines(st)]
    if web_nolog and sources:
        ev.append(f"no take log for web take(s) {', '.join(web_nolog)}: MISSED unknown (keep record_headless output: ... | tee raw/takeN.log)")
    if not sources:
        reh = sorted(glob.glob(os.path.join(P.d, 'raw', '*reh*.log')) + glob.glob(os.path.join(P.d, 'out', 'rehearsal*.log')), key=os.path.getmtime)
        if reh:
            last = [l for l in open(reh[-1], errors='replace').read().splitlines() if l.startswith('rehearsal:')]
            rl = (last[-1].split(';')[0] if last else '?')
            return gate('warn', f'no take log kept; latest {os.path.basename(reh[-1])}: {rl}; MISSED unknown',
                        ['keep the take output: record_headless.mjs ... | tee raw/takeN.log'])
        if web_nolog: return gate('warn', f"no take log kept for {', '.join(web_nolog)}; MISSED unknown", ['keep the take output: record_headless.mjs ... | tee raw/takeN.log'])
        return gate('n/a', 'no take or rehearsal logs in the project')
    s = f"MISSING {counts['MISSING']} / OFFSCREEN {counts['OFFSCREEN']} / MISSED {counts['MISSED']} / LATE {counts['LATE']} (from {', '.join(sources)})"
    st = 'fail' if counts['MISSING'] or counts['OFFSCREEN'] or counts['MISSED'] else ('warn' if counts['LATE'] or web_nolog else 'pass')
    bad = spot_problems(P)
    if bad: ev += ['FAIL ' + b for b in bad]; st = 'fail'; s += f'; {len(bad)} spotlight problem(s)'
    if P.kind == 'desktop' and not any(os.path.exists(x + '.stdout') for x in P.take_stems):
        ev.append('LATE lines are printed to stdout only; keep it (deskdrive.sh take ... | tee raw/takeN.stdout) to count them')
    return gate(st, s, ev)

def spot_problems(P):
    """spotlights the viewer can't read (a highlighted table nobody could see is a wasted beat):
    shown < 2.5 s, or overlapping a fast-forward / jump or a segment that plays faster than real time"""
    out = []
    for sp in (P.cfg or {}).get('spotlights') or []:
        try: a = P.nref(sp['from']); b = P.nref(sp['to']) if sp.get('to') is not None else a + 2.5
        except Exception: continue
        nm = sp.get('label') or (sp.get('find') or ['?'])[0]
        if b - a < 2.5 - 1e-3: out.append(f"spotlight '{nm}' shows {b - a:.1f}s (< 2.5 s at 1x)")
        for sg in getattr(P, 'segs', []) or []:
            lo, hi = max(a, sg['start']), min(b, sg['start'] + sg['len'])
            if hi - lo < 0.05: continue
            if sg.get('_ff'): out.append(f"spotlight '{nm}' ({a:.1f}-{b:.1f}s) overlaps a {'jump' if sg.get('_jump') else 'fast-forward'} ({sg['start']:.1f}-{sg['start'] + sg['len']:.1f}s)")
            elif float(sg.get('speed', 1.0)) > 1.03: out.append(f"spotlight '{nm}' ({a:.1f}-{b:.1f}s) overlaps a segment at x{float(sg['speed']):.2f}")
    return out

def g6(P):
    if P.kind == 'stage': return gate('n/a', 'stage explainer: no live screens')
    ev, st = [], 'pass'
    extra = [x for x in ((P.cfg or {}).get('sensitive') or []) if isinstance(x, str) and x.strip()]
    alts = SENSITIVE + ''.join('|' + re.escape(x) for x in extra); tabs = re.compile(r'\b(?:' + alts + r')\b', re.I)
    # 1. never a secrets / auth / identity / admin / billing screen
    for stem in P.take_stems:
        for ln in P._log_lines(stem):
            m = re.match(r'\s*(\d+)\s+([\d.]+)\s+click -> (\S+) "([^"]*)"', ln)
            if m and tabs.match(m.group(4)): ev.append(f'FAIL clicked "{m.group(4)}" at {m.group(2)}s ({os.path.basename(stem)}): sensitive screen'); st = 'fail'
            mt = re.match(r'\s*(\d+)\s+([\d.]+)\s+typed\b(.*)', ln)
            if mt and SECRET_RX.search(mt.group(3)): ev.append(f'FAIL {os.path.basename(stem)} {mt.group(2)}s: typed text looks like a secret or token'); st = 'fail'
        for s in jload(stem + '.shots.json', []) or []:
            if s.get('kind') == 'click' and tabs.match(s.get('label') or '') and s.get('t', -1) >= 0:
                ev.append(f'FAIL shot log: click on "{s["label"]}" at {s["t"]:.1f}s: sensitive screen'); st = 'fail'
    if P.kind == 'web':
        for tt, code in P.choreo_steps():
            if tt < 0: continue
            m = re.search(r"\(\s*'(" + alts + r")\b", code, re.I)
            if m and re.search(r'click', code): ev.append(f'FAIL choreo {tt:.1f}s clicks {m.group(1)}: {code.strip()[:90]}'); st = 'fail'
            elif m: ev.append(f'note choreo {tt:.1f}s points at "{m.group(1)}" (no click): {code.strip()[:70]}')
            if SENSITIVE_PATH.search(code): ev.append(f'FAIL choreo {tt:.1f}s navigates to a sensitive page: {code.strip()[:90]}'); st = 'fail'
            if SECRET_RX.search(code): ev.append(f'FAIL choreo {tt:.1f}s holds a secret-shaped string (use synthetic data; keys come from the environment)'); st = 'fail'
    for sp in sorted(glob.glob(os.path.join(P.d, 'scenario*.json')) + glob.glob(os.path.join(P.d, '*steps*.json'))):
        try: txt = open(sp, errors='ignore').read()
        except OSError: continue
        if SECRET_RX.search(txt): ev.append(f'FAIL {os.path.basename(sp)} holds a secret-shaped string (use synthetic data; keys come from the environment)'); st = 'fail'
    # 2. redaction only when the user asked
    cfg = P.cfg or {}; asked = bool(cfg.get('user_asked_redaction')); red = []
    if cfg.get('redact'): red.append(f'"redact": "{cfg["redact"]}" in {P.cfg_name}')
    for stem in P.take_stems if P.kind == 'web' else []:
        dc = (jload(stem + '.steps.json', {}) or {}).get('page', {}) if os.path.exists(stem + '.steps.json') else {}
        if dc.get('user_asked_redaction') is True: asked = True
        red += [f'page.{k}' for k in ('hideText', 'hideAfterHeading') if dc.get(k)]
    for sj in sorted(glob.glob(os.path.join(P.d, '*steps*.json'))):
        s = jload(sj, {}) or {}
        if isinstance(s, dict) and s.get('redact') and cfg.get('redact'): red.append(f'{os.path.basename(sj)} redact ({len(s["redact"])} targets)')
    if red and not asked: ev.append('FAIL redaction without "user_asked_redaction": ' + '; '.join(red)); st = 'fail'
    elif red: ev.append('redaction present and declared asked: ' + '; '.join(red))
    # 3. an account / workspace / tenant switcher opened without typing the filter at once (its unfiltered list shows every
    #    customer or tenant name the account can see)
    opened = 0
    for stem in P.take_stems:
        ls = [re.match(r'\s*(\d+)\s+([\d.]+)\s+(.*)', l) for l in P._log_lines(stem)]
        ls = [(float(m.group(2)), m.group(3)) for m in ls if m]
        for i, (t, txt) in enumerate(ls):
            if SWITCHER.search(txt):
                opened += 1; nx = ls[i + 1] if i + 1 < len(ls) else None
                if not (nx and nx[1].startswith('typed') and nx[0] - t <= 1.5):
                    ev.append(f'FAIL {os.path.basename(stem)} {t:.1f}s: account switcher opened, next step is not typing the filter'); st = 'fail'
    if P.kind == 'web':
        steps = [(t, c) for t, c in P.choreo_steps() if t >= 0]
        for i, (t, c) in enumerate(steps):
            if re.search(r"^click\(\w+\('(Switch (account|workspace|team|organi[sz]ation)|(Workspace|Tenant|Organi[sz]ation):)", c, re.I):
                opened += 1; nx = steps[i + 1] if i + 1 < len(steps) else None
                if not (nx and nx[1].startswith('type(') and nx[0] - t <= 2.0):
                    ev.append(f'FAIL choreo {t:.1f}s: account switcher opened without typing the filter'); st = 'fail'
    ev.append(f'account switcher opened {opened}x' + (' (each typed at once)' if st != 'fail' else ''))
    ev.append("eyes: synthetic data only: no real people's personal data, no customer or tenant names, no secrets on screen (not automated)")
    return gate(st, {'pass': 'no sensitive-screen clicks, no secret-shaped text, no undeclared redaction, switcher filtered at once',
                     'fail': 'see evidence'}[st], ev)

def jload_str(s):
    try: return json.loads(s)
    except Exception: return {}

# ---------------------------------------------------------------- render-level checks
def analyse_video(video, tmpd, thr):
    """one decode: scene changes (select gt(scene,0.15)), black stretches, freezes"""
    fc = ("[0:v]fps=15,scale=480:-2,split=3[a][b][c];"
          f"[a]crop=iw:ih*0.86:0:0,select='gt(scene,{thr})',metadata=print:key=lavfi.scene_score[ao];"   # caption band out: a caption block swap is not a scene change
          "[b]blackdetect=d=0.4:pix_th=0.08[bo];"
          "[c]freezedetect=n=-60dB:d=4[co]")
    o = ffmpeg(['-v', 'info', '-i', video, '-filter_complex', fc] + sum((['-map', f'[{x}]', '-an', '-f', 'null', '-'] for x in ('ao', 'bo', 'co')), [])).stderr
    if 'Error' in o and 'pts_time' not in o and 'black' not in o: print('  analyse_video: ffmpeg failed:', o.strip().splitlines()[-1][:200])
    scenes = []; lt = None
    for ln in o.splitlines():
        m = re.search(r'pts_time:([\d.]+)', ln)
        if m: lt = float(m.group(1))
        m = re.search(r'lavfi\.scene_score=([\d.]+)', ln)
        if m and lt is not None: scenes.append((lt, float(m.group(1)))); lt = None
    blacks = [(float(a), float(b)) for a, b in re.findall(r'black_start:([\d.]+) black_end:([\d.]+)', o)]
    fs = [float(x) for x in re.findall(r'freeze_start: ([\d.]+)', o)]; fe = [float(x) for x in re.findall(r'freeze_end: ([\d.]+)', o)]
    freezes = [(a, fe[i] if i < len(fe) else None) for i, a in enumerate(fs)]
    return scenes, blacks, freezes

def analyse_audio(video):
    o = ffmpeg(['-i', video, '-vn', '-af', 'silencedetect=noise=-40dB:d=1.5,loudnorm=print_format=json', '-f', 'null', '-']).stderr
    lj = json.loads(o[o.rindex('{'):o.rindex('}') + 1]) if '{' in o else {}
    ss = [float(x) for x in re.findall(r'silence_start: (-?[\d.]+)', o)]; se = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', o)]
    sil = [(a, se[i] if i < len(se) else None) for i, a in enumerate(ss)]
    return lj, sil

# ---------------------------------------------------------------- frame activity (G4 dead air, G7 freezes, transitions)
ACT_KINDS = ('click', 'typing', 'keystroke', 'scroll', 'camera', 'move', 'agent output', 'fast-forward', 'chip', 'spotlight', 'trigger', 'slide')
def gray_frames(video, a, b, fps=30, w=240, crop=0.86):
    """gray frames of the render's picture area (top `crop` of the frame: the caption band is not screen activity)"""
    import numpy as np
    h0 = 136 if w == 240 else int(w * 9 / 16)
    raw = ffrun(['ffmpeg', '-nostdin', '-v', 'error', '-ss', f'{max(0, a):.3f}', '-i', video, '-t', f'{max(0.05, b - a):.3f}',
                          '-vf', f'fps={fps},scale={w}:{h0},format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
    n = w * h0; k = len(raw) // n
    if not k: return None, []
    arr = np.frombuffer(raw[:k * n], dtype=np.uint8).reshape(k, h0, w)[:, :int(h0 * crop), :].astype(np.int16)
    return arr, [max(0, a) + i / fps for i in range(k)]

def diffs(arr, thr=12):
    import numpy as np
    if arr is None or len(arr) < 2: return []
    return [0.0] + list((np.abs(arr[1:] - arr[:-1]) > thr).mean(axis=(1, 2)))

def active_cause(t, causes):
    return any(c[0] <= t <= c[1] and c[3] == 'strong' and any(k in c[2].lower() for k in ACT_KINDS) for c in causes)

def dead_run(video, a, b, causes, fps=10):
    """longest stretch in [a, b] with no visible change (frame diff) and no click / typing / scroll / camera / cursor move"""
    arr, ts = gray_frames(video, a, b, fps=fps); d = diffs(arr); run = best = 0.0
    for t, x in zip(ts, d):
        if x > 0.002 or active_cause(t, causes): run = 0.0
        else: run += 1 / fps; best = max(best, run)
    return best

def g3(scenes, causes, joins, dur):
    ev = []; st = 'pass'
    for j in joins:
        if j['transition'] == 'app-switch': ev.append(f"join {j['i']}: declared app-switch (slide)"); continue
        if j['transition'] == 'section': ev.append(f"join {j['i']}: declared section change (0.25 s dissolve; similarity {j['sim']:.2f})"); continue
        ok = j['sim'] >= 0.95; st = worst(st, 'pass' if ok else 'fail')
        ev.append(f"{'ok' if ok else 'FAIL'} join {j['i']} {j['a']} -> {j['b']}: similarity {j['sim']:.3f} (>= 0.95)")
    unexplained, weak, late, ok = [], [], [], []
    for t, sc in scenes:
        if t > dur - 0.2: continue
        hit = [c for c in causes if c[0] <= t <= c[1]]
        strong = [c for c in hit if c[3] == 'strong']
        if strong: ok.append(f'ok {fmt_t(t)} ({sc:.2f}) <- {strong[0][2]}'); continue
        if hit: weak.append((t, sc, hit[0][2])); continue
        near = [c for c in causes if c[0] <= t <= c[1] + 1.5 and 'click' in c[2]]
        (late if near else unexplained).append((t, sc, near[0][2] if near else ''))
    for t, sc, why in unexplained: ev.append(f'FAIL change at {fmt_t(t)} (score {sc:.2f}): no click, keystroke, chip, slide or camera move explains it')
    for t, sc, why in late: ev.append(f'warn change at {fmt_t(t)} (score {sc:.2f}): 1.5-3 s after "{why}" (page still loading under the voice?)')
    for t, sc, why in weak: ev.append(f'warn change at {fmt_t(t)} (score {sc:.2f}): only a weak cause: {why}')
    T = int(dur * 10)
    if T:                                             # how discriminating this was: share of the render some cause excuses
        cov = sum(1 for i in range(T) if any(c[0] <= i / 10 <= c[1] and c[3] == 'strong' for c in causes)) / T
        ev.append(f'cause windows cover {cov:.0%} of the render (a change in the other {1 - cov:.0%} would fail)')
    ev += ok
    if unexplained: st = 'fail'
    elif late or weak: st = worst(st, 'warn')
    explained = len([1 for t, _ in scenes if t <= dur - 0.2]) - len(unexplained) - len(late) - len(weak)
    summ = f'{len(scenes)} scene changes: {explained} caused, {len(late)} late, {len(weak)} weak, {len(unexplained)} unexplained' + \
           (f'; {len(joins)} join(s)' if joins else '')
    return gate(st, summ, ev)

def g4(lj, sil, lines, causes=(), video=None):
    if not lj: return gate('fail', 'no audio stream / loudness not measurable')
    I, TP = float(lj['input_i']), float(lj['input_tp']); ev = [f'integrated {I:.1f} LUFS, true peak {TP:.1f} dBTP, LRA {float(lj["input_lra"]):.1f}']
    st = 'pass' if abs(I + 16) <= 1.0 and TP <= -1.0 else 'fail'
    beats = {}
    for l in lines:
        beats.setdefault(l.get('_scene', '') + l.get('beat', ''), []).append(l)
    # a beat's speech runs from its first line's start to its last word's START + 0.3 s (ElevenLabs end stamps of a final
    # word run past the audible end, so silencedetect starts earlier than the timeline says)
    def speech_end(l): return (l['words'][-1]['s'] + 0.3) if l.get('words') else l['start'] + l['dur']
    spans = sorted((min(l['start'] for l in v), max(speech_end(l) for l in v)) for v in beats.values())
    # dead air, not silence: a pause > 1.5 s inside a beat is fine while the screen visibly changes (a click and its page,
    # typing, a scroll, a camera move, the cursor travelling); it fails only when > 1.5 s of it is silent AND still
    # (V3/V5: navigation gaps the desktop recipe asks for failed the old silence rule)
    for a, b in sil:
        if b is None: continue
        for s0, e0 in spans:
            lo, hi = max(a, s0), min(b, e0)
            if hi - lo <= 1.5: continue
            dr = dead_run(video, lo, hi, causes) if video else hi - lo
            if dr > 1.5: ev.append(f'FAIL {dr:.1f}s dead air (silent and nothing moving) in a {hi - lo:.1f}s pause at {fmt_t(lo)}'); st = 'fail'
            else: ev.append(f'ok {hi - lo:.1f}s pause at {fmt_t(lo)}: the screen is changing (longest still stretch {dr:.1f}s)')
    return gate(st, f'{I:.1f} LUFS (-16 +-1), TP {TP:.1f} dBTP (<= -1), no dead air > 1.5 s' + ('' if st == 'pass' else '; see evidence'), ev)

def g5(caps, src, fmt='16x9', safe=()):
    """format-aware: box/stroke blocks <= 42 (16:9) / 26 (9:16) / 30 chars, >= 1.2 s; pops 1-4 words, <= 26 chars, >= 0.25 s;
    plus the engine's safe-zone lint for stage videos (text outside the safe box is covered by platform UI on shorts)"""
    ev, st = [], 'pass'
    if caps:
        pops = [c for c in caps if c.get('mode') == 'pop']; blocks = [c for c in caps if c.get('mode') != 'pop']
        lim = lambda c: CAPLIM.get(c.get('mode') or 'box', CAPLIM['box']).get(fmt, 42)
        long_ = [c for c in caps if len(c['cap']) > lim(c)]
        short = [c for c in blocks if c['b'] - c['a'] < 1.2 - 1e-3] + [c for c in pops if c['b'] - c['a'] < 0.25 - 1e-3]
        wordy = [c for c in pops if c.get('words', 1) > 4 or (c.get('words', 2) < 2 and not c.get('lone'))]
        ev.append(f'{len(caps)} blocks from {src}; limits for {fmt}: ' + ', '.join(sorted({f"{c.get('mode') or 'box'} <= {lim(c)} chars" for c in caps})))
        ev += [f"FAIL {len(c['cap'])} chars (> {lim(c)}) at {fmt_t(c['a'])}: {c['cap'][:70]}" for c in long_[:12]]
        ev += [f"FAIL {c['b'] - c['a']:.2f}s on screen at {fmt_t(c['a'])}: {c['cap'][:60]}" for c in short[:12]]
        ev += [f"warn pop of {c.get('words')} word(s) at {fmt_t(c['a'])}: {c['cap'][:40]} (aim 2-4)" for c in wordy[:8]]
        if long_ or short: st = 'fail'
        elif wordy: st = 'warn'
        summ = f'{len(caps)} blocks ({fmt}), {len(long_)} over the limit, {len(short)} too short'
    else:
        summ = 'no captions'; st = 'n/a' if not safe else 'pass'
    for x in safe[:12]: ev.append('FAIL ' + x); st = 'fail'
    if safe: summ += f'; {len(safe)} element(s) outside the {fmt} safe box'
    ev.append('eyes: captions never over the focal UI (see review_frames.png)')
    return gate(st, summ, ev)

def card_grounds(video, dur, tmpd):
    """Cards inherit the ground (a black closing card after a light or brand-coloured video reads as a different video): the
    first and the last frame (intro / closing card) may not be ink when the body's ground (frame corner, at 25/50/75%) is
    light or the brand frame colour. ink = the brand's ink colour (or any near-black neutral)."""
    from PIL import Image
    def corner(t):
        p = frame_png(video, t, tmpd, 'gnd')
        if not p: return None
        im = Image.open(p).convert('RGB'); w, h = im.size; px = im.crop((8, 8, 48, 48)).resize((1, 1)).getpixel((0, 0))
        return 0.2126 * px[0] / 255 + 0.7152 * px[1] / 255 + 0.0722 * px[2] / 255, px
    ik = INK_RGB
    ink = lambda px: (max(px) < 70 and max(px) - min(px) < 30) or sum(abs(a_ - b_) for a_, b_ in zip(px, ik)) < 36   # near-black / the brand ink; the frame colour is not ink
    body = [corner(dur * f) for f in (0.25, 0.5, 0.75)]; body = [b[1] for b in body if b]
    if not body or sum(ink(px) for px in body) >= 2: return []          # a dark video may close on ink
    out = []
    for nm, t in (('first frame (intro)', 0.3), ('last frame (closing card)', max(0, dur - 0.3))):
        c = corner(t)
        if c and ink(c[1]): out.append(f'FAIL {nm} is ink (rgb {c[1]}) while the body ground is {body[len(body) // 2]}: cards inherit the ground (cards.py ground=, base.css --card-dark)')
    return out

def magenta_frames(video):
    """[(t, share)] frames whose picture is > 5% sync-flash magenta (a sync flash that reaches the picture reads as a glitch)"""
    raw = ffrun(['ffmpeg', '-nostdin', '-v', 'error', '-i', video, '-vf', 'fps=10,scale=64:36', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    import numpy as np
    n = 64 * 36 * 3; k = len(raw) // n
    if not k: return []
    a = np.frombuffer(raw[:k * n], dtype=np.uint8).reshape(k, 36 * 64, 3).astype(np.int16)
    m = ((a[..., 0] > 200) & (a[..., 2] > 200) & (a[..., 1] < 90)).mean(axis=1)
    return [(i / 10, float(m[i])) for i in range(k) if m[i] > 0.05]

def reel_holds(video, beats, dur, lim=2.05, fps=10, w=480, px=30):
    """[(a, b)] stretches > lim s with no visible frame change, up to the closing beat's start (its card may hold).
    A change = >= px pixels moving > 12 grey levels at 480 px wide: a stage render is noise-free (a settled frame changes 0
    pixels), and the 0.2%-of-frame dead-air threshold missed real beat motion (r3: an underline drawing under the hook word,
    60-130 px; a cursor glide, ~55 px; a node lighting, 120-180 px)."""
    import numpy as np
    end = beats[-1]['start'] if beats else dur
    arr, ts = gray_frames(video, 0, end, fps=fps, w=w); out = []; a = None
    d = [0] + list((np.abs(arr[1:] - arr[:-1]) > 12).sum(axis=(1, 2))) if arr is not None and len(arr) > 1 else []
    for t, x in zip(ts + [end], d + [px]):
        if x >= px or t >= end:
            if a is not None and t - a > lim: out.append((a, t))
            a = None
        elif a is None: a = max(0.0, t - 1 / fps)
    return out

def g7(video, dur, expected, blacks, freezes, holds, causes=(), magenta=()):
    ev = []; st = 'pass'
    if magenta: ev.append(f"FAIL magenta (sync flash) on screen at {', '.join(fmt_t(t) for t, _ in magenta[:6])} (up to {max(x for _, x in magenta):.0%} of the picture)"); st = 'fail'
    vd, ad = probe_dur(video, 'v:0'), probe_dur(video, 'a:0')
    if dur is None or dur < 3: return gate('fail', f'render unreadable or too short ({dur})')
    ev.append(f'file {dur:.2f}s (video {vd}, audio {ad}), expected ~{expected:.2f}s from the timeline')
    if vd and ad and abs(vd - ad) > 0.5: ev.append(f'FAIL video and audio lengths differ by {abs(vd - ad):.2f}s (hung or cut render)'); st = 'fail'
    if expected and abs(dur - expected) > 5: ev.append(f'FAIL length off the timeline by {dur - expected:+.1f}s'); st = 'fail'
    elif expected and abs(dur - expected) > 1.0: ev.append(f'warn length off the timeline by {dur - expected:+.1f}s'); st = worst(st, 'warn')
    for a, b in blacks: ev.append(f'FAIL black {fmt_t(a)}-{fmt_t(b)}'); st = 'fail'
    for a, b in freezes:
        b2 = b if b is not None else dur
        if b2 >= dur - 0.5 and b2 - a < 8: continue                 # the final hold
        # a stretch is frozen only where the frame AND the shot log are still: the post-drawn desktop cursor (18x22 px in a
        # 2560 px frame) is below freezedetect's noise floor (V3 F17), and declared holds (intro/closing cards, held EDL ranges)
        # are frozen on purpose
        n = int((b2 - a) * 10); run = best = 0.0
        for i in range(n):
            t = a + i / 10
            if any(x <= t <= z for x, z, _ in holds) or active_cause(t, causes): run = 0.0
            else: run += 0.1; best = max(best, run)
        if best > 4: ev.append(f'warn frozen {fmt_t(a)}-{fmt_t(b2)} ({b2 - a:.1f}s; {best:.1f}s with no hold, cursor move or other activity)'); st = worst(st, 'warn')
    return gate(st, f'{dur:.1f}s, {len(blacks)} black, {len(freezes)} freeze(s) >= 4 s' + ('' if st == 'pass' else '; see evidence'), ev)

# ---------------------------------------------------------------- craft: cursor and transitions (measured)
# Thresholds come from the round-1 battle-test renders (2026-10-17; references/review.md "Craft metrics" has the numbers).
CUR_PEAK_MAX = 3000      # px/s (CSS px) peak cursor speed; round 1 legacy moves reached 4000-6000 on long hops
CUR_DWELL_MIN = 0.25     # s on the target before a click; legacy web clicks dwelt 0.1 s
CUR_WHIP_D = 600         # px: a hop this long must take >= 0.8 s (distance-scaled), else it whips
CUR_MOVES_MAX = 20       # cursor moves (incl. click travel) per minute of narration
POP_FRAC = 0.08          # largest one-frame change (share of the framed 1080p picture) that counts as a pop
ABRUPT_FRAC = 0.12       # a caused change that pops this hard fails G8 (round 1 hard swaps: 0.12-0.15; soft: <= 0.07)
JUMP_FRAC = 0.40         # vertical shift of this share of the page height within 0.4 s = a jump scroll

def cursor_metrics(P):
    """from the shot log (the cursor follows it exactly): per move its distance, duration, peak speed; per click the
    dwell on target. Legacy logs (no dur/pt) use the old motion model: 0.7 s ease-out, 0.1 s dwell (web)."""
    if P.kind not in ('web', 'desktop') or not P.shots: return None
    ev = [s for s in P.shots if s['kind'] in ('move', 'aim', 'click')]
    pos = None; moves = []; dwells = []; wander = []; last_aim = None
    nn = lambda q: re.sub(r'[^a-z0-9]', '', q.lower())
    def at(s):
        if s.get('pt'): return s['pt']
        b = s.get('target')
        if not b: return None
        return [b[0] + (min(40, b[2] / 2) if s['kind'] == 'click' else b[2] / 2), b[1] + b[3] / 2]
    for i, s in enumerate(ev):
        p = at(s)
        if p is None: continue
        if s['kind'] in ('move', 'aim') or (s['kind'] == 'click' and P.kind == 'web'):
            if pos is not None:
                d = ((p[0] - pos[0]) ** 2 + (p[1] - pos[1]) ** 2) ** 0.5
                if d > 4:
                    T = float(s.get('travel') or s.get('dur') or 0.7); k = 2.77 if (P.kind == 'web' and s.get('legacy')) else 3.0
                    moves.append({'t': s['t'], 'd': d, 'T': T, 'peak': k * d / T, 'kind': s['kind']})
            pos = p
        if s['kind'] == 'aim': last_aim = s
        if s['kind'] == 'click':
            if P.kind == 'web': dwells.append(float(s.get('dwell') if s.get('dwell') is not None else 0.1))
            elif last_aim is not None: dwells.append(max(0.0, s['t'] - (last_aim['t'] + float(last_aim.get('dur') or 0.7))))
        if s['kind'] == 'move':
            follow = any(x['kind'] == 'click' and 0 < x['t'] - s['t'] < 2.5 for x in ev[i + 1:i + 3])
            keys = [nn(w) for w in re.findall(r"[A-Za-z0-9.-]+", (s.get('label') or '') + ' ' + (s.get('named') or '')) if len(nn(w)) >= 3]   # '0.1.0' stays one word
            near = [nn(w['w']) for l in P.lines for w in l.get('words', []) if s['t'] - 2.5 <= w['s'] <= s['t'] + 1.5]
            # the caption is the written form of what is said ("see-sat" -> CSAT, "zero point one" -> 0.1.0)
            near += [nn(w) for l in P.lines if l['start'] - 2.5 <= s['t'] <= l['start'] + l['dur'] + 1.5 for w in re.findall(r"[A-Za-z0-9.-]+", l.get('cap', ''))]
            named = any(w.startswith(k[:5]) or (len(w) >= 4 and k.startswith(w)) for w in near for k in keys)
            if not follow and not named and keys: wander.append(f"{fmt_t(s['t'])} {(s.get('label') or '')[:30]}")
    mins = max(1e-6, (P.lines[-1]['start'] + P.lines[-1]['dur'] - P.lines[0]['start']) / 60) if P.lines else 1
    return {'moves': len(moves), 'moves_per_min': round(len(moves) / mins, 1),
            'peak_speed': round(max((m['peak'] for m in moves), default=0)), 'median_peak': round(statistics.median([m['peak'] for m in moves])) if moves else 0,
            'whips': [f"{fmt_t(m['t'])} {m['d']:.0f}px in {m['T']:.2f}s" for m in moves if m['d'] >= CUR_WHIP_D and m['T'] < 0.8],
            'fast': [f"{fmt_t(m['t'])} {m['peak']:.0f}px/s" for m in moves if m['peak'] > CUR_PEAK_MAX],
            'dwell_min': round(min(dwells), 2) if dwells else None, 'short_dwells': sum(1 for d in dwells if d < CUR_DWELL_MIN), 'clicks': len(dwells),
            'wander': wander}

def row_shift(a, b, maxs):
    """vertical shift (rows) that best maps frame a onto frame b, by row-mean profiles; 0 when no shift explains it"""
    import numpy as np
    pa, pb = a.mean(axis=1), b.mean(axis=1); H = len(pa); best, bs = np.abs(pa - pb).mean(), 0
    for sh_ in range(-maxs, maxs + 1, 2):
        if sh_ == 0: continue
        x = np.abs(pa[max(0, sh_):H + min(0, sh_)] - pb[max(0, -sh_):H - max(0, sh_)]).mean()
        if x < best * 0.6: best, bs = x, sh_
    return bs

def transition_metrics(video, events):
    """per caused change (click, scroll): the render's frame-difference profile. pop = the largest one-frame change in
    0.6 s after it (share of the picture); stages = separate bursts of change within 1.3 s (skeleton, then content);
    jump = a vertical shift > JUMP_FRAC of the page in 0.4 s."""
    out = []
    for t, label in events:
        arr, ts = gray_frames(video, t - 0.1, t + 1.3); d = diffs(arr)
        if len(d) < 10: continue
        i0 = next((i for i, x in enumerate(ts) if x >= t), 0); w6 = d[i0:i0 + 19]
        pk = max(range(len(w6)), key=lambda i: w6[i]) if w6 else 0; pop = w6[pk] if w6 else 0
        nb = max([w6[j] for j in (pk - 1, pk + 1) if 0 <= j < len(w6)] or [0])
        onef = pop >= POP_FRAC and nb < pop / 3
        bursts = 0; calm = 3
        for x in d[i0:]:
            if x > 0.02:
                if calm >= 3: bursts += 1
                calm = 0
            elif x < 0.005: calm += 1
        H = arr.shape[1]; jump = 0
        for i in range(i0, len(arr) - 12, 3):
            sh_ = abs(row_shift(arr[i], arr[i + 12], int(H * 0.8)))
            jump = max(jump, sh_ / H)
        out.append({'t': t, 'label': label, 'pop': round(float(pop), 3), 'one_frame': bool(onef), 'stages': bursts, 'jump': round(float(jump), 2)})
    return out

def g8(trans):
    if trans is None: return gate('n/a', 'no clicks or scrolls to judge')
    ev, st = [], 'pass'
    for x in trans:
        tag = []
        # a pop is ONE frame of change with calm neighbours; a smooth scroll or a dissolve changes as much per frame but over
        # many frames (eased 370 px scrolls read 12-14% per frame and failed as "abrupt")
        if x['pop'] >= ABRUPT_FRAC and x['one_frame']: tag.append(f"ABRUPT: {x['pop']:.0%} of the picture changes in one frame"); st = 'fail'
        elif x['pop'] >= POP_FRAC and x['one_frame']: tag.append(f"pop {x['pop']:.0%} in one frame"); st = worst(st, 'warn')
        if x['stages'] >= 2: tag.append(f"{x['stages']}-stage paint"); st = worst(st, 'warn')
        if x['jump'] >= JUMP_FRAC: tag.append(f"jump scroll {x['jump']:.0%} of the page in 0.4 s"); st = worst(st, 'warn')
        ev.append(f"{'FAIL' if 'ABRUPT' in ' '.join(tag) else ('warn' if tag else 'ok')} {fmt_t(x['t'])} {x['label'][:36]}: " + (', '.join(tag) or f"soft (largest one-frame change {x['pop']:.0%})"))
    n_ab = sum(1 for e in ev if e.startswith('FAIL')); n_w = sum(1 for e in ev if e.startswith('warn'))
    return gate(st, f'{len(trans)} caused changes: {n_ab} abrupt, {n_w} rough (pop / multi-stage / jump scroll)', ev)

def craft(lines, cams, total):
    out = {}
    w = []
    for l in lines:
        n = len(l.get('words') or l['cap'].split())
        if l['dur'] > 0 and n >= 6: w.append((l['id'], round(60 * n / l['dur']), n))
    if w:
        out['wpm_median'] = statistics.median(x[1] for x in w)
        out['wpm_outside_135_180'] = [f'{i}: {v} wpm ({n} words)' for i, v, n in w if not 135 <= v <= 180]
    # the pace a listener hears: words over each beat's span, pauses between its lines included (Kokoro at 1.0 reads a
    # 6-word line at 200+ wpm and a 19-word line at ~150; the pauses set the pace)
    bt = {}
    for l in lines: bt.setdefault(l.get('_scene', '') + l.get('beat', l['id'].rsplit('_', 1)[0]), []).append(l)
    bw = [round(60 * sum(len(l.get('words') or l['cap'].split()) for l in v) / max(0.5, max(l['start'] + l['dur'] for l in v) - min(l['start'] for l in v))) for v in bt.values() if sum(len(l.get('words') or l['cap'].split()) for l in v) >= 8]
    if bw: out['wpm_beat_median'] = statistics.median(bw); out['wpm_beats'] = bw
    srt = sorted(lines, key=lambda l: l['start']); gaps = [(b['start'] - (a['start'] + a['dur']), a['id'], b['id']) for a, b in zip(srt, srt[1:])]
    if gaps:
        g = max(gaps); out['longest_gap'] = f'{g[0]:.2f}s between {g[1]} and {g[2]}'
    if cams is not None:
        import camera as _cam                         # drifts (slow monotonic zooms) are not pushes (one test video's 15 "pushes" were 10 + drifts)
        mv = _cam.moves(sorted(cams)); pushes = sum(1 for m in mv if m['kind'] == 'push')
        out['zoom_pushes'] = pushes; out['zoom_pushes_per_min'] = round(pushes / max(1e-6, total / 60), 2)
        out['camera_moves_per_min'] = round(len(mv) / max(1e-6, total / 60), 2)
        out['zoom_note'] = 'pushes and moves exclude drifts; aim <= 4 moves/min (3 on terminal), no in-out within 10 s'
    else: out['zoom_pushes'] = 'n/a (no camera plan)'
    return out

# ---------------------------------------------------------------- camera calm (G9), clipped text (G10), legibility
CAM_CAP = {'terminal': 3.0, 'spotlights': 3.0}       # moves per minute; anything else 4 (critic.md Camera caps)
def g9(spans, total):
    """spans: [{keys (render time), mode, VW, VH, spots: [{a, b, box, label_box}] (render time), dur}] one per camera"""
    import camera as _cam
    if not spans: return gate('n/a', 'no camera plan'), {}
    ev, st, info = [], 'pass', {'moves': 0, 'pushes': 0, 'drift_only': True}
    for sp in spans:
        keys = sp['keys']
        if sp.get('elems') is not None:               # stage: each data-cam element is its own camera (a scene change is not a pull)
            mv = sorted((m_ for el in sp['elems'] for m_ in _cam.moves(el)), key=lambda m_: m_['t0']); ff = [f for el in sp['elems'] for f in _cam.flip_flops(_cam.moves(el))]
        else: mv = _cam.moves(keys); ff = _cam.flip_flops(mv)
        mins = max(1e-6, sp['dur'] / 60); rate = len(mv) / mins
        cap = CAM_CAP.get(sp['mode'], 6.0 if (sp['mode'] == 'stage' and sp['dur'] < 60) else 4.0)   # shorts: a push per 3-s scene is the motion
        info['moves'] += len(mv); info['pushes'] += sum(1 for m in mv if m['kind'] == 'push'); info['drift_only'] &= not mv
        tag = f"{sp['name']} ({sp['mode']} camera): {len(mv)} move(s) in {sp['dur']:.0f}s = {rate:.1f}/min (cap {cap:.0f})"
        if rate > cap + 1e-6: ev.append('FAIL ' + tag); st = 'fail'
        else: ev.append('ok ' + tag)
        for a, b in ff: ev.append(f"FAIL {sp['name']}: push and pull within 10 s at {fmt_t(a)}-{fmt_t(b)} (in-out)"); st = 'fail'
        # terminal footage holds one full framing (repeated pushes on a terminal read as abrupt zooming): one push is a
        # warning, more than one fails, and any push under 1.2 s fails
        if sp['mode'] in ('terminal', 'spotlights'):
            tp = [m for m in mv if m['kind'] == 'push']
            for m in tp:
                if m['t1'] - m['t0'] < 1.2 - 1e-3: ev.append(f"FAIL {sp['name']}: terminal push {fmt_t(m['t0'])}-{fmt_t(m['t1'])} is abrupt ({m['t1'] - m['t0']:.1f} s < 1.2 s)"); st = 'fail'
            if len(tp) > 1: ev.append(f"FAIL {sp['name']}: {len(tp)} pushes on terminal footage (hold one framing; light lines with spotlights instead)"); st = 'fail'
            elif tp: ev.append(f"warn {sp['name']}: a push on terminal footage at {fmt_t(tp[0]['t0'])} (prefer one held framing)"); st = worst(st, 'warn')
        if sp['mode'] == 'stage': continue
        for q in sp.get('spots', []):
            for t_ in [q['a'] + (q['b'] - q['a']) * k / 6 for k in range(7)]:
                r = _cam.view_rect(_cam.view_at(keys, t_), sp['VW'], sp['VH']); cut = None
                for nm, bb in (('block', q['box']), ('label', q.get('label_box'))):
                    if bb and (bb[0] < r[0] - 1 or bb[1] < r[1] - 1 or bb[0] + bb[2] > r[2] + 1 or bb[1] + bb[3] > r[3] + 1): cut = nm; break
                if cut: ev.append(f"FAIL {sp['name']}: the view cuts spotlight '{q.get('label') or '?'}' ({cut}) at {fmt_t(t_)}"); st = 'fail'; break
    n = sum(len(sp.get('spots', [])) for sp in spans)
    return gate(st, f"{info['moves']} camera move(s), {info['pushes']} push(es); {n} spotlight(s) checked against the view" + ('' if st == 'pass' else '; see evidence'), ev), info

_OCR = os.path.expanduser('~/.cache/video-creation-skills/ocr_find')
_ocr_why = None
def ocr_missing():
    """'' when the OCR helper is usable (built on first use), else why not. swiftc is optional (doctor.sh): without it the
    OCR gates are n/a, never a crash and never a pass on zero text lines"""
    global _ocr_why
    if _ocr_why is None:
        src, err = os.path.join(E, 'ocr_find.swift'), ''
        if not os.path.exists(_OCR) or os.path.getmtime(_OCR) < os.path.getmtime(src):
            os.makedirs(os.path.dirname(_OCR), exist_ok=True)
            try: err = sh(['swiftc', '-O', '-o', _OCR, src]).stderr.strip()
            except OSError: err = 'swiftc not found'
        _ocr_why = '' if os.path.exists(_OCR) else f"OCR unavailable ({(err.splitlines() or ['ocr_find did not build'])[0][:120]}): needs macOS and the Xcode command line tools"
    return _ocr_why

def ocr_all(png):
    if ocr_missing(): return []
    try: return json.loads(sh([_OCR, png, '--all']).stdout or '{}').get('lines', [])
    except Exception: return []

def clipped_lines(png, lines=None):
    """OCR'd text lines cut by an edge: the frame edge, or a straight container edge (crop window, card, framed page:
    a colour boundary running 2 line-heights above and below the line) that the line's box touches with ink against it.
    Calibrated on test renders: catches left-aligned pushes, crops and 1.4x framings."""
    import numpy as np
    from PIL import Image
    lines = ocr_all(png) if lines is None else lines
    rgb = np.asarray(Image.open(png).convert('RGB'), dtype=np.int16); im = rgb.mean(axis=2); H, W = im.shape; out = []
    for l in lines:
        x, y, w, h = l['box']; t = l['text'].strip()
        if h < 9 or len(t) < 3: continue
        # an icon column (an app sidebar inside framed footage) OCRs as lone glyphs ("B G 2"); cut text keeps a fragment of
        # >= 2 letters ("he pick, and why"), so a line of single characters is not a text line 
        if not re.search(r'[A-Za-z]{2}', t): continue
        # the same column can merge into one tall, narrow box ("3E m go", 11x61 px): a text line, cut or whole, is wider
        # than it is tall, so a box over 3x taller than wide with several glyph rows is an icon stack, not a line
        if h > 3 * w and h > 30: continue
        x1, y1 = x + w, y + h; tol = max(3, int(h * 0.25))
        if x <= 2: out.append((t, 'frame left', l['box'])); continue
        if x1 >= W - 3: out.append((t, 'frame right', l['box'])); continue
        if y <= 1 or y1 >= H - 2: out.append((t, 'frame edge', l['box'])); continue
        ra, rb = max(0, y - 2 * h), min(H, y1 + 2 * h)
        def vedge(c0, c1):
            for c in range(max(1, c0), min(W - 2, c1)):
                if (np.abs(rgb[ra:rb, c + 1] - rgb[ra:rb, c - 1]).max(axis=1) > 22).mean() > 0.85: return c
            return None
        def ink(c0, c1):
            band = im[y:y1, max(0, c0):min(W, c1)]
            return band.size > 0 and (np.abs(band - np.median(band)) > 40).mean() > 0.04
        c = vedge(x - tol, x + 2)
        if c is not None and ink(c + 1, c + 1 + tol): out.append((t, 'left edge', l['box'])); continue
        c = vedge(x1 - 2, x1 + tol)
        if c is not None and ink(c - tol, c): out.append((t, 'right edge', l['box']))
    return out

def frame_png(video, t, tmpd, tag):
    p = os.path.join(tmpd, f'{tag}_{t:.2f}.png')
    if not os.path.exists(p): sh(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{max(0, t):.3f}', '-i', video, '-frames:v', '1', p])
    return p if os.path.exists(p) else None

STOPW = set('the a an and or of to in on at for with by is it its this that from your our their you we they be are was were as so then than into out up not no all any each every one two'.split())
def g10_and_legibility(video, lines, times, tmpd, dur):
    """OCR the frame at 75% of every narration line plus `times` (camera framings): G10 clipped text, and the measured
    height (OCR line box ~ font size) of the text each line names, as % of the short side"""
    if ocr_missing(): return gate('n/a', ocr_missing()), {}
    try: vw, vh = [int(x) for x in sh(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', video]).stdout.strip().split(',')[:2]]
    except Exception: vw, vh = 1920, 1080
    short = min(vw, vh); pts = [(l['start'] + 0.75 * l['dur'], l) for l in lines if not l.get('spoken_over')] + [(t, None) for t in times]
    pts = [(t, l) for t, l in pts if 0.2 < t < dur - 0.2]
    def one(tl):
        t, l = tl; p = frame_png(video, t, tmpd, 'g10')
        if not p: return t, l, [], []
        ls = ocr_all(p); return t, l, ls, clipped_lines(p, ls)
    with ThreadPoolExecutor(4) as ex: res = list(ex.map(one, pts))
    ev, st, seen, named = [], 'pass', set(), []
    nn = lambda q: re.sub(r'[^a-z0-9]', '', q.lower())
    def moving(t, box):
        # text crossing an edge while it moves is a transition (a page sliding out, a tile's own app switch), not a cut:
        # compare the line's box 0.2 s later (a page sliding out under a named word moved its box)
        try:
            import numpy as np
            from PIL import Image
            q0, q1 = frame_png(video, t, tmpd, 'g10'), frame_png(video, t + 0.2, tmpd, 'g10m')
            if not (q0 and q1): return False
            x, y, w, h = box; pad = max(8, h)
            a0 = np.asarray(Image.open(q0).convert('L'), dtype=np.int16); a1 = np.asarray(Image.open(q1).convert('L'), dtype=np.int16)
            ys, xs = slice(max(0, y - pad), y + h + pad), slice(max(0, x - pad), x + w + pad)
            return float((np.abs(a0[ys, xs] - a1[ys, xs]) > 24).mean()) > 0.08
        except Exception: return False
    for t, l, ls, cl in res:
        for txt, side, box in cl:
            k = (round(t), txt[:20])
            if k in seen: continue
            seen.add(k)
            if moving(t, box): ev.append(f"note {fmt_t(t)}: '{txt[:48]}' at the {side} is moving (a transition), not counted"); continue
            ev.append(f"FAIL {fmt_t(t)}: '{txt[:48]}' cut at the {side} (box {box})"); st = 'fail'
        if l is None: continue
        stem = lambda w: nn(w)[:5]                      # "answer" names "answers", "metric" names "Metrics"
        words = {stem(w) for w in re.findall(r"[A-Za-z0-9.%-]+", (l.get('say') or '') + ' ' + l.get('cap', '')) if len(nn(w)) >= 4 and w.lower() not in STOPW}
        cap_y = vh * (0.86 if vw >= vh else 0.80)       # the caption band is not on-screen UI
        hits = [b['box'][3] for b in ls if b['box'][1] < cap_y and words & {stem(w) for w in re.findall(r"[A-Za-z0-9.%-]+", b['text']) if len(nn(w)) >= 4}]
        if hits: named.append((t, l['id'], max(hits) / short * 100, min(hits) / short * 100))
    n_cl = sum(1 for e in ev if e.startswith('FAIL'))
    g = gate(st, f'{len(res)} frames OCR\'d, {n_cl} clipped text line(s)', ev[:30])
    leg = {'frames': len(res), 'named_lines': len(named)}
    if named:
        best = sorted(x[2] for x in named)
        leg.update(named_min_pct=round(best[0], 2), named_median_pct=round(statistics.median(best), 2),
                   under_2_6=[f"{fmt_t(t)} {i}: {mx:.1f}%" for t, i, mx, mn in named if mx < 2.6],
                   note='named = the largest OCR line on screen sharing a content word with the narration line; OCR box height ~ font size; caption band excluded')
    return g, leg

# ---------------------------------------------------------------- G11 text stability (sub-pixel jitter reads as shaky text)
JIT_FRAME = 0.002        # a frame "changes" a text box when > 0.2% of its pixels move by > 24 grey levels ...
JIT_BINS = 0.5           # ... spread over >= half of the box's 8 column bins (a cursor passing over a line touches 1-2)
JIT_SECOND = 0.4         # a text box is unstable for a second when >= 40% of that second's frames change it
JIT_FAIL, JIT_WARN = 3, 1  # unstable box-seconds: >= 3 fail, 1-2 warn. Calibrated on test renders (scene .kb drift)
                         # 144 of 310 box-seconds; the same page with the drift off: 0 (pixel-identical text)
def g11_text_stability(video, tmpd, idle=()):
    """OCR the render once a second (caption band excluded). A text line whose words and box (within 4 px) are the same at
    both ends of a second should be pixel-still in between: count the frames where its box changes. Boxes inside a
    character or prop (idle motion is allowed there; engine window.idleRects) are skipped. idle: [{'t', 'rects'}]."""
    if ocr_missing(): return gate('n/a', ocr_missing()), {}
    import numpy as np
    try:
        pj = json.loads(sh(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate:format=duration', '-of', 'json', video]).stdout)
        W, H = pj['streams'][0]['width'], pj['streams'][0]['height']; a_, b_ = pj['streams'][0]['r_frame_rate'].split('/'); FPS = float(a_) / float(b_); DUR = float(pj['format']['duration'])
    except Exception as e: return gate('fail', f'unreadable render ({e})'), {}
    cap_y = H * (0.86 if W >= H else 0.80); ts = [round(0.5 + i, 3) for i in range(int(DUR - 0.8) + 1)]
    def ocr(t):
        p = frame_png(video, t, tmpd, 'g11')
        return [l for l in (ocr_all(p) if p else []) if l['box'][3] >= 10 and len(l['text'].strip()) >= 3 and l['box'][1] + l['box'][3] < cap_y]
    with ThreadPoolExecutor(4) as ex: O = list(ex.map(ocr, ts))
    def idle_at(t):
        c = [r for r in idle if abs(r['t'] - t) <= 1.0]
        return sum((r['rects'] for r in c), [])
    def hit(b, r, pad=10): return b[0] < r[0] + r[2] + pad and r[0] - pad < b[2] and b[1] < r[1] + r[3] + pad and r[1] - pad < b[3]
    def second(k):
        t0, t1 = ts[k], ts[k + 1]; pairs = []
        for a in O[k]:
            for b in O[k + 1]:
                if a['text'].strip() == b['text'].strip() and all(abs(a['box'][i] - b['box'][i]) <= 4 for i in range(4)):
                    bb = (max(0, min(a['box'][0], b['box'][0]) - 2), max(0, min(a['box'][1], b['box'][1]) - 2),
                          min(W, max(a['box'][0] + a['box'][2], b['box'][0] + b['box'][2]) + 2), min(H, max(a['box'][1] + a['box'][3], b['box'][1] + b['box'][3]) + 2))
                    if not any(hit(bb, r) for r in idle_at((t0 + t1) / 2)): pairs.append((a['text'].strip(), bb))
                    break
        if not pairs: return []
        raw = ffrun(['ffmpeg', '-nostdin', '-v', 'error', '-ss', f'{t0:.3f}', '-i', video, '-t', f'{t1 - t0:.3f}', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True).stdout
        n = W * H; m = len(raw) // n
        if m < 3: return []
        F = np.frombuffer(raw[:m * n], dtype=np.uint8).reshape(m, H, W)
        out = []
        for txt, (x0, y0, x1, y1) in pairs:
            R = F[:, y0:y1, x0:x1].astype(np.int16); D_ = np.abs(R[1:] - R[:-1]) > 24
            share = D_.mean(axis=(1, 2)); bins = np.array_split(D_, 8, axis=2)
            spread = np.mean([[b_[i].any() for b_ in bins] for i in range(len(D_))], axis=1)
            ch = int(((share > JIT_FRAME) & (spread >= JIT_BINS)).sum())
            out.append({'t': t0, 'text': txt[:40], 'box': [x0, y0, x1 - x0, y1 - y0], 'changed': ch, 'n': len(D_)})
        return out
    with ThreadPoolExecutor(4) as ex: S = sum(ex.map(second, range(len(ts) - 1)), [])
    bad = [x for x in S if x['n'] and x['changed'] / x['n'] >= JIT_SECOND]
    st = 'fail' if len(bad) >= JIT_FAIL else 'warn' if len(bad) >= JIT_WARN else 'pass'
    ev = [f"{'FAIL' if st == 'fail' else 'warn'} {fmt_t(x['t'])}-{fmt_t(x['t'] + 1)}: '{x['text']}' changed on {x['changed']}/{x['n']} frames while its words stayed (box {x['box']})" for x in sorted(bad, key=lambda x: x['t'])[:30]]
    ev.append('cause, usually: text on a layer that moves or scales continuously (a drift, a sub-pixel bob); settled text must be pixel-still (engine.md "Text never jitters")')
    info = {'box_seconds': len(S), 'unstable': len(bad), 'share': round(len(bad) / max(1, len(S)), 3), 'idle_rects': sum(len(r['rects']) for r in idle)}
    return gate(st, f"{len(S)} text box-seconds checked, {len(bad)} unstable (fail >= {JIT_FAIL})", ev), info

# ---------------------------------------------------------------- G12 card layers + G13 text sharpness
APP_ACUTANCE = 0.83      # median edge acutance of app-screen text in the shipped 16:9 renders (0.83-0.85 measured)
def _acutance(g, box):
    """edge acutance of one text box: the mean of its steepest 2% pixel steps over its contrast (1.0 = a one-pixel edge)"""
    import numpy as np
    x, y, w, h = [int(round(v)) for v in box]; r = g[max(0, y):y + h, max(0, x):x + w]
    if r.size < 50: return None
    C = float(np.percentile(r, 98) - np.percentile(r, 2))
    if C < 60: return None
    gm = np.concatenate([np.abs(np.diff(r, axis=1)).ravel(), np.abs(np.diff(r, axis=0)).ravel()])
    return float(np.sort(gm)[-max(5, gm.size // 50):].mean() / C)

def window_chrome(png):
    """macOS-style window chrome in a frame: each red title-bar dot (with its yellow neighbour) and its distance to the
    left and top edge of the card it sits on (scanning out to the video ground), in dot radii. A window card on the
    ground: ~3.7 / ~3.2 radii; a window inside a dark page panel: ~35 / ~9."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(png).convert('RGB'), dtype=np.int16); H, W, _ = a.shape
    gnd = a[8:48, 8:48].reshape(-1, 3).mean(axis=0)
    R_, G_, B_ = a[..., 0], a[..., 1], a[..., 2]          # by hue ratios: a spotlight dims the dots (#ff5f57 -> ~#d24e48)
    red = (R_ > 120) & (R_ > 2.2 * G_) & (np.abs(G_ - B_) < 30)
    yel = (R_ > 120) & (G_ > 0.55 * R_) & (G_ < 0.88 * R_) & (B_ < 0.4 * R_)
    ys, xs = np.nonzero(red); out = []; used = np.zeros(len(xs), bool)
    for i in range(len(xs)):
        if used[i]: continue
        m = (np.abs(xs - xs[i]) < 30) & (np.abs(ys - ys[i]) < 30) & ~used; used |= m
        n = int(m.sum())
        if n < 12 or n > 2500: continue
        cx, cy = float(xs[m].mean()), float(ys[m].mean()); r = (n / 3.1416) ** 0.5
        y0, y1, x0, x1 = int(cy - r), int(cy + r) + 1, int(cx + 2.3 * r), int(cx + 4.4 * r) + 1
        if yel[max(0, y0):y1, max(0, x0):min(W, x1)].sum() < 0.4 * n: continue
        isg = lambda px: float(np.abs(px - gnd).max()) < 70
        lx = int(cx)
        while lx > 0 and not isg(a[int(cy), lx]): lx -= 1
        ty = int(cy)
        while ty > 0 and not isg(a[ty, int(cx)]): ty -= 1
        out.append({'dot': [round(cx), round(cy)], 'r': round(r, 1), 'dx': round((cx - lx) / r, 1), 'dy': round((cy - ty) / r, 1)})
    return out

def g12_g13_cards(video, dur, tmpd):
    """G12: no window inside a page panel. G13: window text acutance vs the app screens. Frames every 2.5 s."""
    import numpy as np
    from PIL import Image
    ts = [round(0.6 + 2.5 * i, 2) for i in range(int(max(0, dur - 1.2) / 2.5) + 1)]
    def one(t):
        p = frame_png(video, t, tmpd, 'g12')
        if not p: return t, [], None, 0
        ch = window_chrome(p); g = np.asarray(Image.open(p).convert('L'), dtype=np.float32); Hh = g.shape[0]
        ls = [l for l in ocr_all(p) if 10 <= l['box'][3] <= 40 and len(l['text'].strip()) >= 6 and l['box'][1] + l['box'][3] < Hh * 0.86]
        v = [x for x in (_acutance(g, l['box']) for l in ls) if x]
        return t, ch, (float(np.median(v)) if len(v) >= 4 else None), len(ls)
    with ThreadPoolExecutor(4) as ex: R = list(ex.map(one, ts))
    win = [(t, ch) for t, ch, _, _ in R if ch]; nested = [(t, c) for t, ch in win for c in ch if c['dx'] > 8 or c['dy'] > 8]
    ev = [f"FAIL {fmt_t(t)}: window chrome at {c['dot']} sits {c['dx']:.0f} / {c['dy']:.0f} dot radii inside its card (a page panel between the "
          f"ground and the window; a window card is ~4): render term_replay edge to edge (record_headless --replay) and re-assemble" for t, c in nested[:12]]
    G12 = (gate('n/a', 'no window chrome on screen') if not win else
           gate('fail' if nested else 'pass', f"{len(win)} frame(s) with window chrome, {len(set(t for t, _ in nested))} with a nested panel", ev))
    wa = [a for t, ch, a, n in R if ch and a]; aa = [a for t, ch, a, n in R if not ch and a and n >= 8]
    if not wa: return G12, gate('n/a', ocr_missing() or 'no terminal (window) frames with text'), {}
    base, src = (float(np.median(aa)), f'{len(aa)} app frame(s) in this video') if len(aa) >= 3 else (APP_ACUTANCE, 'the measured app baseline')
    wm = float(np.median(wa)); ratio = wm / base
    st = 'fail' if ratio < 0.94 else 'warn' if ratio < 0.97 else 'pass'
    ev = [f"window text acutance {wm:.3f} (median of {len(wa)} frame(s)) vs app {base:.3f} ({src}): {ratio:.0%}"]
    if st != 'pass': ev.append('soft terminal text: render the cast at the slot\'s pixels (record_headless --replay) and keep it unscaled (edl_cut without "size", assemble_live window cards)')
    info = {'window_acutance': round(wm, 3), 'app_acutance': round(base, 3), 'app_source': src, 'ratio': round(ratio, 3), 'window_frames': len(wa)}
    return G12, gate(st, f"terminal text {wm:.3f} vs app {base:.3f} edge acutance ({ratio:.0%}; fail < 94%)", ev), info

def stage_idle(d, fmt, ts, off=0.0):
    """character / prop boxes at render times ts (engine window.idleRects), shifted by off into the output clock"""
    try:
        tmp_ = tempfile.mkdtemp(prefix='idle_')
        r = sh(['node', os.path.join(E, 'render.mjs'), os.path.join(d, 'stage.html'), fmt, tmp_, '--query', 'idleRects:' + json.dumps([round(t, 2) for t in ts])], timeout=240)
        __import__('shutil').rmtree(tmp_, ignore_errors=True)
        return [dict(x, t=x['t'] + off) for x in json.loads(r.stdout.strip().splitlines()[-1])]
    except Exception: return []

def merge_cursor(cms, minutes):
    cms = [c for c in cms if c]
    if not cms: return None
    mv = sum(c['moves'] for c in cms); dw = [c['dwell_min'] for c in cms if c.get('dwell_min') is not None]
    return {'moves': mv, 'moves_per_min': round(mv / max(1e-6, minutes), 1), 'peak_speed': max(c['peak_speed'] for c in cms),
            'median_peak': max(c['median_peak'] for c in cms), 'whips': sum((c['whips'] for c in cms), []), 'fast': sum((c['fast'] for c in cms), []),
            'dwell_min': min(dw) if dw else None, 'short_dwells': sum(c['short_dwells'] for c in cms), 'clicks': sum(c['clicks'] for c in cms),
            'wander': sum((c['wander'] for c in cms), []), 'scenes': len(cms)}

# ---------------------------------------------------------------- contact sheet
def contact_sheet(video, lines, path, tmpd):
    from PIL import Image, ImageDraw, ImageFont
    pts = [(l['start'] + 0.75 * l['dur'], l) for l in lines]
    if not pts: return None
    try:
        vw, vh = [int(x) for x in sh(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', video]).stdout.strip().split(',')[:2]]
    except Exception: vw, vh = 1920, 1080
    TW = 480 if vw >= vh else 300; TH = round(TW * vh / vw / 2) * 2; LB = 64
    def grab(i_t):
        i, (t, l) = i_t; p = os.path.join(tmpd, f'f{i:03d}.png')
        sh(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{max(0, t):.3f}', '-i', video, '-frames:v', '1', '-vf', f'scale={TW}:{TH}', p])
        return p
    with ThreadPoolExecutor(6) as ex: files = list(ex.map(grab, enumerate(pts)))
    try: f = ImageFont.truetype(FONT, 15); fb = ImageFont.truetype(FONT, 13)
    except Exception: f = fb = ImageFont.load_default()
    try: f.set_variation_by_name('SemiBold')
    except Exception: pass
    cols = 4 if vw >= vh else 6; rows = (len(pts) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * TW, rows * (TH + LB)), (16, 18, 28)); d = ImageDraw.Draw(sheet)
    for k, ((t, l), p) in enumerate(zip(pts, files)):
        x, y = (k % cols) * TW, (k // cols) * (TH + LB)
        if os.path.exists(p): sheet.paste(Image.open(p).convert('RGB'), (x, y))
        else: d.rectangle((x, y, x + TW, y + TH), fill=(80, 0, 0))
        head = f"{fmt_t(t)}  {l['id']}" + (f"  [{l['spoken_over']}]" if l.get('spoken_over') else '')
        d.text((x + 6, y + TH + 3), head, font=fb, fill=(150, 200, 255))
        words, ln, out = l['cap'].split(), '', []
        for wd in words:
            if f.getlength(ln + ' ' + wd) > TW - 12 and ln: out.append(ln); ln = wd
            else: ln = (ln + ' ' + wd).strip()
        out.append(ln)
        if len(out) > 2: out = out[:2]; out[1] = out[1][:max(0, len(out[1]) - 1)] + '...'
        for j, s in enumerate(out): d.text((x + 6, y + TH + 21 + 19 * j), s, font=f, fill=(255, 255, 255))
        d.rectangle((x, y, x + TW - 1, y + TH + LB - 1), outline=(40, 44, 70))
    sheet.save(path); return path

def transition_strip(video, cuts, path, tmpd, dur, n_max=12, extra=()):
    """frames for an independent critic: the first and last frame and both sides of every transition (cut - 0.35 s,
    cut + 0.45 s), at most n_max, labelled with the time. Written as out/review_strip.png next to review_frames.png."""
    from PIL import Image, ImageDraw, ImageFont
    ts = [0.05]
    for c in sorted(set(round(x, 2) for x in cuts if 0.5 < x < dur - 0.5)): ts += [c - 0.35, c + 0.45]
    ts.append(max(0, dur - 0.3)); ts = sorted(set(round(t, 2) for t in ts))
    if len(ts) > n_max:                                # keep first, last and an even spread of the rest
        k = (len(ts) - 2) / (n_max - 2); ts = [ts[0]] + [ts[1 + int(i * k)] for i in range(n_max - 2)] + [ts[-1]]
    vw, vh = 1920, 1080
    try: vw, vh = [int(x) for x in sh(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', video]).stdout.strip().split(',')[:2]]
    except Exception: pass
    if extra: ts = sorted(set(ts) | {round(t, 2) for t in extra if 0 <= t < dur})   # camera moves: before / during / after, never thinned
    TW = 640 if vw >= vh else 324; TH = round(TW * vh / vw / 2) * 2; cols = 3 if vw >= vh else 6
    def grab(i_t):
        i, t = i_t; p = os.path.join(tmpd, f's{i:03d}.png')
        sh(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', video, '-frames:v', '1', '-vf', f'scale={TW}:{TH}', p]); return p
    with ThreadPoolExecutor(6) as ex: files = list(ex.map(grab, enumerate(ts)))
    try: f = ImageFont.truetype(FONT, 16)
    except Exception: f = ImageFont.load_default()
    rows = (len(ts) + cols - 1) // cols; sheet = Image.new('RGB', (cols * TW, rows * (TH + 26)), (16, 18, 28)); d = ImageDraw.Draw(sheet)
    for k, (t, p) in enumerate(zip(ts, files)):
        x, y = (k % cols) * TW, (k // cols) * (TH + 26)
        if os.path.exists(p): sheet.paste(Image.open(p).convert('RGB'), (x, y))
        d.text((x + 6, y + TH + 4), fmt_t(t), font=f, fill=(150, 200, 255))
    sheet.save(path); return path

# ---------------------------------------------------------------- story: scenes mapped onto the stitched clock
def scene_project(file):
    """the project that rendered this scene: nearest parent with timeline.json and a live config whose out is the file"""
    d = os.path.dirname(os.path.abspath(file))
    for _ in range(3):
        if os.path.exists(os.path.join(d, 'timeline.json')):
            for p in sorted(glob.glob(os.path.join(d, 'live*.json'))):
                c = jload(p) or {}
                if os.path.abspath(os.path.join(d, c.get('out', ''))) == os.path.abspath(file):
                    return Project(d, config=os.path.basename(p))
            return Project(d, video=os.path.relpath(file, d))
        d = os.path.dirname(d)
    return None

def review_story(D, story_name, video_override, tmpd):
    import stitch
    cfg = jload(os.path.join(D, story_name)); sc = cfg['scenes']; XF = float(cfg.get('crossfade', 0.5))
    video = os.path.join(D, video_override or cfg['out'])
    lens, files, trims = [], [], []
    for s in sc:
        f = os.path.join(D, s['file']); a, b = (s.get('trim') or [0.0, None]); L = (b if b is not None else probe_dur(f)) - a
        files.append(f); trims.append(a); lens.append(L)
    jp, total = stitch.plan(cfg, lens); starts = [j[0] for j in jp]
    joins = []
    for i in range(1, len(sc)):
        tr = sc[i].get('transition')
        sim = None if tr == 'app-switch' else stitch.join_ssim(files[i - 1], trims[i - 1] + lens[i - 1] - 0.1, files[i], trims[i] + 0.05, os.path.join(tmpd, f'join{i}'))
        joins.append({'i': i, 'a': os.path.relpath(files[i - 1], D), 'b': os.path.relpath(files[i], D), 'sim': sim or 0.0, 'transition': tr})
    lines, caps, causes, holds, subs, cams, projs, spans = [], [], [], [], [], [], [], []
    for i, (f, a, L, st) in enumerate(zip(files, trims, lens, starts)):
        P = scene_project(f); sub = {'scene': i, 'file': os.path.relpath(f, D)}
        if i: causes.append((st - 0.3, st + jp[i][2] + 0.3, f'stitch join {i}' + {'app-switch': ' (app-switch slide)', 'section': ' (declared section)'}.get(sc[i].get('transition'), ' (crossfade)'), 'strong'))
        if not P: sub['note'] = 'no project found for this scene'; subs.append(sub); continue
        projs.append(P)
        m = lambda t_: st + t_ - a; inside = lambda t_: a - 0.01 <= t_ <= a + L + 0.01
        for l in P.lines:
            if inside(l['start']): lines.append(dict(l, id=f's{i + 1}:{l["id"]}', start=m(l['start']), _scene=f's{i}:'))
        for c in P.caps:
            if inside(c['a']): caps.append(dict(c, a=m(c['a']), b=min(m(c['b']), st + L)))
        for c in P.causes: causes.append((m(c[0]), m(c[1]), f's{i + 1} {c[2]}', c[3]))
        for h in P.holds: holds.append((m(h[0]), m(h[1]), f's{i + 1} {h[2]}'))
        if P.camera:
            cams += [[m(k[0] + P.OFF), k[1], k[2], k[3]] for k in P.camera]
            spans.append(cam_span(P, m, L, f's{i + 1}'))
        sub.update({'project': os.path.relpath(P.d, D), 'kind': P.kind, 'config': P.cfg_name, 'notes': P.notes,
                    'G1': g1(P), 'G2': g2(P), 'G6': g6(P), 'cap_src': P.cap_src})
        # shift scene-level evidence times into story time is not needed: scene gates speak their own render clock
        subs.append(sub)
    stage_sc = []
    for i, (f, a, L, st) in enumerate(zip(files, trims, lens, starts)):
        P_ = scene_project(f)
        if P_ and P_.kind == 'stage': stage_sc.append((P_, st - a, a, L))
    return {'video': video, 'total': total, 'lines': lines, 'caps': caps, 'causes': causes, 'holds': holds, 'joins': joins,
            'subs': subs, 'cams': cams or None, 'projects': projs, 'starts': starts, 'cap_src': subs[0].get('cap_src', '') if subs else '', 'spans': spans,
            'stage_scenes': stage_sc}

def cam_span(P, m, L, name):
    """one project's camera in render time (m maps the project's render time to the output's)"""
    cm = P.cam_meta or {}; off = P.OFF if P.kind != 'stage' else 0.0
    keys = [[m(k[0] + off), k[1], k[2], k[3]] for k in P.camera]
    spots = [dict(q, a=m(q['a'] + off), b=m(q['b'] + off)) for q in cm.get('spots', [])]
    elems = [[[m(k[0]), k[1], k[2], k[3]] for k in el] for el in getattr(P, 'stage_elems', [])] if P.kind == 'stage' else None
    return {'name': name, 'keys': keys, 'mode': P.cam_mode, 'VW': cm.get('VW', 1280), 'VH': cm.get('VH', 660), 'spots': spots, 'dur': L, 'elems': elems}

# ---------------------------------------------------------------- main
def write_critic(D, rep, rp):
    """The critic's fixed inputs in one file (references/critic.md Protocol step 2) and its prompt with every path filled
    (step 3, extracted verbatim from critic.md so the two never drift). Same inputs and prompt as before, fewer reads:
    out/critic_inputs.md (brief, gate lines, G9/G10 evidence, craft, transcript, pair table, the images to open) and
    out/critic_prompt.md. Returns both paths."""
    skill = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); od = os.path.join(D, 'out'); os.makedirs(od, exist_ok=True)
    rel = lambda x: os.path.join(D, x) if x and not os.path.isabs(x) else x
    brief = os.path.join(D, 'brief.json') if os.path.exists(os.path.join(D, 'brief.json')) else os.path.join(os.path.dirname(D), 'brief.json')
    pairs = sorted(glob.glob(os.path.join(D, '*.pair.md')) + glob.glob(os.path.join(od, '*.pair.md')), key=os.path.getmtime)
    pmd = pairs[-1] if pairs else None; ppng = pmd[:-3] + 'png' if pmd and os.path.exists(pmd[:-3] + 'png') else None
    spots = sorted(glob.glob(os.path.join(D, '**', 'spotlights_sheet.png'), recursive=True))
    tr = rel(rep.get('transcript')) or os.path.join(od, 'transcript.txt')
    g = rep.get('gates', {}); craft = rep.get('craft', {})
    L = [f"# Critic inputs: {os.path.basename(D)}", f"Generated by review.py from {os.path.relpath(rp, D)}. Read this file instead of opening each input; open the images listed last.", '',
         '## Brief', '```json', open(brief).read().strip() if os.path.exists(brief) else '{}', '```', '', '## Gates (review.json)']
    L += [f"- {k}: {v['status'].upper()} {v['summary']}" for k, v in g.items()]
    for k, v in g.items():
        if re.match(r'G(9|10)\b', k) and v.get('evidence'): L += ['', f'## {k} evidence'] + [f'- {e}' for e in v['evidence']]
    L += ['', '## Craft (measured)', '```json', json.dumps(craft, indent=1, default=str), '```', '', '## Transcript', open(tr).read().strip() if os.path.exists(tr) else '(none)']
    if pmd: L += ['', f'## Pairwise table ({os.path.relpath(pmd, D)})', open(pmd).read().strip()]
    imgs = [rel(rep.get('strip')), rel(rep.get('frames'))] + spots + ([ppng] if ppng else [])
    kit = brand.active_kit(D) or brand.active_kit(os.path.dirname(D))
    kdocs = [os.path.join(kit, f) for f in ('tone.md', 'house-rules.md') if kit and os.path.isfile(os.path.join(kit, f))]
    if kdocs: L += ['', '## Brand kit (read both: the house rules win over the generic rubric)', *[f'- {x}' for x in kdocs]]
    L += ['', '## Images to open', *[f'- {x}' for x in imgs if x],
          f'- calibration anchors (text descriptions, no images): {skill}/references/critic.md "Anchors"']
    ip = os.path.join(od, 'critic_inputs.md'); open(ip, 'w').write('\n'.join(L) + '\n')
    cm = open(os.path.join(skill, 'references', 'critic.md')).read(); prot = cm[cm.index('## Protocol'):]
    q = '\n'.join(l.strip()[2:] for l in prot.split('\n') if l.strip().startswith('> '))
    for k_, v_ in {'<skill>': skill, '<dir>': D, '<file>': tr, '<review.json>': rp, '<strips>': '(none: not a series)' , '<pair.png>': ppng or '(no pair sheet yet: run compare.py pair)', '<pair.md>': pmd or '(none)'}.items(): q = q.replace(k_, v_)
    q += f"\n\nEvery text input above (brief, gates and evidence, craft, transcript, pair table) is collected in `{ip}`: read it instead of opening each file."
    pp = os.path.join(od, 'critic_prompt.md'); open(pp, 'w').write(q + '\n')
    return pp, ip

def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('dir'); ap.add_argument('--video'); ap.add_argument('--story'); ap.add_argument('--config')
    ap.add_argument('--warn-ok', action='store_true', help='exit 0 when gates only warn'); ap.add_argument('--no-frames', action='store_true')
    ap.add_argument('--report', help='write review.json here instead of <dir>/review.json (frames go next to it)')
    # in-app page changes on a framed 1080p render score only 0.05-0.09 (measured on desktop takes), so 0.15 sees none
    ap.add_argument('--scene', type=float, default=0.045, help='scene-change threshold (ffmpeg select gt(scene,x)); default 0.045')
    ap.add_argument('--critic-prompt', action='store_true', help='print the filled critic prompt from the last review.json and exit (every run also writes out/critic_prompt.md + out/critic_inputs.md)')
    a = ap.parse_args(); D = os.path.abspath(a.dir)
    global FONT, INK_RGB
    _b = brand.load(D if os.path.isfile(os.path.join(D, 'engine', 'brand.json')) else os.path.dirname(D))
    FONT = brand.font_path(_b, 'body'); INK_RGB = brand.rgb(_b, 'ink')
    if a.critic_prompt:
        rp = a.report or os.path.join(D, 'review.json')
        if not os.path.exists(rp): print(f'review: no {rp}: run review.py <dir> first'); sys.exit(1)
        print(open(write_critic(D, json.load(open(rp)), rp)[0]).read()); sys.exit(0)
    tmpd = tempfile.mkdtemp(prefix='review_')
    story = a.story or (None if (glob.glob(os.path.join(D, 'live*.json')) or os.path.exists(os.path.join(D, 'beats.json'))) else
                        ('story.json' if os.path.exists(os.path.join(D, 'story.json')) else None))
    rep = {'dir': D, 'gates': {}, 'notes': []}
    if story:
        S = review_story(D, story, a.video, tmpd)
        video, lines, caps, causes, holds, joins, cams, expected = S['video'], S['lines'], S['caps'], S['causes'], S['holds'], S['joins'], S['cams'], S['total']
        rep.update(kind='story', config=story, scenes=[{k: v for k, v in s.items() if k not in ('G1', 'G2', 'G6')} for s in S['subs']])
        def merge(g):
            parts = [(s, s[g]) for s in S['subs'] if g in s]
            if not parts: return gate('n/a', 'no scene projects')
            stt = worst(*[p['status'] for _, p in parts])
            return gate(stt, ' | '.join(f"s{s['scene'] + 1} {s['project']}: {p['status']} ({p['summary']})" for s, p in parts),
                        [f"s{s['scene'] + 1}: {e}" for s, p in parts for e in p['evidence']])
        G1, G2, G6 = merge('G1'), merge('G2'), merge('G6'); cap_src = S['cap_src']
        sz = sh(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', video]).stdout.strip().split(',')
        try: vw_, vh_ = int(sz[0]), int(sz[1])
        except Exception: vw_, vh_ = 1920, 1080
        FMT = jload(os.path.join(D, story), {}).get('format') or ('16x9' if vw_ > vh_ * 1.4 else '9x16' if vh_ > vw_ * 1.4 else '4x5' if vh_ > vw_ else '1x1')
        SAFE, STATIC = [], []
        for P_ in S['projects']:
            if P_.kind == 'stage':
                a_, b_ = stage_lint(P_.d, P_.fmt, P_.brief.get('hold', 1.0 if P_.brief.get('type') == 'short-vertical' else 1.6))
                SAFE += [f'{os.path.relpath(P_.d, D)}: {x}' for x in a_]; STATIC += b_
    else:
        P = Project(D, video=a.video, config=a.config)
        video, lines, caps, causes, holds, joins, expected = P.video, P.lines, P.caps, P.causes, P.holds, [], P.expected
        cams = [[k[0] + (P.OFF if P.kind != 'stage' else 0), k[1], k[2], k[3]] for k in P.camera] if P.camera else None
        spans = [cam_span(P, lambda t_: t_, (P.tl or {}).get('total', 0) or 1, P.cfg_name or 'stage')] if P.camera else []
        rep.update(kind=P.kind, config=P.cfg_name); rep['notes'] += P.notes
        G1, G2, G6 = g1(P), g2(P), g6(P); cap_src = P.cap_src; FMT = P.fmt; SAFE, STATIC = [], []
        if P.kind == 'stage': SAFE, STATIC = stage_lint(P.d, P.fmt, P.brief.get('hold', 1.0 if P.brief.get('type') == 'short-vertical' else 1.6))
    rep['video'] = os.path.relpath(video, D)
    if not os.path.exists(video):
        print(f'review: render not found: {video}'); sys.exit(1)
    dur = probe_dur(video)
    scenes, blacks, freezes = analyse_video(video, tmpd, a.scene)
    lj, sil = analyse_audio(video)
    # caused changes to profile: clicks and scrolls (from the shot logs, or the story's click causes)
    if story: tev = sorted({(round(c[0] + 0.3, 2), c[2]) for c in causes if re.match(r's\d+ click', c[2])})
    elif P.kind in ('web', 'desktop', 'edl'): tev = [(x['t'], (x['kind'] + ' ' + (x.get('label') or ''))) for x in P.shots if x['kind'] in ('click', 'scroll')]
    else: tev = []
    if story: spans = S['spans']
    G9, caminfo = g9(spans, dur or 1)
    import camera as _cam
    _mv = [mv for sp in spans for mv in (sum((_cam.moves(el) for el in sp['elems']), []) if sp.get('elems') is not None else _cam.moves(sp['keys']))]
    frame_ts = []                                     # camera framings to OCR (G10): the middle of every hold, every spot
    for sp in spans:
        ks = sp['keys']
        frame_ts += [(a[0] + b[0]) / 2 for a, b in zip(ks, ks[1:]) if b[0] - a[0] > 1.0]
        frame_ts += [(q['a'] + q['b']) / 2 for q in sp.get('spots', [])]
    if not lines and not story and P.kind == 'stage' and P.tl:   # voice-free (a reel): OCR every beat at 40% and 85% too
        frame_ts += [b_['start'] + f_ * (b_['end'] - b_['start']) for b_ in P.tl['beats'] for f_ in (0.4, 0.85)]
    G10, legib = g10_and_legibility(video, lines, sorted(set(round(t, 1) for t in frame_ts)), tmpd, dur or 0)
    if ocr_missing(): rep['notes'].append(f'G10, G11, G13 and legibility NOT checked. {ocr_missing()}. Check the frames by eye for cut or shaking text.')
    trans = transition_metrics(video, tev) if tev else None
    # G11: idle-motion boxes (characters, props) from every stage page in the render, on the output clock
    idle = []
    if story:
        for P_, off_, a_, L_ in S.get('stage_scenes', []): idle += stage_idle(P_.d, P_.fmt, [a_ + 0.5 + i for i in range(int(L_))], off_)
    elif P.kind == 'stage': idle = stage_idle(P.d, P.fmt, [0.5 + i for i in range(int(dur or 0) + 1)])
    G11, jit = g11_text_stability(video, tmpd, idle)
    G12, G13, sharp = g12_g13_cards(video, dur or 0, tmpd)
    G7 = g7(video, dur, expected, blacks, freezes, holds, causes, magenta_frames(video))
    gnd = card_grounds(video, dur or 0, tmpd) if dur else []
    if gnd: G7['evidence'] = gnd + G7['evidence']; G7['status'] = 'fail'; G7['summary'] += '; a card off the video ground'
    reel = (not story) and P.kind == 'stage' and P.brief.get('type') == 'reel'
    G4 = g4(lj, sil, lines, causes, video); G5 = g5(caps, cap_src, FMT, SAFE)
    if reel:   # music-only reel: the approved exemptions (styles.md "Reel") and what still holds
        rep['notes'].append('reel: music only (no voice); approved exemptions: faster camera moves, moving headline chips, no captions, glow on light scenes. Every other gate holds.')
        if (P.tl or {}).get('voice') is not False or lines: G4['evidence'].append('warn reel with narration lines: a reel is music-only (beats.json "voice": false)')
        mj = os.path.join(D, 'music.json')
        G4['evidence'].insert(0, ('music-only mix of the arranged bed ' + json.load(open(mj)).get('bed', 'music/arranged.m4a')) if os.path.exists(mj) else 'warn reel without music.json: a looped mood bed, not an arrangement cut to the picture')
        # no still hold > 2 s outside the closing card (reviewers felt a long pause mid-reel): measured on
        # the render (frame difference at 10 fps, the same test as dead air), so ambient tile breathing and a lone cursor
        # glide do not count; the engine's HOLD lint checks the same from the page before rendering
        holds_r = reel_holds(video, (P.tl or {}).get('beats') or [], dur or 0)
        for a_, b_ in holds_r: G7['evidence'].append(f'FAIL still hold {fmt_t(a_)}-{fmt_t(b_)} ({b_ - a_:.1f}s > 2 s on a reel; fill it with purposeful motion on the beat or tighten the timing)')
        if holds_r: G7['status'] = 'fail'; G7['summary'] += f'; {len(holds_r)} still hold(s) > 2 s'
        else: G7['evidence'].append('reel: no still hold > 2 s outside the closing card')
        if not caps: G5['summary'] = 'no captions (reel, no voice: approved exemption)' + ('' if not SAFE else f'; {len(SAFE)} lint line(s)'); G5['status'] = 'fail' if SAFE else 'pass'
    rep['gates'] = {
        'G1 screen before speech': G1, 'G2 named things visible': G2,
        'G3 continuity': g3(scenes, causes, joins, dur or 0),
        'G4 audio': G4, 'G5 captions + safe zone': G5,
        'G6 safety': G6, 'G7 technical': G7,
        'G8 transitions': g8(trans), 'G9 camera calm': G9, 'G10 clipped text': G10, 'G11 text stability': G11,
        'G12 card layers': G12, 'G13 text sharpness': G13}
    if G2['status'] in ('pass', 'warn'): G2['evidence'].append('eyes: check review_frames.png for each named noun')
    rep['craft'] = craft(lines, cams, dur or 1)
    if spans:
        rep['craft']['zoom_pushes'] = sum(1 for m_ in _mv if m_['kind'] == 'push'); rep['craft']['zoom_pushes_per_min'] = round(rep['craft']['zoom_pushes'] / max(1e-6, (dur or 1) / 60), 2)
        rep['craft']['camera_moves_per_min'] = round(len(_mv) / max(1e-6, (dur or 1) / 60), 2)
    rep['craft']['camera_drifts'] = [f"{fmt_t(a_[0])}-{fmt_t(b_[0])} drift {a_[3]:.3f}->{b_[3]:.3f}" for sp in spans if sp.get('elems') is None
                                     for a_, b_ in zip(sp['keys'], sp['keys'][1:]) if abs(b_[3] - a_[3]) > 0.004
                                     and abs(b_[3] - a_[3]) / max(1e-3, b_[0] - a_[0]) < _cam.DRIFT_RATE
                                     and max(abs(b_[1] - a_[1]), abs(b_[2] - a_[2])) / max(1e-3, b_[0] - a_[0]) < 4.0]
    if not story and P.kind == 'stage':                # the stage camera as the engine plays it (window.camPlan: text-safe keys,
        try:                                           # held drifts, whole-frame drifts) so the critic sees drifts stills can't show
            tmp_ = tempfile.mkdtemp(prefix='cam_')
            r_ = sh(['node', os.path.join(E, 'render.mjs'), os.path.join(D, 'stage.html'), P.fmt, tmp_, '--query', 'camPlan'], timeout=120)
            plan_ = json.loads(r_.stdout.strip().splitlines()[-1]); __import__('shutil').rmtree(tmp_, ignore_errors=True)
            for c_ in plan_ or []:
                if not c_.get('keys'): continue
                k_ = c_['keys'][-1]; t0_ = k_['t'] + (c_.get('dur') or 0); t1_ = c_.get('end') or t0_
                if t1_ - t0_ < 1: continue
                if c_.get('drift', 0) > 0.004: rep['craft']['camera_drifts'].append(f"{fmt_t(t0_)}-{fmt_t(t1_)} {c_['scene']}: held still drifts {k_['s']:.2f}->{k_['s'] * (1 + c_['drift']):.2f}" + (' (auto)' if c_.get('auto') else ''))
                if c_.get('frameDrift', 0) > 0.004: rep['craft']['camera_drifts'].append(f"{fmt_t(k_['t'])}-{fmt_t(t1_)} {c_['scene']}: whole frame drifts 1.00->{1 + c_['frameDrift']:.2f}")
        except Exception as e_: rep['craft']['camera_drifts'].append(f'(stage camera plan unavailable: {e_})')
    rep['craft']['camera_moves'] = [f"{fmt_t(m_['t0'])}-{fmt_t(m_['t1'])} {m_['kind']} {m_['z0']:.2f}->{m_['z1']:.2f}" for m_ in _mv]
    rep['craft']['legibility'] = legib; rep['craft']['text_stability'] = jit; rep['craft']['text_sharpness'] = sharp or 'n/a'
    if story:
        _mins = max(1e-6, (max((l['start'] + l['dur'] for l in lines), default=1) - min((l['start'] for l in lines), default=0)) / 60)
        cm = merge_cursor([cursor_metrics(p_) for p_ in S['projects'] if p_.kind in ('web', 'desktop')], _mins)
    else: cm = cursor_metrics(P)
    rep['craft']['cursor'] = cm or 'n/a'; rep['craft']['transitions'] = trans or 'n/a'
    rep['craft']['format'] = FMT; rep['craft']['static_stretches'] = STATIC or 'none'
    rep['duration'] = dur; rep['scene_changes'] = [round(t, 2) for t, _ in scenes]
    if not a.no_frames:
        os.makedirs(os.path.join(D, 'out'), exist_ok=True)
        fp = os.path.join(os.path.dirname(os.path.abspath(a.report)), 'review_frames.png') if a.report else os.path.join(D, 'out', 'review_frames.png')
        sheet_lines = sorted(lines, key=lambda l: l['start'])
        if not sheet_lines and not story and P.tl:     # voice-free (a reel): one frame at 75% of every beat
            sheet_lines = [{'start': b_['start'], 'dur': b_['end'] - b_['start'], 'cap': b_['id'], 'id': b_['id']} for b_ in P.tl['beats']]
        rep['frames'] = os.path.relpath(contact_sheet(video, sheet_lines, fp, tmpd) or fp, D)
        if story: cuts = [j for j in S['starts'][1:]] + [h[0] for h in holds]
        elif P.kind == 'stage': cuts = [b['start'] for b in (P.tl or {}).get('beats', [])[1:]]
        else: cuts = [h[1] if h[2] == 'intro card' else h[0] for h in holds] + [c[0] + 0.3 for c in causes if 'section card in' in c[2]]
        mvx = [x for m_ in _mv for x in (m_['t0'] - 0.3, (m_['t0'] + m_['t1']) / 2, m_['t1'] + 0.3)]
        rep['strip'] = os.path.relpath(transition_strip(video, cuts, os.path.join(os.path.dirname(fp), 'review_strip.png'), tmpd, dur or 0, extra=mvx), D)
        # the critic's transcript, regenerated every run (a hand-made one goes stale between rounds)
        tp = os.path.join(os.path.dirname(fp), 'transcript.txt')
        open(tp, 'w').write('\n'.join(f"[{fmt_t(l['start'])}] {l.get('say') or l.get('cap', '')}" for l in sorted(lines, key=lambda l: l['start'])) + '\n')
        rep['transcript'] = os.path.relpath(tp, D)
    json.dump(rep, open(a.report or os.path.join(D, 'review.json'), 'w'), indent=1, default=str)
    if rep.get('strip'): write_critic(D, json.load(open(a.report or os.path.join(D, 'review.json'))), a.report or os.path.join(D, 'review.json'))
    # console
    print(f"review {os.path.basename(D)} [{rep['kind']}{', ' + rep['config'] if rep.get('config') else ''}] {rep['video']} {(dur or 0):.1f}s" + ('' if dur else ' (UNREADABLE: unfinished or corrupt render)'))
    for n in rep['notes']: print('  note:', n)
    for k, g in rep['gates'].items():
        if g['status'] != 'n/a': print(f"  {k:<26} {g['status'].upper():<5} {g['summary'][:150]}")
    na = [k.split()[0] for k, g in rep['gates'].items() if g['status'] == 'n/a']
    if na: print(f"  n/a: {' '.join(na)} (reasons in review.json)")
    c = rep['craft']
    print(f"  craft: wpm median {c.get('wpm_median', '-')} per line, {c.get('wpm_beat_median', '-')} per beat (pauses in), {len(c.get('wpm_outside_135_180', []))} line(s) outside 135-180; longest gap {c.get('longest_gap', '-')}; "
          f"zoom pushes {c.get('zoom_pushes')}" + (f" ({c['zoom_pushes_per_min']}/min)" if 'zoom_pushes_per_min' in c else '') + f"; format {FMT}")
    if STATIC: print('  static (shorts: a visual change every 2-3 s):', '; '.join(x.split(':')[0] for x in STATIC))
    lg = c.get('legibility') or {}
    if lg.get('named_lines'): print(f"  legibility: named on-screen text {lg['named_min_pct']}% min / {lg['named_median_pct']}% median of the short side over {lg['named_lines']} line frames; {len(lg['under_2_6'])} under 2.6%")
    if cm:
        print(f"  cursor: {cm['moves']} moves ({cm['moves_per_min']}/min, aim <= {CUR_MOVES_MAX}), peak {cm['peak_speed']} px/s (median {cm['median_peak']}, aim <= {CUR_PEAK_MAX}), "
              f"{len(cm['whips'])} whip(s), min dwell {cm['dwell_min']}s ({cm['short_dwells']}/{cm['clicks']} clicks < {CUR_DWELL_MIN}s), {len(cm['wander'])} unnamed idle move(s)")
    print(f"  wrote review.json" + (f", {rep['frames']}, {rep['strip']}" if rep.get('frames') else '') + (', out/critic_prompt.md, out/critic_inputs.md' if rep.get('strip') else ''))
    bad = [g for g in rep['gates'].values() if g['status'] == 'fail' or (g['status'] == 'warn' and not a.warn_ok)]
    for f_ in glob.glob(os.path.join(tmpd, '*')): os.remove(f_)
    os.rmdir(tmpd)
    sys.exit(1 if bad else 0)

if __name__ == '__main__':
    main()
