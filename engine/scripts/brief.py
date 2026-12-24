#!/usr/bin/env python3
"""Video brief: intake, series variation and scaffolding. Everything downstream reads <video>/brief.json.
references/intake.md explains the questions; assets/layouts/styles.json is the style system.

  brief.py infer "<the user's request>" [--out brief.json]   draft brief + at most 3 questions for what it could not infer
  brief.py resolve <brief.json> [--seed N]                    pick the seeded look (intro/outro/transition/bg/layout/caps/music/voice)
  brief.py check <brief.json>                                 schema + brand copy checks (banned words, em dashes)
  brief.py scaffold <dir> --type <style> [--look diagram|scenes|film|plugin-launch] [--format 9x16] [--seed N] [--title T] [--kicker K] [--cta C]
                   [--from draft.json] [--request R] [--audience A] [--platform P] [--length S] [--source F] [--external|--internal]
                   [--hook-stake S] [--subject S] [--proof "A|B|C"] [--surface web|desktop|cli] [--brand KIT | --no-brand]
                                                              brief.json, beats.json, stage.html, engine/ (per-project copy,
                                                              with the brand kit bundled in: bundle.css, brand.css, brand.json,
                                                              character.js). No kit found: exit 3 (run the brand-kit skill).
                                                              --from takes the brief infer wrote (or any brief): its audience,
                                                              platform, length, source, external, request are kept; flags win.
                                                              slides-then-demo: <dir>/brief.json + slides/ (stage) + story.json
                                                              + demo/ (new_demo.sh --no-intro when --surface is given)
Seeds: every dimension changes between seed N and N+1 (index = seed*prime mod n), so consecutive videos in a series never
share an intro, outro, transition or background. Without --seed, scaffold uses (number of sibling briefs + 1)."""
import argparse, json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SK = os.path.dirname(HERE)
sys.path.insert(0, HERE)
STY = json.load(open(os.path.join(SK, 'assets', 'layouts', 'styles.json')))
PRIMES = {'intro': 7, 'outro': 11, 'tr': 13, 'bgx': 17, 'layout': 19, 'theme': 23, 'caps': 29, 'music': 31, 'voice': 37}
# Copy lint: brand.py's small generic list (AI-writing tells, filler) merged with the brand kit's voice.banned / voice.soft.
# BANNED / SOFT are filled by use_brand() (scaffold resolves the kit; infer / check read the kit near the brief or the cwd).
import brand as _brand
BRAND = None; BANNED = dict(_brand.GENERIC_BANNED); SOFT = dict(_brand.GENERIC_SOFT)


def use_brand(b):
    """Make b (a brand.load() dict) the active brand: its banned / soft words join the generic lists and its cta is the default."""
    global BRAND, BANNED, SOFT
    BRAND = b; BANNED = _brand.banned(b); SOFT = _brand.soft(b)
    return b


FMTS = {'9x16': ['vertical', '9:16', '9x16', 'tiktok', 'reel', 'reels', 'youtube shorts', 'instagram stories'], '1x1': ['square', '1:1', '1x1', 'feed post'],
        '4x5': ['4:5', '4x5', 'portrait'], '16x9': ['16:9', '16x9', 'landscape', 'widescreen']}
# exec first: "data and AI leaders" is an exec audience even when "team" appears elsewhere in the request
AUD = {'exec': ['exec', 'executive', 'cxo', 'cdo', 'cio', 'board', 'leadership', 'leader', 'vp', 'head of', 'heads of', 'director', 'c-suite', 'decision maker'],
       'customer': ['customer', 'prospect', 'external', 'buyer', 'client'],
       'practitioner': ['engineer', 'analyst', 'data team', 'practitioner', 'developer', 'admin', 'steward', 'builder'],
       'internal': ['internal', 'all-hands', 'all hands', 'our team', 'enablement', 'csm', 'onboarding', 'sales team', 'new hire', 'teammate']}
PLAT = {'tiktok': ['tiktok'], 'reels': ['reel', 'instagram'], 'shorts': ['youtube shorts', 'shorts'], 'linkedin': ['linkedin'], 'youtube': ['youtube'],
        'docs': ['docs', 'documentation', 'help center'], 'slack': ['slack'], 'web': ['website', 'landing page']}
SURF = {'cli': ['terminal', 'cli', 'command line'], 'desktop': ['desktop app'], 'web': []}
VOICE_RATE = {}   # Kokoro synthesises at 1.0 for every voice (per-voice rates made speech sound off); pace comes from "pause" and "gap"


def pick(seed, dim, opts):
    return opts[(seed * PRIMES[dim] + len(dim)) % len(opts)] if opts else None


LOOKS = {k: v for k, v in STY.get('looks', {}).items() if not k.startswith('_')}
TYPE_ALIAS = {'concept': 'concept-explainer', 'explainer': 'concept-explainer', 'humour': 'humorous-explainer', 'humor': 'humorous-explainer',
              'humorous': 'humorous-explainer', 'funny': 'humorous-explainer', 'demo': 'product-demo', 'short': 'short-vertical',
              'vertical': 'short-vertical', 'story': 'multi-surface-story', 'slides': 'slides-then-demo', 'sizzle': 'reel', 'teaser-reel': 'reel'}


def look_for(ty, req='', ask=None):
    """The look (styles.json "looks"): --look wins, then a look the request names (diagram / character...), else the type's
    default (concept-explainer -> diagram, humorous-explainer -> scenes; other types have none)."""
    if ask: return ask
    r = ' ' + (req or '').lower() + ' '
    for k, v in LOOKS.items():
        if any(_has(r, t) for t in v.get('triggers', [])): return k
    return STY['styles'].get(ty, {}).get('look')


def style_of(ty, look=None):
    """The type's style with its look's own overrides on top (styles.json looks.<look>.style: a narrated look of a voice-free type)."""
    return {**STY['styles'][ty], **LOOKS.get(look or '', {}).get('style', {})}


def _has(r, w): return re.search(r'(?<![a-z])' + re.escape(w) + r'(?![a-z])', r)


def infer(req):
    """Draft brief from the request. Trigger words score by length; a style's "strong" phrases (styles.json) add 25 each, so
    "short slides first, then the real product" is slides-then-demo (not short-vertical) and "a how-to" is a tutorial."""
    r = ' ' + req.lower() + ' '; scores = {}
    for k, s in STY['styles'].items():
        scores[k] = sum(len(t) for t in s['triggers'] if _has(r, t)) + 25 * sum(1 for t in s.get('strong', []) if _has(r, t))
    ty = max(scores, key=scores.get) if max(scores.values()) else None
    # which type (route.py): a type the user named always wins; else the source's content; else the request's
    # weak words, where a named product surface means a demo ("a video about the export dialog"); else concept-explainer
    import route
    src0 = re.search(r'[\w./~-]+\.(?:md|html|txt)(?:#[\w-]+)?', req); srcp = os.path.expanduser(src0.group(0).split('#')[0]) if src0 else ''
    a = route.asked(req); why = ''
    if a: ty, frm = a, 'asked'
    elif srcp and os.path.isfile(srcp): ty, why, _ = route.route(open(srcp, errors='ignore').read()); frm = 'content'
    elif route.product_named(req) and ty in (None, 'concept-explainer'):
        why = f'names a product surface ("{route.product_named(req)}")' + (' and asks to explain it' if ty else '')
        ty, frm = ('slides-then-demo' if ty else 'product-demo'), 'request'
    else: frm = 'request' if ty else 'default'
    s = STY['styles'][ty or 'concept-explainer']
    fmt = next((f for f, ws in FMTS.items() for w in ws if _has(r, w)), None)
    # "launch reel" / "sizzle reel" name the reel type, not a vertical format: only an explicit 9:16 / vertical word counts
    aud = next((a for a, ws in AUD.items() for w in ws if re.search(r'(?<![a-z])' + re.escape(w), r)), None)
    plat = next((p for p, ws in PLAT.items() for w in ws if _has(r, w)), None)
    surf = next((k for k, ws in SURF.items() for w in ws if _has(r, w)), None)
    if ty == 'reel' and fmt == '9x16' and not any(_has(r, w) for w in ('vertical', '9:16', '9x16', 'tiktok', 'youtube shorts', 'instagram stories')): fmt = None
    if ty == 'reel' and plat == 'reels' and not _has(r, 'instagram'):
        plat = next((p for p, ws in PLAT.items() if p != 'reels' for w in ws if _has(r, w)), None)
    hum = 'bold' if re.search(r'funny|hilarious|\bjoke|\bmeme', r) else 'light' if re.search(r'\blight-hearted|\blighthearted|\bplayful|\bwitty|\bfun\b|\blight touch', r) else None
    # aspect follows the platform when the request names no format: LinkedIn feed = 1:1 (4:5 for a vertical style),
    # TikTok / Reels / Shorts = 9:16, YouTube / docs / web = 16:9 (intake.md)
    if not fmt and plat:
        fmt = {'tiktok': '9x16', 'reels': '9x16', 'shorts': '9x16', 'linkedin': '4x5' if s['aspect'] == '9x16' else '1x1'}.get(plat, '16x9' if s['aspect'] != '9x16' else None)
    m = re.search(r'(\d+)\s*(?:-|\s)?\s*(s|sec|second|min|minute)', r)
    length = (int(m.group(1)) * (60 if m.group(2).startswith('m') else 1)) if m else None
    if not length and re.search(r'\b(short|quick|brief)\b', r): length = s['length_s'][0]     # "a short video" = brief, not vertical
    src = re.search(r'[\w./~-]+\.(?:md|html|pdf|docx|txt)(?:#[\w-]+)?', req)
    b = {'type': ty or 'concept-explainer', 'request': req, 'audience': aud or 'practitioner', 'tone': s['tone'],
         'humour': hum or s['humour'], 'length_s': length or s['length_s'][0] + (s['length_s'][1] - s['length_s'][0]) // 3,
         'aspect': fmt or s['aspect'], 'platform': plat or s['platform'], 'source': src.group(0) if src else None,
         'external': aud in ('customer', 'exec') or plat in ('linkedin', 'reels', 'tiktok', 'shorts', 'youtube', 'web'),
         'title': '', 'kicker': '', 'cta': default_cta(s, aud), 'hook_stake': '', 'seed': None, 'variant': {}, 'inferred': [], 'assumed': [],
         'type_from': frm}
    if why: b['_route'] = why
    if surf: b['surface'] = surf
    lk = look_for(b['type'], req)
    if lk: b['look'] = lk
    notes = soft_notes(req)
    if notes: b['notes'] = notes
    for k, v in (('type', ty), ('aspect', fmt), ('audience', aud), ('humour', hum), ('length_s', length), ('platform', plat), ('source', b['source'])):
        (b['inferred'] if v else b['assumed']).append(k)
    # ask only what changes the video and cannot be inferred; never more than 3, each with a recommended default
    qs = []
    if not b['source']:
        qs.append({'field': 'source', 'q': 'Which doc or section is the source of truth for the claims?', 'default': 'the page you have open; no claims beyond it'})
    if frm in ('request', 'default'):      # asked or read from the source: no question
        qs.append({'field': 'type', 'q': 'What kind of video? (' + ', '.join(x['label'].split(' (')[0].lower() for x in STY['styles'].values()) + ')',
                   'default': b['type'] + (f' ({why})' if why else '')})
    if not aud:
        qs.append({'field': 'audience', 'q': 'Who watches it: practitioners, execs, customers, or our own team?', 'default': 'practitioner'})
    if not fmt and b['type'] not in ('short-vertical',) and plat in ('linkedin', None):
        qs.append({'field': 'aspect', 'q': 'Where will it be posted (sets the aspect ratio)?', 'default': f"{b['aspect']} for {b['platform']}"})
    if not hum and b['type'] in ('short-vertical', 'launch', 'before-after'):
        qs.append({'field': 'humour', 'q': 'Straight, or with a light joke?', 'default': s['humour']})
    b['questions'] = qs[:3]
    return b


SALES_CTA = re.compile(r'demo|book|see it|sign up|get started|\.com|\.io|https?:', re.I)


def default_cta(s, aud):
    """The style's own ask ("Read the full section", "Follow for part two") unless it is a sales ask, which comes from the
    brand kit's cta ('' when the kit has none: the outro then shows no CTA line). An internal video never ends on a demo ask."""
    c = s.get('cta') or ''
    if not c or SALES_CTA.search(c): c = (BRAND or {}).get('cta') or ''
    return 'Try it yourself' if aud == 'internal' and SALES_CTA.search(c) else c


def soft_notes(text):
    t = (text or '').lower()
    return [f'"{w}": {why}' for w, why in SOFT.items() if _has(' ' + t + ' ', w)]


def resolve(b, seed=None):
    s = style_of(b['type'], b.get('look')); seed = int(seed if seed is not None else (b.get('seed') or 1)); b['seed'] = seed
    la = LOOKS.get(b.get('look') or '', {}).get('allow', {})
    allow = {d: ([o for o in s['allow'][d] if o in la[d]] or la[d]) if la.get(d) else s['allow'][d] for d in s['allow']}
    v = {d: pick(seed, d, allow[d]) for d in ('intro', 'outro', 'tr', 'bgx', 'layout', 'theme', 'caps', 'music')}
    if v['intro'] == 'gradient' and v['outro'] == 'pill':          # one hero-gradient frame per video
        alt = [o for o in allow['outro'] if o != 'pill']; v['outro'] = pick(seed, 'outro', alt) if alt else 'ink'
    if b.get('aspect') == '9x16' and v['caps'] == 'box' and b['type'] in ('short-vertical',):
        v['caps'] = 'pop'
    if v['caps'] == 'stroke' and v['theme'] == 'light':   # stroke captions only on dark grounds: the ink pill on paper
        v['caps'] = 'box'
    if v['caps'] == 'stroke' and v['theme'] == 'contrast':   # on the primary ground an ink outline reads as a stray black border
        v['caps'] = 'plain'
    # cards inherit the video's ground (no black closing card on a coloured video: reviewers read it as off-brand): on a
    # light video the ink designs become their light / sting counterparts; dark and contrast videos keep dark cards, painted
    # var(--card-dark) (the primary colour on contrast)
    if v['theme'] == 'light':
        v['intro'] = {'ink': 'paper', 'question': 'sting'}.get(v['intro'], v['intro'])
        v['outro'] = {'ink': 'light'}.get(v['outro'], v['outro'])
    if b.get('humour') == 'none' and v['music'] == 'playful-keys':
        v['music'] = 'calm-pad'
    bm = ((BRAND or {}).get('audio') or {}).get('music_mood')     # the brand kit's mood wins over the seeded pick
    if bm and v.get('music') not in (None, 'none') and bm in ('calm-pad', 'bright-pluck', 'pulse-drive', 'playful-keys', 'minimal-piano'):
        v['music'] = bm
    v['voice'] = pick(seed, 'voice', s['voices']['kokoro']); v['eleven_preset'] = s['voices']['eleven']
    v['wpm'] = s['wpm']; v['tts_speed'] = round(s['tts_speed'] * VOICE_RATE.get(v['voice'], 1.0), 2); v['gap'] = s['gap']; v['pause'] = s.get('pause', 0.4)
    b['variant'] = v
    # a how-to of a CLI or desktop task is a recorded tutorial (story-demo.md / live-demo.md), not a stage video
    b['engine'] = 'live' if b['type'] == 'tutorial' and b.get('surface') in ('cli', 'desktop') else s['engine']
    return b


def check(b):
    errs = []
    for k in ('type', 'audience', 'aspect', 'platform', 'length_s', 'variant'):
        if not b.get(k): errs.append(f'missing {k}')
    if b.get('type') not in STY['styles']: errs.append(f"unknown type {b.get('type')}")
    if b.get('aspect') not in ('16x9', '9x16', '1x1', '4x5'): errs.append(f"aspect {b.get('aspect')} (16x9|9x16|1x1|4x5)")
    labels = {x['label'].lower() for x in STY['styles'].values()}
    for k in ('title', 'kicker', 'cta'):
        t = (b.get(k) or '').lower()
        if '—' in t or '–' in t: errs.append(f'{k}: em/en dash (brand: none)')
        errs += [f'{k}: banned word "{w}" (use: {r})' for w, r in BANNED.items() if _has(' ' + t + ' ', w)]
        if t and t.strip() in labels: errs.append(f'{k}: "{b.get(k)}" is the style\'s own name; it would show on screen (write the claim, or leave it empty)')
    if b.get('external') and b.get('external_ok') is False:
        errs.append('external: the brief says external_ok false (claims not yet verifiable on a public page): ship internally until the page is live')
    v = b.get('variant', {})
    if v.get('intro') == 'gradient' and v.get('outro') == 'pill': errs.append('two hero-gradient frames (intro gradient + outro pill)')
    return errs


def slugify(s): return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:48] or 'video'


KIT = None   # the brand kit folder scaffold bundles from ('' = --no-brand: neutral defaults); set by main()
NO_BRAND_MSG = ('NO_BRAND: no brand kit found (checked --brand, $VIDEO_CREATION_SKILLS_BRAND, ./brand-kit up the tree from the video folder '
                'and the cwd, ~/.video-creation-skills/default). Run the brand-kit skill first to make one, then re-run with --brand <kitDir> '
                '(or --no-brand for an unbranded test video).')


def find_kit(d, explicit=None, no_brand=False):
    """The kit for a new video: --brand, else brand.resolve() from the video's parent, else from the cwd. Exit 3 when none."""
    if no_brand: return ''
    if explicit:
        p = _brand.kit_json(os.path.expanduser(explicit))
        if not p: print(f'NO_BRAND: --brand {explicit} has no brand.json. Run the brand-kit skill to make the kit.'); sys.exit(3)
        return os.path.dirname(os.path.abspath(p))
    k = _brand.resolve(os.path.dirname(os.path.abspath(d))) or _brand.resolve(os.getcwd())
    if not k: print(NO_BRAND_MSG); sys.exit(3)
    return k


def link_brand_css(stage):
    """brand.css (the kit's token overrides) must load after base.css: add the link after the stage's last engine/*.css
    link when the template did not carry one."""
    if not os.path.isfile(stage): return
    h = open(stage).read()
    if 'engine/brand.css' in h: return
    links = list(re.finditer(r'<link[^>]+href="engine/[^"]+\.css"[^>]*>', h))
    if not links: return
    i = links[-1].end(); open(stage, 'w').write(h[:i] + '\n<link rel="stylesheet" href="engine/brand.css">' + h[i:])


def install_brand(d, kit):
    """<d>/engine/{bundle.css, brand.css, brand.json, fonts/, logo-*} from the kit (brand.py bundle) and engine/character.js:
    the kit's character.script when it has one, else the bundled buddy character (assets/characters/buddy/buddy.js)."""
    eng = os.path.join(d, 'engine'); os.makedirs(eng, exist_ok=True)
    if kit: _brand.bundle(kit, d)
    else: _brand.bundle_neutral(d); print('brand: none (--no-brand): neutral defaults')
    ch = ((_brand.load(kit) if kit else {}).get('character') or {}).get('script') if kit else None
    src = os.path.join(kit, ch) if ch else os.path.join(SK, 'assets', 'characters', 'buddy', 'buddy.js')
    if ch and not os.path.isfile(src):
        print(f'brand: character.script {ch} not found in {kit}: using the bundled buddy character')
        src = os.path.join(SK, 'assets', 'characters', 'buddy', 'buddy.js')
    if os.path.isfile(src): shutil.copy(src, os.path.join(eng, 'character.js'))
    else: print(f'brand: no character script at {src}: scenes with a character (data-char) will not animate')
    return eng


def scaffold(d, ty, fmt=None, seed=None, title='', kicker='', cta='', force=False, over=None, base=None, look=None):
    """over: brief fields from flags (audience, platform, length_s, source, external, request, hook_stake, subject, proof, surface);
    base: a draft brief (brief.py infer --out) whose inferred fields are kept. Flags win over base, base over style defaults."""
    import cards
    s = STY['styles'][ty]; os.makedirs(d, exist_ok=True); over = {k: v for k, v in (over or {}).items() if v not in (None, '', [])}
    if ty == 'slides-then-demo' and os.path.basename(os.path.abspath(d)) != 'slides':
        return scaffold_slides_demo(d, fmt, seed, title, kicker, cta, force, over, base)
    if seed is None:
        par = os.path.dirname(os.path.abspath(d))
        seed = 1 + sum(1 for x in os.listdir(par) if os.path.isfile(os.path.join(par, x, 'brief.json')) and os.path.abspath(os.path.join(par, x)) != os.path.abspath(d))
    bp = os.path.join(d, 'brief.json')
    fresh = not base and (force or not os.path.exists(bp))
    if os.path.exists(bp) and not force: b = json.load(open(bp))
    elif base: b = dict(base)
    else: b = dict(infer(s['label']), tone=s['tone'], humour=s['humour'], platform=s['platform'], length_s=s['length_s'][0], request='')
    b.update(over)
    if 'audience' in over and 'external' not in over: b['external'] = bool(b.get('external')) or over['audience'] in ('customer', 'exec')
    if b.get('type') not in (None, ty): b.pop('look', None)      # a look inferred for another type does not carry over
    b.update({'type': ty, 'aspect': fmt or b.get('aspect') or s['aspect'], 'slug': b.get('slug') or slugify(os.path.basename(os.path.abspath(d)))})
    lk = look or (b.get('look') if b.get('look') in LOOKS else None) or look_for(ty, b.get('request', ''))
    if lk and b['aspect'] not in LOOKS[lk].get('aspects', [b['aspect']]):
        print(f'look: {lk} is a {"/".join(LOOKS[lk]["aspects"])} look; {b["aspect"]} uses the type\'s own layout'); lk = None
    if lk: b['look'] = lk
    else: b.pop('look', None)
    s = style_of(ty, lk)
    if fresh and lk and LOOKS[lk].get('style'): b.update(tone=s['tone'], length_s=over.get('length_s') or s['length_s'][0])   # the look's own tone and length
    for k, val in LOOKS.get(lk or '', {}).get('brief', {}).items(): b.setdefault(k, val)
    for k, val in (('title', title), ('kicker', kicker), ('cta', cta)):
        if val: b[k] = val
    if not cta and b.get('audience') == 'internal' and SALES_CTA.search(b.get('cta') or ''): b['cta'] = default_cta(s, 'internal')
    if not cta and not b.get('cta'): b['cta'] = default_cta(s, b.get('audience'))
    if not b.get('cta'): print('cta: none (the brand kit has no "cta" and the style has no ask of its own): the outro shows no CTA line; --cta "..." adds one')
    b['title'] = b.get('title') or 'Title with one *emphasised* word'
    # the kicker is on screen at frame 0: never the style's own name ("Short vertical (TikTok / ...)", "Launch / what's new")
    if (b.get('kicker') or '').strip().lower() in {x['label'].lower() for x in STY['styles'].values()}: b['kicker'] = ''
    b.setdefault('kicker', ''); b.setdefault('hook_stake', ''); b.setdefault('subject', '')
    if ty == 'launch': b.setdefault('proof', []); b.setdefault('external_ok', None)
    if s.get('voice') is False: b['voice'] = False; b.setdefault('hold', s.get('hold', 1.2))   # reel: music only, beats in bars
    elif s.get('voice') is True: b['voice'] = True; b.setdefault('hold', s.get('hold', 1.2))   # a narrated look of the reel type
    b.pop('questions', None)
    if b.get('request') in ('', s['label']): b.pop('request', None)
    resolve(b, seed); v = b['variant']; json.dump(b, open(bp, 'w'), indent=1)
    for e in check(b): print('brief:', e)
    for n in soft_notes(' '.join(str(b.get(k) or '') for k in ('title', 'kicker', 'cta', 'request'))): print('brief note:', n)
    eng = os.path.join(d, 'engine'); os.makedirs(eng, exist_ok=True)
    for f in ('engine.js', 'base.css'): shutil.copy(os.path.join(HERE, f), eng)
    install_brand(d, KIT)       # bundle.css (fonts + logos), brand.css (tokens, after base.css), brand.json, character.js
    cards.use_brand(d)          # intro / outro cards read this video's bundled brand (tagline, name)
    L = LOOKS.get(b.get('look') or '', {})
    for f in L.get('files', []): shutil.copy(os.path.join(HERE, f), eng)      # diagram look: diagram.css + diagram.py
    shutil.copy(os.path.join(HERE, 'ui-kit.css'), eng)                        # product-UI motion-graphics kit (assets/ui-kit/)
    for f in ('reel-kit.js', 'reel-kit.css'): shutil.copy(os.path.join(HERE, f), eng)   # the launch reel grammar (styles.md type 10)
    lay = os.path.join(SK, 'assets', 'layouts', L.get('layout') or ty)
    if not os.path.isdir(lay):
        print(f'{ty}: engine "{b["engine"]}" has no stage template; brief.json written. See references/styles.md.'); return b
    bj = json.load(open(os.path.join(lay, 'beats.json')))
    # one key for the Kokoro voice everywhere: "kokoro_voice" (voice.py reads it at the top, per beat and per line)
    if bj.get('voice') is False:   # voice-free (reel): beats last bars of the beat map; the arranged bed takes the brief's mood
        mj = os.path.join(lay, 'music.json')
        if os.path.exists(mj) and (not os.path.exists(os.path.join(d, 'music.json')) or force):
            m = json.load(open(mj)); m['mood'] = v['music'] if v.get('music') not in (None, 'none') else m.get('mood'); json.dump(m, open(os.path.join(d, 'music.json'), 'w'), indent=1)
    else:
        bj['speed'] = 1.0; bj['tts_speed'] = v['tts_speed']; bj['gap'] = v['gap']; bj['pause'] = v.get('pause', 0.4); bj['kokoro_voice'] = v['voice']; bj.pop('voice', None)
    if not os.path.exists(os.path.join(d, 'beats.json')) or force: json.dump(bj, open(os.path.join(d, 'beats.json'), 'w'), indent=1)
    first, last = bj['beats'][0], bj['beats'][-1]; f0, l0 = first['id'], last['id']
    kick = b['kicker']
    if v['intro'] == 'cold':
        intro = (f'<section class="scene" data-beats="{f0}"><div class="logo logo-bug" data-at="hook" data-fx="fade" data-dur="0.01"></div>'
                 f'<div class="kb">' + (f'<div class="kicker" data-at="hook">{cards.html.escape(kick)}</div>' if kick else '') +
                 f'<h1 class="safe" data-fit="4" data-fit-min="48"{" data-fit-grow=\"96\"" if b["aspect"] == "9x16" else ""} data-at="hook">{cards.em(b["title"])}</h1>'
                 + (f'<div class="stake" data-at="hook">{cards.em(b["hook_stake"])}</div>' if b.get('hook_stake') else '') + '</div></section>')
    else:
        # frame 0 shows logo, kicker and title (no lone logo); subtitle / proof pills rise in on the first line
        cls, body = cards.intro_html(v['intro'], b['title'], kick, '' if s.get('voice') is False else first.get('sub', ''), first.get('big', ''), v['theme'] in ('dark', 'contrast'),
                                     at={'logo': 'hook', 'kicker': 'hook', 'title': 'hook', 'stake': 'hook', 'sub': 'hook', 'pills': f'{f0}_0', 'big': 'hook'},
                                     pills=b.get('proof'), stake=b.get('hook_stake', ''))
        if s.get('voice') is False:   # reel: the intro card sits on the mosaic ground and its line inks in (no voice to time it)
            body += f'<div class="ink-sub" data-kt="{f0}_0" data-ktd="0.6" data-kt-fx="ink" data-kt-step="0.5b">{cards.html.escape(first.get("sub", ""))}</div>' if first.get('sub') else ''
            intro = f'<section class="scene vcard {cls}" data-beats="{f0}" data-ground="mosaic glow">{body}</section>'
        else:
            intro = f'<section class="scene vcard {cls}" data-beats="{f0}">{body}</section>'
    v.setdefault('wm', ['center', 'split', 'button'][seed % 3])   # wordmark outro layout varies with the seed
    cls, body = cards.outro_html(v['outro'], b['cta'], b.get('foot', ''), b['title'] if v['outro'] == 'loop' else last.get('title', ''), v['theme'] in ('dark', 'contrast'), wm=v['wm'],
                                 stake=b.get('hook_stake', ''), example=b.get('example', ''), maker=b.get('made_with', ''),   # ending templates: endings.py
                                 items=[{'text': ((bt.get('lines') or [{}])[0].get('cap') or bt.get('sub') or bt.get('value') or '').split('.')[0][:60]} for bt in bj['beats'][1:-1]] if v['outro'] == 'recap' else None,
                                 at={'cta': f'{l0}_0', 'title': 'hook' if v['outro'] == 'loop' else f'{l0}_0', 'foot': f'{l0}_0', 'logo': f'{l0}_0'})
    outro = f'<section class="scene vcard {cls}" data-beats="{l0}" data-tr="{"cut" if v["outro"] == "loop" or s.get("voice") is False else "fade"}"' + (' data-ground="mosaic"' if s.get('voice') is False else '') + f'>{body}</section>'
    json.dump(b, open(bp, 'w'), indent=1)
    attrs = ' '.join(f'data-{k}="{v[k]}"' for k in ('theme', 'bgx', 'layout', 'caps', 'tr')) + f' data-fmt="{b["aspect"]}" data-style="{ty}" data-seed="{seed}"' + (f' data-look="{b["look"]}"' if b.get('look') else '') + (f' data-motion="{s["motion"]}"' if s.get('motion') else '') + (' data-loop="1"' if s.get('loop') else '')
    if os.path.exists(os.path.join(lay, 'gen_stage.py')):
        # generated stage (diagram look): cards.json carries the cards + <html> attributes, gen_stage.py writes stage.html
        json.dump({'html_attrs': attrs, 'intro': intro, 'outro': outro}, open(os.path.join(d, 'cards.json'), 'w'), indent=1)
        gp = os.path.join(d, 'gen_stage.py')
        if not os.path.exists(gp) or force:
            open(gp, 'w').write(open(os.path.join(lay, 'gen_stage.py')).read().replace("'Diagram explainer'", repr(re.sub(r'\*', '', b['title']))))
        if not os.path.exists(os.path.join(d, 'stage.html')) or force:
            import subprocess; subprocess.run([sys.executable, 'gen_stage.py'], cwd=d, check=True)
        st = None
    elif os.path.exists(os.path.join(lay, 'launch.json')):
        # shot-file look (plugin-launch): launch.json and its pictures; launch_stage.py writes stage.html once the voice has timed the beats
        for f in os.listdir(lay):
            if f not in ('beats.json', 'music.json') and (force or not os.path.exists(os.path.join(d, f))): shutil.copy(os.path.join(lay, f), d)
        st = None; print(f'next: rewrite launch.json and beats.json (references/launch-film.md; all copy is sample), then  zsh {HERE}/build_video.sh {d} stills')
    else:
        st = open(os.path.join(lay, 'stage.html')).read()
    for k, val in (('HTML_ATTRS', attrs), ('INTRO', intro), ('OUTRO', outro), ('TITLE', cards.em(b['title'])), ('KICKER', cards.html.escape(kick))):
        st = st.replace('{{' + k + '}}', val) if st is not None else st
    if st is not None:   # the header strip: brand name and video title, never the template's placeholders
        st = st.replace('<b>Publication name</b><span>Video title</span>',
                        f"<b>{cards.html.escape((BRAND or {}).get('name') or '')}</b><span>{cards.html.escape(b['title'].replace('*', ''))}</span>")
    if st is not None and (not os.path.exists(os.path.join(d, 'stage.html')) or force): open(os.path.join(d, 'stage.html'), 'w').write(st)
    link_brand_css(os.path.join(d, 'stage.html'))
    open(os.path.join(d, '.gitignore'), 'w').write('out/frames/\nout/stills/\nout/final/\nout/poster/\nclips/*.wav\nclips_kokoro/\nclips/durations.json\ntts_script.json\n.story.log\n')
    os.makedirs(os.path.join(d, 'footage'), exist_ok=True)   # product clips / stills for the stage (never clips/: that is the voice)
    try:                                              # series distinctness: look distance to the nearest sibling (distinct.py)
        import distinct; par = os.path.dirname(os.path.abspath(d)); me = distinct.look(d)
        sib = [(len(distinct.look_diff(me, distinct.look(os.path.join(par, x)))), x) for x in os.listdir(par)
               if x != os.path.basename(os.path.abspath(d)) and os.path.isfile(os.path.join(par, x, 'brief.json'))]
        if sib:
            n_, x_ = min(sib); print(f'look: nearest sibling {x_} differs on {n_} of 8 dimensions' + (('  (diagram look: one house look by design; scenes differ by their diagrams)' if b.get('look') == 'diagram' else '  WARN: reads as the same template; try another --seed') if n_ < 3 else ''))
    except Exception as e_: print('look: distinctness not checked:', e_)
    print(f'scaffolded {d}: {ty}' + (f' look={b["look"]}' if b.get('look') else '') + f' {b["aspect"]} {b.get("platform")} {b.get("audience")} {b.get("length_s")}s seed {seed} -> ' + ', '.join(f'{k}={v[k]}' for k in ('intro', 'outro', 'tr', 'bgx', 'layout', 'theme', 'caps', 'music', 'voice', 'tts_speed')))
    if not b.get('subject') and ty not in ('concept-explainer', 'humorous-explainer'): print('next: set brief "subject" (the one example the product scenes show; write the hook about that same thing, never the skill\'s sample subject; check_story THREAD)')
    if not b.get('hook_stake'): print('next: set brief "hook_stake" (the number or stake frame 0 must show; the lint checks it) when the story has one')
    return b


def scaffold_slides_demo(d, fmt, seed, title, kicker, cta, force, over, base):
    """slides-then-demo in one go: <d>/brief.json (the one brief), <d>/slides/ (stage; slides/brief.json links to ../brief.json),
    <d>/story.json (stitch.py: slides, then the demo with a section handoff, one music bed) and <d>/demo/ (new_demo.sh --no-intro:
    the slides ARE the intro; the demo reads ../brief.json for its outro and voice)."""
    os.makedirs(d, exist_ok=True); sd = os.path.join(d, 'slides'); os.makedirs(sd, exist_ok=True)
    bp = os.path.join(d, 'brief.json')
    if os.path.exists(bp) and not force and not os.path.exists(os.path.join(sd, 'brief.json')):
        os.replace(bp, os.path.join(sd, 'brief.json'))       # a root brief from an earlier infer: scaffold reads it from slides/
    b = scaffold(sd, 'slides-then-demo', fmt, seed, title, kicker, cta, force, over, base)
    b['slug'] = slugify(os.path.basename(os.path.abspath(d))); sb = os.path.join(sd, 'brief.json')
    json.dump(b, open(sb, 'w'), indent=1)          # through the link when it already exists
    if not os.path.islink(sb): os.replace(sb, bp); os.symlink('../brief.json', sb)
    sp = os.path.join(d, 'story.json')
    if not os.path.exists(sp) or force:
        json.dump({'out': f"out/{b['slug']}.mp4", 'format': b['aspect'], 'fps': 30,
                   'scenes': [{'file': 'slides/out/slides.mp4', 'chapter': re.sub(r'\*', '', b['title'])},
                              {'file': 'demo/out/demo.mp4', 'chapter': 'Live', 'transition': 'section'}],
                   'crossfade': 0.5, 'music': {'file': __import__('make_music').bed_path(b['variant']['music']), 'under_lu': 14},
                   'description': 'out/chapters.txt'}, open(sp, 'w'), indent=1)
    nd = os.path.join(HERE, 'new_demo.sh'); dd = os.path.join(d, 'demo'); surf = (over or {}).get('surface') or b.get('surface')
    cmd = [nd, dd, '--surface', surf or 'web', '--no-intro'] + (['--brand', KIT] if KIT else ['--no-brand'])   # new_demo.sh copies ../brief.json's voice
    import subprocess
    supported = os.path.exists(nd) and '--no-intro' in open(nd).read()
    if surf and supported and not os.path.exists(os.path.join(dd, 'beats.json')):
        subprocess.run(cmd, check=False)
    else:
        print('demo half: run  ' + ' '.join(cmd) + ('' if supported else '   (new_demo.sh has no --no-intro yet: delete demo/intro and the "intro" block in live.json, set "music": null)'))
    print(f'slides-then-demo: {bp} (one brief), {sd}/ (stage), {sp}; build slides with build_video.sh {sd}, the demo with assemble_live.py {dd}, then stitch.py {sp}')
    return b


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    a1 = sp.add_parser('infer'); a1.add_argument('request'); a1.add_argument('--out')
    a2 = sp.add_parser('resolve'); a2.add_argument('brief'); a2.add_argument('--seed', type=int)
    a3 = sp.add_parser('check'); a3.add_argument('brief')
    a5 = sp.add_parser('route', help='pick the type from the source content (an asked type is kept)'); a5.add_argument('brief'); a5.add_argument('--source')
    a4 = sp.add_parser('scaffold'); a4.add_argument('dir'); a4.add_argument('--type', choices=list(STY['styles']) + list(TYPE_ALIAS))
    a4.add_argument('--look', choices=list(LOOKS), help='diagram (house look, concept default) | scenes (composed scenes with a character, humour default) | film (reel only: the story-led film grammar) | plugin-launch (reel only, narrated: a plugin added, asked and its answer kept, from launch.json)')
    a4.add_argument('--format', dest='fmt', choices=['16x9', '9x16', '1x1', '4x5']); a4.add_argument('--seed', type=int)
    a4.add_argument('--title', default=''); a4.add_argument('--kicker', default=''); a4.add_argument('--cta', default=''); a4.add_argument('--force', action='store_true')
    a4.add_argument('--from', dest='frm', help='a draft brief (brief.py infer --out draft.json): its inferred fields are kept')
    a4.add_argument('--request', default=''); a4.add_argument('--audience', choices=['exec', 'customer', 'practitioner', 'internal'])
    a4.add_argument('--platform'); a4.add_argument('--length', type=int); a4.add_argument('--source')
    a4.add_argument('--external', dest='external', action='store_true', default=None); a4.add_argument('--internal', dest='external', action='store_false')
    a4.add_argument('--hook-stake', default=''); a4.add_argument('--subject', default='', help='the one example the product scenes show (a report, a file, a command); the hook names it too (check_story THREAD)'); a4.add_argument('--proof', default='', help='launch intro pills, "A|B|C"')
    a4.add_argument('--surface', choices=['web', 'desktop', 'cli'])
    a4.add_argument('--brand', help='brand kit folder (default: brand.py resolve from the video folder, then the cwd; exit 3 when none)')
    a4.add_argument('--no-brand', action='store_true', help='neutral defaults, no kit (tests only)')
    a4.add_argument('--intent', default='', help='the intent judgement (references/intent.md) as JSON: asked, goal, content, type, type_from')
    a = ap.parse_args()
    if a.cmd in ('infer', 'resolve', 'route'): use_brand(_brand.load(None))
    if a.cmd == 'check': use_brand(_brand.load(os.path.dirname(os.path.abspath(a.brief))))
    if a.cmd == 'infer':
        b = infer(a.request); print(json.dumps(b, indent=1))
        if a.out: json.dump(resolve(b), open(a.out, 'w'), indent=1)
    elif a.cmd == 'resolve':
        b = resolve(json.load(open(a.brief)), a.seed); json.dump(b, open(a.brief, 'w'), indent=1); print(json.dumps(b['variant']))
    elif a.cmd == 'route':
        import route
        b = json.load(open(a.brief)); src = os.path.expanduser((a.source or b.get('source') or '').split('#')[0])
        if b.get('type_from') == 'asked': print(f"type: {b['type']} (asked by the user: kept)"); return
        if not os.path.isfile(src): print(f'route: no readable source ({src or "none"}); type stays {b["type"]}'); return
        ty, why, sig = route.route(open(src, errors='ignore').read()); old = b['type']
        b.update(type=ty, type_from='content', _route=why, source=a.source or b.get('source'))
        if ty != old: b.pop('look', None); lk = look_for(ty, b.get('request', '')); b.update({'look': lk} if lk else {}); b = resolve(b, b.get('seed'))
        json.dump(b, open(a.brief, 'w'), indent=1); print(f'type: {ty} ({why})' + (f'; was {old}' if ty != old else '')); print('signals:', json.dumps(sig))
    elif a.cmd == 'check':
        b = json.load(open(a.brief)); e = check(b); print('\n'.join(e) if e else 'brief: clean')
        if not b.get('intent'): print('note: no "intent": the type was not chosen by intent (references/intent.md); scaffold with --type and --intent')
        for n in soft_notes(' '.join(str(b.get(k) or '') for k in ('title', 'kicker', 'cta'))): print('note:', n)
        sys.exit(1 if e else 0)
    else:
        global KIT
        KIT = find_kit(a.dir, a.brand, a.no_brand); use_brand(_brand.load(KIT) if KIT else None)
        base = json.load(open(a.frm)) if a.frm else None
        if a.request and not base: base = resolve(infer(a.request))
        ty = TYPE_ALIAS.get(a.type, a.type) or (base or {}).get('type') or 'concept-explainer'
        over = {'audience': a.audience, 'platform': a.platform, 'length_s': a.length, 'source': a.source, 'external': a.external,
                'request': a.request, 'hook_stake': a.hook_stake, 'subject': a.subject, 'surface': a.surface,
                'proof': [x.strip() for x in a.proof.split('|') if x.strip()]}
        if a.intent:
            try: over['intent'] = json.loads(a.intent)
            except ValueError: over['intent'] = {'why': a.intent}
            over['intent']['type'] = ty; over['type_from'] = over['intent'].get('type_from', 'intent')
        if base and base.get('type') != ty: base = dict(base, look=None)     # a draft's look belongs to its own type
        scaffold(a.dir, ty, a.fmt or (base or {}).get('aspect'), a.seed, a.title, a.kicker, a.cta, a.force, over, base, look=a.look)


if __name__ == '__main__':
    main()
