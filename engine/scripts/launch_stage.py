#!/usr/bin/env python3
"""Plugin-launch look: writes <videoDir>/stage.html from launch.json (the shot file) and timeline.json.
usage: launch_stage.py <videoDir> [--check]     --check: validate the shot file and its cues, write nothing

launch.json holds every word, name, scene and cue; this file holds only how each scene type is drawn and what happens between
its cues. Fields, scene types and the cue syntax: references/launch-film.md. build_video.sh runs this after the voice, so a
new narration re-times the film. Two passes: the page is written once, Chrome measures every '#id' a cursor aims at
(render.mjs --eval, CHROME as usual) and lists texts that do not fit their box, then the page is written with the coordinates.
Exit 1 with one line per problem (scene, field) when the shot file is wrong; "warn" lines never stop the build."""
import difflib, html, json, math, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ICONS = {   # line icons on a 24 grid; any "icon" field takes one of these names, or an image file in the video folder
 'edit': 'M12 5H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-6M18 3.5a2.1 2.1 0 0 1 3 3L12.5 15 9 16l1-3.500z',
 'chat': 'M20 11.500a7.500 7.500 0 0 1-11 6.600L4 20l1.700-4.600A7.500 7.500 0 1 1 20 11.500z',
 'folder': 'M3.500 7a2 2 0 0 1 2-2h4l2 2.500h7a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z',
 'shapes': 'M12 4l4 6.500H8zM4 14.500h6v6H4zM17 14.200a3.200 3.200 0 1 1 0 6.400 3.200 3.200 0 0 1 0-6.400z',
 'case': 'M4 8.500h16V19H4zM9 8.500V6a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2.500M4 13h16',
 'plus': 'M12 5v14M5 12h14', 'up': 'M12 19V5M6 11l6-6 6 6',
 'scroll': 'M7 4h11v13a3 3 0 0 1-3 3H6a2 2 0 0 0 2-2V5a1.500 1.500 0 0 0-3 0v3h3M11 9h4M11 13h4',
 'plug': 'M9 3v5M15 3v5M6.500 8h11v3a5.500 5.500 0 0 1-11 0zM12 16.500V21', 'blocks': 'M4 10h6v10H4zM10 14h6v6h-6M14 4h6v6h-6z',
 'compass': 'M12 3.500a8.500 8.500 0 1 1 0 17 8.500 8.500 0 0 1 0-17zM15.500 8.500l-2 5-5 2 2-5z',
 'mail': 'M3.500 6h17v12.500h-17zM4 7l8 6 8-6', 'cal': 'M4 6h16v14H4zM4 10.500h16M8.500 3.500V8M15.500 3.500V8',
 'check': 'M5 12.500l4.500 4.500L19 7.500', 'link': 'M10 14a4 4 0 0 0 5.700 0l3-3A4 4 0 0 0 13 5.300l-1 1M14 10a4 4 0 0 0-5.700 0l-3 3A4 4 0 0 0 11 18.700l1-1',
 'team': 'M9 5a3.300 3.300 0 1 1 0 6.600A3.300 3.300 0 0 1 9 5zM3 19c0-3.300 2.700-5.500 6-5.500s6 2.200 6 5.500M16 5.500a3 3 0 0 1 0 5.800M17.500 14c2.100.7 3.500 2.500 3.500 5',
 'search': 'M10.500 4.500a6 6 0 1 1 0 12 6 6 0 0 1 0-12zM15 15l5 5', 'back': 'M19 12H5M11 6l-6 6 6 6', 'go': 'M9 5l7 7-7 7', 'out': 'M7 17L17 7M9 7h8v8',
 'chart': 'M4 4v16h16M8 14l3.500-4 3 2.500L19 7', 'text': 'M5 6h14M5 11h14M5 16h9',
 'data': 'M12 4c4.400 0 7.500 1.300 7.500 3s-3.100 3-7.500 3-7.500-1.300-7.500-3 3.100-3 7.500-3zM4.500 7v10c0 1.700 3.100 3 7.500 3s7.500-1.300 7.500-3V7M4.500 12c0 1.700 3.100 3 7.500 3s7.500-1.300 7.500-3'}
SPARK = 'M12 2.500c1.100 5.600 3.900 8.400 9.500 9.500-5.600 1.100-8.400 3.900-9.500 9.500-1.100-5.600-3.900-8.400-9.500-9.500 5.600-1.100 8.400-3.900 9.500-9.500z'
LABELS = {   # the interface's own words; "assistant": {"labels": {...}} replaces any of them ({a} = the assistant's name)
 'new_chat': 'New chat', 'chats': 'Chats', 'projects': 'Projects', 'files': 'Files', 'customize': 'Customize', 'recents': 'Recents',
 'skills': 'Skills', 'connectors': 'Connectors', 'plugins': 'Plugins', 'customize_title': 'Customize {a}',
 'customize_sub': 'Teach {a} new things, and connect it to your work.', 'skills_sub': 'Show {a} how you do a task',
 'connectors_sub': 'Let {a} reach your apps and data', 'plugins_sub': 'Add ready-made skills from others',
 'plugins_page_sub': 'Ready-made skills you can add to {a}.', 'connectors_page_sub': 'Apps and data {a} can use, with your sign-in.',
 'add': 'Add', 'browse': 'Browse plugins', 'marketplace': 'Add marketplace', 'your_plugins': 'Your plugins', 'install': 'Install', 'added': 'Added',
 'search': 'Search plugins', 'results': 'Results for {q}', 'your_connectors': 'Available', 'connect': 'Connect', 'connecting': 'Connecting', 'connected': 'Connected',
 'used_skill': 'Used skill', 'before': 'Before', 'after': 'After', 'saved_to': 'Saved to', 'now': 'now', 'message': 'Message'}
FIELDS = {   # scene type -> (required fields, optional fields); every scene also takes type, beats, n, title, cues
 'desk': (['messages'], []), 'install': ([], ['mode', 'query', 'other_results']), 'connect': (['rows'], ['sub']),
 'ask': (['prompt'], ['link']),
 'work': (['steps', 'table'], ['prompt', 'link', 'dots', 'page', 'side_card', 'skill', 'spotlights', 'push', 'pointer']),
 'fix': (['prompt', 'before', 'after'], ['card_title', 'card_text']),
 'keep': (['prompt', 'report'], ['skill', 'aside', 'save_prompt', 'saved_note']),
 'page': ([], ['page_title', 'page_sub', 'facts', 'table']), 'reply': (['text'], ['messages', 'attachment']),
 'end': ([], ['wordmark', 'line', 'address', 'footnote'])}
TOP = {'plugin': (['name', 'by', 'icon'], ['blurb', 'summary', 'repository', 'install', 'skills']),
       'assistant': ([], ['name', 'greeting', 'placeholder', 'reply_placeholder', 'mark', 'colour', 'tile', 'labels']),
       'workspace': ([], ['name', 'mark', 'trail']),
       'cast': (['hero', 'colleague'], ['company', 'date', 'clock', 'menu_clock', 'menu', 'recents', 'plugins'])}
ORDER = ['new_chat', 'chats', 'projects', 'files', 'customize']; SIDE = dict(zip(ORDER, ['edit', 'chat', 'folder', 'shapes', 'case']))
FLAGS = 'data-overlap-ok data-pad-ok data-compose-ok data-early-ok data-sparse-ok'   # this look overlays on purpose: menus, a card on a window, one panel at a time
ERR, WARN = [], []


def r2(x): return round(x, 2)
def esc(s): return html.escape(str(s if s is not None else ''))
def tx(s): return re.sub(r'&quot;(.+?)&quot;', r'<q>\1</q>', esc(s))   # "straight quotes" in a shot file become a quotation
def at(t, fx='', dur=None, until=None, ud=None, extra=''):
    """the engine's timing attributes: enters at t (None = always there), leaves at until"""
    a = '' if t is None else f' data-at="{r2(t)}"'
    if fx: a += f' data-fx="{fx}"'
    if dur is not None: a += f' data-dur="{dur}"'
    if until is not None: a += f' data-until="{r2(until)}"'
    if ud is not None: a += f' data-ud="{ud}"'
    return a + (' ' + extra if extra else '')
def on(t): return '' if t is None else f' data-on="{r2(t)}"'
def ic(n, c=''): return f'<svg class="li {c}" viewBox="0 0 24 24"><path d="{ICONS[n]}"/></svg>'
def ini(name): return ''.join(w[0] for w in str(name).split()[:2]).upper()
def cps(text, seconds, floor): return max(floor, math.ceil(len(text) / max(.3, seconds)))   # typing speed that finishes in time


class Scene:
    """One entry of "scenes": its data, its beats' span and its cues."""
    def __init__(s, film, i, d):
        s.f, s.i, s.d, s.type, s.p, s.seen = film, i, d, d.get('type'), f's{i + 1}', set()
        ids = [b for b in d.get('beats', []) if b in film.B]
        s.beats = ids; s.start = r2(film.B[ids[0]]['start']) if ids else 0; s.end = film.B[ids[-1]]['end'] if ids else 1
        s.cues = d.get('cues') or {}; s.keys = []
    def name(s): return f'scene {s.i + 1} ({s.type})'
    def err(s, field, msg): ERR.append(f'{s.name()}, {field}: {msg}')
    def get(s, k, dflt=None): v = s.d.get(k); return dflt if v is None else v
    def frac(s, x): return s.start + (s.end - s.start) * x
    def cue(s, name, dflt, lo=None, hi=None):
        """a named moment: the shot file's anchor, else dflt; never before lo; a default also stays before hi"""
        s.seen.add(name); given = name in s.cues
        t = s.f.time(s.cues[name], s, f'cues.{name}') if given else dflt
        if t is None: t = dflt
        if not given and hi is not None: t = min(t, hi)
        if lo is not None: t = max(t, lo)
        t = r2(t)
        if t > s.end + .01: WARN.append(f'{s.name()}, cues.{name}: lands at {t} s, after its beats end ({s.end} s): give the beat more "gap", or drop a step')
        return t
    def aim(s, *key): s.keys.append(list(key))
    def head(s): return (str(s.get('n', '')), s.d['title']) if s.d.get('title') else None


class Film:
    def __init__(f, D):
        f.D = D; f.load(); f.film = []; f.st = {'main': None, 'scr': None, 'pane': None, 'nav': '', 'full': False, 'cursor': [1080, 790], 'head': None, 'prompt': None}
        f.report = None; f.messages = None

    # ---- reading and checking the shot file
    def load(f):
        def j(n, why):
            p = os.path.join(f.D, n)
            if not os.path.isfile(p): sys.exit(f'launch_stage: no {n} in {f.D} ({why})')
            try: return json.load(open(p, encoding='utf-8'))
            except ValueError as e: sys.exit(f'launch_stage: {n} is not valid JSON: {e}')
        d = f.d = j('launch.json', 'the shot file: references/launch-film.md'); tl = j('timeline.json', 'run voice.py on this folder first')
        f.brief = json.load(open(os.path.join(f.D, 'brief.json'))) if os.path.isfile(os.path.join(f.D, 'brief.json')) else {}
        f.L = {l['id']: l for l in tl['lines']}; f.B = {b['id']: b for b in tl['beats']}
        def keys(where, got, req, opt):
            for k in req:
                if got.get(k) in (None, '', []): ERR.append(f'{where}, {k}: missing (required)')
            for k in got:
                if k not in req and k not in opt and not k.startswith('_'):
                    near = difflib.get_close_matches(k, list(req) + list(opt), 1); ERR.append(f'{where}, {k}: unknown field' + (f' (did you mean "{near[0]}"?)' if near else f' (known: {", ".join(list(req) + list(opt))})'))
        keys('launch.json', d, ['plugin', 'cast', 'scenes'], ['assistant', 'workspace'])
        for k, (req, opt) in TOP.items(): keys(k, d.get(k) or {}, req, opt)
        f.plugin, f.cast = d.get('plugin') or {}, d.get('cast') or {}; f.asst = d.get('assistant') or {}; f.ws = d.get('workspace') or {}
        for who in ('hero', 'colleague'):
            v = f.cast.get(who)
            if isinstance(v, str): f.cast[who] = {'name': v}
            elif v and not v.get('name'): ERR.append(f'cast.{who}, name: missing (required)')
        if len(f.plugin.get('skills') or []) > 3: ERR.append('plugin, skills: at most 3 fit on the plugin page')
        for i, k in enumerate(f.plugin.get('skills') or []): keys(f'plugin.skills[{i + 1}]', k, ['name', 'description'], [])
        f.a = f.asst.get('name') or 'Assistant'; f.wsname = f.ws.get('name') or f.cast.get('company') or f.plugin.get('by') or 'Workspace'
        bad = set(f.asst.get('labels') or {}) - set(LABELS)
        if bad: ERR.append(f'assistant.labels: unknown {", ".join(sorted(bad))} (known: {", ".join(LABELS)})')
        f.lb = {k: v.replace('{a}', f.a) for k, v in {**LABELS, **(f.asst.get('labels') or {})}.items()}
        f.scenes = [Scene(f, i, s) for i, s in enumerate(d.get('scenes') or [])]; want = [b['id'] for b in tl['beats']]; got = []
        for s in f.scenes:
            if s.type not in FIELDS: s.err('type', f'unknown scene type "{s.type}" (known: {", ".join(FIELDS)})'); continue
            req, opt = FIELDS[s.type]; keys(s.name(), s.d, ['type', 'beats'] + req, ['n', 'title', 'cues'] + opt)
            for b in s.d.get('beats') or []:
                if b not in f.B: s.err('beats', f'no beat "{b}" in timeline.json (it has: {", ".join(want)})')
            got += s.d.get('beats') or []
        if not ERR and got != want: ERR.append(f'scenes, beats: the scenes must cover every beat of the narration once, in order. Narration: {" ".join(want)}. Scenes: {" ".join(got)}')
        for w, p in [('plugin, icon', f.plugin.get('icon'))] + [(f'{s.name()}, wordmark', s.d.get('wordmark')) for s in f.scenes if s.type == 'end' and f.is_img(s.d.get('wordmark'))]:
            if p and not os.path.isfile(os.path.join(f.D, p)): ERR.append(f'{w}: no file {p} in the video folder')
        f.stop()
    def stop(f):
        if ERR: sys.exit('\n'.join(f'launch.json: {e}' for e in dict.fromkeys(ERR)))
    @staticmethod
    def is_img(v): return bool(re.search(r'\.(png|svg|jpe?g|webp)$', str(v or ''), re.I))

    # ---- cue anchors: "line@word", "line@word#2", "line", "line$" (its end), "beat", "beat$", each with an optional +0.3 / -0.2
    def time(f, ref, s, field):
        ref = str(ref).strip()
        for body, off in [(ref, 0.0)] + [(m.group(1), float(m.group(2))) for m in [re.match(r'(.+?)([+-]\d+(?:\.\d+)?)$', ref)] if m]:
            i, _, w = body.partition('@'); tail = i.endswith('$') and not w; i = i.rstrip('$') if tail else i
            if w and i in f.L:
                w, _, nth = w.partition('#'); n = lambda x: re.sub(r'[^\w$.%]', '', x.lower())
                hit = [x['s'] for x in f.L[i]['words'] if x['w'].lower().startswith(w.lower()) or (n(w) and n(x['w']).startswith(n(w)))]
                if len(hit) >= int(nth or 1): return r2(hit[int(nth or 1) - 1] + off)
            elif not w and i in f.L: return r2(f.L[i]['start'] + (f.L[i]['dur'] if tail else 0) + off)
            elif not w and i in f.B: return r2(f.B[i]['end' if tail else 'start'] + off)
        i, _, w = ref.partition('@')
        s.err(field, f'"{ref}": ' + (f'the word "{re.sub(r"[+-][0-9.]+$", "", w)}" is not spoken in {i} ("{" ".join(x["w"] for x in f.L[i]["words"])}")' if i in f.L and w
              else f'no narration line or beat "{i}" (lines: {", ".join(f.L)}; beats: {", ".join(f.B)})'))
        return None

    # ---- shared pieces
    def shot(f, name, t): return f'<i data-shot="{esc(name)}" data-shot-at="{r2(t)}" hidden></i>'
    def key(f, sel, *k): f.film.append({'s': '#' + sel, 'k': [[round(t, 3), v] for t, v in k]})
    def spot(f, i, keys):
        """dim / restore an element: keys = [(t, opacity)], each eased over 0.35 s; returns the id"""
        k, pv = [(0, {'o': 1})], 1
        for t, o in keys: k += [(t, {'o': pv}), (t + .35, {'o': o})]; pv = o
        f.key(i, *k); return i
    def mark(f, c=''):
        m = f.asst.get('mark') or 'spark'
        if f.is_img(m): return f'<img class="star {c}" src="{esc(m)}" alt="">'
        if m == 'burst':
            r = ''.join(f'<path d="M{12 + 2.2 * math.cos(a):.2f} {12 + 2.2 * math.sin(a):.2f}L{12 + (9.6 if i % 2 else 8.2) * math.cos(a):.2f} {12 + (9.6 if i % 2 else 8.2) * math.sin(a):.2f}"/>' for i in range(14) for a in [i * math.pi / 7 + .1])
            return f'<svg class="star {c}" viewBox="0 0 24 24">{r}<circle cx="12" cy="12" r="2.6"/></svg>'
        if m in ICONS: return f'<svg class="star ln {c}" viewBox="0 0 24 24"><path d="{ICONS[m]}"/></svg>'
        if m != 'spark': ERR.append(f'assistant, mark: "{m}" is not spark, burst, an icon name ({", ".join(ICONS)}) or an image file')
        return f'<svg class="star solid {c}" viewBox="0 0 24 24"><path d="{SPARK}"/></svg>'
    def icon(f, v, cls='t1', where='icon'):
        """an icon name or an image file, as a list tile"""
        if f.is_img(v):
            if not os.path.isfile(os.path.join(f.D, v)): ERR.append(f'{where}: no file {v} in the video folder')
            return f'<img src="{esc(v)}" alt="">'
        if v not in ICONS: ERR.append(f'{where}: "{v}" is not an icon name ({", ".join(ICONS)}) or an image file'); v = 'text'
        return f'<span class="tile {cls}">{ic(v)}</span>'
    def sq(f):
        m = f.ws.get('mark') or f.wsname[:1].upper(); return '<i class="sq">' + (f'<img src="{esc(m)}" alt="">' if f.is_img(m) else esc(m)) + '</i>'
    def av(f, who, cls=''): p = f.cast[who]; return f'<i class="av {cls}">{esc(p.get("initials") or ini(p["name"]))}</i>'
    def pimg(f): return f'<img src="{esc(f.plugin["icon"])}" alt="">'
    def side(f, p, lit=None, rail=None, was='', was_until=None, wrap=''):
        """the assistant's sidebar. lit: (item, t) lights it; was: an item lit from the last scene, off at was_until; rail: folds to icons at t"""
        hide = at(None, until=rail) if rail is not None else ''; rows = ''
        for k in ORDER:
            o = on(lit[1]) if lit and lit[0] == k else on(0) + (at(None, until=was_until) if was_until is not None else '') if was == k else ''
            rows += f'<div class="sb" id="{p}-{k}"{o}>{ic(SIDE[k])}<span{hide}>{esc(f.lb[k])}</span></div>'
        rec = ''.join(f'<p>{esc(x)}</p>' for x in (f.cast.get('recents') or [])[:5])
        return f'<div class="side"{on(rail)}{wrap} data-layer><div class="lights"><i></i><i></i><i></i></div>{rows}<div class="rec"{hide}>' + (f'<small>{esc(f.lb["recents"])}</small>{rec}' if rec else '') + '</div></div>'
    def comp(f, p='', cls='', typed='', t=0, sent=None, speed=30, ph=None, second=None):
        """the message box. typed at t, gone at sent (None: stays); second: (text, t, sent) a second message in the same scene"""
        ph = esc(ph or f.asst.get('placeholder') or 'How can I help you today?'); a = ''
        if typed:
            a = f'<span class="ty"{at(t, "type", until=sent)} data-cps="{speed}" data-caret="{r2(t - .25)}"' + (f' data-caret-until="{sent}"' if sent else '') + f'>{esc(typed)}</span>'
            if second: a += f'<span class="ty t2x"{at(second[1], "type", until=second[2])} data-cps="{math.ceil(len(second[0]) / max(.3, second[2] - second[1] - .5))}">{esc(second[0])}</span><span class="ph"{at(second[2] + .4, "fade")}>{ph}</span>'
            elif sent: a += f'<span class="ph"{at(sent + .3, "fade")}>{ph}</span>'
        i = (lambda x: f' id="{p}-{x}"') if p else (lambda x: '')
        return f'<div class="comp {cls}"{i("comp")}>{ic("plus", "pl")}<div class="cq"><span class="ph"{at(None, until=t - .3) if typed else ""}>{ph}</span>{a}</div><span class="send"{i("send")}>{ic("up")}</span></div>'
    def reply_ph(f): return f.asst.get('reply_placeholder') or f'Reply to {f.a}'
    def greet(f): return f'<div class="greet">{f.mark()}<span>{esc(f.asst.get("greeting") or "Good morning, " + f.cast["hero"]["name"].split()[0])}</span></div>'
    def home(f, p='', cls='mid'): return f.greet() + f.comp(p, cls)
    def hl(f, s, d, until=None):
        """the numbered headline: stays put when the last scene had the same one, leaves unless the next scene keeps it"""
        h = s.head(); nx = f.scenes[s.i + 1].head() if s.i + 1 < len(f.scenes) else None
        if not h: f.st['head'] = None; return ''
        still = h == f.st['head']; f.st['head'] = h; until = until if until is not None else None if nx == h else s.end - .35
        return f'<h2 class="hl"{at(0 if still else s.start + d, "up", until=until, ud=0 if until is not None else None)}><b>{esc(h[0])}</b> {esc(h[1])}</h2>'
    def cursor(f, s, extra='', a='hook', first=True):
        """the path of this scene: it starts where the last scene left the cursor, and leaves its own last place for the next"""
        k = ([[0] + (f.st['cursor'] if isinstance(f.st['cursor'], list) else [f.st['cursor']])] if first else []) + sorted(s.keys, key=lambda x: x[0])
        z = k[-1]; f.st['cursor'] = z[1] if isinstance(z[1], str) else z[1:3]
        return f'<div class="s-cursor" data-at="{a}" data-path=\'{json.dumps([[str(r2(x[0]))] + x[1:] for x in k])}\'{extra}></div>'
    def section(f, s, body, shot, last=None, extra=FLAGS, tr='cut'):
        beats = ','.join(s.beats + (last.beats if last else []))
        for x in (s, last):
            for c in set(x.cues) - x.seen if x else (): x.err(f'cues.{c}', f'this scene has no such cue (it has: {", ".join(sorted(x.seen)) or "none"})')
        return f'<section class="scene" data-beats="{beats}"' + ('' if s.i == 0 else f' data-tr="{tr}"') + f' data-shot="{shot}" {extra}>\n {body}\n</section>'
    def win(f, p, side, main, full=False, cls='', extra=''): return f'<div class="win {cls}" id="{p}-win"{extra}>{side}<div class="main{" full" if full else ""}">{main}</div></div>'
    def leave(f, **k): f.st.update({'main': None, 'scr': None, 'pane': None, 'nav': '', 'full': False, 'lit': ''}, **k)

    # ---- desk: laptop and phone, the colleague's message, the assistant opens from the dock
    def desk(f, s):
        p, m = s.p, s.get('messages'); t0 = 0 if s.i == 0 else s.start; f.messages = m
        if len(m) > 3: s.err('messages', 'at most 3 fit on the phone')
        ts = []
        for i in range(len(m)): ts.append(s.cue(f'message_{i + 1}', s.start + .05 if i == 0 else s.frac(.22 * i), lo=ts[-1] + .6 if ts else None))
        c = s.cue('cursor', max(ts[-1] - .35, s.frac(.18)), lo=s.start + .2); mv = s.cue('cursor_moves', s.frac(.45), lo=c + .6); dk = s.cue('cursor_on_app', s.frac(.66), lo=mv + .5)
        op = s.cue('open', s.frac(.78), lo=dk + .3, hi=s.end - 1.1); full = r2(op + .5)
        tiles = [('folder', '#EEF1FA', '#3C55CF'), ('compass', '#FFFFFF', '#2B66D9'), None, ('chat', '#2FB457', '#FFFFFF'), ('mail', '#2B78EF', '#FFFFFF'), ('cal', '#FFFFFF', '#D9463D')]
        dock = ''.join(f'<span class="dk" style="background:{x[1]};color:{x[2]}">{ic(x[0])}</span>' if x else f'<span class="dk" id="{p}-app"{on(op)} style="background:{esc(f.asst.get("tile") or "#FFFFFF")}">{f.mark("li")}</span>' for x in tiles)
        menu = f.cast.get('menu') or ['Desktop', 'File', 'Edit', 'View']; who = f.cast['colleague']; clock = f.cast.get('clock') or '9:12'
        notes = ''.join(f'<div class="note{" n2" if i else ""}"{at(ts[i], "down", .5)}{" data-lead=" + chr(34) + "0" + chr(34) if i else ""}><div class="nh"><span class="av">{esc(who.get("initials") or ini(who["name"]))}</span><b>{esc(who["name"])}</b><small>{esc(f.lb["now"])}</small></div><p>{esc(x)}</p></div>' for i, x in enumerate(m))
        for k in ([c, 1290, 1000], [mv, 1180, 700], [dk, f'#{p}-app'], [op, f'#{p}-app', 'click'], [s.end - .05, 1080, 790]): s.aim(*k)
        body = f'''<div class="laptop" id="{p}-lap"><div class="lid"></div><div class="screen0"><div class="menu"><b>{esc(menu[0])}</b>{"".join(f"<span>{esc(x)}</span>" for x in menu[1:])}<i>{esc(f.cast.get("menu_clock") or clock)}</i></div><div class="dock">{dock}</div></div><div class="base"><i></i></div></div>
 {f.win(p, f.side(p), f.home(p), extra=" data-layer" + at(op + .1, "fade"))}
 <div class="phone0" id="{p}-phone" data-layer><div class="isl"></div><div class="pd">{esc(f.cast.get("date") or "")}</div><div class="pt">{esc(clock)}</div>{notes}</div>
 {f.cursor(s, a=r2(c - .1), first=False)}{f.shot("message", ts[0])}{f.shot("cursor sets off", mv)}{f.shot("open app", op)}'''
        f.key(f'{p}-phone', (t0, {'y': 190, 'o': 1}), (t0 + .9, {'y': 0, 'o': 1}), (op + .05, {'y': 0, 'o': 1}), (op + .6, {'y': 1000, 'o': 0}))
        f.key(f'{p}-lap', (t0, {'o': 1}), (full, {'o': 1}), (full + .35, {'o': 0}))
        f.key(f'{p}-win', (op + .12, {'o': 0, 'l': 262, 't': 132, 'w': 1236, 'h': 672}), (op + .4, {'o': 1, 'l': 222, 't': 92, 'w': 1316, 'h': 752}), (full, {'o': 1, 'l': 222, 't': 92, 'w': 1316, 'h': 752}), (max(full + .3, s.end - .15), {'o': 1, 'l': 220, 't': 172, 'w': 1480, 'h': 770}))
        f.leave(main=f.home(), head=None); return f.section(s, body, 'desk', extra=FLAGS + ' data-shift-ok')

    # ---- customise pages (install, connect)
    def nav(f, p, item, t, was=''):
        r = ''
        for k, i in (('skills', 'scroll'), ('connectors', 'plug'), ('plugins', 'blocks')):
            o = on(t) if k == item else on(0) + at(None, until=t) if k == was else ''; r += f'<div class="sb"{f" id={chr(34)}{p}-{k}{chr(34)}" if p else ""}{o}>{ic(i)}<span>{esc(f.lb[k])}</span></div>'
        return f'<div class="nav2"><h4>{esc(f.lb["customize"])}</h4>{r}</div>'
    def customize(f, s, item, f1, f2):
        """opens Customize (unless the last scene is on it) and then one of its pages. Returns sidebar, the page up to the click, t of the click"""
        p, st, L = s.p, f.st, f.lb
        if st['nav']:
            c2 = s.cue(item, s.frac(f1), lo=s.start + .3); s.aim(c2, f'#{p}-{item}', 'click')
            return f.side(p, was='customize'), f'<div class="page">{f.nav(p, item, c2, st["nav"])}<div class="pane"{at(None, until=c2)}>{st["pane"]}</div>', c2
        c1 = s.cue('customize', s.frac(f1), lo=s.start + .3); c2 = s.cue(item, s.frac(f2), lo=c1 + .5)
        s.aim(c1, f'#{p}-customize', 'click'); s.aim(c2, f'#{p}-{item}', 'click')
        rows = ''.join(f'<div class="rowc"{at(c1 + .1 * (i + 1))}><span class="tile t{i + 1}">{ic(g)}</span><div><b>{esc(L[k])}</b><p>{esc(L[k + "_sub"])}</p></div></div>' for i, (k, g) in enumerate((('skills', 'scroll'), ('connectors', 'plug'), ('plugins', 'blocks'))))
        old = f'<div class="fill"{at(None, until=c1)}>{st["main"] if st["main"] and not st["full"] else f.home()}</div>'
        return f.side(p, ('customize', c1)), old + f'''<div class="page"{at(c1 + .05, "fade", .25)}>{f.nav(p, item, c2)}
   <div class="pane"{at(None, until=c2)}><h3>{esc(L["customize_title"])}</h3><p class="sub">{esc(L["customize_sub"])}</p>{rows}</div>''', c2
    def lrow(f, icon, name, sub, tail=None, a='', i=''):
        return f'<div class="lr"{f" id={chr(34)}{i}{chr(34)}" if i else ""}{a}>{icon}<div><b>{esc(name)}</b><p>{esc(sub)}</p></div>{ic("go") if tail is None else tail}</div>'
    def okay(f, label, a=''): return f'<span class="ok"{a}>{ic("check")}{esc(f.lb[label])}</span>'
    def plugin_page(f, btn, row_at=None, ids=None):
        P = f.plugin; rows = ''
        for i, k in enumerate(P.get('skills') or []):
            rows += f'<div class="kr"{at(row_at(i)) if row_at else ""}><div{f" id={chr(34)}{ids[i]}{chr(34)}" if ids else ""}><b>{esc(k["name"])}</b><p>{esc(k["description"])}</p></div></div>'
        return f'<div class="bk">{ic("back")}{esc(f.lb["plugins"])}</div><div class="dt">{f.pimg()}<div class="pi"><b>{esc(P["name"])}</b><small>By {esc(P["by"])}</small></div><span class="st">{btn}</span></div><p class="ds">{esc(P.get("blurb") or "")}</p>' + (f'<h6 class="kh">{esc(f.lb["skills"])}</h6>{rows}' if rows else '')
    def install(f, s):
        p, P, L = s.p, f.plugin, f.lb; mode = s.get('mode') or P.get('install') or 'marketplace'
        if mode not in ('marketplace', 'search'): s.err('mode', f'"{mode}" (marketplace | search)')
        if mode == 'marketplace' and not P.get('repository'): s.err('mode', 'marketplace needs plugin.repository, the address typed into the box')
        head = f.hl(s, .05); side, page, c2 = f.customize(s, 'plugins', .06, .14); own = (f.cast.get('plugins') or [])[:2]; n = len(P.get('skills') or [])
        mine = ''.join(f.lrow(f.icon(x.get('icon') or ('text', 'mail')[i % 2], f't{i + 1}', f'cast.plugins[{i + 1}], icon'), x['name'], x.get('sub') or 'Skill, by ' + (f.cast.get('company') or f.cast['hero']['name'])) for i, x in enumerate(own))
        summary = f'By {P["by"]}.' + (f' {P["summary"]}' if P.get('summary') else '')
        if mode == 'search':
            q = str(s.get('query') or P['name'].split()[0])
            ty = s.cue('search', c2 + 1.2, lo=c2 + .6); res = s.cue('results', ty + .55, lo=ty + .4); opened = s.cue('open', res + 1.55, lo=res + .6); inst = s.cue('install', opened + 1.15, lo=opened + .7)
            s.aim(ty - .25, f'#{p}-s', 'click'); s.aim(opened, f'#{p}-card', 'click'); s.aim(inst, f'#{p}-inst', 'click')
            others = ''.join(f.lrow(f.icon(x.get('icon') or ('text', 'chart')[i % 2], f't{3 - i}', f'{s.name()}, other_results[{i + 1}].icon'), x.get('name'), x.get('sub') or '', a=at(res + .1 * (i + 1))) for i, x in enumerate((s.get('other_results') or [])[:2]))
            listing = f'''<h3>{esc(L["plugins"])}</h3><div class="srch" id="{p}-s">{ic("search")}<div class="cq"><span class="ph"{at(None, until=ty - .3)}>{esc(L["search"])}</span><span class="ty"{at(ty, "type")} data-cps="{cps(q, res - ty - .1, 7)}" data-caret="{r2(c2 + .4)}" data-caret-until="{opened}">{esc(q)}</span></div></div>
    <div class="ls"{at(None, until=res - .1)}>''' + (f'<h6>{esc(L["your_plugins"])}</h6>{mine}' if mine else '') + f'''</div>
    <div class="ls"><h6{at(res, "fade")}>{esc(L["results"].replace("{q}", q))}</h6>{f.lrow(f.pimg(), P["name"], summary, a=at(res), i=p + "-card")}{others}</div>'''
            btn = f'<span class="btn ink" id="{p}-inst"{at(None, until=inst)}>{esc(L["add"])}</span>' + f.okay('added', at(inst + .3, 'pop')); first = lambda i: opened + .35 + i * .1; ready = inst + .6; shots = [('search', ty)]
        else:
            add = s.cue('add', s.frac(.22), lo=c2 + .6); mk = s.cue('marketplace', s.frac(.32), lo=add + (.8 if 'marketplace' in s.cues else 1.7)); ty = r2(mk + .35); ok = s.cue('confirm', s.frac(.46), lo=ty + 1.5)
            inst = s.cue('install', s.frac(.56), lo=ok + 1.1); opened = r2(inst + 1.0); repo = P.get('repository') or ''
            for t, i in ((add, 'add'), (mk, 'mk'), (ok, 'ok'), (inst, 'inst'), (opened, 'card')): s.aim(t, f'#{p}-{i}', 'click')
            st = f'<span class="st"><span class="btn ink" id="{p}-inst"{at(None, until=inst)}>{esc(L["install"])}</span>{f.okay("added", at(inst + .3, "pop"))}</span>'
            listing = f'''<h3>{esc(L["plugins"])}</h3><p class="sub">{esc(L["plugins_page_sub"])}</p><span class="btn addb" id="{p}-add">{ic("plus")}{esc(L["add"])}</span>
    <div class="ls l2"><h6>{esc(L["your_plugins"])}</h6>{mine}{f.lrow(f.pimg(), P["name"], summary, st, at(ok + .3), p + "-card")}</div>
    <div class="menu2" data-layer{at(add + .05, "pop", .2, mk)}><div class="mi">{ic("compass")}{esc(L["browse"])}</div><div class="mi on" id="{p}-mk">{ic("blocks")}{esc(L["marketplace"])}</div></div>
    <div class="modal" data-layer{at(mk + .05, "pop", .25, ok)}><b>{esc(L["marketplace"])}</b><div class="fld"><span class="ty"{at(ty, "type")} data-cps="{cps(repo, ok - ty - .4, 12)}" data-caret="{r2(mk + .1)}" data-caret-until="{ok}">{esc(repo)}</span></div><span class="btn ink" id="{p}-ok">{esc(L["add"])}</span></div>'''
            btn = f.okay('added'); first = lambda i: opened + .35 + i * .45; ready = opened + .5; shots = [('add marketplace', mk), ('install', ok + .3)]
        k0 = max(ready + .3, s.frac(.7)); step = max(.4, (s.end - 1.2 - k0) / max(1, n)); kt = []   # each skill is named in turn: it stays bright, the others dim
        for i in range(n): kt.append(s.cue(f'skill_{i + 1}', k0 + i * step, lo=(kt[-1] + .3) if kt else ready))
        ke = max(r2(s.end - .75), r2(kt[-1] + .4)) if kt else 0
        ids = [f.spot(f'{p}-k{i}', [(t, 1 if i == j else .3) for j, t in enumerate(kt)] + [(ke, 1)]) for i in range(n)]
        for i, t in enumerate(kt): s.aim(t, 1560, 650 + 100 * i)
        s.aim(s.end - .1, 760, 905)
        body = f'''{head}
 {f.win(p, side, page + f"""
   <div class="pane"{at(c2 + .05, "fade", .25, opened, -.1)}>{listing}</div>
   <div class="pane"{at(opened + .2, "fade", .25)}>{f.plugin_page(btn, first, ids)}</div></div>""")}
 {f.cursor(s, ' data-move="0.45"')}{"".join(f.shot(*x) for x in shots)}{f.shot("plugin page", opened + .2)}{"".join(f.shot("what it does", t) for i, t in enumerate(kt) if i == 0 or t - kt[i - 1] > 2)}'''
        pane = f.plugin_page(f.okay('added')); f.leave(main=f.nav('', 'plugins', 0) + f'<div class="pane">{pane}</div>', pane=pane, nav='plugins', lit='customize')
        return f.section(s, body, 'customize')
    def connect(f, s):
        p, L, rows = s.p, f.lb, s.get('rows')
        if len(rows) > 4: s.err('rows', 'at most 4 fit on the page')
        head = f.hl(s, .05); side, page, c2 = f.customize(s, 'connectors', .1, .2); go = [i for i, r in enumerate(rows) if r.get('connect')]; ts = {}; last = c2 + .3; live = still = ''
        if not 1 <= len(go) <= 2: s.err('rows', f'{len(go)} rows have "connect": true (one or two are connected on screen)')
        for j, i in enumerate(go): ts[i] = last = s.cue(f'connect_{j + 1}', s.frac(.45 + .27 * j), lo=last + (.4 if j == 0 else 1.2), hi=s.end - 3.2 + 1.3 * (j - len(go) + 1)); s.aim(last, f'#{p}-c{i}', 'click')
        for i, r in enumerate(rows):
            icon = f.icon(r.get('icon') or 'data', f't{i % 3 + 1}', f'{s.name()}, rows[{i + 1}].icon'); done = f'<span class="st">{f.okay("connected")}</span>'
            if not r.get('name'): s.err(f'rows[{i + 1}], name', 'missing (required)')
            plain = done if r.get('connected') else f'<span class="st"><span class="btn">{esc(L["connect"])}</span></span>'; t = ts.get(i)
            now = plain if t is None else f'<span class="st"><span class="btn ink" id="{p}-c{i}"{at(None, until=t)}>{esc(L["connect"])}</span><span class="wait" data-on="{r2(t + .1)}" data-until="{r2(t + .85)}"><span data-spin="{r2(t + .1)}" data-done="{r2(t + 1.6)}"></span>{esc(L["connecting"])}</span>{f.okay("connected", at(t + .95, "pop"))}</span>'
            live += f.lrow(icon, r.get('name'), r.get('sub') or '', now, at(c2 + .1 + .1 * i)); still += f.lrow(icon, r.get('name'), r.get('sub') or '', plain if t is None else done)
        top = f'<h3>{esc(L["connectors"])}</h3><p class="sub">{esc(s.get("sub") or L["connectors_page_sub"])}</p><div class="ls l2"><h6>{esc(L["your_connectors"])}</h6>'
        s.aim(s.end - .1, 760, 905)
        body = f'''{head}
 {f.win(p, side, page + f"""<div class="pane"{at(c2 + .05, "fade", .25)}>{top}{live}</div></div></div>""")}
 {f.cursor(s, ' data-move="0.45"')}{f.shot("connectors", c2)}{"".join(f.shot("connect", t) for t in ts.values())}'''
        pane = top + still + '</div>'; f.leave(main=f.nav('', 'connectors', 0) + f'<div class="pane">{pane}</div>', pane=pane, nav='connectors', lit='customize'); return f.section(s, body, 'connect')

    # ---- ask: a new chat and one typed prompt
    def ask(f, s):
        p, st = s.p, f.st; q = s.get('prompt'); f.st['prompt'] = (q, s.get('link')); text = q + (f' {s.get("link")}' if s.get('link') else '')
        n1 = s.cue('new_chat', s.frac(.2), lo=s.start + .3); q1 = s.cue('type', s.frac(.42), lo=n1 + .5); send = s.cue('send', s.end - .1, lo=q1 + 1)
        new = f'<div class="fill"{at(n1 + .1, "fade", .3)}>{f.greet()}{f.comp(p, "mid wide", text, q1, speed=cps(text, send - .75 - q1, 26))}</div>'; head = f.hl(s, .02)
        if st['full']:   # from a chat: the folded sidebar opens on the click
            s.aim(n1, 264, 258, 'click'); inner = f.side(p + 'o', rail=0, wrap=at(None, until=n1)) + f.side(p, ('new_chat', n1), wrap=at(n1, "fade", .2)) + f'<div class="main full"><div class="fill"{at(None, until=n1, ud=-.05)}>{st["main"]}</div></div><div class="main">{new}</div>'
            w = f'<div class="win" id="{p}-win">{inner}</div>'
        else:
            s.aim(n1, f'#{p}-new_chat', 'click'); w = f.win(p, f.side(p, ('new_chat', n1), was=st.get('lit', ''), was_until=n1), f'<div class="fill"{at(None, until=n1, ud=-.05)}>{st["main"] or f.home()}</div>{new}')
        s.aim(q1 + .1, 700, 720); s.aim(send, f'#{p}-send', 'click')
        body = f'{head}\n {w}\n {f.cursor(s)}{f.shot("type", q1)}'; f.leave(main=f.home()); return f.section(s, body, 'ask')

    # ---- work: steps, a page preview, a side card, then the result table; a fix scene right after it shares the section
    def bubble(f, q, link='', a='', cls=''): return f'<div class="bub {cls}"{a}><span>{esc(q)}</span>' + (f' <u>{esc(link)}</u>' if link else '') + '</div>'
    def used(f, skill, a=''): return f'<div class="used"{a}>{ic("scroll")}{esc(f.lb["used_skill"])} <b>{esc(skill)}</b>{ic("check")}</div>' if skill else ''
    def work(f, s, fix=None):
        p, k = s.p, s.start; q, link = (s.get('prompt'), s.get('link')) if s.get('prompt') else f.st['prompt'] or (None, None)
        if not q: s.err('prompt', 'missing: no ask scene before this one gives the prompt'); q = ''
        steps, tb_, page, card = s.get('steps'), s.get('table'), s.get('page'), s.get('side_card'); n = len(steps); rows = tb_.get('rows') or []
        if not 2 <= n <= 4: s.err('steps', f'{n} given (2 to 4)')
        if not 1 <= len(rows) <= 5: s.err('table.rows', f'{len(rows)} given (1 to 5 fit)')
        for i, r in enumerate(rows):
            if not r.get('name') or not r.get('result'): s.err(f'table.rows[{i + 1}]', 'needs name and result')
            if r.get('style', 'plain') not in ('pass', 'fix', 'plain'): s.err(f'table.rows[{i + 1}].style', f'"{r["style"]}" (pass | fix | plain)')
        if ERR: f.stop()
        b = [k + .1]
        for i in range(1, n): b.append(s.cue(f'step_{i + 1}', s.frac(.4 * i / n), lo=max(b[-1] + .5, k + 1.0)))
        ans = s.cue('answer', s.frac(.4), lo=b[-1] + .9); tb = r2(ans + .25); m = len(rows); word, prev = [], tb + .35
        for i in range(m): word.append(s.cue(f'row_{i + 1}', max(prev + .35, tb + .6 + i * (s.frac(.8) - tb - .6) / max(1, m)), lo=prev + .1)); prev = word[-1]
        F = f.fix_times(fix) if fix else None; f2 = F['send'] if fix else None; back = F['type'] if fix else s.end - .9
        # spotlights: from "at", the named rows stay bright and the others dim; rows not on screen yet are left alone
        spots, sq, lit = [], [(i, []) for i in range(m)], {}
        for j, x in enumerate(s.get('spotlights') or []):
            t = f.time(x.get('at', ''), s, f'spotlights[{j + 1}].at'); rs = [r - 1 for r in x.get('rows') or []]
            if t is None: continue
            if not rs or max(rs) >= m or min(rs) < 0: s.err(f'spotlights[{j + 1}].rows', f'row numbers from 1 to {m}'); continue
            t = r2(max(t, spots[-1][0] + .1 if spots else 0)); spots.append((t, rs))
            for i, ks in sq:
                o = 1 if i in rs else .3; lag = .2 * rs.index(i) if x.get('lit') and i in rs else 0
                if x.get('lit') and i in rs: lit[i] = r2(t + .25 * rs.index(i))
                if t + .01 >= r2(word[i] - .25) and o != (ks[-1][1] if ks else 1): ks.append((r2(t + lag), o))
        body_rows = still_rows = ''
        for i, r in enumerate(rows):
            if sq[i][1] and sq[i][1][-1][1] != 1: sq[i][1].append((back, 1))
            f.spot(f'{p}-r{i}', sq[i][1]); st = r.get('style', 'plain'); tone = {'fix': 'bad', 'pass': 'good'}.get(st, '')
            cells = f'<b>{esc(r["name"])}</b><span class="pill {st}">{esc(r["result"])}</span><span class="ev">{tx(r.get("evidence"))}</span>'
            body_rows += f'<div class="vr {tone}"{at(word[i] - .25, "up", until=f2)}><div class="vrbg"{on(lit.get(i))}></div><div class="in" id="{p}-r{i}">{cells}</div></div>'
            still_rows += f'<div class="vr {tone}"><div class="vrbg"{on(0) if i in lit else ""}></div><div class="in">{cells}</div></div>'
        c = (tb_.get('columns') or ['Check', 'Result', 'Evidence']) + ['', '', '']; th = f'<b>{esc(c[0])}</b><b>{esc(c[1])}</b><b>{esc(c[2])}<em>{esc(tb_.get("note") or "")}</em></b></div>'
        nd = int(s.get('dots') or 0); ends = b[1:] + [ans - .1]
        dots = f'<div class="dots"{at(b[-1])}>' + ''.join(f'<i{on(b[-1] + .1 + j * (ans - b[-1] - .3) / nd)}></i>' for j in range(nd)) + '</div>' if nd else ''
        st_ = ''.join(f'<div class="stp"{at(b[i])}><span data-spin="{r2(b[i])}" data-done="{r2(ends[i])}"></span>{esc(x)}</div>' for i, x in enumerate(steps))
        pv = ''
        if page:
            inner = ''.join(f'<h6>{esc(x["heading"])}</h6>' if x.get('heading') else f'<p>{esc(x["text"])}</p>' if x.get('text') else ''.join(f'<s style="width:{int(w)}%"></s>' for w in x.get('lines') or []) for x in page.get('blocks') or [])
            pv = f'<div class="prev"{at(k + .25, "up", until=b[1], ud=.5)}><div class="pbar">{ic("link")}{esc(page.get("address") or link or "")}</div><h5>{esc(page.get("title") or "")}</h5>{inner}<div class="scan" id="{p}-scan" data-layer></div></div>'
            f.key(f'{p}-scan', (min(k + .45, b[1] - .5), {'y': 0, 'o': 1}), (b[1], {'y': 330, 'o': 1}))
        sc = ''
        if card:
            if len(card.get('rows') or []) > 4: s.err('side_card.rows', 'at most 4 fit')
            t = b[1] + .7 if page else k + .4
            sc = f'<div class="sidec" data-layer{at(t, "up", until=ans, ud=.1)}><b>{esc(card.get("title"))}</b>' + ''.join(f'<div class="rb"{at(t + .15 + j * .25, "up")}><span>{esc(x[0])}</span><em>{esc(x[1])}</em></div>' for j, x in enumerate(card.get('rows') or [])) + '</div>'
        push = s.get('push'); pt = None
        if push:
            pt = s.cue('push', (spots[-1][0] if spots else s.frac(.8)) - .15, lo=tb); z = float(push) if not isinstance(push, bool) else 1.12
            f.key(f'{p}-win', (pt, {'z': 1}), (pt + .8, {'z': z}), (max(pt + .9, s.end - .65), {'z': z}), (max(pt + 1.5, s.end - .02), {'z': 1}))
        # the cursor: where the shot file says, else resting beside the row in the spotlight
        s.aim(k + 1.3 if b[1] - k > 1.4 else k + .8, 1180, 560); s.aim(b[-1] + .2, 700, 600); s.aim(tb + .4, 1600, 900)
        if s.get('pointer'):
            for j, x in enumerate(s.get('pointer')):
                t = f.time(x[0], s, f'pointer[{j + 1}]')
                if t is not None: s.aim(t, x[1], x[2])
        else:
            for t, rs in spots: s.aim(t, 1600, 400 + 84 * max(rs))
        s.keys = [x for x in s.keys if not fix or x[0] < F['type'] - .1]
        out = pt - .1 if push else back if fix and fix.head() != s.head() else None   # a push needs the headline's room
        if s.head(): out = s.cue('title_out', out if out is not None else s.end - .35) if out is not None or 'title_out' in s.cues else None
        head = f.hl(s, .02, None if fix and fix.head() == s.head() else out); shots = f.shot('verdict', tb) + (f.shot('side card', b[1] + .5) if card and page else f.shot('last step', b[-1]))
        for j, (t, rs) in enumerate(spots):
            if j == 0 or t - spots[j - 1][0] > 1.5: shots += f.shot('rows ' + ' '.join(str(r + 1) for r in rs), t)
        scr = f'''{f.bubble(q, link, at(k - .02, "", .3, f2))}
   <div class="steps"{at(None, until=ans, ud=.1)}><div class="who">{f.mark()}<b>{esc(f.plugin["name"])}</b></div>{st_}{dots}</div>
   {pv}{sc}{f.used(s.get("skill"), at(tb - .1, until=f2))}
   <div class="tbl"><div class="vr th"{at(tb, until=f2)}>{th}{body_rows}</div>'''
        still = f.bubble(q, link) + f.used(s.get('skill')) + f'<div class="tbl"><div class="vr th">{th}{still_rows}</div>'
        rail = 0 if f.st['full'] else k; comp = f.comp(p, 'bot', ph=f.reply_ph())
        if fix: extra_scr, comp, fhead, still, fshots = f.fix_parts(fix, F, p, s); scr += extra_scr; head += fhead; shots += fshots; last = fix
        else: last = None
        body = f'{head}\n {f.win(p, f.side(p, rail=rail), f"""<div class="scr">{scr}</div>{comp}""", True, "push")}\n {f.cursor(s)}{shots}'
        f.leave(main=f'<div class="scr">{still}</div>' + f.comp('', 'bot', ph=f.reply_ph()), scr=still, full=True, prompt=f.st['prompt']); return f.section(s, body, 'working', last)

    # ---- fix: a follow-up prompt and a before / after card
    def fix_times(f, s):
        t = s.cue('type', s.start + .1); send = s.cue('send', t + 1.75, lo=t + 1); strike = s.cue('before', send + .75, lo=send + .6); return {'type': t, 'send': send, 'before': strike, 'after': s.cue('after', strike + .55, lo=strike + .3)}
    def fix_parts(f, s, F, p, host):
        q, new = s.get('prompt'), s.get('after'); t, f2, strike, wr = F['type'], F['send'], F['before'], F['after']; L = f.lb
        def card(live):
            a = (lambda *x, **k: at(*x, **k)) if live else (lambda *x, **k: '')
            stk = f' data-fill="{strike}" data-dur="0.5"' if live else ' style="--p:1"'; ty = f' class="ty"{at(wr, "type")} data-cps="{cps(new, s.end - wr - .6, 34)}"' if live else ''
            return f.bubble(q, a=a(f2 + .05, '', .3), cls='b2') + f'''<div class="fixc"{a(f2 + .25, "up")}><div class="who">{f.mark()}<b>{esc(s.get("card_title") or "Fix")}</b><span>{esc(s.get("card_text") or "")}</span></div>
     <div class="old"><span class="lb">{esc(L["before"])}</span><p><span class="stk"{stk}>{esc(s.get("before"))}</span></p></div><div class="new"{a(wr - .15, "up")}><span class="lb">{esc(L["after"])}</span><p{ty}>{esc(new)}</p></div></div>'''
        host.aim(t - .1, 900, 868); host.aim(f2, f'#{p}-send', 'click'); host.aim(wr + .2, 1480, 760)
        comp = f.comp(p, 'bot', q, r2(t + .05), f2, cps(q, f2 - t - .4, 42), f.reply_ph()); head = '' if s.head() == host.head() and host is not s else f.hl(s, .05)
        return card(True), comp, head, card(False), f.shot('fix prompt', s.start) + f.shot('rewrite', f2)
    def chat_before(f, until): return f'<div{at(None, until=until)}>{f.st["scr"] or f.greet()}</div>'   # what the chat showed when the last scene ended
    def fix(f, s):
        F = f.fix_times(s); live, comp, head, still, shots = f.fix_parts(s, F, s.p, s)
        body = f'{head}\n {f.win(s.p, f.side(s.p, rail=0 if f.st["full"] else s.start), f"""<div class="scr">{f.chat_before(F["send"])}{live}</div>{comp}""", True)}\n {f.cursor(s)}{shots}'
        f.leave(main=f'<div class="scr">{still}</div>' + f.comp('', 'bot', ph=f.reply_ph()), scr=still, full=True); return f.section(s, body, 'fix')

    # ---- keep: a recurring task, its report, and saving it to the team's workspace
    def table(f, s, t, t0=None):
        rows = t.get('rows') or []; c = (t.get('columns') or ['', '', '']) + ['', '', '']
        if not 1 <= len(rows) <= 4: s.err('report.rows' if s.type == 'keep' else 'table.rows', f'{len(rows)} given (1 to 4 fit)')
        return f'<div class="rr th"><b>{esc(c[0])}</b><b>{esc(c[1])}</b><b>{esc(c[2])}</b></div>' + ''.join(f'<div class="rr"{at(t0 + i * .14) if t0 else ""}><b>{esc(r.get("name"))}</b><span class="pill {esc(r.get("style") or "plain")}">{esc(r.get("result"))}</span><span class="ev">{tx(r.get("detail"))}</span></div>' for i, r in enumerate(rows))
    def keep(f, s):
        p, q, R, sv = s.p, s.get('prompt'), s.get('report'), s.get('save_prompt'); f.report = R
        w1 = s.cue('type', s.start + .1); w2 = s.cue('send', s.frac(.24), lo=w1 + 1); rp = s.cue('report', w2 + .55, lo=w2 + .4); w4 = None; second = None
        if sv: q2 = s.cue('save_type', s.frac(.5), lo=rp + .9); w4 = s.cue('save', s.frac(.72), lo=q2 + 1.2); ck = s.cue('open', s.end - .05, lo=w4 + 1); second = (sv, q2, w4)
        s.aim(w1 + .3, 1000, 890); s.aim(w2, f'#{p}-send', 'click'); s.aim(rp + .6, 1500, 600)
        nr = max(1, len(R.get('rows') or [])); rep = lambda t0: f'<div class="rt"><b>{esc(R.get("title"))}</b><small>{esc(R.get("note") or "")}</small></div>' + f.table(s, R, t0)
        def end(live):   # the chat once the report is saved (or just sent, without a save prompt)
            a = (lambda *x, **k: at(*x, **k)) if live else (lambda *x, **k: '')
            if not sv: return ''
            return f.bubble(sv, a=a(w4 + .05, '', .3), cls='b2') + f'''<div class="used sv"{a(w4 + .4)}>{f.sq()}{esc(f.lb["saved_to"])} <b>{esc(f.wsname)}</b>{ic("check")}</div>
   <div class="card" id="{p}-card{"" if live else "-was"}"{a(w4 + .6, "up")}><span class="tile t2">{ic("chart")}</span><div><b>{esc(R.get("title"))}</b><p>{esc(s.get("saved_note") or f.wsname)}</p></div>{ic("out")}</div>'''
        def mid(live):
            a = (lambda *x, **k: at(*x, until=w4, **k)) if live else (lambda *x, **k: '')
            return f.bubble(q, a=a(w2 + .05, '', .3), cls='b2') + f.used(s.get('skill'), a(w2 + .3)) + f'<div class="rep" style="--rh:{min(100, 304 // nr)}px"{a(rp, "up")}>{rep(rp + .25 if live else None)}</div>' + (f'<div class="tnote"{a(rp + .9, "fade")}>{esc(s.get("aside"))}</div>' if s.get('aside') else '')
        if sv: s.aim(w4, f'#{p}-send', 'click'); s.aim(ck, f'#{p}-card', 'click')
        body = f'''{f.hl(s, .02)}
 {f.win(p, f.side(p, rail=0 if f.st["full"] else s.start), f"""<div class="scr">{f.chat_before(w2)}
   {mid(True)}{end(True)}</div>{f.comp(p, "bot", q, w1, w2, cps(q, w2 - w1 - 1.5, 34), f.reply_ph(), second)}""", True)}
 {f.cursor(s)}{f.shot("report", rp)}{f.shot("save prompt", q2) + f.shot("save", w4) if sv else ""}'''
        still = (end(False) if sv else mid(False)); f.leave(main=f'<div class="scr">{still}</div>' + f.comp('', 'bot', ph=f.reply_ph()), scr=still, full=True); return f.section(s, body, 'keep')

    # ---- page: the saved report in the workspace; reply: the window goes back into the laptop and the hero answers
    def page(f, s, reply=None):
        p, h, R = s.p, f.cast['hero'], f.report or {}; t = s.start; T = s.get('table') or f.report
        if not T: s.err('table', 'missing: no keep scene before this one gives a report'); T = {}
        focus = s.cue('focus', s.frac(.45), lo=t + .8); clear = max(focus + .5, s.end - .75); title = s.get('page_title') or R.get('title') or ''
        facts = s.get('facts') or [{'label': 'Status', 'value': 'Saved', 'icon': 'dot'}, {'label': 'Owner', 'value': h['name'], 'icon': 'hero'}, {'label': 'Made with', 'value': f.plugin['name'], 'icon': 'plugin'}]
        if len(facts) > 4: s.err('facts', 'at most 4 fit')
        pic = {'dot': '<i class="dot"></i>', 'hero': f.av('hero', 'a2'), 'plugin': f.pimg(), None: ''}
        for i, x in enumerate(facts):
            if x.get('icon') not in pic: s.err(f'facts[{i + 1}].icon', f'"{x.get("icon")}" (dot | hero | plugin)')
        trail = [f.wsname] + list(f.ws.get('trail') or []); crumb = f.sq() + ic('go').join(f'<b>{esc(x)}</b>' if i == 0 else f'<span>{esc(x)}</span>' for i, x in enumerate(trail))
        tiles = ''.join(f'<div><small>{esc(x.get("label"))}</small><b>{pic.get(x.get("icon"), "")}{esc(x.get("value"))}</b></div>' for x in facts)
        inner = lambda live: f'''<div class="ah">{crumb}<em>{esc(f.cast.get("company") or "")}{f.av("hero", "a2")}</em></div>
  <div class="at"{f' id="{f.spot(p + "-t", [(focus, .3), (clear, 1)])}"' + at(t + .02, "", .3) if live else ""}><span class="tile t2">{ic("chart")}</span><div><b>{esc(title)}</b><p>{esc(s.get("page_sub") or "")}</p></div></div>
  <div class="ab"{f' id="{f.spot(p + "-b", [(focus, .3), (clear, 1)])}"' + at(t + .15, "", .3) if live else ""}>{tiles}</div><div class="ac" style="--rh:{min(104, 312 // max(1, len(T.get("rows") or [])))}px"{at(t + .3, "", .3) if live else ""}>{f.table(s, T)}</div>'''
        s.aim(t + .9, 1560, 460); s.aim(focus, 1560, 640); s.aim(max(focus + .3, s.end - .6), 1560, 800)
        same = reply and (not reply.head() or reply.head() == s.head()); head = f.hl(s, .02, reply.start - .85 if reply else None); win = f'<div class="win" id="{p}-win" data-layer>{inner(True)}</div>'
        if reply and not same: ERR.append(f'{reply.name()}, title: the reply has no headline of its own (leave out n and title)')
        cur = f.cursor(s, f' data-until="{r2(reply.start - .5)}"' if reply else '')
        if reply: lap, phone = f.reply_parts(reply, p, reply.start); body = f'{head}\n {lap}{win}{phone}{cur}'
        else: body = f'{head}\n {win}{cur}'
        f.leave(main=inner(False), saved=True); return f.section(s, body, 'saved page', reply, FLAGS + (' data-shift-ok' if reply else ''))
    def reply_parts(f, s, p, rl):
        """laptop and phone return around the window #<p>-win; the window starts to shrink 0.45 s before rl"""
        msg = s.get('text'); talk = s.get('messages') or f.messages or []; card = s.get('attachment'); L = f.lb
        ry = s.cue('type', s.start + .9, lo=rl + .5); v = 38; sent = s.cue('send', ry + len(msg) / v + .35, lo=ry + .8, hi=s.end - 1); v = cps(msg, sent - ry - .3, 38)
        if card is None and f.report: card = {}
        bubbles = ''.join(f'<div class="b1{" more" if i else ""}{" short" if i and len(x) < 16 else ""}">{esc(x)}</div>' for i, x in enumerate(talk))
        att = f'<div class="bc"{at(sent + .3, "up", .3)}>{f.sq()}<div><b>{esc(card.get("title") or (f.report or {}).get("title"))}</b><p>{esc(card.get("sub") or "In " + f.wsname)}</p></div></div>' if card is not None else ''
        up = f'<span class="ps">{ic("up")}</span>'; ph = lambda a='': f'<span class="ph0"{a}>{esc(L["message"])}</span>'
        phone = f'''<div class="phone0 ch" id="{p}-ph" data-layer><div class="isl"></div><div class="cm">{f.av("colleague")}<b>{esc(f.cast["colleague"]["name"])}</b></div>{bubbles}
  <div class="b0"{at(sent, "up", .3)}>{esc(msg)}</div>{att}
  <div class="pc"{at(sent, "fade")}><div class="pf">{ph()}</div>{up}</div>
  <div class="pc"{at(None, until=sent)}><div class="pf">{ph(at(None, until=ry - .3))}<span class="ty"{at(ry, "type", until=sent)} data-cps="{v}">{esc(msg)}</span></div>{up}</div></div>{f.shot("reply on the phone", s.start)}{f.shot("sent", sent)}'''
        f.key(f'{p}-win', (rl - .45, {'l': 220, 't': 172, 'w': 1480, 'h': 770}), (rl + .3, {'l': 222, 't': 92, 'w': 1316, 'h': 752}))
        f.key(f'{p}-lap', (rl - .3, {'o': 0}), (rl + .3, {'o': 1})); f.key(f'{p}-ph', (rl - .3, {'y': 1000, 'o': 0}), (rl - .25, {'y': 1000, 'o': 1}), (rl + .45, {'y': 0, 'o': 1}))
        return f'<div class="laptop" id="{p}-lap"><div class="lid"></div><div class="base"><i></i></div></div>', phone
    def reply(f, s):   # not after a page: the assistant's window goes back into the laptop
        p, st = s.p, f.st; main = st['main'] or f.home(); lap, phone = f.reply_parts(s, p, s.start + .45)
        if s.head(): s.err('title', 'the reply has no headline of its own (leave out n and title)')
        win = f'<div class="win" id="{p}-win" data-layer>{main}</div>' if st.get('saved') else f.win(p, f.side(p, rail=0 if st['full'] else None, was=st.get('lit', '')), main, st['full'], extra=' data-layer')
        f.leave(head=None); return f.section(s, lap + win + phone, 'reply', extra=FLAGS + ' data-shift-ok')

    # ---- end card
    def end(f, s):
        e, w = s.start, s.get('wordmark') or f.plugin['by']; a = at(e - .3, '', .4); size = min(190, round(1560 / max(1, len(str(w)) * .56)))
        logo = f'<img class="logo wmk" src="{esc(w)}" alt=""{a}>' if f.is_img(w) else f'<h1 class="logo wm" style="font-size:{size}px"{a}>{esc(w)}</h1>'
        addr = s.get('address') if 'address' in s.d else f.plugin.get('repository')
        return f.section(s, f'{logo}<p class="by"{at(e - .05)}>{esc(s.get("line") or "Add " + f.plugin["name"] + " in " + f.a)}</p>' + (f'<div class="repo"{at(e + .5)}>{esc(addr)}</div>' if addr else '')
                         + f'<div class="demo"{at(e + .8, "fade")}>{esc(s.get("footnote") or "Screens recreated. Sample data.")}</div>', 'logo', extra='data-sparse-ok data-compose-ok', tr='fade" data-trd="0.4').replace('class="scene"', 'class="scene endc"', 1)

    # ---- the page
    def build(f):
        out, i = [], 0
        while i < len(f.scenes):
            s = f.scenes[i]; nx = f.scenes[i + 1] if i + 1 < len(f.scenes) else None
            pair = nx is not None and (s.type, nx.type) in (('work', 'fix'), ('page', 'reply'))
            try: out.append(getattr(f, s.type)(s, nx) if pair else getattr(f, s.type)(s))
            except (KeyError, TypeError, AttributeError, IndexError) as e:   # usually a list or a text where the other is expected
                f.stop(); sys.exit(f'launch.json: {s.name()}: a field has the wrong shape ({type(e).__name__}: {e}): references/launch-film.md shows each one')
            i += 2 if pair else 1
        f.stop(); return '\n'.join(out)
    def html(f, body):
        css = ''.join(f'<link rel="stylesheet" href="engine/{x}.css">' for x in ('bundle', 'base', 'ui-kit', 'reel-kit', 'brand', 'launch-kit'))
        film = json.dumps(f.film).replace('</', '<\\/'); colour = re.sub(r'[^\w#(),.% -]', '', f.asst.get('colour') or 'var(--primary)')
        return f'''<!doctype html>
<!-- written by launch_stage.py from launch.json and timeline.json: change those and run it again -->
<html lang="en" data-theme="contrast" data-bgx="plain" data-layout="center" data-caps="plain" data-tr="cut" data-fmt="16x9" data-style="reel" data-seed="{int(f.brief.get('seed') or 1)}" data-look="plugin-launch" style="--lk-mark:{colour}"><head><meta charset="utf-8"><title>{esc(f.plugin["name"])}</title>
{css}</head><body><div id="stage"><canvas id="bgm" class="g-mosaic" width="1920" height="1080"></canvas>
{body}
<div id="cap"></div></div>
<script type="application/json" id="lk-film">{film}</script>
<script src="engine/engine.js"></script><script src="engine/reel-kit.js"></script><script src="engine/launch-kit.js"></script></body></html>'''


# run in the page: where each target sits, and every text wider or taller than the box it is in
PROBE = '''(()=>{const T={};for(const i of %s){const e=document.getElementById(i);if(!e)continue;const r=e.getBoundingClientRect();T[i]=[r.left,r.top,r.width,r.height]}
const F=[];for(const e of document.querySelectorAll('.cq,.lr>div,.rowc>div,.kr>div,.in,.rr,.rep,.tbl,.scr,.hl,.new,.fld,.card>div,.prev,.stp,.bc>div,.ab b,.sb,.rec p,.nh,.pane,.by,.repo,.wm')){if(!e.clientWidth)continue;
const x=e.scrollWidth-e.clientWidth,y=e.scrollHeight-e.clientHeight,s=e.closest('.scene');if(x>2||(y>2&&e.matches('.new,.rep,.scr,.pane,.prev')))F.push([s?s.dataset.beats:'',(e.querySelector('.ty')||e).textContent.trim().replace(/\\s+/g,' ').slice(0,60),x>2?x:y,x>2?'wide':'tall'])}return [T,F]})()'''


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('-')]
    if len(a) != 1 or not os.path.isdir(a[0]): sys.exit(__doc__)
    D = os.path.abspath(a[0]); f = Film(D); body = f.build()
    for w in dict.fromkeys(WARN): print('warn', w)
    if '--check' in sys.argv: print(f'launch.json: {len(f.scenes)} scenes, clean'); return
    eng = os.path.join(D, 'engine')
    if not os.path.isfile(os.path.join(eng, 'engine.js')): sys.exit(f'launch_stage: no engine/ in {D}: scaffold it with new_video.sh --type reel --look plugin-launch')
    for x in ('launch-kit.css', 'launch-kit.js'):
        if not (os.path.isfile(os.path.join(eng, '.pin')) and os.path.isfile(os.path.join(eng, x))): shutil.copy(os.path.join(HERE, x), eng)
    out = os.path.join(D, 'stage.html'); tmp = os.path.join(D, '.stage.tmp.html'); ids = sorted(set(re.findall(r'"#([\w-]+)"', body)))
    open(tmp, 'w', encoding='utf-8').write(f.html(re.sub(r'"#[\w-]+"', '0, 0', body)))
    with tempfile.TemporaryDirectory() as t: r = subprocess.run(['node', os.path.join(HERE, 'render.mjs'), tmp, '16x9', t, '--eval', PROBE % json.dumps(ids)], capture_output=True, text=True)
    os.remove(tmp)
    try: at_, over = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError): sys.exit('launch_stage: Chrome could not measure the page (stage.html is unchanged):\n' + (r.stdout + r.stderr)[-1500:])
    for b, text, px, how in over: print(f'warn beats {b}: "{text}" is {px} px too {how} for its box: shorten it')
    def aim(m): x, y, w, h = at_[m.group(1)]; return f'{round(x + min(w * .62, w - 8))}, {round(y + h * .6)}'
    open(out, 'w', encoding='utf-8').write(f.html(re.sub(r'"#([\w-]+)"', aim, body)))
    print(f'wrote {out}: {len(f.scenes)} scenes')


if __name__ == '__main__': main()
