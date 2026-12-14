#!/usr/bin/env python3
"""Ending templates: a small named set of closing cards to choose between (reviewers wanted a few templates
to keep changing or choosing between, not one fixed ending). Cards use the video's brand kit (<dir>/engine/ brand files).

usage: endings.py <dir>                      list the templates and which one the brief uses now
       endings.py <dir> --sheet              render every template for this video into out/endings_sheet.png
                                             (one still each in out/endings/<name>.png); changes nothing else
       endings.py <dir> --pick <name>        set brief variant.outro (and variant.wm) to that template
       endings.py <dir> --pick <name> --apply   also swap the outro <section> in stage.html (cards.json for the diagram
                                             look) for the new design; then rebuild (build_video.sh <dir> video)

Templates (each maps onto a cards.py outro design; all carry the wordmark, all inherit the video's ground):
  wordmark   the wordmark centred with the tagline and the CTA
  made-with  the CTA, the wordmark, and a "Made with ..." meta line in an outlined button (brief "made_with")
  loop       back to the hook frame: the title and the stake again, a small wordmark (shorts loop cleanly)
  try        the CTA and one example request to type, in a prompt box (brief "example")
  recap      a wall of the video's own scenes that settles into the wordmark (footage/ stills, else beat captions)

Launch and reel videos offer the sheet by default at the review step (SKILL.md step 6). The sheet uses the brief's title,
CTA, stake, aspect and theme, so what you pick is what the video gets.
"""
import argparse, glob, json, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import brand, cards

ENDINGS = {   # name: (cards.py outro design, extra variant keys, one-line description)
    'wordmark':  ('wordmark', {'wm': 'center'}, 'wordmark centred, tagline and CTA'),
    'made-with': ('madewith', {}, 'CTA, wordmark, "Made with" button line'),
    'loop':      ('loop', {}, 'back to the hook frame: title + stake'),
    'try':       ('try', {}, 'CTA + an example request to type'),
    'recap':     ('recap', {}, 'wall of the video\'s scenes settles into the wordmark'),
}
DESIGN_TO_NAME = {d: n for n, (d, _, _) in ENDINGS.items()}


def current(b):
    v = b.get('variant', {})
    o = v.get('outro', '')
    return DESIGN_TO_NAME.get(o, o) if not (o == 'wordmark' and v.get('wm') not in (None, 'center')) else f'wordmark ({v.get("wm")})'


def example_request(d, b):
    """The Try line: brief "example", else the first quoted request in the script, else empty."""
    if b.get('example'):
        return b['example']
    bj = json.load(open(os.path.join(d, 'beats.json'))) if os.path.exists(os.path.join(d, 'beats.json')) else {}
    for bt in bj.get('beats', []):
        for ln in bt.get('lines', []):
            m = re.search(r'["“]([^"”]{12,90})["”]', (ln.get('cap') or '') + ' ' + (ln.get('say') or ''))
            if m:
                return m.group(1).strip()
    return ''


def recap_items(d, tmp, stage=False):
    """Recap tiles: one frame from each clip or still in footage/ (up to 9), else the beats' first captions. stage=True:
    the stage plays the clips themselves (paths relative to the video folder)."""
    items = []
    clips = sorted(f for f in glob.glob(os.path.join(d, 'footage', '*')) if os.path.isfile(f) and re.search(r'\.(mp4|mov|webm|png|jpe?g)$', f, re.I))
    wall = [f for f in clips if os.path.basename(f).startswith('w_')] or clips   # prefer the wall cuts when a video made them
    for f in wall[:9]:
        if stage:
            items.append({'video' if f.lower().endswith(('.mp4', '.mov', '.webm')) else 'img': os.path.relpath(f, d)}); continue
        if re.search(r'\.(png|jpe?g)$', f, re.I):
            items.append({'img': f}); continue
        png = os.path.join(tmp, os.path.basename(f) + '.png')
        r = subprocess.run(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-ss', '1.0', '-i', f, '-frames:v', '1', png])
        if r.returncode == 0 and os.path.exists(png):
            items.append({'img': png})
    if items:
        return items
    bj = json.load(open(os.path.join(d, 'beats.json'))) if os.path.exists(os.path.join(d, 'beats.json')) else {}
    for bt in bj.get('beats', [])[1:-1][:9]:
        ln = (bt.get('lines') or [{}])[0]
        t = (ln.get('cap') or ln.get('say') or bt.get('sub') or bt.get('value') or '').split('.')[0].strip()
        if t:
            items.append({'text': t[:60]})
    return items


def card_kw(d, b, tmp, name):
    v = b.get('variant', {}); theme = v.get('theme', 'light'); dark = theme in ('dark', 'contrast')
    design, extra, _ = ENDINGS[name]
    kw = dict(cta=b.get('cta', ''), foot=b.get('foot', ''), title=b.get('title', '') if name == 'loop' else '',
              dark=dark, theme=theme, wm=extra.get('wm', v.get('wm', 'center')), stake=b.get('hook_stake', ''),
              example=example_request(d, b), maker=b.get('made_with', ''))
    if name == 'recap':
        kw['items'] = recap_items(d, tmp)
    kw['video'] = d
    return design, kw


def sheet(d, b):
    from PIL import Image, ImageDraw, ImageFont
    out = os.path.join(d, 'out'); sd = os.path.join(out, 'endings'); os.makedirs(sd, exist_ok=True)
    fmt = b.get('aspect', '16x9'); cur = current(b).split(' ')[0]
    tmp = tempfile.mkdtemp(prefix='endings-'); paths = []
    try:
        for name in ENDINGS:
            design, kw = card_kw(d, b, tmp, name)
            p = os.path.join(sd, f'{name}.png')
            cards.render_card('outro', design, fmt, p, dur=3.0, **kw)
            paths.append((name, p)); print('rendered', p)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ims = [Image.open(p).convert('RGB') for _, p in paths]
    tw = 720 if ims[0].width >= ims[0].height else 400; th = round(ims[0].height * tw / ims[0].width)
    cols = 3 if tw == 720 else 5; rows = -(-len(ims) // cols); pad, lab = 28, 64
    W = cols * tw + (cols + 1) * pad; H = rows * (th + lab) + (rows + 1) * pad + 70
    S = Image.new('RGB', (W, H), (246, 246, 248)); g = ImageDraw.Draw(S)
    br = brand.load(d); INK, ACC, MUT = brand.rgb(br, 'ink'), brand.rgb(br, 'primary'), brand.rgb(br, 'muted')
    def font(sz):
        try: return ImageFont.truetype(brand.font_path(br, 'body'), sz)
        except OSError: return ImageFont.load_default()
    g.text((pad, 24), f'{b.get("slug") or os.path.basename(d)}: ending templates   (pick one: endings.py <dir> --pick <name>)', fill=INK, font=font(26))
    for i, ((name, _), im) in enumerate(zip(paths, ims)):
        x = pad + (i % cols) * (tw + pad); y = 70 + pad + (i // cols) * (th + lab + pad)
        S.paste(im.resize((tw, th), Image.LANCZOS), (x, y))
        on = name == cur
        if on:
            g.rectangle([x - 5, y - 5, x + tw + 4, y + th + 4], outline=ACC, width=5)
        g.text((x, y + th + 12), f'{name}{"  (current)" if on else ""}', fill=ACC if on else INK, font=font(24))
        g.text((x, y + th + 40), ENDINGS[name][2], fill=MUT, font=font(18))
    sp = os.path.join(out, 'endings_sheet.png'); S.save(sp); print('sheet', sp); return sp


def apply_stage(d, b):
    """Swap the outro section for the picked design, keeping the section's own attributes (beat, transition, ground)."""
    v = b['variant']; name = DESIGN_TO_NAME[v['outro']]
    tmp = tempfile.mkdtemp(prefix='endings-'); design, kw = card_kw(d, b, tmp, name); shutil.rmtree(tmp, ignore_errors=True)
    bj = json.load(open(os.path.join(d, 'beats.json'))); l0 = bj['beats'][-1]['id']
    if name == 'recap':   # in a stage the wall plays the video's own clips
        kw['items'] = recap_items(d, None, stage=True)
    at = {'cta': f'{l0}_0', 'title': 'hook' if name == 'loop' else f'{l0}_0', 'foot': f'{l0}_0', 'logo': f'{l0}_0'}
    cards.use_brand(d)   # the wordmark outros carry this video's tagline
    cls, body = cards.outro_html(design, kw['cta'], kw['foot'], kw['title'], kw['dark'], at, wm=kw['wm'], stake=kw['stake'],
                                 example=kw['example'], maker=kw['maker'], items=kw.get('items'))
    pat = re.compile(r'<section class="scene vcard o-[^"]*"([^>]*)>.*?</section>', re.S)
    for f in ('cards.json', 'stage.html'):
        p = os.path.join(d, f)
        if not os.path.exists(p):
            continue
        if f == 'cards.json':
            cj = json.load(open(p)); m = pat.search(cj.get('outro', ''))
            if not m: continue
            cj['outro'] = f'<section class="scene vcard {cls}"{m.group(1)}>{body}</section>'; json.dump(cj, open(p, 'w'), indent=1)
            print(f'{f}: outro -> {name}; run python3 gen_stage.py in {d}'); return
        st = open(p).read(); m = list(pat.finditer(st))
        if not m:
            print(f'{f}: no outro section found; edit it by hand'); return
        m = m[-1]; open(p, 'w').write(st[:m.start()] + f'<section class="scene vcard {cls}"{m.group(1)}>{body}</section>' + st[m.end():])
        print(f'{f}: outro -> {name}; rebuild with build_video.sh {d} video'); return


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('dir'); ap.add_argument('--sheet', action='store_true'); ap.add_argument('--pick', choices=list(ENDINGS))
    ap.add_argument('--apply', action='store_true', help='with --pick: also swap the outro in stage.html / cards.json')
    a = ap.parse_args(); d = os.path.abspath(a.dir)
    bp = os.path.join(d, 'brief.json')
    if not os.path.exists(bp):
        bp = os.path.join(os.path.dirname(d), 'brief.json')
    if not os.path.exists(bp):
        sys.exit(f'{d}: no brief.json')
    b = json.load(open(bp))
    if a.pick:
        design, extra, _ = ENDINGS[a.pick]; v = b.setdefault('variant', {})
        if v.get('intro') == 'gradient' and design == 'pill':
            sys.exit('one hero gradient per video: the intro is the gradient')
        v['outro'] = design; v.update(extra); json.dump(b, open(bp, 'w'), indent=1)
        print(f'brief: variant.outro = {design}' + (f', wm = {extra["wm"]}' if extra.get('wm') else '') + f'  ({a.pick})')
        if a.pick == 'try' and not b.get('example'): print(f'brief: set "example" (the request on the card); now: {example_request(d, b)!r}')
        if a.apply: apply_stage(d, b)
        elif os.path.exists(os.path.join(d, 'stage.html')): print('stage.html still has the old outro: re-run with --apply, then rebuild')
    if a.sheet:
        sheet(d, b)
    if not (a.pick or a.sheet):
        cur = current(b)
        for n, (dz, _, desc) in ENDINGS.items():
            print(f'  {"*" if cur.split(" ")[0] == n else " "} {n:10s} {desc}')
        print(f'current: {cur or "none"}.  endings.py {a.dir} --sheet renders them all for this video')


if __name__ == '__main__':
    main()
