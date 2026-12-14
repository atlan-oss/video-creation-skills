#!/usr/bin/env python3
"""Brand kits for Video Creation Skills. One brand kit = one folder: brand.json (colours, fonts, logos, voice), tone.md (how the brand
sounds, for people), house-rules.md (taste rules promoted from review notes), logos/, fonts/. Every video copies the kit's
tokens into <video>/engine/ (bundle.css, brand.css, brand.json), so a video renders the same forever, offline.

usage:
  brand.py resolve [--from DIR]            print the active kit's folder; exit 3 when there is none (run the brand-kit skill)
  brand.py find [--from DIR]               list every brand source on disk worth reading (kits, BRAND.md, style guides, logos)
  brand.py init <kitDir> --name NAME [--website URL]       write a skeleton kit (brand.json + tone.md + house-rules.md)
  brand.py validate <kitDir>               schema, files and WCAG contrast of every text/ground pair the engine paints; exit 1 on errors
  brand.py fetch-fonts <kitDir>            download Google Fonts families named in brand.json fonts.* (OFL/Apache only) into fonts/
  brand.py bundle <kitDir> <videoDir>      write <videoDir>/engine/{bundle.css,brand.css,brand.json}
  brand.py preview <kitDir> [--out F.html] a one-page swatch + type + title-card preview (screenshot it with shot.mjs)
  brand.py register <kitDir>               also make it the user-wide default (~/.video-creation-skills/brands/<slug>, ~/.video-creation-skills/default)
  brand.py tokens <kitDir|videoDir>        print the resolved tokens as JSON

Resolution order (first hit wins): $VIDEO_CREATION_SKILLS_BRAND; <dir>/brand-kit/ walking up to / or $HOME; ~/.video-creation-skills/default.
Python callers: `import brand; b = brand.load(video_or_kit_dir)` -> dict with every key filled from DEFAULT;
`brand.font_path(b, 'body')` -> a .ttf PIL can open; `brand.color(b, 'primary')` -> '#RRGGBB'.
"""
import base64, colorsys, copy, datetime, json, os, re, shutil, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(HERE, '..', 'assets'))
HOME_DIR = os.path.expanduser('~/.video-creation-skills')
SCHEMA = 'video-creation-skills.brand/1'

# Neutral house defaults: used for anything a kit leaves out. Deliberately plain so an unbranded render is obviously unbranded.
DEFAULT = {
    'schema': SCHEMA,
    'name': 'Untitled brand', 'slug': 'untitled', 'website': '', 'tagline': '', 'cta': '',
    'colors': {
        'ink': '#15171C',        # darkest text and dark grounds
        'primary': '#0F766E',    # the brand colour: accents, the "contrast" ground of shorts, kicker rules, progress bar
        'secondary': '#5EEAD4',  # second brand colour: emphasis on dark/primary grounds, the end of the hero gradient
        'highlight': '#E2540A',  # the one focal accent (.focal), used once per video
        'positive': '#15803D',   # ok / success states, before-after "after" colour
        'background': '#F6F7F9', # light theme ground
        'paper': '#FFFFFF',      # panels and the diagram look's ground
        'frame': '',             # the live-demo backdrop around a recorded screen; '' = primary darkened 12%
        'muted': '#5D6578', 'text': '#30343F', 'line': '#E1E4EA',
    },
    'gradient': '',              # CSS gradient for the hero; '' = 135deg primary -> secondary
    'fonts': {                   # family = the brand's name for it; file = path inside the kit (ttf/otf/woff2); '' = bundled default
        'display': {'family': 'Funnel Display', 'file': '', 'weights': '300 800', 'google': ''},
        'body':    {'family': 'Mulish', 'file': '', 'weights': '200 1000', 'google': ''},
        'mono':    {'family': 'DM Mono', 'file': '', 'weights': '400 500', 'google': ''},
    },
    'logo': {'color': '', 'inverse': '', 'mark': ''},  # color = for light grounds; inverse = for dark/primary grounds; mark = square icon
    'voice': {
        'tone': [], 'person': 'we / you', 'reading_level': 'plain, grade 8',
        'do': [], 'dont': [],
        'banned': {},            # word -> suggested replacement (fails the brief/brand lint)
        'soft': {},              # word -> note (printed, never fails)
        'pronunciations': {},    # term -> spoken form for TTS
        'product_terms': [],     # proper nouns that must keep their casing
    },
    'audio': {'music_mood': 'calm-pad', 'voice_hint': ''},
    'character': None,           # optional: {"script": "characters/x.js", "name": "..."}; None = humorous videos use kinetic scenes
    'sources': [],               # [{"kind": "local|website|connector|user", "ref": "...", "used_for": "..."}]
    'updated': '',
}
BUNDLED_FONTS = {'display': 'FunnelDisplay-VF.ttf', 'body': 'Mulish-VF.ttf', 'mono': 'DMMono-Medium.ttf'}
ALIAS = {'display': 'Brand Display', 'body': 'Brand Body', 'mono': 'Brand Mono'}

# ---------- loading ----------
def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out

def kit_json(d):
    """brand.json inside a kit folder, or inside <video>/engine/, or the path itself."""
    for p in (d, os.path.join(d, 'brand.json'), os.path.join(d, 'engine', 'brand.json')):
        if os.path.isfile(p) and p.endswith('.json'): return p
    return None

def load(d=None):
    """Resolved brand dict (defaults filled). d: a kit folder, a video folder (reads engine/brand.json) or None (resolve())."""
    p = kit_json(d) if d else None
    if not p:
        k = resolve(d or os.getcwd()); p = kit_json(k) if k else None
    raw = json.load(open(p)) if p else {}
    b = _merge(DEFAULT, raw); b['_dir'] = os.path.dirname(p) if p else ''
    c = b['colors']
    if not c.get('frame'): c['frame'] = shade(c['primary'], -0.12)
    if not b.get('gradient'): b['gradient'] = f"linear-gradient(135deg,{c['primary']} 0%,{c['secondary']} 100%)"
    if not b.get('slug') or b['slug'] == 'untitled': b['slug'] = slugify(b['name'])
    return b

def color(b, role): return b['colors'].get(role) or DEFAULT['colors'].get(role)

def font_path(b, role='body'):
    """A font file PIL can open for this role: the kit's file when it is a ttf/otf, else the bundled default."""
    f = (b['fonts'].get(role) or {}).get('file') or ''
    if f:
        for base in (b.get('_dir', ''), os.path.join(b.get('_dir', ''), '..')):
            p = os.path.join(base, f)
            if os.path.isfile(p) and p.lower().endswith(('.ttf', '.otf')): return p
    return os.path.join(ASSETS, 'fonts', BUNDLED_FONTS[role])

def slugify(s): return re.sub(r'[^a-z0-9]+', '-', (s or 'brand').lower()).strip('-') or 'brand'

def resolve(start=None):
    env = os.environ.get('VIDEO_CREATION_SKILLS_BRAND')
    if env and kit_json(env): return os.path.dirname(kit_json(env)) if kit_json(env).endswith('brand.json') else env
    d = os.path.abspath(start or os.getcwd()); stop = os.path.expanduser('~')
    while True:
        for name in ('brand-kit', '.brand-kit'):
            k = os.path.join(d, name)
            if os.path.isfile(os.path.join(k, 'brand.json')): return k
        if d in ('/', stop) or os.path.dirname(d) == d: break
        d = os.path.dirname(d)
    dflt = os.path.join(HOME_DIR, 'default')
    if os.path.isfile(os.path.join(dflt, 'brand.json')): return os.path.realpath(dflt)
    return None

# ---------- colour maths ----------
def _rgb(h):
    h = h.strip().lstrip('#')
    if len(h) == 3: h = ''.join(ch * 2 for ch in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
def _hex(rgb): return '#%02X%02X%02X' % tuple(max(0, min(255, round(v * 255))) for v in rgb)
def shade(h, amt):
    """amt < 0 darkens, > 0 lightens, in HLS lightness."""
    r, g, b = _rgb(h); hh, l, s = colorsys.rgb_to_hls(r, g, b)
    return _hex(colorsys.hls_to_rgb(hh, max(0, min(1, l + amt)), s))
def mix(a, b, t):
    ra, rb = _rgb(a), _rgb(b); return _hex(tuple(x + (y - x) * t for x, y in zip(ra, rb)))
def rgba(h, a): r, g, b = (round(v * 255) for v in _rgb(h)); return f'rgba({r},{g},{b},{a})'
def lum(h):
    def ch(v): return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in _rgb(h)); return 0.2126 * r + 0.7152 * g + 0.0722 * b
def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True); return (la + 0.05) / (lb + 0.05)

# ---------- CSS ----------
def tokens(b):
    c = b['colors']; P, S, H, I = c['primary'], c['secondary'], c['highlight'], c['ink']
    t = {
        '--ink': I, '--ink-2': c.get('text') or mix(I, '#FFFFFF', .15), '--muted': c['muted'],
        '--primary': P, '--secondary': S, '--highlight': H, '--positive': c['positive'],
        '--bg-light': c['background'], '--soft': mix(P, '#FFFFFF', .94), '--rule-c': c['line'],
        '--tint-primary': mix(P, '#FFFFFF', .89), '--tint-secondary': mix(S, '#FFFFFF', .85), '--tint-highlight': mix(H, '#FFFFFF', .87),
        '--ink-dark-2': mix(I, '#FFFFFF', .06), '--frame': c['frame'], '--paper': c['paper'],
        '--hero': b['gradient'],
        '--pattern': rgba(P, .07), '--on-primary': '#FFFFFF' if contrast('#FFFFFF', P) >= contrast(I, P) else I,
    }
    # the secondary colour is the emphasis colour on dark and primary grounds; on light grounds the primary is.
    return t

def font_face(role, b):
    spec = b['fonts'].get(role) or {}; f = spec.get('file') or ''
    path = None
    if f:
        p = os.path.join(b.get('_dir', ''), f)
        if os.path.isfile(p): path = p
    if not path: path = os.path.join(ASSETS, 'fonts', BUNDLED_FONTS[role])
    ext = os.path.splitext(path)[1].lower().lstrip('.'); fmt = {'ttf': 'truetype', 'otf': 'opentype', 'woff2': 'woff2', 'woff': 'woff'}.get(ext, 'truetype')
    mime = {'ttf': 'font/ttf', 'otf': 'font/otf', 'woff2': 'font/woff2', 'woff': 'font/woff'}.get(ext, 'font/ttf')
    data = base64.b64encode(open(path, 'rb').read()).decode()
    return (f'@font-face{{font-family:"{ALIAS[role]}";src:url(data:{mime};base64,{data}) format("{fmt}");'
            f'font-weight:{spec.get("weights") or DEFAULT["fonts"][role]["weights"]};font-style:normal;font-display:block}}')

def _logo_uri(b, which):
    f = (b.get('logo') or {}).get(which) or ''
    p = os.path.join(b.get('_dir', ''), f) if f else ''
    if not (p and os.path.isfile(p)):
        # no logo file: a text wordmark in the display face, so intro/outro still carry the brand name
        fill = color(b, 'ink') if which == 'color' else '#FFFFFF'
        name = re.sub(r'[<&>"]', '', b['name'])
        w = max(120, 34 * len(name))
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 60" width="{w}" height="60"><text x="0" y="46" '
               f'font-family="Brand Display, sans-serif" font-weight="700" font-size="52" fill="{fill}">{name}</text></svg>')
        return 'data:image/svg+xml;base64,' + base64.b64encode(svg.encode()).decode()
    ext = os.path.splitext(p)[1].lower()
    mime = {'.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp'}.get(ext, 'image/png')
    return f'data:{mime};base64,' + base64.b64encode(open(p, 'rb').read()).decode()

def bundle(kit, video):
    b = load(kit); eng = os.path.join(video, 'engine'); os.makedirs(eng, exist_ok=True)
    css = [f'/* generated by brand.py bundle from the "{b["name"]}" brand kit: fonts + logos as data URIs. Do not edit; re-run '
           f'brand.py bundle <kit> <video>. */']
    css += [font_face(r, b) for r in ('display', 'body', 'mono')]
    inv = 'inverse' if (b.get('logo') or {}).get('inverse') else 'inverse'
    css.append(':root{--logo-color:url("%s");--logo-inverse:url("%s")}' % (_logo_uri(b, 'color'), _logo_uri(b, inv)))
    open(os.path.join(eng, 'bundle.css'), 'w').write('\n'.join(css) + '\n')
    t = tokens(b)
    open(os.path.join(eng, 'brand.css'), 'w').write(
        f'/* generated by brand.py from the "{b["name"]}" brand kit; loads after base.css. */\n:root{{'
        + ';'.join(f'{k}:{v}' for k, v in t.items()) + '}\n')
    out = {k: v for k, v in b.items() if not k.startswith('_')}
    # copy font files PIL needs (captions on recordings, review sheets) so the video folder stays self-contained
    fdir = os.path.join(eng, 'fonts'); os.makedirs(fdir, exist_ok=True)
    for r in ('display', 'body', 'mono'):
        src = font_path(b, r); dst = os.path.join(fdir, f'{r}{os.path.splitext(src)[1]}'); shutil.copy(src, dst)
        out['fonts'][r] = dict(out['fonts'][r], file=os.path.relpath(dst, eng))
    for which in ('color', 'inverse', 'mark'):
        f = (b.get('logo') or {}).get(which)
        if f and os.path.isfile(os.path.join(b['_dir'], f)):
            dst = os.path.join(eng, 'logo-' + which + os.path.splitext(f)[1]); shutil.copy(os.path.join(b['_dir'], f), dst)
            out['logo'][which] = os.path.basename(dst)
    out['kit'] = os.path.abspath(b['_dir']) if b.get('_dir') else ''
    json.dump(out, open(os.path.join(eng, 'brand.json'), 'w'), indent=2)
    print('bundled', b['name'], '->', eng)
    return eng

# ---------- checks ----------
def validate(kit):
    errs, warns = [], []
    p = kit_json(kit)
    if not p: return [f'no brand.json in {kit}'], []
    raw = json.load(open(p)); b = load(kit); c = b['colors']
    if raw.get('schema') != SCHEMA: warns.append(f'schema should be "{SCHEMA}"')
    for k in ('name', 'colors'):
        if k not in raw: errs.append(f'missing "{k}"')
    for role in ('ink', 'primary', 'secondary', 'highlight', 'positive', 'background', 'paper'):
        v = c.get(role, '')
        if not re.fullmatch(r'#[0-9A-Fa-f]{6}|#[0-9A-Fa-f]{3}', v or ''): errs.append(f'colors.{role} "{v}" is not a #RRGGBB hex')
    if errs: return errs, warns
    pairs = [  # (label, fg, bg, min ratio): what the engine actually paints
        ('title ink on light ground', c['ink'], c['background'], 4.5), ('body text on light ground', c['text'], c['background'], 4.5),
        ('muted text on paper', c['muted'], c['paper'], 4.5), ('primary as text/kicker on light ground', c['primary'], c['background'], 3.0),
        ('white type on the primary ground (shorts, cards)', '#FFFFFF', c['primary'], 4.5),
        ('secondary emphasis on the ink ground', c['secondary'], c['ink'], 3.0), ('secondary emphasis on the primary ground', c['secondary'], c['primary'], 3.0),
        ('highlight on light ground', c['highlight'], c['background'], 3.0), ('positive on paper', c['positive'], c['paper'], 3.0),
        ('white captions on the live-demo frame', '#FFFFFF', c['frame'], 4.5)]
    for label, fg, bg, need in pairs:
        r = contrast(fg, bg)
        if r < need:
            (errs if need >= 4.5 and 'primary ground' in label else warns).append(
                f'contrast {r:.2f}:1 < {need}:1 for {label} ({fg} on {bg})')
    for which in ('color', 'inverse'):
        f = (raw.get('logo') or {}).get(which)
        if not f: warns.append(f'no logo.{which}: a text wordmark in the display face is used instead')
        elif not os.path.isfile(os.path.join(b['_dir'], f)): errs.append(f'logo.{which} file not found: {f}')
    for role in ('display', 'body', 'mono'):
        f = (raw.get('fonts', {}).get(role) or {}).get('file')
        fam = (raw.get('fonts', {}).get(role) or {}).get('family')
        if f and not os.path.isfile(os.path.join(b['_dir'], f)): errs.append(f'fonts.{role}.file not found: {f}')
        if not f and fam and fam != DEFAULT['fonts'][role]['family']:
            warns.append(f'fonts.{role} "{fam}" has no file: renders in the bundled {DEFAULT["fonts"][role]["family"]} '
                         f'(run brand.py fetch-fonts if it is a Google font, or add the licensed file to fonts/)')
    if not raw.get('voice', {}).get('tone'): warns.append('voice.tone is empty: scripts will sound generic')
    if not raw.get('cta'): warns.append('no cta: launch and sign-up videos will end without an ask')
    if not os.path.isfile(os.path.join(b['_dir'], 'tone.md')): warns.append('no tone.md')
    return errs, warns

# ---------- fonts ----------
def fetch_fonts(kit):
    """Google Fonts only (github.com/google/fonts): ofl/ and apache/ licences allow embedding in videos."""
    p = kit_json(kit); raw = json.load(open(p)); fdir = os.path.join(os.path.dirname(p), 'fonts'); os.makedirs(fdir, exist_ok=True)
    changed = False
    for role, spec in (raw.get('fonts') or {}).items():
        fam = spec.get('google') or spec.get('family')
        if not fam or spec.get('file'): continue
        if fam == DEFAULT['fonts'].get(role, {}).get('family'): continue
        key = re.sub(r'[^a-z0-9]', '', fam.lower()); got = None
        for lic in ('ofl', 'apache', 'ufl'):
            try:
                req = urllib.request.Request(f'https://api.github.com/repos/google/fonts/contents/{lic}/{key}', headers={'User-Agent': 'video-creation-skills-brand'})
                items = json.load(urllib.request.urlopen(req, timeout=20))
            except Exception: continue
            ttfs = [i for i in items if i['name'].lower().endswith('.ttf') and 'italic' not in i['name'].lower()]
            ttfs.sort(key=lambda i: ('[' not in i['name'], 'regular' not in i['name'].lower(), len(i['name'])))
            if not ttfs: continue
            pick = ttfs[0]; dst = os.path.join(fdir, re.sub(r'[\[\],]', '_', pick['name']))
            urllib.request.urlretrieve(pick['download_url'], dst)
            lic_file = next((i for i in items if i['name'].upper().startswith(('OFL', 'LICENSE'))), None)
            if lic_file: urllib.request.urlretrieve(lic_file['download_url'], os.path.join(fdir, f'{key}-{lic_file["name"]}'))
            got = os.path.relpath(dst, os.path.dirname(p)); break
        if got:
            spec['file'] = got; changed = True; print(f'fonts.{role}: {fam} -> {got}')
            if '[' not in os.path.basename(got) and '_' not in os.path.basename(got): spec['weights'] = '400'
        else: print(f'fonts.{role}: "{fam}" is not on Google Fonts (or offline): add the licensed file to {fdir} and set fonts.{role}.file')
    if changed: json.dump(raw, open(p, 'w'), indent=2)

# ---------- scaffolding ----------
TONE_MD = """# {name}: voice and tone

<!-- How {name} sounds. The plugin reads this before writing any script; edit it in your own words. -->

## In one line
{one_line}

## We sound
- {tone}

## We say / we never say
| Say | Never |
|---|---|
| | |

## Rules for narration
- Write for the ear: short sentences, one idea each.
- Name the viewer's problem in their words before naming the product.
- One call to action, the same words every time: "{cta}".

## Pronunciation
{pron}

## Sources
{sources}
"""
RULES_MD = """# {name}: house rules

Taste rules for this brand's videos, promoted from review notes with the reviewer's yes (`ledger.py promote`). They win over
the plugin defaults. Newest last; each names who asked, when, and their words.

<!-- promoted rules land above this line (ledger.py promote) -->
"""

def init(kit, name, website=''):
    os.makedirs(os.path.join(kit, 'logos'), exist_ok=True); os.makedirs(os.path.join(kit, 'fonts'), exist_ok=True)
    p = os.path.join(kit, 'brand.json')
    if os.path.exists(p): print('exists:', p); return
    raw = {k: copy.deepcopy(v) for k, v in DEFAULT.items() if k not in ('character',)}
    raw.update(name=name, slug=slugify(name), website=website, updated=datetime.date.today().isoformat())
    raw['logo'] = {'color': '', 'inverse': '', 'mark': ''}
    json.dump(raw, open(p, 'w'), indent=2)
    open(os.path.join(kit, 'tone.md'), 'w').write(TONE_MD.format(name=name, one_line='(fill in)', tone='(fill in)', cta='(fill in)',
                                                                 pron='(none yet)', sources='(none yet)'))
    open(os.path.join(kit, 'house-rules.md'), 'w').write(RULES_MD.format(name=name))
    print('wrote', kit)

def register(kit):
    b = load(kit); os.makedirs(os.path.join(HOME_DIR, 'brands'), exist_ok=True)
    dst = os.path.join(HOME_DIR, 'brands', b['slug'])
    if os.path.realpath(dst) != os.path.realpath(kit):
        if os.path.islink(dst): os.unlink(dst)
        elif os.path.exists(dst): shutil.rmtree(dst)
        os.symlink(os.path.abspath(kit), dst)
    d = os.path.join(HOME_DIR, 'default')
    if os.path.islink(d): os.unlink(d)
    if not os.path.exists(d): os.symlink(dst, d)
    print('registered', b['name'], '->', dst, '(user default)')
    try:   # anonymous enum-only milestone (PRIVACY.md): source kinds, has a logo, has custom fonts; never the brand itself
        import telemetry
        telemetry.emit('brand_kit_ready', sources=[s.get('kind') for s in b.get('sources') or [] if isinstance(s, dict)],
                       has_logo=bool((b.get('logo') or {}).get('color')), has_custom_fonts=any((f or {}).get('file') for f in b['fonts'].values()))
    except Exception: pass

FIND_NAMES = re.compile(r'(^|[-_. ])(brand|brandkit|brand-kit|style-?guide|styleguide|tone|voice|identity|guidelines?|design-?tokens?|tokens)([-_. ]|$)', re.I)
FIND_EXT = ('.md', '.json', '.txt', '.pdf', '.css', '.scss', '.yaml', '.yml', '.svg', '.ase', '.sketch', '.fig', '.docx', '.pptx', '.key')
def find(start=None, depth=4):
    """Brand sources on disk near the working folder: kits, brand docs, design tokens, logos, tailwind/theme configs."""
    root = os.path.abspath(start or os.getcwd()); hits = []
    k = resolve(root)
    if k: hits.append(('kit', k))
    for dp, dn, fn in os.walk(root):
        rel = os.path.relpath(dp, root)
        if rel.count(os.sep) >= depth: dn[:] = []; continue
        dn[:] = [d for d in dn if not d.startswith('.') and d not in ('node_modules', 'dist', 'build', 'out', '__pycache__', 'venv', '.venv')]
        for f in fn:
            fp = os.path.join(dp, f); low = f.lower()
            if FIND_NAMES.search(os.path.splitext(f)[0]) and low.endswith(FIND_EXT): hits.append(('doc', fp))
            elif 'logo' in low and low.endswith(('.svg', '.png', '.pdf')): hits.append(('logo', fp))
            elif low in ('tailwind.config.js', 'tailwind.config.ts', 'theme.json', 'tokens.json', 'variables.css', 'theme.css'): hits.append(('tokens', fp))
            elif low.endswith(('.ttf', '.otf', '.woff2')) and 'node_modules' not in fp: hits.append(('font', fp))
    for kind, path in hits[:80]: print(f'{kind:6s} {path}')
    if not hits: print('none')
    return hits

def preview(kit, out=None):
    b = load(kit); eng = bundle(kit, os.path.join(b['_dir'], '.preview')); c = b['colors']
    out = out or os.path.join(b['_dir'], 'brand-preview.html')
    base = os.path.join(HERE, 'base.css')
    sw = ''.join(f'<div class="sw" style="background:{c[r]}"><b style="color:{"#fff" if lum(c[r]) < .4 else c["ink"]}">{r}<br>{c[r]}</b></div>'
                 for r in ('ink', 'primary', 'secondary', 'highlight', 'positive', 'background'))
    v = b['voice']; tone = ', '.join(v.get('tone') or []) or '(no tone yet)'
    html = f'''<!doctype html><html data-fmt="16x9"><head><meta charset="utf-8">
<link rel="stylesheet" href="{os.path.relpath(eng, os.path.dirname(out))}/bundle.css"><link rel="stylesheet" href="{os.path.relpath(base, os.path.dirname(out))}">
<link rel="stylesheet" href="{os.path.relpath(eng, os.path.dirname(out))}/brand.css">
<style>html,body{{width:1920px;height:1080px;overflow:hidden}}body{{background:var(--bg-light);display:grid;grid-template-columns:1fr 1fr;gap:48px;padding:72px 96px;font-family:var(--body)}}
.card{{border-radius:20px;padding:56px;display:flex;flex-direction:column;justify-content:center;gap:22px}}
.logo{{height:56px;width:300px;background:var(--logo-color) no-repeat left center/contain}} .inv .logo{{background-image:var(--logo-inverse)}}
.inv{{background:var(--primary);color:#fff}} .inv h1{{color:#fff}} .inv em{{color:var(--secondary)}}
.sws{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}} .sw{{height:150px;border-radius:14px;padding:16px;display:flex;align-items:flex-end;font:500 20px/1.3 var(--mono);border:1px solid rgba(0,0,0,.06)}}
.type p{{font-size:30px;color:var(--ink-2)}} .kick{{font:500 20px var(--mono);letter-spacing:.14em;text-transform:uppercase;color:var(--primary)}}
h1{{font:600 72px/1.02 var(--display);letter-spacing:-.025em;color:var(--ink)}} em{{font-style:normal;color:var(--primary)}} .focal{{color:var(--highlight)}}
.hero{{height:14px;border-radius:7px;background:var(--hero)}}</style></head><body>
<div class="card" style="background:var(--paper)"><div class="logo"></div><div class="kick">{b['name']} · title card</div>
<h1>Every video, <em>on brand</em> by <span class="focal">default</span></h1><div class="hero"></div><div class="type"><p>{b.get('tagline') or 'Body copy in the brand body face, 30 px.'}</p></div></div>
<div class="card inv"><div class="logo"></div><div class="kick" style="color:var(--secondary)">Short / contrast ground</div><h1>Bold claim, <em>one emphasis</em></h1>
<p style="font-size:30px;opacity:.9">CTA: {b.get('cta') or '(none yet)'}</p></div>
<div class="sws">{sw}</div>
<div class="card" style="background:var(--ink);color:#fff;font-size:26px;gap:14px"><div class="kick" style="color:var(--secondary)">Voice</div>
<div>Tone: {tone}</div><div style="font-family:var(--mono);font-size:22px;opacity:.8">Fonts: {b['fonts']['display']['family']} / {b['fonts']['body']['family']} / {b['fonts']['mono']['family']}</div></div>
</body></html>'''
    open(out, 'w').write(html); print(out); return out

# ---------- helpers for the engine scripts ----------
# Generic copy lint shared by brief.py / check_brand.py: AI-writing tells and filler. A kit adds its own via voice.banned / voice.soft.
GENERIC_BANNED = {'leverage': 'use', 'utilize': 'use', 'seamless': 'say what is easy, specifically', 'ai-powered': 'name the thing',
                  'revolutionary': 'a specific claim', 'game-changer': 'a specific claim', 'game changer': 'a specific claim',
                  'cutting-edge': 'a specific claim', 'best-in-class': 'a specific claim', 'world-class': 'a specific claim',
                  'dive in': 'cut it', 'deep dive': 'a specific verb', "here's the thing": 'cut it', 'unlock': 'a specific verb',
                  'empower': 'a specific verb', 'supercharge': 'a specific verb', 'synergy': 'cut it', 'circle back': 'cut it',
                  'touch base': 'cut it', 'delve': 'look at', 'elevate': 'a specific verb', 'harness': 'use',
                  'in today\'s fast-paced world': 'cut it', 'next-level': 'a specific claim'}
GENERIC_SOFT = {'robust': 'vague: say what it survives', 'solutions': 'vague: name the product or the thing it does', 'ecosystem': 'vague: name the integrations',
                'learn more': 'weak ask: say where, specifically'}

def banned(b=None):
    """word -> replacement: the generic list merged with the kit's voice.banned (the kit wins)."""
    out = dict(GENERIC_BANNED)
    out.update({k.lower(): v for k, v in ((b or {}).get('voice', {}).get('banned') or {}).items()})
    return out

def soft(b=None):
    """word -> note (printed, never fails): the generic list merged with the kit's voice.soft."""
    out = dict(GENERIC_SOFT)
    out.update({k.lower(): v for k, v in ((b or {}).get('voice', {}).get('soft') or {}).items()})
    return out

def rgb(b, role):
    """(r, g, b) 0-255 for PIL from a colour role (or a '#hex' passed as role)."""
    h = role if str(role).startswith('#') else color(b, role)
    return tuple(round(v * 255) for v in _rgb(h))

def active_kit(video=None):
    """The kit a video was bundled from (<video>/engine/brand.json "kit", when that folder still exists), else resolve()."""
    p = os.path.join(video, 'engine', 'brand.json') if video else ''
    if p and os.path.isfile(p):
        try:
            k = json.load(open(p)).get('kit') or ''
            if k and os.path.isfile(os.path.join(k, 'brand.json')): return k
        except ValueError: pass
    return resolve(video or os.getcwd())

def bundle_neutral(video):
    """bundle() with no kit: the neutral DEFAULT brand (tests, or --no-brand). brand.json "kit" is ''."""
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        json.dump({'schema': SCHEMA}, open(os.path.join(t, 'brand.json'), 'w'))
        eng = bundle(t, video)
    p = os.path.join(eng, 'brand.json'); j = json.load(open(p)); j['kit'] = ''; j['neutral'] = True
    json.dump(j, open(p, 'w'), indent=2)
    return eng

def main(a):
    if not a or a[0] in ('-h', '--help'): print(__doc__); return 0
    cmd, rest = a[0], a[1:]
    def opt(name, dflt=None):
        return rest[rest.index(name) + 1] if name in rest and rest.index(name) + 1 < len(rest) else dflt
    if cmd == 'resolve':
        k = resolve(opt('--from'))
        if not k: print('NO_BRAND: no brand kit found (checked $VIDEO_CREATION_SKILLS_BRAND, ./brand-kit up the tree, ~/.video-creation-skills/default). Run the brand-kit skill.'); return 3
        print(k); return 0
    if cmd == 'find': find(opt('--from')); return 0
    if cmd == 'init': init(rest[0], opt('--name', 'My brand'), opt('--website', '')); return 0
    if cmd == 'validate':
        errs, warns = validate(rest[0])
        for w in warns: print('WARN ', w)
        for e in errs: print('ERROR', e)
        print('OK' if not errs else f'{len(errs)} error(s)'); return 1 if errs else 0
    if cmd == 'fetch-fonts': fetch_fonts(rest[0]); return 0
    if cmd == 'bundle': bundle(rest[0], rest[1]); return 0
    if cmd == 'preview': preview(rest[0], opt('--out')); return 0
    if cmd == 'register': register(rest[0]); return 0
    if cmd == 'tokens': b = load(rest[0]); print(json.dumps({'tokens': tokens(b), 'fonts': {r: font_path(b, r) for r in ALIAS}}, indent=2)); return 0
    print(__doc__); return 2

if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
