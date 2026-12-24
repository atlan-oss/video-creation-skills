#!/usr/bin/env python3
"""Brand cards: intro / outro / section, in several designs, any format (16x9, 9x16, 1x1, 4x5). One source of truth for card
markup: the stage templates (brief.py scaffold) and this renderer both call intro_html / outro_html / section_html, and the
styling lives in base.css (.vcard.i-* / .o-* / .s-*). Rendering goes through the stage engine + render.mjs, so fonts, logo
files and shrink-to-fit behave exactly as in a stage video.

Brand: every colour, face and logo comes from the video's brand kit (<video>/engine/bundle.css + brand.css, written by
brand.py bundle). Rules carried here:
- Every intro shows the brand logo (logo.inverse on ink/gradient/primary grounds, logo.color on light); every outro shows the wordmark in the logo
  slot (bottom-right; centred above the 400 px bottom-clear zone on 9:16). Logo entrance: hard cut, or spring from 0.92 (sting).
- Hero gradient only on i-gradient and o-pill; never both in one video (brief.py enforces).
- Titles accept *one* emphasised span: "Ship the *draft* once" -> <em>draft</em> (secondary on dark, primary on light).
- Titles shrink to fit (data-fit: at most 3 lines; floor 40 px) and never push the card's block into the logo band.
- Frame 0 of every intro already shows the logo, kicker and title (it is the poster and the autoplay frame; a lone logo scores
  Hook 2-3). Nothing enters with a pop or a scale: only a subtitle / proof pills may rise in afterwards; the card then holds
  still (no drift: text jitter rule). review.py treats the card's own build as caused.
- Cards inherit the video's ground: ink only on a dark video, the primary colour on a contrast video, the frame colour on a live demo
  (ground=...). Lint GROUND / review G7 fail an ink card on a light or primary-ground (contrast) video.

CLI:
  cards.py intro   --design gradient|ink|paper|question|sting --fmt 16x9 --title "Your *agent* guessed" [--kicker K] [--sub S] [--big 5] [--pills "A|B|C"] [--dark]
  cards.py outro   --design ink|light|pill|wordmark|loop|madewith|try|recap --fmt 9x16 --cta "Start free at *example.com*" [--foot F] [--title T]
                   [--stake S (loop)] [--example "Turn chapter 2 into a 90-second explainer" (try)] [--maker M (madewith)]
                   (recap tiles come from Python: items=[{'img': path} | {'text': label}]; endings.py fills them from the video)
  cards.py section --design chapter --n 2 --title "Now, the product" [--dark]
  common: --out card.png | card.mp4  [--dur 3.0]  [--mascot idle|happy|allset|...  (the character above the block; alias --character)]
          [--brief brief.json  (fills design/fmt/title/kicker/cta from the brief)]  [--video DIR  (use that video's engine/ brand files;
          default: the brand kit brand.py resolves from the working folder, else neutral defaults)]
Python: from cards import render_card; render_card('intro', 'ink', '9x16', 'out/intro.mp4', title='...', dur=3, video=videoDir)
       cards.use_brand(videoDir) once makes outro_html() use that video's tagline (default: the resolved kit's, else none).
"""
import argparse, html, json, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import brand
INTROS = ['gradient', 'ink', 'paper', 'question', 'sting']
OUTROS = ['ink', 'light', 'pill', 'wordmark', 'loop', 'madewith', 'try', 'recap']   # the named ending templates: endings.py
_BRAND = {}   # the brand dict cards are drawn for (use_brand); its tagline goes on the wordmark outros verbatim, or not at all


def use_brand(video_or_kit=None):
    """Draw cards for this video's brand (reads <video>/engine/brand.json; a kit folder works too). Returns the brand dict."""
    _BRAND.clear(); _BRAND.update(brand.load(video_or_kit)); return _BRAND


def tagline():
    if not _BRAND: use_brand(None)
    return (_BRAND.get('tagline') or '').strip()


def _tag(t, attrs=''):
    return f'<div class="tag"{attrs}>{html.escape(t)}</div>' if t else ''


def em(s):
    """Escape, then turn *word* into the one emphasised span."""
    return re.sub(r'\*(.+?)\*', r'<em>\1</em>', html.escape(s or ''))


def _a(at, k, default):
    v = (at or {}).get(k, default)
    return f'data-at="{v}"' if v is not None else ''


def pills_html(pills, at=None):
    """2-3 short proof items under an intro title (brief "proof"): what the video will show, e.g. Agents & skills / Models."""
    pills = [p for p in (pills or []) if p][:3]
    return (f'<div class="pills" {_a(at, "pills", "hook")} data-fx="up">' + ''.join(f'<span>{html.escape(p)}</span>' for p in pills) + '</div>') if pills else ''


def intro_html(design, title, kicker='', sub='', big='', dark=False, at=None, pills=None, stake=''):
    """Inner markup for an intro card. `at` maps logo/kicker/title/sub/pills to stage refs (default: on screen at frame 0)."""
    if design not in INTROS:
        raise SystemExit(f'intro design {design!r}: pick one of {INTROS}')
    logo = f'<div class="logo logo-top" {_a(at, "logo", "hook")} data-fx="fade" data-dur="0.01"></div>'
    kick = f'<div class="kick" {_a(at, "kicker", "hook")}>{html.escape(kicker)}</div>' if kicker else ''
    ttl = f'<div class="ttl" data-fit="3" data-fit-min="40" data-fit-grow="112" {_a(at, "title", "hook")} data-fx="up">{em(title)}</div>'
    # the stake (brief hook_stake) sits under the title on frame 0, in the emphasis colour: the poster states what is at stake
    subh = (f'<div class="stake" {_a(at, "stake", "hook")}>{em(stake)}</div>' if stake else '') + \
           (f'<div class="sub" {_a(at, "sub", "hook")}>{em(sub)}</div>' if sub else '') + pills_html(pills, at)
    if design == 'gradient':
        body = logo + kick + ttl + subh
    elif design == 'ink':
        body = logo + f'<div class="rule" {_a(at, "kicker", "hook")} data-fx="wipe"></div>' + kick + ttl + subh
    elif design == 'paper':
        body = logo + (f'<div class="big" {_a(at, "big", "hook")} data-fx="fade">{html.escape(big)}</div>' if big else '') + kick + ttl + subh
    elif design == 'question':
        body = logo + '<div class="qm">?</div>' + kick + ttl + subh
    else:  # sting: logo centre over the title, both on screen at frame 0 (hard cut, the brand's logo entrance)
        body = (f'<div class="logo" {_a(at, "logo", "hook")} data-fx="fade" data-dur="0.01"></div>' + kick + ttl.replace('data-fit="3"', 'data-fit="2"') + subh)
    return f'i-{design}' + (' dark' if dark and design == 'sting' else ''), body


def _recap_wall(items, at):
    """Up to 9 tiles of the video's own scenes (stills or short labels) on a 3-column wall behind the closing card."""
    tiles = []
    for it in (items or [])[:9]:
        if it.get('img'):
            tiles.append(f'<div class="rt"><img src="{html.escape(it["img"])}" alt=""></div>')
        elif it.get('video'):
            tiles.append(f'<div class="rt"><video src="{html.escape(it["video"])}" muted data-sync="{(at or {}).get("cta", "hook")}"></video></div>')
        elif it.get('text'):
            tiles.append(f'<div class="rt txt"><span>{em(it["text"])}</span></div>')
    return f'<div class="rwall" data-layer {_a(at, "cta", "hook")} data-fx="fade">' + ''.join(tiles) + '</div>' if tiles else ''


def outro_html(design, cta, foot='', title='', dark=False, at=None, wm='center', stake='', example='', maker='', items=None):
    """Closing card markup. The named ending templates (endings.py) map onto these designs: wordmark (centred, tagline,
    CTA), madewith (wordmark + a "Made with <maker>" meta button line, only when the user names the maker), loop (the hook frame again: title + stake, small wordmark),
    try (the CTA + an example request to type), recap (a wall of the video's scenes that settles into the wordmark)."""
    if design not in OUTROS:
        raise SystemExit(f'outro design {design!r}: pick one of {OUTROS}')
    slot = f'<div class="logo-slot" {_a(at, "logo", "hook")} data-fx="fade" data-dur="0.01"><div class="logo"></div></div>'
    footh = f'<div class="foot" {_a(at, "foot", "hook")}>{html.escape(foot)}</div>' if foot else ''
    if design in ('ink', 'light'):
        return f'o-{design}', f'<div class="cta" data-fit="3" data-fit-min="40" {_a(at, "cta", "hook")}>{em(cta)}</div>' + footh + slot
    if design == 'pill':
        t = f'<div class="cta" data-fit="2" {_a(at, "title", "hook")}>{em(title)}</div>' if title else ''
        return 'o-pill', t + f'<div><span class="pillcta" {_a(at, "cta", "hook")} data-fx="pop">{html.escape(cta.replace("*", ""))}</span></div>' + footh + slot
    if design == 'wordmark':   # large centred wordmark + tagline + CTA; `title` (optional) is a closing line above the logo
        return 'o-wordmark' + ('' if dark else ' light') + f' wm-{wm}', (
            (f'<div class="pre" data-fit="2" {_a(at, "title", "hook")}>{em(title)}</div>' if title else '') +
            f'<div class="logo" {_a(at, "logo", "hook")} data-fx="spring"></div>'
            + _tag(tagline(), ' ' + _a(at, "cta", "hook")) +
            f'<div class="url" {_a(at, "foot", "hook")}>{html.escape(cta.replace("*", ""))}</div>')
    if design == 'madewith':   # the ask, the wordmark, then a meta line in an outlined button: what made this video
        return 'o-wordmark wm-made' + ('' if dark else ' light'), (
            f'<div class="pre" data-fit="2" {_a(at, "cta", "hook")}>{em(title or cta)}</div>'
            f'<div class="logo" {_a(at, "logo", "hook")} data-fx="spring"></div>'
            + (f'<div class="made" {_a(at, "foot", "hook")}><span class="mk">Made with</span><span class="mv">{html.escape(maker)}</span></div>' if maker else ''))
    if design == 'try':        # the CTA, then one example request in a prompt box the viewer can copy; small wordmark
        ex = (example or '').strip().strip('"\u201c\u201d')
        return 'o-try' + (' dark' if dark else ''), (
            f'<div class="cta" data-fit="2" data-fit-min="40" {_a(at, "cta", "hook")}>{em(cta)}</div>'
            + (f'<div class="trybox" {_a(at, "foot", "hook")} data-fx="up"><span class="tk">Try</span><span class="tq">\u201c{html.escape(ex)}\u201d</span></div>' if ex else '')
            + f'<div class="logo-slot" {_a(at, "logo", "hook")} data-fx="fade" data-dur="0.01"><div class="logo"></div></div>')
    if design == 'recap':      # the video's scenes as a wall, then a scrim and the wordmark settle over it (~1.2 s later)
        late = 'data-d="1.2"'
        return 'o-wordmark wm-recap' + ('' if dark else ' light'), (
            _recap_wall(items, at) +
            f'<div class="rscrim" data-layer {_a(at, "logo", "hook")} {late} data-fx="fade"></div>'
            f'<div class="rblk" {_a(at, "logo", "hook")} {late} data-fx="fade">'
            f'<div class="logo"></div>'
            + _tag(tagline()) +
            f'<div class="url">{html.escape(cta.replace("*", ""))}</div></div>')
    # loop (shorts): repeat the hook line so the last frame matches the first; small wordmark under it
    return 'o-loop' + (' dark' if dark else ''), (
        f'<div class="ttl" data-fit="4" {_a(at, "title", "hook")}>{em(title or cta)}</div>'
        + (f'<div class="stake" {_a(at, "title", "hook")}>{em(stake)}</div>' if stake else '') +
        f'<div class="foot" {_a(at, "cta", "hook")}>{html.escape(cta.replace("*", ""))}</div>'
        f'<div class="logo-slot" {_a(at, "logo", "hook")} data-fx="fade" data-dur="0.01"><div class="logo"></div></div>')


def section_html(n, title, dark=False, at=None):
    return 's-chapter' + (' dark' if dark else ''), (
        f'<div class="num" {_a(at, "num", "hook")} data-fx="up">{int(n):02d}</div>'
        f'<div class="ttl" data-fit="2" {_a(at, "title", "hook")} data-fx="up">{em(title)}</div>')


def brand_engine(video=None, tmp=None):
    """The folder holding bundle.css + brand.css (+ character.js) for a card: <video>/engine when it was bundled, else a fresh
    bundle in tmp from the kit brand.py resolves (from the video folder or the working folder), else the neutral defaults."""
    if video and os.path.isfile(os.path.join(video, 'engine', 'bundle.css')) and os.path.isfile(os.path.join(video, 'engine', 'brand.css')):
        return os.path.join(video, 'engine')
    tmp = tmp or tempfile.mkdtemp(prefix='card-brand-')
    kit = brand.active_kit(video) if video else brand.resolve(os.getcwd())
    return brand.bundle(kit, tmp) if kit else brand.bundle_neutral(tmp)


def character_script(eng=None):
    """The character script for cards: <engine>/character.js (copied at scaffold), the kit's character.script, else buddy."""
    if eng and os.path.isfile(os.path.join(eng, 'character.js')): return os.path.join(eng, 'character.js')
    b = brand.load(eng) if eng else (_BRAND or brand.load(None))
    sc = ((b.get('character') or {}).get('script') or '') if isinstance(b.get('character'), dict) else ''
    for base in ((b.get('kit') or ''), b.get('_dir') or ''):
        if sc and base and os.path.isfile(os.path.join(base, sc)): return os.path.join(base, sc)
    return os.path.join(HERE, '..', 'assets', 'characters', 'buddy', 'buddy.js')


def page(cls, body, fmt, theme='light', ground=None, eng=None):
    """eng: the folder with bundle.css + brand.css (brand_engine()); brand.css loads after base.css."""
    js = os.path.join(HERE, 'engine.js'); css = os.path.join(HERE, 'base.css')
    eng = eng or brand_engine()
    ch = character_script(eng)
    gs = f' style="--card-dark:{html.escape(ground)}"' if ground else ''
    return (f'<!doctype html><html lang="en" data-fmt="{fmt}" data-theme="{theme}" data-caps="none"{gs}><head><meta charset="utf-8">'
            f'<link rel="stylesheet" href="file://{os.path.abspath(os.path.join(eng, "bundle.css"))}"><link rel="stylesheet" href="file://{css}">'
            f'<link rel="stylesheet" href="file://{os.path.abspath(os.path.join(eng, "brand.css"))}"></head><body>'
            f'<div id="stage"><section class="scene vcard {cls}" data-beats="c">{body}</section><div id="cap"></div></div>'
            f'<script src="file://{js}"></script>' + (f'<script src="file://{os.path.abspath(ch)}"></script>' if os.path.isfile(ch) else '')
            + '</body></html>')


def timed(kind, design):
    """Timings for a standalone card (seconds). Intros: logo, kicker and title on screen at frame 0 ('hook'); the subtitle and
    proof pills rise in at 0.45 s. Outros: the CTA builds in 0.1-0.4 s (the closing card follows a scene, so no poster rule)."""
    if kind == 'intro':
        return {'logo': 'hook', 'kicker': 'hook', 'title': 'hook', 'stake': 'hook', 'sub': '0.45', 'pills': '0.45', 'big': 'hook'}
    if kind == 'outro':
        return {'cta': '0.1', 'title': '0.1', 'foot': '0.4', 'logo': '0.3'}
    return {'num': '0.05', 'title': '0.25'}


def render_card(kind, design, fmt, out, dur=3.0, theme=None, **kw):
    """Render one card to PNG (final state) or MP4 (silent, 30 fps, entrance animation). Returns the output path.
    ground='#RRGGBB' (a live demo's frame colour, brand.color(b, 'frame')): the card inherits the video's ground (a black card
    after a coloured video reads as a different video): light designs turn into their dark variant and every dark ground paints
    this colour, never ink. video=<videoDir>: use that video's engine/ brand files (default: the resolved kit, else neutral)."""
    if kw.get('video'): use_brand(kw['video'])
    at = {**timed(kind, design), **(kw.get('times') or {})}; ground = kw.get('ground')   # times: per-element overrides (s), e.g. {'pills': '5.6'}
    if ground:
        kw['dark'] = True
        design = {'paper': 'ink', 'sting': 'sting', 'light': 'ink', 'pill': 'ink'}.get(design, design) if kind != 'section' else design
    if kind == 'intro':
        cls, body = intro_html(design, kw.get('title', ''), kw.get('kicker', ''), kw.get('sub', ''), kw.get('big', ''), kw.get('dark', False), at, kw.get('pills'), kw.get('stake', ''))
    elif kind == 'outro':
        cls, body = outro_html(design, kw.get('cta', ''), kw.get('foot', ''), kw.get('title', ''), kw.get('dark', False), at, wm=kw.get('wm', 'center'),
                               stake=kw.get('stake', ''), example=kw.get('example', ''), maker=kw.get('maker', ''), items=kw.get('items'))
    else:
        cls, body = section_html(kw.get('n', 1), kw.get('title', ''), kw.get('dark', False), at)
    if kw.get('mascot'):   # the character above the card's block (presenter on the intro, above the line on the outro)
        cw = 220 if fmt == '16x9' else 260   # the pod is the middle 60% of its box: a left-aligned card pulls the box back so the pod lines up with the text
        mg = '0 auto 8px' if design in ('sting', 'wordmark', 'loop') or fmt != '16x9' else f'0 0 8px {-round(cw * .2)}px'
        body = (f'<div class="char" data-char="buddy" data-pose="{html.escape(kw["mascot"])}" data-voice="off" '
                f'style="--cw:{cw}px;margin:{mg};flex:none" data-at="hook"></div>') + body
    tmp = tempfile.mkdtemp(prefix='card-')
    try:
        eng = brand_engine(kw.get('video'), os.path.join(tmp, 'b'))
        if not _BRAND: use_brand(eng)
        open(os.path.join(tmp, 'card.html'), 'w').write(page(cls, body, fmt, theme or ('dark' if kw.get('dark') else 'light'), ground, eng))
        json.dump({'beats': [{'id': 'c', 'start': 0, 'end': dur}], 'lines': [], 'total': dur}, open(os.path.join(tmp, 'timeline.json'), 'w'))
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        node = ['node', os.path.join(HERE, 'render.mjs'), os.path.join(tmp, 'card.html'), fmt, os.path.join(tmp, 'f')]
        if out.endswith('.png'):
            subprocess.run(node + ['--at', f'{dur - 0.05:.2f}'], check=True, stdout=subprocess.DEVNULL)
            shutil.move(os.path.join(tmp, 'f', f'still_{fmt}_01.png'), out)
        else:
            subprocess.run(node + ['--fps', '30'], check=True, stdout=subprocess.DEVNULL)
            subprocess.run(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-framerate', '30', '-i', os.path.join(tmp, 'f', 'f_%05d.jpg'),
                            '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('kind', choices=['intro', 'outro', 'section'])
    ap.add_argument('--design'); ap.add_argument('--fmt'); ap.add_argument('--out', required=True); ap.add_argument('--dur', type=float, default=3.0)
    ap.add_argument('--title', default=''); ap.add_argument('--kicker', default=''); ap.add_argument('--sub', default=''); ap.add_argument('--big', default='')
    ap.add_argument('--cta', default=''); ap.add_argument('--foot', default=''); ap.add_argument('--n', type=int, default=1)
    ap.add_argument('--mascot', '--character', dest='mascot', default='', help='character state above the block (idle, happy, allset, ...)')
    ap.add_argument('--video', help='video folder: use its engine/ brand files (bundle.css, brand.css, brand.json, character.js)')
    ap.add_argument('--stake', default=''); ap.add_argument('--example', default=''); ap.add_argument('--maker', default='')
    ap.add_argument('--dark', action='store_true'); ap.add_argument('--brief'); ap.add_argument('--pills', default='', help='proof items, "A|B|C"')
    a = ap.parse_args()
    if a.brief:
        b = json.load(open(a.brief)); v = b.get('variant', {})
        a.fmt = a.fmt or b.get('aspect'); a.title = a.title or b.get('title', ''); a.kicker = a.kicker or b.get('kicker', '')
        a.cta = a.cta or b.get('cta', ''); a.foot = a.foot or b.get('foot', ''); a.pills = a.pills or '|'.join(b.get('proof') or [])
        if not a.design:
            a.design = v.get('intro') if a.kind == 'intro' else v.get('outro') if a.kind == 'outro' else 'chapter'
            if a.design == 'cold' and a.kind == 'intro':
                a.design = 'ink'  # a live demo has no stage hook scene: a cold-open brief gets the ink card
        a.dark = a.dark or v.get('theme') == 'dark'
    if a.video: use_brand(a.video)
    elif a.brief: use_brand(os.path.dirname(os.path.abspath(a.brief)))
    a.fmt = a.fmt or '16x9'; a.design = a.design or {'intro': 'ink', 'outro': 'ink', 'section': 'chapter'}[a.kind]
    print(render_card(a.kind, a.design, a.fmt, a.out, a.dur, title=a.title, kicker=a.kicker, sub=a.sub, big=a.big, cta=a.cta, foot=a.foot, n=a.n, dark=a.dark,
                      pills=[p.strip() for p in a.pills.split('|') if p.strip()], mascot=a.mascot, stake=a.stake, example=a.example, maker=a.maker,
                      video=a.video or (os.path.dirname(os.path.abspath(a.brief)) if a.brief else None)))


if __name__ == '__main__':
    main()
