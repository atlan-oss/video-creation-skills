#!/usr/bin/env python3
"""Every timing ref in stage.html (data-at/on/dim/until/grow/fill/count/draw/kt and data-cam keys) must name a line in
timeline.json and, after '@', the start of a word that line actually SAYS. Triggers match the spoken form: "sequel" not "SQL".
Also accepted: "hook" (on screen at frame 0), absolute seconds ("2.5"), "end", a bare beat id ("model" = beat start), and
"line@word#2" (second occurrence), the beat map's "bar:5" / "beat:9" / "sec:drop" (music.json, beatmap.py) and, in a
voice-free timeline, "<beat>_0" (the beat's start). Cursor paths (data-path), status icons (data-spin / data-done) and carets
(data-caret, data-caret-until) are checked too. Warns (does not fail) when a short token is a prefix of several words in its line, since
the engine takes the first. Lists every broken ref at once (the engine only throws on the first). usage: check_refs.py <videoDir>"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import beatmap
D = sys.argv[1]
t = json.load(open(os.path.join(D, 'timeline.json'))); L = {l['id']: l for l in t['lines']}; B = {b['id'] for b in t['beats']}
norm = lambda s: re.sub(r'[^a-z0-9$.%]', '', s.lower())
html = open(os.path.join(D, 'stage.html')).read()
refs = set(re.findall(r'data-(?:at|on|dim|until|grow|fill|count|draw|kt|spin|done|caret|caret-until)="([^"]+)"', html))
for cam in re.findall(r"data-(?:cam|path)='([^']+)'", html):
    refs |= {k[0] for k in json.loads(cam)}
M = t.get('music'); novoice = t.get('voice') is False
bad, warn = [], []
for r in sorted(refs):
    if r in ('hook', 'end') or re.fullmatch(r'-?\d+(\.\d+)?', r):
        continue
    if beatmap.is_music_ref(r):
        try: beatmap.resolve(r, M)
        except ValueError as e: bad.append(str(e))
        continue
    i, _, w = r.partition('@')
    if novoice and not w and re.sub(r'_\d+$', '', i) in B: continue
    if i not in L:
        if not (i in B and not w): bad.append(f'{r}: no line {i}')
        continue
    if not w: continue
    w, _, nth = w.partition('#'); nth = int(nth or 1)
    hits = [x['w'] for x in L[i]['words'] if norm(x['w']).startswith(norm(w))]
    if len(hits) < nth:
        bad.append(f'{r}: "{w}" is not spoken in {i}' + (f' {nth} times' if nth > 1 else '') + f': {" ".join(x["w"] for x in L[i]["words"])}')
    elif len(hits) > 1 and nth == 1 and len({norm(h) for h in hits}) > 1:
        warn.append(f'{r}: "{w}" also matches {", ".join(hits[1:])} (engine takes the first: {hits[0]}); use a longer token or #n')
print('\n'.join(['warn ' + x for x in warn] + bad) if bad or warn else 'refs: clean')
sys.exit(1 if bad else 0)
