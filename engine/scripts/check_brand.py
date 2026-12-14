#!/usr/bin/env python3
"""Brand lint for a stage video, against the video's bundled brand kit (<videoDir>/engine/brand.json). usage: check_brand.py <videoDir>
Copy: banned words (a small generic list of AI-writing tells plus the kit's voice.banned, with the replacement to use), em/en
dashes and emoji in beats.json say/cap and in the stage's visible text; soft words (generic + the kit's voice.soft) print a
note and never fail.
Frame 0: the kicker is never the style's own name ("Short vertical (TikTok / ...)").
Look: the brand logo (from the kit, bundled as --logo-color / --logo-inverse) on the first scene (intro card, logo bug or
sting) and the wordmark on the last; at most one highlight focal element (.focal / var(--focal) / var(--highlight)) and at
most one hero-gradient frame (i-gradient, o-pill, var(--hero), an ambient shimmer ground) per video.
Prints every problem; exit 1 if any (build_video.sh shows them and carries on; fix before export)."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brand, brief
from brief import STY, check as check_brief, soft_notes
D = sys.argv[1]; out = []
if not os.path.isfile(os.path.join(D, 'engine', 'brand.json')):
    print('brand note: no engine/brand.json (no kit bundled): checking against the generic word list only; brand.py bundle <kit> <video> fixes it')
brief.use_brand(brand.load(D) if os.path.isfile(os.path.join(D, 'engine', 'brand.json')) else None)
BANNED = brief.BANNED
EMOJI = re.compile('[\U0001F300-\U0001FAFF☀-✒✔✖-➿]')   # ✓ (U+2713) and ✕ (U+2715) are UI glyphs: diagram.py's certified badge uses ✓
def copy_lint(where, text):
    t = text.lower()
    if '—' in text or '–' in text: out.append(f'{where}: em/en dash (use a comma, colon or full stop)')
    if EMOJI.search(text): out.append(f'{where}: emoji')
    out.extend(f'{where}: banned word "{w}" (use: {r})' for w, r in BANNED.items() if re.search(r'(?<![a-z])' + re.escape(w) + r'(?![a-z])', t))
notes = set()
b = json.load(open(os.path.join(D, 'beats.json')))
for x in b['beats']:
    for i, l in enumerate(x.get('lines', [])):
        copy_lint(f"{x['id']}_{i}", l['say'] + ' ' + l['cap']); notes.update(soft_notes(l['say'] + ' ' + l['cap']))
st = open(os.path.join(D, 'stage.html')).read()
body = re.sub(r'<style.*?</style>|<script.*?</script>', '', st, flags=re.S)
copy_lint('stage text', re.sub(r'<[^>]+>', ' ', body)); notes.update(soft_notes(re.sub(r'<[^>]+>', ' ', body)))
labels = {x['label'].lower() for x in STY['styles'].values()}
for k in re.findall(r'class="(?:kicker|kick)"[^>]*>([^<]+)<', body):
    if k.strip().lower() in labels: out.append(f'kicker "{k.strip()}" is the style\'s own name: it shows on frame 0 (write the claim or remove it)')
sc = re.findall(r'<section class="scene[^"]*"[^>]*>.*?</section>', body, flags=re.S)
if sc:
    if not re.search(r'class="[^"]*\blogo\b', sc[0]): out.append('first scene: no brand logo (intro card, .logo-bug or sting)')
    live_end = os.path.exists(os.path.join(D, 'brief.json')) and json.load(open(os.path.join(D, 'brief.json'))).get('engine') == 'slides+live'
    if not live_end and not re.search(r'class="[^"]*\blogo\b', sc[-1]): out.append('last scene: no wordmark (outro card .logo-slot)')
focal = len(re.findall(r'class="(?:[^"]*\s)?focal(?=[\s"])', body))   # .focal only, never the engine's .focal-v visual marker + len(re.findall(r'var\(--(?:focal|highlight)\)', re.sub(r'(?s).*?<style>(.*?)</style>.*', r'\1', st) if '<style>' in st else ''))
if focal > 1: out.append(f'highlight focal used {focal} times (one focal element per video)')
grad = len(re.findall(r'\bi-gradient\b|\bo-pill\b', body)) + len(re.findall(r'data-ground="[^"]*\bambient\b', body))   # the ambient shimmer ground is a hero gradient (brand motion) + len(re.findall(r'var\(--hero\)', re.sub(r'(?s).*?<style>(.*?)</style>.*', r'\1', st) if '<style>' in st else ''))
if grad > 1: out.append(f'hero gradient on {grad} frames (one per video)')
bp = os.path.join(D, 'brief.json')
if os.path.exists(bp): out.extend('brief: ' + e for e in check_brief(json.load(open(bp))))
for n in sorted(notes): print('brand note:', n)
print('\n'.join('brand: ' + x for x in out) if out else 'brand: clean'); sys.exit(1 if out else 0)
